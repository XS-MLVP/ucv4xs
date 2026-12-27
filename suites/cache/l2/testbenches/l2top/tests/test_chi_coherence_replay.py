"""Verify CHI E.b retry and clean snoop outcomes on the registered L2Top."""

from suites.cache.l2 import ROOT as SUITE_ROOT

import csv
import json

import pytest

from suites.cache.l2.testbenches.l2top.checker import check_chi_read_retry, check_chi_snoop_readback, copyback_field
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.cache_stream import CacheStreamMonitor
from .test_serial_cache_data_paths import NATIVE_SHA, OPERATIONS, PORTS_SHA, ROOT, _bound, _templates


RETRY_PACKAGE = "chi-read-retry-20261222"
SNOOP_PACKAGE = "chi-snoop-readback-20261222"
# Input lineage from each package's SHA256SUMS and raw.sha256.
RETRY_CASES = {
    "ack": (0x80000040, 10, False,
            "d31ea7b2d186ab9449e0f85d7226380685b26251582de5ed242229cda74e9772",
            "915d56989a4c38f1e39601a951ce8d23eea8764f6db25413fc3eb134fcf49b5d"),
    "grant": (0x80000040, 10, True,
              "e8ae543f37538958cc055d4eb1a50f92bd0161042844ee25c33696afa839e188",
              "8e2c6e092e48b36a87f2a7803b170ed0a415908ab9ea79b24cc81a36e8d275ed"),
    "zero": (0x80000000, 0, False,
             "ca9c18913adf7db17bd9dc4dd972334e73f3ccd64fcda1111d9218514461c0a6",
             "0edfa43f4d2650087b130d51aa4a9928a9c20ab202509b9e13725ca3cbd67cd8"),
    "last": (0x800000c0, 15, True,
             "da3b240101af3440105e0f9f870dac2967be6486c83b4bc2ede64d178d3979ea",
             "9664a79894fe84d1f29666197a91eae0c3876a1fff4b0c69d2fe9745cf7f209c"),
}
SNOOP_VECTOR = "2acbca273e997afd8202d031873c5b7d1d08173495e532a983d6b125ef2b773e"
SNOOP_FST = "9caffef22519f732707d21ec590f555f8442de2625ff4f5e1f92cb44f293adc1"


def bound_outer_projection(package, variant, vector_sha, fst_sha, edges, record_property):
    """Read only the frozen input projection, checked against its source lineage."""
    from suites.cache.l2.testbenches.l2top.env.k3_build import check_k3_library
    check_k3_library(SUITE_ROOT / "dut/l2top/libUTL2TopDut.so", NATIVE_SHA)
    data_path = OPERATIONS / package / variant / "outer.json"
    saved = json.loads(_bound(data_path, vector_sha).read_bytes())
    assert (saved["source"], saved["edges"]) == (fst_sha, edges), data_path
    table = _bound(ROOT / "operator_inputs/rtl2spec/evidence/ports.csv", PORTS_SHA)
    with table.open(newline="") as stream:
        widths = {row["name"]: int(row["width"]) for row in csv.DictReader(stream)
                  if row["direction"] == "input" and row["name"] != "clock"}
    changes = {int(edge): values for edge, values in saved["changes"].items()}
    assert len(widths) == 221 and changes[0].keys() == widths.keys()
    for edge, pins in changes.items():
        assert 0 <= edge < edges, edge
        for pin, value in pins.items():
            assert type(value) is int and 0 <= value < 1 << widths[pin], (edge, pin, value)
    assert sorted((edge, pins["reset"]) for edge, pins in changes.items() if "reset" in pins) == [
        (0, 1), (6, 0),
    ]
    record_property("parent_source_sha256", fst_sha)
    record_property("parent_vector_sha256", vector_sha)
    return changes


def _monitor(dut, changes, edges):
    monitor = CacheStreamMonitor(dut, include_icache=True, all_chi_channels=True)
    replay_public_inputs(dut, changes, edges, monitor.sample)
    monitor.finish()
    return monitor


def _flip_once(events, channel, bit):
    changed = list(events)
    index = next(i for i, (_, observed, _) in enumerate(events) if channel == observed)
    edge, _, word = changed[index]
    changed[index] = (edge, channel, word ^ (1 << bit))
    return changed


