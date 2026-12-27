"""Sample the dedicated MMIO boundary and the currently selected bridge entry."""


from ..model import mmio_memory_word


class MmioMonitor:
    A_FIELDS = ("opcode", "size", "source", "address", "mask", "data", "corrupt",
                "user_memBackType_MM", "user_memPageType_NC")
    D_FIELDS = ("opcode", "size", "source", "denied", "corrupt", "data")
    REQ_FIELDS = ("txnID", "opcode", "size", "addr", "allowRetry", "order", "pCrdType",
                  "memAttr_device", "memAttr_ewa")
    PREFIX = "auto_mmioBridge_mmio_in_"

    def __init__(self, replay, entry=0):
        self.replay = replay
        prefix = f"mmioBridge.entries_{entry}."
        self.ready = replay.internal(tuple(prefix + name for name in (
            "io_req_ready", "w_readreceipt", "io_waitOnReadReceipt",
        )))
        self.allocs = tuple(replay.internal(tuple(f"mmioBridge.entries_{index}.io_req_" + name
                                                  for name in ("valid", "ready")))
                            for index in range(16))
        self.ports = {}
        for name, fields in (
            ("req", self.A_FIELDS), ("resp", self.D_FIELDS),
            ("chi_tx_req", self.REQ_FIELDS),
            ("chi_rx_rsp", ("opcode", "srcID", "respErr", "dbID")),
            ("chi_rx_dat", ("respErr", "dataCheck", "poison")),
            ("chi_tx_dat", ("tgtID", "txnID", "respErr", "ccID", "dataID", "be",
                            "dataCheck", "poison")),
        ):
            valid, = replay.internal((prefix + f"io_{name}_valid",))
            ready = None if name == "chi_rx_rsp" else replay.internal((prefix + f"io_{name}_ready",))[0]
            # The native entry and bridge RX 256-bit input aliases are absent.
            # Compare full actual link data separately, and compare the selected
            # applicable 64-bit word at the actual entry and public D handshakes.
            payload = replay.internal(tuple(prefix + f"io_{name}_bits_" + field for field in fields))
            self.ports[name] = valid, ready, payload
        self.a = []
        self.d = []
        self.local = {key: [] for key in self.ports}
        self.states = []
        self.allocations = []

    def observe(self, edge):
        replay = self.replay
        get = replay.value
        sample = replay.sample
        self.states.append((edge, *sample(self.ready)))
        for index, pins in enumerate(self.allocs):
            if sample(pins) == (1, 1):
                self.allocations.append((edge, index))
        for channel, fields, events in (
            ("a", (*self.A_FIELDS, "param"), self.a),
            ("d", (*self.D_FIELDS, "param", "sink"), self.d),
        ):
            prefix = self.PREFIX + channel + "_"
            if get(prefix + "valid"):
                values = tuple(get(prefix + "bits_" + field) for field in fields)
                events.append((edge, get(prefix + "ready"), values))
        for name, (valid, ready, payload) in self.ports.items():
            if int(valid.value):
                enabled = 1 if ready is None else int(ready.value)
                self.local[name].append((edge, enabled, sample(payload)))


class MmioReadHome:
    """Respond to accepted link requests for the fixed, controlled HN 2."""

    def __init__(self, replay, *, retry_type=None, delayed_receipt=None, read_slots=None, retry_slot=0):
        self.replay = replay
        self.retry_type = retry_type
        self.delayed_receipt = delayed_receipt
        self.read_slots = read_slots
        self.served_addresses = set()
        self.attempts = 0
        self.retry_slot = retry_slot
        self.rejected_edge = None
        for edge, changes in replay.changes.items():
            if edge <= 1066:
                continue
            if retry_type is not None and read_slots is None:
                for key in tuple(changes):
                    if key.startswith(MmioMonitor.PREFIX + "a_"):
                        del changes[key]
            for key in tuple(changes):
                if key.startswith(("io_lcreditCHI_rx_rsp_flit", "io_lcreditCHI_rx_dat_flit")) or key == (
                    "io_lcreditCHI_tx_req_lcrdv"
                ):
                    del changes[key]

    def _schedule(self, channel, edge, word):
        changes = self.replay.changes
        pend, valid, payload = ("io_lcreditCHI_" + channel + "_flit" + field
                                for field in ("pend", "v", ""))
        changes.setdefault(edge - 1, {})[pend] = 1
        changes.setdefault(edge, {}).update({valid: 1, payload: word})
        changes.setdefault(edge + 1, {}).update({pend: 0, valid: 0, payload: 0})

    def observe(self, edge):
        if not self.replay.chi or self.replay.chi[-1][:2] != (edge, "tx_req"):
            return
        word = self.replay.chi[-1][2]
        self.attempts += 1
        first = self.attempts == 1
        txn = (word >> 26) & 0xfff
        rn = (word >> 15) & 0x7ff
        address = (word >> 72) & ((1 << 48) - 1)
        allow_retry = (word >> 122) & 1
        credit_type = (word >> 125) & 15
        retry = self.rejected_edge is not None and txn == 0x800 + self.retry_slot
        behind_receipt = not first and self.delayed_receipt is not None
        if self.read_slots is None:
            assert self.attempts <= 2, (edge, "extra MMIO REQ")
            slot = int(behind_receipt)
            expected_address = 0x80200028 if behind_receipt else 0x80200000
        else:
            assert address in self.read_slots and (retry or address not in self.served_addresses), (
                edge, "MMIO HN unplanned or repeated read", hex(address)
            )
            slot = self.read_slots[address]
            expected_address = address
        assert (txn, rn, address, allow_retry, credit_type) == (
            0x800 + slot, 0, expected_address, int(not retry), self.retry_type if retry else 0,
        ), (edge, "MMIO HN unexpected routed request", hex(word))
        self.served_addresses.add(address)
        if retry:
            assert edge > self.rejected_edge + 30, (edge, "MMIO reissue before PCrdGrant")
        if behind_receipt:
            assert edge > self.delayed_receipt, (edge, "MMIO later REQ before ReadReceipt")
        changes = self.replay.changes
        changes.setdefault(edge + 1, {})["io_lcreditCHI_tx_req_lcrdv"] = 1
        changes.setdefault(edge + 2, {})["io_lcreditCHI_tx_req_lcrdv"] = 0

        endpoint = (2 << 15) | (rn << 4)
        response = endpoint | (txn << 26)
        if slot == self.retry_slot and self.retry_type is not None and not retry:
            self.rejected_edge = edge
            # E.b Fig. 2-34: reject the selected attempt and send one matching
            # credit later. PCrdGrant has a zero TxnID in this exchange.
            qos = word & 15
            credit = self.retry_type << 66
            self._schedule("rx_rsp", edge + 6, response | (3 << 38) | credit | qos)
            self._schedule("rx_rsp", edge + 30, endpoint | (7 << 38) | credit | qos)
            return

        receipt_edge = self.delayed_receipt if first and self.delayed_receipt is not None else edge + 6
        self._schedule("rx_rsp", receipt_edge, response | (8 << 38))
        segment = 2 * ((address % 64) // 32)
        payload = mmio_memory_word(address - address % 32, 32)
        parity = sum((1 ^ ((payload >> (8 * lane)) & 255).bit_count() % 2) << lane
                     for lane in range(32))
        data = (response | (2 << 38) | (4 << 49) | (2 << 55) | (segment << 77) |
                (segment << 79) | (0xffffffff << 98) | (payload << 130) | (parity << 386))
        self._schedule("rx_dat", edge + 10, data)
