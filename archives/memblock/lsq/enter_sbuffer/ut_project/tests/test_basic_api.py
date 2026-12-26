"""Real-DUT basic transaction API functional tests for EnterSbufferQueue.

These tests exercise the public transaction API (Payload, Request, InputOffer,
env.reset/cycle/send/receive/finish) against the registered native
DUTEnterSbufferQueue.  Expected values are fixed answers or properties derived
from the input transactions and the independent software FIFO/credit ledger;
no test reads DUT internal state or builds expected values from actual outputs.
Each test is tagged with the existing verification-spec scenario IDs it
exercises.
"""

from __future__ import annotations

import pytest

from env import DriverTimeoutError
from transactions import InputOffer, Payload, Request


pytestmark = pytest.mark.api


def make_payload(
    addr: int,
    vaddr: int,
    data: int,
    mask: int,
    wline: int,
) -> Payload:
    return Payload(addr=addr, vaddr=vaddr, data=data, mask=mask, wline=wline)


def make_request(uid: int, payload: Payload, *, credit: bool = True) -> Request:
    return Request(uid=uid, payload=payload, credit=credit)


def req_payload(uid: int) -> Payload:
    """Deterministic distinct payload per UID with all five fields populated."""
    return make_payload(
        addr=0x0000_1000_0000 + uid * 0x40,
        vaddr=0x0000_2000_0000 + uid * 0x80,
        data=(0x0102_0304_0506_0708_090A_0B0C_0D0E_0F10 + uid * 0x1111),
        mask=(0x1000 + uid * 0x0101) & 0xFFFF,
        wline=(uid & 1),
    )


def req(uid: int, *, credit: bool = True) -> Request:
    return make_request(uid, req_payload(uid), credit=credit)


async def latest_snapshot(env):
    """Return the immutable pre-edge snapshot captured for the latest cycle."""
    transfer = await env.monitor.recv()
    return transfer.value


@pytest.mark.scenario("S-ADMIT-SINGLE", "S-ORDER-EMPTY")
async def test_minimal_legal_transaction_accept_first_response_and_finish(env):
    """One legal request: accept, first contract response, consume, settle."""
    await env.reset(cycles=1)
    reset_snapshot = await latest_snapshot(env)
    assert reset_snapshot.reset == 1
    assert reset_snapshot.empty == 1
    assert reset_snapshot.out_valid == (0, 0)
    assert reset_snapshot.in_ready == (1, 1)
    assert reset_snapshot.deq_ptr_move == (0, 0)

    idle_snapshot = (await env.cycle(None, ready=(0, 0)), await latest_snapshot(env))[1]
    assert idle_snapshot.reset == 0
    assert idle_snapshot.empty == 1
    assert idle_snapshot.out_valid == (0, 0)
    assert idle_snapshot.in_ready == (1, 1)
    assert idle_snapshot.deq_ptr_move == (0, 0)

    request = req(0)
    offer = InputOffer(lane0=request)
    result = await env.cycle(offer, ready=(0, 0))
    accept_snapshot = await latest_snapshot(env)
    assert accept_snapshot.in_valid == (1, 0)
    assert accept_snapshot.in_ready == (1, 1)
    assert accept_snapshot.in_payload[0] == request.payload
    assert accept_snapshot.out_valid == (0, 0)
    assert result.accepted_lanes == (0,)
    assert result.accepted == (request,)
    assert result.rejected == ()
    # Acceptance is not completion.
    assert env.completed == ()
    assert env.queue_uids == (0,)
    assert env.accepted_uids == (0,)
    assert env.completed_uids == ()

    # First contract response: next pre-edge snapshot reflects the accepted UID
    # on lane 0, with independent expected valid/ready/empty/pulse values.
    await env.cycle(None, ready=(0, 0))
    first_response = await latest_snapshot(env)
    assert first_response.out_valid == (1, 0)
    assert first_response.out_payload[0] == request.payload
    assert first_response.out_ready == (0, 0)
    assert first_response.in_ready == (1, 0)
    assert first_response.deq_ptr_move == (0, 0)
    assert first_response.empty == 0

    transfer = await env.receive(ready=(1, 0), timeout_cycles=2)
    fire_snapshot = await latest_snapshot(env)
    assert fire_snapshot.out_valid == (1, 0)
    assert fire_snapshot.out_ready == (1, 0)
    assert fire_snapshot.out_payload[0] == request.payload
    assert fire_snapshot.deq_ptr_move == (1, 0)
    assert fire_snapshot.in_ready == (1, 1)
    assert fire_snapshot.empty == 0
    assert transfer.lane == 0
    assert transfer.request == request
    assert transfer.payload == request.payload
    assert env.completed_uids == (0,)
    assert env.queue_uids == ()

    await env.cycle(None, ready=(0, 0))
    after_drain = await latest_snapshot(env)
    assert after_drain.empty == 1
    assert after_drain.out_valid == (0, 0)
    assert after_drain.in_ready == (1, 1)
    assert after_drain.deq_ptr_move == (0, 0)

    await env.finish(observe_cycles=1)
    ledger = env.ledger()
    assert ledger["offered"] == 1
    assert ledger["accepted"] == 1
    assert ledger["completed"] == 1
    assert ledger["cancelled"] == 0
    assert ledger["outstanding"] == 0
    assert ledger["checks"] == ledger["passed"]
    assert ledger["checks"] > 0


