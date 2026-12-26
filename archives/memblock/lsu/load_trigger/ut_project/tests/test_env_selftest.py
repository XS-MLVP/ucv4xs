"""Positive and negative self-checks for the MemTrigger environment.

These are infrastructure self-checks (selftest/envcheck), not DUT functional
scenario coverage.  Legal controls must pass through sampling, independent
comparison and completion; single-error controls must be identified at the
intended comparison/obligation boundary while the self-check itself passes.
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from checker import MemTriggerChecker
from coverage import MemTriggerCoverage
from env import MemTriggerEnv
from env.bundle import idle_input_values


def _scalar_match_request():
    request = idle_input_values()
    slot = request["csr"]["slots"][0]
    slot.update(
        {
            "matchType": 0,
            "select": 0,
            "timing": 0,
            "action": 1,
            "chain": 0,
            "load": 1,
            "tdata2": 0x20,
        }
    )
    request["csr"]["tEnableVec"] = (1, 0, 0, 0)
    request["loadStore"].update(
        {
            "vaddr": 0x20,
            "isVectorUnitStride": 0,
            "mask": 0,
            "isPrf": 0,
        }
    )
    return request


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_apply_compare_and_coverage(env):
    result = await env.apply(_scalar_match_request())
    assert result.checked is True
    assert result.passed is True
    assert result.open is False
    assert result.expected == 0x1
    assert result.actual == 0x1
    snapshot = env.last_snapshot
    assert snapshot.vaddr == 0x20
    assert snapshot.slots[0].match_type == 0
    assert snapshot.slots[0].action == 1
    assert snapshot.slots[0].enable == 1
    assert snapshot.trigger_action == 0x1
    summary = await env.finish()
    assert summary["ledger"]["offered"] == 1
    assert summary["ledger"]["accepted"] == 1
    assert summary["ledger"]["observed"] == 1
    assert summary["ledger"]["checked"] == 1
    assert summary["ledger"]["completed"] == 1

    auxiliary = MemTriggerCoverage(capture=False)
    assert auxiliary.sample_snapshot(snapshot, compared=False) is None
    samples = auxiliary.sample_snapshot(snapshot, compared=True)
    assert samples is not None
    assert samples["scalar"][0].point_bins["slot"] == ("slot_0",)
    assert samples["scalar"][0].point_bins["raw_hit"] == ("hit",)
    assert samples["action"][0].point_bins["observed_action"] == (
        "debug_mode_4h1",
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_rejects_output_and_input_mismatch(env):
    result = await env.apply(_scalar_match_request())
    assert result.passed
    snapshot = env.last_snapshot

    wrong_output = replace(snapshot, trigger_action=0xF)
    checker = MemTriggerChecker("selftest.wrong_output")
    with pytest.raises(ScoreboardMismatch):
        checker.check(wrong_output)
    assert checker.failed_count == 1

    bad_slot = replace(snapshot.slots[0], select=1)
    wrong_input = replace(snapshot, slots=(bad_slot,) + snapshot.slots[1:])
    checker2 = MemTriggerChecker("selftest.wrong_input")
    with pytest.raises(ScoreboardMismatch):
        checker2.check(wrong_input)
    assert checker2.failed_count == 1

    summary = await env.finish()
    assert summary["ledger"]["checked"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_driver_rejects_missing_field_and_finish_detects_unaccepted(env):
    with pytest.raises(ValueError, match="shape mismatch"):
        await env.apply({"csr": {}})
    assert env.ledger["offered"] == 1
    assert env.ledger["accepted"] == 0
    assert env.monitor.captured_count == 0
    with pytest.raises(AssertionError, match="were not accepted"):
        await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_finish_detects_unconsumed_observation(env):
    await env.input_driver.send(idle_input_values())
    assert env.monitor.captured_count == 1
    assert env.ledger["observed"] == 0
    with pytest.raises(AssertionError, match="monitor captured 1 snapshot"):
        await env.finish()
    transfer = await env.monitor.recv()
    assert transfer.value.trigger_action == 0xF


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_open_breakpoint_branch_not_counted_as_checked(env):
    request = _scalar_match_request()
    request["csr"]["slots"][0]["action"] = 0
    request["csr"]["triggerCanRaiseBpExp"] = 1
    result = await env.apply(request)
    assert result.open is True
    assert result.checked is False
    assert result.passed is False
    assert result.expected is None
    assert result.basis == "open"
    assert 0 <= result.actual <= 0xF
    summary = await env.finish()
    assert summary["ledger"]["open"] == 1
    assert summary["ledger"]["checked"] == 0
    auxiliary = MemTriggerCoverage(capture=False)
    assert auxiliary.sample_snapshot(env.last_snapshot, compared=False) is None


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_lifecycle_close_then_reuse(native_dut):
    first = MemTriggerEnv(native_dut)
    await first.start()
    await first.reset()
    first_summary = await first.finish()
    await first.close()
    assert first_summary["ledger"]["checked"] == 1
    second = MemTriggerEnv(native_dut)
    await second.start()
    await second.reset()
    second_summary = await second.finish()
    await second.close()
    assert second_summary["ledger"]["checked"] == 1
