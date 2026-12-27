"""CoupledL2 observations for the unused-CDP-line eviction histories."""

from dataclasses import dataclass


@dataclass(frozen=True)
class FilterWrite:
    edge: int
    group: int
    tag: int
    slot: int
    hit: int
    evict: int
    way: int
    counters: tuple[int, ...]
    before: int
    after: int


class CdpEvictionMonitor:
    """Sample both sides of accepted requests and the next edge's state."""

    def __init__(self, replay, *, trace_hold=False):
        self.replay = replay
        self.trace_hold = trace_hold
        self.query_activity = []
        self.held = []
        self.requests = []
        self.responses = []
        self.consumed = []
        self.sent = []
        self.routed = []
        self.refills = []
        self.evictions = []
        self.triggers = []
        self.used = []
        self.queries = []
        self.writes = []
        self._pending_write = None

        def pins(prefix, *names):
            return replay.internal(tuple(prefix + name for name in names))

        def port(prefix, name, *fields):
            return (
                pins(prefix, name + "valid", name + "ready"),
                pins(prefix, *(name + "bits_" + field for field in fields)),
            )

        cdp = "prefetcher.cdp."
        send = cdp + "sendUnit."
        pipe = cdp + "ftTrainPipe."
        table = cdp + "filterTable."
        pft_fields = ("tag", "set", "vaddr", "source", "pfSource", "needT")
        self._send = port(send, "io_out_", *pft_fields)
        self._tlb = port(send, "io_tlbReq_req_", "vaddr", "isPrefetch")
        self._tlb_valid = pins(send, "tlb_s3_valid", "tlb_s3_rsp_valid")
        self._tlb_result = pins(
            send, "tlb_s3_addr", "tlb_s3_rsp_bits_paddr_0", "tlb_s3_rsp_bits_miss", "s3_drop",
        )
        self._routed = [
            port(f"slices_{lane}.", "io_prefetch_req_", *pft_fields) for lane in range(4)
        ]
        self._trigger = port(
            pipe, "io_trainTrigger_", "cdp_filter_train_evict", "cdp_filter_train_hit",
            "evict_tag", "evict_set", "tag", "set",
        )
        self._query = port(pipe, "io_queryReq_", "setIdx")
        if trace_hold:
            self._s1 = pins(pipe, "s1_ready", "s1_task_setIdx", "s1_task_tag",
                            "s1_task_offset", "s1_task_isUsed", "s1_task_isEvict")
        train_fields = ("set", "tag", "way", *(f"sat_{slot}" for slot in range(64)))
        self._train = port(pipe, "io_trainReq_", *train_fields)
        self._sink = port(table, "io_trainReq_", *train_fields)
        self._write = pins(table, "trainFire")
        self._decision = pins(pipe, "s3_task_r_offset", "s3_hit", "s3_task_r_isEvict")
        self._states = pins(pipe, *(f"state_vec_{group}" for group in range(64)))
        self._main = []
        for lane in range(4):
            main = f"slices_{lane}.mainPipe."
            self._main.append((
                pins(main, "io_tagWReq_valid", "cdp_filter_train_evict"),
                pins(main, "io_tagWReq_bits_wtag", "io_tagWReq_bits_set",
                     "io_metaWReq_valid", "io_metaWReq_bits_wmeta_accessed",
                     "io_metaWReq_bits_wmeta_prefetch", "io_metaWReq_bits_wmeta_prefetchSrc",
                     "io_replResp_bits_retry"),
                pins(main, "io_replResp_bits_tag", "io_replResp_bits_set",
                     "task_s3_valid", "mshr_refill_s3", "task_s3_bits_replTask",
                     "io_replResp_bits_meta_accessed", "io_replResp_bits_meta_prefetch",
                     "io_replResp_bits_meta_prefetchSrc", "io_replResp_bits_retry"),
            ))

    def _fire(self, port):
        return self.replay.sample(port[0]) == (1, 1)

    def _payload(self, port):
        return self.replay.sample(port[1])

    def observe_translation(self, edge):
        get = self.replay.value
        prefix = "io_l2_tlb_req_"
        assert not (get(prefix + "pmp_resp_ld") or get(prefix + "pmp_resp_mmio")), (
            edge, "unexpected PMP denial",
        )
        public = get(prefix + "req_valid")
        assert public == self._fire(self._tlb), (edge, "CDP/TLB handshake")
        if public:
            va = get(prefix + "req_bits_vaddr")
            assert self._payload(self._tlb) == (va, 1)
            assert get(prefix + "req_bits_isPrefetch") == 1
            self.requests.append((edge, va))
        if get(prefix + "resp_valid"):
            response = tuple(get(prefix + "resp_bits_" + field) for field in (
                "paddr_0", "miss", "pbmt", "excp_0_gpf_ld", "excp_0_pf_ld", "excp_0_af_ld",
            ))
            self.responses.append((edge, response))
        if self.replay.sample(self._tlb_valid) == (1, 1):
            self.consumed.append((edge, *self.replay.sample(self._tlb_result)))

    def observe(self, edge):
        sample = self.replay.sample
        if self._fire(self._send):
            self.sent.append((edge, self._payload(self._send)))
        for lane, routed in enumerate(self._routed):
            if self._fire(routed):
                self.routed.append((edge, lane, self._payload(routed)))

        for lane, (valid, refill, evict) in enumerate(self._main):
            fill_fired, eviction_fired = sample(valid)
            if fill_fired:
                tag, index, *metadata = sample(refill)
                address = (tag << 18) | (index << 8) | (lane << 6)
                self.refills.append((edge, address, *metadata))
            if eviction_fired:
                tag, index, *metadata = sample(evict)
                address = (tag << 18) | (index << 8) | (lane << 6)
                self.evictions.append((edge, address, *metadata))

        if self._fire(self._trigger):
            evict, used, evict_tag, evict_set, tag, index = self._payload(self._trigger)
            if evict:
                self.triggers.append((edge, (evict_tag << 16) | (evict_set << 6), used))
            if used:
                self.used.append((edge, (tag << 16) | (index << 6), evict))
        if self._fire(self._query):
            self.queries.append((edge, self._payload(self._query)[0]))
        if self.trace_hold:
            valid, ready = sample(self._query[0])
            s1_ready, *task = sample(self._s1)
            if not s1_ready:
                self.held.append(edge)
            if valid:
                self.query_activity.append((edge, ready, s1_ready, self._payload(self._query)[0], *task))
        if self._pending_write is not None:
            stamp, group, *payload = self._pending_write
            self.writes.append(FilterWrite(stamp, group, *payload, int(self._states[group].value)))
            self._pending_write = None

        fired = self._fire(self._train)
        assert fired == self._fire(self._sink) == bool(sample(self._write)[0]), (
            edge, "FilterTable valid/ready disagrees with trainFire",
        )
        if fired:
            request = self._payload(self._train)
            assert request == self._payload(self._sink), (edge, "FilterTable write payload mismatch")
            group, tag, way, *counters = request
            slot, hit, evict = sample(self._decision)
            self._pending_write = (
                edge, group, tag, slot, hit, evict, way, tuple(counters),
                int(self._states[group].value),
            )

    def terminal_state(self):
        assert self._pending_write is None, "last accepted FilterTable state update unobserved"
        return self.replay.sample(self._states)


