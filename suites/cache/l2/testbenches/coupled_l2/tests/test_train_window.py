"""Replay three parent-derived training histories against a controlled CHI/TLB peer."""

from ucv.runtime import historical_path

import csv
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import pytest

from ..env.rr_monitor import LINE_BYTES, VA_BIAS, RRWrites


WORKSPACE = historical_path("l2", "coupled_l2")
EVIDENCE = WORKSPACE / "operator_inputs" / "train-window-20261216"
PORTS = WORKSPACE / "operator_inputs" / "rtl2spec" / "evidence" / "ports.csv"
INDEX_SHA = "9b74df16463cfb6c42c5febea41721ae18bb0734ce2e04695a9f672968096bca"
CHI = "io_lcreditCHI_"
TLB = "io_l2_tlb_req_"
DEMAND_BASE = 0x81000000
DEMAND_COUNT = 2209
PAGE_BYTES = 4096
REMAP_OFFSET = 0x400000
TRAIN_SHIFT = 0xD00000
PEER_MEMORY = range(0x80000000, 0x82000000)


def _bound_bytes(path, digest):
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == digest, f"source changed: {path}"
    return data


def _vector(variant):
    index = json.loads(_bound_bytes(EVIDENCE / "index.json", INDEX_SHA))
    case = index["cases"][variant]
    _bound_bytes(EVIDENCE / f"parent-{variant}" / "parent.fst", case["fst"])
    rows = csv.DictReader(_bound_bytes(PORTS, index["ports"]).decode().splitlines())
    widths = {
        row["name"]: int(row["width"])
        for row in rows
        if row["direction"] == "input" and row["name"] != "clock"
    }
    vector = json.loads(_bound_bytes(EVIDENCE / f"{variant}.json", case["vector"]))
    edges = vector["edges"]
    changes = {int(edge): delta for edge, delta in vector["changes"].items()}
    assert edges == case["edges"] == 67709
    assert min(changes) == 0 and max(changes) < edges
    assert len(widths) == index["inputs"] == 150
    assert changes[0].keys() == widths.keys() and changes[0]["reset"] == 1
    for edge, delta in changes.items():
        for pin, value in delta.items():
            assert 0 <= value < 1 << widths[pin], (edge, pin, value)
    reset_events = [(edge, delta["reset"]) for edge, delta in changes.items() if "reset" in delta]
    assert [value for _, value in reset_events] == [1, 0], reset_events
    return case, edges, changes


def _relocate(changes, offset):
    """Keep the validated history and relocate only its demand and translation addresses."""
    demand_end = DEMAND_BASE + DEMAND_COUNT * LINE_BYTES
    va_start = (DEMAND_BASE + VA_BIAS) // LINE_BYTES
    page_start = (demand_end + PAGE_BYTES - 1) & -PAGE_BYTES

    # The initial projection has arbitrary payload on inactive channels.
    # Relocate only the experiment's address domain. Actual valid inputs
    # are checked on their handshakes after applying the projection.
    for delta in changes.values():
        for pin, value in delta.items():
            if pin.startswith("auto_in_") and pin.endswith(("_a_bits_address", "_c_bits_address")):
                if DEMAND_BASE <= value < demand_end:
                    delta[pin] = value + offset
            elif pin.startswith("auto_in_") and pin.endswith("_a_bits_user_vaddr"):
                if va_start <= value < va_start + DEMAND_COUNT:
                    delta[pin] = value + offset // LINE_BYTES
            elif pin == TLB + "resp_bits_paddr_0" and page_start <= value < page_start + PAGE_BYTES:
                delta[pin] = value + offset


def _bits(value, low, width):
    return (value >> low) & ((1 << width) - 1)


