"""Coverage-refinement functional cases for PipeGroupConnect.

Stage 15 (refine_tests) adds legal, real-native DUT cases that fill the
reachable functional-coverage bins the earlier full run missed.  Each case
drives only the single-promoter environment API, compares the observed egress
against an independent expectation (the offered payload plus env.model), and
settles the offered/accepted ledger.  No case writes a physical pin, no case
fabricates a DUT response, and no case is a self-test pretending to be a DUT
result.

The stimulus is chosen so every reachable bin of the existing cover groups is
exercised: accepted-lane-count 0..8 (including 5/6/7), payload edge class
all-ones, lane 0 snapshot pair, all-fire replacement for new-valid masks
0x00/0x55/0xAA/0xFF and replaced counts 0..8, partial-clear counts 0..8 with
the dual masks, and the canAcc x lane-count cross.  Structurally impossible or
wrong-output bins stay declared and excluded with a documented basis in
coverage.py EXCLUDED_BIN_BASIS.
"""
from __future__ import annotations

import pytest

from suites.backend.ctrl.testbenches.pipe_group_connect.env.model import expected_can_acc


LANES = 8
ALL_READY = 0xFF


def _lane_view(bits, lane, fields):
    return {name: int(bits[lane][name]) for name in fields[lane]}


def _assert_egress_matches(edge, payloads, fields) -> None:
    """Valid lanes equal the offered payload field by field; others are empty."""
    for lane in range(LANES):
        if lane in payloads:
            assert edge.out_valid[lane] == 1, "lane %d must be valid" % lane
            assert _lane_view(edge.out_bits, lane, fields) == {
                name: int(payloads[lane][name]) for name in fields[lane]
            }, "lane %d payload mismatch" % lane
        else:
            assert edge.out_valid[lane] == 0, "lane %d must stay empty" % lane


def _assert_model_matches(env, payloads) -> None:
    """The independent model agrees with the same offered history."""
    expected = env.model.snapshot()
    fields = env.egress_fields
    for lane in range(LANES):
        if lane in payloads:
            assert expected.valid[lane] == 1, "model lane %d must be valid" % lane
            assert _lane_view(expected.bits, lane, fields) == {
                name: int(payloads[lane][name]) for name in fields[lane]
            }, "model lane %d payload" % lane
        else:
            assert expected.valid[lane] == 0, "model lane %d must be empty" % lane


def _assert_ready_is_can_acc(edge) -> None:
    expected = expected_can_acc(edge.out_all_fire, edge.out_valid_mask)
    assert edge.in_ready == tuple(expected for _ in range(LANES))


def _mask_of(lanes):
    return sum(1 << lane for lane in lanes)


