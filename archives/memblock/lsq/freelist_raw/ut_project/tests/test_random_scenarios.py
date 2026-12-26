"""Constrained-random real-DUT scenarios for BitMapFreeList_1.

Each node derives every random decision deterministically from the seed wired
by the native fixture (`--toffee-ut-seed` -> native verilator seed and the
`toffee_ut_seed` user property). The generator only emits legal producer-
domain requests: reserved window slots stay free (bit 1), delivered slots are
cleared to allocated (bit 0) in the following cycle, and allocateCount stays
within `min(windowCount, 3)`. Expected outputs come from the independent
`BitMapWindowModel` transition for every offered cycle, with explicit
fixed reset constants, a per-cycle response comparison (valid prefix ranks
only; canAllocate=0 ranks are don't-care), an independent ownership ledger and
bounded obligation closure through `env.finish()`.
"""

from __future__ import annotations

import random

import pytest

from model import BitMapWindowModel
from transactions import (
    ALL_FREE_BITMAP,
    ALLOC_WIDTH,
    RESERVED_ONLY_BITMAP,
    SLOT_COUNT,
    WINDOW_SIZE,
    BitMapCycleRequest,
)

RESET_CAN = (1, 1, 1)
RESET_SLOTS = (0, 1, 2)


def _reset(free_bitmap: int) -> BitMapCycleRequest:
    return BitMapCycleRequest(reset=1, free_bitmap=free_bitmap, allocate_count=0)


def _cycle(free_bitmap: int, allocate_count: int) -> BitMapCycleRequest:
    return BitMapCycleRequest(
        reset=0, free_bitmap=free_bitmap, allocate_count=allocate_count
    )


def _bit(mask: int, slot: int) -> int:
    return (mask >> slot) & 1


def _mask_of(slots) -> int:
    mask = 0
    for slot in slots:
        mask |= 1 << slot
    return mask


def _seed_for(request) -> int:
    """Return the declared seed and verify native fixture property wiring."""
    seed = int(request.config.getoption("--toffee-ut-seed"))
    properties = dict(request.node.user_properties)
    assert properties.get("toffee_ut_seed") == seed, (
        "native fixture seed wiring mismatch: "
        f"--toffee-ut-seed={seed}, user_properties={properties}"
    )
    return seed


def _assert_legal_transition(transition, label: str) -> None:
    """Check producer legal domain and independent model invariants."""
    request = transition.request
    if transition.is_reset:
        assert request.allocate_count == 0, f"{label}: reset allocateCount"
        assert (
            request.free_bitmap & RESERVED_ONLY_BITMAP
        ) == RESERVED_ONLY_BITMAP, f"{label}: reset freeBitmap[5:0]"
        return

    reserved = transition.pre_reserved_mask
    assert (request.free_bitmap & reserved) == reserved, (
        f"{label}: reserved window slots must stay free in freeBitmap"
    )
    assert request.allocate_count <= min(
        transition.pre_window_count, ALLOC_WIDTH
    ), f"{label}: allocateCount exceeds legal prefix"
    candidates = transition.refill_candidates
    selected = transition.refill_selected
    assert list(candidates) == sorted(candidates), (
        f"{label}: refill candidates not ascending"
    )
    assert list(selected) == sorted(selected), (
        f"{label}: refill selection not ascending"
    )
    assert len(selected) <= ALLOC_WIDTH, f"{label}: refill beyond width"
    assert len(selected) <= WINDOW_SIZE - transition.pre_window_count, (
        f"{label}: refill exceeds window capacity"
    )
    assert set(selected).issubset(set(candidates)), (
        f"{label}: selected slot not a candidate"
    )
    assert selected == candidates[: len(selected)], (
        f"{label}: refill must take lowest unreserved candidates"
    )
    assert len(set(transition.next_window)) == len(transition.next_window), (
        f"{label}: duplicate reserved slot in next window"
    )
    assert transition.post_reserved_mask == _mask_of(transition.next_window), (
        f"{label}: reserved mask and window disagree"
    )
    if transition.released_slots:
        assert transition.new_release_visible_same_cycle == 0, (
            f"{label}: released slot visible in same cycle candidates"
        )
    for slot in transition.delivered_slots:
        assert 0 <= slot < SLOT_COUNT, f"{label}: delivered slot out of range"
        assert _bit(request.free_bitmap, slot) == 1, (
            f"{label}: delivered slot {slot} not free in freeBitmap"
        )
        assert _bit(reserved, slot) == 1, (
            f"{label}: delivered slot {slot} not reserved in window"
        )
        assert _bit(transition.pre_reserved_mask, slot) == 1, (
            f"{label}: delivered slot {slot} not reserved in window"
        )


