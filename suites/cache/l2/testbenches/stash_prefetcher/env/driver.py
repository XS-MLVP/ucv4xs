"""Drive the reset and all leaf peer inputs through one Toffee claim."""

from toffee import RisingEdge, SignalDriver


class PinDriver(SignalDriver):
    """Drive one atomic vector before the monitor observes the next rise.

    A bundled standard handshake driver cannot phase-align the asymmetric
    hint, permit and full-ID response channels, so this driver supplies the
    vector while SignalDriver owns each underlying input.
    """

    def __init__(self, bundle, clock):
        self._clock = clock
        self._prepared = None
        self._pins = bundle.drive_pins()
        super().__init__(self._pins.values(), name="stash_prefetcher.inputs")

    def drive(self, stimulus, *, reset):
        hint = stimulus.hint
        values = {
            "reset": reset,
            "hint_addr": 0 if hint is None else hint.addr,
            "hint_valid": hint is not None and hint.valid,
            "hint_enable": hint is not None and hint.enabled,
            "tx_ready": stimulus.tx_ready,
            "rsp_valid": stimulus.response_valid,
            "rsp_id": stimulus.response_id,
        }
        for name, value in values.items():
            self._pins[name].ImmSet(value)
        self._prepared = stimulus

    async def send(self, stimulus):
        """Advance the vector already driven and observed at CombStable."""
        if self._prepared is not stimulus:
            raise RuntimeError("cycle vector must be driven before entering the rise")
        self._prepared = None
        return await RisingEdge(self._clock)
