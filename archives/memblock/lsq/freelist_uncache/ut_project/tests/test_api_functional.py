"""Basic transaction-API functional tests for BitMapFreeList_3 on the real DUT.

Every test drives the DUT only through the transaction API (`env.reset`,
`env.allocate`, `env.release`, `env.idle`, `env.step`, `env.finish`).
Each beat is compared by the independent window/ownership ledger in
`checker.py` against real monitor snapshots; tests add explicit assertions
on the documented initial window, bounded prefix, deterministic single-slot
returns and set-conservation where FL-ORDER does not fix an order.
"""

from __future__ import annotations

import pytest


def _prefix_len(can_allocate: int) -> int:
    count = 0
    for rank in range(3):
        if (can_allocate >> rank) & 1:
            count += 1
        else:
            break
    return count


def _check_consumed(slots):
    assert slots, "expected at least one consumed slot"
    assert len(set(slots)) == len(slots), f"duplicate consumed slots: {slots}"
    assert all(0 <= slot < 16 for slot in slots), f"slot outside 0..15: {slots}"


async def _allocate_until_full(env, current_can: int):
    allocated = []
    while len(env.held_slots) < 16:
        prefix = _prefix_len(current_can)
        assert prefix >= 1, f"empty prefix with held={env.held_slots}"
        count = min(prefix, 16 - len(env.held_slots))
        result = await env.allocate(count)
        _check_consumed(result.consumed_slots)
        allocated.extend(result.consumed_slots)
        current_can = result.response_after_edge["can_allocate"]
    return allocated, current_can


async def _allocate_until_released_returned(env, current_can: int, limit: int = 48):
    for _ in range(limit):
        if not env.outstanding["pending_releases"]:
            break
        prefix = _prefix_len(current_can)
        if prefix == 0:
            break
        count = min(prefix, 16 - len(env.held_slots))
        if count <= 0:
            break
        result = await env.allocate(count)
        _check_consumed(result.consumed_slots)
        current_can = result.response_after_edge["can_allocate"]
    assert not env.outstanding["pending_releases"], env.outstanding
    return current_can


