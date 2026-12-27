"""Collect valid TileLink and CHI events from settled pre-edge snapshots."""

from collections import Counter


TL_FIELDS = {
    "a": ("opcode", "param", "size", "source", "address",
          "user_alias", "user_vaddr", "user_reqSource", "user_needHint"),
    "c": ("opcode", "param", "size", "source", "address", "corrupt", "data"),
    "d": ("opcode", "param", "size", "source", "sink", "denied", "corrupt", "data"),
    "e": ("sink",),
}
CHI_CHANNELS = ("tx_req", "rx_dat", "tx_rsp", "rx_rsp", "tx_dat")


def _registered_pins(dut, prefix, names):
    registered = set(dut.GetInternalSignalList(prefix=prefix))
    missing = [name for name in names if prefix + name not in registered]
    assert not missing, ("internal observation unavailable", prefix, missing)
    signals = {}
    for name in names:
        path = prefix + name
        if "__V" in path or dut.xcfg.At(path) is None:
            raise ValueError(f"no design signal metadata for {path}")
        signals[name] = dut.GetInternalSignal(path)
        if signals[name] is None:
            raise ValueError(f"no readable native binding for {path}")
    return signals


class CacheStreamMonitor:
    """Observe accepted transactions, route selection, and link credits."""

    def __init__(self, dut, *, allow_tlb=False, include_icache=False, all_chi_channels=False,
                 allow_lane_zero_probe=False):
        self.allow_tlb = allow_tlb
        self.allow_lane_zero_probe = allow_lane_zero_probe
        self.include_icache = include_icache
        self.all_chi_channels = all_chi_channels
        self.channels = (*CHI_CHANNELS, "rx_snp") if all_chi_channels else CHI_CHANNELS
        self.tl = []
        self.chi = []
        self.routes = []
        self.credits = Counter()
        self.pending = dict.fromkeys(self.channels if all_chi_channels else ("rx_dat", "rx_rsp"), False)
        self.slices = _registered_pins(
            dut, "L2TopDut_top.L2Top.inner_l2cache.auto_in_",
            tuple(f"{slice_id}_a_{field}" for slice_id in range(4)
                  for field in ("valid", "ready", "bits_opcode", "bits_address")),
        )

    def sample(self, edge, read):
        if not self.allow_tlb:
            assert not read("io_l2_tlb_req_req_valid") and not read("io_l2_tlb_req_resp_valid"), (
                edge, "unsolicited TLB traffic",
            )
        if not self.all_chi_channels:
            assert not read("io_chi_rx_snp_flitv"), (edge, "unexpected snoop")
        icache = "auto_inner_l1_l2_fabric_in_2_"
        if self.include_icache:
            for channel, fields in (
                ("a", ("opcode", "param", "size", "source", "address",
                       "user_alias", "user_reqSource", "corrupt")),
                ("d", TL_FIELDS["d"]),
            ):
                prefix = icache + channel + "_"
                if read(prefix + "valid") and read(prefix + "ready"):
                    self.tl.append((edge, 2, channel, tuple(read(prefix + "bits_" + key) for key in fields)))
        else:
            assert not any(read(icache + ch + "_valid") for ch in ("a", "d")), (
                edge, "unexpected ICache traffic",
            )
        for lane in (0, 1):
            base = f"auto_inner_l1_l2_fabric_in_{lane}_"
            if lane != 0 or not self.allow_lane_zero_probe:
                assert not read(base + "b_valid"), (edge, lane, "unexpected Probe")
            for channel, fields in TL_FIELDS.items():
                prefix = f"{base}{channel}_"
                if read(prefix + "valid") and read(prefix + "ready"):
                    values = tuple(read(prefix + "bits_" + field) for field in fields)
                    self.tl.append((edge, lane, channel, values))

        for slice_id in range(4):
            def route(field):
                return int(self.slices[f"{slice_id}_a_{field}"].value)

            if route("valid") and route("ready"):
                self.routes.append((edge, slice_id, route("bits_opcode"), route("bits_address")))

        for channel in self.channels:
            prefix = "io_chi_" + channel
            if read(prefix + "_flitv"):
                assert self.credits[channel] > 0, (edge, channel, "no prior credit")
                self.credits[channel] -= 1
                direction = channel.split("_", 1)[0]
                assert read("io_chi_" + direction + "_linkactiveack"), (edge, channel, "inactive link")
                if channel in self.pending:
                    assert self.pending[channel], (edge, channel, "no earlier flitpend")
                self.chi.append((edge, channel, read(prefix + "_flit")))
            if channel in self.pending:
                self.pending[channel] = bool(read(prefix + "_flitpend"))
            self.credits[channel] += read(prefix + "_lcrdv")
            if channel.startswith("tx_"):
                assert self.credits[channel] <= 4, (edge, channel, "peer credit budget")

    def finish(self):
        assert not any(pending for channel, pending in self.pending.items() if channel.startswith("rx_")), (
            "peer still announcing flits", self.pending,
        )


