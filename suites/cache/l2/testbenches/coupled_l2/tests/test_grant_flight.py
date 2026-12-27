"""Controlled L1 Grant acceptance and exact per-sink retirement at capacity."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.coupled_l2.checker import check_grant_flight, check_grant_slots
from suites.cache.l2.testbenches.coupled_l2.coverage import CoupledL2Coverage, Observation, SamplePhase
from suites.cache.l2.testbenches.coupled_l2.env.cache_replay import CacheReplay, GrantAckMonitor, GrantFlightMonitor
from suites.cache.l2.testbenches.coupled_l2.model import grant_flight_lines


VECTORS = {
    "flight0": (
        "8a42d86aef906de3de854209751ec9ffaceb15c3073aca1cecc9e719e7200458",
        "1ffac5b6cb2c1d6ad9bffe35d08b81c6f1d1767ea09cdb0f1bf9fe60688f9b1a",
        "77b4b776c5fe8a98e63dc7dba3036b2e369b6800b6a64f9807549128f2060412",
    ),
    "flight1": (
        "8c922ea049a011786955b3daef8bf9add87401fa48c52a3a6d5512a83451207b",
        "50556770c34fb153777403266fc39a3773087fcc4b76d5db3e1ef247cf2d3a87",
        "081306d0d83720bcee37af21ccd9ca788fc1da2aab84608f56a0396d5fc103a3",
    ),
}


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.parametrize("case", tuple(VECTORS))
def test_grant_flight(coupled_l2_native_dut, case, record_property):
    inner, outer, parent = VECTORS[case]
    replay = CacheReplay(
        coupled_l2_native_dut, "grant-flight-16-20261222", 1922,
        {"SHA256SUMS": "bef8c6624e8b8fe350553983c7c104d6b2b1a6e22691babd15bc995b062875de",
         f"{case}/inner.json": inner, f"{case}/outer.json": outer, f"{case}/cdp.fst": parent},
        check_links=True,
    )
    slots = GrantFlightMonitor(replay)
    grant_ack = GrantAckMonitor(replay)
    replay.run((slots.observe, grant_ack.observe))
    replay.check_link_drain()
    assert replay.reset_release == 9
    lines = grant_flight_lines()
    delayed = case == "flight1"
    grants = check_grant_flight(replay.tl, replay.chi, grant_ack.events, lines, delayed=delayed)
    peak = check_grant_slots(slots.states, slots.allocations, slots.acks, grants,
                             grant_ack.events, delayed=delayed)
    assert replay.edge_count - 1 - grant_ack.events[-1].edge >= 16
    assert set(grant_ack.idle_edges) == {0}
    first = grant_ack.events[0]
    with pytest.raises(AssertionError, match="Grant flight E count"):
        check_grant_flight(replay.tl, replay.chi, grant_ack.events[1:], lines, delayed=delayed)
    with pytest.raises(AssertionError, match="Grant flight E count"):
        check_grant_flight(replay.tl, replay.chi, [first, *grant_ack.events], lines, delayed=delayed)

    # Mutate the two independent E views together, so semantic rejection cannot
    # be credited merely to disagreement between the sampling paths.
    target = grant_ack.events[1]
    for wrong, reason in (
        (replace(target, fields={"sink": target.fields["sink"] ^ 128}), "empty sink"),
        (replace(target, lane=1), "TL lanes"),
        (replace(target, fields={"sink": target.fields["sink"] ^ 1}),
         "identity/order" if delayed else "empty sink"),
    ):
        tl = [wrong if event == target else event for event in replay.tl]
        acks = [wrong if event == target else event for event in grant_ack.events]
        with pytest.raises(AssertionError, match=reason):
            check_grant_flight(tl, replay.chi, acks, lines, delayed=delayed)

    bad_alloc = list(slots.allocations)
    edge, sink, source, set_index, tag = bad_alloc[0]
    bad_alloc[0] = (edge, sink, source, set_index ^ 1, tag)
    with pytest.raises(AssertionError, match="independently addressed payload"):
        check_grant_slots(slots.states, bad_alloc, slots.acks, grants, grant_ack.events, delayed=delayed)

    bad_chi = replay.chi.copy()
    edge, channel, word = bad_chi[1]
    bad_chi[1] = (edge, channel, word ^ (1 << 130))
    with pytest.raises(AssertionError, match="response/payload"):
        check_grant_flight(replay.tl, bad_chi, grant_ack.events, lines, delayed=delayed)

    coverage = CoupledL2Coverage()
    grant_ack.sample_qualified(coverage)
    assert coverage.groups["G-L1-E"].report()["samples"] == 18
    for edge, sink in slots.acks:
        coverage.sample(Observation("SC-GRANT-RETURN", "grant_slot_released", edge,
                                    SamplePhase.RISE, f"checked GrantBuffer slot {sink} retirement"))
    seen = set()
    for edge, sink, *_ in slots.allocations:
        if sink in seen:
            coverage.sample(Observation("SC-GRANT-RETURN", "reallocated", edge,
                                        SamplePhase.RISE, f"checked GrantBuffer slot {sink} new generation"))
        seen.add(sink)
    replay.record(record_property)
    record_property("grant_peak_slots", peak)
    record_property("grant_slots_allocated", len(slots.allocations))
    record_property("grant_ack_edges_sinks", slots.acks)
    record_property("grant_checked_cold_reads", len(replay.chi) // 4)
