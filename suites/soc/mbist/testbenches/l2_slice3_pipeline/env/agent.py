"""Transaction API for low-phase drive and single-rise observations."""

from asyncio import Lock, timeout
from dataclasses import dataclass

from toffee import Agent, Execution, FallingEdge

from suites.soc.mbist.testbenches.l2_slice3_pipeline.checker import SliceChecker
from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import (
    CheckpointObservation,
    ComparedSnapshot,
    Phase,
    SliceCoverage,
)
from suites.soc.mbist.testbenches.l2_slice3_pipeline.model import RESET_COMMANDS, Expected
from suites.soc.mbist.testbenches.l2_slice3_pipeline.transactions import Command, Feedback, input_levels, unsigned

from .backend import SliceClockBackend
from .bundle import bind_ports
from .driver import SliceDriver
from .monitor import SliceMonitor


_SIMULATOR_WATCHDOG_SECONDS = 5


@dataclass(frozen=True)
class EdgeObservation:
    """Compared stable samples surrounding one observed rising edge."""

    before: ComparedSnapshot
    after: ComparedSnapshot


class SliceAgent:
    """Leaf diagnostic operations backed by one Execution and one input owner.

    None for a whole input channel retains its previous vector. A supplied
    Command/Feedback or mapping replaces that channel in full. The operation
    determines the capture phase. Observation UIDs and completion are local to
    this agent and carry no target acceptance or commit meaning.
    """

    def __init__(self, dut, *, capture):
        bundle = bind_ports(dut)
        self._clock = bundle["clock"]
        self._driver = SliceDriver(bundle)
        self._monitor = SliceMonitor(bundle)
        self._checker = SliceChecker()
        self._coverage = SliceCoverage(capture=capture)
        self._lock = Lock()
        self._sequence = 0
        self._last_checked = None
        self._command = Command.idle()
        self._feedback = Feedback.idle()
        self._reset = 0
        self._backend = SliceClockBackend(dut.GetXClock())
        self._execution = Execution(self._backend, agents=[Agent("l2_slice3_pipeline", driver=self._driver)])

    async def __aenter__(self):
        try:
            await self._execution.__aenter__()
        except BaseException:
            self._backend.close()
            raise
        return self

    async def __aexit__(self, *exc):
        try:
            return await self._execution.__aexit__(*exc)
        finally:
            self._backend.close()

    @property
    def records(self):
        """Observation ledger in offer order, including incomplete comparisons."""
        return tuple(self._checker.records.values())

    def _label(self, uid, operation):
        if uid is None:
            uid = f"{operation}-{self._sequence}"
        if not isinstance(uid, str) or not uid.strip():
            raise ValueError(f"Invalid transaction UID {uid!r}")
        return uid

    def _offer(self, *observations):
        # Preflight the whole group so a collision cannot leave half an edge offered.
        for uid, _ in observations:
            if uid in self._checker.records:
                raise ValueError(f"Duplicate observation UID {uid!r}")
        rises = self._monitor.rises
        for uid, phase in observations:
            self._checker.offer(
                uid, phase, rises + int(phase == Phase.AFTER_EDGE)
            )
        self._sequence += 1

    def _inputs(self):
        return input_levels(self._command, self._feedback, self._reset)

    def _prepare_inputs(self, command, feedback, reset):
        if command is not None and type(command) is not Command:
            command = Command.from_mapping(command)
        if feedback is not None and type(feedback) is not Feedback:
            feedback = Feedback.from_mapping(feedback)
        if reset is not None:
            unsigned("reset", reset, 1)
        return (
            self._command if command is None else command,
            self._feedback if feedback is None else feedback,
            self._reset if reset is None else reset,
        )

    @staticmethod
    def _validate_expected(**expectations):
        for phase, expected in expectations.items():
            if expected is not None and not isinstance(expected, Expected):
                raise TypeError(f"{phase} requires an Expected value or None")

    def _consume(
        self, uid, snapshot, inputs, expected, checkpoints, reference, history
    ):
        checked = self._checker.compare(uid, snapshot, inputs, expected)
        previous = self._last_checked
        if checkpoints and previous is None:
            raise ValueError(
                "Checkpoint comparison needs a preceding checked snapshot"
            )
        self._coverage.sample(
            snapshot,
            tuple(
                CheckpointObservation(
                    checkpoint, checked, previous, reference, history
                )
                for checkpoint in checkpoints
            ),
        )
        self._last_checked = checked
        return checked

    async def _settle(
        self, uid, phase, inputs, expected, checkpoints=(),
        reference=None, history=(),
    ):
        # No new rising edge may occur while changing or settling the inputs.
        async with timeout(_SIMULATOR_WATCHDOG_SECONDS):
            if self._clock.value:
                await FallingEdge(self._clock)
            if self._clock.value:
                raise AssertionError(f"{uid}: drive requires a low clock phase")
            await self._driver.send(inputs)
        snapshot = self._monitor.capture(phase)
        return self._consume(
            uid, snapshot, inputs, expected, checkpoints, reference, history
        )

    async def drive(
        self, *, command=None, feedback=None, reset=None, expected=None,
        uid=None, checkpoints=(), reference=None, history=(),
    ):
        """Emit and compare a complete vector in a stable low window (zero rises)."""
        async with self._lock:
            levels = self._prepare_inputs(command, feedback, reset)
            self._validate_expected(expected=expected)
            history = tuple(history)
            uid = self._label(uid, "drive")
            phase = Phase.BETWEEN_EDGES
            self._offer((uid, phase))
            self._command, self._feedback, self._reset = levels
            return await self._settle(
                uid, phase, self._inputs(), expected,
                checkpoints, reference, history,
            )

    async def edge(
        self, *, command=None, feedback=None, reset=None, before=None, after=None,
        uid=None, before_checkpoints=(), after_checkpoints=(), reference=None,
        history=(),
    ):
        """Emit once, compare at low phase, then compare the first stable rise.

        The caller specifies output expectations independently for each phase.
        The returned snapshots expose ACK and the read word at those phases.
        """
        async with self._lock:
            levels = self._prepare_inputs(command, feedback, reset)
            self._validate_expected(before=before, after=after)
            history = tuple(history)
            uid = self._label(uid, "edge")
            before_uid, after_uid = f"{uid}/before", f"{uid}/after"
            self._offer(
                (before_uid, Phase.BEFORE_EDGE),
                (after_uid, Phase.AFTER_EDGE),
            )
            self._command, self._feedback, self._reset = levels
            inputs = self._inputs()
            before_sample = await self._settle(
                before_uid, Phase.BEFORE_EDGE, inputs,
                before, before_checkpoints, reference, history,
            )
            # Watch delivery of the first rise. The DUT budget is one rise.
            async with timeout(_SIMULATOR_WATCHDOG_SECONDS):
                snapshot = await self._monitor.capture_next_rise()
            after_sample = self._consume(
                after_uid, snapshot, inputs, after,
                after_checkpoints, reference, history,
            )
            return EdgeObservation(before_sample, after_sample)

    async def reset(self, *, uid=None):
        """Assert and release reset at low clock, leaving the cold read word unchecked."""
        async with self._lock:
            uid = self._label(uid, "reset")
            start_uid, assert_uid, release_uid = (
                f"{uid}/{suffix}" for suffix in ("before", "assert", "release")
            )
            phase = Phase.BETWEEN_EDGES
            self._offer(
                (start_uid, phase),
                (assert_uid, phase),
                (release_uid, phase),
            )
            self._command = Command.idle()
            self._feedback = Feedback.idle()
            self._reset = 0
            await self._settle(start_uid, phase, self._inputs(), None)
            self._reset = 1
            await self._settle(
                assert_uid, phase, self._inputs(), RESET_COMMANDS
            )
            self._reset = 0
            return await self._settle(
                release_uid, phase, self._inputs(), RESET_COMMANDS
            )

    def finish(self):
        """Require all comparisons and at least one output check, with zero new rises."""
        self._checker.finish()
