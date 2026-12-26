"""Constrained-random scenario tests for BitMapFreeList_3 on the real DUT.

Every test drives only the legal transaction API (`env.reset`, `env.allocate`,
`env.release`, `env.idle`, `env.finish`) through seeded RNGs derived from
the same requested seed passed to the native DUT constructor. Each beat is
compared by the independent window/ownership ledger in `checker.py`; tests
add only interface, conservation and completion assertions that do not
fabricate expected values for FL-ORDER, active reset or warm-up.
"""

from __future__ import annotations

import random

import pytest


def _prefix_len(can_allocate: int) -> int:
    count = 0
    for rank in range(3):
        if (can_allocate >> rank) & 1:
            count += 1
        else:
            break
    return count


def _prefix_bits(count: int) -> int:
    return (1 << min(3, count)) - 1


def _assert_prefix_view(view) -> None:
    can_allocate = view["can_allocate"]
    assert can_allocate in (0, 1, 3, 7), can_allocate
    assert len(view["valid_offers"]) == _prefix_len(can_allocate)


def _assert_alloc_result(result, count: int) -> None:
    consumed = result.consumed_slots
    assert len(consumed) == count
    assert len(set(consumed)) == count
    assert all(0 <= slot < 16 for slot in consumed)
    assert result.sampled_input["allocate_count"] == count
    assert tuple(result.response_before_edge["valid_offers"][:count]) == consumed
    _assert_prefix_view(result.response_before_edge)
    _assert_prefix_view(result.response_after_edge)


def _releaseable_slots(env) -> list[int]:
    must_zero = set(env.outstanding["must_be_zero"])
    return [slot for slot in env.held_slots if slot not in must_zero]


async def _settle_pending(env, can_allocate: int, rng=None, limit: int = 96):
    """Drive legal allocation/idle beats until all pending releases return."""
    can = can_allocate
    for _ in range(limit):
        if not env.outstanding["pending_releases"]:
            return can
        prefix = _prefix_len(can)
        remaining = 16 - len(env.held_slots)
        if prefix > 0 and remaining > 0:
            max_count = min(prefix, remaining)
            count = rng.randint(1, max_count) if rng is not None else max_count
            result = await env.allocate(count)
            _assert_alloc_result(result, count)
            can = result.response_after_edge["can_allocate"]
        else:
            result = await env.idle()
            _assert_prefix_view(result.response_after_edge)
            can = result.response_after_edge["can_allocate"]
    raise AssertionError(
        "pending releases did not settle: "
        + str(env.outstanding["pending_releases"])
    )


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-SINGLE")
async def test_random_alloc_single_history(env, requested_seed):
    rng = random.Random(f"{requested_seed}:S-ALLOC-SINGLE")
    reset = await env.reset()
    can = reset.can_allocate
    alloc_events = 0
    for _ in range(50):
        prefix = _prefix_len(can)
        releaseable = _releaseable_slots(env)
        roll = rng.random()
        if prefix >= 1 and (roll < 0.65 or not releaseable):
            result = await env.allocate(1)
            _assert_alloc_result(result, 1)
            assert result.consumed_slots[0] not in releaseable
            alloc_events += 1
        elif releaseable:
            slot = rng.choice(releaseable)
            result = await env.release([slot])
            assert result.released_slots == (slot,)
            assert slot not in result.response_before_edge["valid_offers"]
            assert slot not in result.consumed_slots
        else:
            result = await env.idle()
            _assert_prefix_view(result.response_after_edge)
        can = result.response_after_edge["can_allocate"]
    assert alloc_events >= 10
    can = await _settle_pending(env, can, rng)
    summary = await env.finish(require_released_returned=True)
    assert summary["beats_checked"] == summary["edges_sent"]


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-BATCH")
async def test_random_alloc_batch_history(env, requested_seed):
    rng = random.Random(f"{requested_seed}:S-ALLOC-BATCH")
    reset = await env.reset()
    can = reset.can_allocate
    used_counts = set()
    for count in (2, 3):
        result = await env.allocate(count)
        _assert_alloc_result(result, count)
        used_counts.add(count)
        can = result.response_after_edge["can_allocate"]
    for _ in range(45):
        prefix = _prefix_len(can)
        releaseable = _releaseable_slots(env)
        if prefix >= 2 and rng.random() < 0.6:
            count = rng.choice([c for c in (2, 3) if c <= prefix])
            result = await env.allocate(count)
            _assert_alloc_result(result, count)
            used_counts.add(count)
        elif releaseable and rng.random() < 0.5:
            subset = sorted(
                rng.sample(releaseable, rng.randint(1, min(2, len(releaseable))))
            )
            result = await env.release(subset)
            assert result.released_slots == tuple(subset)
        elif prefix >= 1:
            result = await env.allocate(1)
            _assert_alloc_result(result, 1)
        else:
            result = await env.idle()
            _assert_prefix_view(result.response_after_edge)
        can = result.response_after_edge["can_allocate"]
    assert {2, 3} <= used_counts
    can = await _settle_pending(env, can, rng)
    summary = await env.finish(require_released_returned=True)
    assert summary["beats_checked"] == summary["edges_sent"]


