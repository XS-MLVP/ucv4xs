"""Cover the first FilterTable update caused by evicting one unused CDP line."""

import pytest

from suites.cache.l2.testbenches.l2top.checker import (
    check_cdp_eviction_filter,
    check_cdp_eviction_peer,
    check_cdp_eviction_tilelink,
    check_cdp_eviction_tl,
    check_cdp_filter_diagonal,
    copyback_field,
)
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.cdp_eviction import CdpEvictionMonitor
from suites.cache.l2.testbenches.l2top.model import cdp_filter_diagonal_plan, cdp_unused_eviction_plan
from .test_chi_coherence_replay import bound_outer_projection
from .test_serial_cache_data_paths import _templates


PACKAGE = "cdp-unused-evict-20261222"
CASES = {
    "set0": (0, 8, 4008, "aa9c58cf034deaf6dfa5eb6f54470a91b405fef40486303c796460d5f87745aa",
             "a1c58f07efd4a1e61cd1a18ce7c48106e38901c75f4dfdc04008874e0a4fa259"),
    "set1": (1, 8, 4008, "72e0750ac0601cb1b4482be850a1f4da34c1a025383707f964468267ef8bf9a9",
             "78f088a23e16f77b739dbce3abbf63422c0f89d5ecdf7ec6cbaff3c4936f15f3"),
    "control": (0, 7, 3948, "5286d7eb54172c6bbf485b089a20de0ce52d2fc32cbee76c97c96dc074e3ac8c",
                "f0b33b490ef98deb8b0fef6c776ea4751557640db52476caa99387f2dc5e0629"),
}
# First slot, with no concurrent WritebackQueue transactions. DCacheWrapper and
# WritebackQueue.scala assign source 17 to C for that slot.
RELEASE_SOURCE = 17
C_SOURCE_PIN = "auto_inner_l1_l2_fabric_in_0_c_bits_source"


@pytest.mark.parametrize("variant", CASES)
def test_cdp_unused_eviction(l2top_reset_asserted_before_first_eval, record_property, variant):
    group, read_count, edges, vector_sha, fst_sha = CASES[variant]
    changes = bound_outer_projection(PACKAGE, variant, vector_sha, fst_sha, edges, record_property)
    assert all(changes[edge].get(C_SOURCE_PIN, 0) == 0 for edge in changes)
    changes[0][C_SOURCE_PIN] = RELEASE_SOURCE
    target, mapped, conflicts = cdp_unused_eviction_plan(group, read_count)
    templates = _templates()
    cold_payload = tuple(copyback_field(word, 130, 256) for word in templates)
    reads = (0x80000000, 0x80020000, *mapped.values(), *conflicts)
    payloads = {pa: (0, 0) for pa in reads}
    payloads[0x80000000] = cold_payload
    payloads[0x80020000] = (0x8000008fc0, 0)
    record_property("dcache_release_source", RELEASE_SOURCE)

    monitor = CdpEvictionMonitor(l2top_reset_asserted_before_first_eval)
    replay_public_inputs(l2top_reset_asserted_before_first_eval, changes, edges, monitor.sample)
    monitor.finish()
    demand, pointer_done = check_cdp_eviction_tilelink(monitor.tl, conflicts, cold_payload, RELEASE_SOURCE)
    assert len(monitor.translations) == len(monitor.responses) == 2
    for (edge, va, prefetch), (response_edge, fields), request_va in zip(
        monitor.translations, monitor.responses, tuple(mapped)[:2], strict=True,
    ):
        assert (va, prefetch, response_edge) == (request_va, 1, edge + 1), ("CDP TLB request", edge, va)
        assert fields == (mapped[va], 0, 0, 0, 0, 0), ("CDP mapped page", va, fields)
        assert demand[0x80020000] < edge

    prefetches = {}
    for edge, bank, pa, va, need_t, source, kind in monitor.prefetches:
        # SentUnit.sv:3048–3053 emits the translated PA, zero VA/source and request code 16.
        # The replacement metadata encodes CDP separately as 9.
        assert pa in mapped.values() and (bank, va, need_t, source, kind) == ((pa >> 6) & 3, 0, 0, 0, 16), (
            "accepted CDP request", edge, bank, hex(pa), hex(va), need_t, source, kind,
        )
        assert pa not in prefetches and pointer_done < edge, ("CDP request history", edge, hex(pa))
        prefetches[pa] = edge
    assert prefetches.keys() == set(mapped.values()), ("missing CDP accepts", prefetches)
    admissions = demand | prefetches

    def check_peer(events):
        return check_cdp_eviction_peer(events, target, reads, admissions, payloads, templates, evict=read_count == 8)

    fill_done, eviction = check_peer(monitor.chi)
    check_cdp_eviction_filter(monitor, target, conflicts, fill_done, eviction, demand)
    # The following mutations affect captured event copies only.
    events = monitor.chi.copy()
    index = next(i for i, event in enumerate(events) if event[1] == "rx_dat")
    edge, channel, word = events[index]
    events[index] = (edge, channel, word ^ (1 << 130))
    with pytest.raises(AssertionError):
        check_peer(events)
    if eviction:
        events = monitor.chi.copy()
        edge, word = eviction[1]
        index = events.index((edge, "rx_rsp", word))
        events[index] = (edge, "rx_rsp", word ^ (1 << 54))
        with pytest.raises(AssertionError, match="eviction Comp identity"):
            check_peer(events)
        original = monitor.writes[0]
        write_edge, fields, task, prior = original
        wrong = list(fields)
        wrong[3 + ((target >> 12) & 63)] ^= 1
        monitor.writes[0] = (write_edge, tuple(wrong), task, prior)
        try:
            with pytest.raises(AssertionError, match="FilterTable slot values"):
                check_cdp_eviction_filter(monitor, target, conflicts, fill_done, eviction, demand)
        finally:
            monitor.writes[0] = original
    print(f"{variant}: {len(reads)} CHI reads, {len(eviction) // 3} clean eviction, "
          f"{len(monitor.writes)} FilterTable training accepts, final link balances {dict(monitor.credits)}")


