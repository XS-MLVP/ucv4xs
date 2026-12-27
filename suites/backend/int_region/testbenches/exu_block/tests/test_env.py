"""Environment self-checks for real-port driving, sampling, and comparison."""

from __future__ import annotations

import pytest
from toffee import Scoreboard, ScoreboardMismatch


ALU_FU_TYPE = 1 << 6
ALU_ADD = 0b010_0010


def _compare_alu_response(expected: dict[str, int], actual: dict[str, int]) -> None:
    Scoreboard("env.selftest.alu").check(expected=expected, actual=actual)


def _alu_view(snapshot: dict[str, int]) -> dict[str, int]:
    return {
        "valid": snapshot["out_0_0_valid"],
        "toIntRf_valid": snapshot["out_0_0_bits_toIntRf_valid"],
        "result": snapshot["out_0_0_bits_toIntRf_bits"],
        "pdest": snapshot["out_0_0_bits_pdest"],
        "rob_flag": snapshot["out_0_0_bits_toRob_bits_robIdx_flag"],
        "rob_value": snapshot["out_0_0_bits_toRob_bits_robIdx_value"],
    }


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_alu_env_positive_and_negative(exu_block_env):
    """Validate real sampling, then reject a one-field mutation in the same path."""
    env = exu_block_env
    src0 = 0x123456789ABCDEF0
    src1 = 0x0000000011111111
    fields = {
        "bits_ctrl_fuType": ALU_FU_TYPE,
        "bits_ctrl_fuOpType": ALU_ADD,
        "bits_ctrl_rfWen": 1,
        "bits_data_src_0": src0,
        "bits_data_src_1": src1,
        "bits_robIdx_flag": 0,
        "bits_robIdx_value": 0x12,
        "bits_robIdx_isFormer": 0,
        "bits_toRF_pdest": 0x34,
    }
    snapshot = await env.send_and_wait("0_0", fields, timeout_cycles=8)
    actual = _alu_view(snapshot)
    expected = {
        "valid": 1,
        "toIntRf_valid": 1,
        "result": (src0 + src1) & ((1 << 64) - 1),
        "pdest": 0x34,
        "rob_flag": 0,
        "rob_value": 0x12,
    }

    _compare_alu_response(expected, actual)

    wrong = dict(actual)
    wrong["result"] ^= 1
    with pytest.raises(ScoreboardMismatch, match="env.selftest.alu"):
        _compare_alu_response(expected, wrong)
