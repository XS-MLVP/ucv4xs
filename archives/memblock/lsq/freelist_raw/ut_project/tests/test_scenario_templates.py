"""Real-DUT scenario tests for active BitMapFreeList_1 verification scenarios.

Each node implements one active scenario from
docs/spec/verification/BitMapFreeList_1.md: legal producer-domain stimulus,
real native DUT execution through the env transaction API, independent
expected values from the BitMapWindowModel plus fixed reset/window constants,
explicit field comparisons, an ownership ledger and bounded obligation
closure via env.finish().

Covered scenarios: S-RESET-MID, S-ALLOC-ORDER-SEQ (full legal 56-slot
FIFO with mixed consumption widths), S-ALLOC-ORDER-TIMING, S-PREFIX-EDGE
(all windowCount 0..6 states), S-REFILL-ORDER, S-REFILL-LATENCY,
S-CAPACITY-DRAIN and S-OWNERSHIP-ROUNDS. Results remain inferred/open until
an approved independent specification is supplied (R-SPEC-CONFLICT).
"""

from __future__ import annotations

import pytest

from model import BitMapWindowModel
from transactions import (
    ALL_FREE_BITMAP,
    RESERVED_ONLY_BITMAP,
    SLOT_COUNT,
    BitMapCycleRequest,
)

RESET_CAN = (1, 1, 1)
RESET_SLOTS = (0, 1, 2)


def _reset(free_bitmap: int = RESERVED_ONLY_BITMAP) -> BitMapCycleRequest:
    return BitMapCycleRequest(reset=1, free_bitmap=free_bitmap, allocate_count=0)


def _cycle(free_bitmap: int, allocate_count: int) -> BitMapCycleRequest:
    return BitMapCycleRequest(
        reset=0, free_bitmap=free_bitmap, allocate_count=allocate_count
    )


def _step(model: BitMapWindowModel, plan: list, request: BitMapCycleRequest):
    transition = model.preview(request)
    model.apply(transition)
    plan.append(transition)
    return transition


def _run_requests(requests):
    model = BitMapWindowModel()
    plan = []
    for request in requests:
        _step(model, plan, request)
    return plan


def _bit(mask: int, slot: int) -> int:
    return (mask >> slot) & 1


def _refill_region(candidates: tuple[int, ...]) -> int:
    if all(slot < 6 for slot in candidates):
        return 1
    if all(slot >= 50 for slot in candidates):
        return 2
    return 3


def _assert_response_matches_transition(receipt, transition, label: str) -> None:
    """Compare a real receipt against the independent model transition."""
    assert receipt.accepted is True, f"{label}: request not accepted"
    assert receipt.completed is True, f"{label}: request not completed"
    assert receipt.outstanding == 0, f"{label}: outstanding={receipt.outstanding}"
    assert receipt.response.phase == "RISING_STABLE", label
    assert receipt.accepted_tick == receipt.response.tick, (
        f"{label}: accepted_tick={receipt.accepted_tick}, "
        f"response_tick={receipt.response.tick}"
    )
    assert receipt.pre_snapshot.tick < receipt.response.tick, label

    request = transition.request
    assert receipt.response.reset == request.reset, label
    assert receipt.response.free_bitmap == request.free_bitmap, label
    assert receipt.response.allocate_count == request.allocate_count, label

    expected_post = transition.post_outputs
    assert receipt.response.can_allocate == expected_post.can_allocate, (
        f"{label}: canAllocate={receipt.response.can_allocate}, "
        f"expected={expected_post.can_allocate}"
    )
    assert receipt.response.valid_slots == expected_post.valid_slots, (
        f"{label}: valid_slots={receipt.response.valid_slots}, "
        f"expected={expected_post.valid_slots}"
    )
    if transition.is_reset:
        assert receipt.response.can_allocate == RESET_CAN, label
        assert receipt.response.allocate_slots == RESET_SLOTS, label
    else:
        expected_pre = transition.pre_outputs
        assert receipt.pre_snapshot.can_allocate == expected_pre.can_allocate, (
            f"{label}: pre canAllocate={receipt.pre_snapshot.can_allocate}, "
            f"expected={expected_pre.can_allocate}"
        )
        assert receipt.pre_snapshot.valid_slots == expected_pre.valid_slots, (
            f"{label}: pre valid_slots={receipt.pre_snapshot.valid_slots}, "
            f"expected={expected_pre.valid_slots}"
        )

    assert receipt.response.effective_candidates == len(expected_post.valid_slots), label
    for slot in receipt.response.valid_slots:
        assert 0 <= slot < SLOT_COUNT, f"{label}: slot {slot} outside 0..55"
    assert len(set(receipt.response.valid_slots)) == len(receipt.response.valid_slots), label


def _update_ledger(held: set[int], transition, label: str) -> None:
    """Update an independent upper-ownership ledger from a planned transition."""
    if transition.is_reset:
        held.clear()
        held.update(
            slot
            for slot in range(SLOT_COUNT)
            if _bit(transition.request.free_bitmap, slot) == 0
        )
        assert transition.delivered_slots == (), f"{label}: reset delivered slots"
        return
    for slot in transition.released_slots:
        assert slot in held, f"{label}: released slot {slot} was not held"
        held.remove(slot)
    for slot in transition.delivered_slots:
        assert slot not in held, f"{label}: duplicate delivery of held slot {slot}"
        assert _bit(transition.request.free_bitmap, slot) == 1, (
            f"{label}: delivered slot {slot} not free in freeBitmap"
        )
        assert _bit(transition.pre_reserved_mask, slot) == 1, (
            f"{label}: delivered slot {slot} not reserved in window"
        )
        held.add(slot)
    for slot in range(SLOT_COUNT):
        if slot in held and slot not in transition.delivered_slots:
            assert _bit(transition.request.free_bitmap, slot) == 0, (
                f"{label}: held slot {slot} still free in freeBitmap"
            )


async def _run_plan(env, plan, label: str):
    receipts = []
    held: set[int] = set()
    for index, transition in enumerate(plan):
        ring = f"{label}[{index}]"
        _update_ledger(held, transition, ring)
        receipt = await env.offer(transition.request)
        _assert_response_matches_transition(receipt, transition, ring)
        receipts.append(receipt)
    return receipts, held


