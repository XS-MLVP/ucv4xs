"""Exercise the parent CDP VPN table through one Serial NtoB/release history."""

from suites.cache.l2 import ROOT as SUITE_ROOT
from ucv.runtime import historical_path

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import pytest

from suites.cache.l2.testbenches.l2top.checker import CdpReadDataLedger, CdpVpnReplayLedger, copyback_field
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.model import cdp_vpn_page_stream, cdp_vpn_training_fields


ROOT = historical_path("l2", "l2top")
DATA = ROOT / "operator_inputs/cdp-vpn-196-20261218/separate"
PEER = ROOT / "operator_inputs/l2top-cdp-cross-20261215/peer-template.log"
PORTS_SHA = "a67f88e5a8cd2bb76a54bc882a739dbf2c5f7de6b0bb64b2b9ebb97a85e23026"
LIBRARY_SHA = "0827f857a2d87b6658e3ddc0999303dde9208a0b2262aa82c6eea5f248b34a49"
SOURCE_SHA = "34c7953e03efea45db26f487276bb91c8ca8ba5fae6cdd5ecee94c9876da5d01"
VECTOR_SHA = "478c8492fdbc1b27e3bb28dabf0a27b9d99e7a62a327d914a7e286634cbfc17e"
PEER_SHA = "3ec700b763d349532b88488543c2915e4232cebb04e04a97f179b2a3172550fa"
EDGE_COUNT = 7303
LINES = 196
VPN_PREFIX = "L2TopDut_top.L2Top.inner_l2cache.prefetcher.cdp.vpnTable.io_trainReq_"


def _bound(path, expected):
    with path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == expected, path.name
    return path


def _projection():
    port_table = ROOT / "operator_inputs/rtl2spec/evidence/ports.csv"
    with _bound(port_table, PORTS_SHA).open(newline="") as stream:
        widths = {row["name"]: int(row["width"]) for row in csv.DictReader(stream)
                  if row["direction"] == "input" and row["name"] != "clock"}
    from suites.cache.l2.testbenches.l2top.env.k3_build import check_k3_library
    check_k3_library(SUITE_ROOT / "dut/l2top/libUTL2TopDut.so", LIBRARY_SHA)
    _bound(DATA / "parent.fst", SOURCE_SHA)
    vector = json.loads(_bound(DATA / "outer.json", VECTOR_SHA).read_bytes())
    assert vector["source"] == SOURCE_SHA and vector["edges"] == EDGE_COUNT
    changes = {int(edge): values for edge, values in vector["changes"].items()}
    assert len(widths) == 221 and changes[0].keys() == widths.keys()
    for edge, values in changes.items():
        assert 0 <= edge < EDGE_COUNT
        for name, value in values.items():
            assert isinstance(value, int) and 0 <= value < 1 << widths[name], (edge, name, value)
    reset = [(edge, values["reset"]) for edge, values in sorted(changes.items()) if "reset" in values]
    assert reset == [(0, 1), (6, 0)], reset
    return changes


def _peer_templates():
    lines = _bound(PEER, PEER_SHA).read_text().splitlines()
    words = tuple(int(line.split()[-1], 16) for line in lines if line.startswith("RN DAT "))
    assert len(words) == 2
    for word, data_id in zip(words, (0, 2), strict=True):
        assert copyback_field(word, 79, 2) == data_id
        assert tuple(copyback_field(word, low, width) for low, width in ((49, 4), (53, 2), (55, 3))) == (4, 0, 2)
    return words


def _training_ports(dut):
    names = tuple(VPN_PREFIX + field for field in (
        "valid", "bits_mainIdx", "bits_subIdx", "bits_tag",
        "bits_targetWay", "bits_allocMain", "bits_allocSub",
    ))
    registered = set(dut.GetInternalSignalList(prefix=VPN_PREFIX))
    assert set(names) <= registered, sorted(registered)
    return tuple(dut.GetInternalSignal(name) for name in names)


def _reject_bad_observations(ledger, requests):
    first, second = ledger.completed[:2]
    pa, va = requests[0]
    lane, fields = first["lane"], first["a"]
    with pytest.raises(AssertionError, match="Acquire lane"):
        ledger.check_acquire(0, pa, va, lane ^ 1, fields)
    with pytest.raises(AssertionError, match="Acquire fields"):
        ledger.check_acquire(0, pa, va, lane, (*fields[:5], fields[5] ^ 1, *fields[6:]))
    with pytest.raises(AssertionError, match="Acquire fields"):
        ledger.check_acquire(0, pa, va, lane, (*fields[:6], fields[6] & ((1 << 26) - 1), *fields[7:]))

    edge, request, _, txn, _, beats = first["req"]
    _, _, _, other_txn, _, _ = second["req"]
    assert txn != other_txn
    original = first["dat"][0]
    for changed in (original ^ (1 << 79), original ^ ((txn ^ other_txn) << 26)):
        negative = CdpReadDataLedger()
        negative.issue(edge, pa, request, beats)
        with pytest.raises(AssertionError):
            negative.accept(edge + 1, changed)


def test_cdp_vpn_page_stream(l2top_reset_asserted_before_first_eval, record_property):
    dut = l2top_reset_asserted_before_first_eval
    changes = _projection()
    requests = cdp_vpn_page_stream(LINES)
    ledger = CdpVpnReplayLedger(requests, _peer_templates())
    valid, *training_fields = _training_ports(dut)
    training = []

    def observe(edge, read):
        ledger.observe(edge, read)
        if not int(valid.value):
            return
        assert len(training) < len(requests), (edge, "extra VPN train request")
        assert tuple(read(key) for key in (
            "io_pfCtrlFromCore_l2_pf_master_en", "io_pfCtrlFromCore_l2_cdp_en",
            "io_pfCtrlFromCore_l2_vbop_en", "io_pfCtrlFromCore_l2_pf_delay_latency",
            "io_dft_reset_mode", "io_dft_reset_scan_mode", "io_dft_reset_lgc_rst_n",
        )) == (1, 1, 0, 1, 0, 0, 1), (edge, "wrong training configuration")
        training.append((edge, *(int(pin.value) for pin in training_fields)))

    replay_public_inputs(dut, changes, EDGE_COUNT, observe)
    ledger.finish(EDGE_COUNT)
    assert len(training) == LINES
    acquire_edges = [tx["tl"][0][1] for tx in ledger.completed]
    for uid, (edge, main, sub, tag, _, _, _) in enumerate(training):
        expected = cdp_vpn_training_fields(requests[uid][1])
        assert (main, sub, tag) == expected, (uid, edge, "VPN train address fields", (main, sub, tag), expected)
        next_acquire = acquire_edges[uid + 1] if uid + 1 < LINES else EDGE_COUNT
        assert acquire_edges[uid] < edge < next_acquire, (uid, edge, "VPN train order")
    _reject_bad_observations(ledger, requests)

    positions = {(main, sub, way) for _, main, sub, _, way, _, _ in training}
    allocations = Counter((alloc_main, alloc_sub) for *_, alloc_main, alloc_sub in training)
    record_property("cdp_vpn_train_edges_fields", json.dumps(training, separators=(",", ":")))
    record_property("parent_vector_sha256", VECTOR_SHA)
    record_property("parent_source_sha256", SOURCE_SHA)
    print(f"public transactions={len(ledger.completed)} TL={6 * LINES} CHI={4 * LINES}; "
          f"train={len(training)} positions={len(positions)} allocation={dict(sorted(allocations.items()))}; "
          "five corrupt observation copies rejected")
