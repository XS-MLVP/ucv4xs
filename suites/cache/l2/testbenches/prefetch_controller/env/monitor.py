"""Capture immutable frames at explicit native phases without driving pins.

There is no ready/valid trigger, and an asynchronous reset can change state without
a rising edge, so a generic handshake monitor cannot encode the required sampling
obligations. Calls are serialized through PrefetchAgent; each call snapshots the
complete named input/output set before the checker updates any ledger.
"""

from toffee import CombStable, FallingEdge, RisingEdge

from suites.cache.l2.testbenches.prefetch_controller.transactions import DEGREE_NAMES, Degrees, FeedbackFrame, InputSample, SampleTime, Snapshot


VALID_FIELDS = tuple(f"valid_{lane}" for lane in range(4))
LATENCY_FIELDS = tuple(f"latency_{lane}" for lane in range(4))
INPUT_SAMPLE_FIELDS = ("clock", "reset", "training", *VALID_FIELDS, *LATENCY_FIELDS)


class PrefetchMonitor:
    """Observe one contiguous plan, including reset transitions without a rising edge."""

    def __init__(self, bundle, clock):
        self._bundle = bundle
        self._clock = clock
        self._order = 0

    async def low_phase(self, *, initialize=False):
        if initialize or self._bundle.read("clock") == (1,):
            await FallingEdge(self._clock)
        if self._bundle.read("clock") != (0,):
            raise AssertionError("clock did not reach its low sampling phase")

    def _time(self, event):
        tick = self._clock.GetHalfTick()
        if event.tick != tick:
            raise AssertionError(f"sample event tick {event.tick} disagrees with native half-tick {tick}")
        self._order += 1
        return SampleTime(tick, event.delta, self._order)

    def input_at(self, event):
        return self._capture_input(self._time(event), self._bundle.read(*INPUT_SAMPLE_FIELDS))

    @staticmethod
    def _capture_input(when, values):
        clock, reset, training, *lanes = values
        return InputSample(
            when, clock, reset, FeedbackFrame(training, tuple(lanes[:4]), tuple(lanes[4:]))
        )

    def _stable_snapshot(self, uid, before, event, edge_inputs=None):
        when = self._time(event)
        values = self._bundle.read(*INPUT_SAMPLE_FIELDS, *DEGREE_NAMES)
        stable = self._capture_input(when, values[:len(INPUT_SAMPLE_FIELDS)])
        degrees = Degrees(*values[len(INPUT_SAMPLE_FIELDS):])
        rise = edge_inputs.when if edge_inputs is not None else None
        return Snapshot(uid, before, stable, degrees, rise, edge_inputs)

    async def rising_snapshot(self, uid, before):
        edge_inputs = self.input_at(await RisingEdge(self._clock))
        return self._stable_snapshot(uid, before, await CombStable(), edge_inputs)

    async def reset_snapshot(self, uid, before):
        return self._stable_snapshot(uid, before, await CombStable())
