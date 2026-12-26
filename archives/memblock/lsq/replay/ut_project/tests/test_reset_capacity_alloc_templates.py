"""Implemented scenarios: reset, capacity, and allocation admission.

Each test drives legal transactions/raw pin histories on the real native
LoadQueueReplay DUT, derives expected results from the independent transaction
ledger/contract, compares every observed response, and settles all obligations.
"""

from __future__ import annotations

import pytest

from env.transactions import (
    CAUSE_DR,
    CAUSE_TM,
    LOAD_QUEUE_REPLAY_SIZE,
    RobPtr,
)
from _lqr_support import (
    assert_slots_never_selected,
    build_enq,
    collect_fires,
    complete_all,
    enqueue_batched,
    enter_special_mode,
    expect_slot_fire,
    fill_slots,
    owner_alloc_seq,
    pulse_redirect,
    step_cycle,
)


def _check_reset_sample(sample) -> None:
    assert sample.input("reset") == 1
    for lane in range(3):
        assert sample.output(f"io_replay_{lane}_valid") == 0
    assert sample.output("io_lqFull") == 0
    assert sample.output("io_replayAllocate") == 0
    assert sample.output("io_specialMode") == 0


@pytest.mark.scenario("SC-RESET-IDLE")
async def test_sc_reset_idle(env):
    await env.reset()
    reset_samples = [
        sample
        for sample in env.checker.samples
        if sample.input("reset") == 1
    ]
    assert reset_samples, "no sampled reset assertion window"
    for sample in reset_samples:
        _check_reset_sample(sample)
    # release reset and observe empty outputs
    for _ in range(3):
        out = await env.drive_cycle(ready=(1, 1, 1))
        assert out.sample.output("io_lqFull") == 0
        assert out.sample.output("io_replayAllocate") == 0
        for lane in range(3):
            assert out.sample.output(f"io_replay_{lane}_valid") == 0

    slot, alloc = (await fill_slots(env, 1, uid_start=101))[0]
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_DR)
    out = await env.offer(req)
    assert out.accepted(0) and out.event(0).kind == "first_enqueue"
    response = await expect_slot_fire(env, slot)
    assert response.replay_queue_idx == slot
    done = await env.complete(slot)
    assert done.accepted(0) and done.event(0).kind == "completion"
    summary = await env.finish(observe_cycles=4, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0
    assert summary["ledger"]["completed"] == 1


@pytest.mark.scenario("SC-RESET-OUTSTANDING")
async def test_sc_reset_outstanding(env):
    async def assert_reset_clears_and_new_uid(aborted_expected: int) -> None:
        env.reset_driver.set_level(1)
        sample = await env.step(1)
        _check_reset_sample(sample)
        assert len(env.ledger.aborts) >= aborted_expected
        env.reset_driver.set_level(0)
        await env.step(1)
        for _ in range(4):
            out = await env.drive_cycle(ready=(1, 1, 1))
            assert out.sample.output("io_lqFull") == 0
            assert out.sample.output("io_replayAllocate") == 0
            for lane in range(3):
                assert out.sample.output(f"io_replay_{lane}_valid") == 0
        slot, alloc = (await fill_slots(env, 1, uid_start=700))[0]
        req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_DR)
        out = await env.offer(req)
        assert out.accepted(0)
        response = await expect_slot_fire(env, slot)
        assert response.replay_queue_idx == slot
        done = await env.complete(slot)
        assert done.accepted(0)
        assert env.ledger.outstanding_slots() == ()

    # Case 1: pending slot (allocated, never enqueued)
    await env.reset()
    await fill_slots(env, 1, uid_start=201)
    await assert_reset_clears_and_new_uid(1)

    # Case 2: blocked cause slot
    await env.reset()
    items = await fill_slots(env, 1, uid_start=211)
    slot, alloc = items[0]
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_TM, tlb_id=3)
    out = await env.offer(req)
    assert out.accepted(0)
    await assert_slots_never_selected(env, [slot], 3, ready=(1, 1, 1))
    await assert_reset_clears_and_new_uid(1)

    # Case 3: s1 held with ready=0
    await env.reset()
    items = await fill_slots(env, 1, uid_start=221)
    slot, alloc = items[0]
    req = build_enq(slot, alloc.rob_idx, alloc.lq_idx, CAUSE_DR)
    out = await env.offer(req)
    assert out.accepted(0)
    for _ in range(4):
        held = await env.drive_cycle(ready=(0, 0, 0))
        if held.sample.output(f"io_replay_{slot % 3}_valid"):
            break
    assert held.sample.output(f"io_replay_{slot % 3}_valid") == 1
    await assert_reset_clears_and_new_uid(1)

    # Case 4: specialMode entered, then async reset clears it
    await env.reset()
    await enter_special_mode(env, RobPtr(flag=0, value=0x33, is_former=0), cycles=2055)
    assert env.latest_sample.output("io_specialMode") == 1
    env.set_inputs(
        io_robHeadPtr_flag=0,
        io_robHeadPtr_value=0,
        io_robHeadPtr_isFormer=0,
        io_robHeadIsLoad=0,
    )
    await assert_reset_clears_and_new_uid(0)

    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-CAPACITY-FULL36")
