"""Implemented scenarios: specialMode, status/credit/occupancy, and idle."""

from __future__ import annotations

from dataclasses import replace

import pytest

from env.transactions import (
    CAUSE_BC,
    CAUSE_DM,
    CAUSE_DR,
    CAUSE_FF,
    CAUSE_MA,
    CAUSE_NK,
    CAUSE_RAR,
    CAUSE_RAW,
    CAUSE_TM,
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
    enter_special_mode,
    expect_slot_fire,
    fill_slots,
    owner_alloc_seq,
    owner_alloc_values,
    pulse,
    pulse_redirect,
    redirect_ports,
    reset_env,
    step_cycle,
)


@pytest.mark.scenario("SC-SPECIAL-ENTRY-EXIT")
async def test_sc_special_entry_exit(env):
    # Negative: head held only 100 cycles, then moved; never enters specialMode.
    await reset_env(env)
    start = len(env.checker.samples)
    env.set_inputs(
        io_robHeadPtr_flag=0,
        io_robHeadPtr_value=0x33,
        io_robHeadPtr_isFormer=0,
        io_robHeadIsLoad=1,
    )
    await env.step(100)
    env.set_inputs(io_robHeadPtr_value=0x34)
    await env.step(5)
    assert all(
        sample.output("io_specialMode") == 0
        for sample in env.checker.samples[start:]
    )

    # Negative: head held only 100 cycles, then robHeadIsLoad drops; never enters.
    await reset_env(env)
    start = len(env.checker.samples)
    env.set_inputs(
        io_robHeadPtr_flag=0,
        io_robHeadPtr_value=0x35,
        io_robHeadPtr_isFormer=0,
        io_robHeadIsLoad=1,
    )
    await env.step(100)
    env.set_inputs(io_robHeadIsLoad=0)
    await env.step(5)
    assert all(
        sample.output("io_specialMode") == 0
        for sample in env.checker.samples[start:]
    )

    # Main entry: hold same ROB head/load with a same-slot refeed midway;
    # specialMode asserts at/after 2048 consecutive cycles without resetting
    # the residency counter for a same-slot feedback update.
    await reset_env(env)
    start = len(env.checker.samples)
    env.set_inputs(
        io_robHeadPtr_flag=0,
        io_robHeadPtr_value=0x33,
        io_robHeadPtr_isFormer=0,
        io_robHeadIsLoad=1,
    )
    await env.step(1000)
    slot, alloc = (await fill_slots(env, 1, uid_start=1, ready=(0, 0, 0)))[0]
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_DR)
    assert (await env.offer(req)).accepted(0)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    refeed = build_enq(
        slot,
        alloc.rob_idx,
        alloc.lq_idx,
        CAUSE_DR,
        lane=0,
        is_load_replay=1,
        need_rep=1,
    )
    refeed_out = await env.offer(refeed)
    assert refeed_out.accepted(0)
    assert refeed_out.event(0).kind == "refeed"
    await expect_slot_fire(env, slot, timeout_cycles=8)
    assert (await env.complete(slot)).accepted(0)
    await env.step(1060)
    entry_samples = env.checker.samples[start:]
    high_indices = [
        idx for idx, sample in enumerate(entry_samples)
        if sample.output("io_specialMode") == 1
    ]
    assert high_indices, "specialMode never asserted after sustained ROB head"
    first_high = high_indices[0]
    assert first_high >= 2048, f"specialMode entered too early at {first_high}"
    assert first_high <= 2065, f"specialMode entered too late at {first_high}"
    assert entry_samples[-1].output("io_specialMode") == 1

    # Exit 1: ROB head pointer moves.
    env.set_inputs(io_robHeadPtr_value=0x34)
    await env.step(2)
    assert env.latest_sample.output("io_specialMode") == 0

    # Exit 2: robHeadIsLoad drops to 0.
    env.set_inputs(
        io_robHeadPtr_flag=0, io_robHeadPtr_value=0x40,
        io_robHeadPtr_isFormer=0, io_robHeadIsLoad=1,
    )
    await env.step(2055)
    assert env.latest_sample.output("io_specialMode") == 1
    env.set_inputs(io_robHeadIsLoad=0)
    await env.step(2)
    assert env.latest_sample.output("io_specialMode") == 0

    # Exit 3: matching redirect flush of the ROB head.
    env.set_inputs(
        io_robHeadPtr_flag=0, io_robHeadPtr_value=0x40,
        io_robHeadPtr_isFormer=0, io_robHeadIsLoad=1,
    )
    await env.step(2055)
    assert env.latest_sample.output("io_specialMode") == 1
    await pulse_redirect(
        env, RobPtr(flag=0, value=0x40, is_former=0), level=1, ready=(0, 0, 0)
    )
    await env.step(2)
    assert env.latest_sample.output("io_specialMode") == 0

    # Exit 4: only robHeadPtr_isFormer changes (same flag/value).
    await reset_env(env)
    env.set_inputs(
        io_robHeadPtr_flag=0, io_robHeadPtr_value=0x41,
        io_robHeadPtr_isFormer=0, io_robHeadIsLoad=1,
    )
    await env.step(2055)
    assert env.latest_sample.output("io_specialMode") == 1
    env.set_inputs(io_robHeadPtr_isFormer=1)
    await env.step(2)
    assert env.latest_sample.output("io_specialMode") == 0

    # Exit 5: ROB head pointer wraps 0xFF -> 0x00 with flag increment.
    await reset_env(env)
    env.set_inputs(
        io_robHeadPtr_flag=0, io_robHeadPtr_value=0xFF,
        io_robHeadPtr_isFormer=0, io_robHeadIsLoad=1,
    )
    await env.step(2055)
    assert env.latest_sample.output("io_specialMode") == 1
    env.set_inputs(io_robHeadPtr_flag=1, io_robHeadPtr_value=0x00)
    await env.step(2)
    assert env.latest_sample.output("io_specialMode") == 0

    env.set_inputs(
        io_robHeadPtr_flag=0, io_robHeadPtr_value=0,
        io_robHeadPtr_isFormer=0, io_robHeadIsLoad=0,
    )
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-SPECIAL-SELECTION-LIMIT")
async def test_sc_special_selection_limit(env):
    await reset_env(env)
    head = RobPtr(flag=0, value=0x50, is_former=0)
    await enter_special_mode(env, head, cycles=2055)
    assert env.latest_sample.output("io_specialMode") == 1
    env.set_inputs(io_ldWbPtr_flag=0, io_ldWbPtr_value=0x20)
    items = await fill_slots(
        env,
        3,
        uid_start=10,
        ready=(0, 0, 0),
        alloc_factory=lambda seq_i, lane: owner_alloc_values(
            lane,
            rob_value=0x70 + seq_i,
            lq_value={10: 0x20, 11: 0x21, 12: 0x22}[seq_i],
        ),
    )
    slot_a, alloc_a = items[0]
    slot_b, alloc_b = items[1]
    slot_c, alloc_c = items[2]
    await enqueue_batched(
        env, [items[0], items[1], items[2]], CAUSE_DR, ready=(0, 0, 0)
    )
    fired_a = False
    for _ in range(8):
        out = await env.drive_cycle(ready=(1, 1, 1))
        for response in out.responses:
            assert response.replay_queue_idx == slot_a, (
                f"specialMode selected non-head-lqIdx slot {response.replay_queue_idx}"
            )
            env.check_replay(response, slot=slot_a)
            fired_a = True
        for lane in range(3):
            if out.sample.output(f"io_replay_{lane}_valid"):
                idx = out.sample.output(f"io_replay_{lane}_bits_replayQueueIdx")
                assert idx not in (slot_b, slot_c), (
                    f"specialMode selected non-ldWbPtr slot {idx}"
                )
        if fired_a:
            break
    assert fired_a, "allowed lqIdx==ldWbPtr slot did not fire in specialMode"
    await env.complete(slot_a)
    # Other slots remain unselectable while specialMode and ldWbPtr are unchanged.
    await assert_slots_never_selected(
        env, [slot_b, slot_c], 4, ready=(1, 1, 1)
    )
    # Advance ldWbPtr while specialMode is still active: next matching slot fires.
    env.set_inputs(io_ldWbPtr_flag=0, io_ldWbPtr_value=0x21)
    assert env.latest_sample.output("io_specialMode") == 1
    await expect_slot_fire(env, slot_b, timeout_cycles=8)
    await env.complete(slot_b)
    await assert_slots_never_selected(env, [slot_c], 4, ready=(1, 1, 1))
    # Exit specialMode; the remaining slot becomes selectable normally.
    env.set_inputs(
        io_robHeadPtr_flag=0, io_robHeadPtr_value=0,
        io_robHeadPtr_isFormer=0, io_robHeadIsLoad=0,
    )
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    assert env.latest_sample.output("io_specialMode") == 0
    await expect_slot_fire(env, slot_c, timeout_cycles=8)
    await env.complete(slot_c)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-SPECIAL-REQUEST-CTM")
