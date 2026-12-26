"""Environment facility self-checks for BitMapFreeList_2.

Positive controls run the real DUT through the env fixture and verify the full
sampling/comparison/completion chain. Single-error controls pin each failure to
the promised checkpoint (Scoreboard rank mismatch, illegal-stimulus contract,
or completion/ordering obligation) while keeping the selftest suite PASS.
These are facility self-checks, not DUT functional coverage credit.
"""

import pytest
from toffee import ScoreboardMismatch

from checker import CheckerStateError, FreeListChecker
from model import FreeListModel, IllegalStimulusError
from transactions import CycleRequest, CycleSnapshot, FULL_MASK


def make_snapshot(slots=(0, 1, 2), *, clock=0, reset=0, free_bitmap=0x3F, allocate_count=0):
    return CycleSnapshot(
        clock=clock,
        reset=reset,
        io_freeBitmap=free_bitmap,
        io_allocateCount=allocate_count,
        io_allocateSlot_0=slots[0],
        io_allocateSlot_1=slots[1],
        io_allocateSlot_2=slots[2],
    )


def legal_free(model):
    return FULL_MASK & ~model.held_mask & FULL_MASK


def pad_slots(prefix):
    slots = list(prefix)
    while len(slots) < 3:
        slots.append(63)
    return tuple(slots[:3])


