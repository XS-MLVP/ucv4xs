"""Capture both sides together after one native combinational evaluation."""

from suites.soc.mbist.testbenches.mbist_intf_l2.transactions import StableSnapshot


class StableWindowMonitor:
    def __init__(self, bundle):
        self._bundle = bundle

    def capture(self, window_id):
        return StableSnapshot(
            window_id, self._bundle.read_inputs(), self._bundle.read_outputs()
        )
