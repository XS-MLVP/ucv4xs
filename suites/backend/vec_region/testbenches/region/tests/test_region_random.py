"""Reproducible randomized scenario tests for VecRegionModule."""

from __future__ import annotations

import random

import pytest

from suites.backend.vec_region.testbenches.region.coverage import sample_comparison
from suites.backend.vec_region.testbenches.region.model import (
    alu_and,
    alu_xor,
    cvt_i32_to_f32,
    data_class,
    div_u32,
    imm_pattern,
    mac_u8,
    move_passthrough,
)
from suites.backend.vec_region.testbenches.region.transactions import (
    DispatchUop,
    FU_VALU,
    FU_VIMAC,
    FU_VFCVT,
    FU_VIDIV,
    FU_VMOVE,
)


def _vpwb(result):
    return [(e["channel"], e["pdest"], e["data"]) for _, e in result.summary["vpwb"]]


def _rob(result):
    return [(e["channel"], e["robIdx"]) for _, e in result.summary["rob"]]


@pytest.mark.random
@pytest.mark.scenario("S-ALU-RESULT")
@pytest.mark.asyncio
async def test_random_alu_bitwise(region__env, ut_check, request):
    env = region__env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed)
    trials = 3
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        actual_values = []
        expected_values = []
        actual_targets = []
        expected_targets = []
        for idx in range(trials):
            a = rng.getrandbits(128)
            b = rng.getrandbits(128)
            await env.preload_vreg(1, a, port=6)
            await env.preload_vreg(2, b, port=7)
            opcode = rng.choice((0x140, 0x340))
            pdest = rng.randrange(1, 60)
            rob_idx = rng.randrange(0, 256)
            expected = alu_and(a, b) if opcode == 0x140 else alu_xor(a, b)
            uop = DispatchUop(
                fuType=FU_VALU, opcode=opcode, robIdx_value=rob_idx, pdest=pdest,
                psrc_0=1, psrc_1=2, srcType_0=4, srcType_1=4,
                srcState_0=1, srcState_1=1, vpWen=1, latency=0,
            )
            accepted = await env.send_dispatch(0, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=20)
            vpwb = _vpwb(result)
            sample_comparison(
                env.coverage,
                alu_data_class=data_class(vpwb[0][2]) if vpwb else -1,
                alu_target_match=int(len(vpwb) == 1 and vpwb[0][1] == pdest),
            )
            expected_values.append((0, pdest, expected))
            expected_targets.append((0, pdest))
            actual_values.extend(vpwb)
            actual_targets.extend((ch, pd) for ch, pd, _data in vpwb)
        ut_check("M-ALU-VALUE", expected=expected_values, actual=actual_values)
        ut_check("M-ALU-TARGET", expected=expected_targets, actual=actual_targets)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == trials


@pytest.mark.random
@pytest.mark.scenario("S-FMA-RESULT")
@pytest.mark.asyncio
async def test_random_fma_lane_multiply(region__env, ut_check, request):
    env = region__env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed)
    trials = 2
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        expected_values = []
        actual_values = []
        for idx in range(trials):
            a = rng.getrandbits(128)
            b = rng.getrandbits(128)
            await env.preload_vreg(1, a, port=6)
            await env.preload_vreg(2, b, port=7)
            pdest = rng.randrange(1, 60)
            rob_idx = rng.randrange(0, 256)
            uop = DispatchUop(
                fuType=FU_VIMAC, opcode=0x000, robIdx_value=rob_idx, pdest=pdest,
                psrc_0=1, psrc_1=2, srcType_0=4, srcType_1=4,
                srcState_0=1, srcState_1=1, vpWen=1, latency=2,
            )
            accepted = await env.send_dispatch(0, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=25)
            vpwb = _vpwb(result)
            sample_comparison(
                env.coverage,
                fma_data_class=data_class(vpwb[0][2]) if vpwb else -1,
            )
            expected_values.append((0, pdest, mac_u8(a, b)))
            actual_values.extend(vpwb)
        ut_check("M-FMA-VALUE", expected=expected_values, actual=actual_values)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == trials


