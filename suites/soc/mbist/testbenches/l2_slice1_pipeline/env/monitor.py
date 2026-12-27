"""Read the entire native cut point synchronously at requested phases."""

from toffee import RisingEdge

from suites.soc.mbist.testbenches.l2_slice1_pipeline.coverage import PinSnapshot


class Monitor:
    """Read-only capture for one explicitly requested edge or stable window.

    The read is synchronous once the Toffee trigger delivers. A standing
    subscription would also request clocks while this leaf is at W or reset.
    """

    def __init__(self, clock, read_all, count_rises):
        self._clock = clock
        self._read_all = read_all
        self._count_rises = count_rises

    def snapshot(self):
        return PinSnapshot(self._count_rises(), self._read_all())

    async def rising(self):
        await RisingEdge(self._clock)
        return self.snapshot()
