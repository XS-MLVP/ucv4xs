"""LoadQueueRAR transaction environment entry point.

The environment binds the real exported DUT ports through `LoadQueueRARBundle`,
enforces unique driver ownership, registers one Toffee `Execution` with a
`CycleInputDriver` and a `SamplingMonitor`, and compares every immutable
same-edge snapshot against the independent `LoadQueueRARModel` through
`LoadQueueRARChecker`.  Tests describe cycles with transaction-level
`CycleInputs`; they never drive or poll physical pins directly.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Optional

from toffee import Execution, XCommClockBackend

from checker import LoadQueueRARChecker, IncompleteObligationError
from coverage import CoverageSampler, GROUP_DEFS
from model import LoadQueueRARModel, StepResult
from transactions import (
    CycleInputs,
    LANE_COUNT,
    LqPtr,
    QueryRequest,
    Redirect,
    Release,
    TransactionError,
)
from .bundle import (
    BundleContractError,
    DirectionError,
    LoadQueueRARBundle,
    MissingPortError,
    OwnershipError,
    PortOwnership,
    PORT_SPECS,
    UnknownPortError,
    WidthError,
)
from .coverage_observer import FunctionalCoverageObserver, PreState
from .driver import CycleInputDriver, DRIVER_INPUT_PORTS, encode_cycle_inputs
from .monitor import CycleSnapshot, OutputSnapshot, make_sampling_monitor


class EnvironmentError(RuntimeError):
    """Base error for environment lifecycle and stimulus-delivery failures."""


class EnvNotActiveError(EnvironmentError):
    """The environment was used outside its async Execution context."""


class StimulusDeliveryError(EnvironmentError):
    """Driven DUT input pins do not match the intended CycleInputs."""


class ResponseContractError(EnvironmentError):
    """A one-cycle response pulse is missing, missed or outside its window."""


@dataclass(frozen=True)
class QueryReceipt:
    """Emission and same-edge acceptance record for one query-lane request.

    `emitted` is the request valid on the sampling edge, `fired`/`accepted`
    is the req_valid && req_ready handshake on that edge, and `allocated`
    is the independent model's needEnqueue && canAllocate decision.
    """

    lane: int
    request: QueryRequest
    cycle: int
    emitted: bool
    req_ready: int
    fired: bool
    need_enqueue: bool
    allocated: bool
    snapshot: CycleSnapshot

    @property
    def accepted(self) -> bool:
        """Handshake acceptance (req_valid && req_ready), not allocation."""
        return self.fired


@dataclass(frozen=True)
class QueryResponse:
    """One-cycle-delayed response for an emitted query request."""

    lane: int
    request: QueryRequest
    cycle: int
    valid: int
    nuke: Optional[int]
    snapshot: CycleSnapshot


class LoadQueueRAREnv:
    """One-test transaction environment over the real native DUT."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.bundle = LoadQueueRARBundle.from_dut(dut)
        self.ownership = PortOwnership(self.bundle)
        self.clock = dut.GetXClock()
        self.backend = XCommClockBackend(self.clock)
        self.driver = CycleInputDriver(
            self.clock, self.backend, self.bundle, self.ownership
        )
        self.monitor = make_sampling_monitor(self.clock, self.bundle)
        self.model = LoadQueueRARModel()
        self.checker = LoadQueueRARChecker(self.model)
        self.coverage = CoverageSampler()
        for group_id in GROUP_DEFS:
            self.coverage.group(group_id)
        self.coverage_observer = FunctionalCoverageObserver(self.coverage)
        self._execution: Optional[Execution] = None
        self._active = False
        self._ld_wb_ptr = LqPtr(0, 0)
        self._last_snapshot: Optional[CycleSnapshot] = None
        self._last_step_result: Optional[StepResult] = None
        self._snapshots: dict[int, CycleSnapshot] = {}
        self._snapshot_order: list[int] = []

    async def __aenter__(self) -> "LoadQueueRAREnv":
        if self._execution is not None:
            raise EnvironmentError("environment is already entered")
        execution = Execution(
            self.backend, drivers=[self.driver], monitors=[self.monitor]
        )
        try:
            await execution.__aenter__()
        except BaseException:
            try:
                self.driver.close()
            except Exception:
                pass
            self._execution = None
            raise
        self._execution = execution
        self._active = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self._active = False
        execution = self._execution
        self._execution = None
        if execution is not None:
            await execution.__aexit__(exc_type, exc, traceback)

    def idle_cycle(self, *, reset: int = 0) -> CycleInputs:
        """Return an idle cycle holding the current ldWbPtr level."""
        return CycleInputs(ld_wb_ptr=self._ld_wb_ptr, reset=reset)

    def _check_driven_inputs(
        self, snapshot: CycleSnapshot, cycle: CycleInputs
    ) -> None:
        expected = encode_cycle_inputs(cycle)
        mismatches = []
        for port in DRIVER_INPUT_PORTS:
            actual_value = snapshot.raw_inputs[port]
            if actual_value != expected[port]:
                mismatches.append((port, expected[port], actual_value))
        if mismatches:
            raise StimulusDeliveryError(
                f"cycle {snapshot.cycle} driven input mismatch: {mismatches[:8]}"
            )
        if snapshot.inputs != cycle:
            raise StimulusDeliveryError(
                f"cycle {snapshot.cycle} decoded inputs differ from intended CycleInputs"
            )

    async def step(self, cycle: CycleInputs) -> CycleSnapshot:
        """Drive one complete input cycle and check its same-edge snapshot."""
        if not self._active or self._execution is None:
            raise EnvNotActiveError("env.step requires an active async context")
        if not isinstance(cycle, CycleInputs):
            raise TypeError("env.step expects a CycleInputs transaction")
        await self.driver.send(cycle)
        transfer = await self.monitor.recv()
        snapshot = transfer.value
        if not isinstance(snapshot, CycleSnapshot):
            raise StimulusDeliveryError("monitor returned a non-snapshot value")
        self._check_driven_inputs(snapshot, cycle)
        pre_state = PreState.capture(self.model)
        result = self.checker.check_cycle(
            snapshot.inputs, snapshot.outputs, cycle=snapshot.cycle
        )
        self.coverage_observer.observe(
            snapshot=snapshot,
            result=result,
            pre=pre_state,
            pipeline_known=bool(self.model.pipeline_known),
        )
        self._ld_wb_ptr = cycle.ld_wb_ptr
        self._last_snapshot = snapshot
        self._last_step_result = result
        self._snapshots[snapshot.cycle] = snapshot
        self._snapshot_order.append(snapshot.cycle)
        while len(self._snapshot_order) > 4:
            old_cycle = self._snapshot_order.pop(0)
            self._snapshots.pop(old_cycle, None)
        return snapshot

    def _coerce_query(self, request: Any) -> QueryRequest:
        if isinstance(request, QueryRequest):
            return request
        if isinstance(request, Mapping):
            return QueryRequest.from_mapping(request)
        raise TransactionError(
            "query request must be a QueryRequest or an exact mapping"
        )

    def _coerce_ld_wb_ptr(self, value: Any) -> LqPtr:
        if isinstance(value, LqPtr):
            return value
        return LqPtr.from_mapping(value)

    def outstanding_responses(self) -> int:
        """Number of one-cycle responses still owed after the last sampled cycle."""
        return self.checker.pending_responses()

    async def issue_query(
        self,
        request: Any,
        *,
        lane: int = 0,
        ld_wb_ptr: Any = None,
        redirect: Any = None,
        release: Any = None,
        revoke_last: tuple[int, int, int] = (0, 0, 0),
        revoke_last_last: tuple[int, int, int] = (0, 0, 0),
        reset: int = 0,
    ) -> QueryReceipt:
        """Emit one query request on `lane` and return its acceptance receipt.

        Emission is driving req_valid on the sampling edge; handshake
        acceptance is req_valid && req_ready on that same edge.  Allocation
        acceptance and needEnqueue are reported separately from the
        independent model so non-needEnqueue fires are not mistaken for
        allocations.  The response is read with `receive_response` at the
        contract-defined one-cycle-delayed window.
        """
        if (
            isinstance(lane, bool)
            or not isinstance(lane, int)
            or not 0 <= lane < LANE_COUNT
        ):
            raise TransactionError(
                f"lane must be an integer in 0..{LANE_COUNT - 1}, got {lane!r}"
            )
        query = self._coerce_query(request)
        wb_ptr = (
            self._ld_wb_ptr
            if ld_wb_ptr is None
            else self._coerce_ld_wb_ptr(ld_wb_ptr)
        )
        redirect_value = redirect
        if redirect is not None and not isinstance(redirect, Redirect):
            redirect_value = Redirect.from_mapping(redirect)
        release_value = release
        if release is not None and not isinstance(release, Release):
            release_value = Release.from_mapping(release)
        queries: list[Optional[QueryRequest]] = [None, None, None]
        queries[lane] = query
        cycle = CycleInputs(
            queries=tuple(queries),
            revoke_last=revoke_last,
            revoke_last_last=revoke_last_last,
            redirect=redirect_value,
            release=release_value,
            ld_wb_ptr=wb_ptr,
            reset=reset,
        )
        snapshot = await self.step(cycle)
        result = self._last_step_result
        if result is None:
            raise EnvironmentError("issue_query did not record a model result")
        ready = snapshot.outputs.req_ready[lane]
        return QueryReceipt(
            lane=lane,
            request=query,
            cycle=snapshot.cycle,
            emitted=True,
            req_ready=ready,
            fired=bool(ready),
            need_enqueue=bool(result.need_enqueue[lane]),
            allocated=bool(result.accepted[lane]),
            snapshot=snapshot,
        )

    async def receive_response(
        self, receipt: QueryReceipt, *, timeout_cycles: int = 4
    ) -> QueryResponse:
        """Read the one-cycle-delayed response pulse for `receipt`.

        The response has no ready backpressure and is a single-cycle pulse at
        `receipt.cycle + 1`.  This method reads that contract window instead
        of polling for a convenient value and raises `ResponseContractError`
        when the pulse is absent or the window was already missed.
        """
        if not isinstance(receipt, QueryReceipt):
            raise TypeError("receive_response expects a QueryReceipt")
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be at least 1")
        target = receipt.cycle + 1
        snapshot = self._snapshots.get(target)
        if snapshot is None:
            last_cycle = (
                self._last_snapshot.cycle if self._last_snapshot is not None else -1
            )
            if last_cycle > target:
                raise ResponseContractError(
                    f"response window for cycle {receipt.cycle} (expected at "
                    f"cycle {target}) was missed by cycle {last_cycle}"
                )
            waited = 0
            while self._last_snapshot is None or self._last_snapshot.cycle < target:
                if waited >= timeout_cycles:
                    raise ResponseContractError(
                        f"lane {receipt.lane} response window cycle {target} not "
                        f"reached within {timeout_cycles} idle cycles"
                    )
                await self.step(self.idle_cycle())
                waited += 1
            snapshot = self._snapshots.get(target)
            if snapshot is None:
                raise ResponseContractError(
                    f"cycle {target} snapshot is not retained"
                )
        valid = snapshot.outputs.resp_valid[receipt.lane]
        if not valid:
            raise ResponseContractError(
                f"lane {receipt.lane} response missing at contract cycle {target} "
                f"(expected resp_valid=1 one cycle after emission at cycle "
                f"{receipt.cycle})"
            )
        return QueryResponse(
            lane=receipt.lane,
            request=receipt.request,
            cycle=target,
            valid=valid,
            nuke=snapshot.outputs.resp_nuke[receipt.lane],
            snapshot=snapshot,
        )

    async def reset(
        self, *, assert_cycles: int = 2, warmup_cycles: int = 4
    ) -> CycleSnapshot:
        """Drive async reset with idle inputs, release it, then warm up idle."""
        if assert_cycles < 2:
            raise ValueError("reset must be held for at least 2 cycles")
        if warmup_cycles < 2:
            raise ValueError(
                "warmup_cycles must be at least 2 to flush unreset pipeline registers"
            )
        snapshot: Optional[CycleSnapshot] = None
        self.model.pipeline_known = False
        for _ in range(assert_cycles):
            snapshot = await self.step(self.idle_cycle(reset=1))
        # The first post-reset idle cycle still drains unreset response/perf
        # pipeline values (OPEN-7); observe it without full pipeline credit.
        snapshot = await self.step(self.idle_cycle(reset=0))
        self.model.pipeline_known = True
        for _ in range(warmup_cycles - 1):
            snapshot = await self.step(self.idle_cycle(reset=0))
        assert snapshot is not None
        return snapshot

    async def finish(
        self, *, timeout_cycles: int = 40, observe_cycles: int = 2
    ) -> Any:
        """Settle already-committed one-cycle responses and observe idle cycles.

        Only idle cycles holding the current ldWbPtr level are issued; finish
        never fabricates responses, resets state, or clears obligations.
        """
        if timeout_cycles < 0:
            raise ValueError("timeout_cycles cannot be negative")
        if observe_cycles < 0:
            raise ValueError("observe_cycles cannot be negative")
        waited = 0
        while self.checker.pending_responses() > 0:
            if waited >= timeout_cycles:
                raise IncompleteObligationError(
                    f"finish: {self.checker.pending_responses()} response obligation(s) "
                    f"still pending after {waited} idle cycles"
                )
            await self.step(self.idle_cycle())
            waited += 1
        for _ in range(observe_cycles):
            await self.step(self.idle_cycle())
        if self.checker.pending_responses() != 0:
            raise IncompleteObligationError(
                "finish: response obligation appeared during observe cycles"
            )
        summary = self.checker.summary()
        self.coverage_observer.on_finish(summary)
        return summary


def create_env(dut: Any) -> LoadQueueRAREnv:
    """Factory used by the root conftest fixture."""
    return LoadQueueRAREnv(dut)


__all__ = [
    "BundleContractError",
    "CycleInputDriver",
    "CycleInputs",
    "CycleSnapshot",
    "DirectionError",
    "EnvNotActiveError",
    "EnvironmentError",
    "IncompleteObligationError",
    "LoadQueueRARBundle",
    "LoadQueueRARChecker",
    "LoadQueueRAREnv",
    "LoadQueueRARModel",
    "MissingPortError",
    "OutputSnapshot",
    "OwnershipError",
    "PortOwnership",
    "PORT_SPECS",
    "QueryReceipt",
    "QueryResponse",
    "ResponseContractError",
    "StimulusDeliveryError",
    "TransactionError",
    "UnknownPortError",
    "WidthError",
    "create_env",
]
