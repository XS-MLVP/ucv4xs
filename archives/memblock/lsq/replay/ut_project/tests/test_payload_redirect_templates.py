"""Implemented scenarios: payload entrance/flags, redirect, and recycle."""

from __future__ import annotations

import pytest

from env.transactions import (
    CAUSE_DM,
    CAUSE_DR,
    CAUSE_FF,
    CAUSE_UNCACHE,
    LqPtr,
    RobPtr,
    SqPtr,
)
from _lqr_support import (
    assert_slots_never_selected,
    build_enq,
    collect_fires,
    complete_all,
    completion_request,
    drive_with_raw,
    enqueue_batched,
    expect_slot_fire,
    fill_slots,
    owner_alloc_seq,
    pulse,
    pulse_redirect,
    redirect_ports,
    reset_env,
    step_cycle,
)


@pytest.mark.scenario("SC-PAYLOAD-ENTRANCE-FLAGS")
async def test_sc_payload_entrance_flags(env):
    # C_DM: entrance=0x02, forwardDChannel=1; update mshrId via feedback.
    await reset_env(env)
    slot, alloc = (await fill_slots(env, 1, uid_start=1, ready=(0, 0, 0)))[0]
    req = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DM,
        handled_by_mshr=1,
        mshr_id=5,
    )
    assert (await env.offer(req)).accepted(0)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=5)
    r1 = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert r1.field("entrance") == 0x02
    assert r1.field("forwardDChannel") == 1
    assert r1.field("uncacheReplay") == 0 and r1.field("ncReplay") == 0
    assert r1.field("mshrId") == 5
    refeed = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DM,
        is_load_replay=1,
        need_rep=1,
        handled_by_mshr=1,
        mshr_id=9,
        vaddr=0x88,
    )
    assert (await env.offer(refeed)).accepted(0)
    await pulse(env, io_loadWakeup_0_valid=1, io_loadWakeup_0_bits_mshrId=9)
    r2 = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert r2.field("mshrId") == 9
    assert r2.field("entrance") == 0x02
    assert r2.field("forwardDChannel") == 1
    await env.complete(slot)

    # C_FF: high selection group but entrance=0x08 (paired control vs C_DM).
    await reset_env(env)
    slot, alloc = (await fill_slots(env, 1, uid_start=2, ready=(0, 0, 0)))[0]
    ff_sq = SqPtr(0, 0, 5)
    req = build_enq(
        slot, alloc.rob_idx, alloc.lq_idx, CAUSE_FF, data_inv_sq_idx=ff_sq
    )
    out = await drive_with_raw(
        env,
        enqs=[req],
        ready=(0, 0, 0),
        raw={
            "io_storeDataWrite_0_valid": 1,
            "io_storeDataWrite_0_bits_first_flag": 0,
            "io_storeDataWrite_0_bits_second_flag": 0,
            "io_storeDataWrite_0_bits_value": 5,
        },
    )
    assert out.enq_events[0].accepted
    r = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert r.field("entrance") == 0x08
    assert r.field("forwardDChannel") == 0
    assert r.field("uncacheReplay") == 0 and r.field("ncReplay") == 0
    await env.complete(slot)

    # C_UNCACHE nc=0: entrance=0x02, uncacheReplay=1, ncReplay=0.
    await reset_env(env)
    req_alloc = owner_alloc_seq(0, 30)
    out = await env.alloc(req_alloc)
    slot = out.slot(0)
    req = build_enq(
        slot, req_alloc.rob_idx, req_alloc.lq_idx, CAUSE_UNCACHE, nc=0
    )
    assert (await env.offer(req)).accepted(0)
    await pulse(
        env,
        io_mmioWakeup_valid=1,
        io_mmioWakeup_bits_flag=req_alloc.lq_idx.flag,
        io_mmioWakeup_bits_value=req_alloc.lq_idx.value,
    )
    r = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert r.field("entrance") == 0x02
    assert r.field("uncacheReplay") == 1
    assert r.field("ncReplay") == 0
    assert r.field("forwardDChannel") == 0
    refeed = build_enq(
        slot,
        req_alloc.rob_idx,
        req_alloc.lq_idx,
        CAUSE_UNCACHE,
        is_load_replay=1,
        need_rep=1,
        nc=0,
        handled_by_mshr=1,
        mshr_id=7,
        vaddr=0x99,
    )
    assert (await env.offer(refeed)).accepted(0)
    await pulse(
        env,
        io_mmioWakeup_valid=1,
        io_mmioWakeup_bits_flag=req_alloc.lq_idx.flag,
        io_mmioWakeup_bits_value=req_alloc.lq_idx.value,
    )
    r2 = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert r2.field("mshrId") == 7
    assert r2.field("uncacheReplay") == 1 and r2.field("ncReplay") == 0
    await env.complete(slot)

    # C_UNCACHE nc=1: ncReplay=1.
    await reset_env(env)
    req_alloc = owner_alloc_seq(0, 31)
    out = await env.alloc(req_alloc)
    slot = out.slot(0)
    req = build_enq(
        slot, req_alloc.rob_idx, req_alloc.lq_idx, CAUSE_UNCACHE, nc=1
    )
    assert (await env.offer(req)).accepted(0)
    await pulse(
        env,
        io_ncWakeup_valid=1,
        io_ncWakeup_bits_flag=req_alloc.lq_idx.flag,
        io_ncWakeup_bits_value=req_alloc.lq_idx.value,
    )
    r = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert r.field("entrance") == 0x02
    assert r.field("uncacheReplay") == 1
    assert r.field("ncReplay") == 1
    await env.complete(slot)

    # Low group C_DR: entrance=0x08, all flags zero.
    await reset_env(env)
    slot, alloc = (await fill_slots(env, 1, uid_start=3, ready=(0, 0, 0)))[0]
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_DR)
    assert (await env.offer(req)).accepted(0)
    r = await expect_slot_fire(env, slot, timeout_cycles=8)
    assert r.field("entrance") == 0x08
    assert r.field("forwardDChannel") == 0
    assert r.field("uncacheReplay") == 0 and r.field("ncReplay") == 0
    await env.complete(slot)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-REDIRECT-CANCEL-STATES")
