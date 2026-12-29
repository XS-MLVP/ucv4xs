"""Run the verification contract's basic transaction cases on native RTL."""

import pytest

from suites.cache.l2.testbenches.spec_miss_a_buffer.transactions import (
    NO_RESOLVES,
    Enqueue,
    Offer,
    Payload,
    RemoteAccept,
    Reservation,
    Resolve,
    RoutedCandidate,
    S2Allocation,
)


# Verification spec, "基础事务 API 与定向验证输入": a load with Grow=NtoT,
# free MSHR/ID 3, byte vaddr 0x100, alias 0, and unrestricted prefetch.
# MissQueue.scala:302–341, 1700–1708 and CustomL1L2Fabric.scala:137–159
# give the fixed ten fields, including channel 0's full eight-bit TL source.
LOAD_PAYLOAD = Payload(
    opcode=6, param=1, size=6, source=0x43, address=0x80000100,
    req_source=2, alias=0, vaddr=4, need_hint=True, corrupt=False,
)
LOCAL_KEY = Reservation(owner=1, reservation_id=3)
NO_NOTICE = (False, False, False)
LOCAL_NOTICE = (False, True, False)
DELIVERY_BUDGET = 8
QUIET_WINDOW = 3


def _allocation(key, address, *, cancelled=False):
    """Model an exact new S2 allocation, optionally cancelled by the producer."""
    return S2Allocation(
        reservation=key, address=address, alias=0, valid=True, speculative=True,
        target_available=True, rejected=False, existing_or_merge=False,
        conflict_winner=True, wbq_blocked=False, cancelled=cancelled, wfi=False,
    )


def _check_stopped(result):
    assert result.sample.deq_ready is False
    assert result.sample.deq_fire is False
    assert result.delivered is None
    # Check the first and every later valid sample without imposing a
    # launch edge or a precise valid-hold policy (OPEN-INTENT-01).
    if result.sample.deq is not None:
        assert result.sample.deq == LOAD_PAYLOAD


async def _accept(spec_miss_a_buffer_env, offer, *, remote_accepts=()):
    result = await spec_miss_a_buffer_env.cycle(offer=offer, must_accept=True, remote_accepts=remote_accepts)
    assert result.sample.enq_fire
    assert result.accepted == offer.uid
    assert result.sample.enq == offer.enq
    assert result.sample.enq.payload == LOAD_PAYLOAD
    assert result.sample.resolve == NO_RESOLVES
    assert result.sample.notice == NO_NOTICE
    _check_stopped(result)
    return result.sample.edge


async def _accept_candidate(spec_miss_a_buffer_env, uid, *, remote_accepts=()):
    offer = Offer(uid, Enqueue(LOAD_PAYLOAD, True, False, LOCAL_KEY))
    accepted_edge = await _accept(spec_miss_a_buffer_env, offer, remote_accepts=remote_accepts)
    assert spec_miss_a_buffer_env.status(uid) == "pending"
    return accepted_edge


def _check_resolution(result, accepted_edge, expected_slots, expected_notice):
    assert result.sample.edge == accepted_edge + 1
    assert result.sample.resolve == expected_slots
    assert result.sample.notice == expected_notice
    assert result.accepted is None
    assert result.sample.enq_fire is False


async def _hold_authorized(spec_miss_a_buffer_env, uid):
    for _ in range(2):
        held = await spec_miss_a_buffer_env.cycle(ready=False)
        _check_stopped(held)
        assert held.sample.resolve == NO_RESOLVES
        assert held.sample.notice == NO_NOTICE
        assert spec_miss_a_buffer_env.status(uid) == "eligible"


async def _deliver_and_finish(spec_miss_a_buffer_env, uid):
    # Consume the first valid sample after enabling ready. The watchdog is a
    # test budget. OPEN-WAIT-01 tracks the system progress guarantee.
    for _ in range(DELIVERY_BUDGET):
        result = await spec_miss_a_buffer_env.cycle(ready=True)
        assert result.sample.resolve == NO_RESOLVES
        assert result.sample.notice == NO_NOTICE
        assert result.accepted is None
        if result.sample.deq is not None:
            assert result.sample.deq_fire
            assert result.sample.deq == LOAD_PAYLOAD
            assert result.delivered == uid
            break
        assert result.delivered is None
    else:
        pytest.fail(f"{uid}: no valid load within {DELIVERY_BUDGET} ready cycles")

    assert spec_miss_a_buffer_env.status(uid) == "delivered"
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=QUIET_WINDOW)
    assert spec_miss_a_buffer_env.status(uid) == "delivered"