@pytest.mark.random
@pytest.mark.scenario("S-IDLE-HOLD")
async def test_random_idle_hold_prestates(env, requested_seed):
    rng = random.Random(f"{requested_seed}:S-IDLE-HOLD")
    reset = await env.reset()
    can = reset.can_allocate

    full_view = reset.output_view()
    for _ in range(rng.randint(2, 4)):
        result = await env.idle()
        assert result.response_before_edge == full_view
        assert result.response_after_edge == full_view
        assert result.effect is not None
        assert result.effect.pre_window_count == 6
        assert result.effect.refill_count == 0
        can = result.response_after_edge["can_allocate"]

    target = rng.randint(11, 14)
    while len(env.held_slots) < target:
        prefix = _prefix_len(can)
        assert prefix >= 1
        count = min(prefix, target - len(env.held_slots))
        result = await env.allocate(count)
        _assert_alloc_result(result, count)
        can = result.response_after_edge["can_allocate"]
    result = None
    for _ in range(10):
        result = await env.idle()
        assert result.effect is not None
        can = result.response_after_edge["can_allocate"]
        if result.effect.refill_count == 0:
            break
    assert result is not None
    assert result.effect.pre_window_count == 16 - len(env.held_slots)
    assert 0 < result.effect.pre_window_count < 6
    partial_view = result.response_after_edge
    for _ in range(rng.randint(2, 4)):
        result = await env.idle()
        assert result.response_before_edge == partial_view
        assert result.response_after_edge == partial_view
        assert result.effect is not None
        assert result.effect.refill_count == 0
        assert result.effect.pre_window_count == 16 - len(env.held_slots)
        can = result.response_after_edge["can_allocate"]

    while len(env.held_slots) < 16:
        prefix = _prefix_len(can)
        assert prefix >= 1
        count = min(prefix, 16 - len(env.held_slots))
        result = await env.allocate(count)
        _assert_alloc_result(result, count)
        can = result.response_after_edge["can_allocate"]
    assert env.last_result.response_after_edge == {
        "can_allocate": 0,
        "valid_offers": [],
    }
    for _ in range(rng.randint(2, 4)):
        result = await env.idle()
        assert result.response_before_edge == {
            "can_allocate": 0,
            "valid_offers": [],
        }
        assert result.response_after_edge == result.response_before_edge
        assert result.effect is not None
        assert result.effect.pre_window_count == 0
        assert result.effect.refill_count == 0
        can = result.response_after_edge["can_allocate"]
    summary = await env.finish()
    assert summary["beats_checked"] == summary["edges_sent"]


