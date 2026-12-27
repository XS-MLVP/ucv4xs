"""Synchronous all-pin capture at explicit transaction phase boundaries."""

from suites.soc.plic.testbenches.int_buffer.transactions import Observation, Pins


class EventMonitor:
    def __init__(self, bundle):
        self._bundle = bundle

    def capture(self, uid, position, event):
        return Observation(uid, position, event, Pins(*self._bundle.read()))
