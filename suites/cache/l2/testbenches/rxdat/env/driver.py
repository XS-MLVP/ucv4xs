"""The single writer for the RXDAT ingress vector."""

from .bundle import INGRESS
from suites.cache.l2.testbenches.rxdat.transactions import DatBeat


class RxdatDriver:
    """Apply complete persistent levels for one clockless presentation."""

    def __init__(self, bundle):
        self._pins = bundle.claim_ingress(self)
        for pin in self._pins.values():
            pin.AsImmWrite()

    def drive(self, beat: DatBeat):
        for port in INGRESS:
            self._pins[port.field].value = getattr(beat, port.field)
