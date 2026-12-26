"""Real-DUT basic transaction API cases for BitMapFreeList.

Each case exercises the stable transaction API explicitly (launch -> accept ->
response -> complete) on the registered native BitMapFreeList DUT and compares
the same-edge candidate snapshot against fixed independent expected snapshots
from verification specification §9 (A-RESET-INIT, A-ALLOC-COUNT0/1/2/3,
A-REFILL-NEXT).  Expected values never read DUT outputs or internals.

These nodes are marked ``api`` and tagged with their declared verification
scenario IDs.  BMF-CONTRACT remains open and every oracle is inferred, so a
PASS here is a basic API functional result, not hardware acceptance.
"""

import pytest

from transactions import (
    CandidateSnapshot,
    CycleRequest,
    TransactionStage,
)

INITIAL = CandidateSnapshot(
    allocate_slots=(0, 1, 2),
    can_allocate=(True, True, True),
)
NEXT_AFTER_COUNT1 = CandidateSnapshot(
    allocate_slots=(1, 2, 3),
    can_allocate=(True, True, True),
)
NEXT_AFTER_COUNT2 = CandidateSnapshot(
    allocate_slots=(2, 3, 4),
    can_allocate=(True, True, True),
)
NEXT_AFTER_COUNT3 = CandidateSnapshot(
    allocate_slots=(3, 4, 5),
    can_allocate=(True, True, True),
)
EMPTY_WINDOW = CandidateSnapshot(
    allocate_slots=(0, 0, 0),
    can_allocate=(False, False, False),
)
REFILLED_SLOT6 = CandidateSnapshot(
    allocate_slots=(6, 0, 0),
    can_allocate=(True, False, False),
)


async def _reset_to_initial(env):
    """Release reset from the legal idle bitmap and check the initial window."""
    assert_obs, release_obs = await env.reset(expected=INITIAL)
    assert assert_obs.reset is True
    assert release_obs.reset is False
    assert assert_obs.tick < release_obs.tick
    assert "RISING_STABLE" in release_obs.phase
    assert release_obs.request == CycleRequest(0x3F, 0)
    assert release_obs.outputs.comparison_key() == INITIAL.comparison_key()
    return assert_obs, release_obs


async def _execute_cycle(
    env,
    request,
    expected,
    *,
    valid_prefix_len=None,
    reserved_mask=None,
    allocated_mask=None,
):
    """Run one explicit launch/accept/response/complete transaction cycle."""
    transaction = env.launch(
        request,
        valid_prefix_len=valid_prefix_len,
        reserved_mask=reserved_mask,
        allocated_mask=allocated_mask,
    )
    assert transaction.stage is TransactionStage.LAUNCHED
    assert env.pending_transaction is transaction
    assert transaction.launched and not transaction.accepted
    assert not transaction.responded and not transaction.completed

    observation = await env.accept(transaction)
    assert transaction.stage is TransactionStage.ACCEPTED
    assert transaction.accepted and not transaction.responded
    assert env.pending_transaction is None
    assert observation.reset is False
    assert observation.request == transaction.request
    assert transaction.accepted_tick == observation.tick
    assert transaction.accepted_phase == observation.phase

    response = env.response(transaction)
    assert transaction.stage is TransactionStage.RESPONDED
    assert response is observation.outputs

    env.complete(transaction, expected)
    assert transaction.stage is TransactionStage.COMPLETED
    assert transaction.completed
    assert transaction.expected == expected
    assert transaction.completed_tick == observation.tick
    return observation


def _finish_settled(env, expected_accepts: int):
    """Bounded finish: every accepted cycle compared and every transaction completed."""
    status = env.finish()
    assert status["requests_accepted"] == expected_accepts
    assert status["cycles_checked"] == expected_accepts
    assert status["snapshots_compared"] == expected_accepts
    assert all(transaction.completed for transaction in env.transactions)
    return status


