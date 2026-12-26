"""Constrained-random real-DUT scenario cases for BitMapFreeList.

Every random node builds legal inputs from the independent FreeListModel
ledger only (never from DUT outputs or internals), seeds the Python generator
from the same requested seed that conftest passes to the native DUT plusarg,
compares every accepted snapshot through the checker, and settles all
obligations with env.finish().  Oracles remain inferred because
BMF-CONTRACT is open; a PASS here is not hardware acceptance.
"""

import random

import pytest

from model import ALL_BITS, POOL_SIZE, WINDOW_SIZE, ScenarioRunner


def _bits(*slots: int) -> int:
    value = 0
    for slot in slots:
        value |= 1 << slot
    return value


def _legal_random_free_bitmap(rng: random.Random, model, mode: str) -> int:
    """Return a legal freeBitmap superset of the current reserved set.

    Reserved (cached) slots must stay 1 and allocated slots may be released
    (0->1) or held at 0.  Other slots may be released from 0->1 as held pool
    slots.  No illegal bit pattern is generated.
    """

    reserved = model.reserved_mask
    if mode == "dense":
        return ALL_BITS
    if mode == "sparse":
        free = reserved
        for slot in sorted(model.allocated):
            if rng.random() < 0.35:
                free |= 1 << slot
        for _ in range(rng.randint(0, 3)):
            free |= 1 << rng.randrange(POOL_SIZE)
        return free | reserved
    if mode == "half":
        free = 0
        for slot in range(POOL_SIZE):
            if rng.random() < 0.5:
                free |= 1 << slot
        return free | reserved
    if mode == "release_allocated":
        free = reserved | model.allocated_mask
        for _ in range(rng.randint(0, 8)):
            free |= 1 << rng.randrange(POOL_SIZE)
        return free | reserved
    if mode == "boundary":
        free = reserved | _bits(63, 64, 95)
        for slot in (0, 1, 62, 94):
            if rng.random() < 0.4:
                free |= 1 << slot
        return free | reserved
    raise AssertionError(f"unknown random mode {mode!r}")


async def _random_cycle(runner: ScenarioRunner, rng: random.Random):
    """Drive one legal random cycle chosen from the independent model state."""

    mode = rng.choice(("dense", "sparse", "half", "release_allocated", "boundary"))
    free = _legal_random_free_bitmap(rng, runner.model, mode)
    valid = runner.model.snapshot().valid_prefix_len
    count = rng.randint(0, valid) if valid else 0
    return await runner.cycle(free, count)


def _assert_settled(runner: ScenarioRunner, resets: int = 1) -> dict:
    status = runner.finish()
    expected = runner.cycles + 2 * resets
    assert status["requests_accepted"] == expected
    assert status["cycles_checked"] == expected
    assert status["snapshots_compared"] == expected
    return status


@pytest.mark.random
@pytest.mark.scenario("S-REFILL-SINGLE-LOW")
@pytest.mark.scenario("S-REFILL-MULTI-ASC")
@pytest.mark.scenario("S-REFILL-HIGH-BOUNDARY")
@pytest.mark.scenario("S-REFILL-DEDUP-RESERVED")
@pytest.mark.scenario("S-REFILL-FULL-SUPPRESS")
@pytest.mark.scenario("S-REFILL-NEXT-CYCLE")
@pytest.mark.scenario("S-OVERLAP-ROOM")
@pytest.mark.scenario("S-OVERLAP-FULL")
@pytest.mark.scenario("S-OVERLAP-SUSTAIN")
async def test_random_mixed_legal_cycles(env, requested_seed, request):
    """Constrained-random legal multi-cycle sequence over refill and overlap.

    Releases varying legal bitmaps and allocates random legal prefix counts so
    the independent model exercises single/multi/high-boundary refill, reserved
    deduplication, full-window suppression, next-cycle visibility, and
    same-edge allocation/release overlap under varied histories.
    """

    assert ("toffee_ut_seed", requested_seed) in request.node.user_properties
    rng = random.Random(requested_seed)
    runner = ScenarioRunner(env)
    await runner.reset()

    alloc_counts: set[int] = set()
    window_counts: set[int] = set()
    ring_heads: set[int] = set()
    refill_high_slots: set[int] = set()
    overlap_room = False
    overlap_full = False
    overlap_sustain = False
    refill_single = False
    refill_multi = False
    refill_suppressed = False
    refill_next_cycle = False
    dedup_reserved = False
    ring_wrap = False

    for _ in range(180):
        if rng.random() < 0.15:
            # Drain toward an empty window without releasing new candidates.
            free = runner.model.reserved_mask
            count = min(3, runner.model.window_count)
        else:
            mode = rng.choice(("dense", "sparse", "half", "release_allocated", "boundary"))
            free = _legal_random_free_bitmap(rng, runner.model, mode)
            valid = runner.model.snapshot().valid_prefix_len
            count = rng.randint(0, valid) if valid else 0
        obs, plan = await runner.cycle(free, count)

        # Every newly admitted slot is visible only after this edge, never in
        # the same-edge candidate snapshot.
        assert set(plan.refill_slots).isdisjoint(obs.outputs.valid_slots)
        assert set(plan.refill_slots) <= set(runner.model.window)

        alloc_counts.add(count)
        window_counts.add(plan.window_count_before)
        if count > 0:
            ring_heads.add(plan.head_index_before)
            if plan.head_index_before + count >= WINDOW_SIZE:
                ring_wrap = True
        refill = len(plan.refill_slots)
        refill_high_slots.update(slot for slot in plan.refill_slots if slot >= 63)
        if (
            plan.space_before > 0
            and count > 0
            and plan.newly_released_count > 0
            and refill > 0
        ):
            overlap_room = True
        if (
            plan.window_count_before == WINDOW_SIZE
            and count > 0
            and plan.newly_released_count > 0
            and refill == 0
        ):
            overlap_full = True
        if plan.window_count_before == 3 and count == 3 and refill == 3:
            overlap_sustain = True
        if refill == 1:
            refill_single = True
        if refill >= 2:
            refill_multi = True
        if (
            plan.window_count_before == WINDOW_SIZE
            and plan.candidate_count > 0
            and refill == 0
        ):
            refill_suppressed = True
        if plan.newly_released_count > 0 and refill > 0:
            refill_next_cycle = True
        if plan.reserved_mask and set(plan.refill_slots).isdisjoint(
            slot
            for slot in range(POOL_SIZE)
            if (plan.reserved_mask >> slot) & 1
        ):
            dedup_reserved = True

    assert alloc_counts == {0, 1, 2, 3}
    assert {0, 1, 2, 3, WINDOW_SIZE} <= window_counts
    assert ring_heads == set(range(WINDOW_SIZE))
    assert ring_wrap
    assert overlap_room and overlap_full and overlap_sustain
    assert refill_single and refill_multi and refill_suppressed
    assert refill_next_cycle and dedup_reserved
    assert {63, 64, 95} <= refill_high_slots
    _assert_settled(runner)


