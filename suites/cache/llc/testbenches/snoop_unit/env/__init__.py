"""SnoopUnit transaction environment package.

The port wrapper is deliberately separate from the transaction model: inputs
and outputs are bound against the real Picker DUT with specification widths.

``SnoopUnitEnv`` owns exactly one ``Execution``/``XCommClockBackend`` pair for
one native DUT instance.  Each ``step`` drives a complete explicit input frame,
settles combinational logic, captures one immutable all-channel snapshot before
the rising edge, evaluates the independent reference model, samples the formal
coverage model from the same snapshot, runs the full-vector comparator and
per-UID ledger, and only then commits the single rising clock edge.
"""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AsyncExitStack

from toffee import Execution

from .backend import SnoopClockBackend as XCommClockBackend

from .bundle import (
    ACK_PINS,
    CONTROL_PINS,
    INPUT_WIDTHS,
    OUTPUT_WIDTHS,
    OUT_READY_PINS,
    REQUEST_PINS,
    RESP_INFO_PINS,
    PortContractError,
    PortWidthError,
    SnoopUnitBundles,
    bind_snoop_unit,
    readable_width,
    validate_port_contract,
)
from .checker import (
    SnoopUnitChecker,
    build_coverage_snapshot,
    compare_output_snapshot,
)
from .driver import SnoopUnitCycleDriver
from .monitor import SnoopUnitMonitor
from .oracle import ReferenceModel
from .transactions import (
    Ack,
    CycleFrame,
    CyclePrediction,
    CycleResult,
    CycleSnapshot,
    HandshakeEvent,
    IncompleteTransactionError,
    LedgerEntry,
    LedgerSummary,
    OutputSnapshot,
    Request,
    RespInfo,
    Response,
    SnoopUnitEnvironmentError,
    request_from_output,
    resp_info_table,
    zero_resp_info,
)


class SnoopUnitBinding:
    """Own the validated real-pin binding for one native DUT instance."""

    def __init__(self, dut, bundles: SnoopUnitBundles | None = None):
        self.dut = dut
        self.bundles = bundles if bundles is not None else bind_snoop_unit(dut)

    @property
    def inputs(self):
        return self.bundles.inputs

    @property
    def outputs(self):
        return self.bundles.outputs

    def drive(self, values):
        self.bundles.drive(values)

    def sample_outputs(self):
        return self.bundles.sample_outputs()