@pytest.mark.api
@pytest.mark.scenario("S-RESET-INIT")
async def test_reset_init_clears_old_ownership(env):
    await env.reset()
    for _ in range(3):
        await env.allocate(3)
    pre_held = set(env.held_slots)
    assert len(pre_held) == 9
    assert any(slot >= 6 for slot in pre_held)

    released = await env.reset()
    assert released.output_view() == {"can_allocate": 7, "valid_offers": [0, 1, 2]}
    assert env.outstanding["held"] == ()
    assert env.outstanding["pending_releases"] == ()

    idle = await env.idle()
    assert idle.response_before_edge == {"can_allocate": 7, "valid_offers": [0, 1, 2]}
    assert idle.response_after_edge == idle.response_before_edge

    alloc = await env.allocate(1)
    assert alloc.response_before_edge == {"can_allocate": 7, "valid_offers": [0, 1, 2]}
    assert alloc.consumed_slots == (0,)
    assert alloc.response_after_edge == {"can_allocate": 7, "valid_offers": [1, 2, 3]}

    current_can = alloc.response_after_edge["can_allocate"]
    seen = list(alloc.consumed_slots)
    rest, current_can = await _allocate_until_full(env, current_can)
    seen.extend(rest)
    assert sorted(seen) == list(range(16))
    assert len(set(seen)) == 16

    summary = await env.finish()
    assert summary["beats_checked"] == summary["edges_sent"]


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-SINGLE")
async def test_alloc_single_head_slot_and_advance(env):
    await env.reset()
    first = await env.allocate(1)
    assert first.sampled_input == {
        "reset": 0,
        "free_bitmap": 0xFFFF,
        "allocate_count": 1,
    }
    assert first.response_before_edge == {"can_allocate": 7, "valid_offers": [0, 1, 2]}
    assert first.consumed_slots == (0,)
    assert first.response_after_edge == {"can_allocate": 7, "valid_offers": [1, 2, 3]}
    assert env.held_slots == (0,)

    second = await env.allocate(1)
    assert second.response_before_edge == {"can_allocate": 7, "valid_offers": [1, 2, 3]}
    assert second.consumed_slots == (1,)
    assert 0 not in second.response_before_edge["valid_offers"]
    assert second.response_after_edge == {"can_allocate": 7, "valid_offers": [2, 3, 4]}
    assert env.held_slots == (0, 1)

    summary = await env.finish()
    assert summary["beats_checked"] == summary["edges_sent"]


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-BATCH")
@pytest.mark.parametrize("count", [2, 3])
async def test_alloc_batch_head_slots_and_advance(env, count):
    await env.reset()
    result = await env.allocate(count)
    assert result.sampled_input["allocate_count"] == count
    assert result.response_before_edge == {"can_allocate": 7, "valid_offers": [0, 1, 2]}
    assert result.consumed_slots == tuple(range(count))
    assert len(set(result.consumed_slots)) == count
    remaining = list(range(count, 6))
    assert result.response_after_edge["can_allocate"] == 7
    assert result.response_after_edge["valid_offers"] == remaining[:3]
    assert env.held_slots == tuple(range(count))

    follow = await env.allocate(1)
    assert follow.consumed_slots == (count,)
    assert set(follow.consumed_slots).isdisjoint(result.consumed_slots)
    assert follow.response_before_edge == result.response_after_edge
    assert follow.response_after_edge["can_allocate"] == 7
    if count == 2:
        assert follow.response_after_edge == {
            "can_allocate": 7,
            "valid_offers": [3, 4, 5],
        }
    else:
        assert follow.response_after_edge["valid_offers"][:2] == [4, 5]
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-IDLE-HOLD")
async def test_idle_hold_full_window(env):
    await env.reset()
    for _ in range(3):
        result = await env.idle()
        assert result.response_before_edge == {"can_allocate": 7, "valid_offers": [0, 1, 2]}
        assert result.response_after_edge == result.response_before_edge
        assert result.effect is not None and result.effect.refill_count == 0
        assert result.effect.capacity == 0
    alloc = await env.allocate(1)
    assert alloc.consumed_slots == (0,)
    assert alloc.response_after_edge == {"can_allocate": 7, "valid_offers": [1, 2, 3]}
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-IDLE-HOLD")
async def test_idle_hold_partial_no_refill(env):
    await env.reset()
    current_can = 7
    for _ in range(4):
        result = await env.allocate(3)
        _check_consumed(result.consumed_slots)
        current_can = result.response_after_edge["can_allocate"]
    fill = await env.idle()
    current_can = fill.response_after_edge["can_allocate"]
    held_before = env.held_slots
    assert len(held_before) == 12

    last_idle = fill
    for _ in range(3):
        result = await env.idle()
        assert result.effect is not None
        assert result.effect.refill_count == 0
        assert result.effect.candidate_count == 0
        assert result.effect.pre_window_count == 4
        assert result.response_before_edge["can_allocate"] == current_can
        assert result.response_after_edge == result.response_before_edge
        assert env.held_slots == held_before
        last_idle = result

    alloc = await env.allocate(1)
    assert len(alloc.consumed_slots) == 1
    assert alloc.response_before_edge == last_idle.response_after_edge
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-IDLE-HOLD")
async def test_idle_hold_exhausted(env):
    reset = await env.reset()
    allocated, current_can = await _allocate_until_full(env, reset.can_allocate)
    assert sorted(allocated) == list(range(16))
    assert len(env.held_slots) == 16
    assert env.last_result.response_after_edge == {
        "can_allocate": 0,
        "valid_offers": [],
    }
    held_before = env.held_slots
    for _ in range(3):
        result = await env.idle()
        assert result.response_before_edge == {"can_allocate": 0, "valid_offers": []}
        assert result.response_after_edge == result.response_before_edge
        assert result.effect is not None and result.effect.refill_count == 0
        assert result.effect.pre_window_count == 0
        assert env.held_slots == held_before

    release = await env.release([5])
    assert release.response_before_edge == {"can_allocate": 0, "valid_offers": []}
    assert release.response_after_edge == {"can_allocate": 1, "valid_offers": [5]}
    alloc = await env.allocate(1)
    assert alloc.consumed_slots == (5,)
    await env.finish(require_released_returned=True)


