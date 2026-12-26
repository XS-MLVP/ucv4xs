"""Implemented scenarios: ownership age, bank selection, ordering, hold, cooldown."""

from __future__ import annotations

import pytest

from env.transactions import (
    CAUSE_DR,
    CAUSE_FF,
    CAUSE_WF,
    LqPtr,
    REPLAY_PAYLOAD_FIELDS,
    RobPtr,
    SqPtr,
)
from _lqr_support import (
    assert_slots_never_selected,
    build_enq,
    collect_fires,
    complete_all,
    drive_with_raw,
    enqueue_batched,
    expect_slot_fire,
    fill_slots,
    owner_alloc_seq,
    owner_alloc_values,
    pulse_redirect,
    redirect_ports,
)


def _age_alloc(seq_i, lane):
    """Allocation factory giving slots 0 and 3 the youngest ROB ids.

    This lets a level-1 redirect at slot 0 or slot 3 flush only that entry
    under the real RobPtr.needFlush ring-suffix semantics.
    """
    if seq_i == 1:
        rob_v = 254
    elif seq_i == 4:
        rob_v = 253
    else:
        rob_v = seq_i
    return owner_alloc_values(
        lane,
        rob_value=rob_v,
        lq_value=(seq_i * 5 + 0x13) % 120,
    )


def _group_by_bank(items):
    groups = {0: [], 1: [], 2: []}
    for slot, alloc in items:
        groups[slot % 3].append((slot, alloc))
    for key in groups:
        groups[key].sort(key=lambda pair: pair[0])
    return groups


async def _collect_fire_order(env, expected_slots, *, ready=(1, 1, 1), max_cycles=80):
    order = []
    seen = set()
    for _ in range(max_cycles):
        out = await env.drive_cycle(ready=ready)
        for response in out.responses:
            slot = response.replay_queue_idx
            assert slot in expected_slots, f"unexpected slot {slot}"
            assert slot not in seen, f"duplicate slot {slot}"
            seen.add(slot)
            env.check_replay(response, slot=slot)
            order.append(slot)
        if len(seen) == len(set(expected_slots)):
            return order
    raise AssertionError(
        f"incomplete fire order: seen={order}, missing={sorted(set(expected_slots) - seen)}"
    )


@pytest.mark.scenario("SC-OWNER-REFEEDBACK-AGE")
async def test_sc_owner_refeedback_age(env):
    await env.reset()
    items = await fill_slots(env, 6, uid_start=1, ready=(0, 0, 0))
    groups = _group_by_bank(items)
    a_slot, a_alloc = groups[0][0]  # earlier allocation
    b_slot, b_alloc = groups[0][1]  # younger allocation, same bank

    req_a = build_enq(a_slot, a_alloc.rob_idx, a_alloc.lq_idx, CAUSE_DR)
    out = await env.offer(req_a)
    assert out.accepted(0)
    first = await expect_slot_fire(env, a_slot, timeout_cycles=10)
    assert first.replay_queue_idx == a_slot
    assert env.ledger.outstanding_slots() == tuple(sorted(s for s, _ in items))
    assert a_slot in env.ledger.outstanding_slots()
    assert b_slot in env.ledger.outstanding_slots()

    refeed = build_enq(
        a_slot,
        a_alloc.rob_idx,
        a_alloc.lq_idx,
        CAUSE_WF,
        lane=0,
        is_load_replay=1,
        need_rep=1,
        vaddr=0x80,
        uop_overrides={"pdest": 0x77},
    )
    first_b = build_enq(b_slot, b_alloc.rob_idx, b_alloc.lq_idx, CAUSE_DR, lane=1)
    out = await env.drive_cycle(enqs=[refeed, first_b], ready=(0, 0, 0))
    assert out.enq_events[0].accepted and out.enq_events[0].kind == "refeed"
    assert out.enq_events[1].accepted and out.enq_events[1].kind == "first_enqueue"

    # Hold ready low one cycle so both are eligible in the same selection round.
    await env.drive_cycle(ready=(0, 0, 0))
    order = await _collect_fire_order(env, [a_slot, b_slot], ready=(1, 1, 1))
    assert order == [a_slot, b_slot], f"age order changed after refeedback: {order}"
    second_a = [r for r in env.ledger.responses if r.replay_queue_idx == a_slot][-1]
    assert second_a.field("vaddr") == 0x80
    assert second_a.field("uop_pdest") == 0x77

    await complete_all(env, [a_slot, b_slot])
    for slot, alloc in items:
        if slot not in (a_slot, b_slot):
            await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-BANK-MOD3-ALL36")
