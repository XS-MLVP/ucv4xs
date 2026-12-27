"""Capture a single immutable, all-channel frame per requested window."""

from toffee import FallingEdge, XEvent

from suites.soc.mbist.testbenches.l2_slice2_pipeline.coverage.l2_slice2_pipeline import MonitorSnapshot
from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import Phase
from .bundle import clock_pin, observe_pins


class WindowMonitor:
    def __init__(self, bundle, clock):
        self._bundle = bundle
        self._clock = clock
        self._ordinal = 0
        self._tick = -1
        self._settle_order = 0
        self._event_tick = -1

    def _capture(self, event: XEvent, phase: Phase) -> MonitorSnapshot:
        if event.tick < self._event_tick:
            raise RuntimeError("Toffee event tick moved backwards")
        self._event_tick = event.tick
        tick = self._clock.GetHalfTick()
        if tick < self._tick:
            raise RuntimeError("Native half-tick moved backwards")
        self._settle_order = self._settle_order + 1 if tick == self._tick else 0
        self._tick = tick
        self._ordinal += 1
        # XClock can perform several distinct combinational settles at the same
        # half-tick. Encode their actual capture order as the low 32 bits.
        timestamp = (tick << 32) | self._settle_order
        # Native rising edges are at positive even half-ticks. At a stable
        # low half-tick only PRE names the upcoming rising edge.
        edge = tick // 2 + (phase == "PRE")
        return MonitorSnapshot(
            self._ordinal,
            edge,
            timestamp,
            phase,
            observe_pins(self._bundle),
            True,
        )

    def capture_post(self, event: XEvent) -> MonitorSnapshot:
        return self._capture(event, "POST")

    def capture_low(self, event: XEvent, phase: Phase) -> MonitorSnapshot:
        """Capture immediately after the driver's combination settle event."""
        return self._capture(event, phase)

    async def falling(self) -> None:
        await FallingEdge(clock_pin(self._bundle))
