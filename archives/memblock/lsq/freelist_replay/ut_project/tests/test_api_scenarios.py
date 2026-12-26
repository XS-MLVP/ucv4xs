"""Real-DUT transaction API functional scenarios for BitMapFreeList_2.

Every test drives the real Verilator DUT only through the transaction API in
env and the independent ledger/checker in model/checker. Each test is tagged
@pytest.mark.api and bound to an existing scenario id from
docs/spec/verification/BitMapFreeList_2.md.

Basis note: the input inventory is derive with documents={}, so expected
offer/ledger behavior is the candidate inferred characterization
(FL-RESET/FL-ALLOC/FL-IDLE/FL-CAPACITY/FL-PREFETCH/FL-OVERLAP/FL-WRAP are
inferred; FL-RETURN/FL-CONGESTION/FL-ORDER/FL-PARAM-IF stay open/deferred).
These tests do not claim confirmed independent specification coverage.
"""

import pytest

from transactions import FULL_MASK, POOL_SIZE, WINDOW_SIZE

INITIAL_RESERVED = (1 << WINDOW_SIZE) - 1  # 0x3F: reset window slots 0..5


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


def _ledger_state(env):
    model = env.model
    return (
        tuple(model.window),
        model.head,
        model.tail,
        model.window_count,
        model.reserved_mask,
        model.held_mask,
    )


async def _consume_to_window_remaining(env, remaining):
    """From reset, legally consume slots until window_count == remaining (0..3).

    While non-reserved free slots remain, allocate_count=3 refills and consumes
    3 slots per edge; once all non-reserved slots are held, the final partial
    chunk reaches the requested remaining boundary with no refill candidates.
    """
    assert 0 <= remaining <= 3
    await env.reset(hold_cycles=2)
    target_held = POOL_SIZE - remaining
    guard = 0
    while env.model.held_mask.bit_count() < target_held:
        guard += 1
        assert guard < 80, "consume loop did not converge"
        wc = env.model.window_count
        assert wc > 0
        need = target_held - env.model.held_mask.bit_count()
        count = min(3, wc, need)
        assert count > 0
        expected_prefix = env.model.expected_offer_prefix()
        prior_held = env.model.held_mask
        out = await env.cycle(reset=0, allocate_count=count)
        _assert_offer(out, expected_prefix)
        for slot in out.accepted_slots:
            assert not ((prior_held >> slot) & 1)
        _assert_conservation(env)
    assert env.model.window_count == remaining
    assert env.model.held_mask.bit_count() == target_held
    env.model.check_invariants()


async def _allocate_round(env, pattern):
    """Allocate the full 36-slot pool with a mixed chunk pattern (0..3)."""
    assert env.model.held_mask == 0
    assert env.model.window_count == WINDOW_SIZE
    steps = []
    accepted_all = []
    head_wraps = 0
    tail_wraps = 0
    idx = 0
    guard = 0
    while env.model.held_mask.bit_count() < POOL_SIZE and guard < 120:
        guard += 1
        wc = env.model.window_count
        assert wc > 0
        want = pattern[idx % len(pattern)]
        idx += 1
        count = min(want, wc)
        expected_prefix = env.model.expected_offer_prefix()
        prior_held = env.model.held_mask
        out = await env.cycle(reset=0, allocate_count=count)
        _assert_offer(out, expected_prefix)
        for slot in out.accepted_slots:
            assert not ((prior_held >> slot) & 1)
        steps.append(out.step)
        accepted_all.extend(out.accepted_slots)
        if out.step.allocated_slots and out.step.head_after < out.step.head_before:
            head_wraps += 1
        if out.step.refill_count > 0 and out.step.tail_after < out.step.tail_before:
            tail_wraps += 1
        _assert_conservation(env)
    assert guard < 120
    assert env.model.held_mask == FULL_MASK
    assert env.model.window_count == 0
    assert env.model.reserved_mask == 0
    assert len(accepted_all) == POOL_SIZE
    assert len(set(accepted_all)) == POOL_SIZE
    assert set(accepted_all) == set(range(POOL_SIZE))
    return steps, accepted_all, head_wraps, tail_wraps