@pytest.mark.api
@pytest.mark.scenario("S-CAP-DRAIN")
async def test_cap_drain_prefix_boundaries(env):
    await env.reset()
    consumed_all = []
    post_can = []
    for _ in range(16):
        result = await env.allocate(1)
        _check_consumed(result.consumed_slots)
        assert len(result.consumed_slots) == 1
        consumed_all.extend(result.consumed_slots)
        can = result.response_after_edge["can_allocate"]
        post_can.append(can)
        offers = result.response_after_edge["valid_offers"]
        if can == 3:
            assert len(offers) == 2
        elif can == 1:
            assert len(offers) == 1
        elif can == 0:
            assert offers == []

    assert sorted(consumed_all) == list(range(16))
    assert len(set(consumed_all)) == 16
    assert env.held_slots == tuple(range(16))
    assert env.last_result.response_after_edge == {
        "can_allocate": 0,
        "valid_offers": [],
    }
    assert post_can[-3:] == [3, 1, 0]
    assert {7, 3, 1, 0} <= set(post_can)
    summary = await env.finish()
    assert summary["beats_checked"] == summary["edges_sent"]


@pytest.mark.api
@pytest.mark.scenario("S-CAP-RECOVER")
async def test_cap_recover_after_exhausted(env):
    reset = await env.reset()
    allocated, _ = await _allocate_until_full(env, reset.can_allocate)
    assert sorted(allocated) == list(range(16))

    idle = await env.idle()
    assert idle.response_after_edge == {"can_allocate": 0, "valid_offers": []}

    r1 = await env.release([5])
    assert r1.response_before_edge == {"can_allocate": 0, "valid_offers": []}
    assert r1.released_slots == (5,)
    assert r1.response_after_edge == {"can_allocate": 1, "valid_offers": [5]}
    a1 = await env.allocate(1)
    assert a1.response_before_edge == {"can_allocate": 1, "valid_offers": [5]}
    assert a1.consumed_slots == (5,)
    assert a1.response_after_edge == {"can_allocate": 0, "valid_offers": []}

    r2 = await env.release([6])
    assert r2.response_after_edge == {"can_allocate": 1, "valid_offers": [6]}
    r3 = await env.release([7])
    assert r3.response_before_edge == {"can_allocate": 1, "valid_offers": [6]}
    assert r3.response_after_edge == {"can_allocate": 3, "valid_offers": [6, 7]}
    a2 = await env.allocate(2)
    assert a2.response_before_edge == {"can_allocate": 3, "valid_offers": [6, 7]}
    assert a2.consumed_slots == (6, 7)
    assert a2.response_after_edge == {"can_allocate": 0, "valid_offers": []}

    summary = await env.finish(require_released_returned=True)
    for slot in (5, 6, 7):
        assert summary["conservation"]["returned_counts"][slot] == 1


@pytest.mark.api
@pytest.mark.scenario("S-RETURN-ONE")
async def test_return_one_next_beat_visible(env):
    reset = await env.reset()
    allocated, _ = await _allocate_until_full(env, reset.can_allocate)
    assert sorted(allocated) == list(range(16))
    await env.idle()
    release = await env.release([9])
    assert release.released_slots == (9,)
    assert release.response_before_edge == {"can_allocate": 0, "valid_offers": []}
    assert release.response_after_edge == {"can_allocate": 1, "valid_offers": [9]}
    assert env.outstanding["pending_releases"] == (9,)
    follow = await env.allocate(1)
    assert follow.response_before_edge == {"can_allocate": 1, "valid_offers": [9]}
    assert follow.consumed_slots == (9,)
    assert follow.response_after_edge == {"can_allocate": 0, "valid_offers": []}
    assert env.outstanding["pending_releases"] == ()
    summary = await env.finish(require_released_returned=True)
    assert summary["conservation"]["returned_counts"][9] == 1


