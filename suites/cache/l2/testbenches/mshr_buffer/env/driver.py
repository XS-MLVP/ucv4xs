"""Serialize all refill input levels through the Bundle's sole driver claim."""

from .bundle import MSHRBufferBundle
from .transactions import CycleRequest


class MSHRBufferDriver:
    """Drive a complete window at clock low, including off-edge reset.

    No ready, write acknowledgment, or queued send exists here. The agent
    synchronizes the window and the checker confirms the applied input fields.
    A handshake driver would add semantics absent from this interface.
    """

    def __init__(self, bundle: MSHRBufferBundle):
        self._pins = bundle.claim_driver(type(self).__name__)
        for pin in self._pins.values():
            pin.AsImmWrite()

    def drive(self, request: CycleRequest) -> None:
        read, w0, w1 = request.read, request.w0, request.w1
        values = {
            "reset": request.reset,
            "io_r_valid": read.valid,
            "io_r_bits_id": read.raw_id,
            "io_w_0_valid": w0.valid,
            "io_w_0_bits_id": w0.raw_id,
            "io_w_0_bits_data_data": w0.data,
            "io_w_0_bits_beatMask": w0.beat_mask,
            "io_w_1_valid": w1.valid,
            "io_w_1_bits_id": w1.raw_id,
            "io_w_1_bits_data_data": w1.data,
        }
        for name, pin in self._pins.items():
            pin.ImmSet(values[name])