async def _finish_balanced(env, transitions, *, label: str) -> dict:
    summary = await env.finish(timeout_cycles=10, observe_cycles=0)
    cycles = len(transitions)
    reset_count = sum(1 for transition in transitions if transition.is_reset)
    stable_checks = cycles - reset_count
    assert summary["offered"] == cycles, (label, summary)
    assert summary["accepted"] == cycles, (label, summary)
    assert summary["completed"] == cycles, (label, summary)
    assert summary["outstanding"] == 0, (label, summary)
    assert summary["response_checks"] == cycles, (label, summary)
    assert summary["stable_checks"] == stable_checks, (label, summary)
    assert summary["response_passed"] == cycles, (label, summary)
    assert summary["stable_passed"] == stable_checks, (label, summary)
    assert env.checker.failed == 0, (label, summary)
    return summary


@pytest.mark.scenario("S-RESET-MID")
async def test_template_reset_mid_async_clears_noninitial_state(env):
    """S-RESET-MID: asynchronous reset clears a non-initial window state.

    Legal stimulus: release reset with freeBitmap[5:0]=6'h3F; advance the
    window with legal consumption of 2 or 3 slots (freeBitmap stays 0x3F and
    allocateCount=0..3), then assert reset asynchronously between two rising
    edges while allocateCount=0 and freeBitmap keeps reserved slots 0..5 at 1;
    hold reset at least one cycle, release, then consume one legal slot.

    Independent expected: immediately after reset assertion (without waiting
    for a clock edge) canAllocate=(1,1,1) and allocateSlot=(0,1,2); no old
    window/pointer/reserved state survives; the first post-reset consume
    delivers slot 0 and leaves slots (1,2,3) visible.

    Completion: both non-initial histories are sampled before reset, during
    reset (asynchronously and at the held edge) and after release, compared
    with the independent model, and one post-reset consumption confirms
    restart from slot 0; obligations close with env.finish().
    """
    histories = (
        ("consume-2", 2, (2, 3, 4)),
        ("consume-3", 3, (3, 4, 5)),
    )
    all_transitions = []
    for label, consume_count, expected_pre_slots in histories:
        model = BitMapWindowModel()
        plan = []
        reset_req = _reset()
        consume_req = _cycle(RESERVED_ONLY_BITMAP, consume_count)
        hold_req = _reset()
        release_req = _cycle(RESERVED_ONLY_BITMAP, 0)
        after_req = _cycle(RESERVED_ONLY_BITMAP, 1)
        t_reset = _step(model, plan, reset_req)
        t_consume = _step(model, plan, consume_req)
        assert t_consume.post_window_count == 6 - consume_count, label
        assert t_consume.post_outputs.valid_slots == expected_pre_slots, label
        assert t_consume.post_outputs.valid_slots != RESET_SLOTS, label

        receipt_reset = await env.offer(reset_req)
        _assert_response_matches_transition(receipt_reset, t_reset, f"{label}.reset")
        receipt_consume = await env.offer(consume_req)
        _assert_response_matches_transition(
            receipt_consume, t_consume, f"{label}.consume"
        )
        assert receipt_consume.response.valid_slots == expected_pre_slots, label
        assert receipt_consume.response.valid_slots != RESET_SLOTS, label

        # Pre-async-reset combinational snapshot still shows the old history.
        tick_before = env.backend.tick
        before_async = env.sample_comb(phase="PRE_ASYNC_RESET")
        assert env.backend.tick == tick_before, label
        assert before_async.reset == 0, label
        assert before_async.valid_slots == expected_pre_slots, label

        # Assert reset asynchronously between rising edges: no clock advance.
        async_snapshot = env.drive_async_reset(RESERVED_ONLY_BITMAP)
        assert env.backend.tick == tick_before, (
            f"{label}: asynchronous reset advanced the clock"
        )
        assert async_snapshot.reset == 1, label
        assert async_snapshot.can_allocate == RESET_CAN, label
        assert async_snapshot.valid_slots == RESET_SLOTS, label

        # Hold reset across at least one accepted rising edge.
        t_hold = _step(model, plan, hold_req)
        assert t_hold.is_reset, label
        receipt_hold = await env.offer(hold_req)
        _assert_response_matches_transition(receipt_hold, t_hold, f"{label}.reset_hold")
        assert receipt_hold.pre_snapshot.reset == 1, label
        assert receipt_hold.pre_snapshot.valid_slots == RESET_SLOTS, label
        assert receipt_hold.response.valid_slots == RESET_SLOTS, label

        # Release reset; state must remain the clean initial window.
        t_release = _step(model, plan, release_req)
        receipt_release = await env.offer(release_req)
        _assert_response_matches_transition(
            receipt_release, t_release, f"{label}.release"
        )
        assert receipt_release.response.valid_slots == RESET_SLOTS, label

        # First post-reset consume starts from slot 0 and leaves (1,2,3).
        t_after = _step(model, plan, after_req)
        assert t_after.delivered_slots == (0,), label
        assert t_after.post_outputs.valid_slots == (1, 2, 3), label
        assert t_after.post_window_count == 5, label
        receipt_after = await env.offer(after_req)
        _assert_response_matches_transition(
            receipt_after, t_after, f"{label}.post_reset_consume"
        )
        assert receipt_after.pre_snapshot.valid_slots == RESET_SLOTS, label
        assert receipt_after.response.valid_slots == (1, 2, 3), label
        all_transitions.extend(plan)

    held: set[int] = set()
    for index, transition in enumerate(all_transitions):
        _update_ledger(held, transition, f"reset_mid[{index}]")
    await _finish_balanced(env, all_transitions, label="reset-mid")