async def test_sc_bank_mod3_all36(env):
    await env.reset()
    items = await fill_slots(env, 36, uid_start=1, ready=(0, 0, 0))
    slots = [slot for slot, _ in items]
    assert sorted(slots) == list(range(36))
    await enqueue_batched(env, items, CAUSE_DR, ready=(0, 0, 0))
    responses = await collect_fires(env, slots, ready=(1, 1, 1), max_cycles=200)
    counts = {0: 0, 1: 0, 2: 0}
    for slot, response in responses.items():
        assert response.lane == slot % 3
        counts[slot % 3] += 1
    assert counts == {0: 12, 1: 12, 2: 12}
    # At least one cycle carried multiple lanes firing together.
    by_cycle = {}
    for fire in env.checker.fires:
        by_cycle.setdefault(fire.cycle, set()).add(fire.lane)
    assert any(len(lanes) >= 2 for lanes in by_cycle.values())

    await complete_all(env, slots)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-BANK-PARALLEL-3LANE")
async def test_sc_bank_parallel_3lane(env):
    await env.reset()
    items = await fill_slots(env, 3, uid_start=1, ready=(0, 0, 0))
    groups = _group_by_bank(items)
    phase1 = [groups[bank][0] for bank in range(3)]
    p1_slots = [slot for slot, _ in phase1]
    await enqueue_batched(env, phase1, CAUSE_DR, ready=(0, 0, 0))
    for _ in range(3):
        held = await env.drive_cycle(ready=(0, 0, 0))
    for bank in range(3):
        assert held.sample.output(f"io_replay_{bank}_valid") == 1
    all_high = await env.drive_cycle(ready=(1, 1, 1))
    fired = {r.replay_queue_idx: r for r in all_high.responses}
    assert set(fired) == set(p1_slots), f"all-high fire set {sorted(fired)}"
    for slot, response in fired.items():
        assert response.lane == slot % 3
        env.check_replay(response, slot=slot)

    # Refill window and allocate another set covering all banks.
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    reqs = [owner_alloc_seq(lane, 50 + lane) for lane in range(3)]
    out = await env.alloc(*reqs)
    phase2 = [(out.slot(req.lane), req) for req in reqs]
    for bank in range(3):
        assert any(slot % 3 == bank for slot, _ in phase2)
    p2_slots = [slot for slot, _ in phase2]
    await enqueue_batched(env, phase2, CAUSE_DR, ready=(0, 0, 0))
    for _ in range(2):
        held = await env.drive_cycle(ready=(0, 0, 0))
    lane0_slot = next(slot for slot in p2_slots if slot % 3 == 0)
    assert held.sample.output("io_replay_0_valid") == 1
    partial = await env.drive_cycle(ready=(0, 1, 1))
    fired_lanes = {r.lane: r.replay_queue_idx for r in partial.responses}
    assert set(fired_lanes) == {1, 2}, f"expected lanes 1,2 to fire: {fired_lanes}"
    assert partial.sample.output("io_replay_0_valid") == 1
    for lane, slot in fired_lanes.items():
        assert slot % 3 == lane
        env.check_replay(
            next(r for r in partial.responses if r.replay_queue_idx == slot), slot=slot
        )
    recover = await env.drive_cycle(ready=(1, 1, 1))
    rec_fired = {r.replay_queue_idx for r in recover.responses}
    assert rec_fired == {lane0_slot}
    for response in recover.responses:
        env.check_replay(response, slot=response.replay_queue_idx)

    await complete_all(env, p1_slots + p2_slots)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-ORDER-GROUP-PRIORITY")
