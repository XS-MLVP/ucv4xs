"""Basic real-DUT transaction API test: offer, accept, complete, compare, finish."""

from __future__ import annotations

import pytest

from suites.backend.vec_region.testbenches.region.coverage import sample_comparison
from suites.backend.vec_region.testbenches.region.model import data_class, imm_pattern, move_passthrough
from suites.backend.vec_region.testbenches.region.transactions import DispatchUop, FU_VMOVE


@pytest.mark.api
@pytest.mark.scenario("S-MOVE-RESULT")
@pytest.mark.asyncio
async def test_basic_move_immediate_transaction(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        uop = DispatchUop(
            fuType=FU_VMOVE,
            opcode=0x0C,
            robIdx_value=0x21,
            pdest=9,
            imm=0x15,
            selImm=9,
            vsew=0,
            latency=0,
        )
        accepted = await env.send_dispatch(0, 0, uop)
        result = await env.wait_completion(accepted, timeout_cycles=20)
        expected_data = move_passthrough(imm_pattern(0x15, 9, 0))
        vpwb = [(e["channel"], e["pdest"], e["data"]) for _, e in result.summary["vpwb"]]

        sample_comparison(
            env.coverage,
            move_data_class=data_class(vpwb[0][2]) if vpwb else -1,
            move_target_match=int(bool(vpwb) and vpwb[0][1] == uop.pdest),
        )
        ut_check(
            "M-MOVE-VALUE",
            expected=[(0, expected_data)],
            actual=[(channel, data) for channel, _pdest, data in vpwb],
        )
        ut_check(
            "M-MOVE-TARGET",
            expected=[(0, 9)],
            actual=[(channel, pdest) for channel, pdest, _data in vpwb],
        )
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == 1
