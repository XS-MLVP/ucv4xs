"""Single-owner atomic drive of both sources, statuses and the receiver."""

from toffee import CombStable, SignalDriver

from suites.cache.l2.testbenches.txrsp.transactions import Drive

from .bundle import DRIVER_INPUTS


class TxrspDriver(SignalDriver[Drive]):
    """Apply one complete leaf stimulus before a stable sample.

    A generic one-channel ready/valid driver could consume a different edge
    from the other source. Pipe has no ready, and the status vector and reset
    must change atomically with both sources, so this driver accepts a cycle.
    """

    def __init__(self, bundle):
        super().__init__(bundle.driver_signals(), name="txrsp-inputs")
        self._bundle = bundle
        self._claimed = False

    async def __aenter__(self):
        await super().__aenter__()
        self._claimed = True
        return self

    def close(self):
        try:
            super().close()
        finally:
            self._claimed = False

    async def send(self, drive):
        if not self._claimed:
            raise RuntimeError("TXRSP input driver has no active claim")
        if not isinstance(drive, Drive):
            raise TypeError("drive requires a complete cycle stimulus")
        values = dict.fromkeys(DRIVER_INPUTS, 0)
        values["reset"] = drive.reset
        values["io_out_ready"] = drive.out_ready
        for name, offer, invalid_payload in (
            ("io_pipeRsp", drive.pipe, drive.invalid_pipe_payload),
            ("io_mshrRsp", drive.mshr, drive.invalid_mshr_payload),
        ):
            values[f"{name}_valid"] = int(offer is not None)
            payload = offer.payload if offer is not None else invalid_payload
            if payload is not None:
                for field, value in payload.items():
                    values[f"{name}_bits_{field}"] = value
        for index, status in enumerate(drive.status, 1):
            name = f"io_pipeStatusVec_{index}"
            values[f"{name}_valid"] = status.valid
            values[f"{name}_bits_channel"] = status.channel
            values[f"{name}_bits_txChannel"] = status.tx_channel
            values[f"{name}_bits_mshrTask"] = status.mshr_task
        self._bundle.drive_inputs(values)
        return await CombStable()
