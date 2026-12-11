"""IntBuffer transaction agent for explicit stable, separated digital events."""

from toffee import Execution

from suites.soc.plic.testbenches.int_buffer.checker import EventChecker
from suites.soc.plic.testbenches.int_buffer.coverage import FORMAL_CHECKPOINTS, IntBufferCoverage, MonitorSnapshot
from suites.soc.plic.testbenches.int_buffer.model import IntBufferReferenceModel
from suites.soc.plic.testbenches.int_buffer.transactions import Delivery, Event, EventKind, Pins

from .backend import IntBufferClockBackend
from .bundle import IntBufferBundle
from .driver import LevelDriver
from .monitor import EventMonitor


class IntBufferEnv:
    """One Execution and one synchronous observation consumer.

    Unlike a ready/valid stream, this leaf has no autonomous responses.
    Quiet-window and reset changes must be observed with the clock held,
    so use explicit synchronous capture at each settled transaction boundary.
    Scoreboard comparisons and the coverage consumer see that same snapshot.
    """

    def __init__(self, dut, *, scenario=None, capture=True):
        self.dut = dut
        self._bundle = IntBufferBundle(dut)
        self._backend = IntBufferClockBackend(dut.GetXClock())
        self._bundle.claim(self._backend, "clock")
        self._execution = Execution(self._backend)
        self._driver = LevelDriver(self._bundle, dut.clock)
        self._monitor = EventMonitor(self._bundle)
        self._checker = EventChecker()
        self._coverage = IntBufferCoverage(capture=capture)
        self.scenario = scenario
        self._uid = 0
        # Native fixture has explicitly reset and released, with all inputs low.
        self._levels = (0, 0, 0)
        self._model = IntBufferReferenceModel(
            clock=0,
            reset=0,
            data=0,
            output=0,
            reset_was_explicitly_asserted=True,
        )
        self._first_after_release = True
        self._active = False
        self._finished = False
        self._failed = False

    async def __aenter__(self):
        if self._active or self._finished:
            raise RuntimeError("environment context is single-use")
        await self._execution.__aenter__()
        self._active = True
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        try:
            # A failed delivery already surfaced the first error. Inspect
            # unfinished obligations on normal exit without driving new events.
            if exc_type is None and not self._failed and not self._finished:
                self.finish()
        finally:
            self._active = False
            self._finished = True
            await self._execution.__aexit__(exc_type, exc_value, traceback)

    async def perform(self, event: Event):
        """Emit one input event and return its compared observations.

        DATA and reset events keep the current clock phase. RISE requires a
        low pre-phase and FALL a high pre-phase. The returned Delivery records
        observation, not a handshake acceptance.
        """
        if not self._active or self._finished or self._failed:
            raise RuntimeError("environment is inactive, closed or failed")
        if not isinstance(event, Event):
            raise TypeError("perform requires an Event transaction")
        clock, reset, data = self._levels
        next_clock, next_reset, next_data = clock, reset, data
        if event.kind is EventKind.RISE:
            if clock != 0:
                raise ValueError("rising event requires low phase")
            next_clock = 1
        elif event.kind is EventKind.FALL:
            if clock != 1:
                raise ValueError("falling event requires high phase")
            next_clock = 0
        elif event.kind is EventKind.DATA:
            next_data = event.data
        elif event.kind is EventKind.ASSERT_RESET:
            if reset != 0:
                raise ValueError("reset already asserted")
            next_reset = 1
        elif event.kind is EventKind.RELEASE_RESET:
            if reset != 1:
                raise ValueError("release requires asserted reset")
            next_reset = 0
        label = event.kind.value
        if (event.kind is EventKind.RISE and not reset and self._first_after_release
                and self.scenario == "IB-SC-RESET-FIRST-SAMPLE"):
            label = "first_rising_edge_after_release"
        self._uid += 1
        uid = self._uid
        try:
            candidate = self._model.advance(event)
            if event.before != candidate.before_output:
                raise AssertionError(
                    "planned auto_out_0 before value disagrees with event history: "
                    f"{event.before} != {candidate.before_output}"
                )
            if event.after != candidate.after_output:
                raise AssertionError(
                    "planned auto_out_0 after value disagrees with event history: "
                    f"{event.after} != {candidate.after_output}"
                )
            self._checker.expect(
                uid, label, Pins(clock, reset, data, candidate.before_output),
                Pins(next_clock, next_reset, next_data, candidate.after_output),
            )
            before = self._monitor.capture(uid, "before", label)
            self._checker.consume(before)
            await self._driver.apply(event)
            after = self._monitor.capture(uid, "after", label)
            self._checker.consume(after)
            self._levels = (next_clock, next_reset, next_data)
            if event.kind is EventKind.RELEASE_RESET:
                self._first_after_release = True
            elif event.kind is EventKind.RISE and not reset:
                self._first_after_release = False
            if self.scenario in FORMAL_CHECKPOINTS:
                pins = after.pins
                self._coverage.sample_snapshot(MonitorSnapshot(
                    event_id=str(uid), scenario=self.scenario,
                    checkpoint=FORMAL_CHECKPOINTS[self.scenario],
                    phase=pins.phase, event=label, clock=pins.clock, reset=pins.reset,
                    auto_in_0=pins.auto_in_0, auto_out_0=pins.auto_out_0,
                    previous_output=before.pins.auto_out_0, comparison_checked=True,
                ))
            return Delivery(before, after)
        except BaseException:
            self._failed = True
            raise

    def finish(self):
        """Reconcile observations without extra clock edges, reset or replay."""
        self._checker.finish()
        self._finished = True
