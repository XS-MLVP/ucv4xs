"""One coherent immutable snapshot of every port at each observation phase."""

from types import MappingProxyType
from suites.cache.l2.testbenches.request_arb.coverage import CycleObservation, ResetObservation


class RequestArbMonitor:
    def __init__(self, bundle):
        self._bundle = bundle

    def capture(self):
        return self._bundle.snapshot()

    def cycle(self, number, pre, post, offers):
        if pre["clock"] != 0 or post["clock"] != 1:
            raise RuntimeError("RequestArb monitor expected low pre-edge and high post-edge snapshots")
        return CycleObservation(number, pre, post,
                                MappingProxyType({s: t.uid for s, t in offers.items()}))

    def reset(self, before):
        return ResetObservation(before, self.capture())
