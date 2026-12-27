"""Single stable observation of the complete RXRSP leaf interface."""

from toffee import CombStable

from .bundle import OUTPUT_PORTS
from suites.cache.l2.testbenches.rxrsp.transactions import RxrspResponse, RxrspSnapshot


class Monitor:
    """Capture on demand at Execution's combinational stable phase.

    Each capture is tied to one planned vector. A free-running sampler would
    also observe unplanned evaluations, so this monitor requests the phase
    only after a whole vector has been driven.
    """

    def __init__(self, bundle):
        self._bundle = bundle
        self._observed = []

    @property
    def positions(self):
        return tuple(self._observed)

    async def capture(self, position):
        if position != len(self._observed):
            raise AssertionError(f"RXRSP capture out of order or duplicated: {position}")

        before = self._bundle.read_inputs()
        await CombStable()
        outputs = self._bundle.read_outputs()
        after = self._bundle.read_inputs()
        if before != after:
            raise AssertionError(f"RXRSP position {position}: input changed during stable observation")

        fields = {}
        for name, pin, width in OUTPUT_PORTS:
            value = outputs[pin]
            if not 0 <= value < (1 << width):
                raise AssertionError(f"RXRSP position {position}: invalid {width}-bit {pin}={value!r}")
            fields[name] = value
        snapshot = RxrspSnapshot(position, after, outputs, RxrspResponse(**fields))
        self._observed.append(position)
        return snapshot
