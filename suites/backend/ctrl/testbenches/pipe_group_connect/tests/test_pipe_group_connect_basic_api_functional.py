"""Real-native functional scenarios for the PipeGroupConnect transaction API.

These cases exercise the base accept/response/settle API against the real
Verilator DUT.  They only call environment methods (env.reset, env.offer,
env.set_ready, env.set_all_fire, env.step, env.run_until_idle); no test writes
a physical pin and no test calls dut.Step itself, so env.step stays the single
promoter.

Every case states four independent facts:

* acceptance: the per-lane accepted ledger plus the same-cycle ingress ready,
  compared with expected_can_acc (the P-ACCEPT formula) instead of with the
  ready that was just observed;
* the first contract response: env.first_response lane/cycle, predicted from
  the offered lane set and the pre-step cycle counter;
* independent expected data: the offered payload (a fixed legal answer) and
  env.model; the DUT output is never used to build an expectation;
* bounded completion: run_until_idle / is_idle / outstanding and the
  offered/accepted/cancelled ledger.

Scenario identifiers are the active ones of
docs/spec/verification/PipeGroupConnect.md; none is invented here.
"""
from __future__ import annotations

import pytest

from suites.backend.ctrl.testbenches.pipe_group_connect.env.model import expected_can_acc

pytestmark = [pytest.mark.api]

LANES = 8
ALL_READY = 0xFF


def _assert_ready_is_can_acc(edge) -> None:
    """O1: every ingress ready equals the same-cycle canAcc formula."""
    expected = expected_can_acc(edge.out_all_fire, edge.out_valid_mask)
    assert edge.in_ready_mask == (ALL_READY if expected else 0x00)
    assert edge.in_ready == tuple(expected for _ in range(LANES))


def _assert_egress(edge, active) -> None:
    """Offered lanes carry exactly their offered payload; all others are empty."""
    for lane in range(LANES):
        if lane in active:
            assert edge.out_valid[lane] == 1, "lane %d must be valid" % lane
            assert edge.out_bits[lane] == active[lane], "lane %d payload" % lane
        else:
            assert edge.out_valid[lane] == 0, "lane %d must stay empty" % lane


def _assert_model_egress(env, active) -> None:
    """The independent model agrees with the same offered history."""
    expected = env.model.snapshot()
    for lane in range(LANES):
        assert expected.valid[lane] == (1 if lane in active else 0)
        if lane in active:
            assert dict(expected.bits[lane]) == dict(active[lane])


def _assert_settled(env, *, offered: int, accepted: int, lanes) -> None:
    """Bounded completion: no outstanding request and a balanced ledger."""
    assert env.is_idle
    assert env.outstanding == ()
    ledger = env.ledger()
    assert ledger["offered"] == offered
    assert ledger["accepted"] == accepted
    assert ledger["cancelled"] == 0
    assert ledger["outstanding"] == 0
    assert ledger["accepted_lanes"] == tuple(lanes)


@pytest.mark.scenario("SC-ACCEPT-EMPTY")
def test_empty_history_accepts_all_lanes_and_reports_first_response(pipe_group_connect__env):
    """Empty egress: canAcc=1 for all eight lanes; one edge accepts all."""
    env = pipe_group_connect__env
    env.reset()
    idle = env.snapshot
    assert idle.out_valid_mask == 0x00
    assert idle.out_all_fire == 0
    assert idle.in_ready == (1,) * LANES
    _assert_ready_is_can_acc(idle)

    payloads = {lane: env.make_payload(lane, 0x10 + lane) for lane in range(LANES)}
    handles = {lane: env.offer(lane, payloads[lane]) for lane in range(LANES)}
    assert env.outstanding == tuple(handles[lane] for lane in range(LANES))
    assert env.first_response is None

    cycle_before = env.cycle
    env.set_ready(0x00)
    edge = env.step()

    # Acceptance ledger: exactly the eight offered records, in lane order.
    assert env.accepted == tuple(handles[lane] for lane in range(LANES))
    assert env.outstanding == ()
    assert edge.out_all_fire == 0
    # The capture is post-edge: the just-accepted entries fill egress, so the
    # same-cycle canAcc -- and therefore every ready -- is 0.
    _assert_ready_is_can_acc(edge)
    assert edge.in_ready_mask == 0x00

    # Independent expected: offered payload plus the model, not the DUT value.
    _assert_egress(edge, payloads)
    _assert_model_egress(env, payloads)

    response = env.first_response
    assert response is not None
    assert response.lane == 0
    assert response.cycle == cycle_before + 1
    assert env.ledger()["first_response"] == response

    env.run_until_idle()
    _assert_settled(env, offered=LANES, accepted=LANES,
                    lanes=tuple(range(LANES)))