@pytest.mark.parametrize("variant", RETRY_CASES)
def test_chi_read_retry(l2top_reset_asserted_before_first_eval, record_property, variant):
    pa, credit, grant_first, vector_sha, fst_sha = RETRY_CASES[variant]
    changes = bound_outer_projection(RETRY_PACKAGE, variant, vector_sha, fst_sha, 1312, record_property)
    monitor = _monitor(l2top_reset_asserted_before_first_eval, changes, 1312)
    templates = _templates()
    payload = tuple(copyback_field(word, 130, 256) for word in templates)
    assert payload[0] != payload[1]

    def check(events):
        check_chi_read_retry(monitor.tl, events, pa, credit, grant_first=grant_first,
                             payload=payload, templates=templates)

    check(monitor.chi)
    for channel, bit, failure in (
        ("rx_rsp", 66, "protocol credit"),
        ("rx_dat", 26, "CompData control"),
        ("rx_dat", 130, "CompData payload"),
        ("tx_rsp", 26, "CompAck identity"),
    ):
        with pytest.raises(AssertionError, match=failure):
            check(_flip_once(monitor.chi, channel, bit))
    last_response = 3 if grant_first else 7
    without_second_response = [
        event for event in monitor.chi
        if not (event[1] == "rx_rsp" and copyback_field(event[2], 38, 5) == last_response)
    ]
    with pytest.raises(AssertionError, match="unexpected event"):
        check(without_second_response)
    print(f"{variant}: one cold Get {pa:#x}, credit {credit}, one reissue, "
          f"two CompData, one CompAck and two TL D beats, link balances {dict(monitor.credits)}")


def test_chi_snoop_readback(l2top_reset_asserted_before_first_eval, record_property):
    changes = bound_outer_projection(SNOOP_PACKAGE, "run2", SNOOP_VECTOR, SNOOP_FST, 2822, record_property)
    monitor = _monitor(l2top_reset_asserted_before_first_eval, changes, 2822)
    templates = _templates()
    payload = tuple(copyback_field(word, 130, 256) for word in templates)
    assert payload[0] != payload[1]

    def check(events):
        check_chi_snoop_readback(monitor.tl, events, payload, templates)

    check(monitor.chi)
    for channel, bit, failure in (
        ("rx_snp", 55, "snoop address/control"),
        ("tx_dat", 26, "SnpRespData identity"),
        ("tx_dat", 55, "SnpRespData identity"),
        ("tx_dat", 130, "SnpRespData identity"),
        ("tx_dat", 386, "SnpRespData identity"),
    ):
        with pytest.raises(AssertionError, match=failure):
            check(_flip_once(monitor.chi, channel, bit))
    print("16 Gets, 14 reads, 10 snoops, 8 status responses and 4 snoop data beats, "
          f"link balances {dict(monitor.credits)}")


SNOOP_BURSTS = {
    "burst0": (
        False,
        "7b655d4cbb4abd147ff88fd1223bec077d831ffa5f4b92170e1d283a84bd5b0e",
        "e1f5c4a6f7d5df3be509ba26b1de16259b0d38438e3a909416a55879f6404b30",
    ),
    "burst60": (
        True,
        "aa8ba02cf73bb5846ba01675751e0d9f28bdf510736bdd2b9a02c2240d3e1991",
        "fbe5806a6d52cdb50f8e7112a1ca1084e4b88fc7a93316f56ddb1120dd628a7b",
    ),
}


@pytest.mark.parametrize("variant", SNOOP_BURSTS)
def test_chi_snoop_burst(l2top_reset_asserted_before_first_eval, record_property, variant):
    from suites.cache.l2.testbenches.l2top.checker import check_snoop_burst
    from suites.cache.l2.testbenches.l2top.env.cache_stream import SnoopBurstMonitor

    delayed, vector_sha, fst_sha = SNOOP_BURSTS[variant]
    edges = 1712
    changes = bound_outer_projection(
        "chi-snp-burst-20261222", variant, vector_sha, fst_sha, edges, record_property,
    )
    dut = l2top_reset_asserted_before_first_eval
    monitor = SnoopBurstMonitor(dut)
    replay_public_inputs(dut, changes, edges, monitor.sample)
    monitor.finish()

    def check(chi, internal_b):
        return check_snoop_burst(
            monitor.tl, chi, internal_b, monitor.b_outer, monitor.c_inner,
            monitor.c_outer, _templates(), delayed=delayed,
        )

    inner_waits, outer_waits = check(monitor.chi, monitor.b_inner)
    invalid_b = monitor.b_inner.copy()
    index = next((i for i, (_, ready, _) in enumerate(invalid_b) if not ready), 0)
    edge, ready, (opcode, param, pa) = invalid_b[index]
    invalid_b[index] = (edge, ready, (opcode, param ^ 1, pa))
    with pytest.raises(AssertionError, match="Probe fields"):
        check(monitor.chi, invalid_b)
    with pytest.raises(AssertionError, match="SnpRespData identity"):
        check(_flip_once(monitor.chi, "tx_dat", 130), monitor.b_inner)
    record_property("inner_probe_waits", inner_waits)
    record_property("outer_probe_waits", outer_waits)
    print(f"{variant}: inner B waits {inner_waits}, outer B waits {outer_waits}, "
          "6 C beats, 4 CHI snoop data beats, 2 status responses and 4 cold readbacks")