class SentUnitMonitor(CdpEvictionMonitor):
    """Record candidate admission and physical slot lifetimes alongside translation."""

    def __init__(self, replay):
        super().__init__(replay)
        prefix = "prefetcher.cdp.sendUnit."
        self._candidate = replay.internal(tuple(prefix + name for name in (
            "io_in_valid", "io_in_bits_pfVAddr", "io_in_bits_pfDepth",
        )))
        self._slots = tuple(replay.internal(tuple(prefix + name for name in (
            f"valids_{index}", f"entries_{index}_vTag", f"entries_{index}_pfDepth",
            f"entries_{index}_paddrValid", f"entries_{index}_pTag",
        ))) for index in range(16))
        self._chosen = replay.internal(tuple(prefix + name for name in (
            "pft_s2_chosen_idx", "io_out_bits_cdpPfDepth",
        )))
        self.states = []
        self.admissions = []
        self.issues = []

    def observe(self, edge):
        super().observe(edge)
        if edge < 3300:
            return
        sample = self.replay.sample
        active = {}
        for index, pins in enumerate(self._slots):
            valid, tag, depth, translated, physical = sample(pins)
            if valid:
                active[index] = (tag << 6, depth, translated, physical << 6)
        self.states.append((edge, active))
        valid, va, depth = sample(self._candidate)
        if valid:
            # SentUnit's input ready is tied high in the frozen source. Its
            # membership / allocation decision is checked at the next edge.
            self.admissions.append((edge, va, depth))
        if self._fire(self._send):
            chosen, depth = sample(self._chosen)
            tag, set_index, *_ = self._payload(self._send)
            self.issues.append((edge, chosen, ((tag << 10) | set_index) << 6, depth))