@pytest.mark.scenario("S-ALLOC-ORDER-TIMING")
async def test_template_alloc_order_timing_combinational_vs_edge(env):
    """S-ALLOC-ORDER-TIMING: outputs are registered; inputs sample on edge.

    Legal stimulus: reset with freeBitmap[5:0]=6'h3F and held slots 6..55
    allocated; keep a legal steady state and cover allocateCount=0/1/2/3 with
    legal freeBitmap changes (releasing a held slot and allocating every
    delivered slot 0 in the next cycle while reserved window slots stay 1).
    In the same cycle before a rising edge, change freeBitmap and
    allocateCount and sample the outputs again; then pass the rising edge and
    sample the next-cycle outputs.

    Independent expected: same-cycle changes of freeBitmap/allocateCount do
    not change io_canAllocate/io_allocateSlot because they depend only on
    registered state; the rising edge applies allocateCount consumption and
    the start-of-cycle refill qualification; the next cycle matches the
    independent window model.

    Completion: four (input change, rising edge, next cycle) paired samples
    covering allocateCount 0/1/2/3 and freeBitmap changes, with none of the
    four outputs changing before the edge and all post-edge responses matching
    the independent model; obligations close with env.finish().
    """
    model = BitMapWindowModel()
    plan = []
    reset_req = _reset(RESERVED_ONLY_BITMAP)
    t_reset = _step(model, plan, reset_req)

    steps = [
        (
            _cycle(RESERVED_ONLY_BITMAP, 0),
            _cycle(RESERVED_ONLY_BITMAP | (1 << 50), 0),
        ),
        (
            _cycle(RESERVED_ONLY_BITMAP | (1 << 50), 0),
            _cycle(RESERVED_ONLY_BITMAP | (1 << 50) | (1 << 51), 1),
        ),
        (
            _cycle(0x3E | (1 << 50) | (1 << 51), 0),
            _cycle(0x3E | (1 << 50) | (1 << 51) | (1 << 52), 2),
        ),
        (
            _cycle(0x38 | (1 << 50) | (1 << 51) | (1 << 52), 0),
            _cycle(0x38 | (1 << 50) | (1 << 51) | (1 << 52) | (1 << 53), 3),
        ),
    ]
    t_steps = []
    for steady_req, target_req in steps:
        t_steps.append(_step(model, plan, target_req))

    assert [t.request.allocate_count for t in t_steps] == [0, 1, 2, 3]
    assert [t.pre_outputs.valid_slots for t in t_steps] == [
        (0, 1, 2),
        (0, 1, 2),
        (1, 2, 3),
        (3, 4, 5),
    ]
    assert [t.post_outputs.valid_slots for t in t_steps] == [
        (0, 1, 2),
        (1, 2, 3),
        (3, 4, 5),
        (50, 51, 52),
    ]
    assert t_steps[0].pre_outputs == t_steps[0].post_outputs
    for previous, current in zip(t_steps, t_steps[1:]):
        assert current.pre_outputs == previous.post_outputs

    receipt_reset = await env.offer(reset_req)
    _assert_response_matches_transition(receipt_reset, t_reset, "reset")

    all_transitions = [t_reset]
    paired_samples = []
    for index, ((steady_req, target_req), transition) in enumerate(
        zip(steps, t_steps)
    ):
        label = f"timing[{index}]"
        env.drive_immediate(steady_req)
        before = env.sample_comb(phase="PRE_CHANGE_STABLE")
        tick_before = env.backend.tick
        env.drive_immediate(target_req)
        after = env.sample_comb(phase="SAME_CYCLE_AFTER_CHANGE")
        assert env.backend.tick == tick_before, (
            f"{label}: input change advanced the clock"
        )
        assert before.reset == 0 and after.reset == 0, label
        assert before.free_bitmap == steady_req.free_bitmap, label
        assert before.allocate_count == steady_req.allocate_count, label
        assert after.free_bitmap == target_req.free_bitmap, label
        assert after.allocate_count == target_req.allocate_count, label
        assert after.can_allocate == before.can_allocate == transition.pre_outputs.can_allocate, (
            f"{label}: canAllocate changed in the same cycle or mismatched model"
        )
        assert after.valid_slots == before.valid_slots == transition.pre_outputs.valid_slots, (
            f"{label}: allocateSlot changed in the same cycle or mismatched model"
        )
        receipt = await env.offer(target_req)
        _assert_response_matches_transition(receipt, transition, label)
        assert receipt.pre_snapshot.can_allocate == after.can_allocate, label
        assert receipt.pre_snapshot.valid_slots == after.valid_slots, label
        assert receipt.response.valid_slots == transition.post_outputs.valid_slots, label
        paired_samples.append((steady_req, target_req, before, after, receipt))
        all_transitions.append(transition)

    changed_both = sum(
        1
        for steady_req, target_req, *_ in paired_samples
        if steady_req.free_bitmap != target_req.free_bitmap
        and steady_req.allocate_count != target_req.allocate_count
    )
    assert changed_both >= 3
    assert {t.request.allocate_count for t in t_steps} == {0, 1, 2, 3}
    assert any(t.request.free_bitmap != RESERVED_ONLY_BITMAP for t in t_steps)

    held: set[int] = set()
    for index, transition in enumerate(all_transitions):
        _update_ledger(held, transition, f"timing[{index}]")
    await _finish_balanced(env, all_transitions, label="alloc-order-timing")