@pytest.mark.scenario("S-ADMIT-DUAL", "S-ORDER-FIFO")
async def test_dual_lane_accept_and_fifo_order(env):
    """Two legal requests accepted in one cycle emerge in lane order."""
    await env.reset(cycles=1)
    r0, r1 = req(0), req(1)
    result = await env.cycle(InputOffer(lane0=r0, lane1=r1), ready=(0, 0))
    assert result.accepted_lanes == (0, 1)
    assert result.accepted == (r0, r1)
    assert result.rejected == ()
    assert env.queue_uids == (0, 1)
    assert env.completed == ()

    await env.cycle(None, ready=(0, 0))
    first_response = await latest_snapshot(env)
    assert first_response.out_valid == (1, 1)
    assert first_response.out_payload == (r0.payload, r1.payload)
    assert first_response.in_ready == (0, 0)
    assert first_response.deq_ptr_move == (0, 0)
    assert first_response.empty == 0

    await env.cycle(None, ready=(1, 1))
    fire_snapshot = await latest_snapshot(env)
    assert fire_snapshot.out_valid == (1, 1)
    assert fire_snapshot.out_ready == (1, 1)
    assert fire_snapshot.out_payload == (r0.payload, r1.payload)
    assert fire_snapshot.deq_ptr_move == (1, 1)
    assert fire_snapshot.in_ready == (1, 1)
    completed = env.completed
    assert [item.request.uid for item in completed] == [0, 1]
    assert [item.lane for item in completed] == [0, 1]
    assert [item.payload for item in completed] == [r0.payload, r1.payload]
    assert env.queue_uids == ()

    await env.cycle(None, ready=(0, 0))
    after_drain = await latest_snapshot(env)
    assert after_drain.empty == 1
    assert after_drain.out_valid == (0, 0)
    await env.finish()
    assert env.ledger()["completed"] == 2


@pytest.mark.scenario("S-HOLD-BACKPRESSURE", "S-ORDER-COMPACT")
async def test_backpressure_hold_and_lane0_compaction(env):
    """Backpressure keeps both outputs stable; lane0-only fire compacts lane1."""
    await env.reset(cycles=1)
    r0, r1 = req(0), req(1)
    await env.cycle(InputOffer(lane0=r0, lane1=r1), ready=(0, 0))

    for _ in range(2):
        await env.cycle(None, ready=(0, 0))
        held = await latest_snapshot(env)
        assert held.out_valid == (1, 1)
        assert held.out_payload == (r0.payload, r1.payload)
        assert held.deq_ptr_move == (0, 0)
        assert held.empty == 0
    assert env.completed == ()

    await env.cycle(None, ready=(1, 0))
    compact_fire = await latest_snapshot(env)
    assert compact_fire.out_valid == (1, 1)
    assert compact_fire.out_ready == (1, 0)
    assert compact_fire.out_payload == (r0.payload, r1.payload)
    assert compact_fire.deq_ptr_move == (1, 0)
    assert [item.request.uid for item in env.completed] == [0]
    assert env.queue_uids == (1,)

    await env.cycle(None, ready=(0, 0))
    compacted = await latest_snapshot(env)
    assert compacted.out_valid == (1, 0)
    assert compacted.out_payload[0] == r1.payload
    assert compacted.in_ready == (1, 0)
    assert compacted.deq_ptr_move == (0, 0)
    assert compacted.empty == 0

    await env.cycle(None, ready=(1, 0))
    last_fire = await latest_snapshot(env)
    assert last_fire.out_valid == (1, 0)
    assert last_fire.out_payload[0] == r1.payload
    assert last_fire.deq_ptr_move == (1, 0)
    assert [item.request.uid for item in env.completed] == [0, 1]
    assert [item.lane for item in env.completed] == [0, 0]
    assert env.queue_uids == ()

    await env.cycle(None, ready=(0, 0))
    assert (await latest_snapshot(env)).empty == 1
    await env.finish()


