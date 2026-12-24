"""Environment facility self-check for the Rob transaction environment.

These cases exercise the real DUT through the environment's public transaction
methods: reset, offer/hold, complete, first-valid commit snapshot and resource
release.  The negative controls verify that the checker rejects a wrong
acceptance expectation and a wrong commit identity at the promised comparison
point.  Facility self-check is not DUT functional credit.
"""

import pytest
from toffee import ScoreboardMismatch

from suites.backend.ctrl.testbenches.rob.checker import expected_accept, expected_commit
from suites.backend.ctrl.testbenches.rob.transactions import EnqRequest, Writeback


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_env_accept_complete_commit(rob__env):
    env = rob__env
    await env.reset()
    request = EnqRequest(lane=0, rob_idx=0, first_uop=1, former_num_wb=1)

    accept = await env.offer(request)
    env.checker.check_accept(
        expected=expected_accept(empty_rob=True),
        actual=accept,
    )

    await env.complete(Writeback(rob_idx=0, lane=0, is_former=1))
    commit = await env.receive_commit()
    env.checker.check_commit_identity(
        expected=expected_commit(rob_idx=0),
        actual=commit,
    )

    result = await env.finish()
    assert result["accepted"] == 1
    assert result["completed"] == 1
    assert result["committed"] == 1
    assert result["outstanding"] == 0


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_env_checker_rejects_wrong_acceptance(rob__env):
    env = rob__env
    await env.reset()
    actual = env.sample_accept()
    with pytest.raises(ScoreboardMismatch):
        env.checker.check_accept(
            expected=expected_accept(empty_rob=False),
            actual=actual,
        )


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_env_checker_rejects_wrong_commit_identity(rob__env):
    env = rob__env
    await env.reset()
    request = EnqRequest(lane=0, rob_idx=0, first_uop=1, former_num_wb=1)
    await env.offer(request)
    await env.complete(Writeback(rob_idx=0, lane=0, is_former=1))
    commit = await env.receive_commit()
    with pytest.raises(ScoreboardMismatch):
        env.checker.check_commit_identity(
            expected=expected_commit(rob_idx=1),
            actual=commit,
        )