@pytest.mark.scenario("S-REFILL-ORDER")
async def test_template_refill_order_ascending_unreserved_selection(env):
    """S-REFILL-ORDER: lowest unreserved free slots append in ascending order.

    Legal stimulus: reset with freeBitmap[5:0]=6'h3F, consume 3 slots to open
    window space, then release free slots through legal freeBitmap updates
    while reserved window slots remain 1 and previously delivered slots are 0.
    Cover 1/2/3/>=4 candidates, low/high/non-contiguous slot numbers, and an
    empty window with all 56 slots free.

    Independent expected: refill selects at most 3 unreserved free slots in
    ascending slot-number order and appends them at tailPtr+rank (mod 6);
    reserved slots (even when freeBitmap=1) are never selected again; later
    valid allocateSlot sequences equal the independent model prediction.

    Completion: every candidate-size and slot-number boundary is exercised,
    each refill batch and its resulting window are consumed and compared with
    the model, and every plan closes with an empty model window / empty
    reserved mask and an empty upper-ownership ledger; env.finish() balances.
    """
    # (1) one high-number candidate.
    plan_one = _run_requests(
        [
            _reset(),
            _cycle(RESERVED_ONLY_BITMAP, 3),
            _cycle(0x38 | (1 << 50), 0),
            _cycle(0x38 | (1 << 50), 3),
            _cycle(1 << 50, 1),
        ]
    )
    assert plan_one[2].refill_candidates == (50,)
    assert plan_one[2].refill_selected == (50,)
    assert plan_one[3].post_outputs.valid_slots == (50,)
    assert plan_one[3].post_outputs.can_allocate == (1, 0, 0)
    assert plan_one[4].delivered_slots == (50,)

    # (2) two non-contiguous candidates.
    plan_two = _run_requests(
        [
            _reset(),
            _cycle(RESERVED_ONLY_BITMAP, 3),
            _cycle(0x38 | (1 << 6) | (1 << 50), 0),
            _cycle(0x38 | (1 << 6) | (1 << 50), 3),
            _cycle((1 << 6) | (1 << 50), 2),
        ]
    )
    assert plan_two[2].refill_selected == (6, 50)
    assert plan_two[3].post_outputs.valid_slots == (6, 50)
    assert plan_two[3].post_outputs.can_allocate == (1, 1, 0)

    # (3) three low/high/non-contiguous candidates.
    free_three = 0x38 | (1 << 1) | (1 << 20) | (1 << 55)
    plan_three = _run_requests(
        [
            _reset(),
            _cycle(RESERVED_ONLY_BITMAP, 3),
            _cycle(0x38, 0),
            _cycle(free_three, 0),
            _cycle(free_three, 3),
            _cycle((1 << 1) | (1 << 20) | (1 << 55), 3),
        ]
    )
    assert plan_three[3].refill_selected == (1, 20, 55)
    assert plan_three[4].post_outputs.valid_slots == (1, 20, 55)

    # (4) at least four candidates: only the lowest three are selected.
    free_five = 0x38 | (1 << 1) | (1 << 2) | (1 << 6) | (1 << 20) | (1 << 50)
    plan_many = _run_requests(
        [
            _reset(),
            _cycle(RESERVED_ONLY_BITMAP, 3),
            _cycle(0x38, 0),
            _cycle(free_five, 0),
            _cycle(free_five, 3),
            _cycle(free_five & ~0x38, 3),
            _cycle((1 << 20) | (1 << 50), 2),
        ]
    )
    assert plan_many[3].refill_candidates == (1, 2, 6, 20, 50)
    assert plan_many[3].refill_selected == (1, 2, 6)
    assert plan_many[4].post_outputs.valid_slots == (1, 2, 6)
    assert plan_many[5].refill_selected == (20, 50)
    assert plan_many[5].post_outputs.valid_slots == (20, 50)

    # (5) all-low candidates (region 0..5 only), three selected.
    plan_low = _run_requests(
        [
            _reset(),
            _cycle(RESERVED_ONLY_BITMAP, 3),
            _cycle(0x38, 0),
            _cycle(RESERVED_ONLY_BITMAP, 0),
            _cycle(RESERVED_ONLY_BITMAP, 3),
            _cycle(0x07, 3),
        ]
    )
    assert plan_low[3].refill_candidates == (0, 1, 2)
    assert plan_low[3].refill_selected == (0, 1, 2)
    assert plan_low[3].post_outputs.valid_slots == (3, 4, 5)
    assert plan_low[4].post_outputs.valid_slots == (0, 1, 2)

    # (6) empty window with all 56 slots free: lowest three (0,1,2) appended,
    # then consume the resulting batches to close the model ledger.
    model = BitMapWindowModel()
    plan_empty = []
    allocated_mask = 0
    _step(model, plan_empty, _reset(ALL_FREE_BITMAP))
    while model.window:
        free_bitmap = ALL_FREE_BITMAP & ~allocated_mask
        transition = _step(
            model,
            plan_empty,
            _cycle(free_bitmap, min(3, len(model.window))),
        )
        for slot in transition.delivered_slots:
            allocated_mask |= 1 << slot
    _step(model, plan_empty, _cycle(0, 0))
    released = _step(model, plan_empty, _cycle(ALL_FREE_BITMAP, 0))
    assert released.refill_candidates == tuple(range(SLOT_COUNT))
    assert released.refill_selected == (0, 1, 2)
    assert released.post_outputs.valid_slots == (0, 1, 2)
    assert released.post_outputs.can_allocate == (1, 1, 1)
    allocated_mask = 0
    while model.window:
        free_bitmap = ALL_FREE_BITMAP & ~allocated_mask
        transition = _step(
            model,
            plan_empty,
            _cycle(free_bitmap, min(3, len(model.window))),
        )
        for slot in transition.delivered_slots:
            allocated_mask |= 1 << slot
    assert model.window == ()

    plans = [
        ("one", plan_one),
        ("two", plan_two),
        ("three", plan_three),
        ("many", plan_many),
        ("low", plan_low),
        ("empty", plan_empty),
    ]
    all_transitions = []
    for label, plan in plans:
        assert plan[-1].next_window == (), f"{label}: window not closed"
        assert plan[-1].next_reserved_mask == 0, f"{label}: reserved not closed"
        receipts, ledger = await _run_plan(env, plan, label)
        assert ledger == set(range(SLOT_COUNT)), (
            f"{label}: ownership ledger mismatch: missing="
            f"{sorted(set(range(SLOT_COUNT)) - ledger)}, extra={sorted(ledger - set(range(SLOT_COUNT)))}"
        )
        all_transitions.extend(plan)

    selected_transitions = [t for t in all_transitions if t.refill_selected]
    candidate_sizes = {min(len(t.refill_candidates), 4) for t in selected_transitions}
    assert {1, 2, 3, 4}.issubset(candidate_sizes), candidate_sizes
    regions = {_refill_region(t.refill_candidates) for t in selected_transitions}
    assert regions == {1, 2, 3}, regions
    appended_counts = {len(t.refill_selected) for t in selected_transitions}
    assert {1, 2, 3}.issubset(appended_counts), appended_counts
    for transition in selected_transitions:
        assert list(transition.refill_selected) == sorted(transition.refill_selected)
        assert set(transition.refill_selected).issubset(set(transition.refill_candidates))
        for slot in transition.refill_selected:
            assert _bit(transition.pre_reserved_mask, slot) == 0
            assert _bit(transition.request.free_bitmap, slot) == 1

    await _finish_balanced(env, all_transitions, label="refill-order")