async def _release_all_and_settle(env):
    """Release every held slot and let the candidate window refill to full."""
    assert env.model.held_mask == FULL_MASK
    assert env.model.window_count == 0
    out = await env.release_slots(range(POOL_SIZE))
    assert out.step.released_slots == tuple(range(POOL_SIZE))
    _assert_offer(out, ())
    assert out.step.refilled_slots == (0, 1, 2)
    guard = 0
    while env.model.window_count < WINDOW_SIZE and guard < 10:
        expected_prefix = env.model.expected_offer_prefix()
        out = await env.cycle(reset=0, allocate_count=0)
        _assert_offer(out, expected_prefix)
        guard += 1
    assert guard < 10
    assert env.model.held_mask == 0
    assert env.model.window_count == WINDOW_SIZE
    assert env.model.reserved_mask == INITIAL_RESERVED
    _assert_conservation(env)


@pytest.mark.api
@pytest.mark.scenario("S-RESET-INIT")
async def test_s_reset_init_initial_window_and_ownership(env):
    """S-RESET-INIT: reset offers [0,1,2] and clears ownership (inferred)."""
    out = await env.reset(hold_cycles=2)
    _assert_offer(out, (0, 1, 2))
    assert out.request.reset == 0
    assert env.model.window == [0, 1, 2, 3, 4, 5]
    assert env.model.head == 0
    assert env.model.tail == 0
    assert env.model.window_count == 6
    assert env.model.reserved_mask == INITIAL_RESERVED
    assert env.model.held_mask == 0
    _assert_conservation(env)
    out2 = await env.cycle(reset=0, allocate_count=0)
    _assert_offer(out2, (0, 1, 2))
    assert out2.step.refilled_slots == ()
    assert env.model.window == [0, 1, 2, 3, 4, 5]
    summary = await env.finish(timeout_cycles=4, observe_cycles=1)
    assert summary["outstanding"] == 0
    assert summary["cancelled"] == 0
    assert (
        summary["pre_edge_captured"]
        == summary["pre_edge_consumed"]
        == summary["cycles_executed"]
    )
    assert summary["cycles_checked"] == summary["cycles_executed"]


@pytest.mark.api
@pytest.mark.scenario("S-RESET-ACTIVE")
async def test_s_reset_active_clears_old_window_and_ownership(env):
    """S-RESET-ACTIVE: reset from active state clears old ledger (inferred)."""
    out = await env.reset(hold_cycles=2)
    _assert_offer(out, (0, 1, 2))
    a3 = await env.allocate(3)
    _assert_offer(a3, (0, 1, 2))
    assert a3.accepted_slots == (0, 1, 2)
    a2 = await env.allocate(2)
    _assert_offer(a2, (3, 4, 5))
    assert a2.accepted_slots == (3, 4)
    rel = await env.cycle(reset=0, allocate_count=0, release=(0, 1))
    _assert_offer(rel, (5, 6, 7))
    assert rel.step.released_slots == (0, 1)
    assert rel.step.refilled_slots == (0, 1)
    assert env.model.window_count == 6
    assert env.model.head == 5
    assert env.model.tail == 5
    assert env.model.held_mask == 0x1C
    assert env.model.reserved_mask == 0x1E3
    for _ in range(3):
        rst = await env.cycle(reset=1, free_bitmap=FULL_MASK, allocate_count=0)
        _assert_offer(rst, (0, 1, 2))
        assert rst.accepted_slots == ()
    rel_reset = await env.cycle(reset=0, free_bitmap=FULL_MASK, allocate_count=0)
    _assert_offer(rel_reset, (0, 1, 2))
    assert env.model.window == [0, 1, 2, 3, 4, 5]
    assert env.model.head == 0
    assert env.model.tail == 0
    assert env.model.window_count == 6
    assert env.model.reserved_mask == INITIAL_RESERVED
    assert env.model.held_mask == 0
    _assert_conservation(env)
    _, slots, _, _ = await _allocate_round(
        env, [3, 2, 1, 0, 3, 1, 2, 3, 2, 0, 1, 3, 2, 1, 3, 0]
    )
    assert set(slots) == set(range(POOL_SIZE))
    await _release_all_and_settle(env)
    assert env.model.held_mask == 0
    assert env.model.window_count == 6
    assert env.model.reserved_mask == INITIAL_RESERVED
    summary = await env.finish(timeout_cycles=8, observe_cycles=0)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-SINGLE")