async def test_sc_special_request_ctm(env):
    # Outside specialMode: marked C_TM nonblocking, ordinary waits for hint.
    await reset_env(env)
    items = await fill_slots(env, 2, uid_start=1, ready=(0, 0, 0))
    s_mark, a_mark = items[0]
    s_norm, a_norm = items[1]
    marked = build_enq(
        s_mark, a_mark.rob_idx, a_mark.lq_idx, CAUSE_TM,
        tlb_id=4, special_mode_request=1,
    )
    assert (await env.offer(marked)).accepted(0)
    await expect_slot_fire(env, s_mark, timeout_cycles=8)
    await env.complete(s_mark)
    normal = build_enq(
        s_norm, a_norm.rob_idx, a_norm.lq_idx, CAUSE_TM,
        tlb_id=5, special_mode_request=0,
    )
    assert (await env.offer(normal)).accepted(0)
    await assert_slots_never_selected(env, [s_norm], 4)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=5,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    await expect_slot_fire(env, s_norm, timeout_cycles=8)
    await env.complete(s_norm)

    # Inside specialMode with lqIdx==ldWbPtr: marked fires, ordinary waits.
    await reset_env(env)
    head = RobPtr(flag=0, value=0x60, is_former=0)
    await enter_special_mode(env, head, cycles=2055)
    assert env.latest_sample.output("io_specialMode") == 1
    env.set_inputs(io_ldWbPtr_flag=0, io_ldWbPtr_value=0x30)
    items = await fill_slots(
        env,
        2,
        uid_start=20,
        ready=(0, 0, 0),
        alloc_factory=lambda seq_i, lane: owner_alloc_values(
            lane, rob_value=0x80 + seq_i, lq_value=0x30
        ),
    )
    s_mark, a_mark = items[0]
    s_norm, a_norm = items[1]
    marked = build_enq(
        s_mark, a_mark.rob_idx, a_mark.lq_idx, CAUSE_TM,
        tlb_id=6, special_mode_request=1,
    )
    assert (await env.offer(marked)).accepted(0)
    await expect_slot_fire(env, s_mark, timeout_cycles=8)
    await env.complete(s_mark)
    normal = build_enq(
        s_norm, a_norm.rob_idx, a_norm.lq_idx, CAUSE_TM,
        tlb_id=7, special_mode_request=0,
    )
    assert (await env.offer(normal)).accepted(0)
    await assert_slots_never_selected(env, [s_norm], 4)
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=7,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    await expect_slot_fire(env, s_norm, timeout_cycles=8)
    await env.complete(s_norm)
    env.set_inputs(
        io_robHeadPtr_flag=0, io_robHeadPtr_value=0,
        io_robHeadPtr_isFormer=0, io_robHeadIsLoad=0,
    )
    await env.step(2)
    assert env.latest_sample.output("io_specialMode") == 0
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


