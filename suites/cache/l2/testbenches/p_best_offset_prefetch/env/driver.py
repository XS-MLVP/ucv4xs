"""One Toffee signal claimant for every non-clock DUT input."""

from toffee import SignalDriver

from suites.cache.l2.testbenches.p_best_offset_prefetch.transactions import CycleDrive


class PrefetchDriver(SignalDriver[CycleDrive]):
    def __init__(self, ports):
        super().__init__(ports.driven, name="PBestOffsetPrefetch inputs")
        self._ports = ports.channels
        self._active_bank = None

    async def send(self, drive: CycleDrive):
        """Apply a complete transaction-level drive at the low clock phase."""
        p = self._ports
        p.platform.reset.ImmSet(int(drive.reset))
        p.config.enable.ImmSet(int(drive.control.enable))
        p.config.delay.ImmSet(drive.control.delay)
        p.config.feedback.ImmSet(drive.control.feedback)
        p.req.ready.ImmSet(int(drive.req_ready))

        train = drive.train
        p.train.valid.ImmSet(int(train is not None))
        for field in ("tag", "set", "need_t", "source"):
            getattr(p.train, field).ImmSet(0 if train is None else int(getattr(train, field)))

        bank = None if drive.dft is None else drive.dft.bank
        if self._active_bank is not None and self._active_bank != bank:
            self._drive_bank(self._active_bank, None)
        if bank is not None:
            self._drive_bank(bank, drive.dft)
        self._active_bank = bank

    def _drive_bank(self, index, access):
        bundle = self._ports.get(f"bank{index}")
        fields = {
            "ack": "selected", "re": "read", "we": "write", "ram_hold": "hold",
            "addr": "addr", "addr_rd": "addr_rd", "wdata": "word", "wmask": "mask",
            "selected_oh": "selected_oh", "array": "array",
        }
        for field, attribute in fields.items():
            getattr(bundle, field).ImmSet(0 if access is None else int(getattr(access, attribute)))
