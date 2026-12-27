"""Replay one witnessed parent CDP sequence at the public L2Top boundary."""

from suites.cache.l2 import ROOT as SUITE_ROOT
from ucv.runtime import historical_path

import hashlib
import json
from collections import Counter
from pathlib import Path

import pytest

from suites.cache.l2.testbenches.l2top.checker import CdpReadDataLedger, CdpTlbLedger

WORKSPACE = historical_path("l2", "l2top")
DATA = Path(__file__).with_name("data") / "cdp_cross_page"
PARENT = DATA
PEER = DATA
INPUT_SHA256 = "dd17592384f3f3bb38a8059e09510e73de63ab68fe9156d360ad93a20dad67a2"
EVENT_SHA256 = "d24fb1d6ecdc3340e19b148618eaac5310ca79c7c3bb6daeddce20dcde2b026f"
PEER_BINDING_SHA256 = "60a213f51738622312581c4e0da1d9907c06768756054cff24366c4d0a6dbea0"
PEER_TEMPLATE_SHA256 = "3ec700b763d349532b88488543c2915e4232cebb04e04a97f179b2a3172550fa"
POINTER = 0x8000004FC0
CACHE_LINE_BYTES = 64
PAGE_BYTES = 4096
COLD_LINE = 0x80000000


def _read_bound(path, expected_sha256):
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected_sha256, path.name
    return data


def _field(word, low, width):
    return (word >> low) & ((1 << width) - 1)


def _replace(word, low, width, value):
    mask = (1 << width) - 1
    assert 0 <= value <= mask
    return (word & ~(mask << low)) | (value << low)