async def test_s_alloc_single_sequence_and_no_duplicate(env):
    """S-ALLOC-SINGLE: repeated single-slot confirmations stay distinct."""
    out = await env.reset(hold_cycles=2)
    _assert_offer(out, (0, 1, 2))
    allocated = []
    for _ in range(8):
        prefix = env.model.expected_offer_prefix()
        prior_held = env.model.held_mask
        out = await env.allocate(1)
        _assert_offer(out, prefix)
        assert len(out.accepted_slots) == 1
        slot = out.accepted_slots[0]
        assert not ((prior_held >> slot) & 1)
        assert (out.step.held_mask_after >> slot) & 1
        assert not ((out.step.reserved_mask_after >> slot) & 1)
        allocated.append(slot)
        _assert_conservation(env)
    assert allocated == [0, 1, 2, 3, 4, 5, 6, 7]
    assert env.model.held_mask == 0xFF
    assert env.model.head == 2
    assert env.model.tail == 1
    assert env.model.window_count == 5
    assert env.model.reserved_mask == 0x1F00
    summary = await env.finish(timeout_cycles=4, observe_cycles=0)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-PARTIAL")
async def test_s_alloc_partial_two_slot_batches_with_release(env):
    """S-ALLOC-PARTIAL: count=2 batches over full/partial/wrapped states."""
    out = await env.reset(hold_cycles=2)
    _assert_offer(out, (0, 1, 2))
    o1 = await env.allocate(2)
    _assert_offer(o1, (0, 1, 2))
    assert o1.accepted_slots == (0, 1)
    assert o1.step.refilled_slots == ()
    assert env.model.window_count == 4
    assert env.model.held_mask == 0x3
    assert env.model.reserved_mask == 0x3C
    o2 = await env.allocate(2)
    _assert_offer(o2, (2, 3, 4))
    assert o2.accepted_slots == (2, 3)
    assert o2.step.refilled_slots == (6, 7)
    assert env.model.window_count == 4
    assert env.model.held_mask == 0xF
    assert env.model.reserved_mask == 0xF0
    o3 = await env.cycle(reset=0, allocate_count=2, release=(0,))
    _assert_offer(o3, (4, 5, 6))
    assert o3.accepted_slots == (4, 5)
    assert o3.step.released_slots == (0,)
    assert o3.step.refilled_slots == (0, 8)
    assert 0 not in o3.response.valid_slots
    assert env.model.head == 0
    assert env.model.window_count == 4
    assert env.model.held_mask == 0x3E
    assert env.model.reserved_mask == 0x1C1
    o4 = await env.allocate(2)
    _assert_offer(o4, (6, 7, 0))
    assert o4.accepted_slots == (6, 7)
    assert o4.step.refilled_slots == (9, 10)
    assert 0 in o4.response.valid_slots
    assert env.model.head == 2
    assert env.model.window_count == 4
    assert env.model.held_mask == 0xFE
    assert env.model.reserved_mask == 0x701
    _assert_conservation(env)
    summary = await env.finish(timeout_cycles=4, observe_cycles=0)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-FULL")
async def test_s_alloc_full_bandwidth_with_refill(env):
    """S-ALLOC-FULL: continuous count=3 allocation with refill coexisting."""
    out = await env.reset(hold_cycles=2)
    _assert_offer(out, (0, 1, 2))
    consumed = []
    guard = 0
    while env.model.window_count >= 3 and guard < 20:
        guard += 1
        prefix = env.model.expected_offer_prefix()
        assert len(prefix) == 3
        prior_held = env.model.held_mask
        out = await env.allocate(3)
        _assert_offer(out, prefix)
        assert len(out.accepted_slots) == 3
        for slot in out.accepted_slots:
            assert not ((prior_held >> slot) & 1)
        consumed.extend(out.accepted_slots)
        _assert_conservation(env)
    assert guard < 20
    assert env.model.held_mask == FULL_MASK
    assert env.model.window_count == 0
    assert env.model.reserved_mask == 0
    assert len(consumed) == POOL_SIZE
    assert len(set(consumed)) == POOL_SIZE
    assert set(consumed) == set(range(POOL_SIZE))
    await _release_all_and_settle(env)
    assert env.model.full_window_slots() == (0, 1, 2, 3, 4, 5)
    summary = await env.finish(timeout_cycles=8, observe_cycles=0)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-IDLE-AVAILABLE")
