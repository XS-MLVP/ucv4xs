"""Scenario tests for LoadUnitS2 pipe-advance and kill behavior."""

import pytest

from transactions import LoadUnitS2Request


def _kill_from_redirect(request):
    pipe = request.pipe_in
    red = request.channel("redirect")
    same_flag = pipe["bits_uop_robIdx_flag"] == red["bits_robIdx_flag"]
    same_value = pipe["bits_uop_robIdx_value"] == red["bits_robIdx_value"]
    same_entry = same_flag and same_value
    level_term = bool(
        red["bits_level"]
        and same_entry
        and pipe["bits_uop_robIdx_isFormer"] == red["bits_robIdx_isFormer"]
    )
    older_term = bool(
        pipe["bits_uop_robIdx_flag"]
        ^ red["bits_robIdx_flag"]
        ^ int(pipe["bits_uop_robIdx_value"] > red["bits_robIdx_value"])
    )
    former_term = bool(
        same_entry
        and not pipe["bits_uop_robIdx_isFormer"]
        and red["bits_robIdx_isFormer"]
    )
    return bool(red["valid"] and (level_term or older_term or former_term))


async def _settle(env, request, *, expect_valid):
    outcome = await env.offer(request)
    assert outcome.accepted is True
    assert outcome.uid == 0
    response = await env.receive(timeout_cycles=1)
    assert response.uid == 0
    assert response.cycle_index == 1
    assert response.valid == expect_valid
    assert response.expected_valid == expect_valid
    assert response.completed is (expect_valid == 1)
    assert response.cancelled is (expect_valid == 0)
    assert response.input_identity == request.pipe_identity()
    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 1,
        "accepted": 1,
        "completed": expect_valid,
        "cancelled": 1 - expect_valid,
        "outstanding": 0,
    }
    assert result["cycles"] == 2
    assert result["scoreboard"].failed == 0
    return outcome, response


@pytest.mark.scenario("S-PIPE-ADV-EXC-TRIGGER")
@pytest.mark.parametrize(
    "pipe_overrides",
    [
        {"bits_uop_exceptionVec_3": 1},
        {"bits_uop_exceptionVec_5": 1},
        {"bits_uop_exceptionVec_6": 1},
        {"bits_uop_exceptionVec_7": 1},
        {"bits_uop_exceptionVec_13": 1},
        {"bits_uop_exceptionVec_15": 1},
        {"bits_uop_exceptionVec_19": 1},
        {"bits_uop_exceptionVec_21": 1},
        {"bits_uop_exceptionVec_23": 1},
        {"bits_uop_trigger": 1},
        {"bits_uop_trigger": 8},
        {"bits_uop_exceptionVec_3": 1, "bits_uop_trigger": 1},
    ],
    ids=[
        "exc3", "exc5", "exc6", "exc7", "exc13", "exc15",
        "exc19", "exc21", "exc23", "trigger", "trigger-bit3",
        "exc3-and-trigger",
    ],
)
async def test_pipe_advance_with_exception_or_trigger(env, pipe_overrides):
    """Exception bits and trigger must not suppress the t+1 output valid."""
    request = LoadUnitS2Request.minimal_load(**pipe_overrides)
    assert request.pipe_in["valid"] == 1
    pipe = request.pipe_in
    input_bits = {
        bit: pipe[f"bits_uop_exceptionVec_{bit}"]
        for bit in (3, 5, 6, 7, 13, 15, 19, 21, 23)
    }
    exception = bool(any(input_bits.values()))
    outcome, response = await _settle(env, request, expect_valid=1)
    out = response.pipe_out
    assert out["valid"] == 1
    assert out["bits_uop_trigger"] == pipe["bits_uop_trigger"]
    for bit in (3, 5, 6, 7, 13, 15, 19, 21, 23):
        assert out[f"bits_uop_exceptionVec_{bit}"] == input_bits[bit], bit
    assert out["bits_uop_exceptionVec_4"] == 0
    assert out["bits_troubleMaker"] == int(not exception)
    assert out["bits_causeOrR"] == 0
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        assert out[f"bits_cause_{cause}"] == 0, cause
    assert out["bits_shouldWakeup"] == int(not exception)
    assert out["bits_shouldWriteback"] == 1
    assert outcome.sample.field("comb", "dcacheKill") == int(exception)
    assert outcome.sample.field("comb", "unalignTailValid") == 0
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1
    assert outcome.sample.field("rar_nuke_query", "bits_dataValid") == 1
    assert outcome.sample.field("raw_nuke_query", "bits_dataValid") == 1