async def test_sc_order_group_priority(env):
    await env.reset()
    items = await fill_slots(env, 6, uid_start=1, ready=(0, 0, 0))
    groups = _group_by_bank(items)
    a_slot, a_alloc = groups[0][0]  # older, low group first
    h_slot, h_alloc = groups[0][1]  # younger, high group first
    ff_sq = SqPtr(first_flag=0, second_flag=0, value=5)

    low_req = build_enq(a_slot, a_alloc.rob_idx, a_alloc.lq_idx, CAUSE_DR, lane=0)
    high_req = build_enq(
        h_slot,
        h_alloc.rob_idx,
        h_alloc.lq_idx,
        CAUSE_FF,
        lane=1,
        data_inv_sq_idx=ff_sq,
    )
    out = await drive_with_raw(
        env,
        enqs=[low_req, high_req],
        ready=(0, 0, 0),
        raw={
            "io_storeDataWrite_0_valid": 1,
            "io_storeDataWrite_0_bits_first_flag": 0,
            "io_storeDataWrite_0_bits_second_flag": 0,
            "io_storeDataWrite_0_bits_value": 5,
        },
    )
    assert out.enq_events[0].accepted and out.enq_events[1].accepted
    lane = h_slot % 3
    held = None
    for _ in range(6):
        held = await env.drive_cycle(ready=(0, 0, 0))
        if held.sample.output(f"io_replay_{lane}_valid"):
            break
    assert held.sample.output(f"io_replay_{lane}_valid") == 1
    assert held.sample.output(f"io_replay_{lane}_bits_replayQueueIdx") == h_slot
    order = await _collect_fire_order(env, [a_slot, h_slot], ready=(1, 1, 1))
    assert order == [h_slot, a_slot], f"high group did not win first: {order}"

    # Paired control: flip causes between the same two slots (refeed).
    ff_sq_a = SqPtr(first_flag=0, second_flag=0, value=6)
    refeed_a = build_enq(
        a_slot,
        a_alloc.rob_idx,
        a_alloc.lq_idx,
        CAUSE_FF,
        lane=0,
        is_load_replay=1,
        need_rep=1,
        data_inv_sq_idx=ff_sq_a,
        vaddr=0x90,
        uop_overrides={"pdest": 0x66},
    )
    refeed_h = build_enq(
        h_slot,
        h_alloc.rob_idx,
        h_alloc.lq_idx,
        CAUSE_DR,
        lane=1,
        is_load_replay=1,
        need_rep=1,
        vaddr=0x91,
    )
    out = await drive_with_raw(
        env,
        enqs=[refeed_a, refeed_h],
        ready=(0, 0, 0),
        raw={
            "io_storeDataWrite_0_valid": 1,
            "io_storeDataWrite_0_bits_first_flag": 0,
            "io_storeDataWrite_0_bits_second_flag": 0,
            "io_storeDataWrite_0_bits_value": 6,
        },
    )
    assert out.enq_events[0].accepted and out.enq_events[1].accepted
    await env.drive_cycle(ready=(0, 0, 0))
    order2 = await _collect_fire_order(env, [a_slot, h_slot], ready=(1, 1, 1))
    assert order2 == [a_slot, h_slot], f"paired cause flip did not change winner: {order2}"

    await complete_all(env, [a_slot, h_slot])
    for slot, alloc in items:
        if slot not in (a_slot, h_slot):
            await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-ORDER-WINDOW")