def _perf_events(sample):
    enq_new = 0
    causes = {9: 0, 10: 0, 11: 0, 2: 0, 3: 0, 8: 0, 5: 0, 4: 0, 6: 0}
    for lane in range(3):
        if sample.input(f"io_enq_{lane}_valid") and not sample.input(
            f"io_enq_{lane}_bits_isLoadReplay"
        ):
            enq_new += 1
            for code in causes:
                if sample.input(f"io_enq_{lane}_bits_rep_info_cause_{code}"):
                    causes[code] += 1
    fires = sum(
        1
        for lane in range(3)
        if sample.output(f"io_replay_{lane}_valid")
        and sample.input(f"io_replay_{lane}_ready")
    )
    blocked = sum(
        1
        for lane in range(3)
        if sample.output(f"io_replay_{lane}_valid")
        and not sample.input(f"io_replay_{lane}_ready")
    )
    full = sample.output("io_lqFull")
    order = [9, 10, 11, 2, 3, 8, 5, 4, 6]
    return [enq_new, fires, blocked, full] + [causes[c] for c in order]


@pytest.mark.scenario("SC-STATUS-PERF")
async def test_sc_status_perf(env):
    await reset_env(env)
    # Phase A: 9 different causes enqueued with ready=0 (3 per cycle).
    # Cause-phase entries get high ROB ids so their cleanup redirects do not
    # flush the three direct-cause slots kept for the fire-count phase.
    def _perf_alloc(seq_i, lane):
        rob_v = 200 + (seq_i - 1) if seq_i <= 9 else seq_i - 9
        return owner_alloc_values(
            lane, rob_value=rob_v, lq_value=(seq_i * 5 + 0x13) % 120
        )

    items = await fill_slots(
        env, 12, uid_start=1, ready=(0, 0, 0), alloc_factory=_perf_alloc
    )
    cause_specs = [
        (CAUSE_RAR, {}),
        (CAUSE_RAW, {"uop_overrides": {"sq_idx": SqPtr(0, 0, 5)}}),
        (CAUSE_NK, {}),
        (CAUSE_MA, {"addr_inv_sq_idx": SqPtr(0, 0, 5)}),
        (CAUSE_TM, {"tlb_id": 3}),
        (CAUSE_BC, {}),
        (CAUSE_DR, {}),
        (CAUSE_FF, {"data_inv_sq_idx": SqPtr(0, 0, 5)}),
        (CAUSE_DM, {"handled_by_mshr": 1, "mshr_id": 5}),
    ]
    cause_items = items[:9]
    for batch_start in range(0, 9, 3):
        reqs = []
        for lane in range(3):
            slot, alloc = cause_items[batch_start + lane]
            cause, kwargs = cause_specs[batch_start + lane]
            reqs.append(
                build_enq(slot, alloc.rob_idx, alloc.lq_idx, cause, lane=lane, **kwargs)
            )
        out = await env.drive_cycle(enqs=reqs, ready=(0, 0, 0))
        for lane in range(3):
            assert out.enq_events[lane].accepted
    await env.drive_cycle(ready=(0, 0, 0))
    for slot, alloc in cause_items:
        await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))

    # Phase B: 3 direct-cause slots for blocked count and 3-lane fire count.
    fire_items = items[9:12]
    fire_slots = [s for s, _ in fire_items]
    await enqueue_batched(env, fire_items, CAUSE_DR, ready=(0, 0, 0))
    for _ in range(3):
        await env.drive_cycle(ready=(0, 0, 0))
    fire_out = await env.drive_cycle(ready=(1, 1, 1))
    assert len(fire_out.responses) == 3
    await complete_all(env, fire_slots)

    # Phase C: fill to 36 slots to exercise lqFull perf event.
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    all_items = await fill_slots(env, 36, uid_start=300, ready=(0, 0, 0))
    all_slots = [s for s, _ in all_items]
    await env.drive_cycle(ready=(0, 0, 0))
    await enqueue_batched(
        env, all_items, CAUSE_DR, ready=(0, 0, 0),
        handled_by_mshr=1, mshr_id=5,
    )
    await collect_fires(env, all_slots, ready=(1, 1, 1), max_cycles=200)
    await complete_all(env, all_slots)
    for _ in range(4):
        await env.drive_cycle(ready=(0, 0, 0))

    samples = env.checker.samples
    assert len(samples) > 10
    observed = set()
    for idx in range(2, len(samples)):
        expected = _perf_events(samples[idx - 2])
        actual = [samples[idx].output(f"io_perf_{k}_value") for k in range(13)]
        assert actual == expected, (
            f"perf mismatch at sample {idx} (cycle {samples[idx].cycle}): "
            f"expected={expected}, actual={actual}"
        )
        for k, val in enumerate(actual):
            if val:
                observed.add(k)
    assert observed == set(range(13)), f"not all perf outputs observed nonzero: {observed}"
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-STATUS-CREDIT")
async def test_sc_status_credit(env):
    # Returned counts 3 and 0 on adjacent cycles.
    await reset_env(env)
    items = await fill_slots(env, 3, uid_start=1, ready=(0, 0, 0))
    slots = [s for s, _ in items]
    await enqueue_batched(env, items, CAUSE_DR, ready=(0, 0, 0))
    await collect_fires(env, slots, ready=(1, 1, 1), max_cycles=30)
    reqs = [
        completion_request(env, slot, lane=lane)
        for lane, slot in enumerate(slots)
    ]
    comp_out = await env.drive_cycle(enqs=reqs, ready=(0, 0, 0))
    for lane in range(3):
        assert comp_out.enq_events[lane].accepted
    next_sample = (await env.drive_cycle(ready=(0, 0, 0))).sample
    assert next_sample.output("io_creditUpdate_returned") == 3
    zero_sample = (await env.drive_cycle(ready=(0, 0, 0))).sample
    assert zero_sample.output("io_creditUpdate_returned") == 0
    # Single completion -> returned 1 on next cycle.
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    one_item = await fill_slots(env, 1, uid_start=40, ready=(0, 0, 0))
    slot1, alloc1 = one_item[0]
    req = build_enq(slot1, alloc1.rob_idx, alloc1.lq_idx, CAUSE_DR)
    assert (await env.offer(req)).accepted(0)
    await expect_slot_fire(env, slot1, timeout_cycles=8)
    await env.complete(slot1)
    after_one = (await env.drive_cycle(ready=(0, 0, 0))).sample
    assert after_one.output("io_creditUpdate_returned") == 1
    after_zero = (await env.drive_cycle(ready=(0, 0, 0))).sample
    assert after_zero.output("io_creditUpdate_returned") == 0

    # Snapshot valid/bits: redirect one of four slots, snapshot ~2 cycles later.
    await reset_env(env)
    def _credit_alloc(seq_i, lane):
        rob_v = 254 if seq_i == 100 else seq_i - 100 + 10
        return owner_alloc_values(
            lane, rob_value=rob_v, lq_value=(seq_i * 5 + 0x13) % 120
        )

    items4 = await fill_slots(
        env, 4, uid_start=100, ready=(0, 0, 0), alloc_factory=_credit_alloc
    )
    victim_slot, victim_alloc = items4[0]
    redir_out = await pulse_redirect(
        env, victim_alloc.rob_idx, level=1, ready=(0, 0, 0)
    )
    t1 = (await env.drive_cycle(ready=(0, 0, 0))).sample
    t2 = (await env.drive_cycle(ready=(0, 0, 0))).sample
    t3 = (await env.drive_cycle(ready=(0, 0, 0))).sample
    assert t1.output("io_creditUpdate_snapshot_valid") == 0
    assert t2.output("io_creditUpdate_snapshot_valid") == 1
    assert t2.output("io_creditUpdate_snapshot_bits") == 3
    assert t3.output("io_creditUpdate_snapshot_valid") == 0
    for slot, alloc in items4[1:]:
        await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    assert env.ledger.outstanding_slots() == ()

    # borrowAllowed: head load with live ldWbPtr owner, then clear on move /
    # non-load / redirect / release.
    await reset_env(env)
    env.set_inputs(
        io_robHeadPtr_flag=0, io_robHeadPtr_value=0x11,
        io_robHeadPtr_isFormer=0, io_robHeadIsLoad=1,
    )
    await env.step(2)
    env.set_inputs(io_ldWbPtr_flag=0, io_ldWbPtr_value=0x20)
    req_alloc = owner_alloc_values(0, 0x55, 0x20)
    out = await env.alloc(req_alloc)
    seen_one = False
    for _ in range(4):
        cyc = await env.drive_cycle(ready=(0, 0, 0))
        if cyc.sample.output("io_creditUpdate_borrowAllowed") == 1:
            seen_one = True
            break
    assert seen_one, "borrowAllowed never asserted for live ldWbPtr owner"
    env.set_inputs(io_robHeadPtr_value=0x12)
    for _ in range(2):
        cyc = await env.drive_cycle(ready=(0, 0, 0))
    assert cyc.sample.output("io_creditUpdate_borrowAllowed") == 0
    env.set_inputs(io_robHeadPtr_value=0x11, io_robHeadIsLoad=0)
    for _ in range(2):
        cyc = await env.drive_cycle(ready=(0, 0, 0))
    assert cyc.sample.output("io_creditUpdate_borrowAllowed") == 0
    env.set_inputs(io_robHeadIsLoad=1)
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    await pulse_redirect(env, RobPtr(1, 0xEE, 0), level=1, ready=(0, 0, 0))
    cyc = await env.drive_cycle(ready=(0, 0, 0))
    assert cyc.sample.output("io_creditUpdate_borrowAllowed") == 0
    await pulse_redirect(env, req_alloc.rob_idx, level=1, ready=(0, 0, 0))
    cyc = await env.drive_cycle(ready=(0, 0, 0))
    assert cyc.sample.output("io_creditUpdate_borrowAllowed") == 0
    assert env.ledger.outstanding_slots() == ()
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-STATUS-OCCUPANCY")
async def test_sc_status_occupancy(env):
    def check_occ(sample, count):
        assert sample.output("io_lqFull") == (1 if count == 36 else 0)
        assert sample.output("io_replayAllocate") == (1 if count > 0 else 0)

    await reset_env(env)
    empty = await env.drive_cycle(ready=(0, 0, 0))
    check_occ(empty.sample, 0)

    # Allocate to 35, then last slot to full.
    items = await fill_slots(env, 35, uid_start=1, ready=(0, 0, 0))
    check_occ((await env.drive_cycle(ready=(0, 0, 0))).sample, 35)
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    last_req = owner_alloc_seq(0, 900)
    out = await env.alloc(last_req)
    last_slot = out.slot(0)
    check_occ(out.sample, 35)
    full_sample = (await env.drive_cycle(ready=(0, 0, 0))).sample
    check_occ(full_sample, 36)
    all_items = items + [(last_slot, last_req)]
    all_slots = [s for s, _ in all_items]

    await enqueue_batched(env, all_items, CAUSE_DR, ready=(0, 0, 0))
    await collect_fires(env, all_slots, ready=(1, 1, 1), max_cycles=200)

    # Release one, then down to one remaining, then all.
    out = await env.drive_cycle(
        enqs=[completion_request(env, all_slots[0], lane=0)], ready=(0, 0, 0)
    )
    assert out.enq_events[0].accepted
    check_occ((await env.drive_cycle(ready=(0, 0, 0))).sample, 35)
    keep = all_slots[-1]
    release_rest = all_slots[1:-1]
    while release_rest:
        batch = release_rest[:3]
        reqs = [
            completion_request(env, s, lane=lane)
            for lane, s in enumerate(batch)
        ]
        out = await env.drive_cycle(enqs=reqs, ready=(0, 0, 0))
        for lane in range(len(batch)):
            assert out.enq_events[lane].accepted
        release_rest = release_rest[3:]
    check_occ((await env.drive_cycle(ready=(0, 0, 0))).sample, 1)
    await env.complete(keep)
    check_occ((await env.drive_cycle(ready=(0, 0, 0))).sample, 0)

    # Redirect release occupancy transitions.
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    def _occ_alloc(seq_i, lane):
        rob_v = 254 if seq_i == 300 else seq_i - 300 + 10
        return owner_alloc_values(
            lane, rob_value=rob_v, lq_value=(seq_i * 5 + 0x13) % 120
        )

    redir_items = await fill_slots(
        env, 3, uid_start=300, ready=(0, 0, 0), alloc_factory=_occ_alloc
    )
    check_occ((await env.drive_cycle(ready=(0, 0, 0))).sample, 3)
    await pulse_redirect(env, redir_items[0][1].rob_idx, level=1, ready=(0, 0, 0))
    check_occ((await env.drive_cycle(ready=(0, 0, 0))).sample, 2)
    for slot, alloc in redir_items[1:]:
        await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    check_occ((await env.drive_cycle(ready=(0, 0, 0))).sample, 0)

    # Same-cycle alloc + completion release boundary.
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    b_items = await fill_slots(env, 3, uid_start=400, ready=(0, 0, 0))
    b_slots = [s for s, _ in b_items]
    await enqueue_batched(env, b_items, CAUSE_DR, ready=(0, 0, 0))
    await collect_fires(env, b_slots, ready=(1, 1, 1), max_cycles=30)
    out = await env.drive_cycle(
        enqs=[completion_request(env, b_slots[0], lane=0)], ready=(0, 0, 0)
    )
    assert out.enq_events[0].accepted
    check_occ((await env.drive_cycle(ready=(0, 0, 0))).sample, 2)
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    req_n = owner_alloc_seq(0, 1200)
    out = await env.drive_cycle(
        allocs=[req_n],
        enqs=[completion_request(env, b_slots[1], lane=0)],
        ready=(0, 0, 0),
    )
    assert out.enq_events[0].accepted
    new_slot = out.alloc_events[0].slot
    assert new_slot != b_slots[1] and new_slot != b_slots[2]
    check_occ(out.sample, 2)
    check_occ((await env.drive_cycle(ready=(0, 0, 0))).sample, 2)
    await pulse_redirect(env, req_n.rob_idx, level=1, ready=(0, 0, 0))
    await env.complete(b_slots[2])
    check_occ((await env.drive_cycle(ready=(0, 0, 0))).sample, 0)

    # Reset clearing with occupied slots.
    for _ in range(2):
        await env.drive_cycle(ready=(0, 0, 0))
    await fill_slots(env, 2, uid_start=600, ready=(0, 0, 0))
    check_occ((await env.drive_cycle(ready=(0, 0, 0))).sample, 2)
    env.reset_driver.set_level(1)
    reset_sample = await env.step(1)
    assert reset_sample.output("io_lqFull") == 0
    assert reset_sample.output("io_replayAllocate") == 0
    env.reset_driver.set_level(0)
    check_occ((await env.drive_cycle(ready=(0, 0, 0))).sample, 0)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-IDLE-EMPTY")