@pytest.mark.scenario("S-REUSE-ONE-ONE", "S-ORDER-NO-BYPASS", "S-CREDIT-SAME-CYCLE")
async def test_same_cycle_reuse_no_bypass_and_credit_isolation(env):
    """One-in/one-out reuse shows old payload/credit then new payload/credit."""
    await env.reset(cycles=1)
    old = req(0, credit=True)
    new = req(1, credit=False)
    await env.cycle(InputOffer(lane0=old), ready=(0, 0))
    assert env.queue_uids == (0,)

    result = await env.cycle(InputOffer(lane0=new), ready=(1, 0))
    reuse_snapshot = await latest_snapshot(env)
    assert reuse_snapshot.in_valid == (1, 0)
    assert reuse_snapshot.in_ready == (1, 1)
    assert reuse_snapshot.out_valid == (1, 0)
    assert reuse_snapshot.out_payload[0] == old.payload
    assert reuse_snapshot.out_ready == (1, 0)
    assert reuse_snapshot.deq_ptr_move == (1, 0)
    assert reuse_snapshot.empty == 0
    assert result.accepted_lanes == (0,)
    assert result.accepted == (new,)
    assert [item.request.uid for item in env.completed] == [0]
    assert env.queue_uids == (1,)

    await env.cycle(None, ready=(0, 0))
    next_response = await latest_snapshot(env)
    assert next_response.out_valid == (1, 0)
    assert next_response.out_payload[0] == new.payload
    assert next_response.deq_ptr_move == (0, 0)
    assert next_response.in_ready == (1, 0)
    assert next_response.empty == 0

    await env.cycle(None, ready=(1, 0))
    new_fire = await latest_snapshot(env)
    assert new_fire.out_valid == (1, 0)
    assert new_fire.out_payload[0] == new.payload
    assert new_fire.deq_ptr_move == (0, 0)
    assert [item.request.uid for item in env.completed] == [0, 1]
    assert env.queue_uids == ()

    await env.cycle(None, ready=(0, 0))
    assert (await latest_snapshot(env)).empty == 1
    await env.finish()


@pytest.mark.scenario("S-ADMIT-PARTIAL")
async def test_partial_accept_and_lane0_retry(env):
    """Only lane0 accepts when capacity is one; rejected lane1 retries on lane0."""
    await env.reset(cycles=1)
    r0, r1, r2 = req(0), req(1), req(2)
    await env.cycle(InputOffer(lane0=r0), ready=(0, 0))
    assert env.queue_uids == (0,)

    result = await env.cycle(InputOffer(lane0=r1, lane1=r2), ready=(0, 0))
    partial_snapshot = await latest_snapshot(env)
    assert partial_snapshot.in_valid == (1, 1)
    assert partial_snapshot.in_ready == (1, 0)
    assert partial_snapshot.out_valid == (1, 0)
    assert partial_snapshot.out_payload[0] == r0.payload
    assert result.accepted_lanes == (0,)
    assert result.rejected_lanes == (1,)
    assert result.accepted == (r1,)
    assert result.rejected == (r2,)
    assert env.queue_uids == (0, 1)
    assert 2 in env.offered_uids
    assert 2 not in env.accepted_uids
    assert env.completed == ()

    await env.cycle(None, ready=(1, 0))
    assert [item.request.uid for item in env.completed] == [0]
    assert env.queue_uids == (1,)

    retry = await env.cycle(InputOffer(lane0=r2), ready=(0, 0))
    assert retry.accepted_lanes == (0,)
    assert retry.accepted == (r2,)
    assert env.queue_uids == (1, 2)

    await env.cycle(None, ready=(1, 1))
    drain = await latest_snapshot(env)
    assert drain.out_valid == (1, 1)
    assert drain.out_payload == (r1.payload, r2.payload)
    assert drain.deq_ptr_move == (1, 1)
    assert [item.request.uid for item in env.completed] == [0, 1, 2]
    assert env.queue_uids == ()
    await env.finish()


