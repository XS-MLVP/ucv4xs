"""Basic real-DUT API scenario for ExuBlock."""

from __future__ import annotations

import pytest

from suites.backend.int_region.testbenches.exu_block.transactions import ChannelRequest


ALU_FU_TYPE = 1 << 6
ALU_ADD = 0b010_0010


@pytest.mark.api
@pytest.mark.scenario("SC-ALU-BASIC")
async def test_alu_basic_api(exu_block_env, exu_block_check):
    """Run one validated public transaction and compare the first response."""
    env = exu_block_env
    ut_check = exu_block_check
    src0 = 0x123456789ABCDEF0
    src1 = 0x0000000011111111
    request = ChannelRequest(
        channel="0_0",
        fu_type=ALU_FU_TYPE,
        op_type=ALU_ADD,
        src0=src0,
        src1=src1,
        rob_flag=0,
        rob_value=0x12,
        rob_is_former=0,
        pdest=0x34,
        rf_wen=1,
    )

    response = await env.execute(request, timeout_cycles=8)
    assert response.width("out_0_0_bits_toIntRf_bits") == 64

    env.sample_event("alu", "alu")
    actual = {
        "valid": response.get("out_0_0_valid"),
        "toIntRf_valid": response.get("out_0_0_bits_toIntRf_valid"),
        "result": response.get("out_0_0_bits_toIntRf_bits"),
        "pdest": response.get("out_0_0_bits_pdest"),
        "rob_flag": response.get("out_0_0_bits_toRob_bits_robIdx_flag"),
        "rob_value": response.get("out_0_0_bits_toRob_bits_robIdx_value"),
    }
    expected = {
        "valid": 1,
        "toIntRf_valid": 1,
        "result": (src0 + src1) & ((1 << 64) - 1),
        "pdest": 0x34,
        "rob_flag": 0,
        "rob_value": 0x12,
    }
    ut_check("M-ALU-BASIC", expected=expected, actual=actual)