async def test_sc_idle_empty(env):
    await reset_env(env)
    alloc_zero = [
        replace(owner_alloc_seq(lane, 10 + lane), valid=0) for lane in range(3)
    ]
    enq_zero = [
        build_enq(
            0, RobPtr(0, 0x10, 0), LqPtr(0, 0x20), CAUSE_DR, lane=lane, valid=0
        )
        for lane in range(3)
    ]
    ready_patterns = [(0, 0, 0), (1, 1, 1), (1, 0, 1), (0, 1, 0)]
    negative_raw = {
        "io_tlb_hint_resp_valid": 1,
        "io_tlb_hint_resp_bits_id": 5,
        "io_tlb_hint_resp_bits_replay_all": 0,
        "io_fast_tlb_hint_valid": 1,
        "io_fast_tlb_hint_bits_id": 5,
        "io_loadWakeup_0_valid": 1,
        "io_loadWakeup_0_bits_mshrId": 3,
        "io_l2_hint_0_valid": 1,
        "io_l2_hint_0_bits_sourceId": 4,
        "io_l2_hint_0_bits_isKeyword": 0,
        "io_mmioWakeup_valid": 1,
        "io_mmioWakeup_bits_flag": 0,
        "io_mmioWakeup_bits_value": 0x30,
        "io_ncWakeup_valid": 1,
        "io_ncWakeup_bits_flag": 0,
        "io_ncWakeup_bits_value": 0x31,
        "io_storeAddrWakeup_0_valid": 1,
        "io_storeAddrWakeup_0_bits_sqIdx_first_flag": 0,
        "io_storeAddrWakeup_0_bits_sqIdx_second_flag": 0,
        "io_storeAddrWakeup_0_bits_sqIdx_value": 5,
        "io_storeDataWakeup_0_valid": 1,
        "io_storeDataWakeup_0_bits_sqIdx_first_flag": 0,
        "io_storeDataWakeup_0_bits_sqIdx_second_flag": 0,
        "io_storeDataWakeup_0_bits_sqIdx_value": 6,
        "io_storeDataWrite_0_valid": 1,
        "io_storeDataWrite_0_bits_first_flag": 0,
        "io_storeDataWrite_0_bits_second_flag": 0,
        "io_storeDataWrite_0_bits_value": 7,
        "io_rarFull": 1,
        "io_rawFull": 1,
    }
    for idx in range(10):
        ready = ready_patterns[idx % len(ready_patterns)]
        out = await drive_with_raw(
            env,
            allocs=alloc_zero,
            enqs=enq_zero,
            ready=ready,
            raw=negative_raw,
        )
        sample = out.sample
        assert not out.responses
        for lane in range(3):
            assert sample.output(f"io_replay_{lane}_valid") == 0
        assert sample.output("io_lqFull") == 0
        assert sample.output("io_replayAllocate") == 0
    assert env.ledger.outstanding_slots() == ()

    # Paired positive proves the DUT path is connected.
    slot, alloc = (await fill_slots(env, 1, uid_start=50, ready=(0, 0, 0)))[0]
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_DR)
    assert (await env.offer(req)).accepted(0)
    await expect_slot_fire(env, slot, timeout_cycles=8)
    await env.complete(slot)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-IDLE-NEGATIVE-ISOLATION")
