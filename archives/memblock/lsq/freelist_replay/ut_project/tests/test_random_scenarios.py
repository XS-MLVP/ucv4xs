"""Constrained-random real-DUT scenarios for BitMapFreeList_2.

Every test drives the real Verilator DUT only through the transaction API in
`env`; the independent checker/model compares each rising-edge cycle and
`env.finish` settles the bounded completion obligations. Random inputs are
derived only from the requested pytest seed (`--toffee-ut-seed`) and stay in
the candidate legal domain: allocate_count <= model windowCount, releases only
of caller-held slots, reserved bits kept set, and no allocation/release during
reset.

Basis note: the input inventory is derive with documents={}, so expected
behavior remains the candidate inferred characterization. These random nodes
supplement, and never replace, the directed scenario expected values and
boundary combinations.
"""

import random

import pytest

from transactions import FULL_MASK, POOL_SIZE, WINDOW_SIZE

INITIAL_RESERVED = (1 << WINDOW_SIZE) - 1  # 0x3F: reset window slots 0..5


def _requested_seed(request):
    """Return the seed supplied by RunToffee/pytest for this run."""
    try:
        value = request.config.getoption("--toffee-ut-seed")
    except (ValueError, AttributeError):
        value = None
    return 1 if value is None else int(value)


def _assert_offer(out, expected_prefix):
    """Assert emitted request, accepted phase and actual pre-edge response."""
    assert out.emitted == out.request
    assert out.accepted is True
    assert out.response.valid_prefix == expected_prefix
    assert out.response.valid_slots == expected_prefix
    count = out.request.allocate_count
    assert len(out.accepted_slots) == count
    assert out.accepted_slots == expected_prefix[:count]


def _assert_conservation(env):
    """Check independent ledger invariants and slot conservation."""
    model = env.model
    model.check_invariants()
    held = model.held_mask
    reserved = model.reserved_mask
    free = FULL_MASK & ~held
    assert held & reserved == 0
    assert reserved & free == reserved
    free_unreserved = free & ~reserved
    assert (held | reserved | free_unreserved) == FULL_MASK
    assert (
        held.bit_count() + model.window_count + free_unreserved.bit_count()
        == POOL_SIZE
    )


def _held_slots(env):
    """Return the sorted held slot indices from the independent ledger."""
    return tuple(slot for slot in range(POOL_SIZE) if (env.model.held_mask >> slot) & 1)


def _random_release(env, rng, *, min_slots=1, max_slots=4):
    """Choose a legal non-duplicate release subset of currently held slots."""
    held = _held_slots(env)
    if not held:
        return ()
    size = rng.randint(min_slots, min(max_slots, len(held)))
    return tuple(sorted(rng.sample(held, size)))


async def _finish(env):
    """Settle completion obligations and assert bounded conservation."""
    summary = await env.finish(timeout_cycles=8, observe_cycles=0)
    assert summary["outstanding"] == 0
    assert summary["cancelled"] == 0
    assert summary["pre_edge_captured"] == summary["pre_edge_consumed"]
    assert summary["cycles_checked"] == summary["cycles_executed"]
    return summary


async def _refill_to_full_window(env, rng):
    """Legally refill the window to full size, releasing held slots if needed."""
    guard = 0
    while env.model.window_count < WINDOW_SIZE:
        guard += 1
        assert guard < 40, "window refill did not converge"
        prefix = env.model.expected_offer_prefix()
        out = await env.cycle(reset=0, allocate_count=0)
        _assert_offer(out, prefix)
        _assert_conservation(env)
        if out.step.refill_count == 0:
            held = _held_slots(env)
            assert held, "window not full with no held slots and no refill candidate"
            release = _random_release(env, rng, max_slots=3)
            prefix = env.model.expected_offer_prefix()
            out = await env.cycle(reset=0, allocate_count=0, release=release)
            _assert_offer(out, prefix)
            assert out.step.released_slots == release
            for slot in release:
                assert slot not in out.response.valid_slots
            _assert_conservation(env)