def _peer_plan():
    lines = [POINTER + offset for offset in (0, CACHE_LINE_BYTES, 2 * CACHE_LINE_BYTES)]
    pages = sorted({line // PAGE_BYTES for line in lines})
    page_bases = {page: 0x80008000 + index * PAGE_BYTES for index, page in enumerate(pages)}

    def translate(line):
        return page_bases[line // PAGE_BYTES] + line % PAGE_BYTES

    translations = {line: translate(line) for line in lines}
    payload = sum(value << (64 * index) for index, value in enumerate((POINTER,)))
    payloads = {
        COLD_LINE: None,
        0x80020000: (payload, 0),
        **{address: (0, 0) for address in translations.values()},
    }
    template_lines = _read_bound(WORKSPACE / "operator_inputs/l2top-cdp-cross-20261215/peer-template.log", PEER_TEMPLATE_SHA256).decode().splitlines()
    templates = tuple(int(line.split()[-1], 16) for line in template_lines if line.startswith("RN DAT "))
    assert len(templates) == 2
    assert tuple(_field(word, 79, 2) for word in templates) == (0, 2)
    return translations, payloads, templates


def _peer_dat(template, request, payload):
    word = _replace(template, 4, 11, _field(request, 15, 11))
    word = _replace(word, 26, 12, _field(request, 26, 12))
    if payload is None:
        return word
    data = payload
    parity = sum((byte.bit_count() % 2 == 0) << index
                 for index, byte in enumerate(data.to_bytes(32, "little")))
    word = _replace(word, 130, 256, data)
    return _replace(word, 386, 32, parity)


@pytest.mark.scenario("PF-TLB-PMP")
def test_cdp_cross_page_outer(l2top_native_dut, record_property):
    """Check outer TL/CHI duties against frozen producer and peer contracts."""
    input_data = _read_bound(PARENT / "inputs.json", INPUT_SHA256)
    events = json.loads(_read_bound(PARENT / "events.json", EVENT_SHA256))
    peer_binding = json.loads(_read_bound(PEER / "binding.json", PEER_BINDING_SHA256))
    library = SUITE_ROOT / "dut/l2top/libUTL2TopDut.so"
    from suites.cache.l2.testbenches.l2top.env.k3_build import check_k3_library
    check_k3_library(library, events["build_sha256"])

    vector = json.loads(input_data)
    assert peer_binding["origin_sha256"] == vector["source"]
    changes = {int(edge): values for edge, values in vector["changes"].items()}
    translations, peer_payloads, templates = _peer_plan()
    assert vector["edges"] == 3418
    assert events["pointer"] == hex(POINTER) and events["train_count"] == 130
    ports = l2top_native_dut.GetXPort()
    all_ports = {name: ports.Get(name) for name in ports.GetKeys()}
    inputs = {name: pin for name, pin in all_ports.items()
              if name != "clock" and pin.IsInIO()}
    from ..env import current_inputs
    changes = current_inputs(changes, inputs)

    def get(name):
        return int(all_ports[name].value)

    lane = "auto_inner_l1_l2_fabric_in_0_"
    request_ledger = []
    release_ledger = []
    expected_d = []
    grant_sinks = []
    grant_data_beats = 0
    d_consumed = []
    tlb = CdpTlbLedger(translations, PAGE_BYTES)
    tx_requests = []
    chi_data = CdpReadDataLedger()
    compacks = []
    credits = {"req": 0, "rsp": 0, "dat": 0}
    dat_credits = 0
    rx_credit = 0

    def tl_fields(channel, names):
        return tuple(get(f"{lane}{channel}_bits_{name}") for name in names.split())

    for edge in range(vector["edges"]):
        tick = 2 * edge + 1
        for name, value in changes.get(edge, {}).items():
            inputs[name].ImmSet(value)
        l2top_native_dut.RefreshComb()
        if not get("reset"):
            assert not get("auto_inner_l1_l2_fabric_in_1_a_valid")
            assert not get("auto_inner_l1_l2_fabric_in_1_c_valid")

            if get(lane + "a_valid") and get(lane + "a_ready"):
                opcode, param, size, source, address = tl_fields(
                    "a", "opcode param size source address"
                )
                request_ledger.append({
                    "tick": tick, "opcode": opcode, "param": param, "size": size,
                    "source": source, "address": address,
                })
                if opcode == 4:
                    data = tuple(_field(word, 130, 256) for word in templates)
                    expected_d.extend((1, source, 6, value) for value in data)
                else:
                    assert opcode == 6 and size == 6 and address in (COLD_LINE, 0x80020000)
                    data = (tuple(_field(word, 130, 256) for word in templates)
                            if address == COLD_LINE else
                            (POINTER, 0))
                    expected_d.extend((5, source, 6, value) for value in data)
            if get(lane + "c_valid") and get(lane + "c_ready"):
                opcode, param, size, source, address = tl_fields(
                    "c", "opcode param size source address"
                )
                release_ledger.append((tick, opcode, param, size, source, address))
                assert (opcode, param, size) == (6, 1, 6)
                expected_d.append((6, source, 6, None))

            if get(lane + "d_valid") and get(lane + "d_ready"):
                opcode, param, size, source, sink, denied, data, corrupt = tl_fields(
                    "d", "opcode param size source sink denied data corrupt"
                )
                d_consumed.append((tick, opcode, param, size, source, sink, denied, data, corrupt))
                assert expected_d, (tick, "unexpected D consumption")
                expected_opcode, expected_source, expected_size, expected_data = expected_d.pop(0)
                assert (opcode, source, size, denied, corrupt) == (
                    expected_opcode, expected_source, expected_size, 0, 0
                ), (tick, d_consumed[-1], expected_opcode, expected_source)
                if expected_data is not None:
                    assert data == expected_data, (tick, hex(data), hex(expected_data))
                if opcode == 5:
                    grant_data_beats += 1
                    if grant_data_beats == 2:
                        grant_sinks.append(sink)
                        grant_data_beats = 0

            if get(lane + "e_valid") and get(lane + "e_ready"):
                assert grant_sinks, (tick, "E without a consumed Grant D")
                assert tl_fields("e", "sink")[0] == grant_sinks.pop(0), tick

            # The untagged peer responds to the prior request. A new valid on
            # this same edge creates an obligation for a later edge.
            if get("io_l2_tlb_req_resp_valid"):
                tlb.response(
                    tick,
                    get("io_l2_tlb_req_resp_bits_paddr_0"),
                    get("io_l2_tlb_req_resp_bits_miss"),
                    get("io_l2_tlb_req_resp_bits_pbmt_0"),
                    get("io_l2_tlb_req_resp_bits_excp_0_gpf_ld"),
                    get("io_l2_tlb_req_resp_bits_excp_0_pf_ld"),
                    get("io_l2_tlb_req_resp_bits_excp_0_af_ld"),
                )
            if get("io_l2_tlb_req_req_valid"):
                tlb.request(
                    tick, get("io_l2_tlb_req_req_bits_vaddr"),
                    get("io_l2_tlb_req_req_bits_fromHwPrefetch"),
                )

            if get("io_chi_tx_req_flitv"):
                request = get("io_chi_tx_req_flit")
                address = _field(request, 72, 48)
                assert credits["req"] > 0, (tick, "unlicensed CHI REQ")
                assert _field(request, 62, 7) == 0x26 and _field(request, 69, 3) == 6
                assert address in peer_payloads, (tick, "unplanned CHI address", hex(address))
                if address in tlb.physical_pages:
                    tlb.check_prefetch(tick, address)
                payload = peer_payloads[address]
                beats = tuple(
                    _peer_dat(template, request, None if payload is None else payload[index])
                    for index, template in enumerate(templates)
                )
                chi_data.issue(tick, address, request, beats)
                tx_requests.append((tick, address, request))
                credits["req"] -= 1

            if get("io_chi_rx_dat_flitv"):
                assert rx_credit > 0, (tick, "unlicensed DAT")
                chi_data.accept(tick, get("io_chi_rx_dat_flit"))
                rx_credit -= 1

            if get("io_chi_tx_rsp_flitv"):
                response = get("io_chi_tx_rsp_flit")
                assert credits["rsp"] > 0, (tick, "unlicensed CHI response")
                assert _field(response, 38, 5) == 2
                compacks.append((tick, _field(response, 26, 12)))
                credits["rsp"] -= 1

            credits["req"] += get("io_chi_tx_req_lcrdv")
            credits["rsp"] += get("io_chi_tx_rsp_lcrdv")
            rx_credit += get("io_chi_rx_dat_lcrdv")
        l2top_native_dut.Step(1)

    tlb.finish()
    expected_translations = translations.values()
    assert request_ledger and all(row["opcode"] == 6 for row in request_ledger)
    assert all(row["size"] == 6 and row["source"] == 0 for row in request_ledger)
    assert release_ledger and all(row[1:] == (6, 1, 6, 0, COLD_LINE)
                                  for row in release_ledger)
    assert not expected_d and not chi_data.pending and not grant_sinks and grant_data_beats == 0
    assert len(chi_data.completed_beats) == 2 * len(tx_requests)
    assert len(compacks) == len(tx_requests)
    assert all(a < b for (a, _), (b, _) in zip(compacks, compacks[1:]))
    assert Counter(address for _, address, _ in tx_requests) == Counter(
        (COLD_LINE, 0x80020000, *expected_translations)
    )
    record_property("outer_cdp_request_count", len(request_ledger))
    record_property("outer_chi_request_count", len(tx_requests))
    record_property("outer_cdp_tlb_matches", json.dumps(tlb.responses))


@pytest.mark.selftest
def test_cdp_tlb_checker_rejects_misattribution():
    translations, _, _ = _peer_plan()
    first_va = POINTER
    next_va = POINTER + CACHE_LINE_BYTES
    first_pa = translations[first_va]
    next_pa = translations[next_va]
    tlb = CdpTlbLedger(translations, PAGE_BYTES)

    with pytest.raises(AssertionError, match="unmatched TLB response"):
        tlb.response(1, next_pa, 0, 0, 0, 0, 0)
    tlb.request(3, first_va, 1)
    with pytest.raises(AssertionError, match="overlapping untagged TLB requests"):
        tlb.request(5, next_va, 1)
    with pytest.raises(AssertionError, match="wrong TLB success response"):
        tlb.response(5, next_pa, 0, 0, 0, 0, 0)
    with pytest.raises(AssertionError, match="wrong TLB success response"):
        tlb.response(5, first_pa, 0, 1, 0, 0, 0)

    tlb.response(5, first_pa, 0, 0, 0, 0, 0)
    tlb.request(5, next_va, 1)
    with pytest.raises(AssertionError, match="prefetch before successful translation"):
        tlb.check_prefetch(7, next_pa)
    tlb.response(7, next_pa, 0, 0, 0, 0, 0)
    tlb.check_prefetch(9, first_pa)
    tlb.check_prefetch(9, next_pa + CACHE_LINE_BYTES)
    tlb.finish()


@pytest.mark.selftest
def test_cdp_dat_checker_rejects_live_txnid_reuse():
    chi_data = CdpReadDataLedger()
    first_txn = 0x200 << 26
    other_txn = 0x600 << 26  # Same low bits, different full 12-bit ID.
    first_beats = (first_txn, first_txn | (2 << 79))
    other_beats = (other_txn, other_txn | (2 << 79))

    chi_data.issue(1, COLD_LINE, first_txn, first_beats)
    chi_data.issue(3, 0x80020000, other_txn, other_beats)
    with pytest.raises(AssertionError, match="unmatched CHI DAT TxnID"):
        chi_data.accept(5, 0x400 << 26)
    chi_data.accept(7, first_beats[0])
    with pytest.raises(AssertionError, match="duplicate in-flight CHI TxnID"):
        chi_data.issue(9, 0x80008FC0, first_txn, first_beats)

    chi_data.accept(11, first_beats[1])
    chi_data.issue(13, 0x80008FC0, first_txn, first_beats)
    for tick, word in enumerate((*other_beats, *first_beats), start=14):
        chi_data.accept(tick, word)
    assert not chi_data.pending
