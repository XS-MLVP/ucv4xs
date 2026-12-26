"""Positive and single-error self-checks for the DCacheEccDetect_160 environment.

All positive controls execute the real native DUT through the transactional env
fixture. Single-error controls inject one defective link at a time (wrong
comparison field, mismatched emitted input, unbalanced completion ledger,
duplicate driver claim) and require failure exactly at the named checkpoint.
Selftests are not DUT functional credit.
"""

import pytest
from types import SimpleNamespace

from toffee import ScoreboardMismatch, XEventKind, XPhase

import coverage as coverage_model
from checker import EccChecker, EccInputEmissionError
from env.bundle import PortOwnershipError
from env.driver import EccInputDriver
from model import encode_data
from transactions import EccRequest, EccResponse


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_comb_evaluation_matches_candidate_oracle(env):
    data = 0xA5A5A5A5A
    codeword = encode_data(data)
    result = await env.transact(EccRequest(valid=1, encoded=codeword, error_vector=0))
    assert result.observation.valid == 1
    assert result.observation.encoded == codeword
    assert result.actual == EccResponse(0, 0, 0)
    assert result.actual == result.expected
    counts = await env.finish()
    assert counts == {
        "offered": 1,
        "accepted": 1,
        "observed": 1,
        "checked": 1,
        "pending": 0,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_single_bit_error_snapshot_and_mask(env):
    codeword = encode_data(0x0F0F0F0F0)
    error = 1 << 7
    result = await env.transact(
        EccRequest(valid=1, encoded=codeword ^ error, error_vector=error)
    )
    assert result.observation.error_mask == error
    assert result.observation.correctable == 1
    assert result.observation.uncorrectable == 0
    assert result.actual == result.expected
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_gating_and_obligation_conservation(env):
    codeword = encode_data(0x123456789)
    error = 1 << 2
    gated = await env.transact(
        EccRequest(valid=0, encoded=codeword ^ error, error_vector=error)
    )
    assert gated.actual == EccResponse(0, 0, 0)
    enabled = await env.transact(
        EccRequest(valid=1, encoded=codeword, error_vector=0)
    )
    assert enabled.actual == EccResponse(0, 0, 0)
    counts = await env.finish()
    assert counts == {
        "offered": 2,
        "accepted": 2,
        "observed": 2,
        "checked": 2,
        "pending": 0,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_rejects_second_input_driver_claim(env):
    second_driver = EccInputDriver(env.bundle)
    with pytest.raises(PortOwnershipError):
        await second_driver.__aenter__()
    # The original exclusive driver still owns the inputs and works.
    codeword = encode_data(0x000000001)
    result = await env.transact(EccRequest(valid=1, encoded=codeword))
    assert result.actual == result.expected
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(
    "expected_value, actual_value",
    [
        (EccResponse(1 << 5, 1, 0), EccResponse(1 << 6, 1, 0)),
        (EccResponse(0, 1, 0), EccResponse(0, 0, 0)),
        (EccResponse(0, 0, 1), EccResponse(0, 0, 0)),
    ],
    ids=["wrong_mask_bit", "wrong_correctable", "wrong_uncorrectable"],
)
def test_checker_rejects_single_wrong_field(expected_value, actual_value):
    checker = EccChecker("neg-float")
    with pytest.raises(ScoreboardMismatch):
        checker.check(expected=expected_value, actual=actual_value)
    assert checker.status.checked == 1
    assert checker.status.failed == 1


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_rejects_observed_input_mismatch():
    checker = EccChecker("neg-emit")
    request = EccRequest(valid=1, encoded=0x123)
    observation = SimpleNamespace(valid=1, encoded=0x124)
    with pytest.raises(EccInputEmissionError):
        checker.check_emitted_input(request=request, observation=observation)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_rejects_event_tick_mismatch():
    from env import DCacheEccDetect160Env, EnvironmentProtocolError

    env_shell = object.__new__(DCacheEccDetect160Env)
    event_a = SimpleNamespace(tick=1, phase=XPhase.COMB_STABLE, kind=XEventKind.COMB_STABLE)
    event_b = SimpleNamespace(tick=2, phase=XPhase.COMB_STABLE, kind=XEventKind.COMB_STABLE)
    env_shell._check_event_pairing(event_a, event_a)
    with pytest.raises(EnvironmentProtocolError, match="different ticks"):
        env_shell._check_event_pairing(event_a, event_b)
    wrong_phase = SimpleNamespace(tick=1, phase=XPhase.RISING_STABLE, kind=XEventKind.COMB_STABLE)
    with pytest.raises(EnvironmentProtocolError, match="COMB_STABLE"):
        env_shell._check_event_pairing(wrong_phase, event_a)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_coverage_selfcheck_auxiliary_group():
    result = coverage_model.run_self_checks()
    assert result["ok"] is True
    assert result["errors"] == []
    assert result["report"]


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_detects_outstanding_obligation(env):
    env._offered += 1
    env._pending.append(999)
    try:
        with pytest.raises(AssertionError, match="outstanding combinational obligations"):
            await env.finish()
        assert env.counts()["pending"] == 1
    finally:
        env._pending.remove(999)
        env._offered -= 1
    # Clean state is accepted without driving/resetting anything.
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_request_and_response_validation_rejects_missing_unknown_and_illegal_fields():
    with pytest.raises(TypeError):
        EccRequest(valid=1)  # missing required encoded
    with pytest.raises(TypeError):
        EccRequest(valid=1, encoded=0, surprise=1)  # unknown keyword
    with pytest.raises(ValueError):
        EccRequest.from_fields({"valid": 1})  # missing encoded
    with pytest.raises(ValueError):
        EccRequest.from_fields({"valid": 1, "encoded": 0, "surprise": 1})
    for bad_valid in (True, False, -1, 2, 1.0, "1", None):
        with pytest.raises(ValueError):
            EccRequest(valid=bad_valid, encoded=0)
    for bad_encoded in (-1, 1 << 43, True, 1.0, "0", None):
        with pytest.raises(ValueError):
            EccRequest(valid=1, encoded=bad_encoded)
    for bad_error_vector in (-1, 1 << 43, True, 1.0, "1"):
        with pytest.raises(ValueError):
            EccRequest(valid=1, encoded=0, error_vector=bad_error_vector)
    request = EccRequest.from_fields({"valid": 0, "encoded": (1 << 43) - 1})
    assert request.error_vector is None
    with pytest.raises(ValueError):
        EccResponse(-1, 0, 0)
    with pytest.raises(ValueError):
        EccResponse(1 << 36, 0, 0)
    with pytest.raises(ValueError):
        EccResponse(0, 2, 0)
    with pytest.raises(ValueError):
        EccResponse(0, 0, True)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_offer_receive_separates_emission_acceptance_response_and_finish(env):
    from env import EnvironmentProtocolError

    codeword = encode_data(0x13579BDF0)
    error = 1 << 11
    request = EccRequest(valid=1, encoded=codeword ^ error, error_vector=error)
    with pytest.raises(TypeError):
        await env.offer({"valid": 1, "encoded": 0})
    evaluation = await env.offer(request)
    assert evaluation.request is request
    assert env.counts() == {
        "offered": 1,
        "accepted": 1,
        "observed": 0,
        "checked": 0,
        "pending": 1,
    }
    with pytest.raises(TypeError):
        await env.receive("not-an-evaluation")
    result = await env.receive(evaluation)
    assert result.sequence == evaluation.sequence
    assert result.observation.error_mask == error
    assert result.actual == result.expected == EccResponse(error, 1, 0)
    assert env.counts() == {
        "offered": 1,
        "accepted": 1,
        "observed": 1,
        "checked": 1,
        "pending": 0,
    }
    with pytest.raises(EnvironmentProtocolError):
        await env.receive(evaluation)
    counts = await env.finish()
    assert counts == {
        "offered": 1,
        "accepted": 1,
        "observed": 1,
        "checked": 1,
        "pending": 0,
    }
