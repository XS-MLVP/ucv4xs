"""Capture all request fields and the settled response for one window."""

from .bundle import MSHRBufferBundle
from .transactions import CycleRequest, FullWrite, MaskedWrite, ReadRequest


class MSHRBufferMonitor:
    def __init__(self, bundle: MSHRBufferBundle, clock):
        self._bundle = bundle
        self._clock = clock

    @property
    def half_tick(self) -> int:
        return self._clock.GetHalfTick()

    def require_low(self) -> None:
        if self._bundle.clock.value != 0:
            raise AssertionError("MSHRBuffer window is outside clock-low phase")

    def inputs(self) -> CycleRequest:
        pins = self._bundle
        return CycleRequest(
            reset=bool(pins.reset.value),
            read=ReadRequest(bool(pins.io_r_valid.value), pins.io_r_bits_id.value),
            w0=MaskedWrite(
                bool(pins.io_w_0_valid.value),
                pins.io_w_0_bits_id.value,
                pins.io_w_0_bits_data_data.value,
                pins.io_w_0_bits_beatMask.value,
            ),
            w1=FullWrite(
                bool(pins.io_w_1_valid.value),
                pins.io_w_1_bits_id.value,
                pins.io_w_1_bits_data_data.value,
            ),
        )

    def capture(self) -> tuple[int, CycleRequest, int]:
        """Synchronous callback for the settled falling edge or comb window."""
        self.require_low()
        return self.half_tick, self.inputs(), self._bundle.io_resp_data_data.value