@pytest.mark.random
@pytest.mark.scenario("S-CAP-DRAIN")
async def test_random_cap_drain_prefix_boundaries(env, requested_seed):
    rng = random.Random(f"{requested_seed}:S-CAP-DRAIN")
    reset = await env.reset()
    can = reset.can_allocate
    consumed_all = []
    seen_can = set()
    while len(env.held_slots) < 10:
        prefix = _prefix_len(can)
        assert prefix >= 1
        count = rng.randint(1, prefix)
        result = await env.allocate(count)
        _assert_alloc_result(result, count)
        consumed_all.extend(result.consumed_slots)
        can = result.response_after_edge["can_allocate"]
        seen_can.add(can)
    while len(env.held_slots) < 16:
        result = await env.allocate(1)
        _assert_alloc_result(result, 1)
        consumed_all.extend(result.consumed_slots)
        can = result.response_after_edge["can_allocate"]
        seen_can.add(can)
    assert sorted(consumed_all) == list(range(16))
    assert len(set(consumed_all)) == 16
    assert can == 0
    assert {0, 1, 3} <= seen_can
    summary = await env.finish()
    assert summary["beats_checked"] == summary["edges_sent"]


@pytest.mark.random
@pytest.mark.scenario("S-CAP-RECOVER")
async def test_random_cap_recover_after_exhausted(env, requested_seed):
    rng = random.Random(f"{requested_seed}:S-CAP-RECOVER")
    reset = await env.reset()
    can = reset.can_allocate
    while len(env.held_slots) < 16:
        prefix = _prefix_len(can)
        assert prefix >= 1
        count = rng.randint(1, min(prefix, 16 - len(env.held_slots)))
        result = await env.allocate(count)
        _assert_alloc_result(result, count)
        can = result.response_after_edge["can_allocate"]
    assert can == 0
    released_slots = []
    for _ in range(6):
        idle = await env.idle()
        assert idle.response_after_edge == {"can_allocate": 0, "valid_offers": []}
        can = idle.response_after_edge["can_allocate"]
        releaseable = _releaseable_slots(env)
        assert releaseable
        n = rng.randint(1, min(3, len(releaseable)))
        subset = sorted(rng.sample(releaseable, n))
        release = await env.release(subset)
        assert release.released_slots == tuple(subset)
        assert release.effect is not None
        assert release.effect.pre_window_count == 0
        assert release.response_before_edge == {
            "can_allocate": 0,
            "valid_offers": [],
        }
        assert release.effect.refill_count == n
        assert release.response_after_edge["can_allocate"] == _prefix_bits(n)
        assert set(release.response_after_edge["valid_offers"]) == set(subset)
        consume = await env.allocate(n)
        _assert_alloc_result(consume, n)
        assert set(consume.consumed_slots) == set(subset)
        assert consume.response_after_edge == {
            "can_allocate": 0,
            "valid_offers": [],
        }
        can = consume.response_after_edge["can_allocate"]
        assert env.outstanding["pending_releases"] == ()
        released_slots.extend(subset)
    summary = await env.finish(require_released_returned=True)
    for slot in set(released_slots):
        assert summary["conservation"]["returned_counts"][slot] >= 1


@pytest.mark.random
@pytest.mark.scenario("S-RETURN-ONE")
async def test_random_return_one_visibility(env, requested_seed):
    rng = random.Random(f"{requested_seed}:S-RETURN-ONE")
    reset = await env.reset()
    can = reset.can_allocate
    released_slots = []
    for _round in range(6):
        for _ in range(rng.randint(1, 4)):
            prefix = _prefix_len(can)
            if prefix == 0:
                idle = await env.idle()
                can = idle.response_after_edge["can_allocate"]
                continue
            count = rng.randint(1, min(prefix, 2))
            result = await env.allocate(count)
            _assert_alloc_result(result, count)
            can = result.response_after_edge["can_allocate"]
        clear = await env.idle()
        can = clear.response_after_edge["can_allocate"]
        releaseable = _releaseable_slots(env)
        if not releaseable:
            continue
        slot = rng.choice(releaseable)
        release = await env.release([slot])
        assert release.released_slots == (slot,)
        assert slot not in release.response_before_edge["valid_offers"]
        assert slot not in release.consumed_slots
        assert release.response_before_edge["can_allocate"] == can
        effect = release.effect
        assert effect is not None
        assert effect.candidate_count >= 1
        if effect.refill_count == 0:
            assert slot not in release.response_after_edge["valid_offers"]
        elif effect.candidate_count == 1 and effect.post_window_count <= 3:
            assert slot in release.response_after_edge["valid_offers"]
        can = release.response_after_edge["can_allocate"]
        can = await _settle_pending(env, can, rng)
        assert env.outstanding["pending_releases"] == ()
        released_slots.append(slot)
    summary = await env.finish(require_released_returned=True)
    for slot in set(released_slots):
        assert summary["conservation"]["returned_counts"][slot] >= 1


