"""Basic API functional test: one minimal legal transaction on the real DUT.

Handoff basis: active scenario S-PRIORITY from
docs/spec/verification/Arbiter3_StoreStageIO.md, matrix M-PRIORITY-10
(only producer A valid -> out_valid=1, entrance=4'h1, in_1_ready=0).

The expected control response is derived independently from the S-PRIORITY
truth table and the sampled input levels; it never reads DUT outputs or RTL
internals as an answer.
"""

from __future__ import annotations

import pytest

from ut_project.env import IN0_PAYLOAD_WIDTHS, IN1_PAYLOAD_WIDTHS


def _in0_request() -> dict:
    """Deterministic legal in_0 request with all 19 payload fields present."""
    values = {field: 0 for field in IN0_PAYLOAD_WIDTHS}
    values.update(
        {
            "accessType_instrType": 0x5,
            "accessType_isCbo": 1,
            "accessType_isCboNoZero": 1,
            "uop_exceptionVec_19": 1,
            "uop_isRVC": 1,
            "uop_ftqPtr_flag": 1,
            "uop_ftqPtr_value": 0x2A,
            "uop_ftqOffset": 0x15,
            "uop_fuOpType": 0xABC,
            "uop_robIdx_flag": 1,
            "uop_robIdx_value": 0x5A,
            "uop_robIdx_isFormer": 1,
            "uop_sqIdx_first_flag": 1,
            "uop_sqIdx_second_flag": 1,
            "uop_sqIdx_value": 0x33,
            "vaddr": 0x123456789AB,
            "fullva": 0xFEDCBA9876543210,
            "size": 0x5,
            "mask": 0xA5A5,
        }
    )
    return {"valid": 1, **values}


def _in1_idle() -> dict:
    """Producer B idle (valid=0) with deterministic non-default don't-care payload."""
    values = {field: 0 for field in IN1_PAYLOAD_WIDTHS}
    values.update(
        {
            "accessType_isCbo": 0,
            "accessType_isCboNoZero": 1,
            "uop_isRVC": 0,
            "uop_ftqPtr_flag": 1,
            "uop_ftqPtr_value": 0x15,
            "uop_ftqOffset": 0x0A,
            "uop_fuOpType": 0x321,
            "uop_robIdx_flag": 0,
            "uop_robIdx_value": 0xA5,
            "uop_robIdx_isFormer": 0,
            "uop_sqIdx_first_flag": 1,
            "uop_sqIdx_second_flag": 0,
            "uop_sqIdx_value": 0x2B,
            "vaddr": 0x3ABCDEF0123,
            "fullva": 0x7EDCBA9876543210,
            "size": 0x2,
            "mask": 0x5A5A,
            "ssid": 0x2D,
            "storeSetHit": 1,
        }
    )
    return {"valid": 0, **values}


@pytest.mark.api
@pytest.mark.scenario("S-PRIORITY")
@pytest.mark.asyncio
async def test_basic_api_priority_in0(env, ut_check):
    """Only in_0 valid: accepted without ready, first response out_valid=1/entrance=0x1."""
    await env.reset()
    in0 = _in0_request()
    in1 = _in1_idle()
    assert in0["valid"] == 1 and in1["valid"] == 0

    # Send one legal request and wait for combinational settling.
    token = await env.send_request(in0, in1)

    # Acceptance is read from the same settled snapshot: producer A has no
    # ready pin and is unconditionally accepted; producer B is idle.
    acceptance = env.wait_accepted(token)
    assert acceptance.in_0_accepted is True
    assert acceptance.in_1_accepted is False
    assert acceptance.accepted_count == 1

    # First contract response for the same transaction.
    response = env.receive(token)
    assert token.closed

    # Independent expected response from the S-PRIORITY truth table for 10.
    expected = {
        "io_out_valid": 1,
        "io_out_bits_entrance": 0x1,
    }
    actual = {
        "io_out_valid": response.outputs["io_out_valid"],
        "io_out_bits_entrance": response.outputs["io_out_bits_entrance"],
    }
    ut_check("M-PRIORITY-10", expected=expected, actual=actual)

    # Bounded completion: no sent-but-unreceived requests or extra responses.
    await env.finish(timeout_cycles=1, observe_cycles=0)
