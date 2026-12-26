"""Environment plumbing self-check: reset state and one driven cycle."""

import pytest


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_reset_idle_snapshot(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        snap = env.snapshot()
        can_accept = [snap[f"can_accept_{ch}_{slot}"].as_int() for ch in range(4) for slot in range(2)]
        iq_num = [snap[f"iq_valid_num_{ch}"].as_int() for ch in range(4)]
        ut_check("M-ENQ-CANACCEPT", expected=[1] * 8, actual=can_accept)
        ut_check("M-ISSUE-NO-SPOOL", expected=[0] * 4, actual=iq_num)
        wb_wen = [snap[f"vpwb_{i}_wen"].as_int() for i in range(7)]
        ut_check("M-WB-IDLE", expected=[0] * 7, actual=wb_wen)
        rob_valid = [snap[f"rob_wb_{i}_valid"].as_int() for i in range(6)]
        ut_check("M-ROB-NO-SPOOL", expected=[0] * 6, actual=rob_valid)