@pytest.mark.random
@pytest.mark.scenario("S-CONGEST-MULTI")
async def test_random_congest_multi_backlog(env, requested_seed):
    rng = random.Random(f"{requested_seed}:S-CONGEST-MULTI")
    reset = await env.reset()
    can = reset.can_allocate
    released_once = set()
    backlog_events = 0
    for round_index in range(4):
        target = rng.randint(8, 15)
        while len(env.held_slots) < target:
            prefix = _prefix_len(can)
            if prefix == 0:
                idle = await env.idle()
                can = idle.response_after_edge["can_allocate"]
                continue
            count = rng.randint(1, min(prefix, target - len(env.held_slots)))
            result = await env.allocate(count)
            _assert_alloc_result(result, count)
            can = result.response_after_edge["can_allocate"]
        clear = await env.idle()
        can = clear.response_after_edge["can_allocate"]
        releaseable = _releaseable_slots(env)
        if len(releaseable) < 2:
            continue
        low = 4 if round_index == 0 else 2
        n = rng.randint(low, min(8, len(releaseable)))
        subset = sorted(rng.sample(releaseable, n))
        release = await env.release(subset)
        assert release.released_slots == tuple(subset)
        effect = release.effect
        assert effect is not None
        assert effect.capacity == max(0, 6 - effect.pre_window_count)
        assert effect.refill_count <= min(3, effect.capacity)
        assert set(release.response_before_edge["valid_offers"]).isdisjoint(subset)
        assert set(release.consumed_slots).isdisjoint(subset)
        if effect.candidate_count > effect.refill_count:
            backlog_events += 1
        assert set(subset) <= set(env.outstanding["pending_releases"])
        can = release.response_after_edge["can_allocate"]
        can = await _settle_pending(env, can, rng)
        assert env.outstanding["pending_releases"] == ()
        released_once.update(subset)
    assert backlog_events >= 1
    summary = await env.finish(require_released_returned=True)
    for slot in released_once:
        assert summary["conservation"]["returned_counts"][slot] >= 1