@pytest.mark.api
@pytest.mark.scenario("S-RETURN-ONE")
async def test_return_one_window_full_waits_for_space(env):
    await env.reset()
    first = await env.allocate(1)
    assert first.consumed_slots == (0,)
    idle = await env.idle()
    assert idle.effect is not None and idle.effect.refill_count == 1
    assert idle.response_after_edge["can_allocate"] == 7
    release = await env.release([0])
    assert release.released_slots == (0,)
    assert release.effect is not None
    assert release.effect.capacity == 0
    assert release.effect.refill_count == 0
    assert 0 not in release.response_before_edge["valid_offers"]
    assert 0 not in release.response_after_edge["valid_offers"]
    assert env.outstanding["pending_releases"] == (0,)
    nxt = await env.allocate(1)
    assert nxt.effect is not None and nxt.effect.refill_count == 0
    assert 0 not in nxt.consumed_slots
    assert 0 not in nxt.response_after_edge["valid_offers"]
    current_can = await _allocate_until_released_returned(
        env, nxt.response_after_edge["can_allocate"]
    )
    assert current_can is not None
    summary = await env.finish(require_released_returned=True)
    assert summary["conservation"]["returned_counts"][0] == 1


@pytest.mark.api
@pytest.mark.scenario("S-CONGEST-MULTI")
async def test_congest_multi_release_backlog_set_conservation(env):
    await env.reset()
    for _ in range(3):
        result = await env.allocate(3)
        _check_consumed(result.consumed_slots)
    held_before = set(env.held_slots)
    assert len(held_before) == 9
    released = [0, 1, 2, 3, 4]
    release = await env.release(released)
    assert release.released_slots == tuple(released)
    assert release.effect is not None
    assert release.effect.candidate_count == 9
    assert release.effect.refill_count == 3
    assert release.effect.capacity == 3
    assert release.effect.candidate_count > release.effect.refill_count
    assert set(release.response_before_edge["valid_offers"]).isdisjoint(released)
    assert env.outstanding["pending_releases"] == tuple(released)

    await _allocate_until_released_returned(
        env, release.response_after_edge["can_allocate"]
    )
    assert set(env.held_slots) >= set(released)
    summary = await env.finish(require_released_returned=True)
    for slot in released:
        assert summary["conservation"]["returned_counts"][slot] == 1
        assert summary["conservation"]["allocation_counts"][slot] == 2


@pytest.mark.api
@pytest.mark.scenario("S-OVERLAP-ALLOC-FREE")
@pytest.mark.parametrize("allocate_count", [1, 2, 3])
async def test_overlap_alloc_and_release_same_beat(env, allocate_count):
    await env.reset()
    await env.allocate(3)
    second = await env.allocate(3)
    _check_consumed(second.consumed_slots)
    held_before = set(env.held_slots)
    released = [0, 1, 2]
    overlap = await env.release(released, allocate_count=allocate_count)
    assert overlap.released_slots == tuple(released)
    assert overlap.effect is not None
    assert overlap.effect.capacity == 3
    assert overlap.effect.refill_count == 3
    assert overlap.effect.pre_window_count == 3
    assert overlap.effect.post_window_count == 6 - allocate_count
    assert overlap.response_before_edge["can_allocate"] == 7
    assert len(overlap.consumed_slots) == allocate_count
    assert set(overlap.consumed_slots).isdisjoint(released)
    assert set(overlap.consumed_slots).isdisjoint(held_before)
    assert overlap.response_after_edge["can_allocate"] == 7
    expected_held = tuple(
        sorted((held_before - set(released)) | set(overlap.consumed_slots))
    )
    assert env.held_slots == expected_held

    await _allocate_until_released_returned(
        env, overlap.response_after_edge["can_allocate"]
    )
    summary = await env.finish(require_released_returned=True)
    for slot in released:
        assert summary["conservation"]["returned_counts"][slot] == 1


@pytest.mark.api
@pytest.mark.scenario("S-OVERLAP-ALLOC-FREE")
async def test_overlap_alloc_does_not_expand_refill_capacity(env):
    await env.reset()
    first = await env.allocate(1)
    assert first.consumed_slots == (0,)
    idle = await env.idle()
    assert idle.response_after_edge["can_allocate"] == 7
    overlap = await env.release([0], allocate_count=1)
    assert overlap.released_slots == (0,)
    assert overlap.effect is not None
    assert overlap.effect.pre_window_count == 6
    assert overlap.effect.capacity == 0
    assert overlap.effect.refill_count == 0
    assert overlap.consumed_slots == (1,)
    assert overlap.response_before_edge == {"can_allocate": 7, "valid_offers": [1, 2, 3]}
    assert overlap.response_after_edge == {"can_allocate": 7, "valid_offers": [2, 3, 4]}
    assert env.outstanding["pending_releases"] == (0,)
    await _allocate_until_released_returned(
        env, overlap.response_after_edge["can_allocate"]
    )
    summary = await env.finish(require_released_returned=True)
    assert summary["conservation"]["returned_counts"][0] == 1