async def test_s_idle_available_keeps_window_and_ownership(env):
    """S-IDLE-AVAILABLE: idle cycles with no refill candidates stay stable."""
    await _consume_to_window_remaining(env, 3)
    assert env.model.window_count == 3
    assert env.model.held_mask.bit_count() == POOL_SIZE - 3
    expected_prefix = env.model.expected_offer_prefix()
    assert len(expected_prefix) == 3
    before_state = _ledger_state(env)
    for _ in range(4):
        out = await env.cycle(reset=0, allocate_count=0)
        _assert_offer(out, expected_prefix)
        assert out.accepted_slots == ()
        assert out.step.allocated_slots == ()
        assert out.step.released_slots == ()
        assert out.step.refilled_slots == ()
        assert _ledger_state(env) == before_state
        _assert_conservation(env)
    summary = await env.finish(timeout_cycles=4, observe_cycles=0)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-IDLE-EXHAUSTED")
async def test_s_idle_exhausted_no_valid_offer_and_stable_ledger(env):
    """S-IDLE-EXHAUSTED: empty window offers nothing and stays unchanged."""
    await _consume_to_window_remaining(env, 0)
    assert env.model.window_count == 0
    assert env.model.held_mask == FULL_MASK
    assert env.model.reserved_mask == 0
    assert env.model.expected_offer_prefix() == ()
    before_state = _ledger_state(env)
    for _ in range(3):
        out = await env.cycle(reset=0, allocate_count=0)
        _assert_offer(out, ())
        assert out.accepted_slots == ()
        assert out.step.allocated_slots == ()
        assert out.step.released_slots == ()
        assert out.step.refilled_slots == ()
        assert _ledger_state(env) == before_state
        _assert_conservation(env)
    summary = await env.finish(timeout_cycles=4, observe_cycles=0)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-IDLE-FULL")
async def test_s_idle_full_holds_window_and_defers_released_slot(env):
    """S-IDLE-FULL: full window ignores a free bit until capacity appears."""
    out = await env.reset(hold_cycles=2)
    _assert_offer(out, (0, 1, 2))
    for expected in ((0, 1, 2), (3, 4, 5), (6, 7, 8)):
        out = await env.allocate(3)
        _assert_offer(out, expected)
    assert env.model.held_mask == 0x1FF
    assert env.model.window_count == 3
    assert env.model.window == [6, 7, 8, 9, 10, 11]
    assert env.model.reserved_mask == 0xE00
    fill = await env.cycle(reset=0, allocate_count=0)
    _assert_offer(fill, (9, 10, 11))
    assert fill.step.refilled_slots == (12, 13, 14)
    assert env.model.window_count == 6
    assert env.model.window == [12, 13, 14, 9, 10, 11]
    assert env.model.reserved_mask == 0x7E00
    rel = await env.cycle(reset=0, allocate_count=0, release=(6,))
    _assert_offer(rel, (9, 10, 11))
    assert rel.step.released_slots == (6,)
    assert rel.step.refilled_slots == ()
    assert (rel.snapshot.io_freeBitmap >> 6) & 1 == 1
    assert env.model.window == [12, 13, 14, 9, 10, 11]
    assert env.model.window_count == 6
    assert env.model.reserved_mask == 0x7E00
    assert not ((env.model.held_mask >> 6) & 1)
    idle = await env.cycle(reset=0, allocate_count=0)
    _assert_offer(idle, (9, 10, 11))
    assert idle.step.refilled_slots == ()
    assert env.model.window == [12, 13, 14, 9, 10, 11]
    assert env.model.window_count == 6
    a1 = await env.allocate(1)
    _assert_offer(a1, (9, 10, 11))
    assert a1.accepted_slots == (9,)
    assert a1.step.refilled_slots == ()
    assert env.model.window_count == 5
    refill = await env.cycle(reset=0, allocate_count=0)
    _assert_offer(refill, (10, 11, 12))
    assert refill.step.refilled_slots == (6,)
    assert env.model.window_count == 6
    assert env.model.window == [12, 13, 14, 6, 10, 11]
    assert env.model.reserved_mask == 0x7C40
    a3 = await env.allocate(3)
    _assert_offer(a3, (10, 11, 12))
    assert a3.accepted_slots == (10, 11, 12)
    assert a3.step.refilled_slots == ()
    assert env.model.window_count == 3
    seen = await env.cycle(reset=0, allocate_count=0)
    _assert_offer(seen, (13, 14, 6))
    assert seen.step.refilled_slots == (15, 16, 17)
    assert 6 in seen.response.valid_slots
    _assert_conservation(env)
    summary = await env.finish(timeout_cycles=8, observe_cycles=0)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CAP-LIMIT")
