"""Take one immutable all-channel snapshot at each explicit settled phase."""

from types import MappingProxyType

from toffee import CombStable, FallingEdge, RisingEdge, SamplingMonitor

from suites.cache.l2.testbenches.p_best_offset_prefetch.transactions import BoreCommand, Cycle, Edge, ReqPayload, Snapshot, Train


def _read(bundle, name):
    return int(getattr(bundle, name).value)


class PrefetchMonitor(SamplingMonitor[Snapshot]):
    def __init__(self, ports, clock, dut):
        self._ports = ports.channels
        self._clock = clock
        self._dut = dut
        self._probes = {}
        self.epoch = 0
        self.cycle = 0
        super().__init__(CombStable(), capture=self._capture)

    def bind_readonly(self, paths):
        """Resolve RTL paths in the registered native instance for both phases."""
        # Verilator may export deferred assignment temporaries with a suffix
        # identical to the RTL register. They are not settled design state.
        names = tuple(name for name in self._dut.GetInternalSignalList()
                      if "__V" not in name)
        for key, path in paths.items():
            matches = [name for name in names if name == path or name.endswith('.' + path)]
            if len(matches) != 1:
                suffix = path.rsplit('.', 1)[-1]
                similar = [name for name in names if suffix in name][:12]
                raise ValueError(f"native probe {path!r}: matches={matches}, similar={similar}")
            meta = self._dut.xcfg.At(matches[0])
            widths = {"rrTable.io_r_req_bits_testOffset": 7, "rrTable.rrTable.io_r_req_ready": 1}
            if meta is None or (path in widths and meta.rtl_width != widths[path]):
                raise ValueError(f"missing or incompatible native metadata: {matches[0]}")
            pin = self._dut.GetInternalSignal(matches[0])
            if pin is None:
                raise ValueError(f"native signal {matches[0]!r} cannot be read")
            self._probes[key] = pin

    async def low(self):
        if _read(self._ports.platform, "clock"):
            await FallingEdge(self._clock)

    async def settled(self):
        event = await CombStable()
        transfer = await self.recv()
        if transfer.event != event:
            # Subscription and waiter may have different event IDs. They must
            # describe the same physical time and combinational evaluation.
            observed = transfer.event
            if (observed.tick, observed.phase, observed.delta) != (event.tick, event.phase, event.delta):
                raise RuntimeError(f"unexpected monitor event {observed}, expected {event}")
        return transfer.value

    async def edge(self):
        before = await self.settled()
        if before.clocks:
            raise RuntimeError("pre-edge snapshot requires a low clock")
        await RisingEdge(self._clock)
        after = await self.settled()
        if not after.clocks or after.tick != before.tick + 1:
            raise RuntimeError(f"expected exactly one rising edge: {before.tick} -> {after.tick}")
        self.cycle += 1
        return Cycle(before, after)

    def _capture(self, event):
        p = self._ports
        train = None
        if _read(p.train, "valid"):
            train = Train(_read(p.train, "tag"), _read(p.train, "set"),
                          bool(_read(p.train, "need_t")), _read(p.train, "source"))
        req_valid = bool(_read(p.req, "valid"))
        req = None
        if req_valid:
            req = ReqPayload(
                _read(p.req, "tag"), _read(p.req, "set"), _read(p.req, "vaddr"),
                bool(_read(p.req, "need_t")), _read(p.req, "source"),
                _read(p.req, "pf_source"), _read(p.req, "cdp_pf_depth"),
            )
        edge = Edge(
            self.epoch, self.cycle, train is not None, bool(_read(p.train, "ready")),
            train.block if train is not None else None, req_valid, bool(_read(p.req, "ready")),
            req, bool(_read(p.config, "enable")), _read(p.config, "feedback"),
        )
        banks, data = [], []
        for bank in range(9):
            b = p.get(f"bank{bank}")
            banks.append(BoreCommand(
                self.epoch, self.cycle, bank, bool(_read(b, "ack")), bool(_read(b, "re")),
                bool(_read(b, "we")), bool(_read(b, "ram_hold")), _read(b, "addr_rd"),
                _read(b, "addr"), _read(b, "wdata"), _read(b, "wmask"),
                bool(_read(b, "selected_oh")), _read(b, "array"),
            ))
            data.append(_read(b, "rdata"))
        probes = MappingProxyType({key: int(pin.value) for key, pin in self._probes.items()})
        return Snapshot(edge, train, _read(p.config, "delay"), bool(_read(p.platform, "reset")),
                        tuple(banks), tuple(data), event.tick, bool(_read(p.platform, "clock")),
                        probes)