@pytest.mark.api
@pytest.mark.scenario("S-RESET-INIT")
async def test_api_a_reset_init(env):
    """A-RESET-INIT: reset release restores the fixed [0..5] window prefix."""
    assert_obs, release_obs = await _reset_to_initial(env)
    assert assert_obs.outputs.can_allocate == (True, True, True)
    assert release_obs.outputs.valid_slots == (0, 1, 2)
    status = _finish_settled(env, expected_accepts=2)
    assert status["last_phase"] == "XPhase.RISING_STABLE"


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-COUNT0")
async def test_api_a_alloc_count0(env):
    """A-ALLOC-COUNT0: count=0 consumes nothing across consecutive cycles."""
    await _reset_to_initial(env)
    first = await _execute_cycle(
        env,
        CycleRequest(0x3F, 0),
        INITIAL,
        valid_prefix_len=3,
        reserved_mask=0x3F,
        allocated_mask=0,
    )
    second = await _execute_cycle(
        env,
        CycleRequest(0x3F, 0),
        INITIAL,
        valid_prefix_len=3,
        reserved_mask=0x3F,
        allocated_mask=0,
    )
    assert first.outputs.valid_slots == (0, 1, 2)
    assert second.outputs.valid_slots == (0, 1, 2)
    assert second.tick > first.tick
    _finish_settled(env, expected_accepts=4)


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-COUNT1")
async def test_api_a_alloc_count1(env):
    """A-ALLOC-COUNT1: confirming prefix position 0 advances the head by one."""
    await _reset_to_initial(env)
    confirm = await _execute_cycle(
        env,
        CycleRequest(0x3F, 1),
        INITIAL,
        valid_prefix_len=3,
        reserved_mask=0x3F,
        allocated_mask=0,
    )
    assert confirm.outputs.valid_slots == (0, 1, 2)

    advanced = await _execute_cycle(
        env,
        CycleRequest(0x3E, 0),
        NEXT_AFTER_COUNT1,
        valid_prefix_len=3,
        reserved_mask=0x3E,
        allocated_mask=0x1,
    )
    assert advanced.outputs.valid_slots == (1, 2, 3)
    assert 0 not in advanced.outputs.valid_slots
    _finish_settled(env, expected_accepts=4)


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-COUNT2")
async def test_api_a_alloc_count2(env):
    """A-ALLOC-COUNT2: confirming prefix positions 0..1 advances the head by two."""
    await _reset_to_initial(env)
    confirm = await _execute_cycle(
        env,
        CycleRequest(0x3F, 2),
        INITIAL,
        valid_prefix_len=3,
        reserved_mask=0x3F,
        allocated_mask=0,
    )
    assert confirm.outputs.valid_slots == (0, 1, 2)

    advanced = await _execute_cycle(
        env,
        CycleRequest(0x3C, 0),
        NEXT_AFTER_COUNT2,
        valid_prefix_len=3,
        reserved_mask=0x3C,
        allocated_mask=0x3,
    )
    assert advanced.outputs.valid_slots == (2, 3, 4)
    assert 0 not in advanced.outputs.valid_slots
    assert 1 not in advanced.outputs.valid_slots
    _finish_settled(env, expected_accepts=4)


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-COUNT3")
async def test_api_a_alloc_count3(env):
    """A-ALLOC-COUNT3: full-width 3-slot confirmation empties the initial window."""
    await _reset_to_initial(env)
    confirm = await _execute_cycle(
        env,
        CycleRequest(0x3F, 3),
        INITIAL,
        valid_prefix_len=3,
        reserved_mask=0x3F,
        allocated_mask=0,
    )
    assert confirm.outputs.valid_slots == (0, 1, 2)

    remaining = await _execute_cycle(
        env,
        CycleRequest(0x38, 0),
        NEXT_AFTER_COUNT3,
        valid_prefix_len=3,
        reserved_mask=0x38,
        allocated_mask=0x7,
    )
    assert remaining.outputs.valid_slots == (3, 4, 5)

    drained = await _execute_cycle(
        env,
        CycleRequest(0x38, 3),
        NEXT_AFTER_COUNT3,
        valid_prefix_len=3,
        reserved_mask=0x38,
        allocated_mask=0x7,
    )
    assert drained.outputs.valid_slots == (3, 4, 5)

    empty = await _execute_cycle(
        env,
        CycleRequest(0x00, 0),
        EMPTY_WINDOW,
        valid_prefix_len=0,
        reserved_mask=0,
        allocated_mask=0x3F,
    )
    assert empty.outputs.valid_prefix_len == 0
    _finish_settled(env, expected_accepts=6)


@pytest.mark.api
@pytest.mark.scenario("S-REFILL-NEXT-CYCLE")
async def test_api_a_refill_next(env):
    """A-REFILL-NEXT: released slot 6 is not visible same-edge, only next cycle."""
    await _reset_to_initial(env)
    await _execute_cycle(
        env,
        CycleRequest(0x3F, 3),
        INITIAL,
        valid_prefix_len=3,
        reserved_mask=0x3F,
        allocated_mask=0,
    )
    await _execute_cycle(
        env,
        CycleRequest(0x38, 3),
        NEXT_AFTER_COUNT3,
        valid_prefix_len=3,
        reserved_mask=0x38,
        allocated_mask=0x7,
    )
    drained = await _execute_cycle(
        env,
        CycleRequest(0x00, 0),
        EMPTY_WINDOW,
        valid_prefix_len=0,
        reserved_mask=0,
        allocated_mask=0x3F,
    )
    assert drained.outputs.valid_prefix_len == 0

    release = await _execute_cycle(
        env,
        CycleRequest(0x40, 0),
        EMPTY_WINDOW,
        valid_prefix_len=0,
        reserved_mask=0,
        allocated_mask=0x3F,
    )
    assert release.outputs.valid_prefix_len == 0

    visible = await _execute_cycle(
        env,
        CycleRequest(0x40, 0),
        REFILLED_SLOT6,
        valid_prefix_len=1,
        reserved_mask=0x40,
        allocated_mask=0x3F,
    )
    assert visible.outputs.valid_prefix_len == 1
    assert visible.outputs.valid_slots == (6,)

    settle = await _execute_cycle(
        env,
        CycleRequest(0x40, 1),
        REFILLED_SLOT6,
        valid_prefix_len=1,
        reserved_mask=0x40,
        allocated_mask=0x3F,
    )
    assert settle.outputs.valid_slots == (6,)

    final = await _execute_cycle(
        env,
        CycleRequest(0x00, 0),
        EMPTY_WINDOW,
        valid_prefix_len=0,
        reserved_mask=0,
        allocated_mask=0x7F,
    )
    assert final.outputs.valid_prefix_len == 0
    _finish_settled(env, expected_accepts=9)