@pytest.mark.scenario("S-ADMIT-BLOCKED")
async def test_full_queue_blocked_offer_no_accept(env):
    """A full queue with no output fire rejects input until capacity frees."""
    await env.reset(cycles=1)
    r0, r1, r2 = req(0), req(1), req(2)
    await env.cycle(InputOffer(lane0=r0, lane1=r1), ready=(0, 0))
    assert env.queue_uids == (0, 1)

    with pytest.raises(DriverTimeoutError) as excinfo:
        await env.send(InputOffer(lane0=r2), ready=(0, 0), timeout_cycles=2)
    assert "not accepted within 2 cycles" in str(excinfo.value)
    blocked = await latest_snapshot(env)
    assert blocked.in_valid == (1, 0)
    assert blocked.in_ready == (0, 0)
    assert blocked.out_valid == (1, 1)
    assert blocked.out_payload == (r0.payload, r1.payload)
    assert blocked.deq_ptr_move == (0, 0)
    assert env.queue_uids == (0, 1)
    assert env.accepted_uids == (0, 1)
    assert 2 in env.offered_uids
    assert 2 not in env.accepted_uids
    assert env.ledger()["outstanding"] == 2

    await env.cycle(None, ready=(1, 1))
    assert [item.request.uid for item in env.completed] == [0, 1]
    assert env.queue_uids == ()
    await env.finish()


@pytest.mark.scenario("S-RESET-OUTSTANDING", "S-RESET-IDLE")
async def test_reset_cancels_outstanding_and_new_request_completes(env):
    """Reset cancels queued UIDs without pulse; new UID completes normally."""
    await env.reset(cycles=1)
    old0 = req(0, credit=False)
    old1 = req(1, credit=True)
    await env.cycle(InputOffer(lane0=old0, lane1=old1), ready=(0, 0))
    assert env.queue_uids == (0, 1)

    await env.reset(cycles=2)
    reset_snapshot = await latest_snapshot(env)
    assert reset_snapshot.reset == 1
    assert reset_snapshot.empty == 1
    assert reset_snapshot.out_valid == (0, 0)
    assert reset_snapshot.in_ready == (1, 1)
    assert reset_snapshot.deq_ptr_move == (0, 0)
    assert env.queue_uids == ()
    assert env.cancelled_uids == (0, 1)
    assert env.completed == ()
    assert env.ledger()["cancelled"] == 2
    assert env.ledger()["outstanding"] == 0

    await env.cycle(None, ready=(0, 0))
    released = await latest_snapshot(env)
    assert released.reset == 0
    assert released.empty == 1
    assert released.out_valid == (0, 0)
    assert released.in_ready == (1, 1)
    assert released.deq_ptr_move == (0, 0)

    fresh = req(5)
    result = await env.cycle(InputOffer(lane0=fresh), ready=(0, 0))
    assert result.accepted_lanes == (0,)
    assert env.queue_uids == (5,)
    await env.cycle(None, ready=(1, 0))
    assert [item.request.uid for item in env.completed] == [5]
    assert [item.payload for item in env.completed] == [fresh.payload]
    assert env.cancelled_uids == (0, 1)
    assert env.queue_uids == ()
    await env.finish()
    ledger = env.ledger()
    assert ledger["completed"] == 1
    assert ledger["cancelled"] == 2
    assert ledger["outstanding"] == 0


@pytest.mark.scenario("S-CREDIT-PRESERVE", "S-CREDIT-SPLIT-PAIR", "S-CREDIT-ZERO")
async def test_credit_false_and_split_pair_pulses(env):
    """Credit is saved per request; split pair totals one pulse; zero credit none."""
    await env.reset(cycles=1)
    half0 = req(0, credit=False)
    half1 = req(1, credit=True)
    await env.cycle(InputOffer(lane0=half0, lane1=half1), ready=(0, 0))

    await env.cycle(None, ready=(0, 0))
    held = await latest_snapshot(env)
    assert held.out_valid == (1, 1)
    assert held.out_payload == (half0.payload, half1.payload)
    assert held.deq_ptr_move == (0, 0)

    await env.cycle(None, ready=(1, 1))
    split_fire = await latest_snapshot(env)
    assert split_fire.out_valid == (1, 1)
    assert split_fire.out_ready == (1, 1)
    assert split_fire.deq_ptr_move == (0, 1)
    assert split_fire.deq_ptr_move[0] + split_fire.deq_ptr_move[1] == 1
    assert [item.request.uid for item in env.completed] == [0, 1]
    assert env.queue_uids == ()
    await env.finish()

    # A single credit=false request must return once with no pulse at all.
    await env.reset(cycles=1)
    zero = req(2, credit=False)
    await env.cycle(InputOffer(lane0=zero), ready=(0, 0))
    await env.cycle(None, ready=(0, 0))
    zero_held = await latest_snapshot(env)
    assert zero_held.out_valid == (1, 0)
    assert zero_held.deq_ptr_move == (0, 0)
    await env.cycle(None, ready=(1, 0))
    zero_fire = await latest_snapshot(env)
    assert zero_fire.out_valid == (1, 0)
    assert zero_fire.out_ready == (1, 0)
    assert zero_fire.out_payload[0] == zero.payload
    assert zero_fire.deq_ptr_move == (0, 0)
    assert [item.request.uid for item in env.completed] == [0, 1, 2]
    assert env.queue_uids == ()
    await env.finish()