@pytest.mark.scenario("S-REFILL-LATENCY")
async def test_template_refill_latency_start_of_cycle_qualification(env):
    """S-REFILL-LATENCY: refill eligibility uses start-of-cycle state.

    Legal stimulus: four targeted timing cases after legal reset/consumption
    histories: (a) empty window then release a new freeBitmap bit with
    allocateCount=0; (b) full window (windowCount=6) with allocateCount=3 and
    unreserved free slots; (c) windowCount=5 with allocateCount=1 and one
    unreserved free slot; (d) windowCount=4 with at least two unreserved free
    slots. For (c)/(d) the future candidates are already free in the reset
    initial freeBitmap, so released_slots is empty and the coverage timing
    cases are reached without a same-cycle release; the request is still legal
    and producer-reachable (freeBitmap bit 1 = available, held slots 0).
    Record freeBitmap/allocateCount in the input-stable phase and sample
    outputs after the rising edge and in the next cycle.

    Independent expected: (a) the newly released slot is absent from the
    same-cycle pre-edge candidates and first becomes visible after the edge;
    (b) full-window refillReq is all false even though allocateCount frees
    space, so nothing appends on that edge and the next cycle appends; (c)
    only rank0 refills, appending one slot and leaving windowCount=5; (d)
    rank0/rank1 refill, appending two slots.

    Completion: all four boundary combinations are sampled and compared with
    the independent timing/window model; each case includes an
    appears/does-not-appear paired control and no same-cycle input-to-output
    penetration; env.finish() closes all obligations.
    """
    # (a) empty window, newly released slot not visible in same-cycle output.
    plan_a = _run_requests(
        [
            _reset(),
            _cycle(RESERVED_ONLY_BITMAP, 3),
            _cycle(0x38, 0),
            _cycle(0x38, 3),
            _cycle(0, 0),
            _cycle(1 << 50, 0),
            _cycle(1 << 50, 1),
        ]
    )
    latency = plan_a[5]
    assert latency.pre_outputs.can_allocate == (0, 0, 0)
    assert latency.pre_outputs.valid_slots == ()
    assert latency.refill_selected == (50,)
    assert latency.post_outputs.can_allocate == (1, 0, 0)
    assert latency.post_outputs.valid_slots == (50,)
    assert plan_a[6].delivered_slots == (50,)
    assert latency.released_slots and latency.new_release_visible_same_cycle == 0

    # (b) full window, allocateCount=3, unreserved free slots exist.
    free_after_012 = ALL_FREE_BITMAP & ~0x7
    plan_b = _run_requests(
        [
            _reset(ALL_FREE_BITMAP),
            _cycle(ALL_FREE_BITMAP, 3),
            _cycle(free_after_012, 0),
            _cycle(free_after_012, 3),
        ]
    )
    full = plan_b[1]
    assert full.pre_window_count == 6
    assert full.refill_candidates == tuple(range(6, SLOT_COUNT))
    assert full.refill_selected == ()
    assert full.post_window_count == 3
    assert not full.released_slots
    assert plan_b[2].refill_selected == (6, 7, 8)
    assert plan_b[2].post_window_count == 6
    assert plan_b[3].post_outputs.valid_slots == (6, 7, 8)

    # (c) windowCount=5, allocateCount=1, one unreserved free slot.
    free_reset_c = RESERVED_ONLY_BITMAP | (1 << 50)
    free_wc5 = 0x3E | (1 << 50)
    plan_c = _run_requests(
        [
            _reset(free_reset_c),
            _cycle(free_reset_c, 1),
            _cycle(free_wc5, 1),
            _cycle(0x3C | (1 << 50), 3),
            _cycle((1 << 5) | (1 << 50), 2),
        ]
    )
    wc5 = plan_c[2]
    assert wc5.pre_window_count == 5
    assert wc5.request.allocate_count == 1
    assert wc5.refill_candidates == (50,)
    assert wc5.refill_selected == (50,)
    assert wc5.post_window_count == 5
    assert wc5.post_outputs.valid_slots == (2, 3, 4)
    assert not wc5.released_slots
    assert plan_c[3].post_outputs.valid_slots == (5, 50)
    assert plan_c[4].post_outputs.valid_slots == ()

    # (d) windowCount=4, allocateCount=0, at least two unreserved free slots.
    free_reset_d = RESERVED_ONLY_BITMAP | (1 << 50) | (1 << 55)
    free_wc4 = 0x3C | (1 << 50) | (1 << 55)
    plan_d = _run_requests(
        [
            _reset(free_reset_d),
            _cycle(free_reset_d, 2),
            _cycle(free_wc4, 0),
            _cycle(free_wc4, 3),
            _cycle((1 << 5) | (1 << 50) | (1 << 55), 3),
        ]
    )
    wc4 = plan_d[2]
    assert plan_d[1].post_window_count == 4
    assert wc4.pre_window_count == 4
    assert wc4.request.allocate_count == 0
    assert wc4.refill_candidates == (50, 55)
    assert wc4.refill_selected == (50, 55)
    assert wc4.post_window_count == 6
    assert not wc4.released_slots
    assert plan_d[3].post_outputs.valid_slots == (5, 50, 55)
    assert plan_d[4].post_outputs.valid_slots == ()

    receipts_a, ledger_a = await _run_plan(env, plan_a, "a")
    receipts_b, ledger_b = await _run_plan(env, plan_b, "b")
    receipts_c, ledger_c = await _run_plan(env, plan_c, "c")
    receipts_d, ledger_d = await _run_plan(env, plan_d, "d")
    assert ledger_a == set(range(SLOT_COUNT))
    assert ledger_b == set(range(6))
    assert ledger_c == set(range(SLOT_COUNT))
    assert ledger_d == set(range(SLOT_COUNT))

    # Paired control (a): slot 50 absent pre-edge, present post-edge, consumed next.
    assert receipts_a[5].pre_snapshot.can_allocate == (0, 0, 0)
    assert receipts_a[5].pre_snapshot.valid_slots == ()
    assert 50 not in receipts_a[5].pre_snapshot.valid_slots
    assert 50 in receipts_a[5].response.valid_slots
    assert receipts_a[6].response.valid_slots == ()

    # Paired control (b): full-window edge does not append; next cycle appends.
    assert receipts_b[1].pre_snapshot.valid_slots == (0, 1, 2)
    assert receipts_b[1].response.valid_slots == (3, 4, 5)
    assert receipts_b[2].response.valid_slots == (3, 4, 5)
    assert receipts_b[3].response.valid_slots == (6, 7, 8)

    # Paired control (c): only rank0 refills, window count remains 5.
    assert receipts_c[2].pre_snapshot.valid_slots == (1, 2, 3)
    assert receipts_c[2].response.valid_slots == (2, 3, 4)
    assert receipts_c[2].response.effective_candidates == 3
    assert receipts_c[3].response.valid_slots == (5, 50)

    # Paired control (d): rank0/rank1 refill, appending two slots to full window.
    assert receipts_d[2].pre_snapshot.valid_slots == (2, 3, 4)
    assert receipts_d[2].response.valid_slots == (2, 3, 4)
    assert receipts_d[3].response.valid_slots == (5, 50, 55)

    all_transitions = plan_a + plan_b + plan_c + plan_d
    await _finish_balanced(env, all_transitions, label="refill-latency")