def advance_legal_cycles(checker, cycles):
    for _ in range(cycles):
        model = checker.model
        count = min(3, model.window_count)
        slots = pad_slots(model.expected_offer_prefix())
        snapshot = make_snapshot(
            slots,
            free_bitmap=legal_free(model),
            allocate_count=count,
        )
        checker.pre_edge(snapshot)
        checker.post_edge()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_cycle_chain(env):
    outcome = await env.reset(hold_cycles=2)
    assert outcome.kind == "normal"
    assert outcome.snapshot.reset == 0
    assert outcome.snapshot.io_freeBitmap == FULL_MASK
    assert outcome.snapshot.io_allocateCount == 0
    assert outcome.expected_valid_prefix == (0, 1, 2)
    assert outcome.snapshot.slots[:3] == (0, 1, 2)
    assert env.checker.reset_cycles == 2
    assert env.model.window_count == 6
    assert env.model.held_mask == 0

    alloc1 = await env.allocate(1)
    assert alloc1.step.allocated_slots == (0,)
    assert alloc1.step.window_count_before == 6
    assert alloc1.step.window_count_after == 5
    assert alloc1.snapshot.reset == 0
    assert alloc1.snapshot.io_freeBitmap == FULL_MASK
    assert alloc1.snapshot.io_allocateCount == 1

    alloc2 = await env.allocate(2)
    assert alloc2.step.allocated_slots == (1, 2)
    assert alloc2.step.released_slots == ()
    assert alloc2.snapshot.io_freeBitmap == FULL_MASK & ~0x1 & FULL_MASK
    assert alloc2.snapshot.io_allocateCount == 2
    assert env.model.held_mask == 0b111

    release = await env.release_slots([0])
    assert release.step.released_slots == (0,)
    assert release.step.refilled_slots == (0, 7)
    assert release.step.window_count_after == 6
    assert release.snapshot.io_freeBitmap == env.legal_free_bitmap()

    summary = await env.finish(timeout_cycles=10, observe_cycles=2)
    assert summary["cycles_executed"] == 8
    assert summary["pre_edge_captured"] == 8
    assert summary["pre_edge_consumed"] == 8
    assert summary["cycles_checked"] == 8
    assert summary["reset_cycles"] == 2
    assert summary["window_count"] == env.model.window_count
    assert summary["held_mask"] == env.model.held_mask


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_negative_wrong_slot_detected_at_rank():
    checker = FreeListChecker()
    bad = make_snapshot((0, 5, 2), free_bitmap=FULL_MASK, allocate_count=0)
    with pytest.raises(ScoreboardMismatch) as excinfo:
        checker.pre_edge(bad)
    message = str(excinfo.value)
    assert "'rank': 1" in message
    assert "slot: expected 1, actual 5" in message
    assert checker.pending is None
    assert checker.comparison_cycles == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_negative_illegal_stimulus_controls():
    # Allocate count above current windowCount is rejected before comparison.
    checker = FreeListChecker()
    for _ in range(20):
        if checker.model.window_count == 0:
            break
        advance_legal_cycles(checker, 1)
    assert checker.model.window_count == 0
    with pytest.raises(IllegalStimulusError, match="exceeds model window_count=0"):
        checker.pre_edge(
            make_snapshot((0, 1, 2), free_bitmap=legal_free(checker.model), allocate_count=1)
        )
    assert checker.pending is None

    # Clearing a reserved window slot is illegal stimulus, not a DUT mismatch.
    fresh = FreeListChecker()
    with pytest.raises(IllegalStimulusError, match="cleared reserved window slot"):
        fresh.pre_edge(make_snapshot((0, 1, 2), free_bitmap=FULL_MASK & ~1, allocate_count=0))

    # Marking a non-held slot busy is illegal stimulus.
    with pytest.raises(IllegalStimulusError, match="does not hold"):
        fresh.pre_edge(
            make_snapshot((0, 1, 2), free_bitmap=FULL_MASK & ~(1 << 35), allocate_count=0)
        )

    # Reset cannot confirm allocations or clear initial reserved slots.
    with pytest.raises(IllegalStimulusError, match="reset cycle cannot confirm"):
        fresh.pre_edge(
            make_snapshot((0, 1, 2), reset=1, free_bitmap=FULL_MASK, allocate_count=1)
        )
    with pytest.raises(IllegalStimulusError, match="keep reset reserved slots"):
        fresh.pre_edge(
            make_snapshot((0, 1, 2), reset=1, free_bitmap=FULL_MASK & ~1, allocate_count=0)
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_invalid_ranks_are_dont_care():
    # Exhaust enough of the pool that valid prefix length becomes < 3.
    checker = FreeListChecker()
    guard = 0
    while checker.model.window_count >= 3 and guard < 30:
        advance_legal_cycles(checker, 1)
        guard += 1
    assert checker.model.window_count < 3
    model = checker.model
    prefix = model.expected_offer_prefix()
    arbitrary_tail = pad_slots(prefix)
    snapshot = make_snapshot(
        arbitrary_tail,
        free_bitmap=legal_free(model),
        allocate_count=0,
    )
    pending = checker.pre_edge(snapshot)
    assert pending.expected_prefix == prefix
    assert len(pending.expected_prefix) < 3
    checker.post_edge()
    assert checker.cycles_checked == guard + 1


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_completion_and_order_controls():
    checker = FreeListChecker()
    with pytest.raises(CheckerStateError, match="without a pending"):
        checker.post_edge()

    snapshot = make_snapshot((0, 1, 2), free_bitmap=FULL_MASK, allocate_count=0)
    pending = checker.pre_edge(snapshot)
    assert pending.expected_prefix == (0, 1, 2)
    with pytest.raises(CheckerStateError, match="not committed"):
        checker.pre_edge(snapshot)
    with pytest.raises(CheckerStateError, match="pending pre-edge cycle"):
        checker.assert_settled()

    step = checker.post_edge()
    assert step.allocated_slots == ()
    summary = checker.assert_settled()
    assert summary["cycles_checked"] == 1
    assert summary["comparisons"] == 3


@pytest.mark.selftest
@pytest.mark.envcheck
def test_transaction_fields_and_widths_reject_silent_padding():
    with pytest.raises(ValueError, match="outside 36-bit range"):
        CycleRequest(reset=0, free_bitmap=1 << 36, allocate_count=0)
    with pytest.raises(ValueError, match="outside 2-bit range"):
        CycleRequest(reset=0, free_bitmap=0, allocate_count=4)
    with pytest.raises(ValueError, match="expected int"):
        CycleRequest(reset=0, free_bitmap=0, allocate_count=True)
    with pytest.raises(TypeError):
        CycleRequest(free_bitmap=0, allocate_count=0)  # missing reset field
    with pytest.raises(TypeError):
        CycleRequest(reset=0, free_bitmap=0, allocate_count=0, unknown=1)

    full = {
        "clock": 0,
        "reset": 0,
        "io_freeBitmap": 0x3F,
        "io_allocateCount": 0,
        "io_allocateSlot_0": 0,
        "io_allocateSlot_1": 1,
        "io_allocateSlot_2": 2,
    }
    missing = dict(full)
    del missing["io_allocateSlot_2"]
    with pytest.raises(ValueError, match="missing"):
        CycleSnapshot.from_mapping(missing)
    extra = dict(full)
    extra["io_allocateSlot_3"] = 3
    with pytest.raises(ValueError, match="extra"):
        CycleSnapshot.from_mapping(extra)
    with pytest.raises(ValueError, match="outside 6-bit range"):
        CycleSnapshot.from_mapping({**full, "io_allocateSlot_0": 64})


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_zero_cycles_and_empty_observe(env):
    # A fresh env has no outstanding obligations; finish is bounded and explicit.
    summary = await env.finish(timeout_cycles=1, observe_cycles=0)
    assert summary["cycles_executed"] == 0
    assert summary["pre_edge_captured"] == 0
    assert summary["pre_edge_consumed"] == 0
    assert summary["cycles_checked"] == 0