class _TrainPeer:
    """Single outstanding translation in a pre-recorded responder window."""

    def __init__(self, variant, demand_base):
        self.variant = variant
        self.base_page = (demand_base + DEMAND_COUNT * LINE_BYTES + PAGE_BYTES - 1) & -PAGE_BYTES
        self.page_offset = REMAP_OFFSET if variant == "remap" else 0
        self.request = None
        self.reply = None
        self.permission = None
        self.target = None

    def observe(self, get, edge):
        if get(TLB + "resp_valid"):
            # Next-edge response and the following PMP sample are properties of
            # this controlled driver, not requirements on the learning algorithm.
            assert self.request and self.reply is None, (edge, self.request)
            request_edge, va = self.request
            assert edge == request_edge + 1, (edge, self.request)
            pa = va - VA_BIAS + self.page_offset
            actual = get(TLB + "resp_bits_paddr_0")
            assert actual == pa, (edge, hex(va), hex(actual), hex(pa))
            for field in ("miss", "pbmt", "excp_0_gpf_ld", "excp_0_pf_ld", "excp_0_af_ld"):
                assert not get(TLB + "resp_bits_" + field), (edge, field)
            self.reply = edge, pa

        rejected = get(TLB + "pmp_resp_ld")
        assert not get(TLB + "pmp_resp_mmio"), edge
        if self.reply and edge == self.reply[0] + 1:
            assert rejected == (self.variant == "deny"), (edge, rejected)
            self.permission = edge, bool(rejected)
        else:
            assert not rejected, (edge, "PMP without paired translation")

        if get(TLB + "req_valid"):
            va = get(TLB + "req_bits_vaddr")
            assert get(TLB + "req_bits_isPrefetch"), (edge, hex(va))
            assert self.request is None, (edge, "captured responder has one slot", hex(va))
            # The peer's modified page defines the experiment's address scope.
            assert va & -PAGE_BYTES == self.base_page + VA_BIAS, (edge, hex(va))
            self.request = edge, va

    def check_target(self, event, expected_pa, permit):
        edge, address, _ = event
        assert permit, f"denied translation emitted {address:#x} at edge {edge}"
        assert address == expected_pa, (
            f"incorrect physical target {address:#x} != {expected_pa:#x} at edge {edge}"
        )

    def observe_read(self, event):
        edge, address, _ = event
        if address & -PAGE_BYTES not in (self.base_page, self.base_page + REMAP_OFFSET):
            return
        assert self.permission and edge > self.permission[0], (event, self.permission)
        assert self.target is None, (event, "duplicate translation target")
        self.check_target(event, self.reply[1], not self.permission[1])
        self.target = event

    def finish(self, record_property):
        assert self.request and self.reply and self.permission, "no paired translation opportunity"
        if self.variant == "deny":
            assert self.target is None
        else:
            assert self.target, "paired allowed translation did not produce a target"
            # Keep the live REQ event fixed and corrupt one expected condition.
            with pytest.raises(AssertionError, match="incorrect physical target"):
                self.check_target(self.target, self.reply[1] ^ REMAP_OFFSET, True)
            with pytest.raises(AssertionError, match="denied translation emitted"):
                self.check_target(self.target, self.reply[1], False)
        record_property("paired_translation", json.dumps({
            "request": self.request, "response": self.reply,
            "pmp": self.permission, "target": self.target,
        }))


@dataclass
class _Read:
    requester: int
    peer_dbid: int
    data_beats: int = 0


