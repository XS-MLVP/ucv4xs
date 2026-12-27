"""Pre-rise observations for the controlled VBOP competition history."""

from dataclasses import dataclass


@dataclass(frozen=True)
class VbopFrame:
    edge: int
    slots: dict
    offer: tuple | None
    s1_valid: int
    vbop_ready: int
    vbop: tuple | None
    receiver: tuple | None
    bank0_enqueue: tuple | None


class VbopBurstMonitor:
    def __init__(self, replay):
        self.replay = replay
        self.train = []
        self.train_enqueues = []
        self.frames = []
        self.stream_inputs = []
        self.tlb_requests = []
        self.tlb_responses = []
        self.slice_receipts = []
        self._was_active = False

        self._train = self._training_port("vbop.io_train_")
        self._enqueues = self._training_port("vbop_train_buf.io_enq_")
        self._slot_valids = self._pins(*(f"vbop.reqFilter.valids_{slot}" for slot in range(16)))
        self._slot_addresses = self._pins(
            *(f"vbop.reqFilter.entries_{slot}_vaddrNoOffset" for slot in range(16)))
        self._offer = self._pins(
            "vbop.reqFilter.io_in_req_valid", "vbop.reqFilter.s1_valid",
            *("vbop.reqFilter.io_in_req_bits_" + field for field in
              ("full_vaddr", "samePagePaddrValid", "samePagePaddr", "needT", "source")),
        )
        self._vbop = self._pins(
            "vbop.io_req_valid", "vbop.io_req_ready",
            *("vbop.io_req_bits_" + field for field in ("tag", "set", "vaddr", "needT", "source")),
        )
        self._receiver = self._pins("pfRcv.io_req_valid", "pfRcv.io_req_bits_tag",
                                    "pfRcv.io_req_bits_set", "pfRcv.io_req_bits_pfSource")
        self._bank0_enq = self._pins("pftQueue_0.io_enq_valid", "pftQueue_0.io_enq_bits_tag",
                                     "pftQueue_0.io_enq_bits_set", "pftQueue_0.io_enq_bits_pfSource")
        self._tlb_sources = self._pins("tlbReqArb.io_in_0_valid",
                                       "tlbReqArb.io_in_0_bits_vaddr", "tlbReqArb.io_in_1_valid")
        self._to_slice = tuple(self._pins(
            *(f"io_req_{lane}_{field}" for field in
              ("valid", "ready", "bits_tag", "bits_set", "bits_vaddr", "bits_pfSource")))
            for lane in range(4))

    def _pins(self, *names):
        return self.replay.internal(tuple("prefetcher." + name for name in names))

    def _training_port(self, prefix):
        return self._pins(*(prefix + name for name in (
            "valid", "ready", "bits_tag", "bits_set", "bits_vaddr", "bits_needT", "bits_source")))

    def observe_tlb(self, edge):
        value = self.replay.value
        valid = value("io_l2_tlb_req_req_valid")
        vbop, vbop_va, cdp = self.replay.sample(self._tlb_sources)
        if valid or vbop or cdp:
            self.tlb_requests.append((edge, valid, value("io_l2_tlb_req_req_bits_vaddr"),
                                      value("io_l2_tlb_req_req_bits_isPrefetch"), vbop, vbop_va, cdp))
        flags = ("pbmt", "miss", "excp_0_gpf_ld", "excp_0_pf_ld", "excp_0_af_ld")
        if value("io_l2_tlb_req_resp_valid"):
            self.tlb_responses.append((
                edge, value("io_l2_tlb_req_resp_bits_paddr_0"),
                tuple(value("io_l2_tlb_req_resp_bits_" + flag) for flag in flags)
                + (value("io_l2_tlb_req_pmp_resp_ld"), value("io_l2_tlb_req_pmp_resp_mmio")),
            ))

    def observe(self, edge):
        sample = self.replay.sample
        value = self.replay.value
        for pins, events in ((self._train, self.train), (self._enqueues, self.train_enqueues)):
            if all(sample(pins[:2])):
                events.append((edge, sample(pins[2:])))
        if value("auto_pf_recv_in_addr_valid"):
            self.stream_inputs.append((edge, value("auto_pf_recv_in_addr"),
                                       value("auto_pf_recv_in_pf_source")))
        for lane, pins in enumerate(self._to_slice):
            if all(sample(pins[:2])):
                tag, set_id, va, source = sample(pins[2:])
                if source == 8:
                    self.slice_receipts.append((edge, lane, (tag << 16) | (set_id << 6), va << 6))

        offer, s1 = sample(self._offer[:2])
        vbop, ready = sample(self._vbop[:2])
        stream = sample(self._receiver[:1])[0]
        valids = sample(self._slot_valids)
        active = any(valids) or offer or s1 or vbop or stream
        if active or self._was_active:
            slots = {slot: int(self._slot_addresses[slot].value) << 6
                     for slot, valid in enumerate(valids) if valid}
            enqueue = sample(self._bank0_enq[1:]) if sample(self._bank0_enq[:1])[0] else None
            self.frames.append(VbopFrame(
                edge, slots, sample(self._offer[2:]) if offer else None, s1,
                ready, sample(self._vbop[2:]) if vbop else None,
                sample(self._receiver[1:]) if stream else None, enqueue,
            ))
        self._was_active = bool(active)
