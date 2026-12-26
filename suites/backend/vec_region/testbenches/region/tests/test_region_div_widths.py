"""Unsigned integer division width coverage extension test."""

from __future__ import annotations

import pytest

from suites.backend.vec_region.testbenches.region.model import div_unsigned
from suites.backend.vec_region.testbenches.region.transactions import DispatchUop, FU_VIDIV


def _replicate(value, width):
    mask = (1 << width) - 1
    return sum((value & mask) << (i * width) for i in range(128 // width))


@pytest.mark.scenario("S-DIV-RESULT")
@pytest.mark.asyncio
async def test_div_unsigned_widths(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        cases = [
            (0x000, 8, _replicate(100, 8), _replicate(7, 8)),
            (0x001, 16, _replicate(0x1234, 16), _replicate(3, 16)),
            (0x003, 64, _replicate(100, 64), _replicate(7, 64)),
        ]
        expected = []
        actual = []
        for i, (opcode, width, dividend, divisor) in enumerate(cases):
            await env.preload_vreg(1, divisor, port=6)
            await env.preload_vreg(2, dividend, port=7)
            pdest = 70 + i
            uop = DispatchUop(
                fuType=FU_VIDIV, opcode=opcode, robIdx_value=0xE0 + i,
                pdest=pdest, psrc_0=1, psrc_1=2, srcType_0=4, srcType_1=4,
                srcState_0=1, srcState_1=1, vpWen=1, latency=0,
            )
            accepted = await env.send_dispatch(1, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=100)
            vpwb = [(e["channel"], e["pdest"], e["data"]) for _, e in result.summary["vpwb"]]
            rob = [(e["channel"], e["robIdx"]) for _, e in result.summary["rob"]]
            ut_check("M-DIV-COMPLETE", expected=[(1, 1)], actual=[(len(vpwb), len(rob))])
            expected.append((1, pdest, div_unsigned(dividend, divisor, width)))
            actual.extend(vpwb)
        ut_check("M-DIV-VALUE", expected=expected, actual=actual)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == len(cases)
