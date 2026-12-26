"""Environment facility positive/negative self-checks (no DUT scenario credit).

These tests exercise the real env fixture, per-cycle monitor capture, Toffee
Scoreboard comparison, obligation settlement, and local auxiliary coverage
sampling.  Legal controls pass; single-error controls fail at the promised
comparison/validation checkpoint while the overall self-check stays PASS.
"""

import pytest

from toffee import ScoreboardMismatch

from transactions import FtqPtr, QueryRequest, RobIdx, SqPtr, StoreRequest


def _make_query():
    return QueryRequest(
        rob_idx=RobIdx(0, 5, 0),
        paddr=0x1000,
        sq_idx=SqPtr(0, 0, 3),
        data_valid=1,
        mask=0x000F,
        is_rvc=0,
        ftq_ptr=FtqPtr(0, 1),
        ftq_offset=2,
    )


def _make_store():
    return StoreRequest(
        rob_idx=RobIdx(0, 1, 0),
        ftq_ptr=FtqPtr(0, 2),
        ftq_offset=3,
        is_rvc=1,
        tlb_miss=0,
        paddr=0x1000,
        mask=0x000F,
        wlineflag=0,
    )


def _expected_rollback(query: QueryRequest, store: StoreRequest) -> dict:
    return {
        "valid": 1,
        "ftqIdx_flag": query.ftq_ptr.flag,
        "ftqIdx_value": query.ftq_ptr.value,
        "ftqOffset": query.ftq_offset,
        "isRVC": query.is_rvc,
        "robIdx_flag": query.rob_idx.flag,
        "robIdx_value": query.rob_idx.value,
        "robIdx_isFormer": query.rob_idx.isFormer,
        "stFtqIdx_flag": store.ftq_ptr.flag,
        "stFtqIdx_value": store.ftq_ptr.value,
        "stFtqOffset": store.ftq_offset,
        "stIsRVC": store.is_rvc,
    }


def _expected_mdp_train(query: QueryRequest, store: StoreRequest) -> dict:
    return {
        "valid": 1,
        "ftqIdx_value": query.ftq_ptr.value,
        "ftqOffset": query.ftq_offset,
        "isRVC": query.is_rvc,
        "stFtqIdx_value": store.ftq_ptr.value,
        "stFtqOffset": store.ftq_offset,
        "stIsRVC": store.is_rvc,
    }


async def _run_legal_rollback(env):
    """Run one legal query + store probe and return the observed snapshot."""

    await env.reset()
    await env.set_st_addr_ready_sq_ptr(SqPtr(0, 0, 0))
    await env.expect_no_rollback(2)
    query = _make_query()
    store = _make_store()
    query_result = await env.offer_query(0, query)
    assert query_result.accepted is True
    assert query_result.wait_cycles == 1
    await env.wait_cycles(3)
    await env.send_store(0, store)
    snapshot = await env.receive_rollback(0, timeout_cycles=12)
    assert snapshot.rollback[0].valid == 1
    assert snapshot.rollback[1].valid == 0
    assert snapshot.mdp_train.valid == 1
    return query, store, snapshot


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_legal_rollback_sampling_comparison_and_completion(env):
    query, store, snapshot = await _run_legal_rollback(env)
    env.checker.check_rollback(
        0, _expected_rollback(query, store), snapshot.rollback[0]
    )
    env.checker.check_rollback(1, None, snapshot.rollback[1])
    mdp_snapshot = await env.receive_mdp_train(timeout_cycles=12)
    assert mdp_snapshot.tick == snapshot.tick
    env.checker.check_mdp_train(
        _expected_mdp_train(query, store), mdp_snapshot.mdp_train
    )
    status = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert status.observed_rollbacks == 1
    assert status.checked_rollbacks == 1
    assert status.observed_mdp_train == 1
    assert status.checked_mdp_train == 1
    assert status.scoreboard.checked >= 4
    assert status.scoreboard.failed == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_single_error_expected_fields_rejected(env):
    query, store, snapshot = await _run_legal_rollback(env)
    # Single wrong rollback field must fail at the Scoreboard comparison point.
    wrong_rollback = _expected_rollback(query, store)
    wrong_rollback["robIdx_value"] ^= 1
    with pytest.raises(ScoreboardMismatch) as rollback_error:
        env.checker.check_rollback(0, wrong_rollback, snapshot.rollback[0])
    assert "robIdx_value" in str(rollback_error.value)
    assert env.checker.scoreboard.status.failed == 1
    # Single wrong mdpTrain field must also be rejected.
    wrong_mdp = _expected_mdp_train(query, store)
    wrong_mdp["ftqIdx_value"] ^= 1
    with pytest.raises(ScoreboardMismatch) as mdp_error:
        env.checker.check_mdp_train(wrong_mdp, snapshot.mdp_train)
    assert "ftqIdx_value" in str(mdp_error.value)
    assert env.checker.scoreboard.status.failed == 2
    # Settle the obligations with the correct independent expectations.
    env.checker.check_rollback(
        0, _expected_rollback(query, store), snapshot.rollback[0]
    )
    env.checker.check_rollback(1, None, snapshot.rollback[1])
    env.checker.check_mdp_train(
        _expected_mdp_train(query, store), snapshot.mdp_train
    )
    status = await env.finish(timeout_cycles=20, observe_cycles=1)
    assert status.checked_rollbacks == 1
    assert status.checked_mdp_train == 1
    assert status.scoreboard.failed == 2


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_missing_fields_and_unchecked_obligation_rejected(env):
    query, store, snapshot = await _run_legal_rollback(env)
    missing = _expected_rollback(query, store)
    del missing["robIdx_value"]
    with pytest.raises(ValueError, match="missing"):
        env.checker.check_rollback(0, missing, snapshot.rollback[0])
    extra = _expected_rollback(query, store)
    extra["bogus"] = 0
    with pytest.raises(ValueError, match="extra"):
        env.checker.check_rollback(0, extra, snapshot.rollback[0])
    # The completion path must reject an observed valid rollback that was not
    # explicitly checked, without resetting or inventing responses.
    with pytest.raises(AssertionError, match="unchecked valid rollback"):
        await env.finish(timeout_cycles=20, observe_cycles=0)
    env.checker.check_rollback(
        0, _expected_rollback(query, store), snapshot.rollback[0]
    )
    env.checker.check_rollback(1, None, snapshot.rollback[1])
    env.checker.check_mdp_train(
        _expected_mdp_train(query, store), snapshot.mdp_train
    )
    status = await env.finish(timeout_cycles=20, observe_cycles=1)
    assert status.checked_rollbacks == 1
    assert status.checked_mdp_train == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_aux_coverage_sampling_isolated(env):
    assert env.coverage is not None
    before = env.coverage.report()
    assert all(group["samples"] == 0 for group in before.values())
    pass_sample = env.coverage.sample_aux_catalog(consistent=True)
    fail_sample = env.coverage.sample_aux_catalog(consistent=False)
    assert pass_sample is not None and fail_sample is not None
    after = env.coverage.report()
    aux = after["AUX-COVERAGE-SELFCHECK"]
    assert aux["samples"] == 2
    assert aux["coverage"] == 100.0
    for group_id in env.coverage.groups:
        assert after[group_id]["samples"] == 0