@pytest.mark.random
@pytest.mark.scenario("S-WRAP")
async def test_random_s_wrap_multi_round_full_pool(env, request):
    """S-WRAP: random multi-round full-pool allocation/return with mod-6 wraps."""
    rng = random.Random(f"{_requested_seed(request)}:S-WRAP")
    await env.reset(hold_cycles=2)
    for _ in range(3):
        accepted = []
        head_wraps = 0
        tail_wraps = 0
        guard = 0
        while env.model.held_mask.bit_count() < POOL_SIZE:
            guard += 1
            assert guard < 240, "random allocation round did not converge"
            wc = env.model.window_count
            assert wc > 0
            if wc < WINDOW_SIZE and rng.random() < 0.2:
                count = 0
            else:
                count = rng.randint(1, min(3, wc))
            prefix = env.model.expected_offer_prefix()
            prior_held = env.model.held_mask
            out = await env.cycle(reset=0, allocate_count=count)
            _assert_offer(out, prefix)
            for slot in out.accepted_slots:
                assert not ((prior_held >> slot) & 1)
            accepted.extend(out.accepted_slots)
            if out.step.allocated_slots and out.step.head_after < out.step.head_before:
                head_wraps += 1
            if out.step.refill_count > 0 and out.step.tail_after < out.step.tail_before:
                tail_wraps += 1
            _assert_conservation(env)
        assert env.model.held_mask == FULL_MASK
        assert env.model.window_count == 0
        assert len(accepted) == POOL_SIZE
        assert len(set(accepted)) == POOL_SIZE
        assert set(accepted) == set(range(POOL_SIZE))
        assert head_wraps >= 2
        assert tail_wraps >= 2

        release_guard = 0
        while env.model.held_mask != 0:
            release_guard += 1
            assert release_guard < 120, "random release round did not converge"
            held = _held_slots(env)
            size = rng.randint(1, min(6, len(held)))
            release = tuple(sorted(rng.sample(held, size)))
            prefix = env.model.expected_offer_prefix()
            out = await env.cycle(reset=0, allocate_count=0, release=release)
            _assert_offer(out, prefix)
            assert out.step.released_slots == release
            for slot in release:
                assert slot not in out.response.valid_slots
            _assert_conservation(env)
        await _refill_to_full_window(env, rng)
        assert env.model.held_mask == 0
        assert env.model.window_count == WINDOW_SIZE
        assert env.model.head == 0
        assert env.model.tail == 0
        assert env.model.reserved_mask.bit_count() == WINDOW_SIZE
        _assert_conservation(env)
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-OVERLAP")
async def test_random_s_overlap_same_cycle_alloc_and_multi_release(env, request):
    """S-OVERLAP: random same-cycle allocation plus multi-slot release."""
    rng = random.Random(f"{_requested_seed(request)}:S-OVERLAP")
    await env.reset(hold_cycles=2)
    overlap_cycles = 0
    multi_release_cycles = 0
    for _ in range(90):
        wc = env.model.window_count
        held = _held_slots(env)
        release = ()
        if held and rng.random() < 0.75:
            release = _random_release(env, rng, max_slots=4)
        count = rng.randint(1, min(3, wc)) if wc > 0 else 0
        prefix = env.model.expected_offer_prefix()
        prior_held = env.model.held_mask
        out = await env.cycle(reset=0, allocate_count=count, release=release)
        _assert_offer(out, prefix)
        for slot in out.accepted_slots:
            assert not ((prior_held >> slot) & 1)
        if release:
            assert out.step.released_slots == release
            for slot in release:
                assert slot not in out.response.valid_slots
            assert set(out.accepted_slots).isdisjoint(release)
        if count > 0 and release:
            overlap_cycles += 1
        if len(release) >= 2:
            multi_release_cycles += 1
        _assert_conservation(env)
    assert overlap_cycles >= 10
    assert multi_release_cycles >= 5
    await _finish(env)