class _ReadLedger:
    """Track CHI CompData and CompAck, including reuse of public identifiers."""

    channels = ("tx_req", "rx_dat", "tx_rsp")

    def __init__(self, memory_window):
        self.memory_window = memory_window
        self.credits = dict.fromkeys(self.channels, 0)
        self.active = {}
        self.dbids = {}
        self.count = 0

    def observe(self, chi, edge):
        valid = {ch: chi(ch + "_flitv") for ch in self.channels}
        for ch in self.channels:
            if valid[ch]:
                assert self.credits[ch] > 0, (edge, ch, self.credits)
                self.credits[ch] -= 1
        for ch in self.channels:
            self.credits[ch] += chi(ch + "_lcrdv")
        assert not any(chi(ch + "_flitv") for ch in ("tx_dat", "rx_rsp", "rx_snp")), edge

        read = None
        if valid["tx_req"]:
            flit = chi("tx_req_flit")
            tid = _bits(flit, 26, 12)
            address = _bits(flit, 72, 48)
            assert _bits(flit, 62, 7) == 0x26 and _bits(flit, 69, 3) == 6, (edge, hex(flit))
            assert not address % LINE_BYTES and address in self.memory_window, (
                edge, hex(address)
            )
            self.count += 1
            dbid = self.count % 256  # Controlled parent's allocation, starting at request 1.
            assert tid not in self.active and dbid not in self.dbids, (edge, tid, dbid)
            self.active[tid] = _Read(_bits(flit, 15, 11), dbid)
            self.dbids[dbid] = tid
            read = edge, address, tid

        if valid["rx_dat"]:
            flit = chi("rx_dat_flit")
            tid = _bits(flit, 26, 12)
            assert tid in self.active, (edge, tid)
            txn = self.active[tid]
            assert txn.data_beats < 2, (edge, tid, txn)
            assert (_bits(flit, 4, 11), _bits(flit, 65, 12), _bits(flit, 79, 2)) == (
                txn.requester, txn.peer_dbid, 2 * txn.data_beats,
            ), (edge, tid, txn, hex(flit))
            assert (_bits(flit, 49, 4), _bits(flit, 53, 2), _bits(flit, 55, 3),
                    _bits(flit, 130, 256)) == (4, 0, 2, 0), (edge, hex(flit))
            txn.data_beats += 1

        if valid["tx_rsp"]:
            flit = chi("tx_rsp_flit")
            dbid = _bits(flit, 26, 12)
            assert (_bits(flit, 38, 5), _bits(flit, 4, 11)) == (2, 2), (edge, hex(flit))
            assert dbid in self.dbids, (edge, dbid)
            tid = self.dbids.pop(dbid)
            txn = self.active.pop(tid)
            assert txn.data_beats == 2 and _bits(flit, 15, 11) == txn.requester, (
                edge, dbid, txn, hex(flit)
            )

        return read


class _DemandStream:
    """Match consumed GrantData and ReleaseAck to the actual inner A/C/E."""

    def __init__(self, get, demand_base):
        self.get = get
        self.demand_base = demand_base
        self.lanes = tuple(f"auto_in_{lane}_" for lane in range(4))
        self.accepted = 0
        self.completed = 0
        self.waiting_for_read = None
        self.phase = "a"
        self.source = self.sink = self.cap = self.release_source = None

    def observe(self, edge):
        get = self.get
        address = self.demand_base + self.completed * LINE_BYTES
        lane = (address >> 6) & 3
        prefix = self.lanes[lane]
        for other in self.lanes:
            assert not get(other + "b_valid"), (edge, other)
            if other != prefix:
                assert not any(get(other + ch + "_valid") for ch in ("a", "c", "d", "e")), (
                    edge, "unexpected lane", other
                )

        def fields(channel, *names):
            return tuple(get(prefix + channel + "_bits_" + name) for name in names)

        phase = self.phase
        for channel, allowed in (("a", ("a",)), ("c", ("c",)), ("e", ("e",)),
                                 ("d", ("grant_first", "grant_last", "release_ack"))):
            if not get(prefix + channel + "_valid"):
                continue
            assert phase in allowed, (edge, channel, phase)
            if channel != "e" and not get(prefix + channel + "_ready"):
                continue
            if channel == "a":
                va = address + VA_BIAS
                assert self.accepted < DEMAND_COUNT and self.waiting_for_read is None, edge
                assert fields("a", "opcode", "param", "size", "address", "user_alias",
                              "user_vaddr", "user_reqSource", "user_needHint") == (
                    6, 0, 6, address, (va >> 12) & 3, va >> 6, 2, 1,
                ), (edge, hex(address))
                self.source, = fields("a", "source")
                self.waiting_for_read = address
                self.accepted += 1
                self.phase = "grant_first"
            elif channel == "e":
                assert fields("e", "sink") == (self.sink,), (edge, self.sink)
                self.phase = "c"
            elif channel == "c":
                assert fields("c", "opcode", "param", "size", "address", "corrupt") == (
                    6, 1 if self.cap == 0 else 2, 6, address, 0,
                ), (edge, hex(address))
                self.release_source, = fields("c", "source")
                self.phase = "release_ack"
            elif phase == "release_ack":
                assert fields("d", "opcode", "source", "denied", "corrupt") == (
                    6, self.release_source, 0, 0,
                ), (edge, self.release_source)
                self.completed += 1
                self.phase = "a"
            else:
                assert self.waiting_for_read is None, (edge, self.waiting_for_read)
                assert fields("d", "opcode", "source", "denied", "corrupt", "data") == (
                    5, self.source, 0, 0, 0,
                ), (edge, self.source)
                sink, cap = fields("d", "sink", "param")
                if phase == "grant_first":
                    assert cap in (0, 1), (edge, cap)
                    self.sink, self.cap = sink, cap
                    self.phase = "grant_last"
                else:
                    assert (sink, cap) == (self.sink, self.cap), (edge, sink, cap)
                    self.phase = "e"


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("variant", ("long", "deny", "remap"))
def test_train_window(coupled_l2_native_dut, record_property, variant):
    """Check independent address and completion obligations for the controlled window."""
    _check_window(coupled_l2_native_dut, record_property, variant)


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_train_window_relocated_rr_addresses(coupled_l2_native_dut, record_property):
    """Check different physical training address bits under the same peer contract."""
    _check_window(coupled_l2_native_dut, record_property, "long", offset=TRAIN_SHIFT)


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
def test_train_window_rr_address_bit25(coupled_l2_native_dut, record_property):
    """Replay the relocated RR control with physical address bit 25 set."""
    # Default.yml:1-7 admits both cacheable main-memory windows. Flipping
    # bit 25 keeps the control's lane, set, alias and page offset unchanged.
    _check_window(
        coupled_l2_native_dut, record_property, "long", offset=TRAIN_SHIFT + (1 << 25),
        memory_window=range(0x83D00000, 0x83D24000),
    )


