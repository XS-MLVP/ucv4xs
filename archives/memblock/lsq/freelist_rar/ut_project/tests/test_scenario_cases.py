"""Real-DUT scenario cases for BitMapFreeList active verification scenarios.

Every case builds a legal precondition through the transaction API, predicts
same-edge candidate snapshots with the independent FreeListModel (no DUT
internal reads), compares through the checker and settles all accepted cycles
with env.finish().  Oracles remain inferred because BMF-CONTRACT is open.
"""

import pytest

from model import ALL_BITS, ScenarioRunner


def _bits(*slots: int) -> int:
    value = 0
    for slot in slots:
        value |= 1 << slot
    return value


def _assert_settled(runner: ScenarioRunner, resets: int = 1) -> dict:
    status = runner.finish()
    expected = runner.cycles + 2 * resets
    assert status["requests_accepted"] == expected
    assert status["cycles_checked"] == expected
    assert status["snapshots_compared"] == expected
    return status


async def _drain_to_empty(runner: ScenarioRunner):
    """From reset: consume slots 0..5 in two legal count=3 cycles."""

    await runner.cycle(0x3F, 3)
    await runner.cycle(0x38, 3)
    obs, plan = await runner.cycle(0x00, 0)
    assert obs.outputs.can_allocate == (False, False, False)
    assert plan.window_count_before == 0
    return obs


@pytest.mark.scenario("S-RESET-MIDOP")
async def test_s_reset_midop(env):
    """S-RESET-MIDOP: mid-operation reset rebuilds the [0..5] window."""

    runner = ScenarioRunner(env)
    await runner.reset()
    await _drain_to_empty(runner)
    release, plan = await runner.cycle(0x40, 0)
    assert release.outputs.can_allocate == (False, False, False)
    assert plan.refill_slots == (6,)
    assert runner.model.window == (6,)
    assert runner.model.window_count == 1

    # Reset while window holds non-initial slot 6 and slots 0..5 are allocated.
    _, release_obs = await runner.reset()
    assert release_obs.outputs.can_allocate == (True, True, True)
    assert release_obs.outputs.valid_slots == (0, 1, 2)
    assert 6 not in release_obs.outputs.valid_slots
    assert runner.model.window == (0, 1, 2, 3, 4, 5)
    assert runner.model.allocated == frozenset()

    # Subsequent allocation restarts from independent [0..5], no old slot 6.
    confirm, _ = await runner.cycle(0x3F, 1)
    assert confirm.outputs.valid_slots == (0, 1, 2)
    advanced, _ = await runner.cycle(0x3E, 0)
    assert advanced.outputs.valid_slots == (1, 2, 3)
    assert 6 not in advanced.outputs.valid_slots
    assert runner.model.delivered_history == [0]
    _assert_settled(runner, resets=2)


@pytest.mark.scenario("S-CAPACITY-ZERO")
async def test_s_capacity_zero(env):
    """S-CAPACITY-ZERO: drained window offers canAllocate_0..2=(0,0,0)."""

    runner = ScenarioRunner(env)
    await runner.reset()
    obs = await _drain_to_empty(runner)
    assert obs.outputs.can_allocate == (False, False, False)
    assert runner.model.window_count == 0
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5]
    _assert_settled(runner)


@pytest.mark.scenario("S-CAPACITY-ONE")
async def test_s_capacity_one(env):
    """S-CAPACITY-ONE: one remaining slot gives canAllocate_0..2=(1,0,0)."""

    runner = ScenarioRunner(env)
    await runner.reset()
    await runner.cycle(0x3F, 3)
    await runner.cycle(0x38, 2)
    obs, plan = await runner.cycle(0x20, 0)
    assert obs.outputs.can_allocate == (True, False, False)
    assert obs.outputs.valid_slots == (5,)
    assert plan.window_count_before == 1
    assert runner.model.window == (5,)
    assert runner.model.delivered_history == [0, 1, 2, 3, 4]
    _assert_settled(runner)


@pytest.mark.scenario("S-CAPACITY-TWO")
async def test_s_capacity_two(env):
    """S-CAPACITY-TWO: two remaining slots give canAllocate_0..2=(1,1,0)."""

    runner = ScenarioRunner(env)
    await runner.reset()
    await runner.cycle(0x3F, 3)
    await runner.cycle(0x38, 1)
    obs, plan = await runner.cycle(0x30, 0)
    assert obs.outputs.can_allocate == (True, True, False)
    assert obs.outputs.valid_slots == (4, 5)
    assert plan.window_count_before == 2
    assert runner.model.window == (4, 5)
    assert runner.model.delivered_history == [0, 1, 2, 3]
    _assert_settled(runner)


