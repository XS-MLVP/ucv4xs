"""Check two legal FilterTable updates with and without query backpressure."""

import pytest

from suites.cache.l2.testbenches.l2top.checker import (
    check_cdp_eviction_peer,
    check_cdp_eviction_tl,
    check_cdp_filter_contention,
    check_cdp_filter_diagonal,
    check_cdp_hot_acquires,
    copyback_field,
)
from suites.cache.l2.testbenches.l2top.env import replay_public_inputs
from suites.cache.l2.testbenches.l2top.env.cdp_eviction import CdpFilterStallMonitor
from suites.cache.l2.testbenches.l2top.model import cdp_filter_diagonal_plan
from .test_chi_coherence_replay import bound_outer_projection
from .test_serial_cache_data_paths import _templates


PROJECTIONS = {
    2: (
        "f971f02e4f826c4390e4bb6bb6dd791f538c433295958cc1b1e17aa02ff7ba15",
        "d60cd8067b4e7d59b999a28c4a077227e61ead030c41d9a0ee7aa7f0883e0df8",
    ),
    5: (
        "187099a455d3b4bb921bca50056701042615a33712ca63324f238943e8421db5",
        "f5f3a165a4bf35d2986024dd05eb2735ca6e5abce4c48a7b2bde0fbfb4d55248",
    ),
}


@pytest.mark.parametrize("gap", PROJECTIONS, ids=["gap2", "gap5"])
def test_cdp_filter_stall(l2top_reset_asserted_before_first_eval, record_property, gap):
    edges = 4236
    changes = bound_outer_projection(
        "cdp-filter-stall-20261222", f"gap{gap}", *PROJECTIONS[gap], edges, record_property,
    )
    dut = l2top_reset_asserted_before_first_eval
    monitor = CdpFilterStallMonitor(dut)
    replay_public_inputs(dut, changes, edges, monitor.sample)
    monitor.finish()

    plans = tuple(cdp_filter_diagonal_plan())[:2]
    templates = _templates()
    cold = 0x80000000
    cold_payload = tuple(copyback_field(word, 130, 256) for word in templates)
    prefix, tail = monitor.tl[:-12], monitor.tl[-12:]
    hot_accepted = check_cdp_hot_acquires(tail, monitor.routes)
    demand, pointer_done, tl_done = check_cdp_eviction_tl(
        prefix, ((pa, va, pointer, conflicts) for pa, va, pointer, _, conflicts in plans),
        cold_payload, 17, release_pointer=True,
    )
    assert len(monitor.translations) == len(monitor.responses) == len(monitor.victims) == len(plans)
    assert len(monitor.prefetches) == 6
    state = (0,) * 64
    for group, (pa, _, pointer, target, conflicts) in enumerate(plans):
        start = demand[cold if group == 0 else pa]
        end = demand[plans[1][0]] if group == 0 else hot_accepted[0]
        req_edge, va, kind = monitor.translations[group]
        rsp_edge, translated = monitor.responses[group]
        assert demand[pa] < req_edge < rsp_edge < demand[conflicts[0]]
        assert (va, kind, translated) == (pointer, 1, (target, 0, 0, 0, 0, 0))
        fills = tuple(target + beat * 64 for beat in range(3))
        prefetches = {}
        for edge, bank, line, va, need_t, source, kind in monitor.prefetches[3 * group:3 * group + 3]:
            assert line in fills and line not in prefetches and rsp_edge < edge < demand[conflicts[0]]
            assert (bank, va, need_t, source, kind) == (line >> 6 & 3, 0, 0, 0, 16)
            prefetches[line] = edge
        assert prefetches.keys() == set(fills)
        reads = (pa, *fills, *conflicts)
        payloads = dict.fromkeys((*fills, *conflicts), (0, 0)) | {pa: (pointer, 0)}
        if group == 0:
            reads = (cold, *reads)
            payloads[cold] = cold_payload
        events = [event for event in monitor.chi if start <= event[0] < end]
        finished, eviction = check_cdp_eviction_peer(
            events, target, reads, demand | prefetches, payloads, templates, evict=True,
        )
        assert pointer_done[group] < demand[conflicts[0]]
        assert all(finished[line] < demand[conflicts[0]] for line in fills)
        assert all(finished[line] < tl_done[line] < end for line in (pa, *conflicts))
        state = check_cdp_filter_diagonal(
            monitor, group, target, conflicts, finished, eviction, demand, end, state,
        )
    assert not [event for event in monitor.chi if event[0] >= hot_accepted[0]], "hot requests generated CHI"
    assert sum(channel == "rx_dat" for _, channel, _ in monitor.chi) == 50

    def check(queries, writes):
        check_cdp_filter_contention(
            queries, monitor.blocked, writes, monitor.trigger_history, hot_accepted, gap=gap,
        )

    check(monitor.query_windows, monitor.writes)
    wrong_query = monitor.query_windows.copy()
    edge, ready, selected, group, tag = wrong_query[-2]
    wrong_query[-2] = (edge, ready, selected, group, tag ^ 1)
    with pytest.raises(AssertionError, match="held query or acceptance"):
        check(wrong_query, monitor.writes)
    wrong_write = monitor.writes.copy()
    edge, fields, task, prior = wrong_write[-1]
    wrong_write[-1] = (edge, (*fields[:4], 3, *fields[5:]), task, prior)
    with pytest.raises(AssertionError, match="decrement payload"):
        check(monitor.query_windows, wrong_write)
    record_property("cdp_wait_edges", monitor.blocked)
    record_property("cdp_write_edges", [write[0] for write in monitor.writes])
    print(f"gap{gap}: 25 reads, 50 DAT, 2 clean Evicts, 2 hot UIDs, query waits {monitor.blocked}")