@pytest.mark.scenario("S-IDLE-NOISE")
async def test_idle_noise_no_side_effect(env):
    """Idle cycles and ready toggles do not create state or spurious pulses."""
    await env.reset(cycles=1)
    for ready in ((0, 0), (1, 0), (1, 1), (0, 0)):
        await env.cycle(None, ready=ready)
        idle = await latest_snapshot(env)
        assert idle.in_valid == (0, 0)
        assert idle.in_ready == (1, 1)
        assert idle.out_valid == (0, 0)
        assert idle.deq_ptr_move == (0, 0)
        assert idle.empty == 1
        assert env.queue_uids == ()
        assert env.completed == ()

    r0 = req(0)
    await env.cycle(InputOffer(lane0=r0), ready=(0, 0))
    await env.cycle(None, ready=(0, 0))
    held = await latest_snapshot(env)
    assert held.out_valid == (1, 0)
    assert held.out_payload[0] == r0.payload
    assert held.deq_ptr_move == (0, 0)
    assert held.empty == 0
    await env.cycle(None, ready=(1, 0))
    assert [item.request.uid for item in env.completed] == [0]
    await env.finish()


@pytest.mark.scenario("S-PAYLOAD-WALK", "S-PAYLOAD-ROTATE")
async def test_payload_fields_roundtrip_with_slot_wrap(env):
    """Boundary bit patterns survive slot wrap and compaction field by field."""
    await env.reset(cycles=1)
    all_zero = make_payload(addr=0, vaddr=0, data=0, mask=0, wline=0)
    all_ones = make_payload(
        addr=(1 << 48) - 1,
        vaddr=(1 << 50) - 1,
        data=(1 << 128) - 1,
        mask=(1 << 16) - 1,
        wline=1,
    )
    walking_one = make_payload(
        addr=1 << 47,
        vaddr=1 << 49,
        data=1 << 127,
        mask=1 << 15,
        wline=1,
    )
    walking_zero = make_payload(
        addr=((1 << 48) - 1) ^ 1,
        vaddr=((1 << 50) - 1) ^ 1,
        data=((1 << 128) - 1) ^ 1,
        mask=((1 << 16) - 1) ^ 1,
        wline=0,
    )
    r0 = make_request(0, all_zero, credit=False)
    r1 = make_request(1, all_ones, credit=True)
    # lane1 credit is fixed true by contract; walking_zero with credit=false
    # is placed on lane0 and walking_one on lane1.
    r2 = make_request(2, walking_zero, credit=False)
    r3 = make_request(3, walking_one, credit=True)

    await env.cycle(InputOffer(lane0=r0, lane1=r1), ready=(0, 0))
    await env.cycle(None, ready=(0, 0))
    first = await latest_snapshot(env)
    assert first.out_valid == (1, 1)
    assert first.out_payload == (all_zero, all_ones)

    await env.cycle(None, ready=(1, 0))
    assert [item.payload for item in env.completed] == [all_zero]
    await env.cycle(None, ready=(0, 0))
    compacted = await latest_snapshot(env)
    assert compacted.out_valid == (1, 0)
    assert compacted.out_payload[0] == all_ones
    await env.cycle(None, ready=(1, 0))
    assert [item.payload for item in env.completed] == [all_zero, all_ones]
    assert env.queue_uids == ()

    await env.cycle(InputOffer(lane0=r2, lane1=r3), ready=(0, 0))
    await env.cycle(None, ready=(0, 0))
    second = await latest_snapshot(env)
    assert second.out_valid == (1, 1)
    assert second.out_payload == (walking_zero, walking_one)
    await env.cycle(None, ready=(1, 1))
    fire = await latest_snapshot(env)
    assert fire.deq_ptr_move == (0, 1)
    assert [item.payload for item in env.completed] == [
        all_zero,
        all_ones,
        walking_zero,
        walking_one,
    ]
    assert env.queue_uids == ()
    await env.cycle(None, ready=(0, 0))
    assert (await latest_snapshot(env)).empty == 1
    await env.finish()


