"""Sample the prefetch acceptance and retirement boundaries at the published L2Top."""

from .cache_stream import CacheStreamMonitor, _registered_pins


L2 = "L2TopDut_top.L2Top.inner_l2cache."
TLB = "io_l2_tlb_req_"
DAT_DATA_SHIFT = 130
DAT_CHECK_SHIFT = 386
DAT_PAYLOAD_MASK = ((1 << 288) - 1) << DAT_DATA_SHIFT
RESPONSE_FIELDS = ("paddr_0", "pbmt_0", "miss", "excp_0_gpf_ld", "excp_0_pf_ld", "excp_0_af_ld")


class PrefetchMonitor(CacheStreamMonitor):
    """Preserve registered pre-edge events for the independent ledgers."""

    def __init__(self, dut, *, burst):
        super().__init__(dut, allow_tlb=True, include_icache=not burst)
        self.burst = burst
        self.tlb_requests = []
        self.tlb_responses = []
        self.filter_samples = []
        self.prefetch_accepted = []
        self.consumed = []
        self.freed = []
        self.icache_route = []
        self.prefetch = _registered_pins(
            dut, L2 + "prefetcher.io_req_",
            tuple(f"{bank}_{field}" for bank in range(4)
                  for field in ("valid", "ready", "bits_tag", "bits_set", "bits_vaddr",
                                "bits_needT", "bits_source", "bits_pfSource")),
        )
        grant_fields = ("valid", "bits_task_opcode", "bits_task_fromL2pft", "bits_task_set",
                        "bits_task_tag", "bits_task_denied", "bits_task_corrupt",
                        "bits_task_mshrId", "bits_task_sourceId")
        mshr_fields = ("io_status_valid", "io_status_bits_will_free",
                       "io_status_bits_reqTag", "io_status_bits_set")
        self.grants = [
            _registered_pins(dut, f"{L2}slices_{bank}.grantBuf.io_d_task_", grant_fields)
            for bank in range(4)
        ]
        self.mshrs = [
            _registered_pins(dut, f"{L2}slices_{bank}.mshrCtl.mshrs_",
                             tuple(f"{slot}.{field}" for slot in range(16) for field in mshr_fields))
            for bank in range(4)
        ]
        if burst:
            self.filter = _registered_pins(
                dut, L2 + "prefetcher.vbop.reqFilter.",
                ("s1_valid", "io_in_req_valid", "io_in_req_bits_full_vaddr",
                 "io_in_req_bits_samePagePaddrValid", "io_out_req_valid",
                 "io_out_req_ready", "io_out_req_bits_vaddr")
                + tuple(f"valids_{slot}" for slot in range(16))
                + tuple(f"entries_{slot}_vaddrNoOffset" for slot in range(16)),
            )
        else:
            self.icache_source = [
                _registered_pins(dut, L2 + f"auto_in_{bank}_a_", ("bits_source",))
                for bank in range(4)
            ]

    def sample(self, edge, read):
        before = len(self.routes)
        super().sample(edge, read)
        if not self.burst and len(self.routes) != before:
            for route_edge, bank, opcode, pa in self.routes[before:]:
                if opcode == 4:
                    assert bank == pa >> 6 & 3, (edge, "unexpected ICache bank", bank, pa)
                    source = int(self.icache_source[bank]["bits_source"].value)
                    self.icache_route.append((route_edge, pa, source))
        if read(TLB + "req_valid"):
            self.tlb_requests.append((edge, read(TLB + "req_bits_vaddr"), read(TLB + "req_bits_fromHwPrefetch")))
        if read(TLB + "resp_valid"):
            values = tuple(read(TLB + "resp_bits_" + field) for field in RESPONSE_FIELDS)
            self.tlb_responses.append((edge, values, read("io_l2_pmp_resp_ld"), read("io_l2_pmp_resp_mmio")))
        if edge < 66900:
            return

        for bank, (grant, mshrs) in enumerate(zip(self.grants, self.mshrs, strict=True)):
            def request(field):
                return int(self.prefetch[f"{bank}_{field}"].value)

            def datum(field):
                return int(grant[field].value)

            if request("valid") and request("ready"):
                pa = (request("bits_tag") << 16) | (request("bits_set") << 6)
                fields = (request("bits_vaddr") << 6, request("bits_needT"),
                          request("bits_source"), request("bits_pfSource"))
                self.prefetch_accepted.append((edge, bank, pa, fields))
            if (datum("valid") and datum("bits_task_fromL2pft") and datum("bits_task_opcode") == 2):
                pa = (datum("bits_task_tag") << 18) | (datum("bits_task_set") << 8) | (bank << 6)
                fields = (datum("bits_task_denied"), datum("bits_task_corrupt"),
                          datum("bits_task_mshrId"), datum("bits_task_sourceId"))
                self.consumed.append((edge, pa, fields))

            for slot in range(16):
                def state(field):
                    return int(mshrs[f"{slot}.io_status_{field}"].value)

                if state("valid") and state("bits_will_free"):
                    pa = (state("bits_reqTag") << 18) | (state("bits_set") << 8) | (bank << 6)
                    self.freed.append((edge, pa, slot))
        if self.burst:
            self._sample_filter(edge)

    def _sample_filter(self, edge):
        def get(name):
            return int(self.filter[name].value)

        slots = {slot: get(f"entries_{slot}_vaddrNoOffset") << 6
                 for slot in range(16) if get(f"valids_{slot}")}
        offered = None
        if get("io_in_req_valid"):
            offered = get("io_in_req_bits_full_vaddr"), get("io_in_req_bits_samePagePaddrValid")
        retired = None
        if get("io_out_req_valid") and get("io_out_req_ready"):
            retired = get("io_out_req_bits_vaddr") << 6
        self.filter_samples.append((edge, slots, offered, get("s1_valid"), retired))