@pytest.mark.api
@pytest.mark.scenario("SC-ACCEPT-EMPTY")
@pytest.mark.parametrize("count", list(range(LANES + 1)))
def test_accept_lane_count_gradient(pipe_group_connect__env, count):
    """Accept exactly count lanes from empty, then hold/drain and settle.

    Covers accept_lane_count 0..8, the canAcc x accepted-count cross
    (0..8 accept from empty -> canAcc post = 0 for count>0, canAcc=1 for the
    empty edge), the recovery valid-count points 0..8, and the partial-clear
    counts 0..8 on the drain edge.
    """
    env = pipe_group_connect__env
    env.reset()
    lanes = list(range(count))
    payloads = {lane: env.make_payload(lane, 0x1100 + lane) for lane in lanes}
    handles = {lane: env.offer(lane, payload) for lane, payload in payloads.items()}

    env.set_ready(0x00)
    edge = env.step()
    assert edge.out_all_fire == 0
    assert edge.out_valid_mask == _mask_of(lanes)
    assert env.accepted == tuple(handles[lane] for lane in lanes)
    assert env.outstanding == ()
    _assert_egress_matches(edge, payloads, env.egress_fields)
    _assert_model_matches(env, payloads)
    _assert_ready_is_can_acc(edge)
    expected_can = expected_can_acc(edge.out_all_fire, edge.out_valid_mask)
    assert expected_can == (1 if count == 0 else 0)

    # With data held and no new offer, canAcc is 0 while valid remains high:
    # this is the (canAcc=0, accepted=0) cross point.
    if count:
        held = env.step()
        assert held.out_valid_mask == _mask_of(lanes)
        _assert_egress_matches(held, payloads, env.egress_fields)
        _assert_ready_is_can_acc(held)
        assert held.in_ready_mask == 0x00

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    ledger = env.ledger()
    assert ledger["offered"] == count
    assert ledger["accepted"] == count
    assert ledger["cancelled"] == 0
    assert ledger["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("SC-BYPASS-REPLACE")
@pytest.mark.parametrize(
    "new_mask",
    [0x00, 0x01, 0x03, 0x07, 0x0F, 0x1F, 0x3F, 0x7F, 0xFF, 0x55, 0xAA],
)
def test_legal_all_fire_new_valid_gradient(pipe_group_connect__env, new_mask):
    """A legal all-fire replaces 0..8 lanes; old identity never survives.

    Covers bypass_new_valid_mask 0x00/0x55/0xAA/0xFF, replaced count 0..8,
    allfire_level=1, the bypass legality x new-valid cross (legal=1), the
    canAcc x accepted-count cross for canAcc=1, and the post-edge valid counts
    0..8 for the recovery points.
    """
    env = pipe_group_connect__env
    env.reset()
    fields = env.egress_fields

    old = {lane: env.make_payload(lane, 0x2200 + lane) for lane in range(LANES)}
    for lane, payload in old.items():
        env.offer(lane, payload)
    env.set_ready(ALL_READY)
    fill = env.step()
    assert fill.out_all_fire == 0
    assert fill.out_valid_mask == ALL_READY
    _assert_egress_matches(fill, old, fields)
    _assert_model_matches(env, old)

    # Legal all-fire premise: pre-edge egress is full and fully ready.
    premise = env.snapshot
    assert premise.out_valid_mask == ALL_READY
    assert premise.out_ready_mask == ALL_READY

    new_lanes = [lane for lane in range(LANES) if (new_mask >> lane) & 1]
    new = {lane: env.make_payload(lane, 0x2300 + lane) for lane in new_lanes}
    for lane, payload in new.items():
        env.offer(lane, payload)
    env.set_all_fire(1)
    fired = env.step()

    assert fired.out_all_fire == 1
    assert fired.out_valid_mask == new_mask
    assert tuple(record.bits for record in env.accepted[LANES:]) == tuple(
        new[lane] for lane in new_lanes
    )
    assert env.outstanding == ()
    _assert_egress_matches(fired, new, fields)
    _assert_model_matches(env, new)
    _assert_ready_is_can_acc(fired)
    for lane in new_lanes:
        assert fired.out_bits[lane] != old[lane], "old identity must not survive"

    env.set_all_fire(0)
    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    ledger = env.ledger()
    assert ledger["offered"] == LANES + len(new_lanes)
    assert ledger["accepted"] == LANES + len(new_lanes)
    assert ledger["cancelled"] == 0


@pytest.mark.api
@pytest.mark.scenario("SC-LATCH-MULTI")
def test_all_ones_payload_edge_class_and_snapshot_pair(pipe_group_connect__env):
    """Every field of both accepted lanes is all-ones; lane 0 snapshot=1.

    Covers payload_edge_class all_ones and the lane-count(2) x lane0-snapshot(1)
    cross point.  The expected payload is built from the real port widths, not
    from the DUT output.
    """
    env = pipe_group_connect__env
    env.reset()
    fields = env.egress_fields
    lanes = [0, 1]
    payloads = {
        lane: {name: (1 << int(env.lane_widths[lane][name])) - 1 for name in fields[lane]}
        for lane in lanes
    }
    handles = {lane: env.offer(lane, payload) for lane, payload in payloads.items()}

    env.set_ready(0x00)
    edge = env.step()
    assert edge.out_valid_mask == _mask_of(lanes)
    assert env.accepted == tuple(handles[lane] for lane in lanes)
    _assert_egress_matches(edge, payloads, fields)
    _assert_model_matches(env, payloads)
    for lane in lanes:
        for name in fields[lane]:
            full = (1 << int(env.lane_widths[lane][name])) - 1
            assert edge.out_bits[lane][name] == full
    assert edge.out_bits[0]["snapshot"] == 1

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    ledger = env.ledger()
    assert ledger["offered"] == len(lanes)
    assert ledger["accepted"] == len(lanes)
    assert ledger["cancelled"] == 0


@pytest.mark.api
@pytest.mark.parametrize("ready_mask", [0x00, 0x55, 0xAA, 0xFF])
def test_idle_ready_mask_clears_nothing(pipe_group_connect__env, ready_mask):
    """An empty egress clears zero lanes for every canonical ready mask.

    Covers the (mask, cleared=0) drain-cross points for 0x00/0x55/0xAA/0xFF
    after the per-lane clear is computed from the edge-start valid vector.
    """
    env = pipe_group_connect__env
    env.reset()
    assert env.snapshot.out_valid_mask == 0
    env.set_ready(ready_mask)
    edge = env.step()
    assert edge.out_valid_mask == 0
    _assert_ready_is_can_acc(edge)
    assert env.model.snapshot().valid_mask == 0

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle


@pytest.mark.api
@pytest.mark.scenario("SC-PARTIAL-CLEAR")
@pytest.mark.parametrize(
    "ready_mask,held_lanes",
    [
        (0x55, [0, 2]),
        (0x55, [0, 2, 4, 6]),
        (0xAA, [1, 3]),
        (0xAA, [1, 3, 5, 7]),
    ],
)
def test_partial_clear_dual_mask_partial_counts(pipe_group_connect__env, ready_mask, held_lanes):
    """Only the ready-high subset of held lanes clears (dual 0x55/0xAA masks).

    Covers the drain cross points (0x55, cleared 2/4) and (0xAA, cleared 2/4)
    and the corresponding partial_cleared_count bins.  The held payloads are
    compared before the clear; the cleared lanes must read invalid afterwards.
    """
    env = pipe_group_connect__env
    env.reset()
    fields = env.egress_fields
    assert _mask_of(held_lanes) & ~ready_mask == 0, "held lanes must be within mask"

    payloads = {lane: env.make_payload(lane, 0x3100 + lane) for lane in held_lanes}
    for lane, payload in payloads.items():
        env.offer(lane, payload)
    env.set_ready(0x00)
    accepted = env.step()
    assert accepted.out_valid_mask == _mask_of(held_lanes)
    _assert_egress_matches(accepted, payloads, fields)
    _assert_model_matches(env, payloads)

    env.set_ready(ready_mask)
    cleared = env.step()
    assert cleared.out_valid_mask == 0
    _assert_ready_is_can_acc(cleared)
    assert cleared.in_ready_mask == ALL_READY
    empty = env.model.snapshot()
    assert empty.valid_mask == 0

    env.set_ready(ALL_READY)
    env.run_until_idle()
    assert env.is_idle
    ledger = env.ledger()
    assert ledger["offered"] == len(held_lanes)
    assert ledger["accepted"] == len(held_lanes)
    assert ledger["cancelled"] == 0