@pytest.mark.scenario("S-ALLOC-COUNT1")
async def test_s_alloc_count1_with_two_valid_offers(env):
    """C-ALLOC: legal count=1 with two valid offers consumes only the head slot."""

    runner = ScenarioRunner(env)
    await runner.reset()
    await runner.cycle(0x3F, 3)
    await runner.cycle(0x38, 1)
    # Window now holds [4, 5] with canAllocate_0..2=(1,1,0): prefix length 2.
    partial, plan = await runner.cycle(0x30, 1)
    assert partial.outputs.can_allocate == (True, True, False)
    assert partial.outputs.valid_slots == (4, 5)
    assert plan.expected.valid_prefix_len == 2
    assert plan.window_count_before == 2
    assert plan.delivered_slots == (4,)
    assert runner.model.window == (5,)
    # Only slot 4 was consumed; slot 5 remains as the single valid offer.
    remaining, plan2 = await runner.cycle(0x20, 0)
    assert remaining.outputs.can_allocate == (True, False, False)
    assert remaining.outputs.valid_slots == (5,)
    assert plan2.window_count_before == 1
    await runner.cycle(0x20, 1)
    tail, _ = await runner.cycle(0x00, 0)
    assert tail.outputs.can_allocate == (False, False, False)
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5]
    _assert_settled(runner)


@pytest.mark.scenario("S-CAPACITY-THREE")
async def test_s_capacity_three(env):
    """S-CAPACITY-THREE: exactly three slots offer 111 then drain to 000."""

    runner = ScenarioRunner(env)
    await runner.reset()
    await runner.cycle(0x3F, 3)
    three, plan = await runner.cycle(0x38, 0)
    assert three.outputs.can_allocate == (True, True, True)
    assert three.outputs.valid_slots == (3, 4, 5)
    assert plan.window_count_before == 3
    assert runner.model.window == (3, 4, 5)
    await runner.cycle(0x38, 3)
    drained, plan2 = await runner.cycle(0x00, 0)
    assert drained.outputs.can_allocate == (False, False, False)
    assert plan2.window_count_before == 0
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5]
    _assert_settled(runner)


@pytest.mark.scenario("S-CAPACITY-FULL")
async def test_s_capacity_full(env):
    """S-CAPACITY-FULL: full six-slot window delivers 0..5 exactly once."""

    runner = ScenarioRunner(env)
    await runner.reset()
    full, plan = await runner.cycle(0x3F, 0)
    assert full.outputs.can_allocate == (True, True, True)
    assert full.outputs.valid_slots == (0, 1, 2)
    assert plan.window_count_before == 6
    await runner.cycle(0x3F, 3)
    await runner.cycle(0x38, 3)
    empty, plan2 = await runner.cycle(0x00, 0)
    assert empty.outputs.can_allocate == (False, False, False)
    assert plan2.window_count_before == 0
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5]
    _assert_settled(runner)


@pytest.mark.scenario("S-REFILL-DEDUP-RESERVED")
async def test_s_refill_dedup_reserved(env):
    """S-REFILL-DEDUP-RESERVED: reserved slots are not refilled twice."""

    runner = ScenarioRunner(env)
    await runner.reset()
    for _ in range(2):
        await runner.cycle(0x3F, 0)
    # Full window suppresses refill of newly released slot 6 while consuming 0..2.
    await runner.cycle(0x7F, 3)
    assert runner.model.window == (3, 4, 5)
    # Clear allocated bits 0..2; slot 6 refills once into reserved set.
    refill, plan = await runner.cycle(0x78, 0)
    assert refill.outputs.valid_slots == (3, 4, 5)
    assert plan.refill_slots == (6,)
    assert runner.model.window == (3, 4, 5, 6)
    assert runner.model.reserved == frozenset({3, 4, 5, 6})
    # Allocate slot 3; reserved bits 3..6 stay 1 and are not refilled again.
    consume, plan2 = await runner.cycle(0x78, 1)
    assert consume.outputs.valid_slots == (3, 4, 5)
    assert plan2.refill_slots == ()
    assert runner.model.window == (4, 5, 6)
    # Free space grows only with a newly released slot 7, not duplicated 4..6.
    grow, plan3 = await runner.cycle(0xF0, 0)
    assert grow.outputs.valid_slots == (4, 5, 6)
    assert plan3.refill_slots == (7,)
    assert runner.model.window == (4, 5, 6, 7)
    # Settle 4,5,6 then 7 and confirm each identity appears once.
    await runner.cycle(0xF0, 3)
    last, _ = await runner.cycle(0x80, 1)
    assert last.outputs.valid_slots == (7,)
    tail, _ = await runner.cycle(0x00, 0)
    assert tail.outputs.can_allocate == (False, False, False)
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5, 6, 7]
    _assert_settled(runner)


