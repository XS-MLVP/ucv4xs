"""More than three simultaneously resident CDP candidates and single-pointer control."""

from copy import copy
from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import (
    check_cdp_chi, check_cdp_tl, check_sentunit_lifetimes, check_sentunit_slot3_retry,
    check_sentunit_transport,
)
from suites.cache.l2.testbenches.coupled_l2.coverage import CoupledL2Coverage, Observation, SamplePhase
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay
from suites.cache.l2.testbenches.coupled_l2.env.cdp_eviction import SentUnitMonitor, SentUnitPeer
from suites.cache.l2.testbenches.coupled_l2.model import CONTROLLED_HN_LINE, cdp_eviction_groups


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("case", ["single", "dual", "slot3_page_boundary"])
def test_sentunit_candidate_residency(coupled_l2_native_dut, case, record_property):
    replay = CacheReplay(
        coupled_l2_native_dut, "cdp-unused-evict-20261222", 3948,
        {"SHA256SUMS": "0652f12db5bf5f647e18b3a41d8bf4cbbf1187ff557912b7619ec4646603ad80",
         "control/inner.json": "a771b8fd8c7d4d49ff6e80e712e4b669e331232139b19f412c97ae2adfbc3e47"},
        projection_source="f0b33b490ef98deb8b0fef6c776ea4751557640db52476caa99387f2dc5e0629",
        check_links=True,
    )
    pointers = {
        "single": (0x8000008FC0,),
        "dual": (0x8000008F00, 0x8000008FC0),
        "slot3_page_boundary": (0x800000AFC0, 0x8000008FC0),
    }[case]
    candidates = tuple(pointer + 64 * offset for pointer in pointers for offset in range(3))
    # Preset low-PMEM physical backings; page offset is unchanged.
    page_map = {0x8000008: 0x80008000, 0x8000009: 0x80009000,
                0x800000A: 0x8000A000, 0x800000B: 0x8000B000}
    translations = {va: page_map[va >> 12] | (va & 0xFFF) for va in candidates}
    memory = {0x80000000: CONTROLLED_HN_LINE,
              0x80020000: (sum(pointer << (64 * i) for i, pointer in enumerate(pointers)), 0),
              **dict.fromkeys(translations.values(), (0, 0))}
    peer = SentUnitPeer(replay, pointers, translations)
    monitor = SentUnitMonitor(replay)
    retry_trace = {}
    observers = [peer.observe, monitor.observe]
    if case == "slot3_page_boundary":
        prefix = "prefetcher.cdp.sendUnit."
        retry_pins = replay.internal(tuple(prefix + field for field in (
            "valids_3", "entries_3_paddrValid", "entries_3_retryEn", "entries_3_retryTimer",
        )))

        def observe_retry(edge):
            if edge >= 3300:
                retry_trace[edge] = replay.sample(retry_pins)

        observers.append(observe_retry)
    replay.run(observers, tlb_observer=monitor.observe_translation)
    replay.check_link_drain()
    assert replay.reset_release == 9

    peak, allocated = check_sentunit_lifetimes(
        monitor.states, monitor.admissions, monitor.issues, translations,
        min_peak=1 if case == "single" else 4)
    if case == "single":
        assert peak <= 3 and all(slot < 3 for _, slot, _, _ in allocated)
    else:
        assert any(slot == 3 for _, slot, _, _ in allocated)
    # The protocol permits reordering of independent prefetches, so compare
    # the address multiset and fixed demand prefix before binding peer DBIDs
    # to their actual acceptance order.
    order = tuple((word >> 72) & ((1 << 48) - 1)
                  for _, channel, word in replay.chi if channel == "tx_req")
    assert order[:2] == (0x80000000, 0x80020000)
    assert sorted(order[2:]) == sorted(translations.values())
    group, = cdp_eviction_groups("control")
    group = replace(group, pointer=pointers[0], conflicts=(), prefetch=order[2:])
    reads, evictions = check_cdp_chi(replay.chi, (group,), memory, evict=False)
    assert not evictions
    check_cdp_tl(replay.tl, (group,), memory, reads, long_history=False)
    check_sentunit_transport(monitor, translations, reads)
    if case == "slot3_page_boundary":
        target = 0x800000B000
        retry_window = check_sentunit_slot3_retry(allocated, monitor, retry_trace, target,
                                                  translations[target])
        wrong_timing = retry_trace.copy()
        first_miss, *_ = retry_window
        wrong_timing[first_miss] = (1, 0, 0, 0)
        with pytest.raises(AssertionError, match="SentUnit slot 3 first miss arm"):
            check_sentunit_slot3_retry(allocated, monitor, wrong_timing, target, translations[target])
        record_property("checked_slot3_retry", retry_window)
    assert replay.edge_count - max(event[0] for event in replay.chi) >= 32

    bad_issues = monitor.issues.copy()
    edge, slot, pa, depth = bad_issues[0]
    bad_issues[0] = (edge, slot, pa ^ 64, depth)
    with pytest.raises(AssertionError, match="SentUnit issue PA/depth"):
        check_sentunit_lifetimes(monitor.states, monitor.admissions, bad_issues,
                                 translations, min_peak=1)
    bad_issues[0] = (edge, 15, pa, depth)
    with pytest.raises(AssertionError, match="SentUnit issued unallocated slot"):
        check_sentunit_lifetimes(monitor.states, monitor.admissions, bad_issues,
                                 translations, min_peak=1)
    with pytest.raises(AssertionError, match="SentUnit next-edge slot identity"):
        check_sentunit_lifetimes(monitor.states, monitor.admissions, monitor.issues[:-1],
                                 translations, min_peak=1)
    damaged = copy(monitor)
    damaged.consumed = monitor.consumed.copy()
    event = damaged.consumed[0]
    damaged.consumed[0] = (event[0], event[1] ^ 64, *event[2:])
    with pytest.raises(AssertionError, match="SentUnit local TLB response ownership"):
        check_sentunit_transport(damaged, translations, reads)
    damaged = copy(monitor)
    damaged.sent = monitor.sent + [monitor.sent[0]]
    with pytest.raises(AssertionError, match="SentUnit unique physical issue"):
        check_sentunit_transport(damaged, translations, reads)

    coverage = CoupledL2Coverage()
    for edge, _, _, miss, dropped in monitor.consumed:
        assert not dropped
        if not miss:
            coverage.sample(Observation("SC-TLB-PMP", "pmp_allowed", edge, SamplePhase.RISE,
                                        "checked SentUnit matching translated slots and permitted issue"))
    replay.record(record_property)
    record_property("sentunit_peak_residency", peak)
    record_property("sentunit_allocations", allocated)
    record_property("sentunit_translation_requests", monitor.requests)
    record_property("sentunit_translation_responses", monitor.consumed)
    record_property("sentunit_issues", monitor.issues)
