"""MissTrack transaction environment: Execution, driver, monitor and checker.

The environment owns one real native MissTrack DUT, one XCommClockBackend and
one Execution.  Execution is the only time-advancing owner; tests call the
transaction API on MissTrackEnv and never touch physical pins or call Step().
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toffee import CombStable, Execution, XCommClockBackend

from checker import (
    CycleChecker,
    CycleCheckError,
    MissTrackReferenceModel,
    OutstandingObligationError,
)
from env.bundle import MissTrackBundle, OWNER_PORTS
from env.coverage_sampler import CoverageSampler
from env.driver import MissTrackInputDriver
from env.monitor import MissTrackMonitor
from transactions import (
    ClearTxn,
    CycleInput,
    CycleSnapshot,
    InstallTxn,
    InvalidateTxn,
    QueryTxn,
    S2TrainTxn,
    Transaction,
    transaction_to_cycle_input,
)


class DriverBindingError(AssertionError):
    """The snapshot taken at the edge did not match the requested transaction."""


@dataclass(frozen=True)
class CycleResult:
    """One rising-edge transaction with explicit lifecycle fields.

    offered: validated request emitted before the edge.
    accepted: input snapshot actually sampled at the rising edge (equals
        offered; DriverBindingError guards the binding).
    response: io_spec_0..2 observed at this edge for queries accepted on the
        previous edge (combinationally gated by this edge's clear).
    settled_lanes: query obligations closed by this response comparison.
    accepted_query_lanes: new s0 queries accepted at this edge whose response
        is due at the next edge.
    """

    snapshot: CycleSnapshot
    expected: tuple[tuple[int, int, int], ...]
    offered: CycleInput
    accepted: CycleInput
    response: tuple[int, int, int]
    settled_lanes: tuple[int, ...]
    accepted_query_lanes: tuple[int, ...]


class MissTrackEnv:
    """Single-DUT transaction environment for MissTrack."""

    def __init__(self, dut) -> None:
        self.dut = dut
        self.bundle = MissTrackBundle.bind_dut(dut)
        # Claim every real pin under its declared unique owner before starting
        # any component.  The composite input driver implements the five
        # logical input channels; clock/reset/spec owners remain explicit.
        for owner in OWNER_PORTS:
            self.bundle.claim_default_owner(owner)
        if self.bundle.unclaimed_ports():
            raise AssertionError(
                f"unclaimed MissTrack pins: {self.bundle.unclaimed_ports()}"
            )
        self.driver = MissTrackInputDriver(self.bundle)
        self.monitor = MissTrackMonitor(self.bundle)
        self.model = MissTrackReferenceModel()
        self.checker = CycleChecker(self.model)
        self.coverage = CoverageSampler()
        self.backend = XCommClockBackend(dut.GetXClock())
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        self._started = False
        self._closed = False
        self.async_reset_checks = 0

    # -- lifecycle --------------------------------------------------------
    async def start(self) -> "MissTrackEnv":
        if self._started:
            raise RuntimeError("environment already started")
        await self.execution.__aenter__()
        self._started = True
        return self

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            if self._started:
                await self.execution.__aexit__(None, None, None)
                self._started = False
        finally:
            close = getattr(self.backend, "close", None)
            if callable(close):
                close()

    async def __aenter__(self) -> "MissTrackEnv":
        return await self.start()

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.close()

    # -- core cycle transaction ------------------------------------------
    async def step(self, cycle_input: CycleInput) -> CycleResult:
        if not isinstance(cycle_input, CycleInput):
            raise TypeError(
                f"step expects CycleInput, got {type(cycle_input).__name__}"
            )
        if not self._started:
            raise RuntimeError("environment is not started")
        await self.driver.send(cycle_input)
        transfer = await self.monitor.recv()
        snapshot = transfer.value
        if not isinstance(snapshot, CycleSnapshot):
            raise DriverBindingError(f"monitor returned unexpected snapshot {snapshot!r}")
        if snapshot.inputs != cycle_input:
            raise DriverBindingError(
                "sampled input snapshot disagrees with requested CycleInput; "
                f"requested=({cycle_input.summary()}) "
                f"sampled=({snapshot.inputs.summary()})"
            )
        expected = self.checker.check_and_advance(snapshot)
        if self.checker.last_trace is not None:
            self.coverage.sample_cycle(self.checker.last_trace)
        return CycleResult(
            snapshot=snapshot,
            expected=expected,
            offered=cycle_input,
            accepted=snapshot.inputs,
            response=snapshot.spec,
            settled_lanes=self.checker.last_settled_lanes,
            accepted_query_lanes=self.checker.last_accepted_lanes,
        )

    async def cycle(self, cycle_input: CycleInput | None = None, **kwargs: Any) -> CycleResult:
        if cycle_input is not None and kwargs:
            raise TypeError("pass either CycleInput or keyword fields, not both")
        if cycle_input is None:
            cycle_input = CycleInput(**kwargs)
        return await self.step(cycle_input)

    async def idle(self, cycles: int = 1) -> tuple[CycleResult, ...]:
        if cycles < 0:
            raise ValueError("cycles must be non-negative")
        return tuple([await self.step(CycleInput()) for _ in range(cycles)])

    async def reset(self, cycles: int = 1) -> tuple[CycleResult, ...]:
        """Hold asynchronous reset high for the requested number of edges."""
        if cycles <= 0:
            raise ValueError("reset cycles must be positive")
        return tuple(
            [await self.step(CycleInput(reset=1)) for _ in range(cycles)]
        )

    async def offer(self, transaction: Transaction) -> CycleResult:
        """Emit one strict legal transaction and return its acceptance result."""
        cycle_input = transaction_to_cycle_input(transaction)
        return await self.step(cycle_input)

    async def install(self, vaddr: int, way: int = 0b0001) -> CycleResult:
        return await self.offer(InstallTxn(vaddr=vaddr, way=way))

    async def query(self, lane: int, vaddr: int) -> CycleResult:
        return await self.offer(QueryTxn(lane=lane, vaddr=vaddr))

    async def train(self, lane: int, vaddr: int, way: int) -> CycleResult:
        return await self.offer(S2TrainTxn(lane=lane, vaddr=vaddr, way=way))

    async def invalidate(self, idx: int, way: int) -> CycleResult:
        return await self.offer(InvalidateTxn(idx=idx, way=way))

    async def clear(self) -> CycleResult:
        return await self.offer(ClearTxn())

    async def receive(
        self, *, expect_lanes: tuple[int, ...] | None = None
    ) -> CycleResult:
        """Observe one idle edge to receive and settle pending query responses.

        This is the explicit response/completion step: it never emits a new
        request or resets state.  The checker compares the t+1 io_spec for
        every query accepted at the previous edge; settled_lanes confirms
        which query obligations were closed.
        """
        pending = self.checker.outstanding_queries()
        if expect_lanes is not None:
            expected_lanes = tuple(expect_lanes)
            if pending != expected_lanes:
                raise AssertionError(
                    f"pending query lanes {pending} do not match expected "
                    f"{expected_lanes}"
                )
        result = await self.step(CycleInput())
        if result.settled_lanes != pending:
            raise AssertionError(
                f"query settlement mismatch: pending={pending}, "
                f"settled={result.settled_lanes}"
            )
        return result

    async def settle(self, *, max_cycles: int = 1) -> tuple[CycleResult, ...]:
        """Drive bounded idle edges until all pending query obligations close."""
        if max_cycles <= 0:
            raise ValueError("max_cycles must be positive")
        results: list[CycleResult] = []
        while self.checker.outstanding_queries():
            if len(results) >= max_cycles:
                raise OutstandingObligationError(
                    "query obligations still pending after "
                    f"{max_cycles} idle cycle(s): "
                    f"lanes={self.checker.outstanding_queries()}"
                )
            results.append(await self.receive())
        return tuple(results)

    # -- asynchronous reset observation ----------------------------------
    def _live_inputs(self) -> CycleInput:
        b = self.bundle
        return CycleInput(
            reset=b.reset.value,
            clear=b.clear.value,
            s0_valid=tuple(b.loads[lane].s0.valid.value for lane in range(3)),
            s0_vaddr=tuple(b.loads[lane].s0.vaddr.value for lane in range(3)),
            s2_valid=tuple(b.loads[lane].s2.valid.value for lane in range(3)),
            s2_vaddr=tuple(b.loads[lane].s2.bits.vaddr.value for lane in range(3)),
            s2_way=tuple(b.loads[lane].s2.bits.way.value for lane in range(3)),
            install_valid=b.install.valid.value,
            install_vaddr=b.install.bits.vaddr.value,
            install_way=b.install.bits.way.value,
            invalidate_valid=b.invalidate.valid.value,
            invalidate_idx=b.invalidate.bits.idx.value,
            invalidate_way=b.invalidate.bits.way.value,
        )

    def _quiesce_event_inputs(self) -> list[tuple[Any, bool]]:
        """Drive all event-enabling inputs to zero without advancing the clock.

        The single-cycle driver leaves the last transaction on the pins until
        the next edge.  A reset pulse must not let a stale install/training
        re-fire while reset is released, so clear every enabler immediately
        and restore each pin's original write mode afterwards.
        """
        b = self.bundle
        pins = [
            b.clear,
            b.install.valid,
            b.invalidate.valid,
        ]
        pins.extend(b.loads[lane].s0.valid for lane in range(3))
        pins.extend(b.loads[lane].s2.valid for lane in range(3))
        saved: list[tuple[Any, bool]] = []
        for pin in pins:
            was_imm = bool(getattr(pin, "IsImmWrite", lambda: False)())
            saved.append((pin, was_imm))
            if not was_imm:
                # Clear any queued rise-write value first, then apply zero now.
                pin.value = 0
                pin.AsImmWrite()
            pin.value = 0
        return saved

    @staticmethod
    def _restore_input_modes(saved: list[tuple[Any, bool]]) -> None:
        for pin, was_imm in saved:
            if not was_imm:
                pin.AsRiseWrite()

    async def async_reset_pulse(self) -> CycleSnapshot:
        """Assert reset high without a clock edge, check outputs and release."""
        if not self._started:
            raise RuntimeError("environment is not started")
        reset_pin = self.bundle.reset
        was_imm = bool(getattr(reset_pin, "IsImmWrite", lambda: False)())
        if not was_imm:
            reset_pin.AsImmWrite()
        saved_modes: list[tuple[Any, bool]] = []
        try:
            reset_pin.value = 1
            await CombStable(self.bundle.clock)
            # Keep the async reset asserted while clearing stale event inputs
            # left on the pins by the previous edge.
            saved_modes = self._quiesce_event_inputs()
            inputs = self._live_inputs()
            spec = tuple(self.bundle.spec[lane].value for lane in range(3))
            expected = self.model.expected_outputs(inputs)
            if spec not in expected:
                raise CycleCheckError(
                    f"async reset assertion output mismatch: expected {sorted(expected)}, "
                    f"actual={spec}"
                )
            pre_states = self.checker.model.states
            self.model.async_reset()
            self.checker.pending_query_lanes = ()
            self.checker.pending_query_info = {}
            self.checker._history_s0_valid = []
            self.async_reset_checks += 1
            snapshot = CycleSnapshot(inputs=inputs, spec=spec, tick=None, phase="comb_async_reset")
            self.coverage.sample_async_reset(snapshot, pre_states)
            reset_pin.value = 0
            await CombStable(self.bundle.clock)
            return snapshot
        finally:
            self._restore_input_modes(saved_modes)
            if not was_imm:
                reset_pin.AsRiseWrite()

    # -- completion -------------------------------------------------------
    async def finish(self, *, timeout_cycles: int = 100, observe_cycles: int = 0) -> dict[str, Any]:
        """Settle pending query responses, then verify balanced obligations.

        observe_cycles>0 drives idle observation edges (no new requests, no
        reset) so a response from the last requested query is actually
        observed and compared.  finish never invents queries or resets state.
        """
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        for _ in range(observe_cycles):
            # Explicit tail observation edges still compare any extra output.
            await self.step(CycleInput())
        summary = self.checker.finish(
            timeout_cycles=timeout_cycles, observe_cycles=observe_cycles
        )
        summary["async_reset_checks"] = self.async_reset_checks
        return summary