@pytest.mark.random
@pytest.mark.scenario("S-OVERLAP-ALLOC-FREE")
async def test_random_overlap_alloc_and_release(env, requested_seed):
    rng = random.Random(f"{requested_seed}:S-OVERLAP-ALLOC-FREE")
    reset = await env.reset()
    can = reset.can_allocate
    overlap_events = 0
    for _round in range(6):
        target = rng.randint(2, 12)
        while len(env.held_slots) < target:
            prefix = _prefix_len(can)
            if prefix == 0:
                idle = await env.idle()
                can = idle.response_after_edge["can_allocate"]
                continue
            count = rng.randint(1, min(prefix, target - len(env.held_slots)))
            result = await env.allocate(count)
            _assert_alloc_result(result, count)
            can = result.response_after_edge["can_allocate"]
        clear = await env.idle()
        can = clear.response_after_edge["can_allocate"]
        prefix = _prefix_len(can)
        if prefix == 0 and env.held_slots:
            seedable = _releaseable_slots(env)
            if seedable:
                seed_subset = sorted(
                    rng.sample(seedable, min(len(seedable), rng.randint(1, 3)))
                )
                seed_release = await env.release(seed_subset)
                assert seed_release.released_slots == tuple(seed_subset)
                can = seed_release.response_after_edge["can_allocate"]
                prefix = _prefix_len(can)
        releaseable = _releaseable_slots(env)
        if prefix == 0 or not releaseable:
            continue
        alloc_count = rng.randint(1, prefix)
        rel_count = rng.randint(1, min(4, len(releaseable)))
        subset = sorted(rng.sample(releaseable, rel_count))
        held_before = set(env.held_slots)
        result = await env.release(subset, allocate_count=alloc_count)
        assert result.released_slots == tuple(subset)
        assert len(result.consumed_slots) == alloc_count
        assert len(set(result.consumed_slots)) == alloc_count
        assert set(result.consumed_slots).isdisjoint(subset)
        assert set(result.consumed_slots).isdisjoint(held_before)
        _assert_prefix_view(result.response_before_edge)
        _assert_prefix_view(result.response_after_edge)
        effect = result.effect
        assert effect is not None
        assert result.sampled_input["allocate_count"] == alloc_count
        assert effect.capacity == max(0, 6 - effect.pre_window_count)
        assert effect.refill_count <= min(3, effect.capacity)
        assert (
            effect.post_window_count
            == effect.pre_window_count - alloc_count + effect.refill_count
        )
        expected_held = (held_before - set(subset)) | set(result.consumed_slots)
        assert set(env.held_slots) == expected_held
        assert len(env.held_slots) == len(expected_held)
        overlap_events += 1
        can = result.response_after_edge["can_allocate"]
        can = await _settle_pending(env, can, rng)
        assert env.outstanding["pending_releases"] == ()
    assert overlap_events >= 3
    summary = await env.finish(require_released_returned=True)
    assert summary["beats_checked"] == summary["edges_sent"]


@pytest.mark.random
@pytest.mark.scenario("S-OVERLAP-RESERVED-GUARD")
async def test_random_overlap_reserved_guard(env, requested_seed):
    rng = random.Random(f"{requested_seed}:S-OVERLAP-RESERVED-GUARD")
    reset = await env.reset()
    can = reset.can_allocate
    guard_events = 0
    for _round in range(6):
        target = rng.randint(2, 12)
        while len(env.held_slots) < target:
            prefix = _prefix_len(can)
            if prefix == 0:
                idle = await env.idle()
                can = idle.response_after_edge["can_allocate"]
                continue
            count = rng.randint(1, min(prefix, target - len(env.held_slots)))
            result = await env.allocate(count)
            _assert_alloc_result(result, count)
            can = result.response_after_edge["can_allocate"]
        clear = await env.idle()
        can = clear.response_after_edge["can_allocate"]
        prefix = _prefix_len(can)
        if prefix == 0 and env.held_slots:
            seedable = _releaseable_slots(env)
            if seedable:
                seed_subset = sorted(
                    rng.sample(seedable, min(len(seedable), rng.randint(1, 3)))
                )
                seed_release = await env.release(seed_subset)
                assert seed_release.released_slots == tuple(seed_subset)
                can = seed_release.response_after_edge["can_allocate"]
                prefix = _prefix_len(can)
        releaseable = _releaseable_slots(env)
        if prefix == 0 or not releaseable:
            continue
        alloc_count = rng.randint(1, prefix)
        rel_count = rng.randint(1, min(4, len(releaseable)))
        subset = sorted(rng.sample(releaseable, rel_count))
        held_before = set(env.held_slots)
        result = await env.release(subset, allocate_count=alloc_count)
        assert result.released_slots == tuple(subset)
        assert len(result.consumed_slots) == alloc_count
        assert len(set(result.consumed_slots)) == alloc_count
        for slot in result.consumed_slots:
            assert ((result.sampled_input["free_bitmap"] >> slot) & 1) == 1
        assert set(result.consumed_slots).isdisjoint(subset)
        assert set(result.consumed_slots).isdisjoint(
            result.response_after_edge["valid_offers"]
        )
        expected_held = (held_before - set(subset)) | set(result.consumed_slots)
        assert set(env.held_slots) == expected_held
        assert len(env.held_slots) == len(expected_held)
        guard_events += 1
        can = result.response_after_edge["can_allocate"]
        can = await _settle_pending(env, can, rng)
        assert env.outstanding["pending_releases"] == ()
    assert guard_events >= 3
    summary = await env.finish(require_released_returned=True)
    assert summary["beats_checked"] == summary["edges_sent"]