@pytest.mark.api
@pytest.mark.scenario("S-OVERLAP-RESERVED-GUARD")
async def test_overlap_reserved_guard_prevents_same_beat_reclaim(env):
    await env.reset()
    first = await env.allocate(1)
    assert first.consumed_slots == (0,)
    second = await env.allocate(1)
    assert second.consumed_slots == (1,)
    assert second.response_after_edge == {"can_allocate": 7, "valid_offers": [2, 3, 4]}

    overlap = await env.release([0], allocate_count=2)
    assert overlap.released_slots == (0,)
    assert overlap.consumed_slots == (2, 3)
    assert overlap.effect is not None
    assert overlap.effect.refill_count == 1
    assert overlap.response_before_edge["can_allocate"] == 7
    assert overlap.response_before_edge["valid_offers"] == [2, 3, 4]
    for slot in overlap.consumed_slots:
        assert (overlap.sampled_input["free_bitmap"] >> slot) & 1 == 1
    assert set(overlap.consumed_slots).isdisjoint(
        overlap.response_after_edge["valid_offers"]
    )
    assert overlap.response_after_edge["can_allocate"] == 7
    assert overlap.response_after_edge["valid_offers"][:2] == [4, 5]
    assert env.held_slots == (1, 2, 3)
    assert env.outstanding["pending_releases"] == (0,)

    await _allocate_until_released_returned(
        env, overlap.response_after_edge["can_allocate"]
    )
    summary = await env.finish(require_released_returned=True)
    assert summary["conservation"]["returned_counts"][0] == 1


@pytest.mark.api
@pytest.mark.scenario("S-WRAP-WINDOW")
async def test_wrap_window_multiple_rounds(env):
    reset = await env.reset()
    current_can = reset.can_allocate
    consumed_counts = []
    all_consumed = []
    total_consumed = 0
    for _round in range(3):
        for want in (3, 2, 3, 1):
            prefix = _prefix_len(current_can)
            if prefix == 0:
                break
            count = min(want, prefix, 16 - len(env.held_slots))
            if count <= 0:
                break
            result = await env.allocate(count)
            _check_consumed(result.consumed_slots)
            consumed_counts.append(count)
            all_consumed.extend(result.consumed_slots)
            total_consumed += len(result.consumed_slots)
            current_can = result.response_after_edge["can_allocate"]
        if len(env.held_slots) >= 4:
            idle = await env.idle()
            current_can = idle.response_after_edge["can_allocate"]
            release_slots = sorted(env.held_slots)[:4]
            release = await env.release(release_slots)
            assert release.released_slots == tuple(release_slots)
            current_can = release.response_after_edge["can_allocate"]
            await _allocate_until_released_returned(env, current_can)

    assert {2, 3} <= set(consumed_counts)
    assert all(0 <= slot < 16 for slot in all_consumed)
    assert len(set(all_consumed)) >= 8
    summary = await env.finish(require_released_returned=True)
    total_allocations = sum(summary["conservation"]["allocation_counts"].values())
    assert total_allocations >= 24


@pytest.mark.api
@pytest.mark.scenario("S-WRAP-POOL")
async def test_wrap_pool_two_full_rounds(env):
    reset = await env.reset()
    current_can = reset.can_allocate
    for round_index in range(2):
        allocated, current_can = await _allocate_until_full(env, current_can)
        assert sorted(allocated) == list(range(16)), (round_index, allocated)
        assert len(set(allocated)) == 16
        assert env.held_slots == tuple(range(16))
        idle = await env.idle()
        assert idle.response_after_edge == {
            "can_allocate": 0,
            "valid_offers": [],
        }
        release = await env.release(list(range(16)))
        assert release.released_slots == tuple(range(16))
        assert release.effect is not None
        assert release.effect.refill_count == 3
        current_can = release.response_after_edge["can_allocate"]
        if round_index == 1:
            allocated, current_can = await _allocate_until_full(env, current_can)
            assert sorted(allocated) == list(range(16))
    await env.finish(require_released_returned=True)


