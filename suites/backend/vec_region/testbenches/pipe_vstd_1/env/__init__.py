"""Transaction environment for the IssuePipeVstd_1 native DUT.

Responsibilities
----------------
* ``bundle``    : validated mapping of every real exported port with unique
                  ownership (see :mod:`env.bundle`);
* ``driver``    : one driver owns every non-reset input pin and advances only
                  through the Toffee reactor;
* ``monitor``   : one sampling monitor captures all output channels on the same
                  rising edge as an immutable snapshot;
* ``checker``   : independent input-history ledger and response comparison;
* ``coverage``  : the nine formal coverage groups, registered on the same
                  Execution sampling edge;
* ``lifecycle`` : one Execution owns the single timing advancer, one reset API,
                  and deterministic teardown (Execution -> backend -> DUT).

The root ``conftest.py`` is the only fixture registration point; tests use this
environment instead of raw pins or ``Step``.

Transaction API (request lifecycle)
-----------------------------------
* :meth:`IssuePipeVstd_1Env.offer`  - emit one legal issue0 *request* and return
  a :class:`~env.transactions.TransactionHandle`.  There is no ``ready``: a
  valid request is *implicitly accepted* on the next rising edge, so the handle
  starts in the ``accepted`` state.  A handle left ``accepted`` is an explicit
  unfinished completion obligation, never a silent pass.
* :meth:`IssuePipeVstd_1Env.receive` - return the bounded ex0 *response*
  (:class:`~env.transactions.CompletionEvent`) for the oldest outstanding
  request.  The caller cannot poll until the value matches; the checker has
  already compared the same-edge snapshot against the independent history.
* :meth:`IssuePipeVstd_1Env.settle` - drive idle cycles until every accepted
  request completed, then run the completion obligation (never fabricate a
  response or reset to clear the ledger).
* :meth:`IssuePipeVstd_1Env.finish` - settle the ledger without advancing time.

All methods advance timing only through the single reactor-owned Execution; no
test touches a physical pin or calls an extra ``Step`` inside the Execution.
"""

from __future__ import annotations

import importlib.util
from collections import deque
from pathlib import Path

from toffee import Execution, XCommClockBackend

from .bundle import (
    CHANNELS,
    CHANNELS_BY_NAME,
    INPUT_CHANNELS,
    OUTPUT_CHANNELS,
    BundleContractError,
    ClaimConflictError,
    DirectionMismatchError,
    DuplicateClaimError,
    IssuePipeVstd_1Bundles,
    MissingPortError,
    PortOwnership,
    UnboundPortError,
    WidthMismatchError,
    bind_channel,
    claimed_ports,
    validate_channel,
    validate_port_contract,
)
from .checker import (
    CheckerError,
    CheckerStepResult,
    IssuePipeVstd_1Checker,
    UnsupportedFlowControl,
    flush_same_entry_hit,
    is0_failure,
)
from .driver import InputFrameDriver
from .monitor import make_output_monitor
from .transactions import (
    API_TRACEABILITY,
    IDLE_FRAME,
    CompletionEvent,
    FieldRangeError,
    FlushSpec,
    IllegalCombinationError,
    InputFrame,
    Is0Ctrl,
    MissingFieldError,
    OutputSnapshot,
    ResponseTimeoutError,
    TransactionContractError,
    TransactionHandle,
    Uop,
    UnknownFieldError,
    WritebackBus,
    expected_ex0_control,
    expected_read_port,
    expected_wakeup,
    expected_writeback,
    minimal_legal_uop,
    snapshot_from_bundles,
)


_COVERAGE_MODULE = None