def _assert_response(receipt, transition, label: str) -> None:
    """Compare one real DUT receipt against the independent model transition."""
    assert receipt.accepted is True, f"{label}: request not accepted"
    assert receipt.completed is True, f"{label}: request not completed"
    assert receipt.outstanding == 0, f"{label}: outstanding={receipt.outstanding}"
    assert receipt.response.phase == "RISING_STABLE", label
    assert receipt.accepted_tick == receipt.response.tick, label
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
    assert receipt.response.effective_candidates == len(
        expected_post.valid_slots
    ), label
    assert len(set(receipt.response.valid_slots)) == len(
        receipt.response.valid_slots
    ), label


def _update_ledger(held: set[int], transition, label: str) -> None:
    """Update an independent upper-ownership ledger from a planned transition."""
    if transition.is_reset:
        held.clear()
        held.update(
            slot
            for slot in range(SLOT_COUNT)
            if _bit(transition.request.free_bitmap, slot) == 0
        )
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
        _assert_response(receipt, transition, ring)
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


def _next_free_bitmap(rng: random.Random, model: BitMapWindowModel) -> int:
    """Build a legal freeBitmap from model ownership with random releases."""
    free = model.prev_free_bitmap & ~_mask_of(model.pending_alloc)
    held = sorted(model.held)
    if held:
        choice = rng.random()
        released: list[int] = []
        if choice < 0.20:
            released = []
        elif choice < 0.45:
            released = [rng.choice(held)]
        elif choice < 0.70:
            count = rng.randint(1, min(3, len(held)))
            released = rng.sample(held, count)
        elif choice < 0.85:
            low = [slot for slot in held if slot < 6]
            high = [slot for slot in held if slot >= 50]
            pool = rng.choice([low, high, held])
            if not pool:
                pool = held
            count = rng.randint(1, min(3, len(pool)))
            released = rng.sample(pool, count)
        else:
            released = list(held)
        for slot in released:
            free |= 1 << slot
    free |= model.reserved_mask
    return free


def _next_alloc_count(
    rng: random.Random, model: BitMapWindowModel, *, allow_zero: bool = True
) -> int:
    capacity = min(len(model.window), ALLOC_WIDTH)
    if capacity == 0:
        return 0
    roll = rng.random()
    if allow_zero and roll < 0.15:
        return 0
    if roll < 0.45:
        return capacity
    return rng.randint(1, capacity)


def _append_random_cycle(
    rng: random.Random,
    model: BitMapWindowModel,
    plan: list,
    *,
    allow_zero: bool = True,
):
    free_bitmap = _next_free_bitmap(rng, model)
    allocate_count = _next_alloc_count(rng, model, allow_zero=allow_zero)
    request = _cycle(free_bitmap, allocate_count)
    transition = model.preview(request)
    _assert_legal_transition(transition, f"plan[{len(plan)}]")
    model.apply(transition)
    plan.append(transition)
    return transition


