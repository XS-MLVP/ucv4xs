"""Native line/branch coverage refinement for entry FSM redirect-cancel and wakeup paths (stage 18).

These cases exercise the real LoadQueueUncache entry redirect-cancel paths in
the allocated (state 0), request-pending (state 1) and wakeup-pending (state 3)
stages across all 16 entries, plus wakeup arbitration contention and the
Out-valid wait state (state 4).  Every case drives legal requests through the
transaction API or same-cycle InputCycle, compares outputs against the
independent input/identity/agent ledger, and settles or explicitly cancels
every offered identity within a bounded window.
"""

import pytest

from checker import expected_bypass_fields, expected_uncache_req_fields
from transactions import InputCycle


def _mk(env, *, rob, lq, paddr, nc=True, mmio=False):
    return env.minimal_request(
        rob_idx_value=rob & 0xFF,
        lq_idx_value=lq & 0x7F,
        paddr=paddr & ((1 << 48) - 1),
        nc=nc,
        mmio=mmio,
    )


def _redirect_for(env, req):
    """Exact current-cycle ROB redirect covering one request identity."""
    return env.minimal_redirect(
        rob_idx_value=req.bits_uop_robIdx_value,
        rob_idx_flag=req.bits_uop_robIdx_flag,
        rob_idx_is_former=req.bits_uop_robIdx_isFormer,
        level=1,
    )


def _assert_idle_snapshot(snap, *, context):
    plain = snap.as_dict()
    assert plain["uncache_req"]["valid"] == 0, (
        f"{context}: unexpected uncache_req at tick {snap.tick}: {plain['uncache_req']!r}"
    )
    assert plain["rollback"]["valid"] == 0, (
        f"{context}: unexpected rollback at tick {snap.tick}: {plain['rollback']!r}"
    )
    assert plain["mmio_wakeup"]["valid"] == 0, (
        f"{context}: unexpected mmio wakeup at tick {snap.tick}"
    )
    assert plain["nc_wakeup"]["valid"] == 0, (
        f"{context}: unexpected nc wakeup at tick {snap.tick}"
    )
    assert plain["exception_info"]["valid"] == 0, (
        f"{context}: unexpected exceptionInfo at tick {snap.tick}"
    )
    for lane in range(3):
        assert plain[f"bypass_{lane}_s1resp"]["valid"] == 0, (
            f"{context}: unexpected bypass lane {lane} s1 at tick {snap.tick}"
        )
        assert plain[f"bypass_{lane}_s2resp"]["valid"] == 0, (
            f"{context}: unexpected bypass lane {lane} s2 at tick {snap.tick}"
        )


def _cancel_offered(env, uid, tick):
    lifecycle = env.checker.requests[uid]
    assert lifecycle.state == "offered", (
        f"uid {uid} cannot be cancelled from state {lifecycle.state!r}"
    )
    env.checker.ledger.cancel(uid)
    lifecycle.state = "cancelled"
    lifecycle.cancelled_tick = tick


async def _accept_16_nc_entries(env, reqs):
    """Offer/accept 16 NC requests one at a time; all entries wait response."""
    tickets = []
    accepted = {}
    for req in reqs:
        ticket = await env.offer_request(req, uncache_req_ready=1)
        acc = await env.accept_request(ticket.uid, timeout_cycles=80, uncache_req_ready=1)
        expected = expected_uncache_req_fields(req)
        for field, value in expected.items():
            assert acc.payload[field] == value, (
                f"uid {ticket.uid} {field}: observed {acc.payload[field]!r}, "
                f"expected {value!r}"
            )
        assert 0 <= acc.mid <= 15, f"mid {acc.mid} outside legal 0..15"
        tickets.append(ticket)
        accepted[ticket.uid] = acc
    mids = [accepted[t.uid].mid for t in tickets]
    assert len(set(mids)) == 16, f"expected 16 unique entry mids, got {mids}"
    return tickets, accepted


async def _bind_all_shared_sid(env, tickets, accepted, *, sid=0):
    for ticket in tickets:
        await env.bind_sid(accepted[ticket.uid].mid, sid)


