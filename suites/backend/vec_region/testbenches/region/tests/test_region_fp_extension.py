"""Floating-point format and conversion coverage extension tests.

These tests exercise the vector FP add/mul/FMA, div/sqrt and narrow/widen
conversion datapaths with exactly representable operands, comparing DUT
writeback values against independent software arithmetic in ut_project.model.
"""

from __future__ import annotations

import pytest

from suites.backend.vec_region.testbenches.region.model import (
    fp_binop,
    fp_fma,
    fp_lanes_from_float,
    fp_narrow_to_64,
    fp_sqrt,
    int_narrow_to_fp,
)
from suites.backend.vec_region.testbenches.region.transactions import DispatchUop, FU_VFCVT, FU_VFDIV, FU_VFMAC


def _f32x4(value):
    return fp_lanes_from_float([value] * 4, 32)


def _f64x2(value):
    return fp_lanes_from_float([value] * 2, 64)


def _f16x8(value):
    return fp_lanes_from_float([value] * 8, 16)


def _int32x4(value):
    return sum(value << (32 * i) for i in range(4))


def _int64x2(value):
    return value | (value << 64)


async def _run_job(env, fu, opcode, latency, channel, rob_idx, pdest, srcs):
    for i, value in enumerate(srcs):
        await env.preload_vreg(1 + i, value, port=6 + (i % 3))
    uop = DispatchUop(
        fuType=fu, opcode=opcode, robIdx_value=rob_idx, pdest=pdest,
        psrc_0=1, psrc_1=2, psrc_2=3, srcType_0=4, srcType_1=4, srcType_2=4,
        srcState_0=1, srcState_1=1, srcState_2=1,
        vpWen=1, fflagsWen=1, latency=latency,
    )
    accepted = await env.send_dispatch(channel, 0, uop)
    result = await env.wait_completion(accepted, timeout_cycles=80)
    vpwb = [(e["channel"], e["pdest"], e["data"]) for _, e in result.summary["vpwb"]]
    rob = [(e["channel"], e["robIdx"]) for _, e in result.summary["rob"]]
    return vpwb, rob


@pytest.mark.scenario("S-FMA-RESULT")
@pytest.mark.asyncio
async def test_fp_fma_formats_and_mac(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        jobs = [
            # fp32 add: 1.0 + 2.0 = 3.0
            (0x004, 1, [_f32x4(1.0), _f32x4(2.0)], fp_binop(_f32x4(1.0), _f32x4(2.0), 32, "add")),
            # fp32 mul: 1.5 * 2.0 = 3.0
            (0x104, 2, [_f32x4(1.5), _f32x4(2.0)], fp_binop(_f32x4(1.5), _f32x4(2.0), 32, "mul")),
            # fp32 FMA: 2.0 * 3.0 + 5.0 = 11.0
            (0x124, 3, [_f32x4(2.0), _f32x4(3.0), _f32x4(5.0)],
             fp_fma(_f32x4(2.0), _f32x4(3.0), _f32x4(5.0), 32)),
            # fp64 add: 1.0 + 2.0 = 3.0
            (0x006, 1, [_f64x2(1.0), _f64x2(2.0)], fp_binop(_f64x2(1.0), _f64x2(2.0), 64, "add")),
            # fp64 mul: 1.5 * 2.0 = 3.0
            (0x106, 2, [_f64x2(1.5), _f64x2(2.0)], fp_binop(_f64x2(1.5), _f64x2(2.0), 64, "mul")),
            # fp16 add: 1.0 + 2.0 = 3.0
            (0x002, 1, [_f16x8(1.0), _f16x8(2.0)], fp_binop(_f16x8(1.0), _f16x8(2.0), 16, "add")),
            # fp16 mul: 1.5 * 2.0 = 3.0
            (0x102, 2, [_f16x8(1.5), _f16x8(2.0)], fp_binop(_f16x8(1.5), _f16x8(2.0), 16, "mul")),
        ]
        expected = []
        actual = []
        for i, (opcode, latency, srcs, expected_data) in enumerate(jobs):
            pdest = 40 + i
            vpwb, _rob = await _run_job(
                env, FU_VFMAC, opcode, latency, 0, 0xA0 + i, pdest, srcs
            )
            expected.append((0, pdest, expected_data))
            actual.extend(vpwb)
        ut_check("M-FMA-VALUE", expected=expected, actual=actual)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == len(jobs)


@pytest.mark.scenario("S-DIV-RESULT")
@pytest.mark.asyncio
async def test_fp_div_and_sqrt_formats(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        jobs = [
            # fp32 div: 6.0 / 2.0 = 3.0 (psrc_0 is divisor, psrc_1 is dividend)
            (0x004, [_f32x4(2.0), _f32x4(6.0)],
             fp_binop(_f32x4(6.0), _f32x4(2.0), 32, "div")),
            # fp32 sqrt: sqrt(4.0) = 2.0
            (0x00C, [_f32x4(4.0), _f32x4(4.0)], fp_sqrt(_f32x4(4.0), 32)),
            # fp64 div: 6.0 / 2.0 = 3.0
            (0x006, [_f64x2(2.0), _f64x2(6.0)],
             fp_binop(_f64x2(6.0), _f64x2(2.0), 64, "div")),
            # fp16 div: 6.0 / 2.0 = 3.0
            (0x002, [_f16x8(2.0), _f16x8(6.0)],
             fp_binop(_f16x8(6.0), _f16x8(2.0), 16, "div")),
        ]
        expected = []
        actual = []
        for i, (opcode, srcs, expected_data) in enumerate(jobs):
            pdest = 50 + i
            vpwb, rob = await _run_job(
                env, FU_VFDIV, opcode, 0, 1, 0xB0 + i, pdest, srcs
            )
            ut_check("M-DIV-COMPLETE", expected=[(1, 1)], actual=[(len(vpwb), len(rob))])
            expected.append((1, pdest, expected_data))
            actual.extend(vpwb)
        ut_check("M-DIV-VALUE", expected=expected, actual=actual)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == len(jobs)


@pytest.mark.scenario("S-CVT-RESULT")
@pytest.mark.asyncio
async def test_fp_cvt_narrow_formats(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        jobs = [
            # fp64 -> fp32 narrow: 1.5 -> 1.5
            (0x160, [_f64x2(1.5), _f64x2(1.5)],
             fp_narrow_to_64(_f64x2(1.5), _f64x2(1.5), 64, 32)),
            # fp32 -> fp16 narrow: 1.5 -> 1.5
            (0x0C0, [_f32x4(1.5), _f32x4(1.5)],
             fp_narrow_to_64(_f32x4(1.5), _f32x4(1.5), 32, 16)),
            # int64 -> fp32 narrow: 3 -> 3.0
            (0x164, [_int64x2(3), _int64x2(3)],
             int_narrow_to_fp(_int64x2(3), _int64x2(3), 64, 32)),
            # int32 -> fp16 narrow: 3 -> 3.0
            (0x0C4, [_int32x4(3), _int32x4(3)],
             int_narrow_to_fp(_int32x4(3), _int32x4(3), 32, 16)),
        ]
        expected = []
        actual = []
        for i, (opcode, srcs, expected_data) in enumerate(jobs):
            pdest = 60 + i
            vpwb, _rob = await _run_job(
                env, FU_VFCVT, opcode, 1, 0, 0xC0 + i, pdest, srcs
            )
            expected.append((0, pdest, expected_data))
            actual.extend(vpwb)
        ut_check("M-CVT-VALUE", expected=expected, actual=actual)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == len(jobs)
