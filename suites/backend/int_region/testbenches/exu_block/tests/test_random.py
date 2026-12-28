"""Replayable randomized value tests for ExuBlock."""

from __future__ import annotations

import os
import random

import pytest

from suites.backend.int_region.testbenches.exu_block.transactions import ChannelRequest


ALU_FU = 1 << 6
ALU_ADD = 0b010_0010
MASK64 = (1 << 64) - 1


@pytest.mark.random
@pytest.mark.scenario("SC-ALU-BASIC")
async def test_random_alu_add(exu_block_env, exu_block_check, request):
    """Exercise 16 replayable 64-bit ALU add combinations."""
    env = exu_block_env
    ut_check = exu_block_check
    seed = int(os.environ.get("UCV_SEED", "1"))
    rng = random.Random(seed)
    for index in range(16):
        src0 = rng.getrandbits(64)
        src1 = rng.getrandbits(64)
        req = ChannelRequest(
            channel="0_0",
            fu_type=ALU_FU,
            op_type=ALU_ADD,
            src0=src0,
            src1=src1,
            rob_value=index,
            pdest=0x20 + index,
        )
        response = await env.execute(req, timeout_cycles=8)
        env.sample_event("alu", "alu")
        actual = {
            "valid": response.get("out_0_0_valid"),
            "toIntRf_valid": response.get("out_0_0_bits_toIntRf_valid"),
            "result": response.get("out_0_0_bits_toIntRf_bits"),
            "pdest": response.get("out_0_0_bits_pdest"),
            "rob_value": response.get("out_0_0_bits_toRob_bits_robIdx_value"),
        }
        expected = {
            "valid": 1,
            "toIntRf_valid": 1,
            "result": (src0 + src1) & MASK64,
            "pdest": 0x20 + index,
            "rob_value": index,
        }
        ut_check("M-ALU-BASIC", expected=expected, actual=actual)