@pytest.mark.random
@pytest.mark.scenario("S-RESET-MID", "S-LEGAL-DOMAIN-GUARD")
async def test_random_reset_mid_histories(env, request):
    """S-RESET-MID: random legal histories then asynchronous reset clear."""
    seed = _seed_for(request)
    rng = random.Random(seed)
    all_transitions = []

    for history_index in range(3):
        label = f"random-reset-mid[{history_index}]"
        reset_free = rng.choice((ALL_FREE_BITMAP, RESERVED_ONLY_BITMAP))
        model = BitMapWindowModel()
        plan = []
        t_reset = model.preview(_reset(reset_free))
        _assert_legal_transition(t_reset, f"{label}.reset")
        model.apply(t_reset)
        plan.append(t_reset)

        # Force at least one legal consumption so the pre-reset state is
        # non-initial, then extend with random legal cycles.
        first_free = _next_free_bitmap(rng, model)
        first_count = rng.randint(1, min(len(model.window), ALLOC_WIDTH))
        first_request = _cycle(first_free, first_count)
        t_first = model.preview(first_request)
        _assert_legal_transition(t_first, f"{label}.first")
        model.apply(t_first)
        plan.append(t_first)
        for _ in range(rng.randint(1, 8)):
            _append_random_cycle(rng, model, plan)

        await _run_plan(env, plan, label)
        all_transitions.extend(plan)
        last_transition = plan[-1]

        before_async = env.sample_comb(phase="PRE_ASYNC_RESET")
        expected_pre = last_transition.post_outputs
        assert before_async.reset == 0, label
        assert before_async.can_allocate == expected_pre.can_allocate, label
        assert before_async.valid_slots == expected_pre.valid_slots, label

        tick_before = env.backend.tick
        async_free = rng.choice((ALL_FREE_BITMAP, RESERVED_ONLY_BITMAP))
        async_snapshot = env.drive_async_reset(async_free)
        assert env.backend.tick == tick_before, (
            f"{label}: asynchronous reset advanced the clock"
        )
        assert async_snapshot.reset == 1, label
        assert async_snapshot.can_allocate == RESET_CAN, label
        assert async_snapshot.valid_slots == RESET_SLOTS, label

        after_plan = []
        hold_request = _reset(async_free)
        t_hold = model.preview(hold_request)
        _assert_legal_transition(t_hold, f"{label}.hold")
        model.apply(t_hold)
        after_plan.append(t_hold)

        release_request = _cycle(model.prev_free_bitmap, 0)
        t_release = model.preview(release_request)
        _assert_legal_transition(t_release, f"{label}.release")
        model.apply(t_release)
        after_plan.append(t_release)

        for _ in range(rng.randint(1, 4)):
            _append_random_cycle(rng, model, after_plan)

        await _run_plan(env, after_plan, label + ".after")
        all_transitions.extend(after_plan)

    await _finish_balanced(env, all_transitions, label="random-reset-mid")


@pytest.mark.random
@pytest.mark.scenario(
    "S-ALLOC-ORDER-SEQ",
    "S-REFILL-ORDER",
    "S-REFILL-LATENCY",
    "S-LEGAL-DOMAIN-GUARD",
)
async def test_random_mixed_legal_workload(env, request):
    """Constrained-random legal workload for alloc/refill/latency mixes."""
    seed = _seed_for(request)
    rng = random.Random(seed)
    all_transitions = []
    delivered_seen: set[int] = set()
    refill_cycles = 0
    release_cycles = 0
    latency_release_cycles = 0

    for run_index in range(3):
        label = f"random-mixed[{run_index}]"
        reset_free = rng.choice((ALL_FREE_BITMAP, RESERVED_ONLY_BITMAP))
        model = BitMapWindowModel()
        plan = []
        t_reset = model.preview(_reset(reset_free))
        _assert_legal_transition(t_reset, f"{label}.reset")
        model.apply(t_reset)
        plan.append(t_reset)

        for _ in range(rng.randint(50, 80)):
            transition = _append_random_cycle(rng, model, plan)
            if transition.refill_selected:
                refill_cycles += 1
            if transition.released_slots:
                release_cycles += 1
                if transition.new_release_visible_same_cycle == 0:
                    latency_release_cycles += 1
            delivered_seen.update(transition.delivered_slots)

        receipts, ledger = await _run_plan(env, plan, label)
        assert len(receipts) == len(plan), label
        assert ledger == set(model.held) | set(model.pending_alloc), label
        all_transitions.extend(plan)

    assert refill_cycles > 0
    assert release_cycles > 0
    assert latency_release_cycles > 0
    assert len(delivered_seen) >= 28
    await _finish_balanced(env, all_transitions, label="random-mixed")