async def test_s_cap_limit_boundaries_remaining_3_2_1_0(env):
    """S-CAP-LIMIT: confirm no more than remaining window 3/2/1/0."""
    observed_remaining = []
    for remaining in (3, 2, 1, 0):
        await _consume_to_window_remaining(env, remaining)
        assert env.model.window_count == remaining
        assert env.model.held_mask.bit_count() == POOL_SIZE - remaining
        prefix = env.model.expected_offer_prefix()
        assert len(prefix) == min(3, remaining)
        prior_held = env.model.held_mask
        if remaining == 0:
            out = await env.cycle(reset=0, allocate_count=0)
        else:
            out = await env.allocate(remaining)
        _assert_offer(out, prefix)
        assert len(out.accepted_slots) == remaining
        assert out.accepted_slots == prefix[:remaining]
        for slot in out.accepted_slots:
            assert not ((prior_held >> slot) & 1)
        assert out.step.refilled_slots == ()
        assert env.model.window_count == 0
        assert env.model.held_mask.bit_count() == POOL_SIZE
        _assert_conservation(env)
        observed_remaining.append(remaining)
    assert observed_remaining == [3, 2, 1, 0]
    summary = await env.finish(timeout_cycles=8, observe_cycles=0)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CAP-DEPLETE")
async def test_s_cap_deplete_exhausted_window_stays_stable(env):
    """S-CAP-DEPLETE: depleted window offers nothing until return (open)."""
    await _consume_to_window_remaining(env, 0)
    assert env.model.window_count == 0
    assert env.model.held_mask == FULL_MASK
    assert env.model.reserved_mask == 0
    assert env.model.expected_offer_prefix() == ()
    before_state = _ledger_state(env)
    for _ in range(4):
        out = await env.cycle(reset=0, allocate_count=0)
        _assert_offer(out, ())
        assert out.accepted_slots == ()
        assert out.step.allocated_slots == ()
        assert out.step.released_slots == ()
        assert out.step.refilled_slots == ()
        assert _ledger_state(env) == before_state
        _assert_conservation(env)
    summary = await env.finish(timeout_cycles=4, observe_cycles=0)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-PREFETCH-NEXT")
async def test_s_prefetch_next_released_slot_visible_next_cycle(env):
    """S-PREFETCH-NEXT: released slot is not offered same cycle (inferred)."""
    out = await env.reset(hold_cycles=2)
    _assert_offer(out, (0, 1, 2))
    alloc2 = await env.allocate(2)
    _assert_offer(alloc2, (0, 1, 2))
    assert alloc2.accepted_slots == (0, 1)
    assert env.model.window_count == 4
    assert env.model.held_mask == 0x3
    assert env.model.reserved_mask == 0x3C
    rel = await env.release_slots([0])
    _assert_offer(rel, (2, 3, 4))
    assert rel.accepted_slots == ()
    assert rel.step.released_slots == (0,)
    assert rel.step.refilled_slots == (0, 6)
    assert rel.step.tail_before == 0
    assert rel.step.tail_after == 2
    assert 0 not in rel.response.valid_slots
    assert env.model.window_count == 6
    assert env.model.reserved_mask == 0x7D
    assert env.model.held_mask == 0x2
    alloc3 = await env.allocate(3)
    _assert_offer(alloc3, (2, 3, 4))
    assert alloc3.accepted_slots == (2, 3, 4)
    assert alloc3.step.refilled_slots == ()
    nxt = await env.cycle(reset=0, allocate_count=0)
    _assert_offer(nxt, (5, 0, 6))
    assert 0 in nxt.response.valid_slots
    assert nxt.step.refilled_slots == (7, 8, 9)
    _assert_conservation(env)
    summary = await env.finish(timeout_cycles=8, observe_cycles=0)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-PREFETCH-FULL")