def test_cdp_filter_group_diagonal(l2top_reset_asserted_before_first_eval, record_property):
    edges = 27550
    changes = bound_outer_projection(
        "cdp-filter-64-20261222", "all64",
        "66dfd62ee44a6d9c7e713570f8e4700384e2cb148311b716bbe9ba439797f98a",
        "7a6bcf8278a274d48b69a7c11753929980fd35759f6c0bb1f6876a1bf71918f5",
        edges, record_property,
    )
    dut = l2top_reset_asserted_before_first_eval
    monitor = CdpEvictionMonitor(dut)
    replay_public_inputs(dut, changes, edges, monitor.sample)
    monitor.finish()

    plans = tuple(cdp_filter_diagonal_plan())
    templates = _templates()
    cold = 0x80000000
    cold_payload = tuple(copyback_field(word, 130, 256) for word in templates)
    demand, pointer_done, tl_done = check_cdp_eviction_tl(
        monitor.tl, ((pa, va, pointer, conflicts) for pa, va, pointer, _, conflicts in plans),
        cold_payload, RELEASE_SOURCE, release_pointer=True,
    )
    assert len(monitor.translations) == len(monitor.responses) == len(plans)
    assert len(monitor.victims) == len(monitor.triggers) == len(monitor.writes) == len(plans)
    assert len(monitor.prefetches) == 3 * len(plans)
    starts = [demand[pa] for pa, *_ in plans] + [edges]
    state = (0,) * len(plans)
    for group, (pa, _, pointer, target, conflicts) in enumerate(plans):
        start, end = starts[group:group + 2]
        req_edge, va, kind = monitor.translations[group]
        rsp_edge, translated = monitor.responses[group]
        assert start < req_edge < rsp_edge < demand[conflicts[0]]
        assert (va, kind, rsp_edge) == (pointer, 1, req_edge + 1)
        assert translated == (target, 0, 0, 0, 0, 0), ("pointer page mapping", group, translated)
        fills = tuple(target + beat * 64 for beat in range(3))
        assert all((line ^ target) < 0x1000 for line in fills)
        expected = dict.fromkeys(fills, (0, 0))
        prefetches = {}
        for edge, bank, line, virtual, need_t, source, pf_kind in monitor.prefetches[3 * group:3 * group + 3]:
            assert line in expected and line not in prefetches
            assert rsp_edge < edge < demand[conflicts[0]]
            assert (bank, virtual, need_t, source, pf_kind) == (line >> 6 & 3, 0, 0, 0, 16)
            prefetches[line] = edge
        assert prefetches.keys() == expected.keys()
        reads = (pa, *fills, *conflicts)
        payloads = expected | dict.fromkeys(conflicts, (0, 0)) | {pa: (pointer, 0)}
        if group == 0:
            start = demand[cold]
            reads = (cold, *reads)
            payloads[cold] = cold_payload
        admissions = demand | prefetches
        events = [event for event in monitor.chi if start <= event[0] < end]

        def check_peer(samples):
            return check_cdp_eviction_peer(samples, target, reads, admissions, payloads, templates, evict=True)

        finished, eviction = check_peer(events)
        assert (pointer_done[group] < demand[conflicts[0]] and
                all(finished[line] < demand[conflicts[0]] for line in fills))
        assert all(finished[line] < tl_done[line] < end for line in (pa, *conflicts))
        assert all(tl_done[a] < demand[b] for a, b in zip(conflicts, conflicts[1:]))
        if group == 0:
            assert finished[cold] < tl_done[cold] < demand[pa]
        next_state = check_cdp_filter_diagonal(monitor, group, target, conflicts, finished, eviction, demand, end, state)

        # Check counterexamples at the same comparators using captured copies.
        for channel, mask, message in (
            ("rx_dat", 1 << 130, None), ("rx_rsp", 1 << 54, "eviction Comp identity")
        ):
            wrong = events.copy()
            index = next(i for i, event in enumerate(wrong) if event[1] == channel)
            edge, channel, word = wrong[index]
            wrong[index] = (edge, channel, word ^ mask)
            with pytest.raises(AssertionError, match=message):
                check_peer(wrong)
        edge, fields, task, before = monitor.writes[group]
        slot = 3 + ((target >> 12) & 63)
        wrong_fields = fields[:slot] + (fields[slot] ^ 1,) + fields[slot + 1:]
        with pytest.raises(AssertionError, match="FilterTable slot values"):
            check_cdp_filter_diagonal(
                monitor, group, target, conflicts, finished, eviction, demand, end, state,
                write=(edge, wrong_fields, task, before),
            )
        state = next_state
    assert monitor.state_snapshot() == state
    assert sum(channel == "rx_dat" for _, channel, _ in monitor.chi) == 1538
    record_property("cdp_filter_groups", len(plans))
    record_property("cdp_checked_reads", 1 + len(plans) * 12)
    record_property("cdp_filter_write_edges", [write[0] for write in monitor.writes])
    print("64 groups, 769 reads, 1538 data beats, 64 closed Evicts and FilterTable writes")