@pytest.mark.scenario("S-REFILL-FULL-SUPPRESS")
async def test_s_refill_full_suppress(env):
    """S-REFILL-FULL-SUPPRESS: full window suppresses refill until space exists."""

    runner = ScenarioRunner(env)
    await runner.reset()
    full, plan = await runner.cycle(0x1FF, 0)
    assert full.outputs.valid_slots == (0, 1, 2)
    assert plan.window_count_before == 6
    assert plan.candidate_count == 3
    assert plan.refill_slots == ()
    assert runner.model.window_count == 6
    # Consume 0..2; pre-edge full window still suppresses refill of 6,7,8.
    alloc, plan2 = await runner.cycle(0x1FF, 3)
    assert alloc.outputs.valid_slots == (0, 1, 2)
    assert plan2.refill_slots == ()
    assert runner.model.window == (3, 4, 5)
    # Next cycle has pre-edge room 3 and refills 6,7,8 in order.
    refill, plan3 = await runner.cycle(0x1F8, 0)
    assert refill.outputs.valid_slots == (3, 4, 5)
    assert plan3.refill_slots == (6, 7, 8)
    assert runner.model.window == (3, 4, 5, 6, 7, 8)
    # Drain in two 3-slot cycles and verify order and capacity.
    await runner.cycle(0x1F8, 3)
    await runner.cycle(0x1C0, 3)
    tail, _ = await runner.cycle(0x00, 0)
    assert tail.outputs.can_allocate == (False, False, False)
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5, 6, 7, 8]
    _assert_settled(runner)


@pytest.mark.scenario("S-OVERLAP-ROOM")
async def test_s_overlap_room(env):
    """S-OVERLAP-ROOM: net update with spare pre-edge window room."""

    runner = ScenarioRunner(env)
    await runner.reset()
    await runner.cycle(0x3F, 3)
    await runner.cycle(0x38, 0)
    # Same edge: allocate 3,4,5 while releasing 6,7; pre-edge room is 3.
    overlap, plan = await runner.cycle(0xF8, 3)
    assert overlap.outputs.valid_slots == (3, 4, 5)
    assert plan.window_count_before == 3
    assert plan.space_before == 3
    assert plan.refill_slots == (6, 7)
    assert runner.model.window == (6, 7)
    assert runner.model.window_count == 2
    nxt, plan2 = await runner.cycle(0xC0, 0)
    assert nxt.outputs.can_allocate == (True, True, False)
    assert nxt.outputs.valid_slots == (6, 7)
    assert plan2.window_count_before == 2
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5]
    _assert_settled(runner)


@pytest.mark.scenario("S-OVERLAP-FULL")
async def test_s_overlap_full(env):
    """S-OVERLAP-FULL: refill eligibility uses pre-edge windowCount=6."""

    runner = ScenarioRunner(env)
    await runner.reset()
    overlap, plan = await runner.cycle(0x1FF, 3)
    assert overlap.outputs.valid_slots == (0, 1, 2)
    assert plan.window_count_before == 6
    assert plan.refill_slots == ()
    assert runner.model.window == (3, 4, 5)
    assert runner.model.window_count == 3
    # Next cycle sees pre-edge count 3, not a same-cycle freed 6 slots.
    after, plan2 = await runner.cycle(0x1F8, 0)
    assert after.outputs.valid_slots == (3, 4, 5)
    assert plan2.window_count_before == 3
    assert plan2.refill_slots == (6, 7, 8)
    assert runner.model.window == (3, 4, 5, 6, 7, 8)
    # Full window now holds [3..8]; drain in order.
    await runner.cycle(0x1F8, 3)
    await runner.cycle(0x1C0, 3)
    tail, _ = await runner.cycle(0x00, 0)
    assert tail.outputs.can_allocate == (False, False, False)
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5, 6, 7, 8]
    _assert_settled(runner)


