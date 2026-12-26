"""Basic transaction API functional tests against the real LoadQueueRAW DUT.

Each case drives only the environment transaction API (no raw pin access),
derives its expected values from the input transaction history through
`expectations.py`, observes the first contract response instead of polling for
a matching value, and settles every observed valid obligation with
`env.finish`.  The criteria remain inferred candidates from
`docs/spec/verification/LoadQueueRAW.md` because no startup-confirmed producer
contract was supplied.
"""

import pytest

from expectations import (
    expected_mdp_train_none,
    expected_rollback_none,
    minimal_api_expectation,
)
from transactions import (
    minimal_query,
    minimal_sq_ptr,
    minimal_store,
)


def _check_quiet_snapshots(env, snapshots):
    """Require every snapshot in the bounded window to carry no valid output."""
    for snapshot in snapshots:
        env.checker.check_rollback(0, expected_rollback_none(), snapshot.rollback[0])
        env.checker.check_rollback(1, expected_rollback_none(), snapshot.rollback[1])
        env.checker.check_mdp_train(expected_mdp_train_none(), snapshot.mdp_train)


async def _prepare_query(env, query):
    """Reset, set the empty SQ pointer and accept `query` on lane 0."""
    reset_result = await env.reset()
    assert reset_result.reset_cycles == 6
    assert reset_result.warmup_cycles == 4
    sq_update = await env.set_st_addr_ready_sq_ptr(minimal_sq_ptr())
    assert sq_update.value == minimal_sq_ptr()
    idle_start = len(env.history)
    await env.wait_cycles(2)
    _check_quiet_snapshots(env, env.history[idle_start:])

    offer = await env.offer_query(0, query)
    assert offer.offered is True
    assert offer.accepted is True
    assert offer.offered_tick <= offer.accepted_tick
    assert offer.acceptance_snapshot_tick == offer.accepted_tick
    # Inferred CAM write latency (numWDelay=2) before a store can see the load.
    await env.wait_cycles(3)
    return query, offer


async def _prepare_minimal_transaction(env):
    return await _prepare_query(env, minimal_query())


async def _drive_store_expect_quiet(env, port, store, window=8):
    """Drive one Valid-only store and require a quiet bounded response window."""
    start = len(env.history)
    emission = await env.send_store(port, store)
    await env.wait_cycles(window)
    observed = env.history[start:]
    assert any(snapshot.tick == emission.emitted_tick for snapshot in observed)
    _check_quiet_snapshots(env, observed)
    return emission, observed


@pytest.mark.api
@pytest.mark.scenario("S-ALLOC-BASIC")
async def test_api_alloc_basic_minimal_query_and_store(env):
    """Minimal legal query handshake and matching store produce one rollback."""
    query, offer = await _prepare_minimal_transaction(env)
    store = minimal_store()
    expectation = minimal_api_expectation(query, store)

    emission = await env.send_store(0, store)
    assert emission.port == 0
    assert emission.emitted_tick > offer.accepted_tick

    snapshot = await env.receive_rollback(0, timeout_cycles=12)
    assert snapshot.tick >= emission.emitted_tick
    assert snapshot.rollback[0].valid == 1
    assert snapshot.rollback[1].valid == 0
    assert snapshot.mdp_train.valid == 1

    env.checker.check_rollback(0, expectation.rollback_port0, snapshot.rollback[0])
    env.checker.check_rollback(1, expectation.rollback_port1, snapshot.rollback[1])
    mdp_snapshot = await env.receive_mdp_train(timeout_cycles=12)
    assert mdp_snapshot.tick == snapshot.tick
    env.checker.check_mdp_train(expectation.mdp_train, mdp_snapshot.mdp_train)

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 1
    assert completion.checked_rollbacks == 1
    assert completion.observed_mdp_train == 1
    assert completion.checked_mdp_train == 1
    assert completion.scoreboard.failed == 0


@pytest.mark.api
@pytest.mark.scenario("S-ROLLBACK-NONE")
async def test_api_rollback_none_without_allocated_load(env):
    """With no allocated load, idle and store probes stay quiet on both ports."""
    await env.reset()
    await env.set_st_addr_ready_sq_ptr(minimal_sq_ptr())
    idle_start = len(env.history)
    await env.wait_cycles(4)
    _check_quiet_snapshots(env, env.history[idle_start:])

    await _drive_store_expect_quiet(env, 0, minimal_store())
    await _drive_store_expect_quiet(env, 1, minimal_store())

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 0
    assert completion.checked_rollbacks == 0
    assert completion.observed_mdp_train == 0
    assert completion.checked_mdp_train == 0
    assert completion.scoreboard.failed == 0


@pytest.mark.api
@pytest.mark.scenario("S-ADDR-MISMATCH")
async def test_api_addr_mismatch_store_no_rollback(env):
    """A store whose partial address differs from the load must not roll back."""
    query, offer = await _prepare_minimal_transaction(env)
    store = minimal_store(paddr=0x1010)
    assert (store.paddr >> 4) != (query.paddr >> 4)

    emission, _ = await _drive_store_expect_quiet(env, 0, store)
    assert emission.emitted_tick > offer.accepted_tick
    # Combined address-mismatch + disjoint-mask legal control: the conflict
    # term is (no_match, disjoint), so no rollback is expected.
    store_disjoint = minimal_store(paddr=0x1010, mask=0x00F0)
    assert (store_disjoint.paddr >> 4) != (query.paddr >> 4)
    assert (store_disjoint.mask & query.mask) == 0
    emission2, _ = await _drive_store_expect_quiet(env, 0, store_disjoint)
    assert emission2.emitted_tick > offer.accepted_tick

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 0
    assert completion.observed_mdp_train == 0
    assert completion.scoreboard.failed == 0


@pytest.mark.api
@pytest.mark.scenario("S-MASK-DISJOINT")
async def test_api_mask_disjoint_store_no_rollback(env):
    """A same-address store with a disjoint mask must not roll back."""
    query, offer = await _prepare_minimal_transaction(env)
    store = minimal_store(mask=0x00F0)
    assert (store.mask & query.mask) == 0

    emission, _ = await _drive_store_expect_quiet(env, 0, store)
    assert emission.emitted_tick > offer.accepted_tick

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 0
    assert completion.observed_mdp_train == 0
    assert completion.scoreboard.failed == 0


@pytest.mark.api
@pytest.mark.scenario("S-DATA-INVALID")
async def test_api_data_invalid_load_no_rollback(env):
    """A dataValid=0 load must not participate in violation detection."""
    query, offer = await _prepare_query(env, minimal_query(data_valid=0))
    store = minimal_store()

    emission, _ = await _drive_store_expect_quiet(env, 0, store)
    assert emission.emitted_tick > offer.accepted_tick

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 0
    assert completion.observed_mdp_train == 0
    assert completion.scoreboard.failed == 0