@pytest.mark.random
@pytest.mark.scenario("S-WRAP-WINDOW")
async def test_random_wrap_window_cycles(env, requested_seed):
    rng = random.Random(f"{requested_seed}:S-WRAP-WINDOW")
    reset = await env.reset()
    can = reset.can_allocate
    consumed_events = 0
    for count in (2, 3, 1):
        result = await env.allocate(count)
        _assert_alloc_result(result, count)
        consumed_events += len(result.consumed_slots)
        can = result.response_after_edge["can_allocate"]
    for _ in range(50):
        prefix = _prefix_len(can)
        releaseable = _releaseable_slots(env)
        roll = rng.random()
        if prefix > 0 and roll < 0.5:
            count = rng.randint(1, prefix)
            result = await env.allocate(count)
            _assert_alloc_result(result, count)
            consumed_events += count
        elif releaseable and roll < 0.82:
            n = rng.randint(1, min(4, len(releaseable)))
            subset = sorted(rng.sample(releaseable, n))
            result = await env.release(subset)
            assert result.released_slots == tuple(subset)
        else:
            result = await env.idle()
            _assert_prefix_view(result.response_after_edge)
        can = result.response_after_edge["can_allocate"]
    while _prefix_len(can) > 0 and len(env.held_slots) < 16:
        count = min(_prefix_len(can), 16 - len(env.held_slots))
        result = await env.allocate(count)
        _assert_alloc_result(result, count)
        consumed_events += count
        can = result.response_after_edge["can_allocate"]
    if env.held_slots:
        clear = await env.idle()
        can = clear.response_after_edge["can_allocate"]
        releaseable = _releaseable_slots(env)
        if releaseable:
            slot = rng.choice(releaseable)
            release = await env.release([slot])
            assert release.released_slots == (slot,)
            assert slot not in release.response_before_edge["valid_offers"]
            can = release.response_after_edge["can_allocate"]
            if _prefix_len(can) > 0:
                result = await env.allocate(1)
                _assert_alloc_result(result, 1)
                consumed_events += 1
                can = result.response_after_edge["can_allocate"]
    can = await _settle_pending(env, can, rng)
    summary = await env.finish(require_released_returned=True)
    assert consumed_events >= 24
    assert summary["model"]["head_ptr"] in range(6)
    assert summary["model"]["beats_applied"] >= 50


@pytest.mark.random
@pytest.mark.scenario("S-WRAP-POOL")
async def test_random_wrap_pool_two_full_rounds(env, requested_seed):
    rng = random.Random(f"{requested_seed}:S-WRAP-POOL")
    reset = await env.reset()
    can = reset.can_allocate
    allocated = []
    while len(env.held_slots) < 16:
        prefix = _prefix_len(can)
        if prefix == 0:
            idle = await env.idle()
            can = idle.response_after_edge["can_allocate"]
            continue
        count = rng.randint(1, min(prefix, 16 - len(env.held_slots)))
        result = await env.allocate(count)
        _assert_alloc_result(result, count)
        allocated.extend(result.consumed_slots)
        can = result.response_after_edge["can_allocate"]
    assert sorted(allocated) == list(range(16))
    for _round in range(2):
        idle = await env.idle()
        assert idle.response_after_edge == {
            "can_allocate": 0,
            "valid_offers": [],
        }
        can = idle.response_after_edge["can_allocate"]
        held = list(env.held_slots)
        rng.shuffle(held)
        cursor = 0
        while cursor < len(held):
            chunk = rng.randint(1, min(5, len(held) - cursor))
            subset = sorted(held[cursor : cursor + chunk])
            release = await env.release(subset)
            assert release.released_slots == tuple(subset)
            _assert_prefix_view(release.response_after_edge)
            can = release.response_after_edge["can_allocate"]
            cursor += chunk
        assert set(env.outstanding["pending_releases"]) == set(range(16))
        can = await _settle_pending(env, can, rng)
        assert env.outstanding["pending_releases"] == ()
        assert len(env.held_slots) == 16
    summary = await env.finish(require_released_returned=True)
    for slot in range(16):
        assert summary["conservation"]["returned_counts"][slot] == 2
        assert summary["conservation"]["allocation_counts"][slot] == 3
    assert summary["beats_checked"] == summary["edges_sent"]