async def _run_random_alloc(env, seed_text, fixed_count, cycles=80):
    """Drive random legal cycles that confirm exactly `fixed_count` slots."""
    rng = random.Random(seed_text)
    await env.reset(hold_cycles=2)
    count_cycles = 0
    release_cycles = 0
    refill_cycles = 0
    for _ in range(cycles):
        wc = env.model.window_count
        held = _held_slots(env)
        release = ()
        if held and rng.random() < 0.5:
            release = _random_release(env, rng, max_slots=4)
        count = fixed_count if wc >= fixed_count else 0
        prefix = env.model.expected_offer_prefix()
        prior_held = env.model.held_mask
        out = await env.cycle(reset=0, allocate_count=count, release=release)
        _assert_offer(out, prefix)
        assert out.accepted_slots == prefix[:count]
        for slot in out.accepted_slots:
            assert not ((prior_held >> slot) & 1)
        if count == fixed_count:
            count_cycles += 1
        if release:
            release_cycles += 1
            assert out.step.released_slots == release
            for slot in release:
                assert slot not in out.response.valid_slots
        if out.step.refill_count > 0:
            refill_cycles += 1
        _assert_conservation(env)
    assert count_cycles >= 10
    assert release_cycles >= 5
    assert refill_cycles >= 5
    return count_cycles, release_cycles, refill_cycles


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-SINGLE")
async def test_random_s_alloc_single_random_history(env, request):
    """S-ALLOC-SINGLE: random single-slot confirmation and release history."""
    await _run_random_alloc(
        env, f"{_requested_seed(request)}:S-ALLOC-SINGLE", 1, cycles=90
    )
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-PARTIAL")
async def test_random_s_alloc_partial_random_history(env, request):
    """S-ALLOC-PARTIAL: random two-slot batches and release history."""
    await _run_random_alloc(
        env, f"{_requested_seed(request)}:S-ALLOC-PARTIAL", 2, cycles=90
    )
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-ALLOC-FULL")
async def test_random_s_alloc_full_random_history(env, request):
    """S-ALLOC-FULL: random three-slot full-bandwidth allocation and refills."""
    await _run_random_alloc(
        env, f"{_requested_seed(request)}:S-ALLOC-FULL", 3, cycles=90
    )
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-PREFETCH-NEXT")
async def test_random_s_prefetch_next_release_visibility(env, request):
    """S-PREFETCH-NEXT: random releases are not offered in the release cycle."""
    rng = random.Random(f"{_requested_seed(request)}:S-PREFETCH-NEXT")
    await env.reset(hold_cycles=2)
    release_with_gap = 0
    refilled_from_release = 0
    for _ in range(70):
        wc = env.model.window_count
        held = _held_slots(env)
        if wc == WINDOW_SIZE or not held:
            count = rng.randint(1, min(3, wc)) if wc > 0 else 0
            prefix = env.model.expected_offer_prefix()
            out = await env.cycle(reset=0, allocate_count=count)
            _assert_offer(out, prefix)
            _assert_conservation(env)
            continue
        release = _random_release(env, rng, max_slots=3)
        count = rng.randint(0, min(3, wc))
        prefix = env.model.expected_offer_prefix()
        out = await env.cycle(reset=0, allocate_count=count, release=release)
        _assert_offer(out, prefix)
        assert out.step.released_slots == release
        for slot in release:
            assert slot not in out.response.valid_slots
        if out.step.refill_count > 0:
            refilled_from_release += 1
        release_with_gap += 1
        _assert_conservation(env)
    assert release_with_gap >= 10
    assert refilled_from_release >= 5
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-PREFETCH-FULL")
@pytest.mark.scenario("S-IDLE-FULL")
async def test_random_s_prefetch_full_and_idle_full_hold_window(env, request):
    """S-PREFETCH-FULL/S-IDLE-FULL: full window holds contents and defers refill."""
    rng = random.Random(f"{_requested_seed(request)}:S-PREFETCH-FULL")
    await env.reset(hold_cycles=2)
    guard = 0
    while env.model.held_mask.bit_count() < 12:
        guard += 1
        assert guard < 40, "did not build a full window with held slots"
        wc = env.model.window_count
        assert wc > 0
        count = rng.randint(1, min(3, wc))
        prefix = env.model.expected_offer_prefix()
        out = await env.cycle(reset=0, allocate_count=count)
        _assert_offer(out, prefix)
        _assert_conservation(env)
        await _refill_to_full_window(env, rng)
        assert env.model.window_count == WINDOW_SIZE
    full_release_cycles = 0
    idle_full_cycles = 0
    for _ in range(60):
        assert env.model.window_count == WINDOW_SIZE
        window_before = tuple(env.model.window)
        held = _held_slots(env)
        if not held:
            count = rng.randint(1, 3)
            prefix = env.model.expected_offer_prefix()
            out = await env.cycle(reset=0, allocate_count=count)
            _assert_offer(out, prefix)
            _assert_conservation(env)
            await _refill_to_full_window(env, rng)
            continue
        if rng.random() < 0.65:
            release = _random_release(env, rng, max_slots=3)
            prefix = env.model.expected_offer_prefix()
            out = await env.cycle(reset=0, allocate_count=0, release=release)
            _assert_offer(out, prefix)
            assert out.step.released_slots == release
            assert out.step.refilled_slots == ()
            assert out.step.window_count_after == WINDOW_SIZE
            assert tuple(env.model.window) == window_before
            for slot in release:
                assert slot not in out.response.valid_slots
            full_release_cycles += 1
            _assert_conservation(env)
            if rng.random() < 0.7:
                wc = env.model.window_count
                count = rng.randint(1, min(3, wc))
                prefix = env.model.expected_offer_prefix()
                out = await env.cycle(reset=0, allocate_count=count)
                _assert_offer(out, prefix)
                _assert_conservation(env)
                await _refill_to_full_window(env, rng)
        else:
            prefix = env.model.expected_offer_prefix()
            out = await env.cycle(reset=0, allocate_count=0)
            _assert_offer(out, prefix)
            assert out.step.refilled_slots == ()
            assert tuple(env.model.window) == window_before
            idle_full_cycles += 1
            _assert_conservation(env)
    assert full_release_cycles >= 10
    assert idle_full_cycles >= 5
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-PREFETCH-EMPTY")
async def test_random_s_prefetch_empty_release_into_empty_window(env, request):
    """S-PREFETCH-EMPTY: random drain then random release enters the empty window."""
    rng = random.Random(f"{_requested_seed(request)}:S-PREFETCH-EMPTY")
    await env.reset(hold_cycles=2)
    guard = 0
    while env.model.window_count > 0:
        guard += 1
        assert guard < 120, "random drain did not converge"
        wc = env.model.window_count
        count = rng.randint(1, min(3, wc))
        prefix = env.model.expected_offer_prefix()
        out = await env.cycle(reset=0, allocate_count=count)
        _assert_offer(out, prefix)
        _assert_conservation(env)
    assert env.model.window_count == 0
    assert env.model.held_mask == FULL_MASK
    assert env.model.expected_offer_prefix() == ()
    for _ in range(10):
        held = _held_slots(env)
        assert held
        release = _random_release(env, rng, max_slots=3)
        prefix = env.model.expected_offer_prefix()
        assert prefix == ()
        out = await env.cycle(reset=0, allocate_count=0, release=release)
        _assert_offer(out, ())
        assert out.accepted_slots == ()
        assert out.step.released_slots == release
        assert out.step.refilled_slots == release
        assert env.model.window_count == len(release)
        assert env.model.expected_offer_prefix() == release
        for slot in release:
            assert slot not in out.response.valid_slots
        _assert_conservation(env)
        prefix = env.model.expected_offer_prefix()
        out2 = await env.cycle(reset=0, allocate_count=len(release))
        _assert_offer(out2, prefix)
        assert out2.accepted_slots == release
        assert env.model.window_count == 0
        assert env.model.held_mask == FULL_MASK
        _assert_conservation(env)
    await _finish(env)


