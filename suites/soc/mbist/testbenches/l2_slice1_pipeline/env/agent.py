"""Run the leaf-level level transactions through one Toffee Execution."""

from asyncio import timeout
from contextlib import asynccontextmanager
from dataclasses import fields, replace

from toffee import Agent, CombStable, Execution, FallingEdge, MemoryBackend, XPhase

from suites.soc.mbist.testbenches.l2_slice1_pipeline.checker import WindowChecker, _FORWARD_CHECKS, _RETURN_CHECKS
from suites.soc.mbist.testbenches.l2_slice1_pipeline.coverage import FunctionalCoverage
from suites.soc.mbist.testbenches.l2_slice1_pipeline.transactions import (
    ExpectedWindow, Feedback, Forward, Inputs, Phase, WindowResult, _require_type,
)
from .bundle import PipelineBundle
from .driver import Drive
from .monitor import Monitor


def _native_backend(xclock, pin):
    """Dispatch Toffee phases to the real clock through its scalar API.

    The generated SWIG modules abort when XCommClockBackend iterates the
    native trigger hit vector. MemoryBackend schedules the same half phases
    through Python callbacks. All signal evaluation still occurs in Verilator.
    """
    clock_source = object()
    rises = 0

    def on_phase(phase, _tick):
        nonlocal rises
        if phase not in (XPhase.FALLING_STABLE, XPhase.RISING_STABLE):
            return
        target = int(phase == XPhase.RISING_STABLE)
        level = pin.value
        was = xclock.GetHalfTick()
        xclock.StepHalf()
        now = xclock.GetHalfTick()
        if now != was + 1 or pin.value != target or (target and level != 0):
            raise RuntimeError(
                f"native XClock did not match Toffee {phase.name}: "
                f"half-tick {was}->{now}, clock={pin.value}, native phase={xclock.GetPhase()}"
            )

        rises += target

    backend = MemoryBackend(clock_source, on_phase=on_phase, on_comb=xclock.RefreshComb)
    return backend, clock_source, lambda: rises


def _command_expansion(command):
    """Candidate forward expansion used to classify stimuli from driven inputs."""
    if command.all:
        return frozenset((0, 1))
    if command.req:
        if 0x23 <= command.array <= 0x2C:
            return frozenset((0,))
        if 0x2D <= command.array <= 0x34:
            return frozenset((1,))
    return frozenset()


