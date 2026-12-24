"""Positive and single-error self-checks for the IssueQueueVstd environment.

These checks verify the interaction and comparison chain only: the real reset
leaves the queue empty, every advance records one immutable snapshot, the
checker accepts a matching independent expectation, and a single wrong field,
wrong capacity or retained checker failure is recognised at the intended
comparison/completion point. They are not DUT functional scenarios.
"""

import pytest

from toffee import ScoreboardMismatch

from suites.backend.vec_region.testbenches.iq_vstd.checker import IssueChecker
from suites.backend.vec_region.testbenches.iq_vstd.transactions import IssueView, Observation, Uop


def _observation(issue_fields, capacity=1, tick=0):
    return Observation(tick=tick, issue=IssueView(dict(issue_fields)), capacity=capacity)


def _uop():
    return Uop(
        fuType=0x11,
        opcode=0x22,
        src12Rev=1,
        uopIdx=3,
        latency=2,
        robIdx_flag=1,
        robIdx_value=0x2A,
        chanelIdx=1,
        psrc=7,
        pdest=9,
        sqIdx_value=5,
    )


@pytest.mark.selftest
def test_checker_accepts_matching_identity():
    uop = _uop()
    checker = IssueChecker()
    checker.check_issue_uop(uop, _observation(dict(uop.issue_identity(), valid=1)))
    assert checker.statuses["issue"].passed == 1
    assert checker.statuses["issue"].failed == 0


@pytest.mark.selftest
def test_checker_rejects_wrong_identity_field():
    uop = _uop()
    actual = dict(uop.issue_identity(), valid=1)
    actual["robIdx_value"] ^= 0x1
    checker = IssueChecker()
    with pytest.raises(ScoreboardMismatch):
        checker.check_issue_uop(uop, _observation(actual))
    assert checker.statuses["issue"].failed == 1
    assert "robIdx_value" in str(checker.statuses["issue"].first_failure)


@pytest.mark.selftest
def test_checker_rejects_wrong_capacity():
    checker = IssueChecker()
    with pytest.raises(ScoreboardMismatch):
        checker.check_capacity_value(1, _observation({}, capacity=0))
    assert checker.statuses["capacity"].failed == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_sampling_positive(iq_vstd__env):
    env = iq_vstd__env
    observation = await env.idle(1)
    assert observation.issue.valid == 0
    assert observation.capacity == 1
    env.check_capacity(1, observation)
    status = await env.finish()
    assert status["capacity"].failed == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_monitor_keeps_immutable_snapshots(iq_vstd__env):
    env = iq_vstd__env
    first = await env.idle(1)
    first_fields = dict(first.issue.fields)
    before = env.monitor.pending()
    second = await env.idle(1)
    assert second is not first
    assert first.issue.fields == first_fields
    assert env.monitor.pending() == before + 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_driver_clears_enqueue_after_accept(iq_vstd__env):
    env = iq_vstd__env
    uop = _uop()
    await env.offer(0, uop)
    assert env.bundle.snapshot("enq0")["valid"] == 0
    assert env.bundle.snapshot("enq1")["valid"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_completion_surfaces_retained_failure(iq_vstd__env):
    env = iq_vstd__env
    observation = await env.idle(1)
    with pytest.raises(ScoreboardMismatch):
        env.check_capacity(0, observation)
    with pytest.raises(AssertionError):
        await env.finish()