@pytest.mark.api
@pytest.mark.scenario("S-PREFETCH-VISIBLE")
async def test_prefetch_initial_full_and_bandwidth_consumption(env):
    reset = await env.reset()
    assert reset.output_view() == {"can_allocate": 7, "valid_offers": [0, 1, 2]}
    first = await env.allocate(3)
    assert first.response_before_edge == {"can_allocate": 7, "valid_offers": [0, 1, 2]}
    assert first.consumed_slots == (0, 1, 2)
    assert first.response_after_edge == {"can_allocate": 7, "valid_offers": [3, 4, 5]}
    second = await env.allocate(3)
    assert second.response_before_edge == {"can_allocate": 7, "valid_offers": [3, 4, 5]}
    assert second.consumed_slots == (3, 4, 5)
    assert set(second.consumed_slots).isdisjoint(first.consumed_slots)
    assert second.response_after_edge["can_allocate"] == 7

    reset2 = await env.reset()
    assert reset2.output_view() == {"can_allocate": 7, "valid_offers": [0, 1, 2]}
    partial = await env.allocate(2)
    assert partial.consumed_slots == (0, 1)
    assert partial.response_after_edge == {"can_allocate": 7, "valid_offers": [2, 3, 4]}
    full = await env.allocate(3)
    assert full.response_before_edge == {"can_allocate": 7, "valid_offers": [2, 3, 4]}
    assert full.consumed_slots == (2, 3, 4)
    assert full.response_after_edge["can_allocate"] == 7
    assert full.response_after_edge["valid_offers"][0] == 5
    assert len(full.response_after_edge["valid_offers"]) == 3
    await env.finish()


@pytest.mark.api
@pytest.mark.scenario("S-PREFETCH-VISIBLE")
async def test_prefetch_empty_recovery_and_rank0_dontcare(env):
    reset = await env.reset()
    allocated, _ = await _allocate_until_full(env, reset.can_allocate)
    assert sorted(allocated) == list(range(16))
    assert env.last_result.response_after_edge == {
        "can_allocate": 0,
        "valid_offers": [],
    }
    idle = await env.idle()
    assert idle.response_after_edge == {"can_allocate": 0, "valid_offers": []}
    release = await env.release([7])
    assert release.released_slots == (7,)
    assert release.response_before_edge == {"can_allocate": 0, "valid_offers": []}
    assert release.response_after_edge == {"can_allocate": 1, "valid_offers": [7]}
    assert len(release.response_after_edge["valid_offers"]) == 1
    follow = await env.allocate(1)
    assert follow.response_before_edge == {"can_allocate": 1, "valid_offers": [7]}
    assert follow.consumed_slots == (7,)
    assert follow.response_after_edge == {"can_allocate": 0, "valid_offers": []}
    summary = await env.finish(require_released_returned=True)
    assert summary["conservation"]["returned_counts"][7] == 1


@pytest.mark.api
@pytest.mark.scenario("S-PREFETCH-VISIBLE")
async def test_prefetch_release_waits_for_space(env):
    await env.reset()
    first = await env.allocate(1)
    assert first.consumed_slots == (0,)
    idle = await env.idle()
    assert idle.response_after_edge["can_allocate"] == 7
    release = await env.release([0])
    assert release.released_slots == (0,)
    assert release.effect is not None and release.effect.refill_count == 0
    assert release.response_before_edge == {"can_allocate": 7, "valid_offers": [1, 2, 3]}
    assert release.response_after_edge == {"can_allocate": 7, "valid_offers": [1, 2, 3]}
    assert 0 not in release.response_after_edge["valid_offers"]
    nxt = await env.allocate(1)
    assert nxt.consumed_slots == (1,)
    assert nxt.effect is not None and nxt.effect.refill_count == 0
    assert nxt.response_after_edge == {"can_allocate": 7, "valid_offers": [2, 3, 4]}
    assert 0 not in nxt.response_after_edge["valid_offers"]
    await _allocate_until_released_returned(
        env, nxt.response_after_edge["can_allocate"]
    )
    summary = await env.finish(require_released_returned=True)
    assert summary["conservation"]["returned_counts"][0] == 1