@pytest.mark.random
@pytest.mark.scenario("S-PREFETCH-VISIBLE")
async def test_random_prefetch_visibility(env, requested_seed):
    rng = random.Random(f"{requested_seed}:S-PREFETCH-VISIBLE")
    reset = await env.reset()
    assert reset.output_view() == {"can_allocate": 7, "valid_offers": [0, 1, 2]}
    can = reset.can_allocate

    # full-bandwidth consumption and partial->full batch
    first = await env.allocate(3)
    _assert_alloc_result(first, 3)
    assert first.consumed_slots == (0, 1, 2)
    assert first.response_after_edge == {
        "can_allocate": 7,
        "valid_offers": [3, 4, 5],
    }
    can = first.response_after_edge["can_allocate"]
    partial = await env.allocate(2)
    _assert_alloc_result(partial, 2)
    can = partial.response_after_edge["can_allocate"]

    # release while window full: not offered on the release beat
    while len(env.held_slots) < 16:
        prefix = _prefix_len(can)
        if prefix == 0:
            idle = await env.idle()
            can = idle.response_after_edge["can_allocate"]
            continue
        count = rng.randint(1, min(prefix, 16 - len(env.held_slots)))
        result = await env.allocate(count)
        _assert_alloc_result(result, count)
        can = result.response_after_edge["can_allocate"]
    idle = await env.idle()
    assert idle.response_after_edge == {"can_allocate": 0, "valid_offers": []}
    clear = await env.idle()
    can = clear.response_after_edge["can_allocate"]
    releaseable = _releaseable_slots(env)
    slot = rng.choice(releaseable)
    released = await env.release([slot])
    assert released.released_slots == (slot,)
    assert released.effect is not None
    assert released.effect.pre_window_count == 0
    assert released.response_after_edge["can_allocate"] == 1
    assert released.response_after_edge["valid_offers"] == [slot]
    can = released.response_after_edge["can_allocate"]
    consumed = await env.allocate(1)
    _assert_alloc_result(consumed, 1)
    assert consumed.consumed_slots == (slot,)
    can = consumed.response_after_edge["can_allocate"]

    for _ in range(40):
        prefix = _prefix_len(can)
        releaseable = _releaseable_slots(env)
        roll = rng.random()
        if prefix > 0 and roll < 0.55:
            count = prefix if rng.random() < 0.5 else rng.randint(1, prefix)
            result = await env.allocate(count)
            _assert_alloc_result(result, count)
        elif releaseable and roll < 0.85:
            n = rng.randint(1, min(3, len(releaseable)))
            subset = sorted(rng.sample(releaseable, n))
            result = await env.release(subset)
            assert result.released_slots == tuple(subset)
            assert set(result.response_before_edge["valid_offers"]).isdisjoint(subset)
            assert set(result.consumed_slots).isdisjoint(subset)
            effect = result.effect
            assert effect is not None
            if effect.refill_count == 0:
                assert set(result.response_after_edge["valid_offers"]).isdisjoint(subset)
            elif effect.candidate_count == 1 and effect.post_window_count <= 3:
                assert set(subset) <= set(
                    result.response_after_edge["valid_offers"]
                )
        else:
            result = await env.idle()
            _assert_prefix_view(result.response_after_edge)
        can = result.response_after_edge["can_allocate"]
    can = await _settle_pending(env, can, rng)
    summary = await env.finish(require_released_returned=True)
    assert summary["beats_checked"] == summary["edges_sent"]