@pytest.mark.random
@pytest.mark.scenario("S-MOVE-RESULT")
@pytest.mark.asyncio
async def test_random_move_immediate_formats(region__env, ut_check, request):
    env = region__env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed)
    trials = 3
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        expected_values = []
        expected_targets = []
        actual_values = []
        actual_targets = []
        for idx in range(trials):
            imm = rng.randrange(32)
            sel_imm = rng.choice((8, 9))
            vsew = rng.randrange(4)
            pdest = rng.randrange(1, 60)
            rob_idx = rng.randrange(0, 256)
            opcode = (0x0C & ~0x3) | vsew
            uop = DispatchUop(
                fuType=FU_VMOVE, opcode=opcode, robIdx_value=rob_idx, pdest=pdest,
                imm=imm, selImm=sel_imm, vsew=vsew, latency=0,
            )
            accepted = await env.send_dispatch(0, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=20)
            vpwb = _vpwb(result)
            sample_comparison(
                env.coverage,
                move_data_class=data_class(vpwb[0][2]) if vpwb else -1,
                move_target_match=int(len(vpwb) == 1 and vpwb[0][1] == pdest),
            )
            expected = move_passthrough(imm_pattern(imm, sel_imm, vsew))
            expected_values.append((0, pdest, expected))
            expected_targets.append((0, pdest))
            actual_values.extend(vpwb)
            actual_targets.extend((ch, pd) for ch, pd, _data in vpwb)
        ut_check("M-MOVE-VALUE", expected=expected_values, actual=actual_values)
        ut_check("M-MOVE-TARGET", expected=expected_targets, actual=actual_targets)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == trials


@pytest.mark.random
@pytest.mark.scenario("S-CVT-RESULT")
@pytest.mark.asyncio
async def test_random_cvt_int32_to_fp32(region__env, ut_check, request):
    env = region__env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed)
    trials = 2
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        expected_values = []
        actual_values = []
        for idx in range(trials):
            vec = 0
            for lane in range(4):
                value = rng.randint(-(1 << 20), 1 << 20) & 0xFFFFFFFF
                vec |= value << (32 * lane)
            await env.preload_vreg(1, vec, port=6)
            pdest = rng.randrange(1, 60)
            rob_idx = rng.randrange(0, 256)
            uop = DispatchUop(
                fuType=FU_VFCVT, opcode=0x144, robIdx_value=rob_idx, pdest=pdest,
                psrc_0=1, psrc_1=1, srcType_0=4, srcType_1=4,
                srcState_0=1, srcState_1=1, vpWen=1, fflagsWen=1, latency=1,
            )
            accepted = await env.send_dispatch(0, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=20)
            vpwb = _vpwb(result)
            sample_comparison(
                env.coverage,
                cvt_data_class=data_class(vpwb[0][2]) if vpwb else -1,
            )
            expected_values.append((0, pdest, cvt_i32_to_f32(vec)))
            actual_values.extend(vpwb)
        ut_check("M-CVT-VALUE", expected=expected_values, actual=actual_values)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == trials


@pytest.mark.random
@pytest.mark.scenario("S-DIV-RESULT")
@pytest.mark.asyncio
async def test_random_div_u32(region__env, ut_check, request):
    env = region__env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed)
    trials = 2
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        expected_values = []
        actual_values = []
        for idx in range(trials):
            dividend = rng.getrandbits(128)
            divisor = 0
            for lane in range(4):
                value = rng.randrange(1, 1 << 32)
                divisor |= value << (32 * lane)
            await env.preload_vreg(1, dividend, port=6)
            await env.preload_vreg(2, divisor, port=7)
            pdest = rng.randrange(1, 60)
            rob_idx = rng.randrange(0, 256)
            uop = DispatchUop(
                fuType=FU_VIDIV, opcode=0x002, robIdx_value=rob_idx, pdest=pdest,
                psrc_0=2, psrc_1=1, srcType_0=4, srcType_1=4,
                srcState_0=1, srcState_1=1, vpWen=1, latency=0,
            )
            accepted = await env.send_dispatch(1, 0, uop)
            result = await env.wait_completion(accepted, timeout_cycles=60)
            vpwb = _vpwb(result)
            rob = _rob(result)
            sample_comparison(
                env.coverage,
                div_data_class=data_class(vpwb[0][2]) if vpwb else -1,
                div_bounded_complete=int(len(vpwb) == 1 and len(rob) == 1),
            )
            ut_check("M-DIV-COMPLETE", expected=[(1, 1)], actual=[(len(vpwb), len(rob))])
            expected_values.append((1, pdest, div_u32(dividend, divisor)))
            actual_values.extend(vpwb)
        ut_check("M-DIV-VALUE", expected=expected_values, actual=actual_values)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == trials