async def test_sc_redirect_cancel_states(env):
    # 1. Pending slot cancellation.
    await reset_env(env)
    slot, alloc = (await fill_slots(env, 1, uid_start=1, ready=(0, 0, 0)))[0]
    await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    after = await env.drive_cycle(ready=(0, 0, 0))
    assert after.sample.output("io_replayAllocate") == 0
    await assert_slots_never_selected(env, [slot], 3, ready=(1, 1, 1))

    # 2. Blocked cause slot cancellation.
    await reset_env(env)
    slot, alloc = (await fill_slots(env, 1, uid_start=2, ready=(0, 0, 0)))[0]
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_DM, handled_by_mshr=1, mshr_id=5)
    assert (await env.offer(req)).accepted(0)
    await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    await assert_slots_never_selected(env, [slot], 4, ready=(1, 1, 1))

    # 3. s1 held with ready=0: current redirect suppresses valid combinationally.
    await reset_env(env)
    slot, alloc = (await fill_slots(env, 1, uid_start=3, ready=(0, 0, 0)))[0]
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_DR)
    assert (await env.offer(req)).accepted(0)
    for _ in range(4):
        held = await env.drive_cycle(ready=(0, 0, 0))
        if held.sample.output(f"io_replay_{slot % 3}_valid"):
            break
    assert held.sample.output(f"io_replay_{slot % 3}_valid") == 1
    cancelled = await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert cancelled.sample.output(f"io_replay_{slot % 3}_valid") == 0
    assert env.ledger.outstanding_slots() == ()
    await assert_slots_never_selected(env, [slot], 4, ready=(1, 1, 1))

    # 4. Handshaked awaiting feedback cancellation.
    await reset_env(env)
    slot, alloc = (await fill_slots(env, 1, uid_start=4, ready=(0, 0, 0)))[0]
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_DR)
    assert (await env.offer(req)).accepted(0)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    assert slot in env.ledger.outstanding_slots()
    await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    await assert_slots_never_selected(env, [slot], 4, ready=(1, 1, 1))

    # 5. Same-cycle alloc + redirect: old UID cancelled by lastRedirect next cycle.
    await reset_env(env)
    req = owner_alloc_seq(0, 50)
    out = await drive_with_raw(
        env,
        allocs=[req],
        ready=(0, 0, 0),
        raw=redirect_ports(req.rob_idx, level=1),
    )
    new_slot = out.alloc_events[0].slot
    assert new_slot in env.ledger.outstanding_slots()
    nxt = await env.drive_cycle(ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    nxt2 = await env.drive_cycle(ready=(0, 0, 0))
    assert nxt2.sample.output("io_replayAllocate") == 0
    await assert_slots_never_selected(env, [new_slot], 4, ready=(1, 1, 1))

    # 6. Non-matching survivor continues and completes.
    await reset_env(env)
    items = await fill_slots(env, 6, uid_start=60, ready=(0, 0, 0))
    groups = {0: [], 1: [], 2: []}
    for s, a in items:
        groups[s % 3].append((s, a))
    victim_slot, victim_alloc = groups[0][1]
    surv_slot, surv_alloc = groups[1][0]
    enqs = [
        build_enq(victim_slot, victim_alloc.rob_idx, victim_alloc.lq_idx, CAUSE_DR, lane=0),
        build_enq(surv_slot, surv_alloc.rob_idx, surv_alloc.lq_idx, CAUSE_DR, lane=1),
    ]
    out = await env.drive_cycle(enqs=enqs, ready=(0, 0, 0))
    assert out.enq_events[0].accepted and out.enq_events[1].accepted
    await env.drive_cycle(ready=(0, 0, 0))
    await pulse_redirect(env, victim_alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert victim_slot not in env.ledger.outstanding_slots()
    assert surv_slot in env.ledger.outstanding_slots()
    await expect_slot_fire(env, surv_slot, timeout_cycles=8)
    await env.complete(surv_slot)
    for s, a in items:
        if s in env.ledger.outstanding_slots():
            await pulse_redirect(env, a.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()

    # 7. RobPtr needFlush wrap and former/latter cases.
    await reset_env(env)
    wrap_req = owner_alloc_seq(0, 70, rob_flag=1)
    # make rob_value 0x02 explicitly
    from _lqr_support import owner_alloc_values
    wrap_req = owner_alloc_values(0, 0x02, 0x20, rob_flag=1, is_former=0)
    out = await env.alloc(wrap_req)
    wrap_slot = out.slot(0)
    wrap_redirect = RobPtr(flag=0, value=0xFE, is_former=0)
    await drive_with_raw(
        env,
        ready=(0, 0, 0),
        raw=redirect_ports(wrap_redirect, level=0),
    )
    assert wrap_slot not in env.ledger.outstanding_slots()

    former_req = owner_alloc_values(0, 0x10, 0x21, rob_flag=0, is_former=0)
    out = await env.alloc(former_req)
    former_slot = out.slot(0)
    await drive_with_raw(
        env,
        ready=(0, 0, 0),
        raw=redirect_ports(RobPtr(flag=0, value=0x10, is_former=1), level=0),
    )
    assert former_slot not in env.ledger.outstanding_slots()

    surv_req = owner_alloc_values(0, 0x10, 0x22, rob_flag=0, is_former=1)
    out = await env.alloc(surv_req)
    surv2_slot = out.slot(0)
    await drive_with_raw(
        env,
        ready=(0, 0, 0),
        raw=redirect_ports(RobPtr(flag=0, value=0x10, is_former=0), level=0),
    )
    assert surv2_slot in env.ledger.outstanding_slots()
    await pulse_redirect(env, surv_req.rob_idx, level=1, ready=(0, 0, 0))
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-REDIRECT-RELEASE-OVERLAP")
async def test_sc_redirect_release_overlap(env):
    # 1. Same-cycle completion feedback + matching redirect on same slot:
    #    cancelEnq rejects feedback, redirect releases once.
    await reset_env(env)
    slot, alloc = (await fill_slots(env, 1, uid_start=1, ready=(0, 0, 0)))[0]
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_DR)
    assert (await env.offer(req)).accepted(0)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    comp = completion_request(env, slot, lane=0)
    out = await drive_with_raw(
        env,
        enqs=[comp],
        ready=(0, 0, 0),
        raw=redirect_ports(alloc.rob_idx, level=1),
    )
    assert not out.enq_events[0].accepted
    assert out.enq_events[0].reason == "cancelled"
    assert env.ledger.outstanding_slots() == ()
    assert len(env.ledger.cancellations) == 1
    assert len(env.ledger.completions) == 0
    await assert_slots_never_selected(env, [slot], 3, ready=(1, 1, 1))

    # 2. Matching UID enqueue during redirect-valid cycle is rejected.
    await reset_env(env)
    slot, alloc = (await fill_slots(env, 1, uid_start=2, ready=(0, 0, 0)))[0]
    enq = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_DR)
    out = await drive_with_raw(
        env,
        enqs=[enq],
        ready=(0, 0, 0),
        raw=redirect_ports(alloc.rob_idx, level=1),
    )
    assert not out.enq_events[0].accepted
    assert out.enq_events[0].kind == "rejected"
    assert env.ledger.outstanding_slots() == ()

    # 3. Same-cycle alloc matching redirect: cancelled by lastRedirect next cycle.
    await reset_env(env)
    req_alloc = owner_alloc_seq(0, 30)
    out = await drive_with_raw(
        env,
        allocs=[req_alloc],
        ready=(0, 0, 0),
        raw=redirect_ports(req_alloc.rob_idx, level=1),
    )
    new_slot = out.alloc_events[0].slot
    assert new_slot in env.ledger.outstanding_slots()
    await env.drive_cycle(ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    await assert_slots_never_selected(env, [new_slot], 3, ready=(1, 1, 1))

    # 4. Multi-lane independent feedback with non-matching redirect control.
    await reset_env(env)
    items = await fill_slots(env, 3, uid_start=40, ready=(0, 0, 0))
    slots = [s for s, _ in items]
    await enqueue_batched(env, items, CAUSE_DR, ready=(0, 0, 0))
    await collect_fires(env, slots, ready=(1, 1, 1), max_cycles=30)
    reqs = [
        completion_request(env, slot, lane=lane)
        for lane, slot in enumerate(slots)
    ]
    nonmatch = RobPtr(flag=1, value=0xFF, is_former=0)
    comp_before = len(env.ledger.completions)
    cancel_before = len(env.ledger.cancellations)
    out = await drive_with_raw(
        env,
        enqs=reqs,
        ready=(0, 0, 0),
        raw=redirect_ports(nonmatch, level=1),
    )
    for lane in range(3):
        assert out.enq_events[lane].accepted
    assert env.ledger.outstanding_slots() == ()
    assert len(env.ledger.completions) - comp_before == 3
    assert len(env.ledger.cancellations) - cancel_before == 0
    await assert_slots_never_selected(env, slots, 3, ready=(1, 1, 1))
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-RECYCLE-MULTI-ROUND")
async def test_sc_recycle_multi_round(env):
    await reset_env(env)
    all_slots = list(range(36))

    # Round 1: fill, enqueue, fire, complete all 36.
    items1 = await fill_slots(env, 36, uid_start=100, ready=(0, 0, 0))
    assert sorted(s for s, _ in items1) == all_slots
    await enqueue_batched(env, items1, CAUSE_DR, ready=(0, 0, 0))
    await collect_fires(env, all_slots, ready=(1, 1, 1), max_cycles=200)
    await complete_all(env, all_slots)
    for _ in range(2):
        await env.drive_cycle(ready=(1, 1, 1))
    assert env.latest_sample.output("io_replayAllocate") == 0
    assert env.latest_sample.output("io_lqFull") == 0

    # Round 2: reuse all slots with fresh UIDs; release half via feedback and
    # half via redirect to vary FreeList tail alignment.
    items2 = await fill_slots(env, 36, uid_start=500, ready=(0, 0, 0))
    assert sorted(s for s, _ in items2) == all_slots
    await enqueue_batched(env, items2, CAUSE_DR, ready=(0, 0, 0))
    await collect_fires(env, all_slots, ready=(1, 1, 1), max_cycles=200)
    half = 18
    await complete_all(env, all_slots[:half])
    for slot, alloc in items2[half:]:
        await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()
    for _ in range(2):
        await env.drive_cycle(ready=(1, 1, 1))

    # Round 3: fresh identities and payload (mshrId/vaddr) after reuse; include
    # same-cycle release+reallocate boundary and reclaim latency measurement.
    items3 = await fill_slots(env, 36, uid_start=900, ready=(0, 0, 0))
    assert sorted(s for s, _ in items3) == all_slots
    await enqueue_batched(
        env, items3, CAUSE_DR, ready=(0, 0, 0),
        handled_by_mshr=1, mshr_id=5, vaddr=0x123,
    )
    responses = await collect_fires(env, all_slots, ready=(1, 1, 1), max_cycles=200)
    for response in responses.values():
        assert response.field("mshrId") == 5
        assert response.field("vaddr") == 0x123

    slot_a, alloc_a = items3[0]
    slot_b, alloc_b = items3[1]
    out = await env.drive_cycle(
        enqs=[completion_request(env, slot_a, lane=0)], ready=(0, 0, 0)
    )
    assert out.enq_events[0].accepted
    release_cycle = out.sample.cycle
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    # Same cycle: complete slot_b and allocate a fresh UID reusing slot_a.
    req_n = owner_alloc_seq(0, 1200)
    out = await env.drive_cycle(
        allocs=[req_n],
        enqs=[completion_request(env, slot_b, lane=0)],
        ready=(0, 0, 0),
    )
    assert out.enq_events[0].accepted
    new_slot = out.alloc_events[0].slot
    assert new_slot == slot_a and new_slot != slot_b
    latency = out.sample.cycle - release_cycle
    assert latency >= 2, f"reclaim latency too small: {latency}"
    # Enqueue/fire/complete the newly allocated slot, then release the rest.
    req_enq_n = build_enq(
        new_slot, req_n.rob_idx, req_n.lq_idx, CAUSE_DR,
        handled_by_mshr=1, mshr_id=5, vaddr=0x456,
    )
    assert (await env.offer(req_enq_n)).accepted(0)
    await expect_slot_fire(env, new_slot, timeout_cycles=8)
    remaining = list(env.ledger.outstanding_slots())
    await complete_all(env, remaining)
    for _ in range(2):
        await env.drive_cycle(ready=(1, 1, 1))
    assert env.latest_sample.output("io_replayAllocate") == 0
    await assert_slots_never_selected(env, all_slots, 3, ready=(1, 1, 1))
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0