class PipelineAgent:
    """Drive and compare each requested local window on the same Monitor pair."""

    def __init__(self, clock, monitor, drive, coverage, *, capture):
        self._clock = clock
        self._clock_high = False
        self._monitor = monitor
        self._drive = drive
        self._checker = WindowChecker(coverage)
        self._coverage = coverage
        self._facility = not capture
        self._placed_inputs = Inputs()
        self._expanded_lanes = frozenset()
        self._readback_established = False

    @classmethod
    @asynccontextmanager
    async def open(cls, dut, *, capture):
        bundle = PipelineBundle(dut)
        owner = bundle.claim("execution", "clock")
        try:
            backend, clock, count_rises = _native_backend(dut.GetXClock(), owner.pin("clock"))
            try:
                drive = Drive(bundle)
                try:
                    monitor = Monitor(clock, bundle.read_all, count_rises)
                    coverage = FunctionalCoverage(capture=capture)
                    interface = Agent("l2_slice1_pipeline", driver=drive)
                    async with Execution(backend, agents=[interface]):
                        yield cls(clock, monitor, drive, coverage, capture=capture)
                finally:
                    drive.close()
            finally:
                backend.close()
        finally:
            owner.close()

    @property
    def coverage_groups(self):
        """Expose the groups' reports for facilities diagnostics."""
        return self._coverage.groups

    async def drive(self, inputs: Inputs, expected: ExpectedWindow) -> WindowResult:
        """Place ordinary levels at clock low and compare the response-level window.

        This establishes or changes local response levels without launching a
        request edge and does not assert downstream completion.
        """
        return await self._exercise(Phase.BETWEEN_EDGES, inputs, expected)

    async def offer(self, inputs: Inputs, expected: ExpectedWindow) -> WindowResult:
        """Launch ordinary levels into one rising sampling edge and compare it.

        The operation is accepted by the verification API only after the fixed
        expectation has been checked.  A returned result proves that local
        sampling/compare occurred, not that a target accepted or committed the
        command.
        """
        return await self._exercise(Phase.RISING, inputs, expected)

    async def set_feedback(
        self, lane0: Feedback, lane1: Feedback, expected: ExpectedWindow,
    ) -> WindowResult:
        """Place both feedback levels for a response window, preserving command/reset.

        ``ack`` and ``data`` are physical response levels.  They carry no valid,
        identity, commit, or completion marker at this cut point.
        """
        return await self.drive(replace(self._placed_inputs, lane0=lane0, lane1=lane1), expected)

    async def assert_reset(self, expected: ExpectedWindow) -> WindowResult:
        """Assert reset at clock low, preserving the current ordinary input levels."""
        return await self._exercise(
            Phase.RESET_ASSERT, replace(self._placed_inputs, reset=1), expected,
        )

    async def release_reset(self, expected: ExpectedWindow) -> WindowResult:
        """Release reset at clock low and compare without taking a rising sample."""
        return await self._exercise(
            Phase.RESET_RELEASE, replace(self._placed_inputs, reset=0), expected,
        )

    async def probe(
        self, phase: Phase, inputs: Inputs, expected: ExpectedWindow,
    ) -> WindowResult:
        """Compare a known-value cut-point stress window in an explicit phase."""
        return await self._exercise(phase, inputs, expected, pressure=True)

    async def _exercise(self, phase, inputs, expected, *, pressure=False):
        _require_type("phase", phase, Phase)
        _require_type("inputs", inputs, Inputs)
        _require_type("expected", expected, ExpectedWindow)
        if not pressure:
            self._validate_ordinary(phase, inputs)
        writes_readback = phase is Phase.RISING and bool(_command_expansion(inputs.command))
        readback_known = self._readback_established or writes_readback
        if readback_known and expected.readback is None:
            raise ValueError(f"{phase}: expected.readback is required for established input history")
        if not readback_known and expected.readback is not None:
            raise ValueError(f"{phase}: readback is unspecified until an activating input is sampled")
        supported = _FORWARD_CHECKS | (_RETURN_CHECKS if readback_known else frozenset())
        unsupported = expected.checkpoints - supported
        if unsupported:
            names = ", ".join(sorted(unsupported))
            raise ValueError(f"{phase}: unsupported checkpoints for this window: {names}")
        receipt = await self.observe(phase, inputs, expected)
        snapshot = receipt.after
        lanes = tuple(
            Forward(**{
                field.name: snapshot[f"toNextPipeline_{lane}_{field.name}"]
                for field in fields(Forward)
            })
            for lane in (0, 1)
        )
        return WindowResult(
            receipt.serial, phase, snapshot.rises, *lanes, snapshot["mbist_ack"],
            snapshot["mbist_outdata"] if readback_known else None,
        )

    def _validate_ordinary(self, phase, inputs):
        command = inputs.command
        if (command.req or command.all) and not 0x23 <= command.array <= 0x34:
            raise ValueError("command.array: active array outside the local domain; use probe")
        if command.writeen and command.readen:
            raise ValueError("command: simultaneous read and write enables require probe")
        if (self._placed_inputs.reset or inputs.reset) and (command.req or command.all):
            raise ValueError(
                "command: active command at a reset boundary or while reset is high requires probe"
            )
        if inputs.lane0.ack and inputs.lane1.ack:
            raise ValueError("feedback: simultaneous ACK levels require probe")
        expanded_lanes = self._expanded_lanes & self._expansion_after(phase, inputs)
        for lane, feedback in enumerate((inputs.lane0, inputs.lane1)):
            if feedback.ack and lane not in expanded_lanes:
                raise ValueError(
                    f"lane{lane}.ack: no established selection throughout the window; use probe"
                )

    def _expansion_after(self, phase, inputs):
        if inputs.reset:
            return frozenset()
        if phase is Phase.RISING:
            lanes = _command_expansion(inputs.command)
            if lanes:
                return lanes
        return self._expanded_lanes

    async def observe(self, phase, inputs, expected):
        """Compare a full window and return the receipt used by facility controls."""
        _require_type("expected", expected, ExpectedWindow)
        window = await self._capture_window(Phase(phase), inputs)
        return self._checker.compare(*window, expected)

    async def probe_uncompleted_window(self, phase, inputs):
        """Facility-only control that leaves a real observed window pending."""
        if not self._facility:
            raise RuntimeError("unfinished-window probe requires capture=False")
        await self._capture_window(Phase(phase), inputs)

    async def _capture_window(self, phase, inputs):
        _require_type("inputs", inputs, Inputs)
        async with timeout(5):
            return await self._capture_bounded(phase, inputs)

    async def _capture_bounded(self, phase, inputs):
        old_reset = self._drive.reset_level
        if phase in (Phase.RISING, Phase.BETWEEN_EDGES):
            acceptable = old_reset == inputs.reset
        else:
            acceptable = (old_reset, inputs.reset) == (
                (0, 1) if phase == Phase.RESET_ASSERT else (1, 0)
            )
        if not acceptable:
            raise ValueError(f"{phase}: unexpected reset transition {old_reset}->{inputs.reset}")
        serial = self._checker.offer(phase)
        if self._clock_high:
            await FallingEdge(self._clock)
            self._clock_high = False

        rising = phase == Phase.RISING
        if not rising:
            before = self._monitor.snapshot()
        drive = await self._drive.send(inputs, rising=rising)
        self._placed_inputs = inputs
        await CombStable()

        if rising:
            before = self._monitor.snapshot()
            after = await self._monitor.rising()
            self._clock_high = True
        else:
            after = self._monitor.snapshot()
        self._expanded_lanes = self._expansion_after(phase, inputs)
        if rising and _command_expansion(inputs.command):
            self._readback_established = True
        return serial, before, after, drive

    def finish(self):
        """Close the local comparison obligation without advancing time.

        Every offered window must already have been compared.  This checks the
        verification-side ledger only; it does not synthesize responses or claim
        downstream transaction completion.
        """
        self._checker.finish()