def _coverage_module():
    """Load the project coverage model by path (avoids the SDK ``coverage`` name)."""

    global _COVERAGE_MODULE
    if _COVERAGE_MODULE is None:
        path = Path(__file__).resolve().parent.parent / "coverage.py"
        spec = importlib.util.spec_from_file_location("issuepipevstd1_coverage_model", path)
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load coverage model from {path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _COVERAGE_MODULE = module
    return _COVERAGE_MODULE


class IssuePipeVstd_1Env:
    """Bind one native IssuePipeVstd_1 instance and own the transaction chain."""

    def __init__(self, dut):
        self.dut = dut
        self.finished = False
        self.bundles = IssuePipeVstd_1Bundles(dut)
        self.checker = IssuePipeVstd_1Checker()
        self.backend = None
        self.execution = None
        self.driver = None
        self.monitor = None
        self.cycle_index = 0
        self.current_frame = IDLE_FRAME
        self.pending: deque[TransactionHandle] = deque()
        self.completions: deque[CompletionEvent] = deque()
        self._handles: dict[int, TransactionHandle] = {}
        self._next_seq = 0
        self.emitted_count = 0
        self.accepted_count = 0
        self.last_step_result: CheckerStepResult | None = None

    async def __aenter__(self) -> "IssuePipeVstd_1Env":
        input_bundles = {
            name: self.bundles.inputs[name]
            for name in self.bundles.inputs
            if name != "timing"
        }
        self.driver = InputFrameDriver(self.dut.clock, input_bundles, idle=IDLE_FRAME)
        self.monitor = make_output_monitor(self.dut, self.bundles.outputs)
        self.backend = XCommClockBackend(self.dut.GetXClock())
        # A waveform/trace build may expose a backend clock object that is not
        # the same wrapper as ``dut.clock``; coverage sampling must use the
        # backend-owned clock or the reactor rejects the group.
        coverage = _coverage_module().formal_groups(self.dut, clock=self.backend.clock)
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            coverage=coverage,
        )
        await self.execution.__aenter__()
        self.driver.prime(IDLE_FRAME)
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        # Execution closes coverage, monitor, driver, then the backend.  The DUT
        # itself is released by the root fixture, so this never resets or steps.
        await self.execution.__aexit__(exc_type, exc, traceback)
        self.finished = True

    # -- input-frame boundary ---------------------------------------------
    def _validate_frame(self, frame: InputFrame) -> None:
        """Reject unknown/missing channels or fields before touching any pin.

        The driver would fail on a missing bundle value anyway; this check makes
        the failure an explicit contract error at the API boundary and ensures no
        partial edge is emitted for a malformed frame.
        """

        if not isinstance(frame, InputFrame):
            raise TransactionContractError(
                f"frame must be an InputFrame, got {type(frame).__name__}"
            )
        values = frame.channel_values()
        bundles = self.driver.bundles
        missing_channels = sorted(set(bundles) - set(values))
        unknown_channels = sorted(set(values) - set(bundles))
        if missing_channels:
            raise MissingFieldError(f"frame is missing input channel(s) {missing_channels}")
        if unknown_channels:
            raise UnknownFieldError(f"frame has unknown input channel(s) {unknown_channels}")
        for name, bundle in bundles.items():
            expected_fields = {leaf.rsplit(".", 1)[-1] for leaf, _ in bundle.leaves()}
            supplied = set(values[name])
            missing = sorted(expected_fields - supplied)
            unknown = sorted(supplied - expected_fields)
            if missing or unknown:
                raise TransactionContractError(
                    f"channel {name!r} field mismatch: missing={missing} unknown={unknown}"
                )

    # -- one reactor edge --------------------------------------------------
    async def _edge(self, frame: InputFrame) -> OutputSnapshot:
        await self.driver.cycle(frame, count=1)
        transfer = await self.monitor.recv()
        return transfer.value

    async def step(self, frame: InputFrame | None = None) -> OutputSnapshot:
        """Emit one frame on one rising edge and check the same-edge snapshot.

        This low-level call keeps the request/response ledger of the explicit
        API: an emitted valid frame becomes an accepted handle, and an observed
        ``out_ex0_valid`` closes the oldest handle and queues a response event.
        """

        frame = IDLE_FRAME if frame is None else frame
        self._validate_frame(frame)
        snapshot = await self._edge(frame)
        result = self.checker.step(frame, snapshot, self.cycle_index)

        for entry in result.dropped:
            handle = self._handles.get(entry.seq)
            if handle is not None and handle.state == "accepted":
                handle.state = "dropped"
                try:
                    self.pending.remove(handle)
                except ValueError:
                    pass

        if result.completed is not None:
            entry = result.completed
            handle = self._handles.get(entry.seq)
            accept_cycle = handle.accept_cycle if handle is not None else self.cycle_index
            event = CompletionEvent(
                seq=entry.seq,
                uid=entry.uop.uid,
                uop=entry.uop,
                accept_cycle=accept_cycle,
                complete_cycle=self.cycle_index,
                snapshot=snapshot,
                writeback=bool(snapshot.rob_wb["valid"]),
            )
            if handle is not None:
                handle.state = "completed"
                handle.completion_cycle = self.cycle_index
                handle.completion = event
                try:
                    self.pending.remove(handle)
                except ValueError:
                    pass
            self.completions.append(event)

        new_entry = result.accepted if result.accepted is not None else result.ingress_dropped
        if new_entry is not None:
            handle = TransactionHandle(
                seq=new_entry.seq,
                uop=new_entry.uop,
                accept_cycle=self.cycle_index,
            )
            self._handles[new_entry.seq] = handle
            self.emitted_count += 1
            if result.accepted is not None:
                self.accepted_count += 1
                self.pending.append(handle)
            else:
                handle.state = "dropped"

        self.cycle_index += 1
        self.current_frame = frame
        self.last_step_result = result
        return snapshot

    # -- explicit request lifecycle ---------------------------------------
    async def offer(
        self,
        uop: Uop,
        *,
        flush: FlushSpec | None = None,
        is0_ctrl: Is0Ctrl | None = None,
        vp_rd_data: int = 0,
        writeback: WritebackBus | None = None,
    ) -> TransactionHandle:
        """Emit one issue0 request and return its implicit-acceptance handle.

        The payload is validated by :class:`~env.transactions.Uop` at
        construction.  No physical pin is written directly: the frame goes
        through the single driver and the one reactor edge owned by the
        Execution.  Acceptance is implicit (``issue0.valid`` only), so the
        returned handle is already ``accepted``; completion is a separate event.
        """

        if not isinstance(uop, Uop):
            raise TransactionContractError(f"offer expects a Uop, got {type(uop).__name__}")
        frame = InputFrame(
            uop=uop,
            flush=FlushSpec() if flush is None else flush,
            is0_ctrl=Is0Ctrl() if is0_ctrl is None else is0_ctrl,
            vp_rd_data=vp_rd_data,
            writeback=WritebackBus() if writeback is None else writeback,
        )
        await self.step(frame)
        result = self.last_step_result
        entry = result.accepted if result is not None and result.accepted is not None else None
        if entry is None and result is not None:
            entry = result.ingress_dropped
        if entry is None:
            raise TransactionContractError("offer did not produce a tracked transaction entry")
        return self._handles[entry.seq]

    async def emit(self, uop: Uop, **context) -> TransactionHandle:
        """Alias of :meth:`offer` that names only the emission event."""

        return await self.offer(uop, **context)

    async def receive(self, timeout_cycles: int = 16) -> CompletionEvent:
        """Return the oldest ex0 response, advancing idle cycles as needed.

        The window is bounded; a missing response raises
        :class:`~env.transactions.ResponseTimeoutError` and is never backfilled.
        """

        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        if self.completions:
            return self.completions.popleft()
        for _ in range(timeout_cycles):
            await self.step(IDLE_FRAME)
            if self.completions:
                return self.completions.popleft()
        raise ResponseTimeoutError(
            f"no completion response within {timeout_cycles} idle cycles "
            f"(outstanding={len(self.pending)}, accepted={self.accepted_count})"
        )

    async def settle(self, timeout_cycles: int = 32, observe_cycles: int = 1) -> dict[str, int]:
        """Drain accepted requests with a bounded window and settle the ledger."""

        for _ in range(timeout_cycles):
            if not self.pending:
                break
            await self.step(IDLE_FRAME)
        if self.pending:
            raise ResponseTimeoutError(
                f"{len(self.pending)} accepted request(s) still outstanding after "
                f"{timeout_cycles} idle cycles"
            )
        for _ in range(max(0, observe_cycles)):
            await self.step(IDLE_FRAME)
        return self.finish()

    async def idle(self, cycles: int = 1) -> None:
        """Drive ``cycles`` bubble frames (``issue0.valid`` low)."""

        for _ in range(cycles):
            await self.step(IDLE_FRAME)

    async def reset(self, cycles: int = 2) -> None:
        """Apply the asynchronous active-high reset through the reactor only.

        This is a scenario-level reset; the fixture already releases reset once
        before entering the Execution.  The reset edges are consumed, not fed to
        the checker, and the checker ledger starts empty at cycle 0.
        """

        self.dut.reset.value = 1
        try:
            for _ in range(cycles):
                await self._edge(IDLE_FRAME)
        finally:
            self.dut.reset.value = 0
        await self._edge(IDLE_FRAME)
        self.checker.reset()
        self.pending.clear()
        self.completions.clear()
        self._handles.clear()
        self._next_seq = 0
        self.emitted_count = 0
        self.accepted_count = 0
        self.cycle_index = 0
        self.current_frame = IDLE_FRAME
        self.last_step_result = None

    def finish(self) -> dict[str, int]:
        """Validate that every accepted uop completed; never fabricates responses."""

        counts = self.checker.finish()
        self.finished = True
        return counts

    # -- introspection -----------------------------------------------------
    @property
    def outstanding(self) -> tuple[TransactionHandle, ...]:
        return tuple(self.pending)

    @property
    def traceability(self):
        """Method -> scenario -> checkpoint map for the basic transaction API."""

        return API_TRACEABILITY