@pytest.mark.random
@pytest.mark.scenario("S-WRAP-MULTI-ROUND")
@pytest.mark.scenario("S-WRAP-RING-ROTATE")
@pytest.mark.scenario("S-WRAP-EDGE-SLOTS")
async def test_random_wrap_multiround(env, requested_seed, request):
    """Constrained-random two-round full-pool wrap with randomized release.

    Allocate counts are drawn per cycle from the legal prefix, and the 96
    allocated slots between rounds are released in randomized batches.  The
    independent ledger must still settle every 0..95 identity exactly once per
    round, rotate the ring head across all six positions, and reuse edge slots.
    """

    assert ("toffee_ut_seed", requested_seed) in request.node.user_properties
    rng = random.Random(requested_seed ^ 0x5A5A)
    runner = ScenarioRunner(env)
    await runner.reset()
    await runner.cycle(ALL_BITS, 0)

    heads: set[int] = set()
    total_cycles = 1
    for round_index in range(2):
        start = len(runner.model.delivered_history)
        while len(runner.model.delivered_history) - start < POOL_SIZE:
            model = runner.model
            assert model.window_count > 0
            count = rng.randint(1, min(3, model.window_count))
            bitmap = ALL_BITS & ~model.allocated_mask
            _, plan = await runner.cycle(bitmap, count)
            if count > 0:
                heads.add(plan.head_index_before)
            total_cycles += 1
            assert total_cycles <= 500
        round_slots = runner.model.delivered_history[start:]
        assert len(round_slots) == POOL_SIZE
        assert sorted(round_slots) == list(range(POOL_SIZE))
        assert {0, 63, 64, 95} <= set(round_slots)
        assert runner.model.completed_rounds == round_index + 1
        assert runner.model.window_count == 0
        if round_index == 0:
            remaining = set(runner.model.allocated)
            released = 0
            while remaining:
                take = rng.randint(1, min(8, len(remaining)))
                chosen = rng.sample(sorted(remaining), take)
                remaining -= set(chosen)
                released |= _bits(*chosen)
                free = runner.model.reserved_mask | released
                await runner.cycle(free, 0)
                total_cycles += 1
                assert total_cycles <= 500
            assert runner.model.allocated == frozenset()
            assert runner.model.window_count == WINDOW_SIZE
            assert len(set(runner.model.window)) == WINDOW_SIZE

    assert runner.model.completed_rounds == 2
    assert heads == set(range(WINDOW_SIZE))
    _assert_settled(runner)


@pytest.mark.random
@pytest.mark.scenario("S-RESET-MIDOP")
async def test_random_reset_midop(env, requested_seed, request):
    """Constrained-random mid-operation reset after varied legal histories."""

    assert ("toffee_ut_seed", requested_seed) in request.node.user_properties
    rng = random.Random(requested_seed ^ 0x1D0F)
    runner = ScenarioRunner(env)
    await runner.reset()
    resets = 1
    noninitial_histories = 0

    for _ in range(4):
        # Guarantee an active non-initial state before the random tail.
        await runner.cycle(0x3F, rng.randint(1, 3))
        for _ in range(rng.randint(3, 10)):
            await _random_cycle(runner, rng)
        if runner.model.window_count > 0:
            count = rng.randint(1, min(3, runner.model.window_count))
            bitmap = ALL_BITS & ~runner.model.allocated_mask
            await runner.cycle(bitmap, count)
        if runner.model.window != (0, 1, 2, 3, 4, 5) or runner.model.allocated:
            noninitial_histories += 1

        _, release_obs = await runner.reset()
        resets += 1
        assert release_obs.outputs.can_allocate == (True, True, True)
        assert release_obs.outputs.valid_slots == (0, 1, 2)
        assert runner.model.window == (0, 1, 2, 3, 4, 5)
        assert runner.model.allocated == frozenset()
        assert runner.model.reserved == frozenset({0, 1, 2, 3, 4, 5})

        confirm, _ = await runner.cycle(0x3F, 1)
        assert confirm.outputs.valid_slots == (0, 1, 2)
        after, _ = await runner.cycle(0x3E, 0)
        assert after.outputs.valid_slots == (1, 2, 3)

    assert noninitial_histories == 4
    _assert_settled(runner, resets=resets)
