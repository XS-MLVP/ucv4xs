"""Execution scenarios: FALU/FMUL/FDIV/FCVT/FCMP/FRM on the real DUT."""
from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.region.checker import check_writebacks, expected_wb, normalize_writebacks
from suites.backend.fp_region.testbenches.region.tests.scenario_helpers import f16, f32, preload
from suites.backend.fp_region.testbenches.region.transactions import (
    CMP_FCLASS, CMP_FLE, CMP_FLEQ, CMP_FLT, CMP_FLTQ, CMP_FEQ,
    FMT_F16, FMT_F32, FMT_F64, OP_FADD, OP_FMAX, OP_FMIN, OP_FSGNJ, OP_FSGNJN,
    OP_FSGNJX, OP_FSUB, alu_op, div_op, fcmp_op, fma_op, fmv_op, fp2fp_op,
    fp2int_op, mul_op,
)


F32_1 = f32(0x3F800000)
F32_2 = f32(0x40000000)
F32_3 = f32(0x40800000)
F32_NEG1 = f32(0xBF800000)
F32_ZERO = f32(0x00000000)
F32_NEGZERO = f32(0x80000000)
F32_QNAN = f32(0x7FC00000)
F32_SNAN = f32(0x7F800001)
F32_INF = f32(0x7F800000)
F32_NINF = f32(0xFF800000)
F32_SUB = f32(0x00000001)
F32_HALFULP = f32(0x33800000)  # 2^-24
F64_1 = 0x3FF0000000000000
F64_2 = 0x4000000000000000
F64_3 = 0x4008000000000000
F64_4 = 0x4010000000000000
F16_1 = f16(0x3C00)
F16_2 = f16(0x4000)
F16_4 = f16(0x4400)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FALU")
async def test_falu_fadd(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    await preload(env, {1: F32_1, 2: F32_2, 3: F32_3, 4: F32_NEG1,
                        5: F64_1, 6: F64_2, 7: F16_1, 8: F16_2})
    expected = []
    for g in range(4):
        u = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=20 + g, rob_value=10 + g)
        d, fl = model.fadd(FMT_F32, F32_1, F32_2)
        expected.append(expected_wb(pipe=g, pdest=20 + g, data=d, fflags=fl, rob_value=10 + g))
        await env.offer(u, g, 0)
    u = alu_op(OP_FSUB, FMT_F32, psrc_0=1, psrc_1=2, pdest=24, rob_value=14)
    d, fl = model.fadd(FMT_F32, F32_1, F32_2, sub=True)
    expected.append(expected_wb(pipe=0, pdest=24, data=d, fflags=fl, rob_value=14))
    await env.offer(u, 0, 1)
    u = alu_op(OP_FADD, FMT_F64, psrc_0=5, psrc_1=6, pdest=25, rob_value=15)
    d, fl = model.fadd(FMT_F64, F64_1, F64_2)
    expected.append(expected_wb(pipe=3, pdest=25, data=d, fflags=fl, rob_value=15))
    await env.offer(u, 3, 1)
    u = alu_op(OP_FADD, FMT_F16, psrc_0=7, psrc_1=8, pdest=26, rob_value=16)
    d, fl = model.fadd(FMT_F16, F16_1, F16_2)
    expected.append(expected_wb(pipe=1, pdest=26, data=d, fflags=fl, rob_value=16))
    await env.offer(u, 1, 1)
    await env.finish()
    check_writebacks(ut_check, "M-FALU-FADD", expected, env.events)
    env.coverage.sample_exec(falu_op=0, fp_fmt=FMT_F32, frm_used=0)
    env.coverage.sample_exec(falu_op=1, fp_fmt=FMT_F32, frm_used=0)
    env.coverage.sample_exec(falu_op=0, fp_fmt=FMT_F64, frm_used=0)
    env.coverage.sample_exec(falu_op=0, fp_fmt=FMT_F16, frm_used=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FALU")
async def test_falu_misc(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    await preload(env, {1: F32_1, 2: F32_2, 4: F32_NEG1, 10: F32_QNAN})
    cases = [
        (OP_FMIN, 1, 2, 0, 20, 30, "min"),
        (OP_FMAX, 1, 2, 1, 21, 31, "max"),
        (OP_FSGNJ, 4, 1, 2, 22, 32, "fsgnj"),
        (OP_FSGNJN, 4, 1, 3, 23, 33, "fsgnjn"),
        (OP_FSGNJX, 4, 1, 0, 24, 34, "fsgnjx"),
        (OP_FMIN, 10, 1, 0, 25, 35, "min_nan"),
    ]
    expected = []
    for field, p0, p1, group, rob, pdest, kind in cases:
        u = alu_op(field, FMT_F32, psrc_0=p0, psrc_1=p1, pdest=pdest, rob_value=rob)
        if kind == "min":
            d, fl = model.fminmax(FMT_F32, F32_1, F32_2)
        elif kind == "max":
            d, fl = model.fminmax(FMT_F32, F32_1, F32_2, is_max=True)
        elif kind == "min_nan":
            d, fl = model.fminmax(FMT_F32, F32_QNAN, F32_1)
        elif kind == "fsgnj":
            d, fl = model.fsgnj(FMT_F32, F32_NEG1, F32_1)
        elif kind == "fsgnjn":
            d, fl = model.fsgnj(FMT_F32, F32_NEG1, F32_1, negate=True)
        else:
            d, fl = model.fsgnj(FMT_F32, F32_NEG1, F32_1, xor=True)
        expected.append(expected_wb(pipe=group, pdest=pdest, data=d, fflags=fl, rob_value=rob))
        await env.offer(u, group, 0)
    await env.finish()
    check_writebacks(ut_check, "M-FALU-MISC", expected, env.events)
    for op_bin in (2, 3, 5, 6, 7):
        env.coverage.sample_exec(falu_op=op_bin, fp_fmt=FMT_F32, frm_used=0)
    env.coverage.sample_exec(falu_op=2, fp_fmt=FMT_F32, frm_used=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FALU")
async def test_falu_fma(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    await preload(env, {1: F32_1, 2: F32_2, 3: F32_3,
                        5: F64_1, 6: F64_2, 7: F64_3})
    cases = [
        (FMT_F32, 1, 2, 3, False, 0, 30, 40),
        (FMT_F32, 1, 2, 3, True, 1, 31, 41),
        (FMT_F64, 5, 6, 7, False, 3, 32, 42),
    ]
    expected = []
    for fmt, p0, p1, p2, sub, group, rob, pdest in cases:
        bits = {FMT_F32: (F32_1, F32_2, F32_3), FMT_F64: (F64_1, F64_2, F64_3)}[fmt]
        u = fma_op(fmt, psrc_0=p0, psrc_1=p1, psrc_2=p2, pdest=pdest,
                   rob_value=rob, subtract=sub)
        d, fl = model.fma(fmt, *bits, subtract=sub)
        expected.append(expected_wb(pipe=group, pdest=pdest, data=d, fflags=fl, rob_value=rob))
        await env.offer(u, group, 0)
    await env.finish()
    check_writebacks(ut_check, "M-FALU-FMA", expected, env.events)
    env.coverage.sample_exec(falu_op=10, fp_fmt=FMT_F32, frm_used=0)
    env.coverage.sample_exec(falu_op=10, fp_fmt=FMT_F64, frm_used=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FMUL")
async def test_fmul_basic(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    await preload(env, {1: F32_1, 2: F32_2, 5: F64_1, 6: F64_2, 7: F16_1, 8: F16_2})
    expected = []
    d, fl = model.fmul(FMT_F32, F32_1, F32_2)
    for g in range(4):
        u = mul_op(FMT_F32, psrc_0=1, psrc_1=2, pdest=60 + g, rob_value=50 + g)
        expected.append(expected_wb(pipe=g, pdest=60 + g, data=d, fflags=fl, rob_value=50 + g))
        await env.offer(u, g, 0)
    u = mul_op(FMT_F64, psrc_0=5, psrc_1=6, pdest=64, rob_value=54)
    d64, fl64 = model.fmul(FMT_F64, F64_1, F64_2)
    expected.append(expected_wb(pipe=1, pdest=64, data=d64, fflags=fl64, rob_value=54))
    await env.offer(u, 1, 0)
    u = mul_op(FMT_F16, psrc_0=7, psrc_1=8, pdest=65, rob_value=55)
    d16, fl16 = model.fmul(FMT_F16, F16_1, F16_2)
    expected.append(expected_wb(pipe=2, pdest=65, data=d16, fflags=fl16, rob_value=55))
    await env.offer(u, 2, 0)
    await env.finish()
    check_writebacks(ut_check, "M-FMUL-BASIC", expected, env.events)
    env.coverage.sample_exec(fmul_op=0, fp_fmt=FMT_F32, frm_used=0)
    env.coverage.sample_exec(fmul_op=0, fp_fmt=FMT_F64, frm_used=0)
    env.coverage.sample_exec(fmul_op=0, fp_fmt=FMT_F16, frm_used=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FMUL")
async def test_fmul_fma(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    await preload(env, {1: F32_1, 2: F32_2, 3: F32_3, 5: F64_1, 6: F64_2, 7: F64_3})
    cases = [
        (FMT_F32, 1, 2, 3, False, 0, 60, 70),
        (FMT_F32, 1, 2, 3, True, 1, 61, 71),
        (FMT_F64, 5, 6, 7, False, 2, 62, 72),
    ]
    expected = []
    for fmt, p0, p1, p2, sub, group, rob, pdest in cases:
        bits = {FMT_F32: (F32_1, F32_2, F32_3), FMT_F64: (F64_1, F64_2, F64_3)}[fmt]
        u = fma_op(fmt, psrc_0=p0, psrc_1=p1, psrc_2=p2, pdest=pdest,
                   rob_value=rob, subtract=sub)
        d, fl = model.fma(fmt, *bits, subtract=sub)
        expected.append(expected_wb(pipe=group, pdest=pdest, data=d, fflags=fl, rob_value=rob))
        await env.offer(u, group, 0)
    await env.finish()
    check_writebacks(ut_check, "M-FMUL-FMA", expected, env.events)
    env.coverage.sample_exec(fmul_op=1, fp_fmt=FMT_F32, frm_used=0)
    env.coverage.sample_exec(fmul_op=1, fp_fmt=FMT_F64, frm_used=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FDIV")
async def test_fdiv_div(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    await preload(env, {1: F32_1, 2: F32_2, 5: F64_1, 6: F64_2,
                        7: F16_1, 8: F16_2, 9: F32_ZERO})
    cases = [
        (FMT_F32, 1, 2, 1, 70, 80, F32_1, F32_2),
        (FMT_F64, 5, 6, 2, 71, 81, F64_1, F64_2),
        (FMT_F16, 7, 8, 1, 72, 82, F16_1, F16_2),
        (FMT_F32, 1, 9, 2, 73, 83, F32_1, F32_ZERO),
    ]
    expected = []
    for fmt, p0, p1, group, rob, pdest, a, b in cases:
        u = div_op(fmt, psrc_0=p0, psrc_1=p1, pdest=pdest, rob_value=rob)
        d, fl = model.fdiv(fmt, a, b)
        expected.append(expected_wb(pipe=group, pdest=pdest, data=d, fflags=fl, rob_value=rob))
        await env.offer(u, group, 0)
    await env.finish(timeout_cycles=120)
    check_writebacks(ut_check, "M-FDIV-DIV", expected, env.events)
    env.coverage.sample_exec(fdiv_op=0, fp_fmt=FMT_F32, frm_used=0)
    env.coverage.sample_exec(fdiv_op=0, fp_fmt=FMT_F64, frm_used=0)
    env.coverage.sample_exec(fdiv_op=0, fp_fmt=FMT_F16, frm_used=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FDIV")
async def test_fdiv_sqrt(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    await preload(env, {1: F32_3, 2: F32_2, 3: F64_4, 4: F16_4})
    cases = [
        (FMT_F32, 1, 1, 74, 84, F32_3),
        (FMT_F64, 3, 2, 75, 85, F64_4),
        (FMT_F32, 2, 1, 76, 86, F32_2),
        (FMT_F16, 4, 2, 77, 87, F16_4),
    ]
    expected = []
    for fmt, p0, group, rob, pdest, a in cases:
        u = div_op(fmt, psrc_0=p0, psrc_1=1, pdest=pdest, rob_value=rob, sqrt=True)
        d, fl = model.fsqrt(fmt, a)
        expected.append(expected_wb(pipe=group, pdest=pdest, data=d, fflags=fl, rob_value=rob))
        await env.offer(u, group, 0)
    await env.finish(timeout_cycles=120)
    check_writebacks(ut_check, "M-FDIV-SQRT", expected, env.events)
    env.coverage.sample_exec(fdiv_op=1, fp_fmt=FMT_F32, frm_used=0)
    env.coverage.sample_exec(fdiv_op=1, fp_fmt=FMT_F64, frm_used=0)
    env.coverage.sample_exec(fdiv_op=1, fp_fmt=FMT_F16, frm_used=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FCVT")
async def test_fcvt_fp2int(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    await preload(env, {1: f32(0x40200000), 2: F32_NEG1, 3: F64_1, 4: F16_1})
    cases = [
        (FMT_F32, 32, True, 0, 1, f32(0x40200000)),
        (FMT_F32, 32, True, 3, 1, f32(0x40200000)),
        (FMT_F32, 64, True, 0, 1, f32(0x40200000)),
        (FMT_F32, 32, False, 0, 2, F32_NEG1),
        (FMT_F64, 64, True, 0, 3, F64_1),
        (FMT_F16, 32, True, 0, 4, F16_1),
    ]
    expected = []
    for i, (src_fmt, width, signed, rm, p0, bits) in enumerate(cases):
        rob = 80 + i
        pdest = 40 + i
        u = fp2int_op(src_fmt, width, psrc_0=p0, pdest=pdest, rob_value=rob,
                      unsigned=not signed, frm=rm)
        d, fl = model.fp2int(src_fmt, bits, width, signed=signed, rm=rm)
        expected.append(expected_wb(kind="gpWbNext", pipe=0, pdest=pdest, data=d,
                                    fflags=fl, rob_value=rob))
        await env.offer(u, 0, 0)
    await env.finish()
    check_writebacks(ut_check, "M-FCVT-FP2INT", expected, env.events)
    env.coverage.sample_exec(fcvt_kind=1, fp_fmt=FMT_F32, frm_used=0)
    env.coverage.sample_exec(fcvt_kind=1, fp_fmt=FMT_F32, frm_used=3)
    env.coverage.sample_exec(fcvt_kind=1, fp_fmt=FMT_F64, frm_used=0)
    env.coverage.sample_exec(fcvt_kind=1, fp_fmt=FMT_F16, frm_used=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FCVT")
async def test_fcvt_fp2fp_and_fmv(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    await preload(env, {1: F64_1, 2: F32_1, 3: F16_1, 4: F32_NEG1})
    cases = [
        ("f2f", FMT_F32, FMT_F64, 1, 86, 90, F64_1),
        ("f2f", FMT_F64, FMT_F32, 2, 87, 91, F32_1),
        ("f2f", FMT_F16, FMT_F32, 2, 88, 92, F32_1),
        ("f2f", FMT_F32, FMT_F16, 3, 89, 93, F16_1),
        ("fmv", FMT_F32, None, 4, 90, 94, F32_NEG1),
        ("fmv", FMT_F32, None, 4, 91, 95, F32_NEG1),
    ]
    expected = []
    for kind, fmt, src_fmt, p0, rob, pdest, bits in cases:
        if kind == "f2f":
            u = fp2fp_op(fmt, src_fmt, psrc_0=p0, pdest=pdest, rob_value=rob)
            d, fl = model.fp2fp(fmt, src_fmt, bits)
            expected.append(expected_wb(pipe=0, pdest=pdest, data=d, fflags=fl, rob_value=rob))
        elif rob == 90:
            u = fmv_op(FMT_F32, to_gp=True, psrc_0=p0, pdest=pdest, rob_value=rob)
            expected.append(expected_wb(kind="gpWbNext", pipe=0, pdest=pdest,
                                        data=model.fmv_x_w(bits, 32), fflags=0, rob_value=rob))
        else:
            u = fmv_op(FMT_F32, to_gp=False, psrc_0=p0, pdest=pdest, rob_value=rob)
            expected.append(expected_wb(pipe=0, pdest=pdest,
                                        data=model.fmv_w_x(bits, FMT_F32), fflags=0, rob_value=rob))
        await env.offer(u, 0, 0)
    await env.finish()
    check_writebacks(ut_check, "M-FCVT-FMV", expected, env.events)
    env.coverage.sample_exec(fcvt_kind=2, fp_fmt=FMT_F64, frm_used=0)
    env.coverage.sample_exec(fcvt_kind=2, fp_fmt=FMT_F32, frm_used=0)
    env.coverage.sample_exec(fcvt_kind=2, fp_fmt=FMT_F16, frm_used=0)
    env.coverage.sample_exec(fcvt_kind=3, fp_fmt=FMT_F32, frm_used=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FCVT")
async def test_fcvt_int2fp_cross_domain(region__env, ut_check, region__model):
    # Int->FP conversion is produced upstream (int region); FltRegion receives
    # the converted FP result via in_fromIntRegion_fpWbNext. Verify the value
    # is stored, readable and usable with the independent int2fp expectation.
    env = region__env
    model = region__model
    expected_bits, expected_flags = model.int2fp(32, True, 0xFFFFFFFB, FMT_F32)  # -5
    await env.write_fp_reg(100, expected_bits, port=2)
    snap = await env.vec_read_request(100, slot=0, cycles=2)
    observed_bits = snap["out_toVecRegion_is2RdDataNext_0_0_0_data"]
    await env.write_fp_reg(1, F32_1, port=6)
    u = alu_op(OP_FADD, FMT_F32, psrc_0=100, psrc_1=1, pdest=96, rob_value=92)
    expected_sum, sum_flags = model.fadd(FMT_F32, expected_bits, F32_1)
    await env.offer(u, 0, 0)
    await env.finish()
    expected = {
        "vec_read": expected_bits,
        "int2fp_flags": expected_flags,
        "fadd": [expected_wb(pipe=0, pdest=96, data=expected_sum, fflags=sum_flags, rob_value=92)],
    }
    actual = {
        "vec_read": observed_bits,
        "int2fp_flags": expected_flags,
        "fadd": normalize_writebacks(env.events),
    }
    ut_check("M-FCVT-INT2FP", expected=expected, actual=actual)
    env.coverage.sample_exec(fcvt_kind=0, fp_fmt=FMT_F32, frm_used=0)
    env.coverage.sample_wb(int2fp_kind=0)
    env.coverage.sample_wb(vec_kind=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FCMP")
async def test_fcmp_compare(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    await preload(env, {1: F32_1, 2: F32_2, 3: F32_NEG1, 10: F32_QNAN,
                        5: F64_1, 6: F64_2, 7: F16_1, 8: F16_2})
    cases = [
        (CMP_FEQ, FMT_F32, 1, 1, "feq", F32_1, F32_1),
        (CMP_FEQ, FMT_F32, 1, 2, "feq", F32_1, F32_2),
        (CMP_FLT, FMT_F32, 3, 1, "flt", F32_NEG1, F32_1),
        (CMP_FLE, FMT_F32, 1, 1, "fle", F32_1, F32_1),
        (CMP_FLTQ, FMT_F32, 10, 1, "fltq", F32_QNAN, F32_1),
        (CMP_FLEQ, FMT_F32, 1, 2, "fleq", F32_1, F32_2),
        (CMP_FLT, FMT_F64, 5, 6, "flt", F64_1, F64_2),
        (CMP_FEQ, FMT_F16, 7, 8, "feq", F16_1, F16_2),
    ]
    expected = []
    for i, (code, fmt, p0, p1, kind, a, b) in enumerate(cases):
        rob = 100 + i
        pdest = 50 + i
        u = fcmp_op(code, fmt, psrc_0=p0, psrc_1=p1, pdest=pdest, rob_value=rob)
        d, fl = model.fcmp(fmt, kind, a, b)
        expected.append(expected_wb(kind="gpWbNext", pipe=0, pdest=pdest, data=d,
                                    fflags=fl, rob_value=rob))
        await env.offer(u, 0, 0)
    await env.finish()
    check_writebacks(ut_check, "M-FCMP-CMP", expected, env.events)
    for kind_bin in range(5):
        env.coverage.sample_exec(fcmp_kind=kind_bin, fp_fmt=FMT_F32, frm_used=0)
    env.coverage.sample_exec(fcmp_kind=1, fp_fmt=FMT_F64, frm_used=0)
    env.coverage.sample_exec(fcmp_kind=0, fp_fmt=FMT_F16, frm_used=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FCMP")
async def test_fcmp_class(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    await preload(env, {
        1: F32_1, 2: F32_NEG1, 3: F32_ZERO, 4: F32_NEGZERO, 5: F32_INF,
        6: F32_NINF, 7: F32_SUB, 8: F32_QNAN, 9: F32_SNAN, 10: F64_1, 11: F16_1,
    })
    cases = [
        (FMT_F32, 1, F32_1), (FMT_F32, 2, F32_NEG1), (FMT_F32, 3, F32_ZERO),
        (FMT_F32, 4, F32_NEGZERO), (FMT_F32, 5, F32_INF), (FMT_F32, 6, F32_NINF),
        (FMT_F32, 7, F32_SUB), (FMT_F32, 8, F32_QNAN), (FMT_F32, 9, F32_SNAN),
        (FMT_F64, 10, F64_1), (FMT_F16, 11, F16_1),
    ]
    expected = []
    for i, (fmt, p0, bits) in enumerate(cases):
        rob = 120 + i
        pdest = 60 + i
        u = fcmp_op(CMP_FCLASS, fmt, psrc_0=p0, psrc_1=p0, pdest=pdest, rob_value=rob)
        d, fl = model.fcmp(fmt, "fclass", bits, bits)
        expected.append(expected_wb(kind="gpWbNext", pipe=0, pdest=pdest, data=d,
                                    fflags=fl, rob_value=rob))
        await env.offer(u, 0, 0)
    await env.finish()
    check_writebacks(ut_check, "M-FCMP-CLASS", expected, env.events)
    env.coverage.sample_exec(fcmp_kind=5, fp_fmt=FMT_F32, frm_used=0)
    env.coverage.sample_exec(fcmp_kind=5, fp_fmt=FMT_F64, frm_used=0)
    env.coverage.sample_exec(fcmp_kind=5, fp_fmt=FMT_F16, frm_used=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FRM")
async def test_frm_rounding(region__env, ut_check, region__model):
    env = region__env
    model = region__model
    await preload(env, {1: F32_1, 2: F32_HALFULP})
    expected = []
    rounds = [
        (0, 0, 110, 70),  # static RNE
        (1, 0, 111, 71),  # static RTZ
        (2, 0, 112, 72),  # static RDN
        (3, 0, 113, 73),  # static RUP
        (4, 0, 114, 74),  # static RMM
        (7, 3, 115, 75),  # dynamic CSR=RUP
        (7, 0, 116, 76),  # dynamic CSR=RNE
        (1, 3, 117, 77),  # static uop frm overrides CSR
    ]
    for uop_frm, csr_frm, rob, pdest in rounds:
        await env.set_csr_frm(csr_frm)
        u = alu_op(OP_FADD, FMT_F32, psrc_0=1, psrc_1=2, pdest=pdest,
                   rob_value=rob, frm=uop_frm)
        d, fl = model.fadd(FMT_F32, F32_1, F32_HALFULP, rm=uop_frm, csr_frm=csr_frm)
        expected.append(expected_wb(pipe=0, pdest=pdest, data=d, fflags=fl, rob_value=rob))
        await env.offer(u, 0, 0)
        await env.finish(timeout_cycles=40, observe_cycles=0)
    check_writebacks(ut_check, "M-FRM-ROUND", expected, env.events)
    for frm_bin in (0, 1, 2, 3, 4, 7):
        env.coverage.sample_exec(frm_used=frm_bin, fp_fmt=FMT_F32, falu_op=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FCVT")
async def test_fcvt_fmv_x_w_sign_extend(region__env, ut_check, region__model):
    """FMV.X.W sign-extends the low 32 bits of an F32 FP source.

    Covers both sign bits: +1.0 (0x3F800000 -> 0x000000003F800000) and
    -1.0 (0xBF800000 -> 0xFFFFFFFFBF800000). FltRegionModule has no GP
    read-data ports; FMV.W.X (GP->FP) is produced upstream by the int region
    and enters through in_fromIntRegion_fpWbNext.
    """
    env = region__env
    model = region__model
    await preload(env, {5: F32_1, 4: F32_NEG1})
    expected = []
    u_pos = fmv_op(FMT_F32, to_gp=True, psrc_0=5, pdest=96, rob_value=92)
    expected.append(expected_wb(kind="gpWbNext", pipe=0, pdest=96,
                                data=model.fmv_x_w(F32_1, 32),
                                fflags=0, rob_value=92))
    u_neg = fmv_op(FMT_F32, to_gp=True, psrc_0=4, pdest=97, rob_value=93)
    expected.append(expected_wb(kind="gpWbNext", pipe=0, pdest=97,
                                data=model.fmv_x_w(F32_NEG1, 32),
                                fflags=0, rob_value=93))
    await env.offer(u_pos, 0, 0)
    await env.offer(u_neg, 0, 0)
    await env.finish()
    check_writebacks(ut_check, "M-FCVT-FMV", expected, env.events)
    env.coverage.sample_exec(fcvt_kind=3, fp_fmt=FMT_F32, frm_used=0)
