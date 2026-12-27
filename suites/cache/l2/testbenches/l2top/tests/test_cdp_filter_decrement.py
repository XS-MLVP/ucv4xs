"""Exercise fixed-group CDP score decrement after a real unused-line Evict."""

import pytest

from suites.cache.l2.testbenches.l2top.checker import (
    check_cdp_decrement_filter,
    check_cdp_decrement_tilelink,
    check_cdp_eviction_peer,
    check_cdp_eviction_tl,
    copyback_field,
)
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.cdp_eviction import CdpFilterStallMonitor
from suites.cache.l2.testbenches.l2top.model import cdp_filter_diagonal_plan
from .test_cdp_unused_eviction import RELEASE_SOURCE
from .test_chi_coherence_replay import bound_outer_projection
from .test_serial_cache_data_paths import _templates


def test_cdp_filter_fixed_group_decrement(l2top_reset_asserted_before_first_eval, record_property):
    edges = 38878
    changes = bound_outer_projection(
        "cdp-filter-decrement-20261222", "lane64",
        "2a2ce4d178cad4d026faa3215879102dd4a7afc2d47ab0d72ba0875bd8e42426",
        "35aa25aa8840488df72ba06ef05d2e2a98255b1e92d7120f1d472ce026d8692b",
        edges, record_property,
    )
    dut = l2top_reset_asserted_before_first_eval
    monitor = CdpFilterStallMonitor(dut)
    replay_public_inputs(dut, changes, edges, monitor.sample)
    monitor.finish()

    plans = tuple(cdp_filter_diagonal_plan(fixed_group=True))
    templates = _templates()
    cold = 0x80000000
    cold_payload = tuple(copyback_field(word, 130, 256) for word in templates)
    demand, pointer_done, delivered = check_cdp_eviction_tl(
        (event for event in monitor.tl if event[1] != 1),
        ((pa, va, pointer, conflicts) for pa, va, pointer, _, conflicts in plans),
        cold_payload, RELEASE_SOURCE, release_pointer=True,
    )
    accesses = check_cdp_decrement_tilelink(monitor.tl, plans, RELEASE_SOURCE)
    assert len(monitor.translations) == len(monitor.responses) == 64
    assert len(monitor.prefetches) == 192
    starts = [demand[pa] for pa, *_ in plans] + [edges]
    completions = []
    for slot, (pa, _, pointer, target, conflicts) in enumerate(plans):
        start, end = starts[slot:slot + 2]
        req_edge, va, kind = monitor.translations[slot]
        rsp_edge, response = monitor.responses[slot]
        assert start < req_edge < rsp_edge < demand[conflicts[0]]
        assert (va, kind, rsp_edge, response) == (pointer, 1, req_edge + 1, (target, 0, 0, 0, 0, 0)), (
            "fixed-set legal prefetch translation", slot, va, response,
        )
        fills = (target, target + 64, target + 128)
        prefetches = {}
        for edge, bank, line, virtual, need_t, source, kind in monitor.prefetches[3 * slot:3 * slot + 3]:
            assert line in fills and line not in prefetches and rsp_edge < edge < demand[conflicts[0]]
            assert (bank, virtual, need_t, source, kind) == ((line >> 6) & 3, 0, 0, 0, 16), (
                "fixed-set accepted CDP prefetch", slot, hex(line),
            )
            prefetches[line] = edge
        assert tuple(prefetches) == fills
        reads = (pa, *fills, *conflicts)
        payloads = dict.fromkeys((*fills, *conflicts), (0, 0)) | {pa: (pointer, 0)}
        if slot == 0:
            start = demand[cold]
            reads = (cold, *reads)
            payloads[cold] = cold_payload
        admissions = demand | prefetches
        events = [event for event in monitor.chi if start <= event[0] < end]

        def check_peer(samples):
            return check_cdp_eviction_peer(samples, target, reads, admissions, payloads, templates, evict=True)

        done, eviction = check_peer(events)
        assert pointer_done[slot] < demand[conflicts[0]] and all(done[line] < demand[conflicts[0]] for line in fills)
        assert all(done[line] < delivered[line] < end for line in (pa, *conflicts))
        assert all(delivered[older] < demand[newer] for older, newer in zip(conflicts, conflicts[1:]))
        assert delivered[conflicts[-1]] < accesses[slot][0][0]
        if slot == 0:
            assert done[cold] < delivered[cold] < demand[pa]
            wrong = events.copy()
            i = next(i for i, event in enumerate(wrong) if event[1] == "rx_rsp")
            edge, channel, word = wrong[i]
            wrong[i] = (edge, channel, word ^ (1 << 54))
            with pytest.raises(AssertionError, match="eviction Comp identity"):
                check_peer(wrong)
        completions.append((done, eviction, demand, end))

    check_cdp_decrement_filter(monitor, plans, accesses, completions)
    bad_writes = list(monitor.writes)
    edge, fields, task, prior = bad_writes[-1]
    bad_writes[-1] = (edge, (*fields[:-1], 1), task, prior)
    with pytest.raises(AssertionError, match="fixed-set decrement slot values"):
        check_cdp_decrement_filter(monitor, plans, accesses, completions, writes=bad_writes)
    assert sum(channel == "rx_dat" for _, channel, _ in monitor.chi) == 1538
    print("769 reads, 1,538 data beats, 64 closed Evicts, 256 closed neighbor hits, "
          "450 accepted queries and 320 FilterTable writes")
