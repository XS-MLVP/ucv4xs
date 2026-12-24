"""Positive/negative self-check of the environment sampling/comparison chain (8.7).

Legal controls must pass; a single injected error must be rejected at the field
where it was injected. These are infrastructure self-checks (``envcheck``); a
PASS here proves the sampling and comparison mechanism works, not that every DUT
functional requirement is correct.
"""

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv_1.env.checker import CheckerMismatch, IssueChecker

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _entry(**overrides):
    values = {
        "in_is0Next_valid": 1,
        "in_is0Next_bits_robIdx_flag": 0,
        "in_is0Next_bits_robIdx_value": 0x5,
        "in_is0Next_bits_robIdx_isFormer": 0,
        "in_is0Next_bits_latency": 0,
        "in_is0Next_bits_fpWen": 1,
        "in_is0Next_bits_pdest": 0x7,
        "in_is0Next_bits_fuType": 1,
    }
    values.update(overrides)
    return values


async def test_sampling_chain_observes_driven_uop(pipe_falu_fmul_fdiv_1__env):
    """Legal control: the driver reaches the DUT and the monitor sees its identity."""
    env = pipe_falu_fmul_fdiv_1__env
    await env.cycle(_entry())
    observed = []
    for _ in range(6):
        observed.append(await env.cycle())
    reached = [
        snap for snap in observed
        if snap.ex0_valid() == 1
        and snap.ex0_ctrl()["out_ex0_bits_ctrl_robIdx_value"] == 0x5
    ]
    assert reached, "monitor never observed the driven robIdx at the ex0 mirror"
    assert await env.finish() is True


def test_checker_accepts_matching_fields():
    checker = IssueChecker("positive_control")
    expected = {"a": 1, "b": 2, "c": 3}
    checker.check_fields(expected, dict(expected), label="legal")
    assert checker.status()["passed"] >= 3
    assert checker.status()["failed"] == 0


def test_checker_rejects_single_wrong_field_at_that_field():
    checker = IssueChecker("negative_control")
    expected = {"a": 1, "b": 3, "c": 5}
    actual = {"a": 1, "b": 2, "c": 5}
    with pytest.raises(CheckerMismatch) as info:
        checker.check_fields(expected, actual, label="single_error")
    # The comparison must fail on the injected field (b: 3 vs 2), not elsewhere.
    assert info.value.expected == 3
    assert info.value.actual == 2


def test_checker_rejects_missing_observation():
    checker = IssueChecker("missing_control")
    with pytest.raises(AssertionError):
        checker.check_fields({"absent": 0}, {"present": 0}, label="missing")


async def test_real_snapshot_comparison_positive_and_negative(pipe_falu_fmul_fdiv_1__env):
    env = pipe_falu_fmul_fdiv_1__env
    snapshot = await env.cycle()
    actual = dict(snapshot.ex0_ctrl())

    checker = IssueChecker("real_positive")
    checker.check_fields(actual, actual, label="real.ctrl")  # legal control passes

    bad = dict(actual)
    field = "out_ex0_bits_ctrl_latency"
    bad[field] = (actual[field] + 1) & 0x7
    with pytest.raises(CheckerMismatch) as info:
        IssueChecker("real_negative").check_fields(bad, actual, label="real.ctrl")
    assert info.value.expected == bad[field]
    assert info.value.actual == actual[field]


async def test_completion_does_not_mutate_state(pipe_falu_fmul_fdiv_1__env):
    """finish() only reports no outstanding work; it never resets or injects."""
    env = pipe_falu_fmul_fdiv_1__env
    before = await env.cycle()
    assert not getattr(env.driver, "has_outstanding", False)
    assert await env.finish() is True
    after = await env.cycle()
    assert after is not before
    assert after.ex0_valid() == 0


def test_check_ex0_identity_negative_when_not_valid():
    checker = IssueChecker("identity_control")
    snapshot = _FakeSnapshot(ex0_valid=0)
    with pytest.raises(AssertionError):
        checker.check_ex0_identity({"out_ex0_bits_ctrl_robIdx_value": 0}, snapshot)


class _FakeSnapshot:
    def __init__(self, ex0_valid):
        self._ex0_valid = ex0_valid

    def ex0_valid(self):
        return self._ex0_valid

    def ex0_ctrl(self):
        return {"out_ex0_bits_ctrl_robIdx_value": 0}