async def test_sc_idle_negative_isolation(env):
    await reset_env(env)
    items = await fill_slots(env, 2, uid_start=1, ready=(0, 0, 0))
    slot_a, alloc_a = items[0]
    slot_b, alloc_b = items[1]
    req_a = build_enq(
        slot_a, alloc_a.rob_idx, alloc_a.lq_idx, CAUSE_TM, tlb_id=3
    )
    req_b = build_enq(slot_b, alloc_b.rob_idx, alloc_b.lq_idx, CAUSE_DR, lane=1)
    out = await env.drive_cycle(enqs=[req_a, req_b], ready=(0, 0, 0))
    assert out.enq_events[0].accepted and out.enq_events[1].accepted
    await expect_slot_fire(env, slot_b, timeout_cycles=8)
    await env.complete(slot_b)
    assert env.ledger.outstanding_slots() == (slot_a,)

    old_completion_b = build_enq(
        slot_b, alloc_b.rob_idx, alloc_b.lq_idx, None,
        is_load_replay=1, need_rep=0, lane=0,
    )
    old_refeed_b = build_enq(
        slot_b, alloc_b.rob_idx, alloc_b.lq_idx, CAUSE_DR,
        is_load_replay=1, need_rep=1, lane=1,
    )
    zero_enq_a = build_enq(
        slot_a, alloc_a.rob_idx, alloc_a.lq_idx, CAUSE_DR,
        is_load_replay=1, need_rep=1, valid=0, lane=0,
    )
    negative_sets = [
        {
            "io_tlb_hint_resp_valid": 1, "io_tlb_hint_resp_bits_id": 4,
            "io_tlb_hint_resp_bits_replay_all": 0,
            "io_fast_tlb_hint_valid": 1, "io_fast_tlb_hint_bits_id": 4,
        },
        {
            "io_storeAddrWakeup_0_valid": 0,
            "io_storeAddrWakeup_0_bits_sqIdx_first_flag": 0,
            "io_storeAddrWakeup_0_bits_sqIdx_second_flag": 0,
            "io_storeAddrWakeup_0_bits_sqIdx_value": 5,
            "io_storeDataWakeup_0_valid": 0,
            "io_storeDataWakeup_0_bits_sqIdx_first_flag": 0,
            "io_storeDataWakeup_0_bits_sqIdx_second_flag": 0,
            "io_storeDataWakeup_0_bits_sqIdx_value": 5,
            "io_storeDataWrite_0_valid": 0,
            "io_storeDataWrite_0_bits_first_flag": 0,
            "io_storeDataWrite_0_bits_second_flag": 0,
            "io_storeDataWrite_0_bits_value": 5,
        },
        {
            "io_mmioWakeup_valid": 0, "io_mmioWakeup_bits_flag": alloc_a.lq_idx.flag,
            "io_mmioWakeup_bits_value": alloc_a.lq_idx.value,
            "io_ncWakeup_valid": 0, "io_ncWakeup_bits_flag": alloc_a.lq_idx.flag,
            "io_ncWakeup_bits_value": alloc_a.lq_idx.value,
            "io_loadWakeup_0_valid": 0, "io_loadWakeup_0_bits_mshrId": 0,
            "io_l2_hint_0_valid": 1, "io_l2_hint_0_bits_sourceId": 0,
            "io_l2_hint_0_bits_isKeyword": 0,
        },
    ]
    for idx in range(9):
        raw = negative_sets[idx % len(negative_sets)]
        enqs = []
        if idx % 3 == 0:
            enqs = [old_completion_b]
        elif idx % 3 == 1:
            enqs = [old_refeed_b]
        else:
            enqs = [zero_enq_a]
        out = await drive_with_raw(
            env, enqs=enqs, ready=(1, 1, 1), raw=raw
        )
        for response in out.responses:
            raise AssertionError(
                f"negative window produced replay for slot "
                f"{response.replay_queue_idx}"
            )
        for lane in range(3):
            if out.sample.output(f"io_replay_{lane}_valid"):
                idx_fire = out.sample.output(
                    f"io_replay_{lane}_bits_replayQueueIdx"
                )
                raise AssertionError(
                    f"negative window selected slot {idx_fire} on lane {lane}"
                )
        assert out.sample.output("io_replayAllocate") == 1
        assert out.sample.output("io_lqFull") == 0
    assert env.ledger.outstanding_slots() == (slot_a,)

    # Legal matching hint unblocks the target and completes normally.
    await pulse(
        env,
        io_tlb_hint_resp_valid=1,
        io_tlb_hint_resp_bits_id=3,
        io_tlb_hint_resp_bits_replay_all=0,
    )
    await expect_slot_fire(env, slot_a, timeout_cycles=8)
    await env.complete(slot_a)
    assert env.ledger.outstanding_slots() == ()
    # Released slots stay silent under old hints/feedback.
    for _ in range(4):
        out = await drive_with_raw(
            env,
            enqs=[old_completion_b, old_refeed_b],
            ready=(1, 1, 1),
            raw={
                "io_tlb_hint_resp_valid": 1,
                "io_tlb_hint_resp_bits_id": 3,
                "io_tlb_hint_resp_bits_replay_all": 0,
            },
        )
        assert not out.responses
        for lane in range(3):
            assert out.sample.output(f"io_replay_{lane}_valid") == 0
        assert out.sample.output("io_replayAllocate") == 0
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0
