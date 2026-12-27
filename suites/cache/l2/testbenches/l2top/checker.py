"""Compare each of the seven public IRQ pairs and account for its window."""

from dataclasses import replace

from toffee import Scoreboard

from suites.cache.l2.testbenches.l2top.coverage import IRQ_LANE_NAMES, IrqHistory, IrqWindow
from suites.cache.l2.testbenches.l2top.model import (
    BeuRegisters, dcache_store_after_zero_fill, expected_access_ack,
    expected_irq_levels, expected_irq_widths,
)
from suites.cache.l2.testbenches.l2top.transactions import (
    CHI_TXN_ID_MASK, CHI_TXN_ID_SHIFT, PEER_DAT, ICacheGet, IrqLevels,
    trunk_acquire_fields, trunk_get_fields,
)


class IrqChecker:
    def __init__(self):
        self._inputs = Scoreboard("CK-SIDE-SAMPLE Tile drive")
        self._input_widths = Scoreboard("CK-SIDE-SAMPLE Tile widths")
        self._outputs = Scoreboard("CK-SIDE-SAMPLE core levels")
        self._output_widths = Scoreboard("CK-SIDE-SAMPLE core widths")

    def check_window(
        self, history: IrqHistory, phase: str, window: IrqWindow, command: IrqLevels
    ) -> IrqWindow:
        """Compare values and sampled widths, then return a completed response."""
        expected = expected_irq_levels(command)
        expected_widths = expected_irq_widths()
        actual_inputs = dict(zip(IRQ_LANE_NAMES, window.inputs, strict=True))
        actual_input_widths = dict(zip(IRQ_LANE_NAMES, window.input_widths, strict=True))
        self._inputs.check(expected=expected, actual=actual_inputs)
        self._input_widths.check(expected=expected_widths, actual=actual_input_widths)

        # A core mismatch leaves this observed window pending at finish.
        observation = history.observe_irq_window(phase, window)
        actual_outputs = dict(zip(IRQ_LANE_NAMES, window.outputs, strict=True))
        actual_output_widths = dict(zip(IRQ_LANE_NAMES, window.output_widths, strict=True))
        self._outputs.check(expected=expected, actual=actual_outputs)
        self._output_widths.check(expected=expected_widths, actual=actual_output_widths)
        history.record_irq_comparison(observation, compared_lanes=tuple(actual_outputs))
        return replace(
            window,
            phase=phase,
            offered=command.asserted,
            accepted=True,
            completed=True,
        )



class ColdLedger:
    """One fresh reset epoch, one (lane 2, Get, source) and two D obligations."""

    def __init__(self, request, coverage):
        self.request = request
        self.coverage = coverage
        self.accepted = self.req = self.completed = None
        self.txn_id = None
        self.dat_count = 0
        self.sinks = []
        self.d_stalls = [0, 0]
        self.rx_credits = 0
        self.tx_credits = 0
        self.rsp_credits = 0
        self.bus = Scoreboard("ICache Get actual vs command")
        self.events = []

    def record(self, event, cycle):
        self.events.append((event, cycle))
        self.coverage.sample({"checked": event})
        print("cold Get", cycle, event)

    def peer_dat(self, index):
        assert self.req is not None and self.txn_id is not None, "peer needs a checked REQ"
        if self.request.address == 0x80000000:
            return PEER_DAT[index]
        # Rebind the alternate request's TxnID. Keep payload and response
        # encoding from the frozen OpenLLC vector.
        return (PEER_DAT[index] & ~CHI_TXN_ID_MASK) | (self.txn_id << CHI_TXN_ID_SHIFT)

    def _check_d(self, fields):
        assert self.accepted is not None and self.dat_count == 2, "unsolicited or early D"
        index = len(self.sinks)
        assert index < 2, "extra D"
        expected = expected_access_ack(self.request, PEER_DAT[index])
        for key, value in expected.items():
            assert fields[key] == value, (
                f"lane 2 beat {index} D {key}: {fields[key]:#x} != {value:#x}"
            )
        return index

    def consume_d(self, cycle, fields):
        index = self._check_d(fields)
        self.sinks.append(fields["sink"])
        print(f"D{index} data={fields['data']:#066x} sink={fields['sink']:#x}")
        self.record(f"d{index}", cycle)
        if index == 1:
            self.completed = cycle

    def ready_for_d(self, stalls_per_beat):
        index = len(self.sinks)
        return index == len(self.d_stalls) or self.d_stalls[index] >= stalls_per_beat

    def observe_d(self, cycle, sample):
        if not sample["d_valid"]:
            return
        assert self.events and self.events[-1][1] < cycle, "early D beat"
        fields = {key[2:]: value for key, value in sample.items() if key.startswith("d_")}
        if sample["d_ready"]:
            self.consume_d(cycle, fields)
        else:
            index = self._check_d(fields)
            self.d_stalls[index] += 1
            self.events.append((f"d{index}_stall", cycle))
            print(f"cold Get {cycle} D{index} valid=1 ready=0 data={fields['data']:#066x}")

    def observe(self, cycle, s, drive):
        self.bus.check(expected=drive, actual={k: s[k] for k in drive})
        assert s["node"] == 0
        assert not any(v for k, v in s.items() if k.endswith(("_a", "_d"))), (
            f"other client active at {cycle}"
        )
        assert not s["tx_dat_flitv"], "unexpected outgoing DAT"
        if s["tx_rsp_flitv"]:
            assert self.rsp_credits > 0, "uncredited RSP"
            self.rsp_credits -= 1
            print("TX RSP observed", cycle)
        if s["a_valid"]:
            assert self.accepted is None, "duplicate A"
            self.bus.check(expected=self.request.fields,
                           actual={k: s["a_" + k] for k in self.request.fields})
            if s["a_ready"]:
                self.accepted = cycle
                self.record("accepted", cycle)
        if s["tx_req_flitv"]:
            assert self.accepted and self.accepted < cycle and self.req is None
            assert self.tx_credits > 0 and s["tx_linkactiveack"] and s["tx_linkactivereq"]
            self.tx_credits -= 1
            flit = s["tx_req_flit"]
            print(f"REQ={flit:#x}")
            assert (flit >> 62) & 127 == 0x26, "ReadNotSharedDirty"
            assert (flit >> 72) & ((1 << 48) - 1) == self.request.address
            assert (flit >> 69) & 7 == self.request.size
            assert (flit >> 15) & 2047 == 0, "RN0"
            txn_id = (flit & CHI_TXN_ID_MASK) >> CHI_TXN_ID_SHIFT
            if self.request.address == 0x80000000:
                assert (flit & CHI_TXN_ID_MASK) == (PEER_DAT[0] & CHI_TXN_ID_MASK), "peer TxnID"
            self.txn_id = txn_id
            self.req = cycle
            self.record("request", cycle)
        if s["rx_dat_flitv"]:
            assert self.req and self.req < cycle and self.dat_count < 2
            assert self.rx_credits > 0 and s["rx_linkactiveack"] and s["rx_linkactivereq"]
            self.rx_credits -= 1
            dat = s["rx_dat_flit"]
            assert (dat & ~CHI_TXN_ID_MASK) == (PEER_DAT[self.dat_count] & ~CHI_TXN_ID_MASK), (
                "peer response encoding, bytes or order"
            )
            assert (dat >> 79) & 3 == 2 * self.dat_count, "DataID"
            assert (dat >> 4) & 2047 == 0, "DAT target RN0"
            assert (dat & CHI_TXN_ID_MASK) >> CHI_TXN_ID_SHIFT == self.txn_id, "DAT TxnID"
            self.record(f"dat{2 * self.dat_count}", cycle)
            self.dat_count += 1
        self.observe_d(cycle, s)
        self.rx_credits += s["rx_dat_lcrdv"]
        self.tx_credits += s["tx_req_lcrdv"]
        self.rsp_credits += s["tx_rsp_lcrdv"]

    def finish(self, cycle):
        assert self.completed and cycle >= self.completed + 12, (
            f"cold Get outstanding at harness cutoff {cycle}: {self.events}, "
            f"RX credits={self.rx_credits}, TX credits={self.tx_credits}"
        )
        self.record("settled", cycle)
        return tuple(self.events), tuple(self.sinks)


