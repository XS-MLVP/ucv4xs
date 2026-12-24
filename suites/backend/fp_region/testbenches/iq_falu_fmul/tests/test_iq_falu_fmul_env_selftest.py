"""Environment self-check: fixture lifecycle, same-edge snapshot and checker chain.

These are facility self-checks (``envcheck``); they do not count as DUT
functional credit.  The positive case compares a real observation against an
expectation taken from the accepted reset contract, and the negative control
shows the independent checker rejects a deliberately wrong expectation and a
tampered observation in the promised comparison point.
"""

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul.checker import CheckMismatch, IssueQueueFaluFmulChecker, StatusExpectation


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_fixture_lifecycle(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    assert env.execution is not None
    assert env.driver is not None
    assert env.monitor is not None
    assert env.coverage_model is not None
    assert env.checker is not None
    # The single driver owns all driven pins and the backend owns the clock.
    import suites.backend.fp_region.testbenches.iq_falu_fmul.env as envmod

    actual = envmod.actual_pin_map(env.dut)
    expected_inputs = [
        name for name, (_, is_output) in actual.items()
        if not is_output and name != envmod.BACKEND_CLOCK
    ]
    leaves = dict(env.driver.inputs.leaves())
    assert len(leaves) == len(expected_inputs)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_same_edge_snapshot_after_reset(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    await env.reset()
    snapshots = await env.collect(3)
    assert snapshots, "monitor captured no rising-edge snapshot"

    last = snapshots[-1]
    inputs = last.inputs_plain()
    outputs = last.outputs_plain()
    assert inputs["reset"] == 0
    assert set(outputs) >= {"validNum", "canAccept", "busyTable", "deq"}
    assert set(outputs["deq"]) >= {"valid", "fuType", "robIdx_value", "psrc"}

    # Independent expectation from the accepted R-RESET contract.
    env.checker.check_status(
        last,
        StatusExpectation(valid_num=0, can_accept=1, busytable_valid=0),
        context="post-reset-status",
    )
    env.checker.check_deq(last, 0, context="post-reset-deq")
    assert env.checker.history[-1][1] == "PASS"


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_rejects_wrong_expectation(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    await env.reset()
    snapshots = await env.collect(3)
    assert snapshots
    last = snapshots[-1]
    actual = {
        "validNum": last.outputs_plain()["validNum"],
        "canAccept": last.outputs_plain()["canAccept"],
        "busytableValid": last.outputs_plain()["busyTable"]["valid"],
    }

    with pytest.raises(CheckMismatch):
        env.checker.compare_status(
            actual,
            StatusExpectation(valid_num=1, can_accept=1, busytable_valid=0),
            context="negative-wrong-expected",
        )
    assert env.checker.history[-1][1] == "FAIL"

    tampered = dict(actual)
    tampered["canAccept"] = 0 if int(actual["canAccept"]) != 0 else 1
    with pytest.raises(CheckMismatch):
        env.checker.compare_status(
            tampered,
            StatusExpectation(valid_num=actual["validNum"], can_accept=1,
                              busytable_valid=actual["busytableValid"]),
            context="negative-wrong-observation",
        )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_rejects_wrong_deq(iq_falu_fmul__env):
    env = iq_falu_fmul__env
    await env.reset()
    snapshots = await env.collect(3)
    assert snapshots
    actual = snapshots[-1].outputs_plain()["deq"]

    with pytest.raises(CheckMismatch):
        env.checker.compare_deq(
            actual,
            expected_valid=1,
            expected_identity={"fuType": 0},
            context="negative-wrong-deq",
        )

    checker = IssueQueueFaluFmulChecker()
    assert checker.checks == 0
