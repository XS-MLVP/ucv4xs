"""One persistent-level MBIST driver for both edges and low-phase windows."""

from toffee import Bundle, CombStable, SignalDriver

from ..transactions import LeafInputs, require_leaf_inputs
from .bundle import DRIVE_PINS


def encode_inputs(frame: LeafInputs) -> dict[str, int]:
    """Validate the frame type and translate the complete pin levels."""
    frame = require_leaf_inputs(frame)
    command = frame.command
    payload = command.payload
    return {
        "reset": frame.reset,
        "mbist_array": command.array,
        "mbist_all": command.broadcast,
        "mbist_req": command.request,
        "mbist_writeen": command.write_enable,
        "mbist_readen": command.read_enable,
        "mbist_be": payload.byte_enable,
        "mbist_addr": payload.write_address,
        "mbist_addr_rd": payload.read_address,
        "mbist_indata": payload.write_data,
        "toNextPipeline_0_ack": frame.directory.ack,
        "toNextPipeline_0_outdata": frame.directory.read_data,
        "toNextPipeline_1_ack": frame.data_storage.ack,
        "toNextPipeline_1_outdata": frame.data_storage.read_data,
    }


class LeafDriver(SignalDriver):
    """Stage all 14 non-clock inputs immediately, then request stable evaluation.

    Cycle drivers would add a clock edge to ACK and asynchronous reset windows.
    Persistent leaf levels are held until the next explicit send.
    """

    def __init__(self, bundle):
        self._pins = bundle.claim("mbist-level-driver", DRIVE_PINS)
        self._port_bundle = Bundle(self._pins, path="mbist_levels")
        super().__init__(self._pins.values(), name="mbist-level-driver")

    async def __aenter__(self):
        await super().__aenter__()
        try:
            for signal in self._pins.values():
                signal.AsImmWrite()
        except BaseException:
            self.close()
            raise
        return self

    async def send(self, request: LeafInputs):
        self._port_bundle.drive(encode_inputs(request))
        return await CombStable()


__all__ = ["LeafDriver", "encode_inputs"]