@pytest.mark.scenario("S-OVERLAP-SUSTAIN")
async def test_s_overlap_sustain(env):
    """S-OVERLAP-SUSTAIN: sustained 3-slot allocation and refill per cycle."""

    runner = ScenarioRunner(env)
    await runner.reset()
    a_obs, a_plan = await runner.cycle(0x3F, 3)
    assert a_obs.outputs.valid_slots == (0, 1, 2)
    assert a_plan.refill_slots == ()
    assert runner.model.window == (3, 4, 5)
    b_obs, b_plan = await runner.cycle(0x1F8, 3)
    assert b_obs.outputs.valid_slots == (3, 4, 5)
    assert b_plan.window_count_before == 3
    assert b_plan.refill_slots == (6, 7, 8)
    assert runner.model.window == (6, 7, 8)
    after_b, plan3 = await runner.cycle(0x1C0, 0)
    assert after_b.outputs.valid_slots == (6, 7, 8)
    assert plan3.window_count_before == 3
    await runner.cycle(0x1C0, 3)
    tail, _ = await runner.cycle(0x00, 0)
    assert tail.outputs.can_allocate == (False, False, False)
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5, 6, 7, 8]
    _assert_settled(runner)


@pytest.mark.scenario("S-REFILL-SINGLE-LOW")
async def test_s_refill_single_low(env):
    """S-REFILL-SINGLE-LOW: releasing low slot 6 refills it next cycle."""

    runner = ScenarioRunner(env)
    await runner.reset()
    await _drain_to_empty(runner)
    before, plan = await runner.cycle(0x40, 0)
    assert before.outputs.can_allocate == (False, False, False)
    assert plan.refill_slots == (6,)
    assert runner.model.window == (6,)
    after, plan2 = await runner.cycle(0x40, 0)
    assert after.outputs.can_allocate == (True, False, False)
    assert after.outputs.valid_slots == (6,)
    assert plan2.window_count_before == 1
    settle, _ = await runner.cycle(0x40, 1)
    assert settle.outputs.valid_slots == (6,)
    tail, _ = await runner.cycle(0x00, 0)
    assert tail.outputs.can_allocate == (False, False, False)
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5, 6]
    _assert_settled(runner)


@pytest.mark.scenario("S-REFILL-MULTI-ASC")
async def test_s_refill_multi_asc(env):
    """S-REFILL-MULTI-ASC: ascending refill capped at 3 slots per cycle."""

    runner = ScenarioRunner(env)
    await runner.reset()
    await _drain_to_empty(runner)
    bitmap = _bits(6, 7, 20, 95)
    first, plan = await runner.cycle(bitmap, 0)
    assert first.outputs.can_allocate == (False, False, False)
    assert plan.refill_slots == (6, 7, 20)
    assert runner.model.window == (6, 7, 20)
    second, plan2 = await runner.cycle(bitmap, 0)
    assert second.outputs.valid_slots == (6, 7, 20)
    assert plan2.refill_slots == (95,)
    assert runner.model.window == (6, 7, 20, 95)
    third, plan3 = await runner.cycle(bitmap, 0)
    assert third.outputs.valid_slots == (6, 7, 20)
    assert plan3.refill_slots == ()
    await runner.cycle(bitmap, 3)
    high, _ = await runner.cycle(_bits(95), 0)
    assert high.outputs.can_allocate == (True, False, False)
    assert high.outputs.valid_slots == (95,)
    await runner.cycle(_bits(95), 1)
    tail, _ = await runner.cycle(0x00, 0)
    assert tail.outputs.can_allocate == (False, False, False)
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5, 6, 7, 20, 95]
    _assert_settled(runner)