@pytest.mark.scenario("S-REUSE-TWO-ONE", "S-REUSE-FULL", "S-ADMIT-READY")
async def test_full_queue_one_fire_compaction_with_new_input(env):
    """n=2, d=1, one new input: ready0 only, compact old second, append new."""
    await env.reset(cycles=1)
    r0, r1, r2 = req(0), req(1), req(2)
    await env.cycle(InputOffer(lane0=r0, lane1=r1), ready=(0, 0))
    assert env.queue_uids == (0, 1)

    result = await env.cycle(InputOffer(lane0=r2), ready=(1, 0))
    reuse = await latest_snapshot(env)
    assert reuse.in_valid == (1, 0)
    assert reuse.in_ready == (1, 0)
    assert reuse.out_valid == (1, 1)
    assert reuse.out_ready == (1, 0)
    assert reuse.out_payload == (r0.payload, r1.payload)
    assert reuse.deq_ptr_move == (1, 0)
    assert reuse.empty == 0
    assert result.accepted_lanes == (0,)
    assert result.accepted == (r2,)
    assert [item.request.uid for item in env.completed] == [0]
    assert env.queue_uids == (1, 2)

    await env.cycle(None, ready=(0, 0))
    next_state = await latest_snapshot(env)
    assert next_state.out_valid == (1, 1)
    assert next_state.out_payload == (r1.payload, r2.payload)
    assert next_state.in_ready == (0, 0)
    assert next_state.deq_ptr_move == (0, 0)
    assert next_state.empty == 0

    await env.cycle(None, ready=(1, 1))
    drain = await latest_snapshot(env)
    assert drain.out_payload == (r1.payload, r2.payload)
    assert drain.deq_ptr_move == (1, 1)
    assert [item.request.uid for item in env.completed] == [0, 1, 2]
    assert env.queue_uids == ()
    await env.finish()


@pytest.mark.scenario("S-REUSE-TWO-TWO", "S-REUSE-FULL", "S-ADMIT-READY")
async def test_full_queue_two_fire_two_input_reuse(env):
    """n=2, d=2, two new inputs: both ready, old outputs only, new after edge."""
    await env.reset(cycles=1)
    r0, r1, r2, r3 = req(0), req(1), req(2), req(3)
    await env.cycle(InputOffer(lane0=r0, lane1=r1), ready=(0, 0))
    assert env.queue_uids == (0, 1)

    result = await env.cycle(InputOffer(lane0=r2, lane1=r3), ready=(1, 1))
    reuse = await latest_snapshot(env)
    assert reuse.in_valid == (1, 1)
    assert reuse.in_ready == (1, 1)
    assert reuse.out_valid == (1, 1)
    assert reuse.out_ready == (1, 1)
    assert reuse.out_payload == (r0.payload, r1.payload)
    assert reuse.deq_ptr_move == (1, 1)
    assert reuse.empty == 0
    assert result.accepted_lanes == (0, 1)
    assert result.accepted == (r2, r3)
    assert [item.request.uid for item in env.completed] == [0, 1]
    assert env.queue_uids == (2, 3)

    await env.cycle(None, ready=(0, 0))
    next_state = await latest_snapshot(env)
    assert next_state.out_valid == (1, 1)
    assert next_state.out_payload == (r2.payload, r3.payload)
    assert next_state.in_ready == (0, 0)
    assert next_state.deq_ptr_move == (0, 0)
    assert next_state.empty == 0

    await env.cycle(None, ready=(1, 1))
    drain = await latest_snapshot(env)
    assert drain.out_payload == (r2.payload, r3.payload)
    assert drain.deq_ptr_move == (1, 1)
    assert [item.request.uid for item in env.completed] == [0, 1, 2, 3]
    assert env.queue_uids == ()
    await env.cycle(None, ready=(0, 0))
    assert (await latest_snapshot(env)).empty == 1
    await env.finish()