@pytest.mark.scenario("S-CAPACITY-DRAIN")
async def test_template_capacity_drain_exhaustion_and_recovery(env):
    """S-CAPACITY-DRAIN: 56-slot drain, exhaustion hold and release recovery.

    Legal stimulus: reset with an all-free freeBitmap; allocate all 56 slots
    using legal allocateCount values (mainly 3, ending with 2 then 1), hold
    each boundary state (2 left, 1 left, exhausted) for at least one cycle
    with legal freeBitmap updates; then from the exhausted state release 1,
    2 and all slots through legal freeBitmap updates and continue allocating.

    Independent expected: effective candidates always equal min(windowCount,3);
    the only-2 state shows prefix 110 with slots (54,55), only-1 shows 100
    with slot (55), exhaustion shows 000 and stays 000; release recovery is
    delayed by one refill edge and produces 100 for one release, 110 for two
    releases, and 111 with slots (0,1,2) when all slots are released.

    Completion: full drain to a stable canAllocate=000 is reached, the only-1
    / only-2 / exhausted / release-1 / release-2 / release-all boundaries are
    all observed and compared with the model, the upper-ownership ledger shows
    no duplicate or lost slot, and env.finish() closes all obligations.
    """
    model = BitMapWindowModel()
    plan = []
    allocated_mask = 0
    drained_delivered = []

    def step(request):
        nonlocal allocated_mask
        transition = _step(model, plan, request)
        for slot in transition.delivered_slots:
            allocated_mask |= 1 << slot
            drained_delivered.append(slot)
        return transition

    step(_reset(ALL_FREE_BITMAP))
    while len(model.window) > 2:
        step(
            _cycle(
                ALL_FREE_BITMAP & ~allocated_mask,
                min(3, len(model.window)),
            )
        )

    only_two = step(_cycle(ALL_FREE_BITMAP & ~allocated_mask, 0))
    consume_one = step(_cycle(ALL_FREE_BITMAP & ~allocated_mask, 1))
    only_one = step(_cycle(ALL_FREE_BITMAP & ~allocated_mask, 0))
    consume_last = step(_cycle(ALL_FREE_BITMAP & ~allocated_mask, 1))
    exhausted_hold = step(_cycle(ALL_FREE_BITMAP & ~allocated_mask, 0))

    assert only_two.post_window_count == 2
    assert only_two.post_outputs.can_allocate == (1, 1, 0)
    assert only_two.post_outputs.valid_slots == (54, 55)
    assert consume_one.delivered_slots == (54,)
    assert only_one.post_window_count == 1
    assert only_one.post_outputs.can_allocate == (1, 0, 0)
    assert only_one.post_outputs.valid_slots == (55,)
    assert consume_last.delivered_slots == (55,)
    assert consume_last.post_outputs.can_allocate == (0, 0, 0)
    assert consume_last.post_outputs.valid_slots == ()
    assert exhausted_hold.post_window_count == 0
    assert exhausted_hold.post_outputs.can_allocate == (0, 0, 0)
    assert tuple(drained_delivered) == tuple(range(SLOT_COUNT))

    release_one = step(_cycle(1 << 10, 0))
    step(_cycle(1 << 10, 1))
    step(_cycle(0, 0))
    release_two = step(_cycle((1 << 10) | (1 << 20), 0))
    step(_cycle((1 << 10) | (1 << 20), 2))
    step(_cycle(0, 0))
    release_all = step(_cycle(ALL_FREE_BITMAP, 0))

    assert release_one.post_outputs.can_allocate == (1, 0, 0)
    assert release_one.post_outputs.valid_slots == (10,)
    assert release_one.released_slots == (10,)
    assert release_two.post_outputs.can_allocate == (1, 1, 0)
    assert release_two.post_outputs.valid_slots == (10, 20)
    assert release_two.released_slots == (10, 20)
    assert release_all.post_outputs.can_allocate == (1, 1, 1)
    assert release_all.post_outputs.valid_slots == (0, 1, 2)
    assert release_all.released_slots == tuple(range(SLOT_COUNT))
    assert all(
        0 <= slot < SLOT_COUNT
        for transition in plan
        for slot in transition.post_outputs.valid_slots
    )
    for transition in plan:
        expected_prefix = tuple(
            1 if transition.post_window_count > rank else 0 for rank in range(3)
        )
        assert transition.post_outputs.can_allocate == expected_prefix

    receipts, ledger = await _run_plan(env, plan, "capacity")
    assert ledger == set()

    # Recovery receipts: one-release gives 100, two-release gives 110, all 111.
    receipts_by_transition = dict(zip((id(t) for t in plan), receipts))
    assert receipts_by_transition[id(release_one)].response.valid_slots == (10,)
    assert receipts_by_transition[id(release_two)].response.valid_slots == (10, 20)
    assert receipts_by_transition[id(release_all)].response.valid_slots == (0, 1, 2)

    await _finish_balanced(env, plan, label="capacity-drain")