@pytest.mark.api
@pytest.mark.scenario("ALLOC-FREE-REUSE")
async def test_refine_redirect_cancel_state0_and_state1_all_entries(env):
    """Redirect at the oldest robIdx cancels all 16 entries in state 0 then state 1.

    Independent expected: a current-cycle ROB redirect whose robIdx is at or
    below an allocated entry identity cancels that in-flight entry (ROB age
    relation from verification spec section 4) without any uncache.req
    handshake, rollback, wakeup, bypass or exceptionInfo side effect, and its
    slot is released for reuse.  All 16 slots are occupied in each phase so
    every entry instance is exercised.
    """
    await env.reset()
    env.set_rob_pending(flag=0, value=0, is_former=0)

    # Phase A: 16 MMIO entries held in state 0 because ROB pendingPtr does not
    # permit them (robIdx values 0x01..0x10 with pendingPtr=0).  A redirect at
    # the oldest robIdx 0x01 covers all 16 entries while they are still in the
    # allocated state.
    reqs_a = [
        _mk(env, rob=0x01 + i, lq=0x10 + i, paddr=0x20000 + 0x40 * i, nc=False, mmio=True)
        for i in range(16)
    ]
    tickets_a = []
    for req in reqs_a:
        ticket = await env.offer_request(req, uncache_req_ready=0)
        tickets_a.append(ticket)
        if env.last_snapshot is not None:
            _assert_idle_snapshot(env.last_snapshot, context="phaseA fill")
    snaps = await env.advance(uncache_req_ready=0)
    for snap in snaps:
        _assert_idle_snapshot(snap, context="phaseA capture")
    last_tick = snaps[-1].tick
    snaps = await env.apply(
        InputCycle(
            redirect=_redirect_for(env, reqs_a[0]),
            rob_pending=env.rob_pending(value=0, flag=0, is_former=0),
            uncache_req_ready=0,
        )
    )
    for snap in snaps:
        _assert_idle_snapshot(snap, context="phaseA state0 redirect")
    last_tick = snaps[-1].tick
    for _ in range(6):
        snaps = await env.advance(uncache_req_ready=0)
        for snap in snaps:
            _assert_idle_snapshot(snap, context="phaseA settle")
        last_tick = snaps[-1].tick
    for ticket in tickets_a:
        _cancel_offered(env, ticket.uid, last_tick)

    # Phase B: fill all 16 slots again (proves Phase A released every slot).
    # Raising ROB pendingPtr to 0x80 permits all 16 MMIO entries at once, so
    # they all enter state 1 on the same edge; a redirect at the oldest robIdx
    # 0x40 then cancels all 16 in the request-pending state.
    env.set_rob_pending(flag=0, value=0, is_former=0)
    reqs_b = [
        _mk(env, rob=0x40 + i, lq=0x40 + i, paddr=0x30000 + 0x40 * i, nc=False, mmio=True)
        for i in range(16)
    ]
    tickets_b = []
    for req in reqs_b:
        ticket = await env.offer_request(req, uncache_req_ready=0)
        tickets_b.append(ticket)
        if env.last_snapshot is not None:
            _assert_idle_snapshot(env.last_snapshot, context="phaseB fill")
    snaps = await env.advance(uncache_req_ready=0)
    for snap in snaps:
        _assert_idle_snapshot(snap, context="phaseB capture")
    last_tick = snaps[-1].tick
    env.set_rob_pending(flag=0, value=0x80, is_former=0)
    snaps = await env.advance(uncache_req_ready=0)
    for snap in snaps:
        _assert_idle_snapshot(snap, context="phaseB pendingPtr update")
    snaps = await env.advance(uncache_req_ready=0)
    for snap in snaps:
        _assert_idle_snapshot(snap, context="phaseB enter state1")
    snaps = await env.apply(
        InputCycle(
            redirect=_redirect_for(env, reqs_b[0]),
            rob_pending=env._rob_pending,
            uncache_req_ready=0,
        )
    )
    for snap in snaps:
        _assert_idle_snapshot(snap, context="phaseB state1 redirect")
    last_tick = snaps[-1].tick
    for _ in range(2):
        snaps = await env.advance(uncache_req_ready=0)
        for snap in snaps:
            _assert_idle_snapshot(snap, context="phaseB settle")
        last_tick = snaps[-1].tick
    for ticket in tickets_b:
        _cancel_offered(env, ticket.uid, last_tick)

    status = await env.finish(timeout_cycles=60, observe_cycles=2)
    assert status["ledger"]["completed"] == 0
    assert status["ledger"]["cancelled"] == 32
    assert status["ledger"]["outstanding"] == 0
    assert status["unexpected_events"] == 0