async def test_sc_order_window(env):
    await env.reset()
    pattern = [0x20, 0x23, 0x22, 0x21, 0x30]
    items = await fill_slots(
        env,
        15,
        uid_start=1,
        ready=(0, 0, 0),
        alloc_factory=lambda seq_i, lane: owner_alloc_values(
            lane, rob_value=seq_i, lq_value=pattern[(seq_i - 1) // 3]
        ),
    )
    groups = _group_by_bank(items)
    bank0 = groups[0]
    assert [alloc.lq_idx.value for _, alloc in bank0] == pattern
    ld_head = LqPtr(flag=0, value=0x20)
    env.set_inputs(io_ldWbPtr_flag=ld_head.flag, io_ldWbPtr_value=ld_head.value)
    await enqueue_batched(env, bank0, CAUSE_DR, ready=(0, 0, 0))
    await env.drive_cycle(ready=(0, 0, 0))
    order = await _collect_fire_order(
        env, [slot for slot, _ in bank0], ready=(1, 1, 1), max_cycles=30
    )
    expected_order = [slot for slot, _ in bank0]
    assert order == expected_order, (
        f"window priority/lower-bank-index order mismatch: {order} != {expected_order}"
    )

    # Paired control: move head to the out-of-window slot lqIdx 0x30.
    moved_head = LqPtr(flag=0, value=0x30)
    env.set_inputs(io_ldWbPtr_flag=moved_head.flag, io_ldWbPtr_value=moved_head.value)
    refeed_batches = [
        [bank0[4], bank0[0], bank0[1]],
        [bank0[2], bank0[3]],
    ]
    for batch in refeed_batches:
        reqs = [
            build_enq(
                slot,
                alloc.rob_idx,
                alloc.lq_idx,
                CAUSE_DR,
                lane=lane,
                is_load_replay=1,
                need_rep=1,
            )
            for lane, (slot, alloc) in enumerate(batch)
        ]
        out = await env.drive_cycle(enqs=reqs, ready=(0, 0, 0))
        for lane in range(len(batch)):
            assert out.enq_events[lane].accepted
    await env.drive_cycle(ready=(0, 0, 0))
    order2 = await _collect_fire_order(
        env, [slot for slot, _ in bank0], ready=(1, 1, 1), max_cycles=30
    )
    assert order2[0] == bank0[4][0], f"moved head exact winner wrong: {order2}"
    assert order2[1:] == [slot for slot, _ in bank0[:4]]
    await complete_all(env, [slot for slot, _ in bank0])
    # Cancel the remaining 10 pending slots.
    for bank in (1, 2):
        for slot, alloc in groups[bank]:
            await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()

    # Wrap boundary: ldWbPtr=119, +1 wraps to (flag=1, value=0).
    for _ in range(3):
        await env.drive_cycle(ready=(0, 0, 0))
    wrap_items = await fill_slots(
        env,
        6,
        uid_start=200,
        ready=(0, 0, 0),
        alloc_factory=lambda seq_i, lane: owner_alloc_values(
            lane,
            rob_value=seq_i - 100,
            lq_flag=1,
            lq_value=0 if ((seq_i - 200) // 3) == 0 else 10,
        ),
    )
    wgroups = _group_by_bank(wrap_items)
    w_exact_window = wgroups[0][0]
    w_out = wgroups[0][1]
    env.set_inputs(io_ldWbPtr_flag=0, io_ldWbPtr_value=119)
    await enqueue_batched(env, [w_exact_window, w_out], CAUSE_DR, ready=(0, 0, 0))
    await env.drive_cycle(ready=(0, 0, 0))
    wrap_order = await _collect_fire_order(
        env, [w_exact_window[0], w_out[0]], ready=(1, 1, 1), max_cycles=20
    )
    assert wrap_order == [w_exact_window[0], w_out[0]], (
        f"120-entry wrap window order wrong: {wrap_order}"
    )
    await complete_all(env, [w_exact_window[0], w_out[0]])
    for bank in (1, 2):
        for slot, alloc in wgroups[bank]:
            await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-ORDER-AGE-FIRST-ALLOC")
async def test_sc_order_age_first_alloc(env):
    await env.reset()
    items = await fill_slots(
        env, 36, uid_start=1, ready=(0, 0, 0), alloc_factory=_age_alloc
    )
    by_slot = {slot: alloc for slot, alloc in items}
    a_slot, b_slot = 0, 3  # same bank; a allocated earlier than b
    a_alloc, b_alloc = by_slot[a_slot], by_slot[b_slot]

    # Free the older/lower-number slot and allocate a fresh younger UID that
    # reuses the lower slot number; age order is now opposite to slot order.
    await pulse_redirect(env, a_alloc.rob_idx, level=1, ready=(0, 0, 0))
    for _ in range(4):
        rel = await env.drive_cycle(ready=(0, 0, 0))
    assert rel.sample.output("io_lqFull") == 0
    assert rel.sample.output("io_replayAllocate") == 1
    c_req = owner_alloc_seq(0, 500)
    out = await env.alloc(c_req)
    c_slot = out.slot(0)
    assert c_slot == a_slot, f"expected recycled slot {a_slot}, got {c_slot}"
    assert c_slot < b_slot

    req_b = build_enq(b_slot, b_alloc.rob_idx, b_alloc.lq_idx, CAUSE_DR, lane=0)
    req_c = build_enq(c_slot, c_req.rob_idx, c_req.lq_idx, CAUSE_DR, lane=1)
    out = await env.drive_cycle(enqs=[req_b, req_c], ready=(0, 0, 0))
    assert out.enq_events[0].accepted and out.enq_events[1].accepted
    lane = b_slot % 3
    held = None
    for _ in range(6):
        held = await env.drive_cycle(ready=(0, 0, 0))
        if held.sample.output(f"io_replay_{lane}_valid"):
            break
    assert held.sample.output(f"io_replay_{lane}_valid") == 1
    assert held.sample.output(f"io_replay_{lane}_bits_replayQueueIdx") == b_slot
    order = await _collect_fire_order(env, [b_slot, c_slot], ready=(1, 1, 1))
    assert order == [b_slot, c_slot], (
        f"first-allocation age did not beat slot number: {order}"
    )
    await complete_all(env, [b_slot, c_slot])
    for slot, alloc in items:
        if slot not in (b_slot, c_slot):
            await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    await env.reset()

    # Same-cycle multi-allocation port order and refeedback age stability.
    items2 = await fill_slots(
        env, 36, uid_start=1, ready=(0, 0, 0), alloc_factory=_age_alloc
    )
    by_slot2 = {slot: alloc for slot, alloc in items2}
    await pulse_redirect(env, by_slot2[0].rob_idx, level=1, ready=(0, 0, 0))
    await pulse_redirect(env, by_slot2[3].rob_idx, level=1, ready=(0, 0, 0))
    for _ in range(4):
        await env.drive_cycle(ready=(0, 0, 0))
    reqs = [owner_alloc_seq(lane, 600 + lane) for lane in range(2)]
    out = await env.alloc(*reqs)
    p0_slot, p1_slot = out.slot(0), out.slot(1)
    assert p0_slot % 3 == p1_slot % 3
    assert {p0_slot, p1_slot} == {0, 3}
    enq_reqs = [
        build_enq(slot, req.rob_idx, req.lq_idx, CAUSE_DR, lane=lane)
        for lane, (slot, req) in enumerate([(p0_slot, reqs[0]), (p1_slot, reqs[1])])
    ]
    out = await env.drive_cycle(enqs=enq_reqs, ready=(0, 0, 0))
    assert out.enq_events[0].accepted and out.enq_events[1].accepted
    lane = p0_slot % 3
    held = None
    for _ in range(6):
        held = await env.drive_cycle(ready=(0, 0, 0))
        if held.sample.output(f"io_replay_{lane}_valid"):
            break
    assert held.sample.output(f"io_replay_{lane}_valid") == 1
    assert held.sample.output(f"io_replay_{lane}_bits_replayQueueIdx") == p0_slot
    order2 = await _collect_fire_order(env, [p0_slot, p1_slot], ready=(1, 1, 1))
    assert order2 == [p0_slot, p1_slot], (
        f"same-cycle port order wrong: {order2}"
    )

    # Refeed both; age must remain port0 older than port1.
    refeeds = [
        build_enq(
            slot,
            req.rob_idx,
            req.lq_idx,
            CAUSE_DR,
            lane=lane,
            is_load_replay=1,
            need_rep=1,
        )
        for lane, (slot, req) in enumerate([(p0_slot, reqs[0]), (p1_slot, reqs[1])])
    ]
    out = await env.drive_cycle(enqs=refeeds, ready=(0, 0, 0))
    assert out.enq_events[0].accepted and out.enq_events[1].accepted
    held = None
    for _ in range(6):
        held = await env.drive_cycle(ready=(0, 0, 0))
        if held.sample.output(f"io_replay_{lane}_valid"):
            break
    assert held.sample.output(f"io_replay_{lane}_bits_replayQueueIdx") == p0_slot
    order3 = await _collect_fire_order(env, [p0_slot, p1_slot], ready=(1, 1, 1))
    assert order3 == [p0_slot, p1_slot]
    await complete_all(env, [p0_slot, p1_slot])
    for slot, alloc in items2:
        if slot not in (p0_slot, p1_slot):
            await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-HOLD-BACKPRESSURE-STABLE")
async def test_sc_hold_backpressure_stable(env):
    await env.reset()
    items = await fill_slots(env, 6, uid_start=1, ready=(0, 0, 0))
    groups = _group_by_bank(items)
    s0, a0 = groups[0][0]
    s1, a1 = groups[1][0]
    await enqueue_batched(env, [(s0, a0), (s1, a1)], CAUSE_DR, ready=(0, 0, 0))
    for _ in range(2):
        held = await env.drive_cycle(ready=(0, 0, 0))
    lane0, lane1 = s0 % 3, s1 % 3
    assert held.sample.output(f"io_replay_{lane0}_valid") == 1
    assert held.sample.output(f"io_replay_{lane1}_valid") == 1
    recorded = {
        name: held.sample.output(f"io_replay_{lane0}_bits_{name}")
        for name in REPLAY_PAYLOAD_FIELDS
    }
    recorded_idx = held.sample.output(f"io_replay_{lane0}_bits_replayQueueIdx")
    assert recorded_idx == s0

    # Hold lane0 under backpressure while lane1 is independently allowed to fire.
    saw_s1_fire = False
    for _ in range(5):
        out = await env.drive_cycle(ready=(0, 1, 1))
        sample = out.sample
        assert sample.output(f"io_replay_{lane0}_valid") == 1
        assert sample.output(f"io_replay_{lane0}_bits_replayQueueIdx") == s0
        for name in REPLAY_PAYLOAD_FIELDS:
            assert sample.output(f"io_replay_{lane0}_bits_{name}") == recorded[name], (
                f"payload {name} changed under backpressure"
            )
        for response in out.responses:
            if response.replay_queue_idx == s1:
                saw_s1_fire = True
                env.check_replay(response, slot=s1)
            else:
                raise AssertionError(f"unexpected fire {response.replay_queue_idx}")
    assert saw_s1_fire

    fire_out = await env.drive_cycle(ready=(1, 1, 1))
    fired = {r.replay_queue_idx for r in fire_out.responses}
    assert fired == {s0}
    for response in fire_out.responses:
        env.check_replay(response, slot=s0)
    # Slot remains owned after handshake until feedback release.
    assert s0 in env.ledger.outstanding_slots()
    await assert_slots_never_selected(env, [s0, s1], 4, ready=(1, 1, 1))
    await complete_all(env, [s0, s1])
    for slot, alloc in items:
        if slot not in (s0, s1):
            await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-HOLD-SEND-AND-RELOAD")
async def test_sc_hold_send_and_reload(env):
    await env.reset()
    items = await fill_slots(env, 9, uid_start=1, ready=(0, 0, 0))
    groups = _group_by_bank(items)
    bank0 = groups[0][:3]
    slots0 = [slot for slot, _ in bank0]
    await enqueue_batched(env, bank0, CAUSE_DR, ready=(0, 0, 0))
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    order = await _collect_fire_order(env, slots0, ready=(1, 1, 1), max_cycles=30)
    assert sorted(order) == sorted(slots0)
    await complete_all(env, slots0)

    # Refill and allocate fresh slots for fire+reload and redirect controls.
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    reqs = [
        owner_alloc_values(0, 250, 0x30),
        owner_alloc_values(1, 100, 0x31),
        owner_alloc_values(2, 150, 0x32),
    ]
    out = await env.alloc(*reqs)
    new_items = [(out.slot(req.lane), req) for req in reqs]
    by_bank = _group_by_bank(new_items)
    pick = [by_bank[0][0], by_bank[1][0]]
    p_slots = [slot for slot, _ in pick]
    await enqueue_batched(env, pick, CAUSE_DR, ready=(0, 0, 0))
    for _ in range(2):
        held = await env.drive_cycle(ready=(0, 0, 0))
    for slot in p_slots:
        assert held.sample.output(f"io_replay_{slot % 3}_valid") == 1
    before_idx = {
        slot % 3: held.sample.output(f"io_replay_{slot % 3}_bits_replayQueueIdx")
        for slot in p_slots
    }
    # Non-matching redirect leaves both held items stable.
    nonmatch = RobPtr(flag=0, value=0xFF, is_former=0)
    await pulse_redirect(env, nonmatch, level=1, ready=(0, 0, 0))
    after_nonmatch = await env.drive_cycle(ready=(0, 0, 0))
    for slot in p_slots:
        lane = slot % 3
        assert after_nonmatch.sample.output(f"io_replay_{lane}_valid") == 1
        assert (
            after_nonmatch.sample.output(f"io_replay_{lane}_bits_replayQueueIdx")
            == before_idx[lane]
        )
    # Matching redirect cancels the held s1 of the first slot only.
    first_slot, first_alloc = pick[0]
    second_slot, second_alloc = pick[1]
    cancelled = await pulse_redirect(
        env, first_alloc.rob_idx, level=1, ready=(0, 0, 0)
    )
    assert cancelled.sample.output(f"io_replay_{first_slot % 3}_valid") == 0
    assert cancelled.sample.output(f"io_replay_{second_slot % 3}_valid") == 1
    follow = await env.drive_cycle(ready=(1, 1, 1))
    fired = {r.replay_queue_idx for r in follow.responses}
    assert fired == {second_slot}, f"survivor fire set {fired}"
    for response in follow.responses:
        env.check_replay(response, slot=second_slot)
    await complete_all(env, [second_slot])

    # Cancel every remaining pending slot with a matching redirect.
    cancelled_slots = {first_slot, second_slot}
    for slot in list(env.ledger.outstanding_slots()):
        alloc_obj = next(
            (alloc for s, alloc in items + new_items if s == slot),
            None,
        )
        assert alloc_obj is not None
        await pulse_redirect(env, alloc_obj.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-COOLDOWN-THRESHOLD")
async def test_sc_cooldown_threshold(env):
    await env.reset()
    items = await fill_slots(env, 6, uid_start=1, ready=(0, 0, 0))
    groups = _group_by_bank(items)
    bank0 = groups[0]
    assert len(bank0) == 2
    # Allocate 3 more in bank0 after refill to have a 3-slot rotating set.
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    extra = [owner_alloc_seq(lane, 20 + lane) for lane in range(3)]
    extra_out = await env.alloc(*extra)
    extra_items = [(extra_out.slot(req.lane), req) for req in extra]
    for slot, req in extra_items:
        if slot % 3 == 0:
            bank0.append((slot, req))
    bank0 = sorted(bank0)[:3]
    all_items = items + extra_items
    slots = [slot for slot, _ in bank0]
    allocs = {slot: alloc for slot, alloc in bank0}
    assert len(slots) == 3

    for slot, alloc in bank0:
        req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_DR)
        out = await env.offer(req)
        assert out.accepted(0)
    # Drive only lane0; rotate refeed feedback for the previously fired slot.
    ready = (1, 0, 0)
    lane = slots[0] % 3
    unrefed = None

    async def one_cycle(*, ready_levels, raw=None):
        nonlocal unrefed
        enqs = []
        if unrefed is not None:
            alloc = allocs[unrefed]
            enqs = [
                build_enq(
                    unrefed,
                    alloc.rob_idx,
                    alloc.lq_idx,
                    CAUSE_DR,
                    lane=0,
                    is_load_replay=1,
                    need_rep=1,
                )
            ]
        if raw is None:
            out = await env.drive_cycle(enqs=enqs, ready=ready_levels)
        else:
            out = await drive_with_raw(
                env, enqs=enqs, ready=ready_levels, raw=raw
            )
        if enqs:
            assert out.enq_events[0].accepted
            unrefed = None
        fired = None
        for response in out.responses:
            assert response.replay_queue_idx in slots
            assert response.lane == lane
            env.check_replay(response, slot=response.replay_queue_idx)
            fired = response.replay_queue_idx
        if fired is not None:
            unrefed = fired
        return out, fired

    # Phase 1: 5 consecutive handshakes then a 2-cycle ready interrupt.
    fire_cycles = []
    for _ in range(30):
        _, fired = await one_cycle(ready_levels=ready)
        if fired is not None:
            fire_cycles.append(fired)
        if len(fire_cycles) >= 5:
            break
    assert len(fire_cycles) == 5, f"phase1 fires: {fire_cycles}"
    for _ in range(2):
        _, fired = await one_cycle(ready_levels=(0, 0, 0))
        assert fired is None, "unexpected fire while ready=0 interrupt"

    # Interrupt resets the cooldown counter: the resumed sequence must again
    # run at least 12 consecutive handshakes before the cooldown gap.
    consecutive = 0
    saw_gap_after_12 = False
    redirect_sent = False
    fires_at_redirect = None
    fires_after_gap = 0
    total_resumed = 0
    for _ in range(80):
        raw = None
        if consecutive >= 13 and not redirect_sent:
            raw = redirect_ports(
                RobPtr(flag=0, value=0xFF, is_former=0), level=1
            )
        _, fired = await one_cycle(ready_levels=ready, raw=raw)
        if raw is not None:
            redirect_sent = True
            fires_at_redirect = total_resumed
        if fired is not None:
            consecutive += 1
            total_resumed += 1
            if saw_gap_after_12:
                fires_after_gap += 1
        else:
            if total_resumed > 0:
                if consecutive >= 12:
                    saw_gap_after_12 = True
                consecutive = 0
        if saw_gap_after_12 and fires_after_gap >= 2:
            break
    assert saw_gap_after_12, (
        f"no cooldown stall after >=12 resumed handshakes: total={total_resumed}"
    )
    assert redirect_sent, "redirect recovery stimulus was not applied"
    assert fires_at_redirect is not None
    assert total_resumed > fires_at_redirect, (
        "no handshake after redirect during cooldown"
    )
    assert fires_after_gap >= 2, (
        f"no resumed handshakes after cooldown gap: {fires_after_gap}"
    )

    # Drain remaining eligible slots, then complete them normally.
    for _ in range(40):
        if tuple(sorted(env.ledger.scheduled_slots())) == tuple(sorted(slots)):
            break
        out = await env.drive_cycle(ready=ready)
        for response in out.responses:
            assert response.replay_queue_idx in slots
            env.check_replay(response, slot=response.replay_queue_idx)
    assert tuple(sorted(env.ledger.scheduled_slots())) == tuple(sorted(slots))
    await complete_all(env, slots)
    # Clean up any other allocated slots (from the original/extra batches).
    for slot in list(env.ledger.outstanding_slots()):
        alloc_obj = next(
            (alloc for s, alloc in all_items if s == slot),
            None,
        )
        assert alloc_obj is not None
        await pulse_redirect(env, alloc_obj.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0