@pytest.mark.scenario("S-OWNERSHIP-ROUNDS")
async def test_template_ownership_rounds_two_full_slot_cycles(env):
    """S-OWNERSHIP-ROUNDS: two full 56-slot allocate/release rounds.

    Legal stimulus: reset with an all-free freeBitmap; execute at least two
    complete 56-slot allocate/release rounds with legal freeBitmap histories
    (delivered slots allocated 0 next cycle, reserved window slots stay 1),
    covering slots 0, 5, 6, 55, out-of-order release, batch release, and
    headPtr/tailPtr modulo-6 wrap-around; at least one 55->0 slot wrap.

    Independent expected: each delivered slot was free and unreserved at
    delivery time, lies in 0..55, and has no duplicate inside the valid prefix
    or in-flight reserved set; every slot is delivered exactly once and
    returned exactly once per round; after two wrap-around rounds no slot is
    lost or retained twice.

    Completion: two full 56-slot delivery/return rounds are accounted for by
    the independent ownership ledger with no duplicate, lost or out-of-range
    slot, at least one 55->0 delivery wrap and at least one headPtr modulo-6
    wrap, every delivery matches the model, and env.finish() closes all
    obligations.
    """
    model = BitMapWindowModel()
    plan = []
    allocated_mask = 0
    round1_delivered = []
    round2_delivered = []

    def step(request):
        nonlocal allocated_mask
        transition = _step(model, plan, request)
        for slot in transition.delivered_slots:
            allocated_mask |= 1 << slot
        return transition

    # Round 1: reset then deliver all 56 slots once (0..55), clearing
    # delivered bits in the following legal freeBitmap.
    step(_reset(ALL_FREE_BITMAP))
    while model.window:
        transition = step(
            _cycle(
                ALL_FREE_BITMAP & ~allocated_mask,
                min(3, len(model.window)),
            )
        )
        round1_delivered.extend(transition.delivered_slots)
    step(_cycle(0, 0))  # settle pending delivered slots after the round
    # Release all 56 slots in one legal batch; refill reserves (0,1,2).
    step(_cycle(ALL_FREE_BITMAP, 0))

    # Round 2: deliver all 56 slots again from the refilled window.
    allocated_mask = 0
    while model.window:
        transition = step(
            _cycle(
                ALL_FREE_BITMAP & ~allocated_mask,
                min(3, len(model.window)),
            )
        )
        round2_delivered.extend(transition.delivered_slots)
    step(_cycle(0, 0))
    # Release all 56 slots in two batches (odd slots, then even slots) while
    # keeping the newly reserved slots at 1 in freeBitmap.
    odd_slots_mask = sum(1 << slot for slot in range(1, SLOT_COUNT, 2))
    step(_cycle(odd_slots_mask, 0))
    step(_cycle(ALL_FREE_BITMAP, 0))

    assert tuple(round1_delivered) == tuple(range(SLOT_COUNT))
    assert tuple(round2_delivered) == tuple(range(SLOT_COUNT))
    assert len(set(round1_delivered)) == SLOT_COUNT
    assert len(set(round2_delivered)) == SLOT_COUNT
    assert any(t.wrap_slot55_to_0 for t in plan)
    assert any(t.wrap_headptr_mod6 for t in plan)
    delivered_set = set(round1_delivered) | set(round2_delivered)
    assert {0, 5, 6, 55}.issubset(delivered_set)
    for transition in plan:
        assert len(set(transition.post_outputs.valid_slots)) == len(
            transition.post_outputs.valid_slots
        )
        assert all(
            0 <= slot < SLOT_COUNT
            for slot in transition.post_outputs.valid_slots
        )
        assert all(
            slot in transition.next_window
            for slot in transition.post_outputs.valid_slots
        )
        assert len(set(transition.next_window)) == len(transition.next_window)
        assert transition.post_reserved_mask == sum(
            1 << slot for slot in transition.next_window
        )

    release_events = [t for t in plan if t.released_slots]
    assert len(release_events) == 3, [len(t.released_slots) for t in release_events]
    round1_return = release_events[0].released_slots
    round2_return = []
    for transition in release_events[1:]:
        round2_return.extend(transition.released_slots)
    assert sorted(round1_return) == list(range(SLOT_COUNT))
    assert sorted(round2_return) == list(range(SLOT_COUNT))
    assert len(round2_return) == SLOT_COUNT
    assert all(round1_return.count(slot) == 1 for slot in range(SLOT_COUNT))
    assert all(round2_return.count(slot) == 1 for slot in range(SLOT_COUNT))

    receipts, ledger = await _run_plan(env, plan, "ownership")
    assert ledger == set()
    assert len(receipts) == len(plan)
    await _finish_balanced(env, plan, label="ownership-rounds")