@pytest.mark.scenario("SC-ACCEPT-BLOCKED")
def test_occupied_history_blocks_new_acceptances(pipe_group_connect__env):
    """One held entry makes canAcc=0 for two consecutive edges."""
    env = pipe_group_connect__env
    env.reset()
    held_payload = env.make_payload(0, 0x21)
    held = env.offer(0, held_payload)
    env.set_ready(0x00)
    accept_cycle = env.cycle + 1
    edge = env.step()
    assert env.accepted == (held,)
    assert edge.out_all_fire == 0
    assert edge.out_valid_mask == 0x01
    _assert_ready_is_can_acc(edge)
    response = env.first_response
    assert response is not None
    assert response.lane == 0
    assert response.cycle == accept_cycle

    # A new request on the occupied lane and one on an idle lane: both legal
    # offers, but the group cannot accept while any egress entry is pending.
    blocked_payloads = {0: env.make_payload(0, 0x22), 3: env.make_payload(3, 0x23)}
    blocked = {lane: env.offer(lane, payload) for lane, payload in blocked_payloads.items()}
    assert env.outstanding == (blocked[0], blocked[3])

    for _ in range(2):
        edge = env.step()
        assert edge.out_all_fire == 0
        assert edge.out_valid_mask == 0x01
        assert edge.in_ready == (0,) * LANES
        _assert_ready_is_can_acc(edge)
        # No new acceptance; the held entry keeps its own payload.
        assert env.accepted == (held,)
        assert env.outstanding == (blocked[0], blocked[3])
        assert edge.out_bits[0] == held_payload
        _assert_model_egress(env, {0: held_payload})

    # Drain the held entry with the consumer ready; the blocked offers are
    # only accepted after the group becomes empty again.
    env.set_ready(ALL_READY)
    env.run_until_idle()
    _assert_settled(env, offered=3, accepted=3, lanes=(0, 0, 3))


@pytest.mark.scenario("SC-ACCEPT-FULL-LEGAL")
def test_legal_all_fire_cycle_restores_group_acceptance(pipe_group_connect__env):
    """A legal io_outAllFire raises canAcc even though egress is full."""
    env = pipe_group_connect__env
    env.reset()
    old_payloads = {lane: env.make_payload(lane, 0x30 + lane) for lane in range(LANES)}
    old = {lane: env.offer(lane, old_payloads[lane]) for lane in range(LANES)}
    env.set_ready(ALL_READY)
    fill_cycle = env.cycle + 1
    fill = env.step()
    assert env.accepted == tuple(old[lane] for lane in range(LANES))
    assert fill.out_valid_mask == ALL_READY
    assert fill.out_all_fire == 0
    _assert_ready_is_can_acc(fill)
    assert fill.in_ready == (0,) * LANES
    first = env.first_response
    assert first is not None
    assert first.lane == 0
    assert first.cycle == fill_cycle

    # Legal premise for the next edge: all eight egress lanes are valid and
    # the consumer holds every ready high (checked on the pre-edge snapshot).
    premise = env.snapshot
    assert premise.out_valid_mask == ALL_READY
    assert premise.out_ready_mask == ALL_READY

    new_payloads = {0: env.make_payload(0, 0x40), 5: env.make_payload(5, 0x45)}
    new = {lane: env.offer(lane, payload) for lane, payload in new_payloads.items()}
    env.set_all_fire(1)
    fired = env.step()

    assert fired.out_all_fire == 1
    # Only the offered subset entered; this scene judges canAcc/ready and the
    # acceptance count, payload replacement belongs to SC-BYPASS-REPLACE.
    assert env.accepted[LANES:] == (new[0], new[5])
    assert len(env.accepted) == LANES + 2
    assert env.outstanding == ()
    assert fired.out_valid_mask == 0x21
    # Full egress and a legal all-fire: every ready must still read 1.  An
    # oracle that only looks at "egress empty" would answer 0 here.
    _assert_ready_is_can_acc(fired)
    assert fired.in_ready == (1,) * LANES

    env.set_all_fire(0)
    env.run_until_idle()
    _assert_settled(env, offered=LANES + 2, accepted=LANES + 2,
                    lanes=tuple(range(LANES)) + (0, 5))