async def test_s_prefetch_full_does_not_overwrite_full_window(env):
    """S-PREFETCH-FULL: full window refills only after a slot is consumed."""
    out = await env.reset(hold_cycles=2)
    _assert_offer(out, (0, 1, 2))
    for _ in range(2):
        idle = await env.cycle(reset=0, allocate_count=0)
        _assert_offer(idle, (0, 1, 2))
        assert idle.step.refilled_slots == ()
        assert env.model.window == [0, 1, 2, 3, 4, 5]
        assert env.model.window_count == 6
    a1 = await env.allocate(1)
    _assert_offer(a1, (0, 1, 2))
    assert a1.accepted_slots == (0,)
    assert a1.step.refilled_slots == ()
    assert env.model.window_count == 5
    refill = await env.cycle(reset=0, allocate_count=0)
    _assert_offer(refill, (1, 2, 3))
    assert refill.step.refilled_slots == (6,)
    assert refill.step.window_count_after == 6
    assert env.model.reserved_mask == 0x7E
    a3 = await env.allocate(3)
    _assert_offer(a3, (1, 2, 3))
    assert a3.accepted_slots == (1, 2, 3)
    assert a3.step.refilled_slots == ()
    nxt = await env.cycle(reset=0, allocate_count=0)
    _assert_offer(nxt, (4, 5, 6))
    assert 6 in nxt.response.valid_slots
    assert nxt.step.refilled_slots == (7, 8, 9)
    _assert_conservation(env)
    summary = await env.finish(timeout_cycles=8, observe_cycles=0)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-PREFETCH-EMPTY")
async def test_s_prefetch_empty_release_enters_empty_window(env):
    """S-PREFETCH-EMPTY: release into empty window offers next cycle (open)."""
    await _consume_to_window_remaining(env, 0)
    idle = await env.cycle(reset=0, allocate_count=0)
    _assert_offer(idle, ())
    assert idle.step.refilled_slots == ()
    rel = await env.cycle(reset=0, allocate_count=0, release=(17,))
    _assert_offer(rel, ())
    assert rel.accepted_slots == ()
    assert rel.step.released_slots == (17,)
    assert rel.step.refilled_slots == (17,)
    assert rel.step.window_count_before == 0
    assert rel.step.window_count_after == 1
    assert rel.snapshot.io_freeBitmap == (1 << 17)
    nxt = await env.cycle(reset=0, allocate_count=0)
    _assert_offer(nxt, (17,))
    assert nxt.accepted_slots == ()
    assert nxt.step.refilled_slots == ()
    confirm = await env.allocate(1)
    _assert_offer(confirm, (17,))
    assert confirm.accepted_slots == (17,)
    assert (confirm.step.held_mask_after >> 17) & 1
    assert env.model.window_count == 0
    _assert_conservation(env)
    summary = await env.finish(timeout_cycles=8, observe_cycles=0)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-OVERLAP")