def _check_window(dut, record_property, variant, *, offset=0, memory_window=PEER_MEMORY):
    case, edges, changes = _vector(variant)
    demand_base = DEMAND_BASE + offset
    rr = RRWrites(dut, demand_base) if offset else None
    if offset:
        # Default.yml:1-7 and the controlled memory peer both allow this
        # cacheable range. Alignment preserves the lane, set and page offset.
        assert offset % (1 << 16) == 0
        assert demand_base in memory_window
        translated_page = (demand_base + DEMAND_COUNT * LINE_BYTES + PAGE_BYTES - 1) & -PAGE_BYTES
        assert translated_page + PAGE_BYTES - 1 in memory_window
        _relocate(changes, offset)
        record_property("derived_physical_address_shift", hex(offset))
    ports = dut.GetXPort()
    pins = {name: ports.Get(name) for name in ports.GetKeys()}

    def get(name):
        return int(pins[name].value)

    def chi(name):
        return get(CHI + name)

    translation = _TrainPeer(variant, demand_base)
    ledger = _ReadLedger(memory_window)
    demand = _DemandStream(get, demand_base)
    other_read_addresses = []
    for edge in range(edges):
        for name, value in changes.get(edge, {}).items():
            pins[name].ImmSet(value)
        dut.RefreshComb()
        if not get("reset"):
            translation.observe(get, edge)
            demand.observe(edge)
            if rr:
                rr.observe(edge, demand)
            read = ledger.observe(chi, edge)
            if read:
                _, address, _ = read
                if demand_base <= address < demand_base + DEMAND_COUNT * LINE_BYTES:
                    assert address == demand.waiting_for_read, (read, demand.waiting_for_read)
                    demand.waiting_for_read = None
                else:
                    translation.observe_read(read)
                    other_read_addresses.append(address)
        dut.Step(1)

    assert dut.GetXClock().GetHalfTick() == 2 * edges
    assert demand.accepted == demand.completed == DEMAND_COUNT, (demand.accepted, demand.completed)
    assert demand.phase == "a" and demand.waiting_for_read is None
    assert not ledger.active and not ledger.dbids, (ledger.active, ledger.dbids)
    translation.finish(record_property)
    if rr:
        rr.finish(record_property)
    record_property("parent_vector_sha256", case["vector"])
    record_property("parent_source_sha256", case["fst"])
    record_property("demand_completed", demand.completed)
    record_property("chi_reads_completed", ledger.count)
    # Frozen-version observations, useful for diagnosis but outside the oracle.
    record_property("observed_other_read_addresses", json.dumps(other_read_addresses))