@pytest.mark.random
@pytest.mark.scenario(
    "S-CAPACITY-DRAIN",
    "S-OWNERSHIP-ROUNDS",
    "S-ALLOC-ORDER-SEQ",
    "S-LEGAL-DOMAIN-GUARD",
)
async def test_random_capacity_and_ownership_rounds(env, request):
    """Two randomized 56-slot rounds with exhaustion and release recovery."""
    seed = _seed_for(request)
    rng = random.Random(seed)
    model = BitMapWindowModel()
    plan = []

    def planned(req, label: str):
        transition = model.preview(req)
        _assert_legal_transition(transition, label)
        model.apply(transition)
        plan.append(transition)
        return transition

    planned(_reset(ALL_FREE_BITMAP), "random-owner.reset")
    deliveries: list[list[int]] = []

    for round_index in range(2):
        delivered: list[int] = []
        while model.window:
            free_bitmap = (
                model.prev_free_bitmap
                & ~_mask_of(model.pending_alloc)
                | model.reserved_mask
            )
            capacity = min(len(model.window), ALLOC_WIDTH)
            roll = rng.random()
            if roll < 0.10:
                count = 0
            elif roll < 0.45:
                count = capacity
            else:
                count = rng.randint(1, capacity)
            transition = planned(
                _cycle(free_bitmap, count),
                f"random-owner[{round_index}].drain",
            )
            assert len(transition.delivered_slots) == count, round_index
            assert all(
                0 <= slot < SLOT_COUNT for slot in transition.delivered_slots
            ), round_index
            delivered.extend(transition.delivered_slots)

        assert len(delivered) == SLOT_COUNT, (round_index, delivered)
        assert len(set(delivered)) == SLOT_COUNT, (round_index, delivered)
        assert sorted(delivered) == list(range(SLOT_COUNT)), round_index
        deliveries.append(delivered)

        empty_free = model.prev_free_bitmap & ~_mask_of(model.pending_alloc)
        empty_hold = planned(
            _cycle(empty_free, 0), f"random-owner[{round_index}].empty-hold"
        )
        assert empty_hold.pre_outputs.can_allocate == (0, 0, 0), round_index
        assert empty_hold.post_outputs.can_allocate == (0, 0, 0), round_index
        assert empty_hold.post_window_count == 0, round_index

        # Release one random held slot: recovery prefix is 100.
        one_slot = rng.choice(sorted(model.held))
        free_one = model.prev_free_bitmap | (1 << one_slot)
        release_one = planned(
            _cycle(free_one, 0), f"random-owner[{round_index}].release-one"
        )
        assert release_one.refill_selected == (one_slot,), round_index
        assert release_one.post_outputs.can_allocate == (1, 0, 0), round_index
        assert release_one.post_outputs.valid_slots == (one_slot,), round_index
        consume_one = planned(
            _cycle(free_one, 1), f"random-owner[{round_index}].consume-one"
        )
        assert consume_one.delivered_slots == (one_slot,), round_index
        free_zero = model.prev_free_bitmap & ~_mask_of(model.pending_alloc)
        planned(
            _cycle(free_zero, 0), f"random-owner[{round_index}].empty-hold2"
        )

        # Release two random held slots: recovery prefix is 110.
        two_slots = sorted(rng.sample(sorted(model.held), 2))
        free_two = model.prev_free_bitmap | _mask_of(two_slots)
        release_two = planned(
            _cycle(free_two, 0), f"random-owner[{round_index}].release-two"
        )
        assert release_two.refill_selected == tuple(two_slots), round_index
        assert release_two.post_outputs.can_allocate == (1, 1, 0), round_index
        consume_two = planned(
            _cycle(free_two, 2), f"random-owner[{round_index}].consume-two"
        )
        assert set(consume_two.delivered_slots) == set(two_slots), round_index
        free_zero = model.prev_free_bitmap & ~_mask_of(model.pending_alloc)
        planned(
            _cycle(free_zero, 0), f"random-owner[{round_index}].empty-hold3"
        )

        if round_index == 0:
            # Release all held slots across two randomized out-of-order batches.
            shuffled = sorted(model.held)
            rng.shuffle(shuffled)
            split = rng.randint(1, SLOT_COUNT - 1)
            batch_one = sorted(shuffled[:split])
            free_batch_one = model.prev_free_bitmap | _mask_of(batch_one)
            planned(
                _cycle(free_batch_one, 0),
                f"random-owner[{round_index}].release-batch1",
            )
            remaining = sorted(model.held)
            free_batch_two = model.prev_free_bitmap | _mask_of(remaining)
            planned(
                _cycle(free_batch_two, 0),
                f"random-owner[{round_index}].release-batch2",
            )
        else:
            # Single full release: lowest three (0,1,2) refill, prefix 111.
            release_all = planned(
                _cycle(ALL_FREE_BITMAP, 0),
                f"random-owner[{round_index}].release-all",
            )
            assert release_all.refill_selected == (0, 1, 2), round_index
            assert release_all.post_outputs.can_allocate == (1, 1, 1), round_index
            assert release_all.post_outputs.valid_slots == (0, 1, 2), round_index

    assert len(deliveries) == 2
    receipts, ledger = await _run_plan(env, plan, "random-owner")
    assert len(receipts) == len(plan)
    assert ledger == set(model.held) | set(model.pending_alloc)
    await _finish_balanced(env, plan, label="random-owner")