class SnoopUnitEnv:
    """Single-owner cycle-accurate transaction environment for one SnoopUnit.

    The environment never drives or polls physical pins from tests: callers use
    the transaction methods below.  One ``Execution`` with
    ``XCommClockBackend(dut.GetXClock())`` owns simulation timing for the whole
    lifetime of the fixture; no other path calls ``Step`` or ``RefreshComb``.
    """

    def __init__(
        self,
        dut,
        coverage=None,
        ut_check=None,
        *,
        capture_functional: bool = True,
    ):
        self.dut = dut
        self.binding = SnoopUnitBinding(dut)
        self.bundles = self.binding.bundles
        self.coverage = coverage
        self.ut_check = ut_check
        self.capture_functional = bool(capture_functional and coverage is not None)
        self.driver = SnoopUnitCycleDriver(dut, self.bundles)
        self.monitor = SnoopUnitMonitor(self.bundles)
        self.oracle = ReferenceModel()
        self.checker = SnoopUnitChecker()
        self.results: list[CycleResult] = []
        self.cycle_index = 0
        self._stack: AsyncExitStack | None = None
        self._backend = None
        self._execution: Execution | None = None
        self._closed = False

    @property
    def clock(self):
        """The one real clock pin owned by the Execution backend."""
        return self.dut.clock

    @property
    def backend(self):
        return self._backend

    @property
    def execution(self) -> Execution | None:
        return self._execution

    @property
    def is_open(self) -> bool:
        return self._execution is not None

    @property
    def handshakes(self) -> tuple[HandshakeEvent, ...]:
        """Every observed physical output fire (``valid & ready``)."""
        return tuple(self.checker.observed_handshakes)

    def latest(self) -> CycleResult | None:
        return self.results[-1] if self.results else None

    def accepted_results(self) -> list[CycleResult]:
        """Cycles where hardware retained the offered input (bypass or buffer)."""
        return [result for result in self.results if result.prediction.input_accepted]

    def response_results(self) -> list[CycleResult]:
        return [result for result in self.results if result.handshake is not None]

    def ledger_summary(self) -> LedgerSummary:
        return self.checker.ledger_summary()

    def ledger_entries(self) -> tuple[LedgerEntry, ...]:
        """Per-identity offered/accepted/completed/cancelled/outstanding ledger."""
        return tuple(
            sorted(self.checker.entries.values(), key=lambda entry: entry.uid)
        )

    def outstanding_uids(self) -> tuple[int, ...]:
        """UIDs accepted by hardware but not yet completed or cancelled."""
        return self.checker.ledger_summary().outstanding_uids

    def oracle_summary(self) -> LedgerSummary:
        return self.oracle.ledger_summary()

    async def open(self) -> "SnoopUnitEnv":
        """Create the single backend/Execution owner and prepare safe inputs."""
        if self._closed:
            raise SnoopUnitEnvironmentError(
                "environment was closed and cannot be reopened"
            )
        if self._execution is not None:
            raise SnoopUnitEnvironmentError("environment is already open")
        if not getattr(self.dut, "_snoop_unit_clock_initialized", False):
            self.dut.InitClock("clock")
            setattr(self.dut, "_snoop_unit_clock_initialized", True)

        backend = XCommClockBackend(self.dut.GetXClock())
        stack = AsyncExitStack()
        try:
            await stack.__aenter__()
            execution = Execution(backend)
            await stack.enter_async_context(execution)
            self.driver.configure()
        except BaseException:
            try:
                await stack.aclose()
            finally:
                backend.close()
            raise
        self._stack = stack
        self._backend = backend
        self._execution = execution
        return self

    async def close(self) -> None:
        """Release Execution/components first, then the backend, exactly once."""
        if self._closed:
            return
        self._closed = True
        stack, backend = self._stack, self._backend
        self._stack = None
        self._backend = None
        self._execution = None
        try:
            if stack is not None:
                await stack.aclose()
        finally:
            if backend is not None:
                backend.close()

    async def __aenter__(self) -> "SnoopUnitEnv":
        return await self.open()

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        await self.close()
        return False

    def _require_open(self) -> None:
        if self._execution is None:
            raise SnoopUnitEnvironmentError(
                "environment is not open; use the env fixture or await env.open()"
            )

    async def step(self, frame: CycleFrame) -> CycleResult:
        """Drive one full frame, compare before the edge, then commit one edge."""
        self._require_open()
        if not isinstance(frame, CycleFrame):
            raise TypeError(
                f"frame must be a CycleFrame, got {type(frame).__name__}"
            )
        cycle_index = self.cycle_index

        await self.driver.begin_cycle()
        self.driver.drive_frame(frame)
        await self.driver.settle()

        snapshot = self.monitor.capture()
        observed_frame = snapshot.frame
        if observed_frame != frame:
            raise SnoopUnitEnvironmentError(
                f"cycle {cycle_index}: sampled input frame differs from driven frame"
            )

        prediction = self.oracle.process_cycle(observed_frame, cycle_index)

        # Coverage classification must never block the full-value comparison.
        coverage_error: Exception | None = None
        coverage_snapshot: dict[str, object] | None = None
        try:
            coverage_snapshot = build_coverage_snapshot(snapshot, prediction)
            if self.capture_functional and self.coverage is not None:
                self.coverage.sample_cycle(coverage_snapshot)
        except Exception as error:
            coverage_error = error

        handshake = self.checker.observe(
            cycle_index, snapshot, prediction, coverage_snapshot
        )
        if coverage_error is not None:
            raise SnoopUnitEnvironmentError(
                f"cycle {cycle_index}: coverage sampling failed: {coverage_error!r}"
            ) from coverage_error

        result = CycleResult(
            cycle_index=cycle_index,
            frame=observed_frame,
            snapshot=snapshot,
            prediction=prediction,
            actual_output=snapshot.outputs,
            handshake=handshake,
        )
        self.results.append(result)
        self.cycle_index += 1

        await self.driver.commit()
        return result

    async def reset(self, cycles: int = 1) -> list[CycleResult]:
        """Assert the asynchronous active-high reset for ``cycles`` cycles."""
        if cycles < 1:
            raise ValueError("reset requires at least one cycle")
        return [await self.step(CycleFrame(reset=1)) for _ in range(cycles)]

    async def cycle(
        self,
        request: Request | None = None,
        *,
        out_ready: int = 0,
        resp_info: Mapping[int, RespInfo] | tuple[RespInfo, ...] | None = None,
        ack: Ack | None = None,
        reset: int = 0,
    ) -> CycleResult:
        """Drive one complete cycle from specification-level transaction values."""
        if resp_info is None:
            table = zero_resp_info()
        elif isinstance(resp_info, Mapping):
            table = resp_info_table(resp_info)
        else:
            table = tuple(resp_info)
            if len(table) != 16:
                raise ValueError(
                    f"resp_info must have 16 entries, got {len(table)}"
                )
        frame = CycleFrame(
            reset=reset,
            valid=int(request is not None),
            request=request if request is not None else Request(),
            out_ready=out_ready,
            resp_info=table,
            ack=ack if ack is not None else Ack(),
        )
        return await self.step(frame)

    async def offer(
        self,
        request: Request,
        *,
        out_ready: int,
        resp_info: Mapping[int, RespInfo] | tuple[RespInfo, ...] | None = None,
        ack: Ack | None = None,
    ) -> CycleResult:
        """Present one request for a single cycle (there is no input ready)."""
        return await self.cycle(
            request, out_ready=out_ready, resp_info=resp_info, ack=ack
        )

    async def receive(
        self, *, timeout_cycles: int = 16
    ) -> Response:
        """Wait (bounded) for the next output response and return it.

        Drives ``io_out_ready=1`` idle cycles and returns the first real
        output handshake as an immutable ``Response`` recording the sampled
        output widths.  Raises if no response arrives within ``timeout_cycles``;
        the wait is never extended to hide a missing or mis-timed response.
        """
        if timeout_cycles < 1:
            raise ValueError("receive requires timeout_cycles >= 1")
        for _ in range(timeout_cycles):
            result = await self.idle(out_ready=1)
            if result.response is not None:
                return result.response
        raise SnoopUnitEnvironmentError(
            f"no output response within {timeout_cycles} idle cycle(s)"
        )

    async def idle(
        self,
        *,
        out_ready: int = 0,
        resp_info: Mapping[int, RespInfo] | tuple[RespInfo, ...] | None = None,
        ack: Ack | None = None,
    ) -> CycleResult:
        """Present an idle cycle while keeping sideband channels explicit."""
        return await self.cycle(
            None, out_ready=out_ready, resp_info=resp_info, ack=ack
        )

    async def drain(
        self,
        cycles: int = 1,
        *,
        resp_info: Mapping[int, RespInfo] | tuple[RespInfo, ...] | None = None,
        ack: Ack | None = None,
    ) -> list[CycleResult]:
        """Run idle cycles with ``io_out_ready=1`` to issue buffered entries."""
        if cycles < 1:
            raise ValueError("drain requires at least one cycle")
        return [
            await self.idle(out_ready=1, resp_info=resp_info, ack=ack)
            for _ in range(cycles)
        ]

    def compare(self, matrix_id: str, *, expected, actual) -> None:
        """Compare one behavior-matrix result through the platform ``ut_check``."""
        if self.ut_check is None:
            raise SnoopUnitEnvironmentError(
                "ut_check fixture is not attached to this environment"
            )
        self.ut_check(matrix_id, expected=expected, actual=actual)

    async def finish(self, *, allow_outstanding: bool = False) -> LedgerSummary:
        """Verify ledger consistency and report unresolved obligations.

        ``finish`` never inserts responses, resets the DUT, or drives extra
        cycles: callers must settle accepted work explicitly.
        """
        self._require_open()
        summary = self.checker.ledger_summary()
        oracle_summary = self.oracle.ledger_summary()
        if summary != oracle_summary:
            raise SnoopUnitEnvironmentError(
                f"checker/oracle ledger disagreement: checker={summary!r}, "
                f"oracle={oracle_summary!r}"
            )
        if summary.outstanding and not allow_outstanding:
            raise IncompleteTransactionError(
                "accepted SnoopUnit requests remain outstanding at finish: "
                f"{summary.outstanding_uids}"
            )
        return summary


__all__ = [
    "ACK_PINS",
    "CONTROL_PINS",
    "INPUT_WIDTHS",
    "OUTPUT_WIDTHS",
    "OUT_READY_PINS",
    "REQUEST_PINS",
    "RESP_INFO_PINS",
    "PortContractError",
    "PortWidthError",
    "SnoopUnitBinding",
    "SnoopUnitBundles",
    "SnoopUnitChecker",
    "SnoopUnitEnv",
    "SnoopUnitEnvironmentError",
    "SnoopUnitMonitor",
    "SnoopUnitCycleDriver",
    "ReferenceModel",
    "Ack",
    "CycleFrame",
    "CyclePrediction",
    "CycleResult",
    "CycleSnapshot",
    "HandshakeEvent",
    "IncompleteTransactionError",
    "LedgerEntry",
    "LedgerSummary",
    "OutputSnapshot",
    "Request",
    "RespInfo",
    "Response",
    "bind_snoop_unit",
    "build_coverage_snapshot",
    "compare_output_snapshot",
    "readable_width",
    "request_from_output",
    "resp_info_table",
    "validate_port_contract",
    "zero_resp_info",
]