@pytest.mark.scenario("S-REFILL-HIGH-BOUNDARY")
async def test_s_refill_high_boundary(env):
    """S-REFILL-HIGH-BOUNDARY: 7-bit identities 63,64,95 are not truncated."""

    runner = ScenarioRunner(env)
    await runner.reset()
    await _drain_to_empty(runner)
    bitmap = _bits(63, 64, 95)
    refill, plan = await runner.cycle(bitmap, 0)
    assert refill.outputs.can_allocate == (False, False, False)
    assert plan.refill_slots == (63, 64, 95)
    assert runner.model.window == (63, 64, 95)
    visible, plan2 = await runner.cycle(bitmap, 0)
    assert visible.outputs.can_allocate == (True, True, True)
    assert visible.outputs.valid_slots == (63, 64, 95)
    assert plan2.window_count_before == 3
    consumed, _ = await runner.cycle(bitmap, 3)
    assert consumed.outputs.valid_slots == (63, 64, 95)
    tail, _ = await runner.cycle(0x00, 0)
    assert tail.outputs.can_allocate == (False, False, False)
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5, 63, 64, 95]
    assert 31 not in runner.model.delivered_history
    _assert_settled(runner)


@pytest.mark.scenario("S-WRAP-EDGE-SLOTS")
async def test_s_wrap_edge_slots(env):
    """S-WRAP-EDGE-SLOTS: slot 0 and 95 refill in ascending order and reuse."""

    runner = ScenarioRunner(env)
    await runner.reset()
    await _drain_to_empty(runner)
    bitmap = _bits(0, 95)
    released, plan = await runner.cycle(bitmap, 0)
    assert released.outputs.can_allocate == (False, False, False)
    assert plan.refill_slots == (0, 95)
    assert runner.model.window == (0, 95)
    visible, _ = await runner.cycle(bitmap, 0)
    assert visible.outputs.can_allocate == (True, True, False)
    assert visible.outputs.valid_slots == (0, 95)
    realloc, _ = await runner.cycle(bitmap, 2)
    assert realloc.outputs.valid_slots == (0, 95)
    tail, _ = await runner.cycle(0x00, 0)
    assert tail.outputs.can_allocate == (False, False, False)
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5, 0, 95]
    assert runner.model.delivered_history.count(0) == 2
    assert runner.model.delivered_history.count(95) == 1
    _assert_settled(runner)


@pytest.mark.scenario("S-WRAP-RING-ROTATE")
async def test_s_wrap_ring_rotate(env):
    """S-WRAP-RING-ROTATE: window head rotates across all 6 ring positions."""

    runner = ScenarioRunner(env)
    await runner.reset()
    await runner.cycle(ALL_BITS, 0)
    heads = []
    for _ in range(8):
        bitmap = ALL_BITS & ~runner.model.allocated_mask
        obs, plan = await runner.cycle(bitmap, 1)
        heads.append(plan.head_index_before)
        assert obs.outputs.can_allocate[0] is True
        assert len(set(runner.model.window)) == runner.model.window_count
    assert set(heads) == {0, 1, 2, 3, 4, 5}
    assert 5 in heads and heads.count(0) >= 2
    assert runner.model.delivered_history == list(range(8))
    _assert_settled(runner)


@pytest.mark.scenario("S-WRAP-MULTI-ROUND")
async def test_s_wrap_multi_round(env):
    """S-WRAP-MULTI-ROUND: two full 96-slot allocate/release rounds."""

    runner = ScenarioRunner(env)
    await runner.reset()
    # Release high slots 6..95; full window suppresses refill for now.
    await runner.cycle(ALL_BITS, 0)
    round_sizes = []
    for round_index in range(2):
        start = len(runner.model.delivered_history)
        while len(runner.model.delivered_history) - start < 96:
            alloc = min(3, runner.model.window_count)
            assert alloc > 0
            bitmap = ALL_BITS & ~runner.model.allocated_mask
            await runner.cycle(bitmap, alloc)
        round_slots = runner.model.delivered_history[start:]
        assert len(round_slots) == 96
        assert sorted(round_slots) == list(range(96))
        assert runner.model.window_count == 0
        round_sizes.append(len(round_slots))
        if round_index == 0:
            # Release all 96 allocated slots for the next full round.
            released, plan = await runner.cycle(ALL_BITS, 0)
            assert released.outputs.can_allocate == (False, False, False)
            assert plan.refill_slots == (0, 1, 2)
            assert runner.model.allocated == frozenset()
    assert round_sizes == [96, 96]
    assert runner.model.completed_rounds == 2
    assert set(runner.model.allocated) == set(range(96))
    _assert_settled(runner)