async def test_sc_capacity_full36(env):
    await env.reset()
    items = await fill_slots(env, LOAD_QUEUE_REPLAY_SIZE, uid_start=301, ready=(0, 0, 0))
    assert len(items) == LOAD_QUEUE_REPLAY_SIZE
    slots = [slot for slot, _ in items]
    assert sorted(slots) == list(range(LOAD_QUEUE_REPLAY_SIZE))
    assert env.ledger.outstanding_slots() == tuple(range(LOAD_QUEUE_REPLAY_SIZE))

    full_sample = await env.drive_cycle(ready=(0, 0, 0))
    assert full_sample.sample.output("io_lqFull") == 1
    assert full_sample.sample.output("io_replayAllocate") == 1

    # Make all slots schedulable, observe each once on its matching lane,
    # then release all through legal completion feedback.
    await enqueue_batched(env, items, CAUSE_DR, ready=(0, 0, 0))
    responses = await collect_fires(env, slots, ready=(1, 1, 1), max_cycles=160)
    assert len(responses) == LOAD_QUEUE_REPLAY_SIZE

    first_batch = slots[:12]
    pending = list(first_batch)
    while pending:
        batch = pending[:3]
        reqs = []
        from _lqr_support import completion_request
        reqs = [
            completion_request(env, s, lane=lane)
            for lane, s in enumerate(batch)
        ]
        out = await env.drive_cycle(enqs=reqs, ready=(0, 0, 0))
        for lane in range(len(batch)):
            assert out.enq_events[lane].accepted
        pending = pending[3:]
    partial = await env.drive_cycle(ready=(0, 0, 0))
    assert partial.sample.output("io_lqFull") == 0
    assert partial.sample.output("io_replayAllocate") == 1
    assert len(env.ledger.slots) == LOAD_QUEUE_REPLAY_SIZE - len(first_batch)

    await complete_all(env, slots[12:])
    empty = await env.drive_cycle(ready=(0, 0, 0))
    assert empty.sample.output("io_lqFull") == 0
    assert empty.sample.output("io_replayAllocate") == 0
    await assert_slots_never_selected(env, slots, 4, ready=(1, 1, 1))
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.scenario("SC-ALLOC-CONTIG-REFILL")
async def test_sc_alloc_contig_refill(env):
    await env.reset()
    items = await fill_slots(env, LOAD_QUEUE_REPLAY_SIZE, uid_start=401, ready=(0, 0, 0))
    slots = [slot for slot, _ in items]
    assert sorted(slots) == list(range(LOAD_QUEUE_REPLAY_SIZE))
    await enqueue_batched(env, items, CAUSE_DR, ready=(0, 0, 0))
    await collect_fires(env, slots, ready=(1, 1, 1), max_cycles=160)

    # Release a subset and measure the real reclaim latency before reuse.
    release_subset = slots[:5]
    from _lqr_support import completion_request
    release_cycle = None
    pending = list(release_subset)
    while pending:
        batch = pending[:3]
        reqs = [
            completion_request(env, s, lane=lane)
            for lane, s in enumerate(batch)
        ]
        out = await env.drive_cycle(enqs=reqs, ready=(0, 0, 0))
        for lane in range(len(batch)):
            assert out.enq_events[lane].accepted
        release_cycle = out.sample.cycle
        pending = pending[3:]
    assert release_cycle is not None
    assert len(env.ledger.slots) == LOAD_QUEUE_REPLAY_SIZE - 5

    # Wait one refill window, then allocate; released slots become reusable
    # only after the real reclaim latency (not same-cycle).
    await env.drive_cycle(ready=(0, 0, 0))
    new_items = []
    seq = 900
    remaining_to_alloc = 5
    while remaining_to_alloc:
        k = min(3, remaining_to_alloc)
        reqs = [
            owner_alloc_seq(lane, seq + lane)
            for lane in range(k)
        ]
        seq += k
        pre_count = len(env.ledger.slots)
        out = await env.alloc(*reqs)
        assert out.sample.output("io_lqFull") == (1 if pre_count == 36 else 0)
        assert out.sample.output("io_replayAllocate") == 1
        for req in reqs:
            new_slot = out.slot(req.lane)
            assert 0 <= new_slot < LOAD_QUEUE_REPLAY_SIZE
            new_items.append((new_slot, req, out.sample.cycle))
        remaining_to_alloc -= k
    reused = [slot for slot, _, _ in new_items if slot in set(release_subset)]
    assert reused, "released slots were not reused after refill"
    first_reuse_cycle = min(cycle for slot, _, cycle in new_items if slot in set(release_subset))
    latency = first_reuse_cycle - release_cycle
    assert latency >= 2, f"reclaim latency too small: {latency}"

    # Cancel the newly allocated pending slots with matching redirects.
    # A redirect also flushes the ROB ring suffix, so any additional survivors
    # it removes are tracked by the independent ledger and need no completion.
    for slot, alloc, _ in new_items:
        await pulse_redirect(env, alloc.rob_idx, level=1, ready=(0, 0, 0))
    for slot, _, _ in new_items:
        assert slot not in env.ledger.outstanding_slots()
    # Complete every surviving originally-enqueued slot.
    remaining = [s for s in env.ledger.outstanding_slots()]
    await complete_all(env, remaining)
    empty = await env.drive_cycle(ready=(1, 1, 1))
    assert empty.sample.output("io_lqFull") == 0
    assert empty.sample.output("io_replayAllocate") == 0
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["outstanding"] == 0