__all__ = [
    "API_TRACEABILITY",
    "CHANNELS",
    "CHANNELS_BY_NAME",
    "INPUT_CHANNELS",
    "OUTPUT_CHANNELS",
    "BundleContractError",
    "CheckerError",
    "CheckerStepResult",
    "ClaimConflictError",
    "CompletionEvent",
    "DirectionMismatchError",
    "DuplicateClaimError",
    "FieldRangeError",
    "FlushSpec",
    "IDLE_FRAME",
    "IllegalCombinationError",
    "InputFrame",
    "InputFrameDriver",
    "Is0Ctrl",
    "IssuePipeVstd_1Bundles",
    "IssuePipeVstd_1Checker",
    "IssuePipeVstd_1Env",
    "MissingFieldError",
    "MissingPortError",
    "OutputSnapshot",
    "PortOwnership",
    "ResponseTimeoutError",
    "TransactionContractError",
    "TransactionHandle",
    "UnboundPortError",
    "UnknownFieldError",
    "UnsupportedFlowControl",
    "Uop",
    "WidthMismatchError",
    "WritebackBus",
    "bind_channel",
    "claimed_ports",
    "expected_ex0_control",
    "expected_read_port",
    "expected_wakeup",
    "expected_writeback",
    "flush_same_entry_hit",
    "is0_failure",
    "make_output_monitor",
    "minimal_legal_uop",
    "snapshot_from_bundles",
    "validate_channel",
    "validate_port_contract",
]
