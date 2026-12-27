"""One claimed writer for all CDP peers on an edge."""

from toffee import CombStable, SignalDriver

from ..transactions import RESP_FIELDS, TRAIN_FIELDS


class CDPDriver(SignalDriver):
    """Encode a simultaneous peer frame under the SDK and bundle claims."""

    def __init__(self, bundle):
        self._bundle = bundle
        self._owner = None
        super().__init__(bundle.input_signals(), name="cdp-peer-driver")

    async def __aenter__(self):
        owner = self._bundle.claim()
        try:
            await super().__aenter__()
        except BaseException:
            self._bundle.release(owner)
            raise
        self._owner = owner
        return self

    async def __aexit__(self, *exc):
        try:
            return await super().__aexit__(*exc)
        finally:
            self._bundle.release(self._owner)
            self._owner = None

    async def send(self, frame):
        """Stage one combined peer transaction and return the settled drive event."""
        # Materialize the complete frame, including inactive payload and sidebands.
        levels = dict.fromkeys(self._bundle.input_widths, 0)

        def update(channel, **values):
            levels.update(((channel, field), value) for field, value in values.items())

        update("control", reset=int(frame.reset), enable=int(frame.enable))
        update("tlb_request", ready=int(frame.tlb_ready))
        update("l2", ready=int(frame.l2_ready))
        update("pmp", ld=int(frame.pmp.ld), mmio=int(frame.pmp.mmio))
        for detect in frame.detections:
            update(f"detect{detect.lane}", valid=1, data=int.from_bytes(detect.line, "little"),
                   depth=detect.depth, pf_source=detect.pf_source, hit=int(detect.hit))
        for channel, transaction in (("vpn", frame.vpn), ("filter", frame.filtering)):
            if transaction is not None:
                update(channel, valid=1, **{key: int(getattr(transaction, key)) for key in TRAIN_FIELDS})
        if frame.translation is not None:
            update("tlb_response", valid=1,
                   **{key: int(getattr(frame.translation, key)) for key in RESP_FIELDS})
        for command in frame.mbist:
            update(f"mbist{command.bank}", addr=command.row if command.addr is None else command.addr,
                   addr_rd=command.row,
                   wdata=command.data, wmask=command.mask, re=int(command.read),
                   we=int(not command.read), ack=1, selected=int(command.selected))
            update(f"sram{command.bank}", ram_hold=int(command.hold))
        if frame.sweep_hold:
            update("sram0", ram_hold=1)
        self._bundle.write(self._owner, levels)
        self.written = tuple(levels.items())
        return await CombStable()