class SentUnitPeer:
    """Keep the existing cold/training lifetime, then respond to actual legal requests.

    This derives local stimulus in memory. The supplied parent vector is immutable.
    All translated virtual addresses and physical bytes are predetermined by the
    pointer plan, while transaction identities come from actual accepted REQs.
    """

    CHI = "io_lcreditCHI_"
    TLB = "io_l2_tlb_req_"
    HANDOVER = 3320

    def __init__(self, replay, pointer_words, translations):
        self.replay = replay
        self.translations = translations
        self.expected_lines = set(translations.values())
        self.requests = set()
        self.pages_seen = set()
        self.last_data = 3307
        self.chi_cursor = 0

        # Prefix of the frozen seven-conflict control through pointer GrantAck.
        # Replace only the controlled backing-store bytes of the demanded line.
        # No caller mutates the archived vector.
        data = sum(word << (64 * index) for index, word in enumerate(pointer_words))
        low = replay.changes[3306][self.CHI + "rx_dat_flit"]
        self.templates = (low, replay.changes[3307][self.CHI + "rx_dat_flit"])
        assert (low >> 130) & ((1 << 256) - 1) == 0x8000008FC0
        replay.changes[3306][self.CHI + "rx_dat_flit"] = self._data_word(low, data)
        replay.changes = {edge: delta for edge, delta in replay.changes.items()
                          if edge < self.HANDOVER}

    @staticmethod
    def _data_word(template, data):
        parity = sum((1 ^ (byte.bit_count() & 1)) << index
                     for index, byte in enumerate(data.to_bytes(32, "little")))
        return ((template & ~(((1 << 288) - 1) << 130)) |
                (data << 130) | (parity << 386))

    def _set(self, edge, **levels):
        assert edge < self.replay.edge_count, ("peer exceeded bounded horizon", edge)
        self.replay.changes.setdefault(edge, {}).update(levels)

    def _response(self, edge, va):
        assert va in self.translations, (edge, "unexpected full TLB VA", hex(va))
        page = va >> 12
        miss = page not in self.pages_seen
        self.pages_seen.add(page)
        valid = self.TLB + "resp_valid"
        addr = self.TLB + "resp_bits_paddr_0"
        kind = self.TLB + "resp_bits_miss"
        self._set(edge + 1, **{valid: 1, addr: 0 if miss else self.translations[va], kind: int(miss)})
        self._set(edge + 2, **{valid: 0, addr: 0, kind: 0})

    def _replenish(self, edge, channel):
        credit = self.CHI + channel + "_lcrdv"
        self._set(edge + 1, **{credit: 1})
        self._set(edge + 2, **{credit: 0})

    def _respond_to_read(self, edge, req):
        address = (req >> 72) & ((1 << 48) - 1)
        assert (req >> 62) & 127 == 0x26 and address in self.expected_lines, (
            edge, "unexpected CDP prefetch", hex(address),
        )
        assert address not in self.requests, (edge, "duplicate CDP prefetch", hex(address))
        self.requests.add(address)
        dbid = len(self.requests) + 2  # the two prefix demand reads used DBIDs 1,2
        tid = (req >> 26) & 0xFFF
        first = max(edge + 6, self.last_data + 2)
        prefix = self.CHI + "rx_dat_"
        self._set(first - 1, **{prefix + "flitpend": 1})
        for index, template in enumerate(self.templates):
            word = self._data_word(template, 0)
            word = (word & ~((0xFFF << 26) | (0xFFF << 65))) | (tid << 26) | (dbid << 65)
            self._set(first + index, **{prefix + "flitv": 1, prefix + "flit": word,
                                       prefix + "flitpend": 1})
        self.last_data = first + 1
        self._set(first + 2, **{prefix + "flitv": 0, prefix + "flit": 0,
                                prefix + "flitpend": 0})

    def observe(self, edge):
        if edge < self.HANDOVER:
            self.chi_cursor = len(self.replay.chi)
            return
        get = self.replay.value
        if get(self.TLB + "req_valid"):
            self._response(edge, get(self.TLB + "req_bits_vaddr"))
        for stamp, channel, word in self.replay.chi[self.chi_cursor:]:
            assert stamp == edge
            if channel in ("tx_req", "tx_rsp"):
                self._replenish(edge, channel)
            if channel == "tx_req":
                self._respond_to_read(edge, word)
        self.chi_cursor = len(self.replay.chi)