@pytest.mark.api
@pytest.mark.scenario("ALLOC-FREE-REUSE", "ID-RESP-MERGE")
async def test_refine_redirect_cancel_state3_all_entries(env):
    """Redirect each exact identity cancels all 16 wakeup-stage entries (state 3).

    Independent expected: all 16 entries complete request acceptance and share
    one sid; a single response makes all 16 enter wakeup stage together.  Rob
    values are assigned descending in allocation order, so redirecting each
    entry in ascending slot order matches only that entry (no younger identity
    has a larger robIdx).  In low-slot wakeup order each entry presents its
    wakeup identity once and is then cancelled; no rollback, bypass or
    exceptionInfo output follows and every ledger item closes as cancelled.
    """
    await env.reset()
    reqs = [
        _mk(env, rob=0x30 - i, lq=0x20 + i, paddr=0x40000 + 0x40 * i, nc=True)
        for i in range(16)
    ]
    tickets, accepted = await _accept_16_nc_entries(env, reqs)
    await _bind_all_shared_sid(env, tickets, accepted, sid=0)
    await env.return_response(0, data=0x1122_3344_5566_7788, error=0, nderr=0)
    resp_tick = env.last_snapshot.tick

    ordered = sorted(tickets, key=lambda t: accepted[t.uid].mid)
    # Descending robIdx in allocation order means the slot-ordered redirect
    # target is always the oldest-valued (largest robIdx) live identity.
    assert [t.request.bits_uop_robIdx_value for t in ordered] == [
        0x30 - i for i in range(16)
    ]
    last_tick = resp_tick
    for ticket in ordered:
        req = ticket.request
        snaps = await env.apply(
            InputCycle(
                redirect=_redirect_for(env, req),
                uncache_req_ready=0,
            )
        )
        for snap in snaps:
            plain = snap.as_dict()
            assert plain["rollback"]["valid"] == 0, (
                f"unexpected rollback at tick {snap.tick}"
            )
            assert plain["exception_info"]["valid"] == 0, (
                f"unexpected exceptionInfo at tick {snap.tick}"
            )
            for lane in range(3):
                assert plain[f"bypass_{lane}_s1resp"]["valid"] == 0, (
                    f"unexpected bypass lane {lane} s1 at tick {snap.tick}"
                )
                assert plain[f"bypass_{lane}_s2resp"]["valid"] == 0, (
                    f"unexpected bypass lane {lane} s2 at tick {snap.tick}"
                )
        last_tick = snaps[-1].tick

    wake_events = [
        event
        for event in env.checker.events
        if event.get("kind") == "nc_wakeup" and event.get("tick", -1) > resp_tick
    ]
    assert [event["uid"] for event in wake_events] == [t.uid for t in ordered], (
        "wakeup identity/order mismatch: "
        f"observed {[(e['tick'], e['uid'], e['value']) for e in wake_events]}"
    )
    assert all(
        wake_events[i]["tick"] < wake_events[i + 1]["tick"]
        for i in range(len(wake_events) - 1)
    ), "expected one wakeup per cycle in low-slot priority order"

    for ticket in tickets:
        lifecycle = env.checker.requests[ticket.uid]
        assert lifecycle.state == "responded", (
            f"uid {ticket.uid} state {lifecycle.state!r} before cancel"
        )
        assert lifecycle.wakeup_tick is not None
        env.checker.ledger.cancel(ticket.uid)
        lifecycle.state = "cancelled"
        lifecycle.cancelled_tick = last_tick

    status = await env.finish(timeout_cycles=60, observe_cycles=2)
    assert status["ledger"]["completed"] == 0
    assert status["ledger"]["cancelled"] == 16
    assert status["ledger"]["outstanding"] == 0
    assert status["unexpected_events"] == 0