@pytest.mark.api
@pytest.mark.scenario("S-IDLE-HOLD")
async def test_idle_hold_single_and_two_slot_window(env):
    reset = await env.reset()
    allocated, _ = await _allocate_until_full(env, reset.can_allocate)
    assert sorted(allocated) == list(range(16))
    assert len(env.held_slots) == 16

    release_one = await env.release([5])
    assert release_one.response_after_edge == {"can_allocate": 1, "valid_offers": [5]}
    idle_one = await env.idle()
    assert idle_one.response_before_edge == {"can_allocate": 1, "valid_offers": [5]}
    assert idle_one.response_after_edge == idle_one.response_before_edge
    assert idle_one.effect is not None
    assert idle_one.effect.pre_window_count == 1
    assert idle_one.effect.refill_count == 0
    consume_one = await env.allocate(1)
    assert consume_one.consumed_slots == (5,)
    assert len(env.held_slots) == 16

    release_two = await env.release([6, 7])
    assert release_two.response_after_edge["can_allocate"] == 3
    assert set(release_two.response_after_edge["valid_offers"]) == {6, 7}
    idle_two = await env.idle()
    assert idle_two.response_before_edge["can_allocate"] == 3
    assert set(idle_two.response_before_edge["valid_offers"]) == {6, 7}
    assert idle_two.response_after_edge == idle_two.response_before_edge
    assert idle_two.effect is not None
    assert idle_two.effect.pre_window_count == 2
    assert idle_two.effect.refill_count == 0
    assert idle_two.sampled_input["allocate_count"] == 0
    consume_two = await env.allocate(2)
    assert set(consume_two.consumed_slots) == {6, 7}
    summary = await env.finish(require_released_returned=True)
    for slot in (5, 6, 7):
        assert summary["conservation"]["returned_counts"][slot] == 1


@pytest.mark.api
@pytest.mark.scenario("S-CONGEST-MULTI")
async def test_congest_multi_release_window_space_backlog(env):
    await env.reset()
    for _ in range(4):
        result = await env.allocate(1)
        _check_consumed(result.consumed_slots)
    held_before = set(env.held_slots)
    assert len(held_before) == 4
    idle = await env.idle()
    assert idle.effect is not None
    assert idle.effect.pre_window_count == 5
    assert idle.effect.refill_count == 1
    assert idle.response_after_edge["can_allocate"] == 7
    released = sorted(held_before)
    release = await env.release(released)
    assert release.released_slots == tuple(released)
    assert release.effect is not None
    assert release.effect.pre_window_count == 6
    assert release.effect.capacity == 0
    assert release.effect.candidate_count > release.effect.refill_count
    assert release.effect.refill_count == 0
    assert release.effect.refill_count < len(released)
    assert set(release.response_before_edge["valid_offers"]).isdisjoint(released)
    assert env.outstanding["pending_releases"] == tuple(released)

    await _allocate_until_released_returned(
        env, release.response_after_edge["can_allocate"]
    )
    assert set(env.held_slots) >= set(released)
    summary = await env.finish(require_released_returned=True)
    for slot in released:
        assert summary["conservation"]["returned_counts"][slot] == 1


@pytest.mark.api
@pytest.mark.scenario("S-OVERLAP-ALLOC-FREE")
async def test_overlap_alloc3_near_full_window(env):
    await env.reset()
    for _ in range(3):
        result = await env.allocate(1)
        _check_consumed(result.consumed_slots)
    held_before = set(env.held_slots)
    assert len(held_before) == 3
    released = sorted(held_before)[:1]
    overlap = await env.release(released, allocate_count=3)
    assert overlap.released_slots == tuple(released)
    assert overlap.effect is not None
    assert overlap.effect.pre_window_count == 5
    assert overlap.effect.capacity == 1
    assert len(overlap.consumed_slots) == 3
    assert set(overlap.consumed_slots).isdisjoint(released)
    assert set(overlap.consumed_slots).isdisjoint(held_before)
    expected_held = tuple(
        sorted((held_before - set(released)) | set(overlap.consumed_slots))
    )
    assert env.held_slots == expected_held

    await _allocate_until_released_returned(
        env, overlap.response_after_edge["can_allocate"]
    )
    summary = await env.finish(require_released_returned=True)
    for slot in released:
        assert summary["conservation"]["returned_counts"][slot] == 1