@pytest.mark.random
@pytest.mark.scenario("S-RESET-ACTIVE")
async def test_random_s_reset_active_from_random_history(env, request):
    """S-RESET-ACTIVE: reset from random active states restores initial window."""
    rng = random.Random(f"{_requested_seed(request)}:S-RESET-ACTIVE")
    saw_held = False
    saw_nonzero_pointer = False
    for _ in range(6):
        await env.reset(hold_cycles=rng.randint(1, 4))
        for _ in range(20):
            wc = env.model.window_count
            held = _held_slots(env)
            release = ()
            if held and rng.random() < 0.6:
                release = _random_release(env, rng, max_slots=4)
            count = rng.randint(0, min(3, wc))
            prefix = env.model.expected_offer_prefix()
            out = await env.cycle(reset=0, allocate_count=count, release=release)
            _assert_offer(out, prefix)
            if release:
                assert out.step.released_slots == release
                for slot in release:
                    assert slot not in out.response.valid_slots
            _assert_conservation(env)
        if env.model.held_mask == 0:
            wc = env.model.window_count
            count = rng.randint(1, min(3, wc))
            prefix = env.model.expected_offer_prefix()
            out = await env.cycle(reset=0, allocate_count=count)
            _assert_offer(out, prefix)
            _assert_conservation(env)
        saw_held = saw_held or env.model.held_mask != 0
        saw_nonzero_pointer = saw_nonzero_pointer or (
            env.model.head != 0 or env.model.tail != 0
        )
        hold_cycles = rng.randint(3, 5)
        for _ in range(hold_cycles):
            out = await env.cycle(reset=1, free_bitmap=FULL_MASK, allocate_count=0)
            _assert_offer(out, (0, 1, 2))
            assert out.accepted_slots == ()
        out = await env.cycle(reset=0, free_bitmap=FULL_MASK, allocate_count=0)
        _assert_offer(out, (0, 1, 2))
        assert env.model.window == [0, 1, 2, 3, 4, 5]
        assert env.model.head == 0
        assert env.model.tail == 0
        assert env.model.window_count == WINDOW_SIZE
        assert env.model.reserved_mask == INITIAL_RESERVED
        assert env.model.held_mask == 0
        _assert_conservation(env)
    assert saw_held
    assert saw_nonzero_pointer
    await _finish(env)