@pytest.mark.api
@pytest.mark.scenario("WAKE-NC-MULTI", "ID-RESP-MERGE", "BYP-RESP-FIELDS")
async def test_refine_nc_wakeup_contention_state4_wait_and_complete(env):
    """16 shared-sid NC entries drain wakeups in low-slot order and wait in state 4.

    Independent expected: a single response for the shared sid marks all 16
    entries responded; wakeup arbitration presents each identity once in
    ascending entry-slot order; with no bypass request every entry waits in the
    Out-valid state without emitting bypass/exceptionInfo; consuming each
    identity with its independent expected paddr/data/error closes all 16.
    """
    await env.reset()
    data = 0x0F1E_2D3C_4B5A_6978
    reqs = [
        _mk(env, rob=0x20 + i, lq=0x50 + i, paddr=0x50000 + 0x40 * i, nc=True)
        for i in range(16)
    ]
    tickets, accepted = await _accept_16_nc_entries(env, reqs)
    await _bind_all_shared_sid(env, tickets, accepted, sid=0)
    await env.return_response(0, data=data, error=0, nderr=0)
    resp_tick = env.last_snapshot.tick

    for _ in range(20):
        snaps = await env.advance(uncache_req_ready=0)
        for snap in snaps:
            plain = snap.as_dict()
            assert plain["rollback"]["valid"] == 0
            assert plain["exception_info"]["valid"] == 0
            for lane in range(3):
                assert plain[f"bypass_{lane}_s1resp"]["valid"] == 0, (
                    f"unexpected bypass lane {lane} s1 at tick {snap.tick}"
                )
                assert plain[f"bypass_{lane}_s2resp"]["valid"] == 0, (
                    f"unexpected bypass lane {lane} s2 at tick {snap.tick}"
                )

    ordered = sorted(tickets, key=lambda t: accepted[t.uid].mid)
    wake_events = [
        event
        for event in env.checker.events
        if event.get("kind") == "nc_wakeup" and event.get("tick", -1) > resp_tick
    ]
    assert [event["uid"] for event in wake_events] == [t.uid for t in ordered], (
        "wakeup identity/order mismatch: "
        f"observed {[(e['tick'], e['uid'], e['value']) for e in wake_events]}"
    )
    assert all(
        wake_events[i]["tick"] < wake_events[i + 1]["tick"]
        for i in range(len(wake_events) - 1)
    ), "expected one wakeup per cycle in low-slot priority order"
    for ticket in tickets:
        lifecycle = env.checker.requests[ticket.uid]
        assert lifecycle.state == "responded"
        assert lifecycle.wakeup_tick is not None

    completed = 0
    for index, ticket in enumerate(ordered):
        lane = index % 3
        outcome = await env.consume(ticket.uid, lane=lane, timeout_cycles=80)
        expected = expected_bypass_fields(ticket.request, data=data, error=0, nderr=0)
        assert outcome.paddr == expected["s1_paddr"], (
            f"uid {ticket.uid} s1 paddr observed {outcome.paddr!r}, "
            f"expected {expected['s1_paddr']!r}"
        )
        assert outcome.data == expected["s2_data"], (
            f"uid {ticket.uid} s2 data observed {outcome.data!r}, "
            f"expected {expected['s2_data']!r}"
        )
        assert outcome.nderr == expected["s2_nderr"]
        assert outcome.derr == expected["s2_derr"]
        record = await env.complete(ticket.uid, timeout_cycles=80)
        assert record.mid == accepted[ticket.uid].mid
        completed += 1
    assert completed == 16

    status = await env.finish(timeout_cycles=120, observe_cycles=2)
    assert status["ledger"]["completed"] == 16
    assert status["ledger"]["outstanding"] == 0
    assert status["unexpected_events"] == 0
