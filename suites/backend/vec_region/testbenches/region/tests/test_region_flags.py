"""Floating-point and conversion exception flag tests."""

from __future__ import annotations

import pytest

from suites.backend.vec_region.testbenches.region.model import (
    FFLAG_DZ,
    FFLAG_NV,
    FFLAG_NX,
    FFLAG_OF,
    cvt_i32_to_f32,
    fp_lanes_from_float,
)
from suites.backend.vec_region.testbenches.region.transactions import DispatchUop, FU_VFCVT, FU_VFDIV, FU_VFMAC


def _f32x4(value):
    return fp_lanes_from_float([value] * 4, 32)


def _int32x4(value):
    return sum((value & 0xFFFFFFFF) << (32 * i) for i in range(4))


async def _run_flag_job(env, fu, opcode, latency, channel, rob_idx, pdest, srcs, timeout=80):
    for i, value in enumerate(srcs):
        await env.preload_vreg(1 + i, value, port=6 + (i % 3))
    uop = DispatchUop(
        fuType=fu, opcode=opcode, robIdx_value=rob_idx, pdest=pdest,
        psrc_0=1, psrc_1=2, psrc_2=3, srcType_0=4, srcType_1=4, srcType_2=4,
        srcState_0=1, srcState_1=1, srcState_2=1,
        vpWen=1, fflagsWen=1, vxsatWen=1, latency=latency,
    )
    accepted = await env.send_dispatch(channel, 0, uop)
    result = await env.wait_completion(accepted, timeout_cycles=timeout)
    rob = result.rob_event or {}
    vpwb = [(e["channel"], e["pdest"], e["data"]) for _, e in result.summary["vpwb"]]
    return (pdest, rob.get("fflags", -1), rob.get("vxsat", -1)), vpwb


@pytest.mark.scenario("S-FMA-RESULT")
@pytest.mark.asyncio
async def test_fma_flags_exact_and_exception(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        jobs = [
            # exact add: no flags
            (0x004, 1, [_f32x4(1.0), _f32x4(2.0)], 0),
            # inexact add: 1.0 + 1e-8 rounds back to 1.0 with NX
            (0x004, 1, [_f32x4(1.0), _f32x4(1e-8)], FFLAG_NX),
            # add overflow: 3e38 + 3e38 -> inf, OF|NX
            (0x004, 1, [_f32x4(3e38), _f32x4(3e38)], FFLAG_OF | FFLAG_NX),
            # mul overflow: 1e30 * 1e30 -> inf, OF|NX
            (0x104, 2, [_f32x4(1e30), _f32x4(1e30)], FFLAG_OF | FFLAG_NX),
            # exact FMA: 2.0 * 3.0 + 5.0 = 11.0, no flags
            (0x124, 3, [_f32x4(2.0), _f32x4(3.0), _f32x4(5.0)], 0),
            # div by zero: 1.0 / 0.0 -> inf, DZ
            (0x004, 0, [_f32x4(0.0), _f32x4(1.0)], FFLAG_DZ),
            # sqrt of negative: NV
            (0x00C, 0, [_f32x4(-1.0), _f32x4(-1.0)], FFLAG_NV),
        ]
        expected = []
        actual = []
        for i, (opcode, latency, srcs, expected_flags) in enumerate(jobs):
            fu = FU_VFMAC if latency in (1, 2, 3) else FU_VFDIV
            channel = 0 if fu == FU_VFMAC else 1
            pdest = 80 + i
            observed, _vpwb = await _run_flag_job(
                env, fu, opcode, latency, channel, 0x10 + i, pdest, srcs
            )
            expected.append((pdest, expected_flags, 0))
            actual.append(observed)
        ut_check("M-FMA-FLAGS", expected=expected, actual=actual)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == len(jobs)


@pytest.mark.scenario("S-CVT-RESULT")
@pytest.mark.asyncio
async def test_cvt_flags_and_saturation(region__env, ut_check):
    env = region__env
    async with env.execution():
        await env.reset_dut()
        await env.set_vl(16)
        f32_inf = fp_lanes_from_float([float("inf")] * 8, 16)
        jobs = [
            # int32 -> fp32 exact
            (0x144, [_int32x4(1), _int32x4(1)], 0,
             cvt_i32_to_f32(_int32x4(1))),
            # int32 -> fp32 inexact: 2^24 + 1 cannot be represented exactly
            (0x144, [_int32x4(0x01000001), _int32x4(0x01000001)], FFLAG_NX,
             cvt_i32_to_f32(_int32x4(0x01000001))),
            # int32 -> fp16 overflow: 100000 -> +inf
            (0x0C4, [_int32x4(100000), _int32x4(100000)], FFLAG_OF | FFLAG_NX,
             f32_inf),
            # fp32 -> int32 exact
            (0x142, [_f32x4(42.0), _f32x4(42.0)], 0, _int32x4(42)),
            # fp32 -> int32 positive overflow saturates to INT32_MAX with NV
            (0x142, [_f32x4(1e20), _f32x4(1e20)], FFLAG_NV, _int32x4(0x7FFFFFFF)),
            # fp32 -> int32 negative overflow saturates to INT32_MIN with NV
            (0x142, [_f32x4(-1e20), _f32x4(-1e20)], FFLAG_NV, _int32x4(0x80000000)),
        ]
        expected_flags = []
        actual_flags = []
        expected_values = []
        actual_values = []
        for i, (opcode, srcs, flags, expected_data) in enumerate(jobs):
            pdest = 90 + i
            observed, vpwb = await _run_flag_job(
                env, FU_VFCVT, opcode, 1, 0, 0x30 + i, pdest, srcs
            )
            expected_flags.append((pdest, flags, 0))
            actual_flags.append(observed)
            expected_values.append((0, pdest, expected_data))
            actual_values.extend(vpwb)
        ut_check("M-CVT-FLAGS", expected=expected_flags, actual=actual_flags)
        ut_check("M-CVT-VALUE", expected=expected_values, actual=actual_values)
        finish = await env.finish(observe_cycles=3)
        assert finish["accepted"] == finish["completed"] == len(jobs)