async def test_s_overlap_same_cycle_allocate_and_multi_release(env):
    """S-OVERLAP: allocation and multi-slot release in one edge (inferred)."""
    out = await env.reset(hold_cycles=2)
    _assert_offer(out, (0, 1, 2))
    a3 = await env.allocate(3)
    _assert_offer(a3, (0, 1, 2))
    assert a3.accepted_slots == (0, 1, 2)
    assert env.model.window_count == 3
    assert env.model.held_mask == 0x7
    o1 = await env.cycle(reset=0, allocate_count=2, release=(0, 1))
    _assert_offer(o1, (3, 4, 5))
    assert o1.accepted_slots == (3, 4)
    assert o1.step.released_slots == (0, 1)
    assert o1.step.refilled_slots == (0, 1, 6)
    assert o1.step.head_before == 3
    assert o1.step.head_after == 5
    assert o1.step.tail_before == 0
    assert o1.step.tail_after == 3
    assert o1.step.window_count_before == 3
    assert o1.step.window_count_after == 4
    assert 0 not in o1.response.valid_slots
    assert 1 not in o1.response.valid_slots
    assert env.model.held_mask == 0x1C
    assert env.model.reserved_mask == 0x63
    _assert_conservation(env)
    o2 = await env.cycle(reset=0, allocate_count=3, release=(2, 3, 4))
    _assert_offer(o2, (5, 0, 1))
    assert o2.accepted_slots == (5, 0, 1)
    assert o2.step.released_slots == (2, 3, 4)
    assert o2.step.refilled_slots == (2, 3)
    assert o2.step.head_before == 5
    assert o2.step.head_after == 2
    assert o2.step.tail_before == 3
    assert o2.step.tail_after == 5
    assert 2 not in o2.response.valid_slots
    assert 3 not in o2.response.valid_slots
    assert 4 not in o2.response.valid_slots
    assert env.model.held_mask == 0x23
    assert env.model.reserved_mask == 0x4C
    _assert_conservation(env)
    o3 = await env.cycle(reset=0, allocate_count=1, release=(0, 1))
    _assert_offer(o3, (6, 2, 3))
    assert o3.accepted_slots == (6,)
    assert o3.step.released_slots == (0, 1)
    assert o3.step.refilled_slots == (0, 1, 4)
    assert o3.step.tail_before == 5
    assert o3.step.tail_after == 2
    assert o3.step.tail_write_wrap is True
    assert 0 not in o3.response.valid_slots
    assert 1 not in o3.response.valid_slots
    assert env.model.window_count == 5
    assert env.model.held_mask == 0x60
    assert env.model.reserved_mask == 0x1F
    assert env.model.full_window_slots() == (2, 3, 0, 1, 4)
    _assert_conservation(env)
    seen = await env.cycle(reset=0, allocate_count=0)
    _assert_offer(seen, (2, 3, 0))
    assert 0 in seen.response.valid_slots
    assert seen.step.refilled_slots == (7,)
    _assert_conservation(env)
    summary = await env.finish(timeout_cycles=8, observe_cycles=0)
    assert summary["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-WRAP")
async def test_s_wrap_two_full_pool_rounds_with_pointer_wraps(env):
    """S-WRAP: two full 36-slot rounds reuse slots without duplicate active."""
    out = await env.reset(hold_cycles=2)
    _assert_offer(out, (0, 1, 2))
    patterns = (
        [3, 0, 2, 1, 3, 2, 0, 1, 3, 3, 1, 2, 0, 3, 2, 1],
        [1, 3, 2, 0, 3, 1, 2, 3, 0, 2, 3, 1, 3, 2, 0, 1],
    )
    wrap_counts = []
    for pattern in patterns:
        steps, slots, head_wraps, tail_wraps = await _allocate_round(env, pattern)
        assert len(steps) > 0
        assert set(slots) == set(range(POOL_SIZE))
        for boundary in (0, 5, 6, 31, 35):
            assert boundary in slots
        wrap_counts.append((head_wraps, tail_wraps))
        await _release_all_and_settle(env)
        assert env.model.held_mask == 0
        assert env.model.window_count == WINDOW_SIZE
        assert env.model.reserved_mask == INITIAL_RESERVED
        assert env.model.head == 0
        assert env.model.tail == 0
        assert env.model.full_window_slots() == (0, 1, 2, 3, 4, 5)
    for head_wraps, tail_wraps in wrap_counts:
        assert head_wraps >= 2
        assert tail_wraps >= 2
    summary = await env.finish(timeout_cycles=8, observe_cycles=0)
    assert summary["outstanding"] == 0
    assert summary["held_mask"] == 0
    assert summary["window_count"] == WINDOW_SIZE


