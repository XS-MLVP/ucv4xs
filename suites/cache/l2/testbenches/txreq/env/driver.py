"""The only input writer after native initialization."""

from toffee import CombStable, SignalDriver

from suites.cache.l2.testbenches.txreq.transactions import Cycle

from .bundle import DRIVEN, SLOTS


class TxreqDriver(SignalDriver[Cycle]):
    """Apply atomic persistent levels for a complete TXREQ interval.

    Unlike a generic ready/valid driver, the pipe offer has no ready and the
    status slots, reset, slice, and out.ready are coordinated levels. The
    agent owns the settle/edge sequence for all of them together.
    """

    def __init__(self, bundle):
        super().__init__(bundle.drive_signals(), name="txreq.inputs")
        self._drive = bundle.claim_driver(self)

    async def send(self, frame: Cycle):
        """Drive and settle levels, leaving acceptance to the edge checker."""
        values = dict.fromkeys(DRIVEN, 0)
        values.update(reset=frame.reset, io_sliceId=frame.slice_id, io_out_ready=frame.ready)
        for channel, request, invalid_bits in (
            ("io_pipeReq", frame.pipe, frame.invalid_pipe_bits),
            ("io_mshrReq", frame.mshr, frame.invalid_mshr_bits),
        ):
            values[f"{channel}_valid"] = int(request is not None)
            bits = request.bits if request is not None else invalid_bits
            if bits is not None:
                values.update((f"{channel}_bits_{key}", val) for key, val in bits.items())
        for channel, slot in zip(SLOTS, frame.slots, strict=True):
            values[f"{channel}_valid"] = slot.valid
            values[f"{channel}_bits_txChannel"] = slot.channel
            values[f"{channel}_bits_mshrTask"] = slot.mshr_task
        self._drive(values)
        return await CombStable()
