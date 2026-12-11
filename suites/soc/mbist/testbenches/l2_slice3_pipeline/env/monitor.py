"""Capture every public pin at the same stable event."""

from toffee import RisingEdge

from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import Phase, Snapshot


class SliceMonitor:
    def __init__(self, bundle):
        self._bundle = bundle
        self._ordinal = 0
        self._rises = 0

    @property
    def rises(self):
        return self._rises

    async def capture_next_rise(self):
        # A permanent monitor keeps the scheduler advancing after the scenario
        # returns. Arm this trigger only while an edge operation is pending.
        await RisingEdge(self._bundle["clock"])
        self._rises += 1
        return self.capture(Phase.AFTER_EDGE)

    def capture(self, phase):
        snapshot = Snapshot(
            ordinal=self._ordinal,
            rises=self._rises,
            phase=phase,
            pins={name: int(pin.value) for name, pin in self._bundle.items()},
        )
        self._ordinal += 1
        return snapshot