@pytest.mark.api
@pytest.mark.scenario("S-RESET-ACTIVE")
@pytest.mark.scenario("S-IDLE-AVAILABLE")
@pytest.mark.scenario("S-ALLOC-SINGLE")
async def test_functional_coverage_reset_active_contexts_and_window2_boundaries(env):
    """Functional-point refinement: cover missing reset/window boundary bins.

    This legal flow reaches (a) window_count=2 with all non-window slots held
    and drives idle/allocate-1 cycles there, then releases all held slots to
    reach a partial window with no held slots, and (b) a full window with no
    held slots before an active reset.  Every cycle is compared by the
    independent checker and settled by env.finish.
    """
    await _consume_to_window_remaining(env, 2)
    assert env.model.window_count == 2
    assert env.model.held_mask.bit_count() == POOL_SIZE - 2
    prefix = env.model.expected_offer_prefix()
    assert len(prefix) == 2

    idle = await env.cycle(reset=0, allocate_count=0)
    _assert_offer(idle, prefix)
    assert idle.step.window_count_before == 2
    assert idle.step.refilled_slots == ()
    _assert_conservation(env)

    a1 = await env.allocate(1)
    _assert_offer(a1, prefix)
    assert a1.step.window_count_before == 2
    assert a1.accepted_slots == prefix[:1]
    assert env.model.window_count == 1
    assert env.model.held_mask.bit_count() == POOL_SIZE - 1
    _assert_conservation(env)

    # Release all held slots in one legal cycle; only 3 slots may refill into
    # the window (ALLOC_WIDTH), leaving a partial window with held_mask == 0.
    prefix_before_release = env.model.expected_offer_prefix()
    held_slots = tuple(
        slot for slot in range(POOL_SIZE) if (env.model.held_mask >> slot) & 1
    )
    assert len(held_slots) == POOL_SIZE - 1
    rel = await env.cycle(reset=0, allocate_count=0, release=held_slots)
    _assert_offer(rel, prefix_before_release)
    assert rel.step.released_slots == held_slots
    assert rel.step.refilled_slots == (0, 1, 2)
    assert env.model.held_mask == 0
    assert env.model.window_count == 4
    assert env.model.window_count < WINDOW_SIZE
    _assert_conservation(env)

    # Active reset from a partial window with no held slots.
    rst_partial = await env.reset(hold_cycles=2)
    _assert_offer(rst_partial, (0, 1, 2))
    assert env.model.window == [0, 1, 2, 3, 4, 5]
    assert env.model.window_count == WINDOW_SIZE
    assert env.model.held_mask == 0
    assert env.model.reserved_mask == INITIAL_RESERVED
    _assert_conservation(env)

    # Build a full window with no held slots: allocate 3 then release them.
    a3 = await env.allocate(3)
    _assert_offer(a3, (0, 1, 2))
    assert a3.accepted_slots == (0, 1, 2)
    assert env.model.held_mask == 0x7
    assert env.model.window_count == 3
    prefix_before_release = env.model.expected_offer_prefix()
    rel2 = await env.cycle(reset=0, allocate_count=0, release=(0, 1, 2))
    _assert_offer(rel2, prefix_before_release)
    assert rel2.step.released_slots == (0, 1, 2)
    assert rel2.step.refilled_slots == (0, 1, 2)
    assert env.model.held_mask == 0
    assert env.model.window_count == WINDOW_SIZE
    _assert_conservation(env)

    # Active reset from a full window with no held slots.
    rst_full = await env.reset(hold_cycles=2)
    _assert_offer(rst_full, (0, 1, 2))
    assert env.model.window == [0, 1, 2, 3, 4, 5]
    assert env.model.window_count == WINDOW_SIZE
    assert env.model.held_mask == 0
    assert env.model.reserved_mask == INITIAL_RESERVED
    _assert_conservation(env)

    summary = await env.finish(timeout_cycles=8, observe_cycles=0)
    assert summary["outstanding"] == 0
    assert summary["cancelled"] == 0