@pytest.mark.scenario("S-REUSE-ONE-TWO")
async def test_one_fire_two_input_reuse(env):
    """n=1, d=1, two new inputs: both ready, old consumed, new pair queued."""
    await env.reset(cycles=1)
    r0, r1, r2 = req(0), req(1), req(2)
    await env.cycle(InputOffer(lane0=r0), ready=(0, 0))
    assert env.queue_uids == (0,)

    result = await env.cycle(InputOffer(lane0=r1, lane1=r2), ready=(1, 0))
    reuse = await latest_snapshot(env)
    assert reuse.in_valid == (1, 1)
    assert reuse.in_ready == (1, 1)
    assert reuse.out_valid == (1, 0)
    assert reuse.out_ready == (1, 0)
    assert reuse.out_payload[0] == r0.payload
    assert reuse.deq_ptr_move == (1, 0)
    assert reuse.empty == 0
    assert result.accepted_lanes == (0, 1)
    assert result.accepted == (r1, r2)
    assert [item.request.uid for item in env.completed] == [0]
    assert env.queue_uids == (1, 2)

    await env.cycle(None, ready=(0, 0))
    next_state = await latest_snapshot(env)
    assert next_state.out_valid == (1, 1)
    assert next_state.out_payload == (r1.payload, r2.payload)
    assert next_state.in_ready == (0, 0)

    await env.cycle(None, ready=(1, 1))
    assert [item.request.uid for item in env.completed] == [0, 1, 2]
    assert env.queue_uids == ()
    await env.finish()


@pytest.mark.scenario("S-CREDIT-SAME-CYCLE", "S-REUSE-ONE-ONE")
async def test_same_cycle_reuse_old_false_new_true_credit(env):
    """Old credit=false and new credit=true isolate on the reuse boundary."""
    await env.reset(cycles=1)
    old = req(0, credit=False)
    new = req(1, credit=True)
    await env.cycle(InputOffer(lane0=old), ready=(0, 0))
    assert env.queue_uids == (0,)

    result = await env.cycle(InputOffer(lane0=new), ready=(1, 0))
    reuse_snapshot = await latest_snapshot(env)
    assert reuse_snapshot.in_valid == (1, 0)
    assert reuse_snapshot.in_ready == (1, 1)
    assert reuse_snapshot.out_valid == (1, 0)
    assert reuse_snapshot.out_payload[0] == old.payload
    assert reuse_snapshot.out_ready == (1, 0)
    # Old request credit is false: no pulse on the reuse cycle.
    assert reuse_snapshot.deq_ptr_move == (0, 0)
    assert result.accepted == (new,)
    assert [item.request.uid for item in env.completed] == [0]
    assert env.queue_uids == (1,)

    await env.cycle(None, ready=(0, 0))
    next_response = await latest_snapshot(env)
    assert next_response.out_valid == (1, 0)
    assert next_response.out_payload[0] == new.payload
    assert next_response.deq_ptr_move == (0, 0)

    await env.cycle(None, ready=(1, 0))
    fire_snapshot = await latest_snapshot(env)
    assert fire_snapshot.out_valid == (1, 0)
    assert fire_snapshot.out_payload[0] == new.payload
    # New request credit is true: pulse appears only on its own fire cycle.
    assert fire_snapshot.deq_ptr_move == (1, 0)
    assert [item.request.uid for item in env.completed] == [0, 1]
    assert env.queue_uids == ()
    await env.cycle(None, ready=(0, 0))
    assert (await latest_snapshot(env)).empty == 1
    await env.finish()