@pytest.mark.api
@pytest.mark.scenario("S-WINNER", "S-HEAD")
async def test_ordinary_load(spec_miss_a_buffer_env):
    uid = "ordinary-load"
    offer = Offer(uid, Enqueue(LOAD_PAYLOAD, False, True, Reservation(0, 0)))
    await _accept(spec_miss_a_buffer_env, offer)
    assert spec_miss_a_buffer_env.status(uid) == "eligible"
    await _deliver_and_finish(spec_miss_a_buffer_env, uid)


@pytest.mark.api
@pytest.mark.scenario(
    "S-CANDIDATE-ACCEPT", "S-CANDIDATE-PAYLOAD", "S-IDENTITY",
    "S-PRODUCER-RESOLVE", "S-RESOLVE", "S-COMMIT-BACKPRESSURE",
)
async def test_authorized_candidate_survives_backpressure(spec_miss_a_buffer_env):
    uid = "authorized-load"
    accepted_edge = await _accept_candidate(spec_miss_a_buffer_env, uid)
    local_s2 = _allocation(LOCAL_KEY, LOAD_PAYLOAD.address)

    result = await spec_miss_a_buffer_env.cycle(allocations=(None, local_s2, None), ready=False)
    _check_resolution(
        result, accepted_edge,
        (NO_RESOLVES[0], Resolve(True, 3, True), NO_RESOLVES[2]), LOCAL_NOTICE,
    )
    _check_stopped(result)
    assert result.cancelled is None
    assert spec_miss_a_buffer_env.status(uid) == "eligible"
    await _hold_authorized(spec_miss_a_buffer_env, uid)
    await _deliver_and_finish(spec_miss_a_buffer_env, uid)


@pytest.mark.api
@pytest.mark.scenario("S-PRODUCER-RESOLVE", "S-RESOLVE", "S-HEAD", "S-COMMIT-NOTIFY")
async def test_cancelled_candidate_has_no_delivery(spec_miss_a_buffer_env):
    uid = "cancelled-load"
    accepted_edge = await _accept_candidate(spec_miss_a_buffer_env, uid)
    local_s2 = _allocation(LOCAL_KEY, LOAD_PAYLOAD.address, cancelled=True)

    result = await spec_miss_a_buffer_env.cycle(allocations=(None, local_s2, None), ready=True)
    _check_resolution(
        result, accepted_edge,
        (NO_RESOLVES[0], Resolve(True, 3, False), NO_RESOLVES[2]), NO_NOTICE,
    )
    assert result.cancelled == uid
    assert result.sample.deq is None
    assert result.sample.deq_fire is False
    assert result.delivered is None
    assert spec_miss_a_buffer_env.status(uid) == "cancelled"

    # Keep ready high and observe all channels after the one-edge cancellation.
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=QUIET_WINDOW)
    assert spec_miss_a_buffer_env.status(uid) == "cancelled"


@pytest.mark.api
@pytest.mark.scenario("S-CROSS-SLICE", "S-COMMIT-NOTIFY")
async def test_remote_authorization_has_no_local_match(spec_miss_a_buffer_env):
    uid = "local-load-with-peer"
    # The slice-3 ingress is explicit producer-model history. Only the
    # slice-0 handshake and the local effects of the broadcast are observed.
    peer = RoutedCandidate(
        edge=spec_miss_a_buffer_env.next_edge, reservation=Reservation(owner=2, reservation_id=7),
        channel=1, address=0x800002C0, slice_id=3,
        evidence="Modeled channel-1 fire for a distinct free owner/ID and block at slice 3",
    )
    accepted_edge = await _accept_candidate(spec_miss_a_buffer_env, uid, remote_accepts=(RemoteAccept(peer, alias=0),))
    assert accepted_edge == peer.edge
    local_s2 = _allocation(LOCAL_KEY, LOAD_PAYLOAD.address)
    remote_s2 = _allocation(peer.reservation, peer.address)

    result = await spec_miss_a_buffer_env.cycle(allocations=(None, local_s2, remote_s2), ready=False)
    _check_resolution(
        result, accepted_edge,
        (NO_RESOLVES[0], Resolve(True, 3, True), Resolve(True, 7, True)), LOCAL_NOTICE,
    )
    _check_stopped(result)
    assert result.cancelled is None
    assert spec_miss_a_buffer_env.status(uid) == "eligible"
    await _hold_authorized(spec_miss_a_buffer_env, uid)
    await _deliver_and_finish(spec_miss_a_buffer_env, uid)