@pytest.mark.scenario("SC-BYPASS-REPLACE")
def test_all_fire_replaces_old_payload_with_the_new_one(pipe_group_connect__env):
    """Same-cycle completion replaces the old entry; no old marker survives."""
    env = pipe_group_connect__env
    env.reset()
    old_payloads = {lane: env.make_payload(lane, 0x50 + lane) for lane in range(LANES)}
    for lane in range(LANES):
        env.offer(lane, old_payloads[lane])
    env.set_ready(ALL_READY)
    env.step()

    new_payloads = {0: env.make_payload(0, 0x60), 5: env.make_payload(5, 0x65)}
    for lane, payload in new_payloads.items():
        assert payload != old_payloads[lane], "new identity must differ"
        env.offer(lane, payload)
    env.set_all_fire(1)
    fired = env.step()

    assert fired.out_all_fire == 1
    assert fired.out_valid_mask == 0x21
    _assert_egress(fired, new_payloads)
    _assert_model_egress(env, new_payloads)
    for lane, payload in new_payloads.items():
        assert fired.out_bits[lane] != old_payloads[lane]

    env.set_all_fire(0)
    env.run_until_idle()
    _assert_settled(env, offered=LANES + 2, accepted=LANES + 2,
                    lanes=tuple(range(LANES)) + (0, 5))


@pytest.mark.scenario("SC-DRAIN-HOLD")
def test_backpressure_holds_a_single_lane_until_ready(pipe_group_connect__env):
    """valid/bits stay identical on every backpressured edge, then clear."""
    env = pipe_group_connect__env
    env.reset()
    payload = env.make_payload(2, 0x71)
    handle = env.offer(2, payload)
    env.set_ready(0x00)
    accept_cycle = env.cycle + 1
    edge = env.step()
    assert env.accepted == (handle,)
    assert edge.out_valid_mask == 0x04
    response = env.first_response
    assert response is not None
    assert response.lane == 2
    assert response.cycle == accept_cycle

    for _ in range(3):
        edge = env.step()
        assert edge.out_valid_mask == 0x04
        assert edge.out_bits[2] == payload
        assert edge.out_all_fire == 0
        _assert_ready_is_can_acc(edge)
        assert edge.in_ready == (0,) * LANES
        assert env.accepted == (handle,)
        assert env.outstanding == ()
        _assert_model_egress(env, {2: payload})

    # The completing edge: valid was high and ready is now high.
    env.set_ready(0x04)
    edge = env.step()
    assert edge.out_valid_mask == 0x00
    _assert_ready_is_can_acc(edge)

    # One more idle edge: no duplicated or late response appears.
    edge = env.step()
    assert edge.out_valid_mask == 0x00
    _assert_settled(env, offered=1, accepted=1, lanes=(2,))


@pytest.mark.scenario("SC-DRAIN-HOLD")
def test_backpressure_holds_multiple_lanes_and_clears_one_at_a_time(pipe_group_connect__env):
    """Two held lanes survive backpressure; only the ready lane clears."""
    env = pipe_group_connect__env
    env.reset()
    payloads = {1: env.make_payload(1, 0x81), 6: env.make_payload(6, 0x86)}
    handles = {lane: env.offer(lane, payload) for lane, payload in payloads.items()}
    env.set_ready(0x00)
    edge = env.step()
    assert env.accepted == (handles[1], handles[6])
    assert edge.out_valid_mask == 0x42
    _assert_ready_is_can_acc(edge)

    for _ in range(2):
        edge = env.step()
        assert edge.out_valid_mask == 0x42
        assert edge.out_valid[1] == 1
        assert edge.out_valid[6] == 1
        assert edge.out_bits[1] == payloads[1]
        assert edge.out_bits[6] == payloads[6]
        assert edge.in_ready == (0,) * LANES
        _assert_model_egress(env, payloads)

    # Release lane 1 only: lane 6 must keep valid and payload.
    env.set_ready(0x02)
    edge = env.step()
    assert edge.out_valid_mask == 0x40
    assert edge.out_bits[6] == payloads[6]
    _assert_ready_is_can_acc(edge)
    _assert_model_egress(env, {6: payloads[6]})

    env.set_ready(0x40)
    edge = env.step()
    assert edge.out_valid_mask == 0x00
    _assert_ready_is_can_acc(edge)

    env.run_until_idle()
    _assert_settled(env, offered=2, accepted=2, lanes=(1, 6))
