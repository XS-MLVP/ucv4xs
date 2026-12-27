"""Capture public RXDAT inputs and both outputs at the same stable boundary."""

from suites.cache.l2.testbenches.rxdat.transactions import DatBeat, RefillWrite, Response, WindowKey, WindowObservation


class RxdatMonitor:
    """Read one immutable observation after the agent's CombStable trigger."""

    def __init__(self, bundle):
        self._bundle = bundle

    def capture(self, key: WindowKey) -> WindowObservation:
        ingress, response, refill = self._bundle.read_channels()
        low = refill["data"] % (1 << 256)
        high = refill["data"] >> 256
        return WindowObservation(
            key,
            DatBeat(**ingress),
            Response(**response),
            RefillWrite(refill["valid"], refill["mshr_id"], low, high, refill["beat_mask"]),
        )