@pytest.mark.scenario("S-ALLOC-ORDER-SEQ", "S-LEGAL-DOMAIN-GUARD")
async def test_template_alloc_order_seq_full_fifo_legal_domain(env):
    """S-ALLOC-ORDER-SEQ: legal full 56-slot FIFO delivery with mixed counts.

    Legal stimulus: reset with all-free freeBitmap; consume the full window
    with allocateCount=3, then clear delivered bits 0..2 and consume a
    mixed-width prefix (allocateCount=2) so the independent window becomes
    [5,6,7,8] and the valid output prefix is [5,6,7] (slot 6 at rank 1 and
    slot 7 at rank 2); continue with legal allocateCount values while clearing
    each delivered slot's freeBitmap bit on the following cycle until all 56
    slots are delivered and the window is empty; settle with freeBitmap=0.

    Independent expected: valid allocateSlot ranks follow the FIFO order
    0..55 with no duplicate or gap, canAllocate is the contiguous window
    prefix, slot 6/7 appear at ranks 1/2 in the shifted window state, and all
    valid outputs match the independent window model.

    Completion: all 56 slots are delivered and compared once, headPtr wraps
    around the modulo-6 window at least once, the model window and reserved
    mask close to empty, the ownership ledger accounts for every slot, and
    env.finish() closes all obligations.
    """
    model = BitMapWindowModel()
    plan = []
    allocated_mask = 0
    delivered: list[int] = []

    def step(free_bitmap: int, allocate_count: int):
        nonlocal allocated_mask
        transition = _step(model, plan, _cycle(free_bitmap, allocate_count))
        for slot in transition.delivered_slots:
            assert 0 <= slot < SLOT_COUNT, f"delivered slot {slot} out of range"
            allocated_mask |= 1 << slot
            delivered.append(slot)
        return transition

    t_reset = _step(model, plan, _reset(ALL_FREE_BITMAP))
    assert t_reset.post_outputs.valid_slots == (0, 1, 2)

    first = step(ALL_FREE_BITMAP, 3)
    assert first.delivered_slots == (0, 1, 2)
    assert first.post_window_count == 3
    assert first.post_outputs.valid_slots == (3, 4, 5)

    shifted = step(ALL_FREE_BITMAP & ~allocated_mask, 2)
    assert shifted.delivered_slots == (3, 4)
    assert shifted.refill_selected == (6, 7, 8)
    assert shifted.post_window_count == 4
    assert shifted.post_outputs.can_allocate == (1, 1, 1)
    assert shifted.post_outputs.valid_slots == (5, 6, 7)

    next_three = step(ALL_FREE_BITMAP & ~allocated_mask, 3)
    assert next_three.delivered_slots == (5, 6, 7)
    assert next_three.refill_selected == (9, 10)
    assert next_three.post_window_count == 3
    assert next_three.post_outputs.valid_slots == (8, 9, 10)

    while model.window:
        step(ALL_FREE_BITMAP & ~allocated_mask, min(3, len(model.window)))

    settled = step(0, 0)
    assert settled.post_window_count == 0
    assert settled.post_outputs.can_allocate == (0, 0, 0)
    assert settled.post_outputs.valid_slots == ()

    assert tuple(delivered) == tuple(range(SLOT_COUNT))
    assert len(set(delivered)) == SLOT_COUNT
    assert model.window == ()
    assert model.reserved_mask == 0
    assert any(t.wrap_headptr_mod6 for t in plan)

    receipts, ledger = await _run_plan(env, plan, "alloc-order-seq")
    assert ledger == set(range(SLOT_COUNT))
    assert len(receipts) == len(plan)
    await _finish_balanced(env, plan, label="alloc-order-seq")


@pytest.mark.scenario("S-PREFIX-EDGE", "S-LEGAL-DOMAIN-GUARD")
async def test_template_prefix_edge_all_window_counts(env):
    """S-PREFIX-EDGE: sample every windowCount 0..6 with legal counts.

    Legal stimulus: independent plans each start from a legal reset with
    freeBitmap[5:0]=6'h3F (all other slots held), and legally consume prefixes
    to reach windowCount 0,1,2,3,4,5,6; each state is sampled with a legal
    allocateCount including 0 and its maximum min(windowCount,3); delivered
    bits are cleared while reserved window slots stay 1; each plan continues
    until the model window and reserved mask close to zero.

    Independent expected: canAllocate is the contiguous prefix
    windowCount > rank (saturated for 3..6), the effective candidate count is
    min(windowCount,3), valid allocateSlot ranks match the independent model,
    canAllocate=0 ranks are treated as don't-care, and no invalid slot is
    compared.

    Completion: all seven windowCount states are reached and sampled with both
    the zero and maximum legal allocateCount, every valid rank is compared with
    the model, each plan closes to windowCount=0, and env.finish() balances.
    """
    plans = []
    observed: dict[int, set[int]] = {}

    def build_plan(label: str, requests):
        model = BitMapWindowModel()
        plan = []
        for request in requests:
            transition = _step(model, plan, request)
            if not transition.is_reset:
                observed.setdefault(transition.pre_window_count, set()).add(
                    transition.request.allocate_count
                )
        assert plan[-1].post_window_count == 0, f"{label}: window not drained"
        assert plan[-1].next_window == (), f"{label}: next window not empty"
        assert plan[-1].next_reserved_mask == 0, f"{label}: reserved mask not empty"
        plans.append(plan)
        return plan

    build_plan(
        "wc6",
        [
            _reset(),
            _cycle(RESERVED_ONLY_BITMAP, 0),
            _cycle(RESERVED_ONLY_BITMAP, 3),
            _cycle(0x38, 3),
        ],
    )
    build_plan(
        "wc5",
        [
            _reset(),
            _cycle(RESERVED_ONLY_BITMAP, 1),
            _cycle(0x3E, 0),
            _cycle(0x3E, 3),
            _cycle(0x30, 2),
        ],
    )
    build_plan(
        "wc4",
        [
            _reset(),
            _cycle(RESERVED_ONLY_BITMAP, 2),
            _cycle(0x3C, 0),
            _cycle(0x3C, 3),
            _cycle(0x20, 1),
        ],
    )
    build_plan(
        "wc3",
        [
            _reset(),
            _cycle(RESERVED_ONLY_BITMAP, 3),
            _cycle(0x38, 0),
            _cycle(0x38, 3),
        ],
    )
    build_plan(
        "wc2",
        [
            _reset(),
            _cycle(RESERVED_ONLY_BITMAP, 3),
            _cycle(0x38, 1),
            _cycle(0x30, 0),
            _cycle(0x30, 2),
        ],
    )
    build_plan(
        "wc1",
        [
            _reset(),
            _cycle(RESERVED_ONLY_BITMAP, 3),
            _cycle(0x38, 2),
            _cycle(0x20, 0),
            _cycle(0x20, 1),
        ],
    )
    build_plan(
        "wc0",
        [
            _reset(),
            _cycle(RESERVED_ONLY_BITMAP, 3),
            _cycle(0x38, 3),
            _cycle(0, 0),
        ],
    )

    assert set(observed) == set(range(7)), sorted(observed)
    for window_count in range(7):
        counts = observed[window_count]
        assert 0 in counts, (window_count, counts)
        assert min(window_count, 3) in counts, (window_count, counts)

    all_transitions = []
    for index, plan in enumerate(plans):
        receipts, ledger = await _run_plan(env, plan, f"prefix-edge[{index}]")
        assert len(receipts) == len(plan)
        all_transitions.extend(plan)
    await _finish_balanced(env, all_transitions, label="prefix-edge")
