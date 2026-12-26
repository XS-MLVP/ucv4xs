"""Targeted legal-domain experiments for static-review candidates.

These nodes distinguish the three static candidates recorded in
docs/reviews/BitMapFreeList_1-static-review.md without requiring a new full
regression:

- S-WRAP-1: modulo-6 headPtr/tailPtr boundary combinations
  (headPtr in {4,5} with allocateCount in {2,3}; tailPtr in {4,5} with
  refillCount in {2,3}).
- S-REFILL-CAP-1: windowCount in {4,5} with >=3 unreserved free candidates and
  legal allocateCount 0..3.
- S-MASK-1: same-cycle consume+refill updates of the reserved set, checked
  through the independent window/ownership model and no-duplicate ledger.

The whole sequence is legal producer-domain stimulus: reset starts with the
all-free bitmap, each cycle clears only previously delivered slots (making them
allocated) and keeps every reserved window slot at 1; allocateCount is always
within min(windowCount,3). Expected values come from BitMapWindowModel and
explicit independent bookkeeping, never from DUT internals or outputs.
"""

from __future__ import annotations

import pytest

from model import BitMapWindowModel
from transactions import (
    ALL_FREE_BITMAP,
    SLOT_COUNT,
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


def _assert_response(receipt, transition, label: str) -> None:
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
    assert receipt.response.effective_candidates == len(expected_post.valid_slots), label
    for slot in receipt.response.valid_slots:
        assert 0 <= slot < SLOT_COUNT, f"{label}: slot {slot} outside 0..55"
    assert len(set(receipt.response.valid_slots)) == len(receipt.response.valid_slots), label


@pytest.mark.scenario("S-REFILL-LATENCY", "S-OWNERSHIP-ROUNDS", "S-ALLOC-ORDER-SEQ")
async def test_static_candidates_wrap_refillcap_mask_boundaries(env):
    """Exercise exact S-WRAP-1, S-REFILL-CAP-1 and S-MASK-1 boundary states.

    Start from a legal all-free reset and follow a planned legal consumption
    sequence whose independent bookkeeping reaches all headPtr/tailPtr 4/5
    with allocate/refill 2/3 combinations, windowCount 4/5 with >=3
    unreserved free candidates and legal allocateCount 0..3, and concurrent
    consume+refill cycles. Every response is compared with BitMapWindowModel;
    the test asserts the target boundary combinations were actually visited.
    """
    alloc_plan = [2, 2, 1, 2, 3, 3, 3, 1, 3, 1, 1, 0, 2, 0]
    model = BitMapWindowModel()
    transitions = []

    reset_req = _reset(ALL_FREE_BITMAP)
    t_reset = model.preview(reset_req)
    model.apply(t_reset)
    transitions.append(t_reset)

    allocated_mask = 0
    head_ptr = 0
    tail_ptr = 0
    window_count = 6
    hits: set[str] = set()
    same_cycle_events = []

    for index, alloc_count in enumerate(alloc_plan):
        label = f"static-candidates[{index}]"
        free_bitmap = ALL_FREE_BITMAP & ~allocated_mask
        request = _cycle(free_bitmap, alloc_count)
        transition = model.preview(request)
        model.apply(transition)

        assert transition.pre_window_count == window_count, label
        unreserved = tuple(
            slot
            for slot in range(SLOT_COUNT)
            if _bit(free_bitmap, slot) == 1
            and _bit(transition.pre_reserved_mask, slot) == 0
        )
        assert transition.refill_candidates == unreserved, label
        refill_count = len(transition.refill_selected)
        assert refill_count == min(len(unreserved), 3, 6 - window_count), label
        assert len(set(transition.next_window)) == len(transition.next_window), label
        assert transition.post_reserved_mask == sum(
            1 << slot for slot in transition.next_window
        ), label
        assert transition.post_window_count <= 6, label
        assert all(
            _bit(free_bitmap, slot) == 1
            for slot in range(SLOT_COUNT)
            if _bit(transition.pre_reserved_mask, slot) == 1
        ), f"{label}: reserved slot not free in legal freeBitmap"

        if head_ptr in (4, 5) and alloc_count in (2, 3):
            hits.add(f"head{head_ptr}/a{alloc_count}")
        if tail_ptr in (4, 5) and refill_count in (2, 3):
            hits.add(f"tail{tail_ptr}/r{refill_count}")
        if window_count in (4, 5) and len(unreserved) >= 3:
            hits.add(f"wc{window_count}/un3+/a{alloc_count}")
        if alloc_count > 0 and refill_count > 0:
            same_cycle_events.append((index, head_ptr, tail_ptr, alloc_count, refill_count))

        for slot in transition.delivered_slots:
            allocated_mask |= 1 << slot
        head_ptr = (head_ptr + alloc_count) % 6
        tail_ptr = (tail_ptr + refill_count) % 6
        window_count = transition.post_window_count
        transitions.append(transition)

    required = {
        "head4/a2",
        "head4/a3",
        "head5/a2",
        "head5/a3",
        "tail4/r2",
        "tail4/r3",
        "tail5/r2",
        "tail5/r3",
        "wc4/un3+/a0",
        "wc4/un3+/a1",
        "wc4/un3+/a2",
        "wc4/un3+/a3",
        "wc5/un3+/a0",
        "wc5/un3+/a1",
        "wc5/un3+/a2",
        "wc5/un3+/a3",
    }
    assert required.issubset(hits), f"missing boundary combinations: {sorted(required - hits)}"
    assert len(same_cycle_events) >= 4, same_cycle_events

    held: set[int] = set()
    for index, transition in enumerate(transitions):
        label = f"static-candidates[{index}]"
        if transition.is_reset:
            held.clear()
            held.update(
                slot
                for slot in range(SLOT_COUNT)
                if _bit(transition.request.free_bitmap, slot) == 0
            )
        else:
            for slot in transition.released_slots:
                assert slot in held, f"{label}: released slot {slot} not held"
                held.remove(slot)
            for slot in transition.delivered_slots:
                assert slot not in held, f"{label}: duplicate delivery of {slot}"
                assert _bit(transition.request.free_bitmap, slot) == 1, label
                assert _bit(transition.pre_reserved_mask, slot) == 1, label
                held.add(slot)
            for slot in range(SLOT_COUNT):
                if slot in held and slot not in transition.delivered_slots:
                    assert _bit(transition.request.free_bitmap, slot) == 0, (
                        f"{label}: held slot {slot} still free"
                    )
        receipt = await env.offer(transition.request)
        _assert_response(receipt, transition, label)

    summary = await env.finish(timeout_cycles=10, observe_cycles=0)
    total = len(transitions)
    reset_count = sum(1 for transition in transitions if transition.is_reset)
    assert summary["offered"] == total, summary
    assert summary["accepted"] == total, summary
    assert summary["completed"] == total, summary
    assert summary["outstanding"] == 0, summary
    assert summary["response_checks"] == total, summary
    assert summary["stable_checks"] == total - reset_count, summary
    assert summary["response_passed"] == total, summary
    assert summary["stable_passed"] == total - reset_count, summary
    assert env.checker.failed == 0, summary
