"""Environment facility positive/negative self-checks (Stage 8.7).

These tests verify the transaction environment itself, not DUT functional credit:
the single-cycle driver, whole-channel sampling, the independent checker and the
bounded completion path. A legal control must pass; a single injected error must
be recognized at the specified checkpoint; the module as a whole must still PASS.
Every expected value is supplied by the test from the driven request, never read
back from the observed snapshot.
"""

import pytest

from suites.backend.ctrl.testbenches.redirect_generator.env import OutstandingTransactions, ResponseTimeout
from toffee import ScoreboardMismatch


def _exu(env, **over):
    """Build a complete EXU payload (all 28 declared fields, no zero-fill gaps)."""
    payload = {name: 0 for name in env.bundles.exu_redirect.keys()}
    payload["io_oldestExuRedirect_valid"] = 1
    for key, value in over.items():
        payload["io_oldestExuRedirect_bits_" + key] = value
    return payload


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_sampling_and_checker(redirect_generator__env):
    """Legal transaction: reset clears valid, a full snapshot is sampled, check passes."""
    env = redirect_generator__env
    reset_observations = await env.reset()
    assert reset_observations
    assert all(observation.valid == 0 for observation in reset_observations)

    request = _exu(
        env,
        pc=0x1234,
        target=0x5678,
        robIdx_value=9,
        robIdx_flag=1,
        taken=1,
        canTrain=1,
    )
    response = await env.offer(exu=request)

    # The monitor sampled the complete 29-port output channel at one phase.
    assert len(response.stage2.as_dict()) == 29
    assert response.valid == 1

    # Expected comes only from the driven request (independent of the snapshot).
    env.checker.check_fields(
        {
            "valid": 1,
            "pc": 0x1234,
            "target": 0x5678,
            "robIdx_value": 9,
            "robIdx_flag": 1,
            "taken": 1,
            "canTrain": 1,
            "isFromLoad": 0,
            "debugIsMemVio": 0,
        },
        response.stage2,
    )

    # The published response is the same snapshot the checker just examined.
    received = await env.receive(timeout_cycles=1)
    assert received.stage2.as_logical() == response.stage2.as_logical()

    await env.finish(observe_cycles=1, allow_pending=0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_negative_checker_rejects_wrong_field(redirect_generator__env):
    """One wrong expected field is rejected; the matching control still passes."""
    env = redirect_generator__env
    await env.reset()
    response = await env.offer(exu=_exu(env, pc=0x1234, robIdx_value=5))
    assert response.valid == 1

    with pytest.raises(ScoreboardMismatch) as excinfo:
        env.checker.check_fields({"pc": 0x1235}, response.stage2)
    assert getattr(excinfo.value, "expected", None) == 0x1235
    assert getattr(excinfo.value, "actual", None) == 0x1234

    # The same snapshot passes with the correct independently supplied value.
    env.checker.check_fields({"pc": 0x1234}, response.stage2)
    await env.receive(timeout_cycles=1)
    await env.finish(allow_pending=0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_negative_partial_drive_is_rejected(redirect_generator__env):
    """A partial active payload fails before advancing, not by zero-filling."""
    env = redirect_generator__env
    await env.reset()
    payload = _exu(env, pc=0x33)
    payload.pop("io_oldestExuRedirect_bits_target")
    with pytest.raises(ValueError) as excinfo:
        await env.offer(exu=payload)
    message = str(excinfo.value)
    assert "target" in message or "missing" in message.lower()
    await env.finish(allow_pending=0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_negative_finish_reports_unconsumed_response(redirect_generator__env):
    """finish() reports a pending published response instead of discarding it."""
    env = redirect_generator__env
    await env.reset()
    await env.offer(exu=_exu(env, pc=0x2222))
    with pytest.raises(OutstandingTransactions) as excinfo:
        await env.finish(allow_pending=0)
    assert "not consumed" in str(excinfo.value)

    consumed = await env.receive(timeout_cycles=1)
    assert consumed.stage2.field("pc") == 0x2222
    await env.finish(allow_pending=0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_negative_receive_is_cycle_bounded(redirect_generator__env):
    """No artificial response is produced when no transaction was offered."""
    env = redirect_generator__env
    await env.reset()
    with pytest.raises(ResponseTimeout) as excinfo:
        await env.receive(timeout_cycles=1)
    assert "no stage2 response" in str(excinfo.value)
    await env.finish(allow_pending=0)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_single_driver_owns_inputs_not_outputs(redirect_generator__env):
    """Exactly one driver owns the input leaves; no output pin is drive-owned."""
    env = redirect_generator__env
    assert env.active
    assert len(env._execution._drivers) == 1
    assert env._execution._drivers[0] is env.driver
    assert env._execution._monitors == (env.monitor,)

    driven = {id(signal) for signal in env.driver._driven_signals}
    for name in env.bundles.stage2_redirect.keys():
        assert id(env.bundles.stage2_redirect[name]) not in driven
    # clock is advanced by the backend, never claimed as a data driver.
    assert id(env.bundles.clock_reset["clock"]) not in driven
    # reset plus the three input channels are claimed.
    assert id(env.bundles.clock_reset["reset"]) in driven
    await env.finish(allow_pending=0)
