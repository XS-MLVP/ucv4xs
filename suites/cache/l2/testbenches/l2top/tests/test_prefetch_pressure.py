"""Exercise delayed final DAT in two managed L2Top prefetch histories."""

from suites.cache.l2 import ROOT as SUITE_ROOT

import csv
import json

import pytest

from suites.cache.l2.testbenches.l2top.checker import bind_same_set_comp_data, check_prefetch_chi, check_prefetch_path
from suites.cache.l2.testbenches.l2top.checker import check_prefetch_tilelink, check_prefetch_translation
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.prefetch import PrefetchMonitor, PrefetchPayloadDriver
from suites.cache.l2.testbenches.l2top.model import HOT_GET_ADDRESSES, PREFETCH_VA_BIAS, prefetch_pressure_history
from suites.cache.l2.testbenches.l2top.transactions import SameSetRequest
from .test_serial_cache_data_paths import NATIVE_SHA, OPERATIONS, PORTS_SHA, ROOT, _bound, _templates


PROJECTIONS = {
    "burst": (
        "burst-2220-20261222/burst3", "wb.fst", 68325,
        "1485cb0b650b592bc47a1eacdabd0743b3a06a06a6743d23c1ddb890da38e29c",
        "f265ba99c631e8af9490b6fa36081a4228b768da0b1ab8d29b0e8baab76c0b78",
    ),
    "hot-get": (
        "prefetch-52-get-20261222/clean-six", "parent.fst", 69273,
        "09ce4b68a55ae38c8b84aaca26e501e63357e53f27a00870ab57c214c151d7e6",
        "ad3b4efdf04307618b00e2e7572316c5995d8ad26c22184e541de25d28b827dd",
    ),
}
HOT_ORDER = (
    18, 14, 22, 34, 39, 7, 15, 43, 19, 3, 35, 23, 11, 8, 12, 26, 16, 32,
    42, 10, 46, 44, 21, 41, 30, 5, 24, 33, 37, 20, 9, 6, 4, 13, 47, 17, 2,
    29, 31, 1, 36, 51, 45, 48, 25, 50, 27, 49, 0, 38, 40, 28,
)


def _projection(variant):
    directory, fst, edges, fst_sha, vector_sha = PROJECTIONS[variant]
    source = OPERATIONS / directory
    from suites.cache.l2.testbenches.l2top.env.k3_build import check_k3_library
    check_k3_library(SUITE_ROOT / "dut/l2top/libUTL2TopDut.so", NATIVE_SHA)
    _bound(source / fst, fst_sha)
    saved = json.loads(_bound(source / "outer.json", vector_sha).read_bytes())
    assert (saved["source"], saved["edges"]) == (fst_sha, edges)
    table = _bound(ROOT / "operator_inputs/rtl2spec/evidence/ports.csv", PORTS_SHA)
    with table.open(newline="") as stream:
        widths = {row["name"]: int(row["width"]) for row in csv.DictReader(stream)
                  if row["direction"] == "input" and row["name"] != "clock"}
    changes = {int(edge): values for edge, values in saved["changes"].items()}
    assert len(widths) == 221 and changes[0].keys() == widths.keys()
    for edge, values in changes.items():
        assert 0 <= edge < edges
        for name, value in values.items():
            assert type(value) is int and 0 <= value < 1 << widths[name], (edge, name, value)
    assert [(edge, pins["reset"]) for edge, pins in sorted(changes.items()) if "reset" in pins] == [(0, 1), (6, 0)]
    return changes, edges, fst_sha, vector_sha


NONZERO_PREFETCH = {
    0x810B6800: (int.from_bytes(bytes(range(1, 33)), "little"),
                 int.from_bytes(bytes(range(33, 65)), "little")),
    0x810B6840: (int.from_bytes(bytes(range(65, 97)), "little"),
                 int.from_bytes(bytes(range(97, 129)), "little")),
}