class PrefetchPayloadDriver:
    """Supply address-owned CompData and offer two serialized post-fill Gets."""

    def __init__(self, payloads, hot_gets, start):
        self.payloads = payloads
        self.hot_gets = tuple(hot_gets)
        self.start = start
        self.reads = {}
        self.index = 0
        self.beats = 0
        self.accepted = False

    def prepare(self, edge, read):
        pins = {}
        rx = "io_chi_rx_dat_"
        if read(rx + "flitv"):
            word = read(rx + "flit")
            txn = (word >> 26) & 0xFFF
            if txn in self.reads:
                pa = self.reads[txn]
                data_id = (word >> 79) & 3
                assert data_id in (0, 2), ("peer DataID", txn, data_id)
                payload = self.payloads[pa][data_id // 2]
                check = 0
                for byte in reversed(payload.to_bytes(32, "little")):
                    check = (check << 1) | (1 ^ (byte.bit_count() & 1))
                pins[rx + "flit"] = (word & ~DAT_PAYLOAD_MASK) | (payload << DAT_DATA_SHIFT) | (check << DAT_CHECK_SHIFT)
        if edge >= self.start:
            a = "auto_inner_l1_l2_fabric_in_2_a_"
            offer = self.index < len(self.hot_gets) and not self.accepted
            pins[a + "valid"] = int(offer)
            if offer:
                pins.update({a + "bits_" + key: value for key, value in self.hot_gets[self.index].fields.items()})
        return pins

    def observe(self, edge, read):
        if read("io_chi_tx_req_flitv"):
            word = read("io_chi_tx_req_flit")
            txn = (word >> 26) & 0xFFF
            pa = (word >> 72) & ((1 << 48) - 1)
            if pa in self.payloads:
                assert txn not in self.reads, ("prefetch peer reused live TxnID", edge, txn)
                self.reads[txn] = pa
        if read("io_chi_rx_dat_flitv"):
            word = read("io_chi_rx_dat_flit")
            if (word >> 79) & 3 == 2:
                self.reads.pop((word >> 26) & 0xFFF, None)
        if edge < self.start:
            return
        base = "auto_inner_l1_l2_fabric_in_2_"
        if read(base + "a_valid") and read(base + "a_ready"):
            assert not self.accepted
            self.accepted = True
        if read(base + "d_valid") and read(base + "d_ready"):
            assert self.accepted
            self.beats += 1
            if self.beats == 2:
                self.index += 1
                self.beats = 0
                self.accepted = False

    def finish(self):
        assert not self.reads and not self.accepted and self.index == len(self.hot_gets), (
            "nonzero prefetch obligations outstanding", self.reads, self.index, self.beats,
        )