@pytest.mark.scenario("S-PIPE-KILL-MATCH")
@pytest.mark.parametrize(
    "redirect_updates",
    [
        {
            "valid": 1, "bits_level": 1, "bits_robIdx_flag": 0,
            "bits_robIdx_value": 0x11, "bits_robIdx_isFormer": 0,
        },
        {
            "valid": 1, "bits_level": 0, "bits_robIdx_flag": 0,
            "bits_robIdx_value": 0x10, "bits_robIdx_isFormer": 0,
        },
        {
            "valid": 1, "bits_level": 0, "bits_robIdx_flag": 1,
            "bits_robIdx_value": 0x11, "bits_robIdx_isFormer": 0,
        },
        {
            "valid": 1, "bits_level": 0, "bits_robIdx_flag": 0,
            "bits_robIdx_value": 0x11, "bits_robIdx_isFormer": 1,
        },
    ],
    ids=[
        "level-same-rob",
        "age-value-greater",
        "age-flag-diff",
        "informer-redirect-former",
    ],
)
async def test_pipe_redirect_robidx_kill_match(env, redirect_updates):
    """Every needFlush match branch must cancel the next-cycle output valid."""
    request = LoadUnitS2Request.minimal_load().update_fields(
        "redirect", **redirect_updates
    )
    assert request.pipe_in["valid"] == 1
    assert _kill_from_redirect(request) is True
    outcome, response = await _settle(env, request, expect_valid=0)
    assert response.valid == 0
    assert response.completed is False and response.cancelled is True
    assert outcome.sample.field("comb", "dcacheKill") == 1
    assert outcome.sample.field("comb", "unalignTailValid") == 0
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1
    out = response.pipe_out
    assert out["bits_troubleMaker"] == 1
    assert out["bits_causeOrR"] == 0
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        assert out[f"bits_cause_{cause}"] == 0, cause
    assert out["bits_shouldWakeup"] == 1
    assert out["bits_shouldWriteback"] == 1


@pytest.mark.scenario("S-PIPE-KILL-CONTROL")
@pytest.mark.parametrize(
    "pipe_overrides,redirect_updates",
    [
        ({}, {}),
        (
            {},
            {
                "valid": 1, "bits_level": 0, "bits_robIdx_flag": 0,
                "bits_robIdx_value": 0x11, "bits_robIdx_isFormer": 0,
            },
        ),
        (
            {},
            {
                "valid": 1, "bits_level": 0, "bits_robIdx_flag": 0,
                "bits_robIdx_value": 0x12, "bits_robIdx_isFormer": 0,
            },
        ),
        (
            {"bits_uop_robIdx_isFormer": 1},
            {
                "valid": 1, "bits_level": 0, "bits_robIdx_flag": 0,
                "bits_robIdx_value": 0x11, "bits_robIdx_isFormer": 0,
            },
        ),
        (
            {"bits_uop_robIdx_value": 0},
            {
                "valid": 1, "bits_level": 0, "bits_robIdx_flag": 0,
                "bits_robIdx_value": 7, "bits_robIdx_isFormer": 0,
            },
        ),
    ],
    ids=[
        "no-redirect",
        "level0-isformer-equal",
        "adjacent-newer-value",
        "informer-mismatch",
        "ring-wrap-0-vs-7",
    ],
)
async def test_pipe_redirect_robidx_kill_control(env, pipe_overrides, redirect_updates):
    """Non-matching redirect boundaries must keep normal 1-cycle advance."""
    request = LoadUnitS2Request.minimal_load(**pipe_overrides)
    if redirect_updates:
        request = request.update_fields("redirect", **redirect_updates)
    assert request.pipe_in["valid"] == 1
    assert _kill_from_redirect(request) is False
    outcome, response = await _settle(env, request, expect_valid=1)
    assert response.valid == 1
    assert response.completed is True and response.cancelled is False
    assert outcome.sample.field("comb", "dcacheKill") == 0
    assert outcome.sample.field("comb", "unalignTailValid") == 0
    assert outcome.sample.field("rar_nuke_query", "valid") == 1
    assert outcome.sample.field("raw_nuke_query", "valid") == 1
    out = response.pipe_out
    assert out["bits_troubleMaker"] == 1
    assert out["bits_causeOrR"] == 0
    for cause in (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11):
        assert out[f"bits_cause_{cause}"] == 0, cause
    assert out["bits_shouldWakeup"] == 1
    assert out["bits_shouldWriteback"] == 1
    assert out["bits_paddr"] == request.pipe_in["bits_paddr"]