@pytest.mark.parametrize("variant", (*PROJECTIONS, "nonzero"))
def test_prefetch_pressure(l2top_reset_asserted_before_first_eval, record_property, variant):
    dut = l2top_reset_asserted_before_first_eval
    extra = NONZERO_PREFETCH if variant == "nonzero" else {}
    changes, edges, fst_sha, vector_sha = _projection("hot-get" if extra else variant)
    burst = variant == "burst"
    demands, targets = prefetch_pressure_history(burst)
    monitor = PrefetchMonitor(dut, burst=burst)
    hot_gets = () if burst else (*HOT_GET_ADDRESSES, *extra)
    if extra:
        assert extra.keys() <= set(targets) and extra.keys().isdisjoint(demands)
        assert len({pa >> 6 & 3 for pa in extra}) == 2
        driver = PrefetchPayloadDriver(extra, (
            SameSetRequest(2, source, pa) for source, pa in enumerate(hot_gets) if pa in extra
        ), edges)
        edges += 250

        def observe(edge, read):
            monitor.sample(edge, read)
            driver.observe(edge, read)

        replay_public_inputs(dut, changes, edges, observe, drive=driver.prepare)
        driver.finish()
    else:
        replay_public_inputs(dut, changes, edges, monitor.sample)

    demand_windows = check_prefetch_tilelink(demands, hot_gets, monitor, PREFETCH_VA_BIAS, hot_payloads=extra)
    check_prefetch_translation(monitor.tlb_requests, monitor.tlb_responses, targets, PREFETCH_VA_BIAS)
    issued, hints, releases = check_prefetch_path(
        targets, demand_windows, monitor, _templates(), PREFETCH_VA_BIAS, burst=burst, payloads=extra,
    )
    if extra:
        for edge, lane, channel, fields in monitor.tl:
            if lane == 2 and channel == "a" and fields[4] in extra:
                pa = fields[4]
                assert issued[pa].beats[0] < issued[pa].ack < issued[pa].beats[1]
                assert issued[pa].beats[1] < hints[pa] <= releases[pa] < edge, (
                    "nonzero hot Get before checked prefetch retirement", hex(pa), hints[pa], releases[pa], edge,
                )
        for pa, (low, high) in extra.items():
            wrong = extra | {pa: (low, high ^ 1)}
            with pytest.raises(AssertionError, match="ICache AccessAckData"):
                check_prefetch_tilelink(demands, hot_gets, monitor, PREFETCH_VA_BIAS, hot_payloads=wrong)
            for missing in (False, True):
                monitor_chi = monitor.chi.copy()
                index = next(i for i, entry in enumerate(monitor_chi)
                             if entry[0] == issued[pa].beats[1] and entry[1] == "rx_dat")
                edge, channel, flit = monitor_chi[index]
                if missing:
                    monitor_chi.pop(index)
                else:
                    monitor_chi[index] = (edge, channel, flit ^ (1 << 386))
                with pytest.raises(AssertionError, match="CompData fields|DAT or CompAck missing"):
                    check_prefetch_chi(
                        monitor_chi, demand_windows, {line: admitted for admitted, _, line, fields
                                                      in monitor.prefetch_accepted if fields[-1] == 8},
                        _templates(), payloads=extra,
                    )
    ordered = sorted(targets, key=lambda pa: issued[pa].beats[1])
    expected = (sorted(targets, key=lambda pa: (pa >= targets[12], pa >> 6 & 3, pa))
                if burst else [targets[index] for index in HOT_ORDER])
    assert ordered == expected, "wrong final CompData peer schedule"
    tails = [issued[pa].beats[1] for pa in ordered]
    assert tails == list(range(tails[0], tails[0] + len(tails))), "final CompData did not drain continuously"
    assert max(*hints.values(), *releases.values()) < edges - 30, "missing quiet completion window"
    monitor.finish()
    record_property("parent_source_sha256", fst_sha)
    record_property("parent_vector_sha256", vector_sha)
    record_property("accepted_prefetches", len(targets))
    record_property("delayed_tail_edges", (tails[0], tails[-1]))
    print(f"{variant}: {len(demands)} DCache lines, {len(targets)} early CompAck and delayed DAT, "
          f"{len(hints)} HintAck and {len(releases)} MSHR releases, {len(hot_gets)} hot ICache Get")


@pytest.mark.selftest
def test_prefetch_peer_rejects_missing_or_corrupt_tail():
    templates = _templates()
    pa, txn = 0x81022E00, 1
    req = (pa << 72) | (6 << 69) | (0x26 << 62) | (txn << 26)
    low, high = [bind_same_set_comp_data(template, 0, txn, 1, 0) for template in templates]
    ack = (2 << 38) | (1 << 26) | (((low >> 38) & 0x7FF) << 4)
    events = [(2, "tx_req", req), (7, "rx_dat", low), (11, "tx_rsp", ack), (30, "rx_dat", high)]
    assert check_prefetch_chi(events, {}, {pa: 1}, templates)[pa].closed
    with pytest.raises(AssertionError, match="DAT or CompAck missing"):
        check_prefetch_chi(events[:-1], {}, {pa: 1}, templates)
    for bit in (4, 49, 53, 55, 65, 79, 98, 130, 386, 418):
        with pytest.raises(AssertionError, match="CompData fields"):
            check_prefetch_chi([*events[:-1], (30, "rx_dat", high ^ (1 << bit))], {}, {pa: 1}, templates)
    with pytest.raises(AssertionError, match="DAT without outstanding TxnID"):
        check_prefetch_chi([*events[:-1], (30, "rx_dat", high ^ (1 << 26))], {}, {pa: 1}, templates)