@pytest.mark.scenario("S-OVERLAP-FULL")
async def test_s_overlap_full_preedge_staggered_release(env):
    """S-OVERLAP-FULL: staggered releases distinguish pre-edge windowCount refill.

    Static candidate S-TIMING-1 hypothesizes that refill eligibility uses the
    pre-edge windowCount rather than same-cycle allocateCount space.  Releasing
    high slot 10 on a full-window allocate edge, then lower slot 6 on the next
    edge, yields offers (6, 10) under the documented pre-edge rule but (10, 6)
    under a same-cycle-space algorithm.
    """

    runner = ScenarioRunner(env)
    await runner.reset()
    # Full window [0..5]: allocate 0..2 and release high slot 10 on the same edge.
    first, first_plan = await runner.cycle(_bits(0, 1, 2, 3, 4, 5, 10), 3)
    assert first.outputs.valid_slots == (0, 1, 2)
    assert first_plan.window_count_before == 6
    assert first_plan.space_before == 0
    assert first_plan.refill_slots == ()
    assert runner.model.window == (3, 4, 5)
    # Next edge releases lower slot 6 while high slot 10 stays free; count=3 room.
    second, second_plan = await runner.cycle(_bits(3, 4, 5, 6, 10), 0)
    assert second.outputs.valid_slots == (3, 4, 5)
    assert second_plan.window_count_before == 3
    assert second_plan.refill_slots == (6, 10)
    assert runner.model.window == (3, 4, 5, 6, 10)
    # Consume 3..5; tail order must remain 6 then 10.
    third, third_plan = await runner.cycle(_bits(3, 4, 5, 6, 10), 3)
    assert third.outputs.valid_slots == (3, 4, 5)
    assert third_plan.delivered_slots == (3, 4, 5)
    assert runner.model.window == (6, 10)
    # Directly observe the order: pre-edge rule yields (6, 10), not (10, 6).
    fourth, fourth_plan = await runner.cycle(_bits(6, 10), 0)
    assert fourth.outputs.can_allocate == (True, True, False)
    assert fourth.outputs.valid_slots == (6, 10)
    assert fourth_plan.window_count_before == 2
    await runner.cycle(_bits(6, 10), 2)
    tail, _ = await runner.cycle(0x00, 0)
    assert tail.outputs.can_allocate == (False, False, False)
    assert runner.model.delivered_history == [0, 1, 2, 3, 4, 5, 6, 10]
    _assert_settled(runner)


@pytest.mark.scenario("S-REFILL-MULTI-ASC")
async def test_s_refill_candidate_selection_boundaries(env):
    """C-REFILL: first/second candidate selection at slots 89 and 60.

    Exercises legal refill candidate sets where slot 89 is the only candidate
    (exercising the selected-slot decoder for a high-middle identity) and where
    slot 60 is admitted as the second candidate after one lower candidate.
    Expected window order, refill slots and delivered identities come only from
    the independent FreeListModel ledger.
    """

    runner = ScenarioRunner(env)
    await runner.reset()
    await _drain_to_empty(runner)

    # Only slot 89 is released with an empty window: it must be the first and
    # only selected refill candidate, then become visible on the next cycle.
    only_89 = _bits(89)
    first, first_plan = await runner.cycle(only_89, 0)
    assert first.outputs.can_allocate == (False, False, False)
    assert first_plan.refill_slots == (89,)
    assert runner.model.window == (89,)
    visible, visible_plan = await runner.cycle(only_89, 0)
    assert visible.outputs.can_allocate == (True, False, False)
    assert visible.outputs.valid_slots == (89,)
    assert visible_plan.window_count_before == 1
    await runner.cycle(only_89, 1)
    assert runner.model.window == ()

    # Candidates 10 and 60: slot 60 is admitted as the second candidate after
    # lower slot 10, preserving ascending order.
    candidates_10_60 = _bits(10, 60)
    refill, refill_plan = await runner.cycle(candidates_10_60, 0)
    assert refill.outputs.can_allocate == (False, False, False)
    assert refill_plan.refill_slots == (10, 60)
    assert runner.model.window == (10, 60)
    offers, offers_plan = await runner.cycle(candidates_10_60, 0)
    assert offers.outputs.can_allocate == (True, True, False)
    assert offers.outputs.valid_slots == (10, 60)
    assert offers_plan.window_count_before == 2
    await runner.cycle(candidates_10_60, 2)
    tail, _ = await runner.cycle(0x00, 0)
    assert tail.outputs.can_allocate == (False, False, False)
    assert runner.model.delivered_history == [
        0, 1, 2, 3, 4, 5, 89, 10, 60
    ]
    _assert_settled(runner)
