"""Monitor accepted CDP translations, fill requests and first FilterTable writes."""

from .cache_stream import CacheStreamMonitor, _registered_pins
from .prefetch import L2, RESPONSE_FIELDS, TLB


def _sample(pins, *fields):
    return tuple(int(pins[field].value) for field in fields)


class CdpEvictionMonitor(CacheStreamMonitor):
    def __init__(self, dut):
        super().__init__(dut, include_icache=True, allow_tlb=True, all_chi_channels=True)
        self.translations = []
        self.responses = []
        self.prefetches = []
        self.victims = []
        self.triggers = []
        self.queries = []
        self.writes = []
        self.state_after_write = None
        self.write_states = {}

        cdp = L2 + "prefetcher.cdp."
        self.table_fire = _registered_pins(dut, cdp + "filterTable.", ("trainFire",))
        pipe = cdp + "ftTrainPipe."
        self.replacement = [
            _registered_pins(dut, f"{L2}slices_{bank}.mainPipe.", (
                "cdp_filter_train_evict", "io_replResp_bits_meta_accessed",
                "io_replResp_bits_meta_prefetch", "io_replResp_bits_meta_prefetchSrc", "io_replResp_bits_retry",
            )) for bank in range(4)
        ]
        self.trigger = _registered_pins(dut, pipe + "io_trainTrigger_", (
            "valid", "ready", "bits_cdp_filter_train_evict", "bits_evict_tag", "bits_evict_set",
        ))
        self.query = _registered_pins(dut, pipe + "io_queryReq_", ("valid", "ready", "bits_setIdx"))
        self.training_fields = ("bits_set", "bits_tag", "bits_way") + tuple(f"bits_sat_{i}" for i in range(64))
        self.train = _registered_pins(dut, pipe + "io_trainReq_", ("valid", "ready", *self.training_fields))
        self.table = _registered_pins(
            dut, cdp + "filterTable.io_trainReq_", ("valid", "ready", *self.training_fields),
        )
        self.task = _registered_pins(dut, pipe, ("s3_task_r_offset", "s3_hit", "s3_task_r_isEvict"))
        self.state = _registered_pins(dut, pipe, tuple(f"state_vec_{i}" for i in range(64)))
        request_fields = ("valid", "ready", "bits_tag", "bits_set", "bits_vaddr",
                          "bits_needT", "bits_source", "bits_pfSource")
        self.prefetch = [
            _registered_pins(dut, L2 + f"prefetcher.io_req_{bank}_", request_fields)
            for bank in range(4)
        ]

    def state_snapshot(self):
        return _sample(self.state, *self.state)

    def sample(self, edge, read):
        super().sample(edge, read)
        if self.writes and edge == self.writes[-1][0] + 1:
            self.state_after_write = self.state_snapshot()
            self.write_states[edge - 1] = self.state_after_write
        if read(TLB + "req_valid"):
            self.translations.append((edge, read(TLB + "req_bits_vaddr"), read(TLB + "req_bits_fromHwPrefetch")))
        if read(TLB + "resp_valid"):
            self.responses.append((edge, tuple(read(TLB + "resp_bits_" + field) for field in RESPONSE_FIELDS)))
        assert not read("io_l2_pmp_resp_ld") and not read("io_l2_pmp_resp_mmio"), (edge, "PMP denied target")

        for bank, pins in enumerate(self.prefetch):
            if all(_sample(pins, "valid", "ready")):
                tag, index, va, need_t, source, pf_source = _sample(
                    pins, "bits_tag", "bits_set", "bits_vaddr", "bits_needT", "bits_source", "bits_pfSource",
                )
                self.prefetches.append((edge, bank, (tag << 16) | (index << 6), va << 6, need_t, source, pf_source))

        for bank, pins in enumerate(self.replacement):
            evict, accessed, prefetched, src, retry = _sample(pins, *pins)
            if evict:
                self.victims.append((edge, bank, accessed, prefetched, src, retry))

        valid, ready, evict, tag, index = _sample(self.trigger, *self.trigger)
        if valid and ready and evict:
            self.triggers.append((edge, (tag << 16) | (index << 6)))
        valid, ready, index = _sample(self.query, *self.query)
        if valid and ready:
            self.queries.append((edge, index))

        accepted = all(_sample(self.train, "valid", "ready"))
        assert accepted == all(_sample(self.table, "valid", "ready")) == bool(
            self.table_fire["trainFire"].value
        ), (edge, "FilterTable acceptance")
        if accepted:
            fields = _sample(self.train, *self.training_fields)
            assert fields == _sample(self.table, *self.training_fields), (edge, "FilterTable write payload")
            self.writes.append((edge, fields, _sample(self.task, *self.task), self.state_snapshot()))


class CdpFilterStallMonitor(CdpEvictionMonitor):
    """Capture held query payload, real acceptance, and accepted training history."""

    def __init__(self, dut):
        super().__init__(dut)
        pipe = L2 + "prefetcher.cdp.ftTrainPipe."
        self.stall_pins = _registered_pins(dut, pipe, (
            "s1_ready", "s1_task_setIdx", "s1_task_tag", "io_trainTrigger_bits_cdp_filter_train_hit",
            "io_trainTrigger_bits_tag", "io_trainTrigger_bits_set",
        ))
        self.query_windows = []
        self.blocked = []
        self.trigger_history = []

    def sample(self, edge, read):
        super().sample(edge, read)
        ready, group, tag, hit, trigger_tag, trigger_set = _sample(self.stall_pins, *self.stall_pins)
        valid, accept, query_group = _sample(self.query, *self.query)
        if valid:
            self.query_windows.append((edge, accept, query_group, group, tag))
        if not ready:
            self.blocked.append(edge)
        valid, accept, evict, victim_tag, victim_set = _sample(self.trigger, *self.trigger)
        if valid and accept:
            trigger_pa = ((victim_tag << 16) | (victim_set << 6)) if evict else (
                (trigger_tag << 16) | (trigger_set << 6)
            )
            self.trigger_history.append((edge, evict, hit, trigger_pa))
