"""Single-error controls for sampling, comparison and completion checkpoints.

Every negative control injects exactly one fault at a named layer and expects
the environment's real checkpoint to reject it; the positive controls live in
test_env_fixture.py.  The selftest process itself must PASS because each
expected exception is caught and its checkpoint evidence asserted.
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from transactions import CycleInput, S1Meta, S2Response, S3Output


LEGAL_META = S1Meta(bank_offset=0, fu_op_type=0x06)
LEGAL_RESPONSE = S2Response(dcache=0x112233445566778899AABBCCDDEEFF00)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_wrong_expected_field_detected_at_scoreboard(env, monkeypatch):
    """Injected expected field corruption is rejected at the S3 comparison."""
    import checker as checker_module

    await env.reset()
    original_extend = checker_module.extend_data

    def corrupted_extend(shift_data, fu_op_type, fp_wen):
        return original_extend(shift_data, fu_op_type, fp_wen) ^ 1

    monkeypatch.setattr(checker_module, "extend_data", corrupted_extend)
    with pytest.raises(ScoreboardMismatch) as caught:
        await env.offer(LEGAL_META, LEGAL_RESPONSE)
    assert env.checker.accepted == 1
    assert env.checker.compared == 1
    assert env.checker.failed == 1
    assert env.checker.outstanding == 0
    assert env.checker.first_failure is caught.value
    record = env.checker.history[-1]
    assert record.passed is False
    assert record.expected.shift_and_ext_data != record.actual.shift_and_ext_data


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_wrong_observed_field_detected_at_scoreboard(env):
    """Injected corruption of the sampled S3 snapshot is rejected at compare."""
    await env.reset()
    original = env.checker.on_snapshot
    corrupted = {"done": False}

    def corrupt_observed_snapshot(snapshot):
        if not corrupted["done"] and env.checker.s3_valid:
            corrupted["done"] = True
            snapshot = replace(
                snapshot,
                s3_output=S3Output(
                    shift_data=snapshot.s3_output.shift_data ^ 0x100,
                    shift_and_ext_data=snapshot.s3_output.shift_and_ext_data,
                ),
            )
        original(snapshot)

    env.checker.on_snapshot = corrupt_observed_snapshot
    with pytest.raises(ScoreboardMismatch) as caught:
        await env.offer(LEGAL_META, LEGAL_RESPONSE)
    assert corrupted["done"] is True
    assert env.checker.accepted == 1
    assert env.checker.compared == 1
    assert env.checker.failed == 1
    assert env.checker.first_failure is caught.value
    record = env.checker.history[-1]
    assert record.passed is False
    assert record.actual.shift_data != record.expected.shift_data


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_wrong_identity_detected_at_compare(env):
    """A corrupted in-flight transaction identity fails at the S3 comparison."""
    await env.reset()
    await env.run_schedule([CycleInput(s1_meta=LEGAL_META)])
    assert env.checker.s2_valid is True
    assert env.checker.s2_meta == LEGAL_META
    assert env.checker.accepted == 1
    env.checker.s2_meta = replace(env.checker.s2_meta, bank_offset=3)
    with pytest.raises(ScoreboardMismatch) as caught:
        await env.run_schedule(
            [CycleInput(s2_response=LEGAL_RESPONSE), CycleInput()]
        )
    assert env.checker.accepted == 1
    assert env.checker.compared == 1
    assert env.checker.failed == 1
    assert env.checker.outstanding == 0
    assert env.checker.first_failure is caught.value
    record = env.checker.history[-1]
    assert record.passed is False
    assert record.meta.bank_offset == 3
    assert record.expected.shift_data != record.actual.shift_data


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_dropped_response_detected_by_compare(env):
    """Dropping the monitor snapshot carrying the S2 response is detected."""
    await env.reset()
    original = env.checker.on_snapshot
    dropped = {"done": False}

    def drop_response_snapshot(snapshot):
        if not dropped["done"] and snapshot.s2_response != S2Response.idle():
            dropped["done"] = True
            return
        original(snapshot)

    env.checker.on_snapshot = drop_response_snapshot
    with pytest.raises(ScoreboardMismatch) as caught:
        await env.offer(LEGAL_META, LEGAL_RESPONSE)
        await env.finish(timeout_cycles=4, observe_cycles=2)
    assert dropped["done"] is True
    assert env.checker.accepted == 1
    assert env.checker.compared == 1
    assert env.checker.failed == 1
    assert env.checker.outstanding == 0
    assert env.checker.first_failure is caught.value
    record = env.checker.history[-1]
    assert record.passed is False
    assert record.expected.shift_data == 0
    assert record.actual.shift_data == LEGAL_RESPONSE.dcache


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_duplicate_response_snapshot_rejected_once(env):
    """A duplicated same-edge snapshot is rejected without double counting."""
    await env.reset()
    original = env.checker.on_snapshot
    duplicated = {"done": False}

    def duplicate_after_compare(snapshot):
        original(snapshot)
        if not duplicated["done"] and env.checker.compared >= 1:
            duplicated["done"] = True
            original(snapshot)

    env.checker.on_snapshot = duplicate_after_compare
    with pytest.raises(AssertionError, match="not increasing") as caught:
        await env.offer(LEGAL_META, LEGAL_RESPONSE)
    assert duplicated["done"] is True
    assert env.checker.accepted == 1
    assert env.checker.compared == 1
    assert env.checker.failed == 0
    assert env.checker.outstanding == 0
    assert "not increasing" in str(caught.value)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_zero_acceptance_rejected_at_finish(env):
    """An exercised window with zero accepted transactions fails completion."""
    await env.reset()
    with pytest.raises(AssertionError, match="required at least 1 accepted") as caught:
        await env.finish(timeout_cycles=2, observe_cycles=1, min_accepted=1)
    assert env.checker.accepted == 0
    assert env.checker.compared == 0
    assert env.checker.outstanding == 0
    assert "observed 0" in str(caught.value)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_accepted_but_incomplete_fails_then_settles(env):
    """An accepted obligation fails bounded finish, then idle tails settle it."""
    await env.reset()
    await env.run_schedule([CycleInput(s1_meta=LEGAL_META)])
    assert env.checker.accepted == 1
    assert env.checker.compared == 0
    assert env.checker.outstanding == 1
    with pytest.raises(
        AssertionError, match="finish timed out with unsettled accepted transactions"
    ) as caught:
        await env.finish(timeout_cycles=0, observe_cycles=0)
    assert env.checker.outstanding == 1
    assert "outstanding=1" in str(caught.value)
    # Autonomously settle with only idle tail cycles (no reset/fake response).
    await env.finish(timeout_cycles=4, observe_cycles=2)
    assert env.checker.accepted == 1
    assert env.checker.compared == 1
    assert env.checker.passed == 1
    assert env.checker.failed == 0
    assert env.checker.outstanding == 0