class RecentRequestMonitor:
    """Capture read, write, response, and the following edge's offset score."""

    def __init__(self, dut, engine, offsets):
        base = f"L2TopDut_top.L2Top.inner_l2cache.prefetcher.{engine}."
        self.rr = _registered_pins(dut, base + "rrTable.io_", (
            "r_req_valid", "r_req_bits_ptr", "r_req_bits_addr", "r_req_bits_testOffset",
            "w_valid", "w_ready", "w_bits",
            "r_resp_valid", "r_resp_bits_ptr", "r_resp_bits_hit",
        ))
        self.score = _registered_pins(
            dut, base + "scoreTable.", tuple(f"st_{index}_score" for index in range(len(offsets))),
        )
        self.samples = []
        self.last_response = None

    def sample(self, edge):
        def rr(field):
            return int(self.rr[field].value)

        request = write = response = score = None
        if rr("r_req_valid"):
            request = (rr("r_req_bits_ptr"), rr("r_req_bits_addr"), rr("r_req_bits_testOffset"))
        if rr("w_valid") and rr("w_ready"):
            write = rr("w_bits")
        if rr("r_resp_valid"):
            response = rr("r_resp_bits_ptr"), rr("r_resp_bits_hit")
        if self.last_response is not None:
            pointer = self.last_response
            score = pointer, int(self.score[f"st_{pointer}_score"].value)

        if any(event is not None for event in (request, write, response, score)):
            self.samples.append((edge, request, write, response, score))
        self.last_response = None if response is None else response[0]


class GrantFlightMonitor(CacheStreamMonitor):
    """Observe slice-0 GrantBuffer allocation state alongside the public handshakes."""

    def __init__(self, dut):
        super().__init__(dut, all_chi_channels=True)
        self.slots = []
        self.grant = _registered_pins(dut, "L2TopDut_top.L2Top.inner_l2cache.slices_0.grantBuf.", (
            "io_d_task_valid", "io_d_task_bits_task_opcode", "io_d_task_bits_task_mergeA",
            "io_d_task_bits_task_sourceId", "io_d_task_bits_task_tag", "io_d_task_bits_task_set",
            "inflight_insertIdx", "io_e_valid", "io_e_bits_sink",
            *(f"inflightGrant_{slot}_{field}" for slot in range(16)
              for field in ("valid", "bits_set", "bits_tag")),
        ))

    def sample(self, edge, read):
        super().sample(edge, read)

        def value(key):
            return int(self.grant[key].value)

        occupied = {
            slot: (value(f"inflightGrant_{slot}_bits_set"), value(f"inflightGrant_{slot}_bits_tag"))
            for slot in range(16) if value(f"inflightGrant_{slot}_valid")
        }
        insert = None
        if value("io_d_task_valid") and (
            value("io_d_task_bits_task_opcode") in (4, 5) or value("io_d_task_bits_task_mergeA")
        ):
            insert = (
                value("inflight_insertIdx"), value("io_d_task_bits_task_sourceId"),
                value("io_d_task_bits_task_set"), value("io_d_task_bits_task_tag"),
            )
        ack = value("io_e_bits_sink") if value("io_e_valid") else None
        self.slots.append((edge, occupied, insert, ack))


class SnoopBurstMonitor(CacheStreamMonitor):
    """Record valid windows on both sides of the B queue and the C return."""

    b_fields = ("param", "address", "data")

    def __init__(self, dut):
        super().__init__(dut, include_icache=True, all_chi_channels=True, allow_lane_zero_probe=True)
        self.b_inner, self.b_outer, self.c_inner, self.c_outer = [], [], [], []
        self.inner = _registered_pins(dut, "L2TopDut_top.L2Top.inner_l2cache.auto_in_0_", (
            "b_valid", "b_ready", "b_bits_opcode", "b_bits_param", "b_bits_address",
            "c_valid", "c_ready", *(f"c_bits_{field}" for field in TL_FIELDS["c"][:-1]),
        ))

    @staticmethod
    def _capture(events, edge, read, channel, fields):
        if read(f"{channel}_valid"):
            events.append((
                edge, read(f"{channel}_ready"), tuple(read(f"{channel}_bits_{field}") for field in fields),
            ))

    def sample(self, edge, read):
        super().sample(edge, read)

        def inside(pin):
            return int(self.inner[pin].value)

        def outside(pin):
            return read(f"auto_inner_l1_l2_fabric_in_0_{pin}")

        self._capture(self.b_inner, edge, inside, "b", ("opcode", "param", "address"))
        self._capture(self.b_outer, edge, outside, "b", self.b_fields)
        self._capture(self.c_inner, edge, inside, "c", TL_FIELDS["c"][:-1])
        self._capture(self.c_outer, edge, outside, "c", TL_FIELDS["c"])