class CdpTlbLedger:
    """Match the no-miss replay's untagged TLB responses at the public pins."""

    def __init__(self, translations, page_bytes):
        self.translations = translations
        self.physical_pages = {pa: va // page_bytes for va, pa in translations.items()}
        self.page_bytes = page_bytes
        self.pending = None
        self.completed_pages = {}
        self.responses = []

    def request(self, tick, va, is_prefetch):
        assert is_prefetch == 1 and va in self.translations, (tick, "unexpected TLB request", hex(va))
        assert self.pending is None, (tick, "overlapping untagged TLB requests", self.pending)
        assert va // self.page_bytes not in self.completed_pages, (tick, "repeated TLB page", hex(va))
        self.pending = (tick, va)

    def response(self, tick, pa, miss, pbmt, gpf, pf, af):
        assert self.pending is not None, (tick, "unmatched TLB response")
        request_tick, va = self.pending
        assert request_tick < tick, (tick, "TLB response without a prior request", hex(va))
        expected_pa = self.translations[va]
        assert (pa, miss, pbmt, gpf, pf, af) == (expected_pa, 0, 0, 0, 0, 0), (
            tick, "wrong TLB success response", hex(va), hex(pa), hex(expected_pa),
            miss, pbmt, gpf, pf, af,
        )
        self.completed_pages[va // self.page_bytes] = tick
        self.responses.append((request_tick, tick, va, pa))
        self.pending = None

    def check_prefetch(self, tick, address):
        response_tick = self.completed_pages.get(self.physical_pages[address])
        assert response_tick is not None and response_tick < tick, (
            tick, "prefetch before successful translation", hex(address), response_tick,
        )

    def finish(self):
        missing = set(self.physical_pages.values()) - self.completed_pages.keys()
        assert self.pending is None and not missing, ("unsettled TLB", self.pending, missing)


class CdpReadDataLedger:
    """A read's TxnID stays live until both matching peer DAT beats arrive."""

    def __init__(self):
        self.pending = {}
        self.completed_beats = []

    def issue(self, tick, address, request, beats):
        txn = (request & CHI_TXN_ID_MASK) >> CHI_TXN_ID_SHIFT
        assert txn not in self.pending, (tick, "duplicate in-flight CHI TxnID", txn, hex(address))
        first, second = beats
        self.pending[txn] = (address, (first, second), 0)

    def accept(self, tick, word):
        txn = (word & CHI_TXN_ID_MASK) >> CHI_TXN_ID_SHIFT
        assert txn in self.pending, (tick, "unmatched CHI DAT TxnID", txn)
        address, beats, beat = self.pending[txn]
        expected = beats[beat]
        assert word == expected, (tick, hex(address), txn, beat, hex(word), hex(expected))
        self.completed_beats.append((tick, address, txn, beat))
        if beat == 0:
            self.pending[txn] = (address, beats, 1)
        else:
            del self.pending[txn]



def copyback_field(word, low, width):
    return (word >> low) & ((1 << width) - 1)


def check_copyback_data(flit, dbid, beat, payload):
    """Compare one DAT beat against an independently assigned DBID and store payload."""
    field = copyback_field
    assert field(flit, 4, 11) == 2 and field(flit, 15, 11) == 0, "DAT node identity"
    assert field(flit, 26, 12) == dbid, "DAT DBID"
    assert field(flit, 49, 4) == 2, "CopyBackWrData opcode"
    assert field(flit, 53, 2) == 0 and field(flit, 55, 3) == 6, "CopyBackWrData response"
    assert field(flit, 79, 2) == 2 * beat, "DAT beat order"
    assert field(flit, 98, 32) == 0xffffffff, "DAT byte enables"
    assert field(flit, 130, 256) == payload, "DAT payload"
    parity = sum((byte.bit_count() % 2 == 0) << index
                 for index, byte in enumerate(payload.to_bytes(32, "little")))
    assert field(flit, 386, 32) == parity, "DAT parity"
    assert field(flit, 418, 4) == 0, "DAT poison"


class CopybackLedger:
    """Check two writebacks and a CleanInvalid in the bounded lane-0 history."""

    FLUSH_LINE = 0x80200100

    def __init__(self, delayed):
        self.lines = (self.FLUSH_LINE, *(0x80200000 + 0x40000 * slot for slot in range(9)))
        self.stores = {address: (index, 0) for index, address in enumerate(self.lines, 1)}
        self.acquires = 0
        self.reads = 0
        self.grant_beats = 0
        self.grant_sink = None
        self.release_beats = 0
        self.release_acks = 0
        self.e_acks = 0
        self.flush = False
        self.cbo_ack = None
        self.clean_request = None
        self.clean_response = None
        self.writes = []
        self.responses = {}
        self.dat_beats = {}
        self.credit_edges = []
        self.dat_edges = []
        self.delayed = delayed

    def observe(self, edge, tl, chi):
        assert not tl("b", "valid"), "unexpected Probe"
        if tl("a", "valid") and tl("a", "ready"):
            fields = tuple(tl("a", "bits_" + name) for name in ("opcode", "size", "param", "source", "address"))
            if self.acquires < len(self.lines):
                assert self.acquires == self.release_acks, "prior line outstanding"
                assert fields == (6, 6, 1, 0, self.lines[self.acquires]), "AcquireBlock"
                self.acquires += 1
            else:
                assert not self.flush and self.release_acks == len(self.lines)
                assert fields == (13, 6, 0, 17, self.FLUSH_LINE), "CBOFlush"
                self.flush = True
        if tl("c", "valid") and tl("c", "ready"):
            index, beat = divmod(self.release_beats, 2)
            assert index < len(self.lines) and self.e_acks == index + 1, "ReleaseData before GrantAck"
            assert self.release_acks == index, "ReleaseData overlaps another release"
            address = self.lines[index]
            fields = tuple(tl("c", "bits_" + name) for name in (
                "opcode", "param", "size", "source", "address", "data", "corrupt"
            ))
            assert fields == (7, 1, 6, 17, address, self.stores[address][beat], 0), "ReleaseData"
            self.release_beats += 1
        if tl("d", "valid") and tl("d", "ready"):
            assert not tl("d", "bits_denied") and not tl("d", "bits_corrupt")
            op, src = (tl("d", "bits_" + name) for name in ("opcode", "source"))
            if op == 5:
                assert self.grant_beats < 2 * self.reads
                assert (src, tl("d", "bits_param"), tl("d", "bits_size"), tl("d", "bits_data")) == (0, 0, 6, 0)
                sink = tl("d", "bits_sink")
                if self.grant_beats % 2 == 0:
                    assert self.grant_sink is None, "previous GrantAck outstanding"
                    self.grant_sink = sink
                else:
                    assert sink == self.grant_sink, "GrantData sink changed between beats"
                self.grant_beats += 1
            elif op == 6:
                assert src == 17 and self.release_beats == 2 * (self.release_acks + 1), "ReleaseAck"
                self.release_acks += 1
            else:
                assert (op, src) == (8, 17) and self.flush and self.clean_response is not None
                assert self.cbo_ack is None, "duplicate CBOAck"
                self.cbo_ack = edge
        if tl("e", "valid") and tl("e", "ready"):
            assert self.grant_beats == 2 * (self.e_acks + 1), "early or duplicate GrantAck"
            assert self.grant_sink == tl("e", "bits_sink"), "GrantAck sink"
            self.grant_sink = None
            self.e_acks += 1
        self._observe_chi(edge, chi)

    def _observe_chi(self, edge, chi):
        field = copyback_field
        if chi("tx_req_flitv"):
            flit = chi("tx_req_flit")
            opcode, address, txn = field(flit, 62, 7), field(flit, 72, 48), field(flit, 26, 12)
            if opcode == 7:
                assert self.reads < self.acquires and address == self.lines[self.reads], "ReadUnique address"
                self.reads += 1
            elif opcode == 27:
                assert len(self.writes) == len(self.responses) < 2, "overlapping CopyBack request IDs"
                index = len(self.writes)
                assert field(flit, 132, 1) == 1 - index, "WriteBackFull allocation attribute"
                if index == 0:
                    assert address in self.lines[1:self.release_acks], "victim has no completed store"
                else:
                    assert self.flush and address == self.FLUSH_LINE, "flush writeback address"
                self.writes.append((address, txn))
            else:
                assert opcode == 9 and address == self.FLUSH_LINE and len(self.responses) == 2
                assert self.clean_request is None, "duplicate CleanInvalid"
                self.clean_request = txn
        if chi("rx_rsp_flitv"):
            flit = chi("rx_rsp_flit")
            opcode, txn, dbid = field(flit, 38, 5), field(flit, 26, 12), field(flit, 54, 12)
            assert (field(flit, 4, 11), field(flit, 15, 11)) == (0, 2), "RSP node identity"
            if opcode == 5:
                index = len(self.responses)
                assert index < len(self.writes) and dbid == 5 + index
                address, request_txn = self.writes[index]
                assert txn == request_txn, "CompDBIDResp request TxnID"
                self.responses[dbid] = (address, edge)
                self.dat_beats[dbid] = 0
            else:
                assert opcode == 4 and txn == self.clean_request and len(self.dat_edges) == 4
                assert self.clean_response is None, "duplicate CleanInvalid completion"
                self.clean_response = edge
        if chi("tx_dat_flitv"):
            assert len(self.dat_edges) < len(self.credit_edges), "DAT without earlier credit"
            assert chi("tx_linkactivereq") and chi("tx_linkactiveack"), "inactive DAT link"
            flit = chi("tx_dat_flit")
            dbid = field(flit, 26, 12)
            assert dbid in self.responses and self.dat_beats[dbid] < 2, "unexpected DAT identity or extra beat"
            address, response_edge = self.responses[dbid]
            assert response_edge < edge, "DAT before CompDBIDResp"
            beat = self.dat_beats[dbid]
            check_copyback_data(flit, dbid, beat, self.stores[address][beat])
            self.dat_beats[dbid] += 1
            self.dat_edges.append(edge)
        if chi("tx_dat_lcrdv"):
            self.credit_edges.append(edge)

    def finish(self, edge_count):
        assert self.acquires == self.reads == self.release_acks == self.e_acks == len(self.lines)
        assert self.grant_beats == self.release_beats == 2 * len(self.lines)
        assert self.grant_sink is None and self.dat_beats == {5: 2, 6: 2}
        assert len(self.credit_edges) == len(self.dat_edges) == 4
        if self.delayed:
            assert self.responses[5][1] < self.credit_edges[0], "delayed history never waited after DBID allocation"
        assert self.cbo_ack is not None and self.cbo_ack > self.clean_response
        assert edge_count - self.cbo_ack >= 30, "post-CBO observation window missing"
        print(f"CopyBack grants={self.credit_edges} dat={self.dat_edges} "
              f"comp={self.clean_response} cbo_ack={self.cbo_ack}")



class DualIssueLedger:
    """Check one shared line across the two outer TileLink clients and the CHI peer."""

    def __init__(self, *, overlap):
        self.overlap = overlap
        self.get = ICacheGet()
        self.a_edges = {}
        self.d_edges = {0: [], 2: []}
        self.grant = None
        self.e_edge = None
        self.request = None
        self.comp_ack_edge = None
        self.chi_data = CdpReadDataLedger()
        self.credits = dict.fromkeys(("tx_req", "tx_rsp", "rx_dat"), 0)

    def observe(self, edge, read):
        def tl(lane, name):
            return read(f"auto_inner_l1_l2_fabric_in_{lane}_{name}")

        def fired(lane, channel):
            return tl(lane, channel + "_valid") and tl(lane, channel + "_ready")

        def fields(lane, channel, names):
            return tuple(tl(lane, f"{channel}_bits_{name}") for name in names)

        for lane in (0, 1):
            assert not tl(lane, "b_valid") and not fired(lane, "c"), (edge, lane, "unexpected B/C")
        assert not fired(1, "a") and not tl(1, "d_valid") and not fired(1, "e"), (edge, "unused lane 1")

        for lane in (2, 0):
            if fired(lane, "a"):
                self._accept_a(edge, lane, fields)

        self._observe_chi(edge, lambda name: read("io_chi_" + name))

        # An E handshake owes a previously completed GrantData, including its last D beat.
        if fired(0, "e"):
            assert self.e_edge is None and len(self.d_edges[0]) == 2, (edge, "early or duplicate E")
            assert fields(0, "e", ("sink",)) == (self.grant[0],), (edge, "E sink")
            self.e_edge = edge

        for lane in (2, 0):
            if fired(lane, "d"):
                self._accept_d(edge, lane, fields)

    def _accept_a(self, edge, lane, fields):
        assert lane not in self.a_edges, (edge, lane, "duplicate A")
        if lane == 2:
            expected = self.get.fields
        else:
            assert 2 in self.a_edges, (edge, "Acquire before Get")
            va = self.get.address + 0x7f80000000
            expected = dict(
                opcode=6, param=0, size=6, source=0, address=self.get.address,
                user_alias=(va >> 12) & 3, user_vaddr=va >> 6,
                user_reqSource=2, user_needHint=1,
            )
        actual = fields(lane, "a", expected)
        assert actual == tuple(expected.values()), (edge, lane, "A fields", actual, expected)
        self.a_edges[lane] = edge

    def _observe_chi(self, edge, chi):
        field = copyback_field
        assert not chi("tx_dat_flitv") and not chi("rx_rsp_flitv") and not chi("rx_snp_flitv"), (
            edge, "unexpected CHI channel",
        )

        for channel in self.credits:
            if chi(channel + "_flitv"):
                assert self.credits[channel] > 0, (edge, channel, "flit without credit")
                self.credits[channel] -= 1

        if chi("tx_req_flitv"):
            assert 2 in self.a_edges and self.request is None, (edge, "early or second CHI REQ")
            word = chi("tx_req_flit")
            actual = (field(word, 62, 7), field(word, 69, 3), field(word, 72, 48))
            assert actual == (0x26, 6, self.get.address), (edge, "ReadNotSharedDirty", actual)
            assert chi("tx_linkactiveack"), (edge, "REQ link inactive")
            requester = field(word, 15, 11)
            txn = field(word, 26, 12)
            self.request = (edge, requester)
            peer_beats = tuple(
                bind_dual_comp_data(template, requester, txn) for template in PEER_DAT
            )
            self.chi_data.issue(edge, self.get.address, word, peer_beats)

        if chi("tx_rsp_flitv"):
            assert len(self.chi_data.completed_beats) == 2 and self.comp_ack_edge is None, (
                edge, "early or duplicate CompAck",
            )
            word = chi("tx_rsp_flit")
            actual = (field(word, 38, 5), field(word, 4, 11),
                      field(word, 15, 11), field(word, 26, 12))
            assert actual == (2, field(PEER_DAT[0], 38, 11), self.request[1], 1), (
                edge, "CompAck opcode, HomeNID, SrcID, DBID", actual,
            )
            assert chi("tx_linkactiveack"), (edge, "CompAck link inactive")
            self.comp_ack_edge = edge

        if chi("rx_dat_flitv"):
            assert chi("rx_linkactiveack"), (edge, "CompData link inactive")
            assert self.request is not None and self.request[0] < edge, (edge, "DAT before REQ")
            self.chi_data.accept(edge, chi("rx_dat_flit"))

        for channel in self.credits:
            self.credits[channel] += chi(channel + "_lcrdv")

    def _accept_d(self, edge, lane, fields):
        beat = len(self.d_edges[lane])
        assert lane in self.a_edges and self.a_edges[lane] < edge and beat < 2, (
            edge, lane, "D without a pending accepted A",
        )
        assert len(self.chi_data.completed_beats) == 2, (edge, lane, "D before line fill")
        opcode, param, size, source, sink, denied, corrupt, data = fields(lane, "d", (
            "opcode", "param", "size", "source", "sink", "denied", "corrupt", "data",
        ))
        assert (opcode, size, source, denied, corrupt) == (1 if lane == 2 else 5, 6, 0, 0, 0), (
            edge, lane, "D header", opcode, size, source, denied, corrupt,
        )
        if lane == 2:
            assert param == 0, (edge, "AccessAckData param", param)
        else:
            assert param in (0, 1), (edge, "GrantData permission", param)
            if beat == 0:
                self.grant = (sink, param)
            else:
                assert (sink, param) == self.grant, (edge, "GrantData identity changed")
        check_dual_d_data(data, beat)
        self.d_edges[lane].append(edge)

    def finish(self):
        assert self.a_edges.keys() == {0, 2}, ("missing A", self.a_edges)
        assert all(len(edges) == 2 for edges in self.d_edges.values()), ("missing D", self.d_edges)
        assert self.e_edge is not None, "missing GrantAck"
        assert self.request is not None and self.comp_ack_edge is not None, "missing CHI REQ/CompAck"
        assert not self.chi_data.pending and len(self.chi_data.completed_beats) == 2
        assert (self.a_edges[0] < self.d_edges[2][-1]) == self.overlap, (
            "wrong A/D overlap", self.a_edges, self.d_edges,
        )
        if self.overlap:
            assert self.a_edges[0] < self.chi_data.completed_beats[0][0], "Acquire after fill"


def bind_dual_comp_data(template, requester, txn, *, dbid=1):
    """Bind the independent peer DAT to this RN transaction and peer DBID."""
    binding_mask = (0x7ff << 4) | CHI_TXN_ID_MASK | (0xfff << 65)
    return (template & ~binding_mask) | (requester << 4) | (txn << CHI_TXN_ID_SHIFT) | (dbid << 65)


def check_dual_d_data(actual, beat):
    expected = copyback_field(PEER_DAT[beat], 130, 256)
    assert actual == expected, f"D beat {beat} payload {actual:#x} != {expected:#x}"

class SameSetLedger:
    """Track public TL UIDs and their two distinct backing-store lines."""

    def __init__(self, requests, payloads, *, overlap, first_response_delay=None):
        self.requests = requests
        self.payloads = payloads
        self.overlap = overlap
        self.first_response_delay = first_response_delay
        self.accepted = {}
        self.pending_d = {}
        self.d_beats = {uid: [] for uid in requests}
        self.get_offered_d = None
        self.grants = {}
        self.e_edges = {}
        self.credits = dict.fromkeys(("tx_req", "tx_rsp", "rx_dat"), 0)
        self.dat_pending = False
        self.chi_data = CdpReadDataLedger()
        self.requests_seen = {}
        self.compacks = {}
        self.replies = []
        self.homes = {}
        self.events = []

    @property
    def grant(self):
        return self.grants.get("acquire_x")

    @property
    def e_edge(self):
        return self.e_edges.get("acquire_x")

    @staticmethod
    def tl(read, lane, name):
        return read(f"auto_inner_l1_l2_fabric_in_{lane}_{name}")

    def observe(self, edge, read):
        def fired(lane, channel):
            return self.tl(read, lane, channel + "_valid") and self.tl(
                read, lane, channel + "_ready"
            )

        def fields(lane, channel, names):
            return tuple(self.tl(read, lane, f"{channel}_bits_{name}") for name in names)

        for lane in (0, 1):
            assert not self.tl(read, lane, "b_valid") and not fired(lane, "c"), (
                edge, lane, "unexpected probe/release",
            )
        assert not fired(1, "a") and not self.tl(read, 1, "d_valid") and not fired(1, "e")
        assert not read("auto_inner_ptw_to_l2_buffer_in_d_valid"), (edge, "unexpected PTW D")

        for lane in (2, 0):
            if fired(lane, "a"):
                self._accept_a(edge, lane, fields)

        self._observe_chi(edge, lambda name: read("io_chi_" + name))

        if fired(0, "e"):
            sink, = fields(0, "e", ("sink",))
            matches = [uid for uid, (granted, _) in self.grants.items()
                       if granted == sink and uid not in self.e_edges]
            assert len(matches) == 1, (edge, "E sink", sink, matches)
            uid, = matches
            beats = self.d_beats[uid]
            assert len(beats) == 2 and beats[-1] < edge, (edge, "early or duplicate E", uid)
            self.e_edges[uid] = edge
            self.events.append((edge, "E", sink))

        if self.get_offered_d is None and self.tl(read, 2, "d_valid"):
            self.get_offered_d = edge
        for lane in (2, 0):
            if fired(lane, "d"):
                self._accept_d(edge, lane, fields)

    def _accept_a(self, edge, lane, fields):
        source, address = fields(lane, "a", ("source", "address"))
        matches = [
            uid for uid, request in self.requests.items()
            if (lane, source, address) == (request.lane, request.source, request.address)
        ]
        assert len(matches) == 1, (edge, lane, source, hex(address), "unexpected A")
        uid, = matches
        assert uid not in self.accepted and (lane, source) not in self.pending_d, (
            edge, uid, "duplicate A or live TL source",
        )
        expected = self.requests[uid].fields
        assert fields(lane, "a", expected) == tuple(expected.values()), (edge, uid, "A fields")
        self.accepted[uid] = edge
        self.pending_d[lane, source] = uid
        self.events.append((edge, "A", uid, lane, source, hex(address)))

    def _observe_chi(self, edge, chi):
        field = copyback_field
        assert not chi("tx_dat_flitv") and not chi("rx_rsp_flitv") and not chi("rx_snp_flitv"), (
            edge, "unexpected CHI channel",
        )
        for channel in self.credits:
            if chi(channel + "_flitv"):
                assert self.credits[channel] > 0, (edge, channel, "flit without prior credit")
                self.credits[channel] -= 1

        if chi("tx_req_flitv"):
            assert chi("tx_linkactiveack"), (edge, "REQ link inactive")
            self._accept_req(edge, chi("tx_req_flit"))

        if chi("tx_rsp_flitv"):
            assert chi("tx_linkactiveack"), (edge, "CompAck link inactive")
            word = chi("tx_rsp_flit")
            dbid = field(word, 26, 12)
            assert dbid in self.homes and dbid not in self.compacks, (
                edge, "unmatched or duplicate CompAck", dbid,
            )
            address, requester, home = self.homes[dbid]
            assert self.line_filled(address), (edge, "CompAck before complete line", dbid)
            seen = (field(word, 38, 5), field(word, 4, 11), field(word, 15, 11))
            assert seen == (2, home, requester), (edge, "CompAck fields", seen)
            self.compacks[dbid] = edge
            self.events.append((edge, "CompAck", dbid))

        if chi("rx_dat_flitv"):
            assert chi("rx_linkactiveack") and self.dat_pending and self.replies, (
                edge, "no pending peer DAT",
            )
            due, expected = self.replies.pop(0)
            flit = chi("rx_dat_flit")
            assert edge >= due and flit == expected, (edge, "peer DAT schedule")
            self.chi_data.accept(edge, flit)
            self.events.append((edge, "DAT", field(flit, 26, 12), field(flit, 79, 2)))
        self.dat_pending = bool(chi("rx_dat_flitpend"))

        for channel in self.credits:
            self.credits[channel] += chi(channel + "_lcrdv")

    def _accept_req(self, edge, word):
        field = copyback_field
        opcode, size, address = field(word, 62, 7), field(word, 69, 3), field(word, 72, 48)
        assert (opcode, size) == (0x26, 6), (edge, "ReadNotSharedDirty", opcode, size)
        assert address in self.payloads and address not in self.requests_seen, (
            edge, "wrong or duplicate CHI address", hex(address),
        )
        assert any(
            self.requests[uid].address == address and accepted < edge
            for uid, accepted in self.accepted.items()
        ), (edge, "REQ before accepted A", hex(address))
        requester, txn = field(word, 15, 11), field(word, 26, 12)
        first_address = self.requests["get_x"].address
        dbid = tuple(self.payloads).index(address) + 1
        home = field(PEER_DAT[0], 38, 11)
        data = tuple(
            bind_same_set_comp_data(template, requester, txn, dbid, payload)
            for template, payload in zip(PEER_DAT, self.payloads[address], strict=True)
        )
        self.chi_data.issue(edge, address, word, data)
        self.requests_seen[address] = (edge, txn)
        self.homes[dbid] = (address, requester, home)
        delay = 38
        if address == first_address and self.first_response_delay is not None:
            delay = self.first_response_delay
        self.replies.extend((edge + delay + beat, flit) for beat, flit in enumerate(data))
        self.events.append((edge, "REQ", hex(address), requester, txn, dbid))

    def _accept_d(self, edge, lane, fields):
        opcode, param, size, source, sink, denied, corrupt, data = fields(lane, "d", (
            "opcode", "param", "size", "source", "sink", "denied", "corrupt", "data",
        ))
        uid = self.pending_d.get((lane, source))
        assert uid is not None and self.accepted[uid] < edge, (
            edge, lane, source, "D without a pending A",
        )
        address = self.requests[uid].address
        assert self.line_filled(address), (edge, uid, "D before line fill")
        beat = len(self.d_beats[uid])
        assert (opcode, size, denied, corrupt) == (1 if lane == 2 else 5, 6, 0, 0), (
            edge, uid, "D header", opcode, size, denied, corrupt,
        )
        if lane == 2:
            assert param == 0, (edge, uid, "AccessAckData param")
        elif beat == 0:
            assert param in (0, 1), (edge, uid, "GrantData permission")
            assert all(grant[0] != sink or other in self.e_edges for other, grant in self.grants.items()), (
                edge, "duplicate live Grant sink", uid, sink,
            )
            self.grants[uid] = (sink, param)
        else:
            assert (sink, param) == self.grants[uid], (edge, uid, "GrantData identity")
        check_same_set_data(uid, data, beat, self.payloads[address])
        self.d_beats[uid].append(edge)
        self.events.append((edge, "D", uid, beat, source, sink))
        if beat == 1:
            del self.pending_d[lane, source]

    def line_filled(self, address):
        return any(line == address and beat == 1 for _, line, _, beat in self.chi_data.completed_beats)

    def finish_requests(self, edge_count):
        assert self.accepted.keys() == self.requests.keys(), ("missing A", self.accepted)
        assert not self.pending_d and all(len(beats) == 2 for beats in self.d_beats.values()), (
            "unsettled D", self.pending_d, self.d_beats,
        )
        assert self.requests_seen.keys() == self.payloads.keys(), ("missing REQ", self.requests_seen)
        assert len(self.chi_data.completed_beats) == 2 * len(self.payloads)
        assert not self.chi_data.pending and not self.replies
        assert self.compacks.keys() == set(range(1, len(self.payloads) + 1))
        assert self.e_edges.keys() == {uid for uid, request in self.requests.items() if request.lane == 0}, (
            "missing GrantAck", self.e_edges,
        )
        last = max(*self.e_edges.values(), *self.compacks.values(), *(beats[-1] for beats in self.d_beats.values()))
        assert edge_count - last >= 12, ("missing post-completion watch window", last)

    def finish(self, edge_count):
        self.finish_requests(edge_count)
        assert self.accepted["get_x"] < self.accepted["acquire_x"] < self.accepted["get_y"]
        y_edge = self.accepted["get_y"]
        if self.overlap:
            assert y_edge < self.d_beats["get_x"][-1] and y_edge < self.d_beats["acquire_x"][-1]
        else:
            assert max(self.d_beats["get_x"][-1], self.e_edge) < y_edge


def check_short_request_buffer_allocation(ledger, samples, routing, outgoing, identities, response_delay):
    """Check a real slot-3 residence and retirement against the fixed peer schedule."""
    uid = "acquire_w"
    address = ledger.requests[uid].address
    target = identities[-1]
    req, txn = ledger.requests_seen[address]
    peer_due = req + response_delay
    slots_by_edge = {edge: slots for edge, _, slots in samples}
    ingress_edges = [edge for edge, ingress, _ in samples if ingress == target]
    assert len(ingress_edges) == 1, ("unique slot-3 ingress", ingress_edges)
    start, = ingress_edges
    assert ledger.accepted[uid] + 1 == start, ("external to RequestBuffer ingress", uid, start)
    assert ledger.accepted["get_w"] < req < ledger.accepted[uid], ("slot-3 Get REQ order", address, req)
    # CoupledL2 stamps the slice on the CHI REQ and preserves the MSHR's
    # local ID in the low byte. Slice 0 wires that ID to the same mshrInfo index.
    mshr_id = txn & 0xff
    assert (address >> 6) & 0x3 == 0 and txn >> 8 == 0 and mshr_id < 16, (
        "slot-3 Get REQ slice/MSHR encoding", address, txn,
    )
    expected_wait = 1 << mshr_id
    assert routing[start][:2] == (0, 1), ("slot-3 allocation required", start, routing[start])
    assert not slots_by_edge[start][3][0], ("slot-3 prior use", start)

    target_outputs = [(edge, identity) for edge, identity in outgoing.items()
                      if edge >= start and identity[:2] == target[:2]]
    assert len(target_outputs) == 1, ("unique slot-3 output", target_outputs)
    (retire, identity), = target_outputs
    assert identity == target, ("slot-3 output identity", identity, target)
    assert 0 < retire - start < 32, ("slot-3 residence bound", start, retire)

    for edge in range(start, retire + 2):
        slots = slots_by_edge[edge]
        assert [slot[:4] for slot in slots[:3]] == [(1, *entry) for entry in identities[:3]], (
            "three lower slots live", edge, slots[:3],
        )
    residence = [slots_by_edge[edge][3] for edge in range(start + 1, retire + 1)]
    for timer, slot in enumerate(residence, start=1):
        assert slot[:5] == (1, *target, timer), ("slot-3 identity and timer", timer, slot)
        wait_ms = slot[5]
        if timer == 1 or wait_ms:
            assert wait_ms == expected_wait, (
                "slot-3 MSHR dependency identity", start + timer, wait_ms, expected_wait,
            )
    assert not residence[0][7], ("slot-3 initially ready despite dependency", residence[0])
    waiting = [start + timer for timer, slot in enumerate(residence, start=1)
               if not slot[7] and (slot[5] or slot[6])]
    assert 0 < len(waiting) < 32, ("slot-3 actual waiting edges", waiting)
    clear = next((start + timer for timer, slot in enumerate(residence, start=1) if not slot[5]), None)
    assert clear is not None, ("slot-3 MSHR dependency never cleared", target)
    assert all(not slot[5] for slot in residence[clear - start - 1:]), ("slot-3 MSHR dependency returned", clear)
    assert residence[-1][5:] == (0, 0, 1), ("slot-3 output readiness", residence[-1])
    assert not slots_by_edge[retire + 1][3][0], ("slot-3 release after output", retire)

    beats = [(edge, observed_txn, beat) for edge, pa, observed_txn, beat in ledger.chi_data.completed_beats
             if pa == address]
    assert [(observed_txn, beat) for _, observed_txn, beat in beats] == [(txn, 0), (txn, 1)], (
        "slot-3 peer DAT identity", beats,
    )
    first, tail = [edge for edge, _, _ in beats]
    assert start < first and peer_due <= first <= peer_due + 2 and tail == first + 1, (
        "slot-3 peer DAT window", start, peer_due, first, tail,
    )
    assert tail < clear <= tail + 12 and clear < retire, ("slot-3 dependency release window", tail, clear, retire)
    other_first = min(edge for edge, pa, _, _ in ledger.chi_data.completed_beats if pa != address)
    assert retire < other_first, ("slot-3 retirement before other fills", retire, other_first)
    assert retire < ledger.d_beats[uid][0] < ledger.d_beats[uid][1] < ledger.e_edges[uid], (
        "slot-3 TL D/E consumption order", retire, ledger.d_beats[uid], ledger.e_edges[uid],
    )
    return start, first, tail, clear, retire, retire + 1, len(waiting)


def bind_same_set_comp_data(template, requester, txn, dbid, payload):
    """Use the captured CHI response shape with independently chosen line data."""
    word = bind_dual_comp_data(template, requester, txn, dbid=dbid)
    parity = sum(
        (byte.bit_count() % 2 == 0) << index
        for index, byte in enumerate(payload.to_bytes(32, "little"))
    )
    payload_and_check_mask = ((1 << 288) - 1) << 130
    return (word & ~payload_and_check_mask) | (payload << 130) | (parity << 386)


def check_same_set_data(uid, actual, beat, expected_beats):
    expected = expected_beats[beat]
    assert actual == expected, f"{uid} D beat {beat} payload {actual:#x} != {expected:#x}"



def check_trunk_probe(address, actual):
    """The public lane-0 B exposes the cap, block address and alias payload."""
    assert actual == (1, address, 0), ("B toB/address/alias", actual, hex(address))


def check_trunk_access_data(beat, actual):
    expected = (1, 0, 6, 0, 0, 0, dcache_store_after_zero_fill()[beat])
    assert actual == expected, ("ICache AccessAckData", beat, actual, expected)


class TrunkGetLedger:
    """Settle one NtoT fill followed by an ICache Get and a dirty ProbeAckData."""

    def __init__(self, address, hold):
        self.address = address
        self.hold = hold
        self.acquire = self.get = self.grant_ack = None
        self.req = self.comp_ack = None
        self.chi_data = CdpReadDataLedger()
        self.credits = dict.fromkeys(("tx_req", "tx_rsp", "rx_dat"), 0)
        self.dat_pending = False
        self.grant_sink = None
        self.grants, self.b_valid, self.c_data, self.access_data = [], [], [], []
        self.b_accept = None
        self.events = []

    def observe(self, edge, read):
        def tl(lane, name):
            return read(f"auto_inner_l1_l2_fabric_in_{lane}_{name}")

        def fire(lane, ch):
            return tl(lane, ch + "_valid") and tl(lane, ch + "_ready")

        def fields(lane, ch, names):
            return tuple(tl(lane, f"{ch}_bits_{name}") for name in names)

        assert not tl(1, "b_valid") and not tl(1, "d_valid"), (edge, "response sent to lane 1")
        assert not read("auto_inner_ptw_to_l2_buffer_in_d_valid"), (edge, "unexpected PTW D")

        if fire(0, "a"):
            assert self.acquire is None and self.get is None, (edge, "duplicate Acquire")
            expected = trunk_acquire_fields(self.address)
            assert fields(0, "a", expected) == tuple(expected.values()), (edge, "Acquire NtoT")
            self.acquire = edge
            self.events.append((edge, "Acquire NtoT"))

        self._observe_chi(edge, lambda name: read("io_chi_" + name))

        if fire(0, "d"):
            actual = fields(0, "d", ("opcode", "param", "size", "source", "denied", "corrupt", "data"))
            assert actual == (5, 0, 6, 0, 0, 0, 0), (edge, "GrantData toT", actual)
            assert len(self.chi_data.completed_beats) == 2 and len(self.grants) < 2, (
                edge, "early or extra GrantData",
            )
            sink, = fields(0, "d", ("sink",))
            if not self.grants:
                self.grant_sink = sink
            assert sink == self.grant_sink, (edge, "GrantData sink changed")
            self.grants.append(edge)
            self.events.append((edge, "GrantData", sink))

        if fire(0, "e"):
            assert self.grant_ack is None and len(self.grants) == 2 and self.grants[-1] < edge, (
                edge, "early or duplicate E",
            )
            assert fields(0, "e", ("sink",)) == (self.grant_sink,), (edge, "E sink")
            self.grant_ack = edge
            self.events.append((edge, "E", self.grant_sink))

        if fire(2, "a"):
            assert self.get is None and self.grant_ack is not None and self.grant_ack < edge, (
                edge, "Get without the completed store acquisition or duplicate Get",
            )
            expected = trunk_get_fields(self.address)
            assert fields(2, "a", expected) == tuple(expected.values()), (edge, "Get fields")
            self.get = edge
            self.events.append((edge, "Get"))

        if tl(0, "b_valid"):
            assert self.get is not None and self.get < edge and self.b_accept is None, (
                edge, "early or extra Probe",
            )
            actual = fields(0, "b", ("param", "address", "data"))
            check_trunk_probe(self.address, actual)
            ready = tl(0, "b_ready")
            assert ready == (len(self.b_valid) == self.hold), (edge, "B wait policy")
            self.b_valid.append(edge)
            self.events.append((edge, "B valid", ready, *actual))
            if ready:
                self.b_accept = edge
        elif self.b_valid and self.b_accept is None:
            raise AssertionError((edge, "B valid withdrawn while waiting"))

        if fire(0, "c"):
            beat = len(self.c_data)
            assert self.b_accept is not None and self.b_accept < edge and beat < 2, (
                edge, "early or extra C",
            )
            actual = fields(0, "c", ("opcode", "param", "size", "source", "address", "data", "corrupt"))
            expected = (5, 0, 6, 17, self.address, dcache_store_after_zero_fill()[beat], 0)
            assert actual == expected, (edge, "ProbeAckData TtoB", beat, actual, expected)
            self.c_data.append(edge)
            self.events.append((edge, "ProbeAckData", beat, actual[5]))

        if fire(2, "d"):
            beat = len(self.access_data)
            assert len(self.c_data) == 2 and beat < 2, (edge, "early or extra ICache D")
            actual = fields(2, "d", ("opcode", "param", "size", "source", "denied", "corrupt", "data"))
            check_trunk_access_data(beat, actual)
            self.access_data.append(edge)
            self.events.append((edge, "AccessAckData", beat, actual[-1]))

    def _observe_chi(self, edge, chi):
        field = copyback_field
        assert not any(chi(name) for name in ("tx_dat_flitv", "rx_rsp_flitv", "rx_snp_flitv")), (
            edge, "unexpected CHI DATA/RSP/SNP channel",
        )
        for channel, credits in self.credits.items():
            if chi(channel + "_flitv"):
                direction = channel[:2]
                assert credits > 0 and chi(direction + "_linkactiveack"), (
                    edge, channel, "flit without prior credit or active link",
                )
                self.credits[channel] -= 1

        if chi("tx_req_flitv"):
            assert self.acquire is not None and self.acquire < edge and self.req is None, (
                edge, "early or second CHI REQ",
            )
            word = chi("tx_req_flit")
            actual = (field(word, 62, 7), field(word, 69, 3), field(word, 72, 48))
            assert actual == (7, 6, self.address) and field(word, 143, 1) == 1, (
                edge, "ReadUnique or ExpCompAck", actual, hex(word),
            )
            requester, txn = field(word, 15, 11), field(word, 26, 12)
            target = field(word, 4, 11)
            # This bench drives RN0 and uses the pre-routing REQ endpoint.
            assert (requester, target) == (0, 0), (edge, "ReadUnique RN0/REQ target", requester, target)
            # Zero-fill CompData_UC captured from the fixed OpenLLC peer template.
            # The target and TxnID are bound to this run's accepted request.
            expected = tuple(
                (0xffffffff << 386) | (0xffffffff << 98) | ((2 * beat) << 79)
                | (2 << 55) | (4 << 49) | (2 << 38) | (txn << 26) | (2 << 15) | (requester << 4)
                for beat in range(2)
            )
            self.req = (edge, requester, txn)
            self.chi_data.issue(edge, self.address, word, expected)
            self.events.append((edge, "ReadUnique", hex(word), requester, txn))

        if chi("rx_dat_flitv"):
            assert self.dat_pending and self.req is not None and self.req[0] < edge, (
                edge, "DAT without prior flitpend and request",
            )
            word = chi("rx_dat_flit")
            self.chi_data.accept(edge, word)
            self.events.append((edge, "CompData_UC", field(word, 79, 2), hex(word)))

        if chi("tx_rsp_flitv"):
            assert len(self.chi_data.completed_beats) == 2 and self.comp_ack is None, (
                edge, "early or extra CHI response",
            )
            assert self.chi_data.completed_beats[-1][0] < edge, (edge, "CompAck before fill")
            word = chi("tx_rsp_flit")
            actual = (field(word, 38, 5), field(word, 4, 11), field(word, 15, 11), field(word, 26, 12))
            assert actual == (2, 2, self.req[1], 0), (edge, "CompAck opcode/HomeNID/SrcID/DBID", actual)
            self.comp_ack = edge
            self.events.append((edge, "CompAck", hex(word)))

        self.dat_pending = bool(chi("rx_dat_flitpend"))
        for channel in self.credits:
            self.credits[channel] += chi(channel + "_lcrdv")

    def finish(self):
        assert self.req is not None and self.comp_ack is not None and self.grant_ack is not None, self.events
        assert not self.chi_data.pending and len(self.chi_data.completed_beats) == 2, self.events
        assert len(self.b_valid) == self.hold + 1 and self.b_accept - self.b_valid[0] == self.hold, self.events
        assert len(self.c_data) == len(self.access_data) == 2, self.events


def check_beu_response(fields, transfer, read_image):
    request = transfer.request_fields()
    is_read = request["opcode"] == 4
    expected = {"opcode": int(is_read), "size": request["size"], "source": request["source"]}
    expected.update({key: 0 for key in ("param", "sink", "denied", "corrupt") if key in fields})
    assert {key: fields[key] for key in expected} == expected, "BEU D identity"
    if is_read:
        assert fields["data"] == read_image, "BEU read image"


def check_beu_held(previous, current):
    assert current == previous, "BEU held D changed"


def check_beu_interrupts(observed, expected):
    assert observed == expected, f"BEU IRQ observed {observed}, expected {expected}"


BEU_A_PATH = ("original", "buffer3", "buffer2", "buffer4", "local")
BEU_D_PATH = BEU_A_PATH[::-1]


class BeuLedger:
    """Track one serial UID through all request and return boundaries."""

    def __init__(self):
        self.model = BeuRegisters()
        self.transfer = None
        self.a_edges = {}
        self.d_edges = {}
        self.completed = {}
        self.read_image = None
        self.held = None
        self.hold_edges = []
        self.reports = []
        self.errors_by_edge = {}
        self.model_by_edge = {}
        self.expected_irq = (0, 0)
        self.observed_irq = {}
        self.irq_changes = []
        self.edge = -1

    def offer(self, uid, transfer):
        assert self.transfer is None, f"source 0 reused while UID {self.uid} is active"
        self.uid, self.transfer = uid, transfer
        self.a_edges, self.d_edges = {}, {}
        self.read_image, self.held = None, None
        self.hold_edges = []

    @staticmethod
    def _errors(errors):
        if errors is None:
            return {}
        if isinstance(errors, int):
            return {"icache": errors}
        return dict(errors)

    def sample(self, edge, a_fires, d_fires, original_d, errors):
        self.edge = edge
        errors = self._errors(errors)
        self.errors_by_edge[edge] = errors
        before_irq = self.model.interrupts()
        if "icache" in errors:
            self.reports.append(edge)

        for stage, fields in a_fires.items():
            assert self.transfer is not None, f"unexpected {stage} A at edge {edge}"
            assert stage == BEU_A_PATH[len(self.a_edges)], ("BEU A route order", edge, stage)
            expected = self.transfer.request_fields()
            assert fields == {key: expected[key] for key in fields}, ("BEU A identity", edge, stage, fields)
            self.a_edges[stage] = edge

        local_fire = "local" in a_fires
        assert local_fire == ("local" in d_fires), ("BEU local A/D fire", edge)
        if local_fire:
            request = self.transfer.request_fields()
            if request["opcode"] == 4:
                self.read_image = self.model.read(request["address"])

        if self.held is not None:
            check_beu_held(self.held, original_d)
        if original_d is not None:
            assert self.transfer is not None and "local" in self.d_edges, ("unsolicited original D", edge)
            check_beu_response(original_d, self.transfer, self.read_image)
            if "original" not in d_fires:
                self.held = original_d
                self.hold_edges.append(edge)

        accepted = self.transfer if local_fire else None
        for stage, fields in d_fires.items():
            assert self.transfer is not None and "local" in self.a_edges, ("unsolicited D", edge, stage)
            assert stage == BEU_D_PATH[len(self.d_edges)], ("BEU D route order", edge, stage)
            check_beu_response(fields, self.transfer, self.read_image)
            self.d_edges[stage] = edge
            if stage == "original":
                self._settle()

        self.model.advance(errors, accepted)
        self.model_by_edge[edge] = (
            self.model.cause, self.model.enable, self.model.global_mask,
            self.model.local_mask, self.model.accrued,
        )
        self.expected_irq = (self.model.interrupts()[0], before_irq[1])

    def observe_irq(self, observed):
        self.observed_irq[self.edge] = observed
        check_beu_interrupts(observed, self.expected_irq)
        if not self.irq_changes or observed != self.irq_changes[-1][1]:
            self.irq_changes.append((self.edge, observed))

    def _settle(self):
        a = self.a_edges
        d = self.d_edges
        assert a["original"] == a["buffer3"] < a["buffer2"] < a["buffer4"] < a["local"]
        assert d["local"] < d["buffer4"] < d["buffer2"] < d["buffer3"] == d["original"]
        assert self.uid not in self.completed, ("duplicate source consumption", self.uid)
        self.completed[self.uid] = (a["local"], d["original"], tuple(self.hold_edges), self.read_image)
        self.transfer = None
        self.held = None


class CdpVpnReplayLedger:
    """Settle each serial NtoB line at the outer TL/CHI boundary."""

    TL_ORDER = ("a", "d", "d", "e", "c", "d")

    def __init__(self, requests, templates):
        self.requests = requests
        self.templates = templates
        self.chi_data = CdpReadDataLedger()
        self.credits = dict.fromkeys(("tx_req", "rx_dat", "tx_rsp"), 0)
        self.dat_pending = False
        self.completed = []
        self.current = None

    @staticmethod
    def check_acquire(uid, pa, va, lane, fields):
        assert lane == (pa >> 6 & 1), (uid, "Acquire lane", lane, hex(pa))
        expected = (6, 0, 6, 0, pa, va >> 12 & 3, va >> 6, 2, 1)
        assert fields == expected, (uid, "Acquire fields", fields, expected)

    def observe(self, edge, read):
        def tl(lane, name):
            return read(f"auto_inner_l1_l2_fabric_in_{lane}_{name}")

        def chi(name):
            return read("io_chi_" + name)

        assert not read("io_l2_tlb_req_req_valid"), (edge, "unmodeled TLB request")
        assert not read("io_l2_tlb_req_resp_valid"), (edge, "unexpected TLB response")
        assert not tl(2, "a_valid") and not tl(2, "d_valid"), (edge, "unexpected ICache TL")
        for lane in (0, 1):
            assert not tl(lane, "b_valid"), (edge, lane, "unexpected Probe")
            if tl(lane, "a_valid") and tl(lane, "a_ready"):
                fields = tuple(tl(lane, "a_bits_" + key) for key in (
                    "opcode", "param", "size", "source", "address",
                    "user_alias", "user_vaddr", "user_reqSource", "user_needHint",
                ))
                self._acquire(edge, lane, fields)
        self._observe_chi(edge, chi)
        beat_fields = {
            "d": ("opcode", "param", "size", "source", "sink", "denied", "corrupt", "data"),
            "e": ("sink",),
            "c": ("opcode", "param", "size", "source", "address", "corrupt"),
        }
        for lane in (0, 1):
            for channel, names in beat_fields.items():
                if tl(lane, channel + "_valid") and tl(lane, channel + "_ready"):
                    fields = tuple(tl(lane, channel + "_bits_" + key) for key in names)
                    self._tilelink(edge, lane, channel, fields)

    def _acquire(self, edge, lane, fields):
        uid = len(self.completed)
        assert self.current is None and uid < len(self.requests), (edge, uid, "extra or overlapping A")
        pa, va = self.requests[uid]
        self.check_acquire(uid, pa, va, lane, fields)
        self.current = {
            "uid": uid, "pa": pa, "lane": lane, "a": fields, "tl": [("a", edge)],
            "req": None, "dat": [], "compack": False, "grant": None,
        }

    def _tilelink(self, edge, lane, channel, fields):
        tx = self.current
        assert tx is not None and tx["lane"] == lane, (edge, lane, channel, "wrong TL identity")
        index = len(tx["tl"])
        assert channel == self.TL_ORDER[index] and edge > tx["tl"][-1][1], (
            edge, tx["uid"], channel, "out-of-order TL delivery", tx["tl"],
        )
        if channel == "d" and index in (1, 2):
            assert len(tx["dat"]) == 2, (edge, tx["uid"], "GrantData before complete fill")
            opcode, cap, size, source, sink, denied, corrupt, data = fields
            assert (opcode, size, source, denied, corrupt, data) == (5, 6, 0, 0, 0, 0), (
                edge, tx["uid"], "GrantData fields", fields,
            )
            assert cap in (0, 1), (edge, tx["uid"], "GrantData cap", cap)
            if index == 1:
                tx["grant"] = (sink, cap)
            assert tx["grant"] == (sink, cap), (edge, tx["uid"], "GrantData identity")
        elif channel == "e":
            assert fields == (tx["grant"][0],), (edge, tx["uid"], "wrong GrantAck sink", fields)
        elif channel == "c":
            shrink_to_n = 1 if tx["grant"][1] == 0 else 2
            assert fields == (6, shrink_to_n, 6, 17, tx["pa"], 0), (
                edge, tx["uid"], "clean Release to N", fields,
            )
        else:
            assert (fields[0], fields[2], fields[3], fields[5], fields[6]) == (6, 6, 17, 0, 0), (
                edge, tx["uid"], "ReleaseAck fields", fields,
            )
            assert tx["compack"] and not self.chi_data.pending, (edge, tx["uid"], "outstanding CHI")
        tx["tl"].append((channel, edge))
        if len(tx["tl"]) == len(self.TL_ORDER):
            self.completed.append(tx)
            self.current = None

    def _observe_chi(self, edge, chi):
        assert not any(chi(ch + "_flitv") for ch in ("tx_dat", "rx_rsp", "rx_snp")), (
            edge, "unexpected CHI channel",
        )
        for channel in self.credits:
            if chi(channel + "_flitv"):
                assert self.credits[channel] > 0, (edge, channel, "flit without prior credit")
                self.credits[channel] -= 1
        tx = self.current
        if chi("tx_req_flitv"):
            assert chi("tx_linkactiveack"), (edge, "REQ link inactive")
            assert tx is not None and tx["req"] is None and edge > tx["tl"][0][1], (edge, "wrong REQ order")
            word = chi("tx_req_flit")
            field = copyback_field
            observed = (field(word, 62, 7), field(word, 69, 3), field(word, 72, 48))
            assert observed == (0x26, 6, tx["pa"]), (edge, tx["uid"], "ReadNotSharedDirty", observed)
            requester, txn = field(word, 15, 11), field(word, 26, 12)
            dbid = tx["uid"] + 1
            beats = tuple(
                bind_same_set_comp_data(template, requester, txn, dbid, 0)
                for template in self.templates
            )
            self.chi_data.issue(edge, tx["pa"], word, beats)
            tx["req"] = (edge, word, requester, txn, dbid, beats)

        if chi("rx_dat_flitv"):
            assert chi("rx_linkactiveack") and self.dat_pending, (edge, "DAT link or flitpend")
            assert tx is not None and tx["req"] is not None, (edge, "DAT without REQ")
            assert edge > tx["req"][0], (edge, "DAT must follow REQ")
            word = chi("rx_dat_flit")
            self.chi_data.accept(edge, word)
            tx["dat"].append(word)
        self.dat_pending = bool(chi("rx_dat_flitpend"))

        if chi("tx_rsp_flitv"):
            assert chi("tx_linkactiveack"), (edge, "CompAck link inactive")
            assert tx is not None and len(tx["dat"]) == 2 and not tx["compack"], (
                edge, "early, unmatched or duplicate CompAck",
            )
            _, _, requester, _, dbid, _ = tx["req"]
            home = copyback_field(self.templates[0], 38, 11)
            word = chi("tx_rsp_flit")
            ack = tuple(copyback_field(word, low, width) for low, width in ((38, 5), (4, 11), (15, 11), (26, 12)))
            assert ack == (2, home, requester, dbid), (edge, tx["uid"], "CompAck fields", ack)
            tx["compack"] = True

        for channel in self.credits:
            self.credits[channel] += chi(channel + "_lcrdv")

    def finish(self, edge_count):
        assert self.current is None and len(self.completed) == len(self.requests)
        assert not self.chi_data.pending and not self.dat_pending
        assert len(self.chi_data.completed_beats) == 2 * len(self.requests)
        assert edge_count - self.completed[-1]["tl"][-1][1] >= 128, "missing trailing quiet watch"


def _check_cache_grant(values, grant, payload):
    opcode, cap, size, source, sink, denied, corrupt, data = values
    assert (opcode, cap, size, source, sink, denied, corrupt, data) == (
        5, grant[1], 6, 0, grant[0], 0, 0, payload,
    ), ("GrantData fields", values, payload)


def _check_cache_ack(values, opcode):
    assert (values[0], values[2], values[3], values[5], values[6]) == (opcode, 6, 17, 0, 0), (
        "ack fields", values, opcode,
    )


def _check_cache_tl(uid, line, events):
    dirty = line.writeback_dbid is not None
    expected_channels = "addeccdad" if dirty else "addecd"
    edges, lanes, channels, fields = zip(*events, strict=True)
    assert "".join(channels) == expected_channels and set(lanes) == {line.lane}, (
        uid, "TL channel order or lane", channels, lanes,
    )
    assert list(edges) == sorted(set(edges)), (uid, "TL event order", edges)
    if dirty:
        assert fields[0] == (6, 1, 6, 0, line.pa, (line.va >> 12) & 3, line.va >> 6, 3, 1), (
            uid, "AcquireBlock NtoT", fields[0],
        )
    else:
        CdpVpnReplayLedger.check_acquire(uid, line.pa, line.va, line.lane, fields[0])
    grant = fields[1][4], fields[1][1]
    assert grant[1] in ((0,) if dirty else (0, 1)), (uid, "grant permission", grant)
    for values, payload in zip(fields[1:3], line.grant_payload, strict=True):
        _check_cache_grant(values, grant, payload)
    assert fields[3] == (grant[0],), (uid, "GrantAck sink", fields[3])
    if dirty:
        for release, payload in zip(fields[4:6], line.payload, strict=True):
            assert release == (7, 1, 6, 17, line.pa, 0, payload), (uid, "ReleaseData TtoN", release)
        _check_cache_ack(fields[6], 6)
        assert fields[7] == (13, 0, 6, 17, line.pa, 0, 0, 0, 0), (uid, "CBOFlush", fields[7])
        _check_cache_ack(fields[8], 8)
    else:
        shrink = 1 if grant[1] == 0 else 2
        assert fields[4][:6] == (6, shrink, 6, 17, line.pa, 0), (uid, "clean Release", fields[4])
        _check_cache_ack(fields[5], 6)


def _check_cache_req(word, opcode, pa):
    field = copyback_field
    actual = tuple(field(word, low, width) for low, width in ((62, 7), (69, 3), (72, 48), (15, 11)))
    assert actual == (opcode, 6, pa, 0), ("CHI request", actual, hex(pa))
    return field(word, 26, 12)


def _check_cache_fill(uid, line, events, templates, data_ledger):
    req, low, high, ack = events
    dirty = line.writeback_dbid is not None
    txn = _check_cache_req(req[2], 7 if dirty else 0x26, line.pa)
    expected = tuple(
        bind_same_set_comp_data(template, 0, txn, line.fill_dbid, payload)
        for template, payload in zip(templates, line.grant_payload, strict=True)
    )
    data_ledger.issue(req[0], line.pa, req[2], expected)
    for edge, _, word in (low, high):
        data_ledger.accept(edge, word)
    home = copyback_field(templates[0], 38, 11)
    field = copyback_field
    identity = tuple(field(ack[2], low, width) for low, width in ((38, 5), (4, 11), (15, 11), (26, 12)))
    assert identity == (2, home, 0, line.fill_dbid), (uid, "CompAck identity", identity)
    assert not data_ledger.pending, (uid, "fill still pending")


def _check_cache_writeback(uid, line, events):
    wb, db, clean, low, high, comp = events
    req_id = _check_cache_req(wb[2], 27, line.pa)
    clean_id = _check_cache_req(clean[2], 9, line.pa)
    field = copyback_field
    node_and_opcode = ((4, 11), (15, 11), (26, 12), (38, 5))
    dbid = line.writeback_dbid
    assert tuple(field(db[2], low, width) for low, width in (*node_and_opcode, (54, 12))) == (
        0, 2, req_id, 5, dbid,
    ), (uid, "CompDBIDResp")
    assert tuple(field(comp[2], low, width) for low, width in (*node_and_opcode, (43, 2), (45, 3))) == (
        0, 2, clean_id, 4, 0, 0,
    ), (uid, "CleanInvalid Comp_I")
    for beat, (event, payload) in enumerate(zip((low, high), line.payload, strict=True)):
        check_copyback_data(event[2], dbid, beat, payload)


def check_serial_cache_stream(lines, monitor, templates, edge_count):
    """Settle every accepted line against its independent read or store history."""
    fill_channels = ("tx_req", "rx_dat", "rx_dat", "tx_rsp")
    write_channels = ("tx_req", "rx_rsp", "tx_req", "tx_dat", "tx_dat", "rx_rsp")
    data_ledger = CdpReadDataLedger()
    tl_cursor = chi_cursor = route_cursor = 0
    previous_done = -1
    for uid, line in enumerate(lines):
        dirty = line.writeback_dbid is not None
        tl_count, route_count = (9, 2) if dirty else (6, 1)
        tl = monitor.tl[tl_cursor:tl_cursor + tl_count]
        routes = monitor.routes[route_cursor:route_cursor + route_count]
        assert len(tl) == tl_count and len(routes) == route_count, (uid, "missing TL events or slice route")
        _check_cache_tl(uid, line, tl)
        assert previous_done < tl[0][0] < routes[0][0] < tl[1][0], (uid, "overlap or invalid slice A timing")
        assert routes[0][1:] == (line.slice, 6, line.pa), (uid, "Acquire slice and PA", routes[0])
        previous_done = tl[-1][0]
        tl_cursor += tl_count
        route_cursor += route_count

        channels = () if line.fill_dbid is None else fill_channels + (write_channels if dirty else ())
        chi = monitor.chi[chi_cursor:chi_cursor + len(channels)]
        assert tuple(event[1] for event in chi) == channels, (uid, "CHI event sequence", chi)
        if chi:
            edges = [event[0] for event in chi]
            assert edges == sorted(set(edges)) and tl[0][0] < edges[0] < edges[2] < tl[1][0], (
                uid, "fill/GrantData order", edges,
            )
            assert edges[-1] < previous_done, (uid, "CHI still active at TL completion")
            _check_cache_fill(uid, line, chi[:4], templates, data_ledger)
        if dirty:
            assert tl[7][0] < routes[1][0] < chi[4][0] and routes[1][1:] == (line.slice, 13, line.pa), (
                uid, "CBOFlush slice, PA and writeback order", routes[1],
            )
            _check_cache_writeback(uid, line, chi[4:])
        chi_cursor += len(channels)

    assert (tl_cursor, chi_cursor, route_cursor) == (len(monitor.tl), len(monitor.chi), len(monitor.routes)), (
        "extra TL, CHI or slice A", monitor.tl[tl_cursor:], monitor.chi[chi_cursor:], monitor.routes[route_cursor:],
    )
    assert edge_count - previous_done >= 30, ("missing quiet window", previous_done, edge_count)
    monitor.finish()


def check_recent_request_stream(addresses, offsets, offset_width, samples):
    """Match observed BOP requests to a direct-mapped table and per-offset scores."""
    from collections import Counter
    from suites.cache.l2.testbenches.l2top.model import recent_request_key

    contents = {}
    responses = {}
    scores = Counter()
    score_updates = {}
    nread = nwrite = 0
    for edge, request, write, response, score in samples:
        assert not responses or min(responses) >= edge, (edge, "missing RR response", responses)
        assert not score_updates or min(score_updates) >= edge, (edge, "missing RR score", score_updates)
        assert response == responses.pop(edge, None), (edge, "RR response", response)
        assert score == score_updates.pop(edge, None), (edge, "RR score", score)
        if response is not None:
            ptr, hit = response
            scores[ptr] += hit
            score_updates[edge + 1] = (ptr, scores[ptr])
        if request is not None:
            assert nread < len(addresses) and write is None, (edge, "extra or colliding RR read")
            ptr = nread % len(offsets)
            address, offset = addresses[nread], offsets[ptr]
            assert request == (ptr, address, offset % (1 << offset_width)), (edge, "RR request", request)
            index, tag = recent_request_key(address - 64 * offset)
            responses[edge + 2] = (ptr, int(contents.get(index) == tag))
            nread += 1
        if write is not None:
            assert nwrite < len(addresses) and write == addresses[nwrite], (edge, "RR write address", write)
            index, tag = recent_request_key(write)
            contents[index] = tag
            nwrite += 1
    assert nread == nwrite == len(addresses) and not responses and not score_updates, (
        "unfinished RR training", nread, nwrite, responses, score_updates,
    )
    assert {offsets[ptr] for ptr, hit_count in scores.items() if hit_count} == {
        offset for offset in offsets if offset < 0
    }, ("reverse direction", scores)
    return sum(scores.values())


class PrefetchRead:
    """Track a CHI allocation until both DAT beats and CompAck have arrived."""

    def __init__(self, pa, txn, dbid, req_edge, prefetch):
        self.pa = pa
        self.txn = txn
        self.dbid = dbid
        self.req_edge = req_edge
        self.prefetch = prefetch
        self.beats = []
        self.ack = None

    def accept_data(self, edge, word, templates, payload):
        beat = len(self.beats)
        assert beat < 2 and edge > (self.beats[-1] if beat else self.req_edge), (
            "CompData order", hex(self.pa), edge, beat,
        )
        expected = bind_same_set_comp_data(templates[beat], 0, self.txn, self.dbid, payload[beat])
        assert word == expected, ("CompData fields", hex(self.pa), beat, hex(word), hex(expected))
        self.beats.append(edge)

    def accept_ack(self, edge, word, templates):
        assert self.beats and self.beats[0] < edge and self.ack is None, (
            "CompAck order", hex(self.pa), edge, self.beats,
        )
        home = copyback_field(templates[0], 38, 11)
        observed = tuple(copyback_field(word, low, width)
                         for low, width in ((38, 5), (4, 11), (15, 11), (26, 12)))
        assert observed == (2, home, 0, self.dbid), ("CompAck fields", hex(self.pa), observed)
        self.ack = edge

    @property
    def closed(self):
        return len(self.beats) == 2 and self.ack is not None


def check_prefetch_chi(samples, demand_windows, prefetch_accepted, templates, *, payloads=None):
    """Bind the DUT's allocated tags to actual demand or prefetch admissions."""
    issued = {}
    txn_live = {}
    dbid_live = {}
    payloads = {} if payloads is None else payloads
    assert payloads.keys() <= prefetch_accepted.keys()
    for edge, channel, word in samples:
        identity = copyback_field(word, 26, 12)
        if channel == "tx_req":
            pa = copyback_field(word, 72, 48)
            assert pa not in issued and identity not in txn_live, ("duplicate REQ", edge, hex(pa), identity)
            _check_cache_req(word, 0x26, pa)
            assert (identity >> 9) == (pa >> 6 & 3), ("REQ slice encoded in TxnID", hex(pa), identity)
            prefetch = pa in prefetch_accepted
            if prefetch:
                assert prefetch_accepted[pa] < edge, ("REQ before prefetch acceptance", hex(pa), edge)
            else:
                assert pa in demand_windows, ("REQ without accepted demand or prefetch", hex(pa), edge)
                acquire, first_grant = demand_windows[pa]
                assert acquire < edge < first_grant, ("demand REQ timing", hex(pa), edge)
            # The controlled home assigns DBID as the one-based REQ ordinal modulo 256.
            dbid = (len(issued) + 1) % 256
            assert dbid not in dbid_live, ("DBID reused before complete read", dbid, hex(pa))
            tx = PrefetchRead(pa, identity, dbid, edge, prefetch)
            txn_live[identity] = dbid_live[dbid] = issued[pa] = tx
            continue

        if channel == "rx_dat":
            assert identity in txn_live, ("DAT without outstanding TxnID", edge, identity)
            tx = txn_live[identity]
            tx.accept_data(edge, word, templates, payloads.get(tx.pa, (0, 0)))
        else:
            assert channel == "tx_rsp" and identity in dbid_live, ("unsolicited CHI response", edge, channel, identity)
            tx = dbid_live[identity]
            tx.accept_ack(edge, word, templates)
        if tx.closed:
            del txn_live[tx.txn]
            del dbid_live[tx.dbid]

    assert not txn_live and not dbid_live, ("unsettled CHI read, DAT or CompAck missing", tuple(txn_live), tuple(dbid_live))
    assert issued.keys() == demand_windows.keys() | prefetch_accepted.keys(), "missing CHI read"
    for pa, (_, first_grant) in demand_windows.items():
        assert issued[pa].beats[1] < first_grant, ("GrantData before both CompData beats", hex(pa))
    for pa in prefetch_accepted:
        tx = issued[pa]
        assert tx.beats[0] < tx.ack < tx.beats[1], ("expected first/CompAck/last separation", hex(pa))
    return issued


def check_prefetch_filter(samples, targets, va_bias):
    """Check the declared distinct, no-drop success history by slot conservation."""
    candidates = tuple(pa + va_bias for pa in targets) + tuple(
        targets[-1] + va_bias + index * 64 for index in range(1, 5)
    )
    observed = []
    retired = {}
    for current, following in zip(samples, samples[1:]):
        edge, slots, offer, pipeline_valid, pop = current
        _, next_slots, _, next_pipeline, _ = following
        remaining = slots.copy()
        if pop is not None:
            matching = [slot for slot, address in remaining.items() if address == pop]
            assert len(matching) == 1 and pop not in retired, ("filter retirement identity", edge, hex(pop))
            del remaining[matching[0]]
            retired[pop] = edge
        if pipeline_valid:
            prior = samples[edge - samples[0][0] - 1][2]
            assert prior is not None, ("unbound filter allocation", edge)
            new_slot = min(set(range(16)) - remaining.keys())
            remaining[new_slot] = prior[0]
        assert next_slots == remaining, ("filter occupancy conservation", edge, slots, next_slots, remaining)
        if offer is not None:
            index = len(observed)
            assert index < len(candidates) and offer == (candidates[index], int(index < 8)), (
                "filter candidate or same-page permission", edge, index, offer,
            )
            assert len(slots) == min(index, 16) and bool(next_pipeline) == (index < 16), (
                "full-table admission", edge, index, len(slots), next_pipeline,
            )
            observed.append(offer[0])
    assert tuple(observed) == candidates and not samples[-1][1], "filter did not reach and drain all 16 slots"
    assert retired.keys() == set(candidates[:16]), "missing or extraneous retirement"
    return {va - va_bias: edge for va, edge in retired.items()}


def check_prefetch_translation(requests, responses, targets, va_bias):
    crosses = {pa + va_bias for pa in targets if (pa - 0x800) >> 12 != pa >> 12}
    assert len(requests) == len(responses) == len(crosses), ("translation count", len(requests), len(responses))
    assert {va for _, va, _ in requests} == crosses, "wrong cross-page request identity"
    last = -1
    for (req, va, valid_kind), (rsp, fields, deny, mmio) in zip(requests, responses, strict=True):
        assert last < req < rsp and rsp == req + 1 and valid_kind == 1, ("translation timing", req, rsp, va)
        assert fields == (va - va_bias, 0, 0, 0, 0, 0) and (deny, mmio) == (0, 0), (
            "translation or protection response", hex(va), fields, deny, mmio,
        )
        last = rsp


def check_prefetch_tilelink(demands, hot_gets, monitor, va_bias, *, hot_payloads=None):
    hot_payloads = {} if hot_payloads is None else hot_payloads
    assert hot_payloads.keys() <= set(hot_gets)
    data = [event for event in monitor.tl if event[1] != 2]
    assert len(data) == len(demands) * 6, "DCache obligation count"
    assert [(bank, opcode, pa) for _, bank, opcode, pa in monitor.routes if opcode != 4] == [
        (pa >> 6 & 3, 6, pa) for pa in demands
    ], "DCache PA routing"
    windows = {}
    previous = -1
    for uid, pa in enumerate(demands):
        a, low, high, e, c, ack = data[uid * 6:uid * 6 + 6]
        beats = (a, low, high, e, c, ack)
        assert "".join(entry[2] for entry in beats) == "addecd" and all(
            entry[1] == (pa >> 6 & 1) for entry in beats
        ), ("DCache source lane or order", uid)
        assert previous < a[0] < low[0] < high[0] < e[0] < c[0] < ack[0], ("DCache stage order", uid)
        CdpVpnReplayLedger.check_acquire(uid, pa, pa + va_bias, a[1], a[3])
        sink, cap = low[3][4], low[3][1]
        assert cap in (0, 1), ("GrantData permissions", uid, cap)
        for event in (low, high):
            _check_cache_grant(event[3], (sink, cap), 0)
        assert e[3] == (sink,), ("GrantAck sink", uid, e[3])
        assert c[3][:6] == (6, 1 if cap == 0 else 2, 6, 17, pa, 0), ("clean Release", uid, c[3])
        _check_cache_ack(ack[3], 6)
        windows[pa] = a[0], low[0]
        previous = ack[0]

    gets = [(edge, values) for edge, lane, channel, values in monitor.tl if lane == 2 and channel == "a"]
    assert [values for _, values in gets] == [
        (4, 0, 6, source, pa, 0, 1, 0) for source, pa in enumerate(hot_gets)
    ], "ICache Get identity"
    assert all(edge > previous and values[4] in windows.keys() | hot_payloads.keys()
               for edge, values in gets), "Get without retained warm history"
    routes = [(pa, source) for edge, pa, source in monitor.icache_route]
    assert routes == [(pa, 0x90 + source) for source, pa in enumerate(hot_gets)], "ICache fabric source expansion"
    assert all(a[0] < route[0] for a, route in zip(gets, monitor.icache_route, strict=True)), "ICache route timing"

    replies = [(edge, values) for edge, lane, channel, values in monitor.tl if lane == 2 and channel == "d"]
    live = {source: (a[0], route[0]) for source, (a, route) in enumerate(zip(gets, monitor.icache_route, strict=True))}
    counts = dict.fromkeys(live, 0)
    active = None
    for edge, (opcode, param, size, source, _, denied, corrupt, payload) in replies:
        assert source in live and live[source][1] < edge and counts[source] < 2 and active in (None, source), (
            "ICache completion identity or order", edge, source,
        )
        pa = hot_gets[source]
        expected = hot_payloads.get(pa, (0, 0))[counts[source]]
        assert (opcode, param, size, denied, corrupt, payload) == (1, 0, 6, 0, 0, expected), (
            "ICache AccessAckData", source, counts[source], payload, expected,
        )
        counts[source] += 1
        active = source if counts[source] == 1 else None
    assert all(count == 2 for count in counts.values()), "ICache Get missing two beats"
    return windows


def check_prefetch_path(targets, demand_windows, monitor, templates, va_bias, *, burst, payloads=None):
    """Check slice admission, CHI completion, HintAck production and MSHR release."""
    wanted = set(targets)
    retired = check_prefetch_filter(monitor.filter_samples, targets, va_bias) if burst else {}
    accepted = {}
    for edge, bank, pa, (va, need_trunk, source, kind) in monitor.prefetch_accepted:
        if kind == 11:
            assert burst and bank == 0 and pa in range(0x81000000, 0x81020000, 256), (
                "uncontrolled Stream admission", edge, hex(pa), bank,
            )
            assert (va, need_trunk, source) == (0, 0, 0), ("Stream fields", edge, hex(pa))
            continue
        assert pa in wanted and pa not in accepted and kind == 8, ("prefetch admission identity", edge, hex(pa), kind)
        train_pa = pa - 0x800
        assert train_pa in demand_windows and demand_windows[train_pa][0] < edge, ("prefetch without training", hex(pa), edge)
        assert (bank, va, need_trunk, source) == (
            pa >> 6 & 3, pa + va_bias, 0, 0 if train_pa & 64 else 64,
        ), ("prefetch slice or training source", edge, hex(pa), bank, hex(va), source)
        assert retired.get(pa, -1) < edge, ("slice admission precedes filter retirement", edge, hex(pa))
        accepted[pa] = edge
    assert accepted.keys() == wanted, "missing accepted learned prefetch"
    issued = check_prefetch_chi(monitor.chi, demand_windows, accepted, templates, payloads=payloads)

    hints = {}
    for edge, pa, (denied, corrupt, slot, _) in monitor.consumed:
        if pa in wanted:
            tx = issued[pa]
            assert pa not in hints and tx.beats[1] < edge and (denied, corrupt, slot) == (0, 0, tx.txn & 0x1FF), (
                "prefetch HintAck identity or completion before last DAT", hex(pa), edge, denied, corrupt, slot,
            )
            hints[pa] = edge
    releases = {}
    for edge, pa, slot in monitor.freed:
        if pa in wanted:
            tx = issued[pa]
            assert pa not in releases and tx.beats[1] < edge and slot == (tx.txn & 0x1FF), (
                "prefetch MSHR release identity or completion before last DAT", hex(pa), edge, slot,
            )
            releases[pa] = edge
    assert hints.keys() == releases.keys() == wanted, ("missing HintAck or MSHR release", wanted - hints.keys(), wanted - releases.keys())
    return issued, hints, releases



def _chi_fields(word, *layout):
    return tuple(copyback_field(word, low, width) for low, width in layout)


def check_chi_compack(word, dbid):
    actual = _chi_fields(word, (38, 5), (4, 11), (15, 11), (26, 12), (43, 2))
    assert actual == (2, 2, 0, dbid, 0), ("CompAck identity", actual, dbid)


def _check_chi_read_req(word, pa, *, retry=True, credit_type=0):
    txn = _check_cache_req(word, 0x26, pa)
    actual = _chi_fields(word, (4, 11), (15, 11), (120, 1), (122, 1), (125, 4), (143, 1), (26, 12))
    # Quiescent, serial ICache demand uses the first MSHR of the PA-selected bank.
    assert actual == (0, 0, 0, retry, credit_type, 1, ((pa >> 6) & 3) << 9), (
        "ReadNotSharedDirty identity and credit", actual, hex(pa),
    )
    return txn


def check_chi_read_data(words, txn, dbid, payload, templates):
    assert len(words) == 2, "two CompData beats required"
    for beat, (word, data, template) in enumerate(zip(words, payload, templates, strict=True)):
        assert _chi_fields(word, (4, 11), (15, 11), (26, 12), (38, 11), (49, 4),
                           (53, 2), (55, 3), (65, 12), (79, 2), (98, 32), (418, 4)) == (
            0, 2, txn, 2, 4, 0, 2, dbid, 2 * beat, 0xffffffff, 0,
        ), ("CompData control", beat, hex(word))
        expected = bind_same_set_comp_data(template, 0, txn, dbid, data)
        assert word == expected, ("CompData payload/check byte", beat, hex(word), hex(expected))


def _chi_icache_get(events, pa):
    a_edge, lane, channel, fields = next_chi_event(events, "a")
    assert (lane, channel, fields) == (2, "a", (4, 0, 6, 0, pa, 0, 1, 0)), (
        "ICache request", lane, fields, hex(pa),
    )
    return a_edge


def _chi_icache_data(events, payload):
    beats = []
    for data in payload:
        edge, lane, _, values = next_chi_event(events, "d")
        opcode, param, size, source, _sink, denied, corrupt, word = values
        assert (lane, opcode, param, size, source, denied, corrupt, word) == (
            2, 1, 0, 6, 0, 0, 0, data,
        ), ("ICache AccessAckData", values, hex(data))
        beats.append(edge)
    assert len(beats) == 2 and beats[0] < beats[1], ("ICache DAT order", beats)
    return beats[-1]


def next_chi_event(events, channel):
    assert events, ("missing event", channel)
    event = events.popleft()
    actual = event[1] if len(event) == 3 else event[2]
    assert actual == channel, ("unexpected event", channel, event)
    return event


def _chi_serial_events(tl, chi):
    from collections import deque

    events = sorted((*tl, *chi), key=lambda event: event[0])
    assert all(a[0] < b[0] for a, b in zip(events, events[1:])), "overlap in serial CHI history"
    return deque(events)


def _bound_read_completion(events, txn, dbid, payload, templates):
    words = [next_chi_event(events, "rx_dat")[2] for _ in range(2)]
    check_chi_read_data(words, txn, dbid, payload, templates)
    check_chi_compack(next_chi_event(events, "tx_rsp")[2], dbid)
    _chi_icache_data(events, payload)


def check_chi_read_retry(tl, chi, pa, credit_type, *, grant_first, payload, templates):
    """Check one bounded RetryAck/PCrdGrant handshake independently of link credit."""
    events = _chi_serial_events(tl, chi)
    _chi_icache_get(events, pa)
    _, _, original = next_chi_event(events, "tx_req")
    txn = _check_chi_read_req(original, pa)
    order = (7, 3) if grant_first else (3, 7)
    for opcode in order:
        _, _, rsp = next_chi_event(events, "rx_rsp")
        expected = (original & 15) | (2 << 15) | (opcode << 38) | (credit_type << 66)
        if opcode == 3:
            expected |= txn << 26
        assert rsp == expected, ("retry response or protocol credit", opcode, hex(rsp), hex(expected))
    _, _, reissue = next_chi_event(events, "tx_req")
    _check_chi_read_req(reissue, pa, retry=False, credit_type=credit_type)
    expected = (original & ~((1 << 122) | (15 << 125))) | (credit_type << 125)
    assert reissue == expected, ("reissue identity or SAM target", hex(reissue), hex(expected))
    _bound_read_completion(events, txn, 5, payload, templates)
    assert not events, ("outstanding or unsolicited retry traffic", list(events))


# CHI E.b table 4-42/43/44. For this clean-unique history the implementation
# selects I, UC or SC and sends only status on the first non-forwarded snoop.
_CLEAN_SNOOPS = ((9, 0, 0), (8, 0, 2), (10, 0, 0), (7, 1, 0),
                 (4, 1, 1), (7, 0, 0), (4, 0, 1), (9, 0, 0))


def _check_chi_snoop(word, pa, txn, opcode, ret_to_src):
    expected = 14 | (2 << 4) | (txn << 15) | (opcode << 50) | ((pa >> 3) << 55)
    expected |= (1 << 101) | (ret_to_src << 102)
    assert word == expected, ("snoop address/control", hex(word), hex(expected))


def _check_snoop_data(word, txn, state, beat, payload, *, dbid=0):
    parity = sum((byte.bit_count() % 2 == 0) << i
                 for i, byte in enumerate(payload.to_bytes(32, "little")))
    expected = (2 << 4) | (txn << 26) | (1 << 49) | (state << 55) | (2 * beat << 79)
    expected |= (dbid << 65) | (0xffffffff << 98) | (payload << 130) | (parity << 386)
    assert word == expected, ("SnpRespData identity/state/data/check", hex(word), hex(expected))


def check_chi_snoop_readback(tl, chi, payload, templates):
    events = _chi_serial_events(tl, chi)
    dbid = 0

    def get(pa, *, miss):
        nonlocal dbid
        _chi_icache_get(events, pa)
        if miss:
            dbid += 1
            txn = _check_chi_read_req(next_chi_event(events, "tx_req")[2], pa)
            _bound_read_completion(events, txn, dbid, payload, templates)
        else:
            _chi_icache_data(events, payload)

    for index, (opcode, return_data, state) in enumerate(_CLEAN_SNOOPS):
        pa = 0x80000000 + 64 * index
        get(pa, miss=True)
        snoop_id = 0x610 + index
        _check_chi_snoop(next_chi_event(events, "rx_snp")[2], pa, snoop_id, opcode, return_data)
        rsp = next_chi_event(events, "tx_rsp")[2]
        assert rsp == (2 << 4) | (snoop_id << 26) | (1 << 38) | (state << 45), (
            "SnpResp identity and state", index, hex(rsp), state,
        )
        if index in (4, 6):
            assert state == 1, "second snoop starts from SC"
            opcode, state = (7, 0) if index == 4 else (4, 1)
            snoop_id = 0x620 + index
            _check_chi_snoop(next_chi_event(events, "rx_snp")[2], pa, snoop_id, opcode, 1)
            for beat, data in enumerate(payload):
                _check_snoop_data(next_chi_event(events, "tx_dat")[2], snoop_id, state, beat, data)
        get(pa, miss=state == 0)
    assert dbid == 14 and not events, ("snoop/readback completion", dbid, list(events))



def check_cdp_eviction_tilelink(events, conflicts, cold_payload, release_source):
    demand, pointers, _ = check_cdp_eviction_tl(
        events, ((0x80020000, 0x8000020000, 0x8000008fc0, conflicts),),
        cold_payload, release_source, release_pointer=False,
    )
    return demand, pointers[0]


def check_cdp_eviction_tl(events, plans, cold_payload, release_source, *, release_pointer):
    from collections import deque

    tl = deque(events)
    demand = {}
    completed = {}
    pointers = []

    def get(pa, data):
        start = _chi_icache_get(tl, pa)
        completed[pa] = _chi_icache_data(tl, data)
        demand[pa] = start

    def acquire(pa, va, payload, *, release):
        edge, lane, _, fields = next_chi_event(tl, "a")
        CdpVpnReplayLedger.check_acquire(edge, pa, va, lane, fields)
        _, first_lane, _, low = next_chi_event(tl, "d")
        _, last_lane, _, high = next_chi_event(tl, "d")
        grant = low[4], low[1]
        assert (first_lane, last_lane) == (0, 0) and grant[1] in (0, 1), ("Grant permission", low, high)
        _check_cache_grant(low, grant, payload[0])
        _check_cache_grant(high, grant, payload[1])
        ack_edge, e_lane, _, sink = next_chi_event(tl, "e")
        assert (e_lane, sink) == (0, (grant[0],)), ("GrantAck sink", sink)
        done = ack_edge
        if release:
            _, c_lane, _, message = next_chi_event(tl, "c")
            shrink = 1 if grant[1] == 0 else 2
            assert (c_lane, message[:6]) == (0, (6, shrink, 6, release_source, pa, 0)), (
                "clean training Release source/permission", message,
            )
            done, d_lane, _, values = next_chi_event(tl, "d")
            assert (d_lane, values[0], values[2], values[3], values[5], values[6]) == (
                0, 6, 6, release_source, 0, 0,
            ), ("training ReleaseAck", values)
        return edge, done

    get(0x80000000, cold_payload)
    for _ in range(130):
        acquire(0x80000000, 0x8000004000, cold_payload, release=True)
    for pa, va, pointer, conflicts in plans:
        demand[pa], completed[pa] = acquire(pa, va, (pointer, 0), release=release_pointer)
        pointers.append(completed[pa])
        for conflict in conflicts:
            get(conflict, (0, 0))
    assert not tl, ("unsolicited TileLink transaction", list(tl))
    return demand, tuple(pointers), completed


def check_cdp_eviction_peer(chi, target, reads, admissions, payloads, templates, *, evict):
    """Track TXN lifetime, independent read DBIDs and the clean Evict's Comp/CompAck."""
    dat = CdpReadDataLedger()
    observed_reads = []
    read_pending = {}
    read_ack = {}
    live_dbids = set()
    fill_done = {}
    eviction = []
    evict_dbid = 0x92

    for edge, channel, word in chi:
        txn, = _chi_fields(word, (26, 12))
        if channel == "tx_req":
            opcode, pa = _chi_fields(word, (62, 7), (72, 48))
            _check_cache_req(word, opcode, pa)
            assert _chi_fields(word, (4, 11), (15, 11)) == (0, 0), (
                "unexpected SAM target or RN", edge, hex(word),
            )
            if opcode == 0x42:
                assert (evict and not eviction and pa == target and txn not in read_pending
                        and evict_dbid not in live_dbids), (
                    "unexpected clean eviction address or identity", edge, hex(word),
                )
                eviction.append((edge, word))
                continue
            assert opcode == 0x26 and pa in admissions and pa not in observed_reads and admissions[pa] < edge, (
                "unexpected or unaccepted CHI read", edge, hex(pa), opcode,
            )
            assert txn >> 9 == (pa >> 6) & 3, ("CHI bank", edge, hex(pa), txn)
            observed_reads.append(pa)
            dbid = len(observed_reads)
            assert dbid not in live_dbids, ("read DBID already live", edge, dbid)
            live_dbids.add(dbid)
            words = tuple(bind_same_set_comp_data(t, 0, txn, dbid, data)
                          for t, data in zip(templates, payloads[pa], strict=True))
            dat.issue(edge, pa, word, words)
            read_pending[txn] = (edge, pa, dbid)

        elif channel == "rx_dat":
            assert txn in read_pending, ("unmatched read data TxnID", edge, txn)
            issue_edge, pa, dbid = read_pending[txn]
            assert issue_edge < edge, ("DAT before read", edge, txn)
            dat.accept(edge, word)
            if copyback_field(word, 79, 2) == 0:
                assert dbid not in read_ack
                read_ack[dbid] = (edge, pa)
            else:
                fill_done[pa] = edge
                del read_pending[txn]

        elif channel == "rx_rsp":
            assert len(eviction) == 1 and eviction[0][0] < edge, ("unmatched eviction Comp", edge)
            request = eviction[0][1]
            expected = (request & 15) | (2 << 15) | (copyback_field(request, 26, 12) << 26)
            expected |= (4 << 38) | (evict_dbid << 54)
            assert word == expected, ("eviction Comp identity", hex(word), hex(expected))
            eviction.append((edge, word))

        elif channel == "tx_rsp":
            check_chi_compack(word, txn)
            if txn == evict_dbid:
                assert len(eviction) == 2 and eviction[-1][0] < edge, ("unmatched eviction CompAck", edge)
                eviction.append((edge, word))
            else:
                assert txn in read_ack and read_ack[txn][0] < edge, ("unmatched read CompAck", edge, txn)
                del read_ack[txn]
                live_dbids.remove(txn)

        else:
            raise AssertionError(("unexpected CHI channel including CopyBackWrData", edge, channel))

    assert tuple(observed_reads) == reads and set(fill_done) == set(reads), ("unclosed reads", observed_reads)
    assert not (read_pending or read_ack or live_dbids or dat.pending), ("outstanding read obligations", read_pending, read_ack)
    assert len(eviction) == (3 if evict else 0), ("unclosed clean eviction", eviction)
    return fill_done, eviction


def check_cdp_eviction_filter(monitor, target, conflicts, fill_done, eviction, demand):
    state = monitor.state_snapshot()
    assert not set(conflicts) & {target} and target not in demand, ("CDP consumed before eviction", demand)
    if len(conflicts) == 7:
        assert not (monitor.victims or monitor.triggers or monitor.writes or any(state)), (
            "seven conflicts must preserve the filter", monitor.writes, state,
        )
        return
    assert len(monitor.writes) == len(monitor.triggers) == len(monitor.victims) == 1, (
        "exactly one accepted unused-CDP update", monitor.victims, monitor.triggers, monitor.writes,
    )
    main_edge, bank, accessed, prefetched, source, retry = monitor.victims[0]
    assert (bank, accessed, prefetched, source, retry) == ((target >> 6) & 3, 0, 1, 9, 0), (
        "unused CDP victim", monitor.victims,
    )
    trigger_edge, victim_pa = monitor.triggers[0]
    assert victim_pa == target
    write_edge, fields, task, prior_state = monitor.writes[0]
    group, tag, _way, *slots = fields
    expected_group = (target >> 18) & 63
    offset = (target >> 12) & 63
    assert (group, tag, task) == (expected_group, target >> 24, (offset, 0, 1)), (
        "first FilterTable write group/tag/offset, miss and eviction", fields[:3], task,
    )
    assert slots == [3 if index == offset else 2 for index in range(64)], ("FilterTable slot values", slots)
    assert not any(prior_state) and state == monitor.state_after_write, ("FilterTable state continuity", state)
    assert state[group] != 0 and not any(value for i, value in enumerate(state) if i != group), (
        "one updated replacement group", state,
    )
    assert fill_done[target] < demand[conflicts[0]] <= demand[conflicts[-1]] < main_edge < trigger_edge < write_edge
    assert any(trigger_edge < edge < write_edge and index == group for edge, index in monitor.queries), (
        "missing FilterTable query before write", group,
    )
    assert main_edge < eviction[0][0], ("victim must precede Evict request", eviction)


def check_cdp_filter_diagonal(monitor, group, target, conflicts, fill_done, eviction, demand, end, prior, *, write=None):
    main_edge, bank, accessed, prefetched, source, retry = monitor.victims[group]
    assert (bank, accessed, prefetched, source, retry) == ((target >> 6) & 3, 0, 1, 9, 0), (
        "unused CDP victim", group, monitor.victims[group],
    )
    trigger, address = monitor.triggers[group]
    assert address == target and target not in demand, ("unused victim address", group, address)
    write_edge, fields, task, before = monitor.writes[group] if write is None else write
    idx, tag, way, *slots = fields
    expected_group, offset = (target >> 18) & 63, (target >> 12) & 63
    assert (idx, tag, task) == (expected_group, target >> 24, (offset, 0, 1)), (
        "FilterTable group/tag/offset", group, fields[:3], task,
    )
    assert slots == [3 if slot == offset else 2 for slot in range(64)], ("FilterTable slot values", group, slots)
    assert before == prior and before[idx] == 0, ("FilterTable prior state", group, before, prior)
    after = monitor.write_states[write_edge]
    # The first use is a miss from a zeroed group. The chosen way is an
    # observation, while the encoded state transition follows the frozen update.
    assert 0 <= way < 4
    updated = (before[idx] | (4 if way < 2 else 0))
    updated |= (1 if way == 0 else 2 if way == 2 else 0)
    expected = prior[:idx] + (updated,) + prior[idx + 1:]
    assert updated != before[idx] and after == expected, ("FilterTable replacement state", group, after, expected)
    assert fill_done[target] < demand[conflicts[0]] < demand[conflicts[-1]] < main_edge < trigger < write_edge
    assert any(trigger < edge < write_edge and query == idx for edge, query in monitor.queries), (
        "missing FilterTable query", group, idx,
    )
    assert write_edge <= eviction[0][0] < eviction[-1][0] < end, ("group Evict completion", group, eviction)
    return expected


def check_grant_flight(tl, chi, routes, slots, templates, *, delayed):
    """Check the serial grants, their independently scheduled E, and allocation state."""
    from collections import deque

    sources = (15, *range(16))
    addresses = {source: 0x80200100 + source * 0x100 for source in range(16)}
    events = deque(tl)
    peer = deque(chi)
    live = {}
    grants = []
    acks = []

    def acknowledge(event, expected_source):
        edge, lane, _, (sink,) = event
        assert lane == 0 and sink in live, ("GrantAck sink is not live", event)
        source, last_beat = live.pop(sink)
        assert source == expected_source and last_beat < edge, ("GrantAck source/order", event, source)
        acks.append((edge, sink - 768))

    for uid, source in enumerate(sources):
        pa = addresses[source]
        payload = (0x2100 + source, 0x3900 + source)
        a_edge, lane, _, fields = next_chi_event(events, "a")
        assert (lane, fields) == (0, (6, 1, 6, source, pa, 0, pa >> 6, 3, 1)), (
            "AcquireBlock identity", uid, fields,
        )
        if uid < 16:
            req = next_chi_event(peer, "tx_req")
            txn = _check_cache_req(req[2], 7, pa)
            assert _chi_fields(req[2], (4, 11), (143, 1)) == (0, 1), ("ReadUnique control", req)
            fill = [next_chi_event(peer, "rx_dat") for _ in payload]
            ack = next_chi_event(peer, "tx_rsp")
            dbid = 0xa0 + uid
            check_chi_read_data([beat[2] for beat in fill], txn, dbid, payload, templates)
            check_chi_compack(ack[2], dbid)
            assert a_edge < req[0] < fill[0][0] < fill[1][0] < ack[0], ("fill order", uid)
        else:
            assert not peer, ("extra CHI after hot grant", tuple(peer))

        sink = None
        for data in payload:
            d_edge, lane, _, fields = next_chi_event(events, "d")
            opcode, param, size, d_source, current_sink, denied, corrupt, word = fields
            assert (lane, opcode, param, size, d_source, denied, corrupt, word) == (
                0, 5, 0, 6, source, 0, 0, data,
            ), ("GrantData beat", uid, fields, hex(data))
            if sink is None:
                assert 768 <= current_sink < 784 and current_sink not in live, (
                    "GrantData sink reuse/range", uid, current_sink,
                )
                assert a_edge < d_edge and (uid == 16 or ack[0] < d_edge), ("GrantData order", uid)
                first_beat = d_edge
                sink = current_sink
            else:
                assert current_sink == sink and first_beat < d_edge, ("GrantData identity/order", uid, fields)
        live[sink] = (source, d_edge)
        grants.append((a_edge, first_beat, source, sink - 768))

        if not delayed or uid == 0:
            acknowledge(next_chi_event(events, "e"), source)
        if uid == 0:
            c_edge, lane, _, release = next_chi_event(events, "c")
            assert lane == 0 and release[:6] == (6, 1, 6, 17, pa, 0) and acks[-1][0] < c_edge, (
                "warm Release", release,
            )
            edge, lane, _, (op, param, size, src, _, denied, corrupt, _) = next_chi_event(events, "d")
            assert (lane, op, param, size, src, denied, corrupt) == (0, 6, 0, 6, 17, 0, 0) and c_edge < edge, (
                "warm ReleaseAck", edge, lane, src,
            )
    if delayed:
        for source in reversed(range(16)):
            acknowledge(next_chi_event(events, "e"), source)
    assert not events and not peer and not live, ("undrained grant history", events, peer, live)
    assert [(bank, op, pa) for _, bank, op, pa in routes] == [
        (0, 6, addresses[source]) for source in sources
    ], ("accepted grant routes", routes)

    pending = {}
    grant_order = deque(grants)
    ack_order = deque(acks)
    peak = 0
    for edge, occupied, insert, ack in slots:
        assert occupied == pending, ("GrantBuffer slot state", edge, occupied, pending)
        peak = max(peak, len(pending))
        if insert is not None:
            assert grant_order and len(pending) < 16, ("unexpected GrantBuffer allocation", edge)
            a_edge, first_beat, source, outer_slot = grant_order.popleft()
            pa = addresses[source]
            slot = next(i for i in range(16) if i not in pending)
            identity = (pa >> 8 & 1023, pa >> 18)
            assert insert == (slot, 64 + source, *identity) and slot == outer_slot, (
                "GrantBuffer allocation identity", edge, insert, slot, source,
            )
            assert a_edge < edge < first_beat, ("GrantBuffer allocation order", edge, a_edge, first_beat)
            pending[slot] = identity
        if ack is not None:
            assert ack_order and ack in occupied, ("GrantBuffer empty acknowledgement", edge, ack)
            ack_edge, slot = ack_order.popleft()
            assert ack == slot and ack_edge < edge, ("GrantBuffer acknowledgement identity", edge, ack, slot)
            del pending[slot]
    assert not pending and not grant_order and not ack_order, "GrantBuffer did not drain"
    assert peak == (16 if delayed else 1), ("GrantBuffer peak occupancy", peak)
    return peak


def check_cdp_filter_contention(queries, blocked, writes, triggers, accepted, *, gap):
    """Check a FilterTable write competing with an independent group query."""
    addresses = (0x81000140, 0x81041180)
    assert len(triggers) == 134 and all(row[1:] == (0, 1, 0x80000000) for row in triggers[:130]), (
        "CDP training history", triggers,
    )
    assert tuple(row[1:] for row in triggers[130:]) == (
        (1, 0, 0x81000100), (1, 0, 0x81041100), (0, 1, addresses[0]), (0, 1, addresses[1]),
    ), ("CDP use/eviction identity", triggers[-4:])
    assert len(writes) == 4 and len(accepted) == 2
    first, second = accepted
    assert second - first == gap
    first_trigger, second_trigger = (row[0] for row in triggers[-2:])
    assert first < first_trigger and second < second_trigger

    first_write, second_write = writes[2:]
    expected_windows = []
    for edge, _, _, pa in triggers:
        group, tag = pa >> 18 & 63, pa >> 24
        if gap == 2 and edge == second_trigger:
            expected_windows.append((edge + 1, 0, group, group, tag))
            assert edge + 1 == first_write[0], ("query must overlap first write", edge, first_write[0])
        expected_windows.append((edge + 1 + (gap == 2 and edge == second_trigger), 1, group, group, tag))
    assert queries == expected_windows and blocked == ([first_write[0]] if gap == 2 else []), (
        "FilterTable held query or acceptance", queries[-5:], blocked,
    )
    for group, (edge, fields, task, prior) in enumerate((first_write, second_write)):
        index, tag, way, *slots = fields
        old_way = writes[group][1][2]
        assert (index, tag, way, task) == (group, 129, old_way, (group, 1, 0)), (
            "FilterTable use identity", fields[:3], task,
        )
        assert slots == [2] * 64, ("FilterTable decrement payload", group, slots)
        assert prior[group] != 0 and edge > triggers[-2 + group][0]
    assert first_write[0] < second_write[0]


def check_cdp_hot_acquires(events, routes):
    """Two independent sources acquire and release the already-hot successor lines."""
    results = []
    for lane, bank, pa, va in ((1, 1, 0x81000140, 0x8000040140), (0, 2, 0x81041180, 0x8000041180)):
        rows = [event for event in events if event[1] == lane]
        assert "".join(row[2] for row in rows) == "addecd", ("CDP hot UID obligations", lane, rows)
        a, low, high, ack, release, complete = rows
        assert a[3] == (6, 0, 6, 0, pa, va >> 12 & 3, va >> 6, 2, 1), ("CDP hot Acquire", a)
        sink = low[3][4]
        for datum in (low, high):
            _check_cache_grant(datum[3], (sink, 0), 0)
        assert ack[3] == (sink,), ("CDP hot GrantAck", ack)
        assert release[3][:6] == (6, 1, 6, 17, pa, 0), ("CDP hot Release", release)
        assert complete[3][:4] == (6, 0, 6, 17) and complete[3][5:7] == (0, 0), (
            "CDP hot ReleaseAck", complete,
        )
        matching = [edge for edge, b, op, addr in routes if (b, op, addr) == (bank, 6, pa)]
        assert len(matching) == 1 and a[0] < matching[0] < low[0], ("CDP hot internal accept", matching, a)
        assert a[0] < low[0] < high[0] < ack[0] < release[0] < complete[0]
        results.append(a[0])
    assert len(events) == 12
    return results


def check_snoop_probe_windows(samples, addresses, *, internal):
    """Check stable valid through a wait and one acceptance for each address."""
    accepted = {}
    pending = None
    for edge, ready, fields in samples:
        pa = fields[2] if internal else fields[1]
        assert fields == ((6, 2, pa) if internal else (2, pa, 0)), ("Probe fields", edge, fields)
        assert pa in addresses and pa not in accepted, ("Probe address or duplicate", edge, pa)
        if pending is None:
            first = edge
        else:
            prev_edge, prev_fields = pending
            assert (edge, fields) == (prev_edge + 1, prev_fields), ("Probe not held stable", edge, fields)
        pending = None if ready else (edge, fields)
        if ready:
            accepted[pa] = (first, edge)
    assert pending is None and tuple(accepted) == addresses, ("Probe acceptance/order", accepted)
    return accepted


def check_snoop_c_responses(samples, addresses, probes, payloads, *, source):
    completed = {}
    index = 0
    for pa in addresses:
        data = payloads[pa]
        expected = (4, (0,)) if data == (0, 0) else (5, data)
        op, beats = expected
        last = probes[pa][1]
        for word in beats:
            assert index < len(samples), ("missing ProbeAck", pa)
            edge, ready, fields = samples[index]
            identity = (op, 1, 6, source, pa, 0)
            assert ready and last < edge and fields[:6] == identity, ("ProbeAck identity/order", edge, fields)
            if op == 5 and source == 17:
                assert fields[6] == word, ("ProbeAckData payload", edge, fields, word)
            last = edge
            index += 1
        completed[pa] = last
    assert index == len(samples), ("extra ProbeAck", samples[index:])
    return completed


def check_snoop_burst(tl, chi, b_inner, b_outer, c_inner, c_outer, templates, *, delayed):
    """Verify trunk authorization, both B/C boundaries and the CHI readback."""
    from collections import deque

    addresses = tuple(0x80200100 + j * 0x100 for j in range(4))
    payloads = {pa: (0x31 + j if j % 2 == 0 else 0, 0) for j, pa in enumerate(addresses)}
    events = deque(row for row in tl if row[2] != "c")
    peer = deque(chi)

    def fill(pa, dbid, data, *, opcode, start):
        req = next_chi_event(peer, "tx_req")
        txn = _check_cache_req(req[2], opcode, pa)
        assert _chi_fields(req[2], (4, 11), (143, 1)) == (0, 1), ("snoop history REQ", req)
        beats = [next_chi_event(peer, "rx_dat") for _ in data]
        check_chi_read_data([event[2] for event in beats], txn, dbid, data, templates)
        ack = next_chi_event(peer, "tx_rsp")
        check_chi_compack(ack[2], dbid)
        assert start < req[0] < beats[0][0] < beats[1][0] < ack[0], ("snoop history fill order", req, ack)
        return ack[0]

    trunks = {}
    for j, pa in enumerate(addresses):
        edge, lane, _, fields = next_chi_event(events, "a")
        assert (lane, fields) == (0, (6, 1, 6, 0, pa, 0, pa >> 6, 3, 1)), (
            "snoop trunk Acquire", edge, fields,
        )
        ack_edge = fill(pa, 0xa0 + j, (0, 0), opcode=7, start=edge)
        same_sink = None
        for _ in range(2):
            d_edge, lane, _, values = next_chi_event(events, "d")
            assert lane == 0 and ack_edge < d_edge
            sink = values[4]
            assert same_sink is None or sink == same_sink, ("snoop GrantData sink changed", values)
            _check_cache_grant(values, (sink, 0), 0)
            same_sink = sink
            ack_edge = d_edge
        e_edge, lane, _, e = next_chi_event(events, "e")
        assert (lane, e) == (0, (same_sink,)) and ack_edge < e_edge, ("snoop trunk GrantAck", e)
        trunks[pa] = e_edge

    inside = check_snoop_probe_windows(b_inner, addresses, internal=True)
    outside = check_snoop_probe_windows(b_outer, addresses, internal=False)
    inner_c = check_snoop_c_responses(c_inner, addresses, inside, payloads, source=81)
    outer_c = check_snoop_c_responses(c_outer, addresses, outside, payloads, source=17)
    assert [edge for edge, _, ch, _ in tl if ch == "c"] == [edge for edge, _, _ in c_outer], (
        "unexpected C lane or missing C acceptance", tl,
    )
    waits = [end - start for start, end in inside.values()]
    outside_waits = [end - start for start, end in outside.values()]
    assert waits[:2] == [0, 0] and all((wait > 0) == delayed for wait in waits[2:]), ("inner B waits", waits)
    assert (outside_waits[0] > 0) == delayed, ("outer B wait", outside_waits)

    sent = {}
    responses = dict.fromkeys(addresses, 0)
    for j in range(4):
        while peer and peer[0][1] in ("tx_dat", "tx_rsp"):
            _consume_burst_response(peer.popleft(), addresses, sent, responses, inner_c, payloads)
        edge, _, word = next_chi_event(peer, "rx_snp")
        pa = addresses[j]
        _check_chi_snoop(word, pa, 0x630 + j, 7, 1)
        assert max(trunks.values()) < edge < inside[pa][0]
        assert inside[pa][1] < outside[pa][0] <= outside[pa][1] < outer_c[pa] < inner_c[pa], (
            "parent and slice Probe/ProbeAck ordering", pa, inside[pa], outside[pa],
        )
        sent[pa] = edge
    while peer and peer[0][1] in ("tx_dat", "tx_rsp"):
        _consume_burst_response(peer.popleft(), addresses, sent, responses, inner_c, payloads)
    assert tuple(responses.values()) == (2, 1, 2, 1), ("snoop response beat completion", responses)

    for j, pa in enumerate(addresses):
        start = _chi_icache_get(events, pa)
        assert max(inner_c.values()) < start
        ack_edge = fill(pa, 0xa4 + j, payloads[pa], opcode=0x26, start=start)
        assert ack_edge < _chi_icache_data(events, payloads[pa])
    assert not peer and not events, ("undrained snoop/readback transactions", peer, events)
    return waits, outside_waits


def _consume_burst_response(event, addresses, sent, responses, c_done, payloads):
    edge, channel, word = event
    txn, = _chi_fields(word, (26, 12))
    index = txn - 0x630
    assert 0 <= index < len(addresses), ("snoop response TxnID", event)
    pa = addresses[index]
    assert pa in sent and c_done[pa] < edge, ("snoop response with pending C", event)
    beat = responses[pa]
    # This MSHR ProbeAck route carries the accepted SNP TxnID in the DBID field.
    if index % 2:
        expected = (2 << 4) | (txn << 26) | (1 << 38) | (txn << 54)
        assert channel == "tx_rsp" and beat == 0 and word == expected, ("SnpResp_I", event)
    else:
        assert channel == "tx_dat" and beat < 2, ("SnpRespData_I_PD expected", event)
        _check_snoop_data(word, txn, 4, beat, payloads[pa][beat], dbid=txn)
    responses[pa] += 1


def _coherence_snp(pa, txn, opcode):
    return (2 << 4) | (txn << 15) | (opcode << 50) | ((pa >> 3) << 55) | (1 << 101)


def _coherence_snoop_rsp(txn, state=0, *, dbid=0):
    return (2 << 4) | (txn << 26) | (1 << 38) | (state << 45) | (dbid << 54)


def _coherence_data_fields(payload, byte_enable, beat):
    parity = sum((byte.bit_count() % 2 == 0) << index
                 for index, byte in enumerate(payload.to_bytes(32, "little")))
    return (2 * beat << 79) | (byte_enable << 98) | (payload << 130) | (parity << 386)


def _coherence_fill(chi, txn, payload):
    for beat, data in enumerate(payload):
        _, _, word = next_chi_event(chi, "rx_dat")
        expected = (2 << 15) | (txn << 26) | (2 << 38) | (4 << 49) | (2 << 55)
        expected |= _coherence_data_fields(data, 0xffffffff, beat)
        assert word == expected, ("CompData identity/data/check", beat, hex(word), hex(expected))
    ack_edge, _, ack = next_chi_event(chi, "tx_rsp")
    check_chi_compack(ack, 0)
    return ack_edge


def check_cmo_nested_tl(tl, *, clean, payload):
    a, first, second, e, low, high, release_ack, cmo, ack = tl
    assert all(event[1] == 0 for event in tl), ("CMO TL lane", tl)
    assert tuple(event[2] for event in tl) == tuple("addeccdad"), (
        "CMO TL sequence", [event[2] for event in tl],
    )
    pa = 0x80200000
    assert a[3][:5] == (6, 1, 6, 0, pa), ("AcquireBlock NtoT", a)
    sink = first[3][4]
    for event in (first, second):
        assert event[3] == (5, 0, 6, 0, sink, 0, 0, 0), ("GrantData toT", event)
    assert e[3] == (sink,), ("GrantAck identity", e)
    for event, data in zip((low, high), payload, strict=True):
        assert event[3] == (7, 1, 6, 17, pa, 0, data), ("ReleaseData TtoN", event)
    _check_cache_ack(release_ack[3], 6)
    assert cmo[3][:5] == (12 if clean else 13, 0, 6, 17, pa), ("CMO request identity", cmo)
    _check_cache_ack(ack[3], 8)
    assert all(a[0] < b[0] for a, b in zip(tl, tl[1:])), ("CMO ordered TL transfers", tl)
    return a[0], first[0], cmo[0], ack[0]


def check_cmo_nested_chi(events, tl_edges, *, clean, same, payload):
    from collections import deque

    chi = deque(events)
    pa, snp_txn = 0x80200000, 0x633
    acquire, grant, cmo, cbo_ack = tl_edges
    req_edge, _, request = next_chi_event(chi, "tx_req")
    txn = _check_cache_req(request, 7, pa)
    assert txn == 0 and acquire < req_edge, ("ReadUnique identity/order", txn, req_edge)
    comp_ack = _coherence_fill(chi, txn, (0, 0))
    snp_edge, _, snoop = next_chi_event(chi, "rx_snp")
    assert snoop == _coherence_snp(pa if same else pa + 0x100, snp_txn, 7), ("SnpUnique", snp_edge)
    wb_edge, _, wb = next_chi_event(chi, "tx_req")
    wb_txn = _check_cache_req(wb, 0x17 if clean else 0x1b, pa)
    assert comp_ack < grant < cmo < snp_edge < wb_edge and wb_txn == txn, (
        "CMO/writeback admission and identity", tl_edges, comp_ack, snp_edge, wb_edge, wb_txn,
    )
    response_edge = wb_edge
    if same:
        for beat, data in enumerate(payload):
            edge, _, word = next_chi_event(chi, "tx_dat")
            # Direct nested response uses the existing MainPipe DBID rule.
            _check_snoop_data(word, snp_txn, 4, beat, data)
            assert response_edge < edge, ("nested snoop response order", response_edge, edge)
            response_edge = edge
    else:
        response_edge, _, response = next_chi_event(chi, "tx_rsp")
        assert wb_edge < response_edge and response == _coherence_snoop_rsp(snp_txn), (
            "different-address SnpResp_I", response_edge, hex(response),
        )
    dbid_edge, _, dbid_rsp = next_chi_event(chi, "rx_rsp")
    dbid = 5
    assert response_edge < dbid_edge and dbid_rsp == (
        (2 << 15) | (wb_txn << 26) | (5 << 38) | (dbid << 54)
    ), ("CompDBIDResp identity/order", dbid_edge, hex(dbid_rsp))
    maintenance_edge, _, maintenance = next_chi_event(chi, "tx_req")
    maintenance_txn = _check_cache_req(maintenance, 8 if clean else 9, pa)
    assert dbid_edge < maintenance_edge, ("CMO maintenance before DBID", maintenance_edge)
    end = maintenance_edge
    for beat, original in enumerate(payload):
        edge, _, word = next_chi_event(chi, "tx_dat")
        expected = (2 << 4) | (dbid << 26) | (2 << 49)
        if not same:
            expected |= (6 << 55) | _coherence_data_fields(original, 0xffffffff, beat)
        else:
            expected |= _coherence_data_fields(0, 0, beat)
        assert end < edge and word == expected, ("CopyBackWrData identity/data/check", beat, hex(word), hex(expected))
        end = edge
    comp_edge, _, comp = next_chi_event(chi, "rx_rsp")
    assert end < comp_edge < cbo_ack and comp == ((2 << 15) | (maintenance_txn << 26) | (4 << 38)), (
        "Comp_I/CBOAck completion", comp_edge, cbo_ack, hex(comp),
    )
    assert not chi, ("unexpected traffic after CBOAck", list(chi))


def check_cmo_nested_mshr(rows, *, clean, same):
    delivery = 1101 if same else 1099
    waits, accepted, captures = [], [], []
    pa = 0x80200000 if same else 0x80200100
    assert tuple(rows) == tuple(range(1096, 1105)), "missing CMO nesting snapshots"
    for edge, sample in rows.items():
        rx, ms, arb = (sample[group] for group in ("rx", "ms", "arb"))
        live = [i for i in range(16) if ms[f"io_msInfo_{i}_valid"]]
        assert live == ([0] if edge >= 1097 else []), ("CMO live MSHR slot", edge, live)
        intake = rx["io_rxsnp_valid"] and rx["io_rxsnp_ready"]
        assert bool(intake) == (edge == 1096), ("SNP receive handshake", edge, intake)
        if intake:
            assert (rx["io_rxsnp_bits_txnID"], rx["io_rxsnp_bits_addr"]) == (0x633, pa >> 3), (
                "SNP received identity", edge,
            )
        assert rx["queue.io_deq_valid"] == int(1097 <= edge <= delivery), ("SNP queue obligation", edge)
        mshr = tuple(ms[f"io_msInfo_0_bits_{name}"] for name in (
            "set", "reqTag", "metaTag", "meta_state", "meta_dirty", "dirHit",
            "s_release", "w_rprobeacklast", "w_releaseack",
        ))
        if 1097 <= edge <= delivery:
            assert mshr == (0, 8200, 8200, 3, 1, 1, int(edge >= 1098), 1, 0), (
                "CMO dirty prestate and release gate", edge, mshr,
            )
        if rx["io_task_valid"]:
            (accepted if rx["io_task_ready"] else waits).append(edge)
            assert rx["io_task_bits_snpHitRelease"] == int(same), ("CMO address match", edge)
            if same:
                nested = tuple(rx[f"io_task_bits_snpHitRelease{name}"] for name in (
                    "Idx", "ToInval", "ToClean", "WithData", "Meta_state", "Meta_dirty",
                ))
                assert nested == (0, int(not clean), int(clean), 1, 3, 1), ("CMO nested direction", edge, nested)
        if arb["valid"] and arb["bits_txnID"] == 0x633 and not arb["bits_mshrTask"]:
            assert (arb["bits_channel"], arb["bits_set"], arb["bits_tag"]) == (2, int(not same), 8200), (
                "SNP captured identity", edge,
            )
            captures.append(edge)
        changes = tuple(ms[f"io_nestedwb_b_{name}"] for name in ("toClean", "toN", "inv_dirty"))
        expected = ((1, 1, 0) if clean else (0, 0, 1)) if same and edge == 1103 else (0, 0, 0)
        assert changes == expected, ("CMO nested state transition request", edge, changes)
        if edge == 1104:
            assert mshr[3:5] == ((0, 0) if same else (3, 1)), ("CMO nested post-state", edge, mshr)
    assert waits == list(range(1098, delivery)) and accepted == [delivery] and captures == [delivery + 1], (
        "SNP stall, unique delivery and capture", waits, accepted, captures,
    )


def check_cold_snoop_credit(events, rows, *, gap):
    expected = [(1062 + i * gap, "rx_snp", _coherence_snp(0x80200100 + 0x100 * i, 0x633 + i, 7))
                for i in range(2)]
    expected.extend((1068 + i * gap, "tx_rsp", _coherence_snoop_rsp(0x633 + i)) for i in range(2))
    assert events == expected, ("cold snoop unique responses", events, expected)
    assert rows and rows[0][0] == 1050, "missing settled credit window"
    pool, inflight, queued, delayed_credit = 0, 4, 0, 0
    simultaneous = []
    for tick, (edge, pins) in enumerate(rows, start=1050):
        flit = int(tick in (1062, 1062 + gap))
        accept = int(flit and inflight > 0)
        replenish = int(pool > queued)
        valid = int(queued > 0)
        assert edge == tick and pins == (
            pool, inflight, queued, flit, accept, replenish, delayed_credit, valid, 1, 2,
        ), ("snoop credit ledger", edge, pins, pool, inflight, queued, delayed_credit)
        if accept and replenish:
            simultaneous.append(tick)
        pool += accept - replenish
        inflight += replenish - accept
        queued += accept - valid
        delayed_credit = replenish
    assert simultaneous == ([1064] if gap == 2 else []), ("credit and acceptance overlap", simultaneous)
    assert (pool, inflight, queued, delayed_credit) == (0, 4, 0, 0), "unretired SNP credit obligation"


def _clean_snoop_probe_accepts(samples, opcodes, pa, *, internal):
    pending = None
    accepted = []
    for edge, ready, fields in samples:
        assert len(accepted) < len(opcodes), ("extra clean snoop Probe", edge, fields)
        cap = 0 if opcodes[len(accepted)] == 8 else 2
        expected = (6, cap, pa) if internal else (cap, pa, 0)
        assert fields == expected, ("clean snoop Probe permission", edge, fields, expected)
        if pending is not None:
            assert edge == pending + 1, ("clean snoop Probe interrupted", edge, pending)
        pending = None if ready else edge
        if ready:
            accepted.append(edge)
    assert pending is None and len(accepted) == len(opcodes), ("clean snoop Probe completion", accepted)
    return accepted


def check_clean_snoop_chain(tl, events, b_inner, b_outer, c_inner, c_outer, *, chain, dirty):
    """Verify controlled 08→09 and direct 09 histories, including the final miss."""
    from collections import deque

    pa = 0x80200100
    opcodes = (8, 9) if chain else (9,)
    inside = _clean_snoop_probe_accepts(b_inner, opcodes, pa, internal=True)
    outside = _clean_snoop_probe_accepts(b_outer, opcodes, pa, internal=False)
    inner_returns, outer_returns = deque(c_inner), deque(c_outer)
    chi, tl = deque(events), deque(tl)
    acq, lane, _, fields = next_chi_event(tl, "a")
    assert lane == 0 and fields[:5] == (6, 1, 6, 0, pa), ("clean snoop NtoT", fields)
    read, _, req = next_chi_event(chi, "tx_req")
    txn = _check_cache_req(req, 7, pa)
    comp_ack = _coherence_fill(chi, txn, (0, 0))
    assert acq < read < comp_ack, ("clean snoop initial read", acq, read, comp_ack)
    first, lane, _, first_grant = next_chi_event(tl, "d")
    second, second_lane, _, second_grant = next_chi_event(tl, "d")
    sink = first_grant[4]
    expected_grant = (5, 0, 6, 0, sink, 0, 0, 0)
    assert (lane, first_grant, second_lane, second_grant) == (0, expected_grant, 0, expected_grant), (
        "clean snoop GrantData toT", first_grant, second_grant,
    )
    grant_ack, lane, _, actual_ack = next_chi_event(tl, "e")
    assert (lane, actual_ack) == (0, (sink,)) and comp_ack < first < second < grant_ack, (
        "clean snoop GrantAck completion", actual_ack, grant_ack,
    )

    prior = grant_ack
    for index, op in enumerate(opcodes):
        snp, _, word = next_chi_event(chi, "rx_snp")
        txn = 0x633 + index
        assert word == _coherence_snp(pa, txn, op) and prior < snp < inside[index] <= outside[index], (
            "clean snoop request identity/order", snp, hex(word),
        )
        transfers_dirty = dirty and index == 0
        data = (1, 0) if transfers_dirty else (0,)
        param = 3 if op == 8 else 1
        prior = outside[index]
        last_inner = inside[index]
        for beat in data:
            assert inner_returns and outer_returns, ("missing clean snoop ProbeAck", op)
            outer_edge, outer_ready, outer = outer_returns.popleft()
            inner_edge, inner_ready, inner = inner_returns.popleft()
            identity = (5 if transfers_dirty else 4, param, 6, 17, pa, 0)
            inner_identity = (*identity[:3], 81, *identity[4:])
            assert outer_ready and inner_ready and outer == (*identity, beat) and inner == inner_identity, (
                "clean snoop ProbeAck identity/data", op, outer, inner,
            )
            assert prior < outer_edge <= inner_edge and last_inner < inner_edge, (
                "clean snoop ProbeAck ordering", prior, outer_edge, last_inner, inner_edge,
            )
            assert next_chi_event(tl, "c") == (outer_edge, 0, "c", outer), (
                "clean snoop public C handshake", outer_edge, outer,
            )
            prior, last_inner = outer_edge, inner_edge
        response = 2 if op == 8 else 0
        prior = last_inner
        # B/C completes this MSHR ProbeAck route. Its DBID is the accepted SNP TxnID.
        if transfers_dirty:
            for beat, payload in enumerate(data):
                edge, _, dat = next_chi_event(chi, "tx_dat")
                _check_snoop_data(dat, txn, response | 4, beat, payload, dbid=txn)
                assert prior < edge, ("clean snoop DAT order", prior, edge)
                prior = edge
        else:
            edge, _, rsp = next_chi_event(chi, "tx_rsp")
            assert prior < edge and rsp == _coherence_snoop_rsp(txn, response, dbid=txn), (
                "clean snoop RSP identity/state", edge, hex(rsp),
            )
            prior = edge

    get = _chi_icache_get(tl, pa)
    read, _, req = next_chi_event(chi, "tx_req")
    txn = _check_chi_read_req(req, pa)
    payload = (int(dirty), 0)
    comp_ack = _coherence_fill(chi, txn, payload)
    completed = _chi_icache_data(tl, payload)
    assert prior < get < read < comp_ack < completed, ("clean snoop invalidated-line readback", completed)
    assert not (chi or tl or inner_returns or outer_returns), ("unretired clean snoop obligations", list(chi), list(tl))


def check_clean_snoop_txdat_credits(events, *, dirty, replenish):
    grants = sum(grant for edge, _, grant in events if edge < 1050)
    assert grants == 4, ("TXDAT initial credit budget", grants)
    available = 0
    taken, returned = [], []
    for edge, consume, grant in events:
        assert not consume or available > 0, ("TXDAT consume without prior credit", edge, available)
        available += grant - consume
        assert 0 <= available <= 4, ("TXDAT bounded credit", edge, available)
        if consume:
            taken.append(edge)
        if grant and edge >= 1050:
            returned.append(edge)
    expected_taken = [1131, 1132] if dirty else []
    assert taken == expected_taken, ("TXDAT actual consumption", taken)
    assert returned == ([edge + 1 for edge in taken] if replenish else []), ("TXDAT replenishment timing", returned)
    expected_balance = 2 if dirty and not replenish else 4
    assert available == expected_balance, ("TXDAT fixed peer credit balance", available, expected_balance)
    return available


def check_cdp_decrement_tilelink(events, plans, release_source):
    """Check the four lane-1 hits on the prefetched neighbor of each evicted line."""
    from collections import deque

    tl = deque(event for event in events if event[1] == 1)
    groups = []
    previous = -1
    for _, _, pointer, target, _ in plans:
        pa, va = target + 64, pointer + 64
        accesses = []
        for _ in range(4):
            a_edge, lane, _, fields = next_chi_event(tl, "a")
            CdpVpnReplayLedger.check_acquire(a_edge, pa, va, lane, fields)
            d_low, _, _, low = next_chi_event(tl, "d")
            d_high, _, _, high = next_chi_event(tl, "d")
            grant = low[4], low[1]
            assert grant[1] in (0, 1), ("neighbor GrantData permission", low)
            _check_cache_grant(low, grant, 0)
            _check_cache_grant(high, grant, 0)
            ack, _, _, sink = next_chi_event(tl, "e")
            assert sink == (grant[0],), ("neighbor GrantAck sink", sink)
            release, _, _, c = next_chi_event(tl, "c")
            shrink = 1 if grant[1] == 0 else 2
            assert c == (6, shrink, 6, release_source, pa, 0, 0), ("neighbor Release", c)
            done, _, _, d = next_chi_event(tl, "d")
            _check_cache_ack(d, 6)
            assert previous < a_edge < d_low < d_high < ack < release < done, ("neighbor per-UID order", pa)
            accesses.append((a_edge, done))
            previous = done
        groups.append(accesses)
    assert not tl, ("unsolicited neighbor transaction", list(tl))
    return groups


def check_cdp_decrement_filter(monitor, plans, accesses, completions, *, writes=None):
    """Check all accepted fixed-set writes against a 64-slot saturating model."""
    writes = monitor.writes if writes is None else writes
    history = [entry for entry in monitor.trigger_history if entry[1] or entry[2]]
    assert len(writes) == 320 and len(history) == 450 and len(monitor.victims) == 64, (
        "fixed-set FilterTable event counts", len(writes), len(history), len(monitor.victims),
    )
    warm = history[:130]
    assert all(entry[1:] == (0, 1, 0x80000000) for entry in warm), ("fixed-set preheat history", warm)
    assert monitor.queries == [(edge + 1, 0) for edge, *_ in history], ("fixed-set query order", monitor.queries)
    assert warm[-1][0] < history[130][0] and all(warm[-1][0] < write[0] for write in writes)
    assert [edge for edge, target in monitor.triggers] == [entry[0] for entry in history[130::5]]
    state = (0,) * 64
    scores = [2] * 64
    way = writes[0][1][2]
    assert 0 <= way < 4, ("first allocated way", way)
    for slot, (_, _, _, target, conflicts) in enumerate(plans):
        fill_done, eviction, demand, end = completions[slot]
        victim, bank, accessed, prefetched, source, retry = monitor.victims[slot]
        assert (bank, accessed, prefetched, source, retry) == (0, 0, 1, 9, 0), (
            "fixed-set unused CDP victim", slot, monitor.victims[slot],
        )
        evict_trigger, evict, hit, addr = history[130 + 5 * slot]
        assert (evict, hit, addr) == (1, 0, target) and target not in demand, (
            "fixed-set actual eviction trigger", slot, addr,
        )
        assert fill_done[target] < demand[conflicts[0]] < demand[conflicts[-1]] < victim < evict_trigger
        previous = eviction[-1][0]
        for step, score in enumerate((3, 2, 1, 0, 0)):
            write_edge, fields, task, before = writes[5 * slot + step]
            actual_index, tag, actual_way, *actual_scores = fields
            expected_task = (slot, int(slot > 0 or step > 0), int(step == 0))
            assert (actual_index, tag, actual_way, task) == (0, 129, way, expected_task), (
                "fixed-set slot/way identity", slot, step, fields[:3], task,
            )
            if step == 0:
                assert write_edge == evict_trigger + 3 < eviction[0][0]
            else:
                start, done = accesses[slot][step - 1]
                trigger, evict, hit, addr = history[130 + 5 * slot + step]
                assert (evict, hit, addr) == (0, 1, target + 64), ("neighbor actual hit trigger", slot, step)
                assert previous < start < trigger and write_edge == trigger + 3 < done <= end, (
                    "neighbor hit update order", slot, step, write_edge, start, done,
                )
                previous = done
            scores[slot] = score
            assert actual_scores == scores, ("fixed-set decrement slot values", slot, step, actual_scores, scores)
            assert before == state, ("fixed-set prior allocation state", slot, step, before, state)
            if slot == step == 0:
                encoded = (4 if way < 2 else 0) | (1 if way == 0 else 2 if way == 2 else 0)
                state = (encoded,) + state[1:]
            assert monitor.write_states[write_edge] == state, ("fixed-set allocation state", slot, step)
    assert monitor.state_snapshot() == state and not any(scores), "fixed-set final state"


def check_stash_first_request(events, states, *, offered):
    """Check a bounded single cold StashOnceShared, including completion.

    The controlled HN gives request-channel link credits only and no prior
    P-Credit. AllowRetry is adjudicated separately against CHI E.b 2.11.
    """
    if not offered:
        assert not events and all(not any(row) for row in states.values()), "idle stash traffic"
        return None

    assert len(events) == 2, ("stash exactly one request and completion", events)
    (req_edge, req_channel, req), (rsp_edge, rsp_channel, rsp) = events
    # In the fixed PMEM SAM domain the 64-byte StashOnceShared has no
    # explicit stash target or data/CompAck obligation and uses local slot 0.
    expected_req = (0x100 << 26) | (0x22 << 62) | (6 << 69) | (0x80200000 << 72) | (29 << 129)
    retry = (req >> 122) & 1
    assert (req_edge, req_channel, req & ~(1 << 122)) == (1064, "tx_req", expected_req), (
        "stash first request identity and non-retry fields", req_edge, hex(req),
    )
    expected_comp = (2 << 15) | (0x100 << 26) | (4 << 38)
    assert (rsp_edge, rsp_channel, rsp) == (1074, "rx_rsp", expected_comp), (
        "stash matching Comp", rsp_edge, hex(rsp),
    )
    assert states and min(states) == 1060
    assert all(not any(row[1:]) for row in states.values()), "unexpected other stash allocation"
    assert states[1062][0] == 0 and states[1063][0] == 1, "stash allocation and send"
    assert states[1064][0] == 2 and states[1074][0] == 2, "stash waits for matching Comp"
    assert states[1076][0] == 0 and all(not any(row) for edge, row in states.items() if edge >= 1076), (
        "stash completion and retirement", states[1076],
    )
    return retry


def check_first_request_retry(retry):
    """E.b initial non-PrefetchTgt request with no preallocated P-Credit."""
    assert retry == 1, ("CHI E.b 2.11 first request AllowRetry", retry, 1)


def mshr_capacity_schedule(count):
    """Generations of the fixed first-line and distinct-set cold requests."""
    assert count in (14, 15)
    return [(0, 0, 1063, 1074)] + [
        (index, index + 1, 1113 + 3 * index, 1232 + 8 * index)
        for index in range(count)
    ]


def check_mshr_capacity_state(rows, count):
    """Predict live requests from accepted history and the independent peer schedule.

    MSHRCtl.scala:109-113 reserves one position for B and includes both
    pipeline valid positions in the capacity calculation.
    """
    assert tuple(rows) == tuple(range(1060, 1552)), "missing capacity snapshots"
    schedule = mshr_capacity_schedule(count)
    for edge, (admissions, slots, allocation, pipeline, blocked) in rows.items():
        expected_admissions = {}
        expected_slots = {}
        expected_alloc = None
        pipe2 = pipe3 = False
        for slot, set_id, accept, fill in schedule:
            if edge == accept:
                expected_admissions["A"] = (set_id, 8200, 6, 64 + slot)
            if edge == accept + 2:
                expected_alloc = (set_id, 8200, 6, 64 + slot, 1, 0, 0)
            pipe2 |= edge in (accept + 1, fill + 5)
            pipe3 |= edge in (accept + 2, fill + 6)
            if accept + 3 <= edge <= fill + 7:
                expected_slots[slot] = (
                    1, set_id, 8200, edge - accept - 2, int(edge == fill + 7),
                    0, int(edge >= fill + 2), int(edge >= fill + 3),
                )
        if edge == 1184:
            expected_admissions["B"] = (0, 8200, 7, 0x633)
        if edge == 1186:
            expected_alloc = (0, 8200, 0, 0, 2, 7, 0x633)
        pipe2 |= edge in (1185, 1205)
        pipe3 |= edge == 1186
        if 1187 <= edge <= 1204:
            expected_slots[count] = (2, 0, 8200, edge - 1186, int(edge == 1204), 1, 1, 1)
        assert admissions == expected_admissions, ("MSHR admission identity", edge, admissions, expected_admissions)
        assert slots == expected_slots, ("MSHR live identity/retirement", edge, slots, expected_slots)
        assert allocation == expected_alloc, ("MSHR allocation identity", edge, allocation, expected_alloc)
        assert pipeline == (pipe2, pipe3), ("MSHR pipeline obligations", edge, pipeline, (pipe2, pipe3))
        # Independent threshold: capacity is sixteen including in-flight
        # pipeline reservations; A must leave one for a possible B.
        load = len(expected_slots) + pipe2 + pipe3
        assert blocked == (load >= 15, load >= 16), ("MSHR A/B capacity", edge, load, blocked)


def check_mshr_capacity_traffic(monitor, count):
    """Check all public TL obligations and CHI identities against the fixed peer."""
    pa_base = 0x80200000
    expected_chi, expected_tl = [], []
    for slot, set_id, accept, fill in mshr_capacity_schedule(count):
        pa = pa_base + 256 * set_id
        expected_tl.append((accept - 1, 0, "a", (6, 1, 6, slot, pa, 0, pa >> 6, 3, 1)))
        for delta in (8, 9):
            expected_tl.append((fill + delta, 0, "d", (5, 0, 6, slot, 768, 0, 0, 0)))
        expected_tl.append((fill + 10, 0, "e", (768,)))
        req = ((1 << 143) | (29 << 129) | (1 << 122) | (pa << 72) |
               (6 << 69) | (7 << 62) | (slot << 26) | 14)
        expected_chi.append((accept + 5, "tx_req", req))
        for beat in range(2):
            # CompData UC, independent zero data with byte-enable and odd parity.
            data = ((2 << 15) | (slot << 26) | (2 << 38) | (4 << 49) |
                    (2 << 55) | (slot << 65) | (2 * beat << 79) |
                    (0xffffffff << 98) | (0xffffffff << 386))
            expected_chi.append((fill + beat, "rx_dat", data))
        expected_chi.append((fill + 4, "tx_rsp", (2 << 4) | (2 << 38) | (slot << 26)))
    expected_tl.append((1201, 0, "c", (4, 1, 6, 17, pa_base, 0, 0)))
    snp = (2 << 4) | (0x633 << 15) | (7 << 50) | ((pa_base >> 3) << 55) | (1 << 101)
    expected_chi.append((1182, "rx_snp", snp))
    expected_chi.append((1208, "tx_rsp", (2 << 4) | (0x633 << 26) | (1 << 38) | (0x633 << 54)))
    assert sorted(monitor.chi) == sorted(expected_chi), ("MSHR CHI identity/data/completion", monitor.chi, expected_chi)
    assert sorted(monitor.tl) == sorted(expected_tl), ("MSHR TL identity/data/completion", monitor.tl, expected_tl)
    assert monitor.b_inner == [(1188, 1, (6, 2, pa_base))], ("MSHR inner ProbeBlock", monitor.b_inner)
    assert monitor.b_outer == [(1189, 1, (2, pa_base, 0))], ("MSHR outer ProbeBlock", monitor.b_outer)
    assert monitor.c_outer == [(1201, 1, (4, 1, 6, 17, pa_base, 0, 0))], ("MSHR outer ProbeAck", monitor.c_outer)
    assert monitor.c_inner == [(1202, 1, (4, 1, 6, 81, pa_base, 0))], ("MSHR inner ProbeAck", monitor.c_inner)


def _mmio_parity_data(data):
    parity = sum((1 ^ (byte.bit_count() & 1)) << index
                 for index, byte in enumerate(data.to_bytes(32, "little")))
    return (data << 130) | (parity << 386)


def check_ordered_mmio(monitor, mode, *, chi=None, occupancy=None):
    """Check two 8-byte accesses on the admitted ordered MMIO route."""
    addresses = (0x80200000, 0x80200028)
    write = mode == "store"
    requests = {"outer": [], "local": []}
    responses = {"outer": [], "local": []}
    expected_chi = []
    states = {edge: (1, 1, 0, ()) for edge in range(1060, 1222)}
    for source, pa in enumerate(addresses):
        outer = 1062 + 60 * source
        local = outer + 3
        request = local + 2
        word = (0x8877665544332211 ^ source) if write else 0
        a = dict(opcode=1 if write else 4, size=3, source=source, address=pa, mask=255,
                 data=word, param=0, corrupt=0, user_memBackType_MM=1, user_memPageType_NC=1)
        requests["outer"].append((outer, True, a))
        requests["local"].append((local, True, a))
        expected_chi.append((
            request, "tx_req", 14 | (0x800 << 26) | ((28 if write else 4) << 62) |
            (3 << 69) | (pa << 72) | (1 << 122) | (2 << 123) | (1 << 129),
        ))
        lane = pa % 32
        chunk_id = (pa >> 4) & 3
        d = dict(opcode=int(not write), size=3, source=source, param=0, sink=0, denied=0, corrupt=0)
        local_d = local + (13 if write else 14)
        first_visible = local_d + 3
        consumed = 1107 if source == 0 and mode == "hold" else first_visible
        if write:
            dbid = 5 + source
            expected_chi.append((request + 8, "rx_rsp", (2 << 15) | (0x800 << 26) | (5 << 38) | (dbid << 54)))
            data = (2 << 4) | (dbid << 26) | (3 << 49) | (chunk_id << 77) | (chunk_id << 79)
            data |= (255 << lane) << 98
            expected_chi.append((request + 11, "tx_dat", data | _mmio_parity_data(word << (8 * lane))))
            receipt = local + 11
        else:
            receipt = local + (22 if mode == "late" else 9)
            expected_chi.append((receipt - 1, "rx_rsp", (2 << 15) | (0x800 << 26) | (8 << 38)))
            line = pa - lane
            payload = int.from_bytes(bytes((19 * addr + 37) % 256 for addr in range(line, line + 32)), "little")
            data = ((2 << 15) | (0x800 << 26) | (2 << 38) | (4 << 49) | (2 << 55) |
                    (chunk_id << 77) | (chunk_id << 79) | (0xffffffff << 98))
            expected_chi.append((request + 10, "rx_dat", data | _mmio_parity_data(payload)))
            d["data"] = (payload >> (8 * lane)) & ((1 << 64) - 1)
        responses["local"].append((local_d, True, d))
        responses["outer"].extend((edge, edge == consumed, d) for edge in range(first_visible, consumed + 1))
        states[local] = (1, 1, 0, (0,))
        for edge in range(local + 1, max(receipt, local_d) + 1):
            waiting = not write and edge <= receipt
            states[edge] = (0, int(not waiting), int(waiting and edge >= local + 2), ())

    observed_chi = monitor.chi if chi is None else chi
    assert sorted(observed_chi) == sorted(expected_chi), ("ordered MMIO CHI flits", observed_chi, expected_chi)
    assert monitor.requests == requests, ("ordered MMIO accepted A identity", monitor.requests, requests)
    for side in responses:
        # AccessAck does not have a meaningful data field.
        observed = [(edge, ready, {key: value for key, value in fields.items()
                                  if key != "data" or fields["opcode"] == 1})
                    for edge, ready, fields in monitor.responses[side][1]]
        assert observed == responses[side], ("ordered MMIO D completion/hold", side, observed, responses[side])
    observed_states = monitor.occupancy if occupancy is None else occupancy
    for edge, expected in states.items():
        assert observed_states[edge] == expected, ("ordered MMIO entry lease", edge, observed_states[edge], expected)
    assert not monitor.external_accesses and not monitor.routes and not monitor.tl, "MMIO selected wrong route"


def check_ordered_mmio_overlap(monitor, *, chi=None):
    """Check serial TileLink ownership and distinct bridge and wire lifetimes."""
    addresses = (0x80200000, 0x80200028)
    events = monitor.chi if chi is None else chi

    def handshakes(samples):
        return [(edge, fields) for edge, ready, fields in samples if ready]

    outer_a = handshakes(monitor.requests["outer"])
    local_a = handshakes(monitor.requests["local"])
    outer_d = handshakes(monitor.responses["outer"][1])
    local_d = handshakes(monitor.responses["local"][1])
    req = [(edge, word) for edge, channel, word in events if channel == "tx_req"]
    dat = [(edge, word) for edge, channel, word in events if channel == "rx_dat"]
    rsp = [(edge, word) for edge, channel, word in events if channel == "rx_rsp"]
    assert len(events) == 6 and len(req) == len(dat) == len(rsp) == 2, (
        "MMIO overlap CHI obligations", events,
    )
    assert all(len(channel) == 2 for channel in (outer_a, local_a, outer_d, local_d)), (
        "MMIO overlap TL obligations", outer_a, local_a, outer_d, local_d,
    )

    assert local_a[1][0] < rsp[0][0] < req[1][0], (
        "MMIO overlap request before old receipt", local_a[1][0], rsp[0][0], req[1][0],
    )
    assert outer_d[0][0] < outer_a[1][0] and outer_a[1][0] >= 1122, (
        "MMIO overlap reuse before first D", outer_d, outer_a,
    )
    slots = [(edge, selected) for edge, (*_, selected) in monitor.occupancy.items() if selected]
    assert slots == [(local_a[0][0], (0,)), (local_a[1][0], (1,))], (
        "MMIO overlap bridge acceptance and slot", slots, local_a,
    )

    leases = monitor.leases
    assert tuple(leases) == tuple(range(1060, 1222)), "MMIO overlap missing snapshots"
    local_sends = [(edge, sends) for edge, row in leases.items() if (sends := row[3])]
    local_receipts = [(edge, receipts) for edge, row in leases.items() if (receipts := row[4])]
    local_data = [(edge, data) for edge, row in leases.items() if (data := row[5])]
    assert [items for _, items in local_sends] == [((0, 0),), ((1, 1),)], (
        "MMIO overlap local REQ identities", local_sends,
    )
    assert [items for _, items in local_receipts] == [((0, 8),), ((1, 8),)], (
        "MMIO overlap local ReadReceipt identities", local_receipts,
    )
    assert [items for _, items in local_data] == [(0,), (1,)], (
        "MMIO overlap local CompData identities", local_data,
    )
    # Lease follows actual local receipt delivery. The second entry already has
    # an offer but cannot hand it over during the first receipt's wait window.
    first_receipt_end = local_receipts[0][0]
    assert all(0 in leases[edge][0] and leases[edge][1] == (0,)
               for edge in range(outer_d[0][0], first_receipt_end + 1)), (
        "MMIO overlap old lease through receipt", outer_d[0][0], first_receipt_end,
    )
    waiting = range(local_a[1][0] + 1, first_receipt_end + 1)
    assert len(waiting) >= 2 and all(leases[edge][:4] == ((0, 1), (0,), (1,), ())
                                     for edge in waiting), (
        "MMIO overlap held offer with both entries busy", tuple(waiting),
    )
    assert first_receipt_end < local_sends[1][0], (
        "MMIO overlap local send before old receipt", first_receipt_end, local_sends,
    )

    for slot, address in enumerate(addresses):
        a = dict(opcode=4, size=3, source=0, address=address, mask=255, data=0,
                 param=0, corrupt=0, user_memBackType_MM=1, user_memPageType_NC=1)
        assert outer_a[slot][1] == local_a[slot][1] == a, (
            "MMIO overlap A fields/projection", slot, outer_a[slot], local_a[slot],
        )
        assert outer_a[slot][0] < local_a[slot][0] < local_sends[slot][0] < req[slot][0], (
            "MMIO overlap REQ milestones", slot, outer_a, local_a, local_sends, req,
        )
        txn_id = 0x800 | slot
        expected_req = (14 | (txn_id << 26) | (4 << 62) | (3 << 69) | (address << 72)
                        | (1 << 122) | (2 << 123) | (1 << 129))
        assert req[slot][1] == expected_req, (
            "MMIO overlap wire REQ identity", slot, hex(req[slot][1]), hex(expected_req),
        )
        expected_rsp = (2 << 15) | (txn_id << 26) | (8 << 38)
        due = local_a[1][0] + 4 if slot == 0 else req[slot][0] + 19
        assert rsp[slot] == (due, expected_rsp) and due < local_receipts[slot][0], (
            "MMIO overlap wire ReadReceipt", slot, rsp[slot], local_receipts[slot],
        )
        base = address & ~31
        payload = int.from_bytes(bytes((19 * byte + 37) % 256 for byte in range(base, base + 32)), "little")
        chunk = (address >> 4) & 3
        expected_dat = ((2 << 15) | (txn_id << 26) | (2 << 38) | (4 << 49) | (2 << 55)
                        | (chunk << 77) | (chunk << 79) | (0xffffffff << 98)
                        | _mmio_parity_data(payload))
        assert dat[slot] == (req[slot][0] + 10, expected_dat), (
            "MMIO overlap wire CompData", slot, dat[slot],
        )
        assert dat[slot][0] < local_data[slot][0] < local_d[slot][0] < outer_d[slot][0] < due, (
            "MMIO overlap D milestones", slot, dat, local_data, local_d, outer_d, due,
        )
        data = int.from_bytes(bytes((19 * byte + 37) % 256 for byte in range(address, address + 8)), "little")
        expected_d = dict(opcode=1, size=3, source=0, data=data, param=0, sink=0, denied=0, corrupt=0)
        assert local_d[slot][1] == outer_d[slot][1] == expected_d, (
            "MMIO overlap D source/data", slot, local_d[slot], outer_d[slot], expected_d,
        )
    last_receipt = local_receipts[-1][0]
    assert max(leases) - last_receipt >= 8 and all(
        not any(row) for edge, row in leases.items() if edge > last_receipt
    ), ("MMIO overlap entries did not settle", last_receipt)
    assert not monitor.external_accesses and not monitor.routes and not monitor.tl, "MMIO selected wrong route"
    return {
        "outer_a": [edge for edge, _ in outer_a], "local_a": [edge for edge, _ in local_a],
        "wire_req": [edge for edge, _ in req], "wire_dat": [edge for edge, _ in dat],
        "local_d": [edge for edge, _ in local_d], "outer_d": [edge for edge, _ in outer_d],
        "wire_receipt": [edge for edge, _ in rsp], "local_receipt": [edge for edge, _ in local_receipts],
    }


def check_replacement_snoop_window(rows, variant):
    """Distinguish the victim's previous-cycle replacement guard from CMO."""
    assert tuple(rows) == tuple(range(1327, 1337)), "replacement observation window incomplete"
    same = variant != "other"
    address = 0x80200000 if same else 0x80200100
    received = 1330 if variant == "later" else 1328
    delivered = 1333 if same else 1329
    stalled = {"edge": (1330, 1331, 1332), "later": (1331, 1332), "other": ()}[variant]
    actual_stalled = tuple(edge for edge, (rx, _) in rows.items()
                           if rx["io_task_valid"] and not rx["io_task_ready"])
    assert actual_stalled == stalled, ("replacement snoop backpressure", actual_stalled, stalled)
    intake, = [edge for edge, (rx, _) in rows.items() if rx["io_rxsnp_valid"] and rx["io_rxsnp_ready"]]
    assert intake == received, ("replacement snoop receive edge", intake, received)
    rx, _ = rows[intake]
    assert (rx["io_rxsnp_bits_txnID"], rx["io_rxsnp_bits_addr"]) == (0x633, address >> 3)
    delivery, = [edge for edge, (rx, _) in rows.items() if rx["io_task_valid"] and rx["io_task_ready"]]
    assert delivery == delivered, ("replacement snoop delivery edge", delivery, delivered)
    rx, _ = rows[delivery]
    assert rx["io_task_bits_snpHitRelease"] == same, "replacement victim address match"
    if same:
        fields = ("Idx", "ToInval", "ToClean", "WithData")
        assert tuple(rx[f"io_task_bits_snpHitRelease{key}"] for key in fields) == (0, 1, 0, 1), (
            "replacement nested victim direction", delivery,
        )
    for edge in range(1328, 1337):
        previous = rows[edge - 1][1]["io_msInfo_0_bits_w_replResp"]
        assert rows[edge][0]["replaceBlockSnpMask_REG"] == previous, ("replacement previous guard", edge)
    gate, slot = rows[1329]
    assert slot["io_msInfo_0_valid"]
    keys = ("set", "reqTag", "metaTag", "meta_state", "dirHit", "s_cmoresp",
            "w_replResp", "w_rprobeacklast", "w_releaseack", "willFree")
    assert tuple(slot[f"io_msInfo_0_bits_{key}"] for key in keys) == (0, 8208, 8200, 3, 0, 1, 1, 1, 0, 0), (
        "replacement live victim identity", slot,
    )
    if variant == "edge":
        assert (gate["replaceBlockSnpMask_REG"], gate["queue.io_deq_valid"],
                gate["io_task_valid"], gate["io_task_ready"]) == (0, 1, 0, 1), (
            "replacement mask before valid wait", gate,
        )
    assert rows[1335][1]["io_nestedwb_b_inv_dirty"] == same, "replacement dirty transfer"
    assert rows[1336][1]["io_msInfo_0_bits_meta_state"] == (0 if same else 3), "replacement victim metadata"


def check_replacement_traffic(monitor, variant, *, chi=None):
    """Check the filled/dirty histories and independent victim data ownership."""
    base = 0x80200000
    same = variant != "other"
    expected_chi, expected_tl = [], []
    for index in range(9):
        pa = base + index * 0x40000
        edge = 1062 + 31 * index
        expected_tl.extend((
            (edge, 0, "a", (6, 1, 6, 0, pa, 0, pa >> 6, 3, 1)),
            (edge + 20, 0, "d", (5, 0, 6, 0, 768, 0, 0, 0)),
            (edge + 21, 0, "d", (5, 0, 6, 0, 768, 0, 0, 0)),
            (edge + 22, 0, "e", (768,)),
            (edge + 23, 0, "c", (7, 1, 6, 17, pa, 0, index + 1)),
            (edge + 24, 0, "c", (7, 1, 6, 17, pa, 0, 0)),
            (edge + 30, 0, "d", (6, 0, 6, 17, 0, 0)),
        ))
        expected_chi.append((edge + 6, "tx_req", (1 << 143) | (29 << 129) |
                             (1 << 122) | (pa << 72) | (6 << 69) | (7 << 62) | 14))
        for beat in range(2):
            data = (2 << 15) | (2 << 38) | (4 << 49) | (2 << 55)
            expected_chi.append((edge + 12 + beat, "rx_dat", data | _coherence_data_fields(0, 0xffffffff, beat)))
        expected_chi.append((edge + 16, "tx_rsp", (2 << 4) | (2 << 38)))
    address = base if same else base + 0x100
    expected_chi.extend((
        (1329 if variant == "later" else 1327, "rx_snp", _coherence_snp(address, 0x633, 7)),
        (1334, "tx_req", (29 << 129) | (1 << 122) | (base << 72) | (6 << 69) | (27 << 62) | 14),
        (1382, "rx_rsp", (2 << 15) | (5 << 38) | (5 << 54)),
    ))
    if same:
        for beat, payload in enumerate((1, 0)):
            header = (2 << 4) | (0x633 << 26) | (1 << 49) | (4 << 55)
            expected_chi.append((1338 + beat, "tx_dat", header | _coherence_data_fields(payload, 0xffffffff, beat)))
    else:
        expected_chi.append((1333, "tx_rsp", _coherence_snoop_rsp(0x633)))
    for beat in range(2):
        header = (2 << 4) | (5 << 26) | (2 << 49) | ((0 if same else 6) << 55)
        data = _coherence_data_fields(int(not same and beat == 0), 0 if same else 0xffffffff, beat)
        expected_chi.append((1389 + beat, "tx_dat", header | data))
    observed_chi = monitor.chi if chi is None else chi
    assert sorted(observed_chi) == sorted(expected_chi), (
        "replacement CHI data and identity", observed_chi, expected_chi,
    )
    # ReleaseAck has neither grant sink nor meaningful data.
    observed_tl = [(edge, lane, channel,
                    (*fields[:4], *fields[5:7]) if channel == "d" and fields[0] == 6 else fields)
                   for edge, lane, channel, fields in monitor.tl]
    assert sorted(observed_tl) == sorted(expected_tl), ("replacement TL completion", observed_tl, expected_tl)