@pytest.mark.scenario("S-HOLD-BACKPRESSURE")
async def test_backpressure_three_plus_cycles_single_and_dual(env):
    """Single and dual entries held for three-plus cycles stay stable and drain."""
    await env.reset(cycles=1)
    single = req(0)
    await env.cycle(InputOffer(lane0=single), ready=(0, 0))
    for _ in range(3):
        await env.cycle(None, ready=(0, 0))
        held = await latest_snapshot(env)
        assert held.out_valid == (1, 0)
        assert held.out_payload[0] == single.payload
        assert held.deq_ptr_move == (0, 0)
        assert held.empty == 0
        assert env.completed == ()
    await env.cycle(None, ready=(1, 0))
    single_fire = await latest_snapshot(env)
    assert single_fire.out_valid == (1, 0)
    assert single_fire.out_payload[0] == single.payload
    assert single_fire.deq_ptr_move == (1, 0)
    assert [item.request.uid for item in env.completed] == [0]
    assert env.queue_uids == ()
    await env.cycle(None, ready=(0, 0))
    assert (await latest_snapshot(env)).empty == 1

    r1, r2 = req(1), req(2)
    await env.cycle(InputOffer(lane0=r1, lane1=r2), ready=(0, 0))
    for _ in range(3):
        await env.cycle(None, ready=(0, 0))
        held_dual = await latest_snapshot(env)
        assert held_dual.out_valid == (1, 1)
        assert held_dual.out_payload == (r1.payload, r2.payload)
        assert held_dual.deq_ptr_move == (0, 0)
        assert held_dual.empty == 0
    await env.cycle(None, ready=(1, 0))
    compact_fire = await latest_snapshot(env)
    assert compact_fire.out_valid == (1, 1)
    assert compact_fire.out_payload == (r1.payload, r2.payload)
    assert compact_fire.deq_ptr_move == (1, 0)
    assert [item.request.uid for item in env.completed] == [0, 1]
    assert env.queue_uids == (2,)
    await env.cycle(None, ready=(0, 0))
    compacted = await latest_snapshot(env)
    assert compacted.out_valid == (1, 0)
    assert compacted.out_payload[0] == r2.payload
    await env.cycle(None, ready=(1, 0))
    last_fire = await latest_snapshot(env)
    assert last_fire.out_payload[0] == r2.payload
    assert last_fire.deq_ptr_move == (1, 0)
    assert [item.request.uid for item in env.completed] == [0, 1, 2]
    assert env.queue_uids == ()
    await env.cycle(None, ready=(0, 0))
    assert (await latest_snapshot(env)).empty == 1
    await env.finish()


@pytest.mark.scenario("S-IDLE-NOISE")
async def test_idle_payload_noise_with_valid_low(env):
    """Disabled-input payload/ready noise has no side effect, then txn works."""
    await env.reset(cycles=1)
    noise_a = make_payload(
        addr=0x0000_AAAA_5555,
        vaddr=0x0001_5555_AAAA,
        data=0x0F0F_0F0F_0F0F_0F0F_0F0F_0F0F_0F0F_0F0F,
        mask=0xA5A5,
        wline=1,
    )
    noise_b = make_payload(
        addr=0x0000_5555_AAAA,
        vaddr=0x0002_AAAA_5555,
        data=0xF0F0_F0F0_F0F0_F0F0_F0F0_F0F0_F0F0_F0F0,
        mask=0x5A5A,
        wline=0,
    )
    for payload_pair, ready in (
        ((noise_a, noise_b), (0, 0)),
        ((noise_b, noise_a), (1, 0)),
        ((noise_a, noise_b), (1, 1)),
        ((noise_b, noise_a), (0, 0)),
    ):
        await env.idle_noise(payload_pair[0], payload_pair[1], ready=ready)
        idle = await latest_snapshot(env)
        assert idle.in_valid == (0, 0)
        assert idle.in_payload == payload_pair
        assert idle.in_ready == (1, 1)
        assert idle.out_valid == (0, 0)
        assert idle.deq_ptr_move == (0, 0)
        assert idle.empty == 1
        assert env.queue_uids == ()
        assert env.completed == ()

    first = req(0)
    await env.cycle(InputOffer(lane0=first), ready=(0, 0))
    await env.cycle(None, ready=(0, 0))
    held = await latest_snapshot(env)
    assert held.out_valid == (1, 0)
    assert held.out_payload[0] == first.payload
    await env.idle_noise(noise_a, noise_b, ready=(0, 0))
    noise_held = await latest_snapshot(env)
    assert noise_held.in_valid == (0, 0)
    assert noise_held.in_payload == (noise_a, noise_b)
    assert noise_held.out_valid == (1, 0)
    assert noise_held.out_payload[0] == first.payload
    assert noise_held.deq_ptr_move == (0, 0)
    assert noise_held.empty == 0
    assert env.queue_uids == (0,)

    await env.cycle(None, ready=(1, 0))
    second = req(1)
    await env.cycle(InputOffer(lane0=second), ready=(0, 0))
    await env.cycle(None, ready=(1, 0))
    assert [item.request.uid for item in env.completed] == [0, 1]
    assert env.queue_uids == ()
    await env.cycle(None, ready=(0, 0))
    assert (await latest_snapshot(env)).empty == 1
    await env.finish()
