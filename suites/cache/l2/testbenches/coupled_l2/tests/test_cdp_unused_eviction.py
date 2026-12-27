"""Controlled cold FilterTable allocation and its seven-conflict control."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import (
    check_cdp_chi, check_cdp_eviction_observations, check_cdp_tl,
    check_filter_overlap, check_filter_payload, check_filter_query_hold, check_filter_reuse,
)
from suites.cache.l2.testbenches.coupled_l2.coverage import CoupledL2Coverage, Observation, SamplePhase
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay
from suites.cache.l2.testbenches.coupled_l2.env.cdp_eviction import CdpEvictionMonitor
from suites.cache.l2.testbenches.coupled_l2.model import CONTROLLED_HN_LINE, cdp_eviction_groups


STALL_INPUTS = {
    "gap2": (
        "d93282ce813e8f8946d656060192a96d0d307c360984fd29c894730c5f468e3d",
        "d60cd8067b4e7d59b999a28c4a077227e61ead030c41d9a0ee7aa7f0883e0df8",
    ),
    "gap5": (
        "f01c3953b0bd6ada2a79a44b70e34169afd6b7c94c5ce5306439e0b3dbd7f053",
        "f5f3a165a4bf35d2986024dd05eb2735ca6e5abce4c48a7b2bde0fbfb4d55248",
    ),
}


INPUTS = {
    "lane64": (
        "cdp-filter-decrement-20261222",
        38878,
        "fa49609528851f0e5a886663dc34990794c487b756777b7cd07feb4dde623b00",
        "48619b7ed6aeb8945a3a53cf810a99510d504745e22e347e13f9d26a91635b17",
        "35aa25aa8840488df72ba06ef05d2e2a98255b1e92d7120f1d472ce026d8692b",
    ),
    "all64": (
        "cdp-filter-64-20261222",
        27550,
        "b404be1ddac9e209119234786bb30b2eae34d65b8a542b0e8461172c5ccc2377",
        "869273d21083b85d722e5262a2674779cdeacb669d186d890fb6ddc8021c5e0c",
        "7a6bcf8278a274d48b69a7c11753929980fd35759f6c0bb1f6876a1bf71918f5",
    ),
    "control": (
        "cdp-unused-evict-20261222",
        3948,
        "0652f12db5bf5f647e18b3a41d8bf4cbbf1187ff557912b7619ec4646603ad80",
        "a771b8fd8c7d4d49ff6e80e712e4b669e331232139b19f412c97ae2adfbc3e47",
        "f0b33b490ef98deb8b0fef6c776ea4751557640db52476caa99387f2dc5e0629",
    ),
}


def _check_error_controls(chi, groups, memory, first_write):
    group = groups[0]
    for wrong, diagnostic in (
        (replace(first_write, group=group.index ^ 1), "FilterTable group/tag/slot"),
        (replace(first_write, slot=group.slot ^ 1), "FilterTable group/tag/slot"),
        (replace(first_write, before=5), "FilterTable initial unused eviction"),
        (replace(first_write, counters=(2,) * 64), "FilterTable counters"),
    ):
        with pytest.raises(AssertionError, match=diagnostic):
            check_filter_payload(wrong, group)

    evict = next(i for i, (_, ch, flit) in enumerate(chi) if ch == "tx_req" and (flit >> 62) & 127 == 0x42)
    comp = next(i for i, (_, ch, _) in enumerate(chi) if ch == "rx_rsp")
    ack = next(i for i in range(comp + 1, len(chi)) if chi[i][1] == "tx_rsp")
    for index, bit, diagnostic in (
        (evict, 72, "CHI read opcode/address/size"),
        (comp, 54, "eviction Comp DBID and endpoint"),
        (ack, 26, "unexpected CompAck DBID"),
    ):
        corrupted = chi.copy()
        edge, channel, word = chi[index]
        corrupted[index] = edge, channel, word ^ (1 << bit)
        with pytest.raises(AssertionError, match=diagnostic):
            check_cdp_chi(corrupted, groups, memory, evict=True)


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("case", tuple(INPUTS))
def test_cdp_unused_eviction(coupled_l2_native_dut, case, record_property):
    source, edges, manifest_sha, vector_sha, fst_sha = INPUTS[case]
    replay = CacheReplay(
        coupled_l2_native_dut, source, edges,
        {"SHA256SUMS": manifest_sha, f"{case}/inner.json": vector_sha},
        projection_source=fst_sha, check_links=True,
    )
    groups = cdp_eviction_groups(case)
    memory = _cdp_memory(groups)

    monitor = CdpEvictionMonitor(replay)
    replay.run((monitor.observe,), tlb_observer=monitor.observe_translation)
    replay.check_link_drain()
    assert replay.reset_release == 9
    reads, evictions = check_cdp_chi(replay.chi, groups, memory, evict=case != "control")
    windows, _ = check_cdp_tl(replay.tl, groups, memory, reads, long_history=case != "control")
    check_cdp_eviction_observations(monitor, groups, windows, reads, evictions)
    if evictions:
        _check_error_controls(replay.chi, groups, memory, monitor.writes[0])
        coverage = CoupledL2Coverage()
        for _, _, ack in evictions.values():
            coverage.sample(Observation("SC-CACHE-EVICT", "clean_victim", ack,
                                        SamplePhase.RISE, "checked unused clean refill victim and CompAck"))
    if case == "lane64":
        first_write = monitor.writes[0]
        saturated = monitor.writes[4]
        underflow = (3, *saturated.counters[1:])
        for wrong, diagnostic in (
            (replace(saturated, counters=underflow), "FilterTable saturating counter vector"),
            (replace(saturated, hit=0), "FilterTable hit and eviction cause"),
            (replace(saturated, way=first_write.way ^ 1), "FilterTable reused way"),
        ):
            with pytest.raises(AssertionError, match=diagnostic):
                check_filter_reuse(wrong, groups[0], 4, first_write.way, first_write.after)
        record_property("cdp_checked_used_hits", len(monitor.used) - 130)
        record_property("cdp_checked_lookup_count", len(monitor.queries))

    replay.record(record_property)
    record_property("cdp_completed_reads", len(reads))
    record_property("cdp_compdata_beats", sum(len(read.beats) for read in reads.values()))
    record_property("cdp_completed_evictions", len(evictions))
    record_property("cdp_filter_writes", len(monitor.writes))
    record_property("cdp_first_filter_write_edge", monitor.writes[0].edge if monitor.writes else None)



def _cdp_memory(groups):
    memory = {0x80000000: CONTROLLED_HN_LINE}
    for group in groups:
        memory.update(dict.fromkeys((*group.prefetch, *group.conflicts), (0, 0)))
        memory[group.pointer_pa] = (group.pointer, 0)
    return memory


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("case", tuple(STALL_INPUTS))
def test_filter_query_during_write(coupled_l2_native_dut, case, record_property):
    inner_sha, parent_sha = STALL_INPUTS[case]
    groups = cdp_eviction_groups(case)
    replay = CacheReplay(
        coupled_l2_native_dut, "cdp-filter-stall-20261222", 4236,
        {"SHA256SUMS": "9d9b1eacf4662d52d86822904d42e7d0d73494969c63ca25de1d7dfd5645e48a",
         f"{case}/inner.json": inner_sha},
        projection_source=parent_sha, check_links=True,
    )
    monitor = CdpEvictionMonitor(replay, trace_hold=True)
    replay.run((monitor.observe,), tlb_observer=monitor.observe_translation)
    replay.check_link_drain()
    assert replay.reset_release == 9
    memory = _cdp_memory(groups)
    reads, evictions = check_cdp_chi(replay.chi, groups, memory, evict=True)
    windows, overlap = check_cdp_tl(replay.tl, groups, memory, reads, long_history=True, overlap=True)
    check_cdp_eviction_observations(monitor, groups, windows, reads, evictions, overlap=True)
    gap = int(case[-1])
    check_filter_overlap(monitor, groups, overlap, evictions, gap)
    if gap == 2:
        edge = monitor.writes[2].edge
        with pytest.raises(AssertionError, match="FilterTable blocked write edge"):
            check_filter_query_hold(monitor.query_activity, [], groups[1], edge, True)
        damaged = [(*row[:5], row[5] ^ 1, *row[6:]) if row[0] == edge + 1 else row
                   for row in monitor.query_activity]
        with pytest.raises(AssertionError, match="FilterTable recovered pending payload"):
            check_filter_query_hold(damaged, monitor.held, groups[1], edge, True)

    replay.record(record_property)
    record_property("cdp_completed_reads", len(reads))
    record_property("cdp_completed_evictions", len(evictions))
    record_property("cdp_filter_writes", [write.edge for write in monitor.writes])
    record_property("cdp_filter_held_edges", monitor.held)
