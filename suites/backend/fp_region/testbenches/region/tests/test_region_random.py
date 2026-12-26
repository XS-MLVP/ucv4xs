"""Reproducible random tests on the real FltRegionModule DUT.

Each test derives its Python RNG from the pytest option toffee_ut_seed (the
same value passed to the native DUT fixture), so targeted and full runs with
the task seed replay the same stimulus. Expectations come from the independent
IEEE-754 / RISC-V model; no DUT state is read to form an expectation.
Operand registers are preloaded per float format so NaN-boxing is always valid
for the format used by each operation.
"""
from __future__ import annotations

import random

import pytest

from suites.backend.fp_region.testbenches.region.checker import check_writebacks, expected_wb
from suites.backend.fp_region.testbenches.region.tests.scenario_helpers import preload
from suites.backend.fp_region.testbenches.region.transactions import (
    CMP_FCLASS,
    CMP_FEQ,
    CMP_FLE,
    CMP_FLEQ,
    CMP_FLT,
    CMP_FLTQ,
    FMT_BITS,
    FMT_F16,
    FMT_F32,
    FMT_F64,
    OP_FADD,
    OP_FMAX,
    OP_FMIN,
    OP_FSGNJ,
    OP_FSGNJN,
    OP_FSGNJX,
    OP_FSUB,
    alu_op,
    div_op,
    fcmp_op,
    fma_op,
    fmv_op,
    fp2fp_op,
    fp2int_op,
    mul_op,
)

SPECIAL_RAW = {
    FMT_F16: [0x0000, 0x8000, 0x7C00, 0xFC00, 0x7E00, 0x7C01, 0x0001, 0x83FF,
               0x0400, 0x7BFF, 0x3C00, 0xBC00, 0x4000, 0x4200, 0x3800, 0x0002],
    FMT_F32: [0x00000000, 0x80000000, 0x7F800000, 0xFF800000, 0x7FC00000,
               0x7F800001, 0x00000001, 0x807FFFFF, 0x00800000, 0x7F7FFFFF,
               0x3F800000, 0xBF800000, 0x40000000, 0x40400000, 0x3F000000,
               0x33800000, 0x4B000000, 0x3F7FFFFF, 0x3F800001],
    FMT_F64: [0x0000000000000000, 0x8000000000000000, 0x7FF0000000000000,
               0xFFF0000000000000, 0x7FF8000000000000, 0x7FF0000000000001,
               0x0000000000000001, 0x800FFFFFFFFFFFFF, 0x0010000000000000,
               0x7FEFFFFFFFFFFFFF, 0x3FF0000000000000, 0xBFF0000000000000,
               0x4000000000000000, 0x4008000000000000, 0x3FE0000000000000,
               0x3CA0000000000000, 0x4330000000000000],
}
FMTS = (FMT_F16, FMT_F32, FMT_F64)
FORMAT_REGS = {
    FMT_F16: tuple(range(1, 7)),
    FMT_F32: tuple(range(7, 13)),
    FMT_F64: tuple(range(13, 19)),
}


def _seed(request):
    return request.config.getoption("toffee_ut_seed")


def _rand_bits(rng, model, fmt):
    if rng.random() < 0.55:
        raw = rng.choice(SPECIAL_RAW[fmt])
    else:
        raw = rng.getrandbits(FMT_BITS[fmt])
    return model.box_value(fmt, raw)


def _events_for(events, robs):
    return [e for e in events if e.rob_value in robs]


def _preload_pool(env, rng, model):
    pool = {}
    for fmt, regs in FORMAT_REGS.items():
        for addr in regs:
            pool[addr] = _rand_bits(rng, model, fmt)
    return pool


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-FALU")
async def test_random_falu(region__env, ut_check, region__model, request):
    env = region__env
    model = region__model
    rng = random.Random(_seed(request))
    pool = _preload_pool(env, rng, model)
    await preload(env, pool)
    addsub_expected, misc_expected = [], []
    entries = []
    for i in range(4):
        fmt = rng.choice(FMTS)
        p0, p1 = rng.sample(FORMAT_REGS[fmt], 2)
        field = rng.choice((OP_FADD, OP_FSUB))
        rob, pdest = 30 + i, 200 + i
        u = alu_op(field, fmt, psrc_0=p0, psrc_1=p1, pdest=pdest, rob_value=rob)
        d, fl = model.fadd(fmt, pool[p0], pool[p1], sub=(field == OP_FSUB))
        addsub_expected.append(expected_wb(pipe=0, pdest=pdest, data=d,
                                           fflags=fl, rob_value=rob))
        entries.append((u, 0, 0))
    for i in range(4):
        fmt = rng.choice(FMTS)
        p0, p1 = rng.sample(FORMAT_REGS[fmt], 2)
        field = rng.choice((OP_FMIN, OP_FMAX, OP_FSGNJ, OP_FSGNJN, OP_FSGNJX))
        rob, pdest = 40 + i, 210 + i
        u = alu_op(field, fmt, psrc_0=p0, psrc_1=p1, pdest=pdest, rob_value=rob)
        if field in (OP_FMIN, OP_FMAX):
            d, fl = model.fminmax(fmt, pool[p0], pool[p1], is_max=(field == OP_FMAX))
        else:
            d, fl = model.fsgnj(fmt, pool[p0], pool[p1],
                                negate=(field == OP_FSGNJN), xor=(field == OP_FSGNJX))
        misc_expected.append(expected_wb(pipe=1, pdest=pdest, data=d,
                                         fflags=fl, rob_value=rob))
        entries.append((u, 1, 0))
    for u, g, s in entries:
        await env.offer(u, g, s)
    await env.finish(timeout_cycles=60, observe_cycles=2)
    check_writebacks(ut_check, "M-FALU-FADD", addsub_expected,
                     _events_for(env.events, set(range(30, 34))))
    check_writebacks(ut_check, "M-FALU-MISC", misc_expected,
                     _events_for(env.events, set(range(40, 44))))


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-FMUL")
async def test_random_fmul_fma(region__env, ut_check, region__model, request):
    env = region__env
    model = region__model
    rng = random.Random(_seed(request))
    pool = _preload_pool(env, rng, model)
    await preload(env, pool)
    mul_expected, fma_expected = [], []
    entries = []
    for i in range(4):
        fmt = rng.choice(FMTS)
        p0, p1 = rng.sample(FORMAT_REGS[fmt], 2)
        rob, pdest = 50 + i, 220 + i
        g = rng.choice((0, 1, 2, 3))
        u = mul_op(fmt, psrc_0=p0, psrc_1=p1, pdest=pdest, rob_value=rob)
        d, fl = model.fmul(fmt, pool[p0], pool[p1])
        mul_expected.append(expected_wb(pipe=g, pdest=pdest, data=d,
                                        fflags=fl, rob_value=rob))
        entries.append((u, g, 0))
    for i in range(4):
        fmt = rng.choice(FMTS)
        p0, p1, p2 = rng.sample(FORMAT_REGS[fmt], 3)
        rob, pdest = 60 + i, 230 + i
        g = rng.choice((0, 1, 2, 3))
        sub = bool(rng.getrandbits(1))
        u = fma_op(fmt, psrc_0=p0, psrc_1=p1, psrc_2=p2, pdest=pdest,
                   rob_value=rob, subtract=sub)
        d, fl = model.fma(fmt, pool[p0], pool[p1], pool[p2], subtract=sub)
        fma_expected.append(expected_wb(pipe=g, pdest=pdest, data=d,
                                        fflags=fl, rob_value=rob))
        entries.append((u, g, 0))
    for u, g, s in entries:
        await env.offer(u, g, s)
    await env.finish(timeout_cycles=80, observe_cycles=2)
    check_writebacks(ut_check, "M-FMUL-BASIC", mul_expected,
                     _events_for(env.events, set(range(50, 54))))
    check_writebacks(ut_check, "M-FMUL-FMA", fma_expected,
                     _events_for(env.events, set(range(60, 64))))


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-FDIV")
async def test_random_fdiv_sqrt(region__env, ut_check, region__model, request):
    env = region__env
    model = region__model
    rng = random.Random(_seed(request))
    pool = _preload_pool(env, rng, model)
    await preload(env, pool)
    div_expected, sqrt_expected = [], []
    entries = []
    for i in range(3):
        fmt = rng.choice(FMTS)
        p0, p1 = rng.sample(FORMAT_REGS[fmt], 2)
        rob, pdest = 70 + i, 240 + i
        g = rng.choice((1, 2))
        u = div_op(fmt, psrc_0=p0, psrc_1=p1, pdest=pdest, rob_value=rob)
        d, fl = model.fdiv(fmt, pool[p0], pool[p1])
        div_expected.append(expected_wb(pipe=g, pdest=pdest, data=d,
                                        fflags=fl, rob_value=rob))
        entries.append((u, g, 0))
    for i in range(3):
        fmt = rng.choice(FMTS)
        p0 = rng.choice(FORMAT_REGS[fmt])
        rob, pdest = 80 + i, 245 + i
        g = rng.choice((1, 2))
        u = div_op(fmt, psrc_0=p0, psrc_1=p0, pdest=pdest, rob_value=rob, sqrt=True)
        d, fl = model.fsqrt(fmt, pool[p0])
        sqrt_expected.append(expected_wb(pipe=g, pdest=pdest, data=d,
                                         fflags=fl, rob_value=rob))
        entries.append((u, g, 0))
    for u, g, s in entries:
        await env.offer(u, g, s)
    await env.finish(timeout_cycles=250, observe_cycles=2)
    check_writebacks(ut_check, "M-FDIV-DIV", div_expected,
                     _events_for(env.events, set(range(70, 73))))
    check_writebacks(ut_check, "M-FDIV-SQRT", sqrt_expected,
                     _events_for(env.events, set(range(80, 83))))


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-FCVT")
async def test_random_fcvt(region__env, ut_check, region__model, request):
    env = region__env
    model = region__model
    rng = random.Random(_seed(request))
    pool = _preload_pool(env, rng, model)
    await preload(env, pool)
    i2i_expected, fmv_expected = [], []
    entries = []
    for i in range(4):
        fmt = rng.choice(FMTS)
        p0 = rng.choice(FORMAT_REGS[fmt])
        width = rng.choice((16, 32, 64))
        unsigned = bool(rng.getrandbits(1))
        rm = rng.choice((0, 1, 2, 3, 4))
        rob, pdest = 90 + i, 250 + i
        u = fp2int_op(fmt, width, psrc_0=p0, pdest=pdest, rob_value=rob,
                      unsigned=unsigned, frm=rm)
        d, fl = model.fp2int(fmt, pool[p0], width, signed=not unsigned, rm=rm)
        i2i_expected.append(expected_wb(kind="gpWbNext", pipe=0, pdest=pdest,
                                        data=d, fflags=fl, rob_value=rob))
        entries.append((u, 0, 0))
    for i in range(2):
        src_fmt, dst_fmt = rng.sample(FMTS, 2)
        p0 = rng.choice(FORMAT_REGS[src_fmt])
        rob, pdest = 94 + i, 254 + i
        u = fp2fp_op(dst_fmt, src_fmt, psrc_0=p0, pdest=pdest, rob_value=rob)
        d, fl = model.fp2fp(dst_fmt, src_fmt, pool[p0])
        fmv_expected.append(expected_wb(pipe=0, pdest=pdest, data=d,
                                        fflags=fl, rob_value=rob))
        entries.append((u, 0, 0))
    # FltRegionModule has no GP read-data ports; FMV.W.X (GP->FP) is produced
    # upstream by the int region and enters via in_fromIntRegion_fpWbNext.
    # The legal MV direction in this module is FMV.X.W (FP->GP, sign-extended).
    for i in range(2):
        p0 = rng.choice(FORMAT_REGS[FMT_F32])
        rob, pdest = 96 + i, 120 + i
        u = fmv_op(FMT_F32, to_gp=True, psrc_0=p0, pdest=pdest, rob_value=rob)
        bits = pool[p0]
        d = model.fmv_x_w(bits, 32)
        fmv_expected.append(expected_wb(kind="gpWbNext", pipe=0, pdest=pdest,
                                        data=d, fflags=0, rob_value=rob))
        entries.append((u, 0, 0))
    for u, g, s in entries:
        await env.offer(u, g, s)
    await env.finish(timeout_cycles=60, observe_cycles=2)
    check_writebacks(ut_check, "M-FCVT-FP2INT", i2i_expected,
                     _events_for(env.events, set(range(90, 94))))
    check_writebacks(ut_check, "M-FCVT-FMV", fmv_expected,
                     _events_for(env.events, set(range(94, 98))))


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-FCMP")
async def test_random_fcmp(region__env, ut_check, region__model, request):
    env = region__env
    model = region__model
    rng = random.Random(_seed(request))
    pool = _preload_pool(env, rng, model)
    await preload(env, pool)
    cmp_expected, class_expected = [], []
    entries = []
    cmp_ops = [
        (CMP_FEQ, "feq"), (CMP_FLT, "flt"), (CMP_FLE, "fle"),
        (CMP_FLTQ, "fltq"), (CMP_FLEQ, "fleq"),
    ]
    for i in range(4):
        code, kind = rng.choice(cmp_ops)
        fmt = rng.choice(FMTS)
        p0, p1 = rng.sample(FORMAT_REGS[fmt], 2)
        rob, pdest = 100 + i, 130 + i
        u = fcmp_op(code, fmt, psrc_0=p0, psrc_1=p1, pdest=pdest, rob_value=rob)
        d, fl = model.fcmp(fmt, kind, pool[p0], pool[p1])
        cmp_expected.append(expected_wb(kind="gpWbNext", pipe=0, pdest=pdest,
                                        data=d, fflags=fl, rob_value=rob))
        entries.append((u, 0, 0))
    for i in range(2):
        fmt = rng.choice(FMTS)
        p0 = rng.choice(FORMAT_REGS[fmt])
        rob, pdest = 104 + i, 134 + i
        u = fcmp_op(CMP_FCLASS, fmt, psrc_0=p0, psrc_1=p0, pdest=pdest, rob_value=rob)
        d, fl = model.fcmp(fmt, "fclass", pool[p0], pool[p0])
        class_expected.append(expected_wb(kind="gpWbNext", pipe=0, pdest=pdest,
                                          data=d, fflags=fl, rob_value=rob))
        entries.append((u, 0, 0))
    for u, g, s in entries:
        await env.offer(u, g, s)
    await env.finish(timeout_cycles=60, observe_cycles=2)
    check_writebacks(ut_check, "M-FCMP-CMP", cmp_expected,
                     _events_for(env.events, set(range(100, 104))))
    check_writebacks(ut_check, "M-FCMP-CLASS", class_expected,
                     _events_for(env.events, set(range(104, 106))))


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-FRM")
async def test_random_frm(region__env, ut_check, region__model, request):
    env = region__env
    model = region__model
    rng = random.Random(_seed(request))
    pool = _preload_pool(env, rng, model)
    await preload(env, pool)
    expected = []
    entries = []
    for i in range(8):
        fmt = rng.choice(FMTS)
        p0, p1 = rng.sample(FORMAT_REGS[fmt], 2)
        rob, pdest = 110 + i, 140 + i
        uop_frm = rng.choice((0, 1, 2, 3, 4, 7))
        csr_frm = rng.choice((0, 1, 2, 3, 4))
        field = rng.choice((OP_FADD, OP_FSUB))
        u = alu_op(field, fmt, psrc_0=p0, psrc_1=p1, pdest=pdest, rob_value=rob,
                   frm=uop_frm)
        d, fl = model.fadd(fmt, pool[p0], pool[p1], rm=uop_frm, csr_frm=csr_frm,
                           sub=(field == OP_FSUB))
        expected.append(expected_wb(pipe=0, pdest=pdest, data=d, fflags=fl,
                                    rob_value=rob))
        entries.append((u, csr_frm))
    for u, csr_frm in entries:
        await env.set_csr_frm(csr_frm)
        await env.offer(u, 0, 0)
        # Dynamic frm (uop.frm == 7) is resolved at issue from the live
        # in_fromCSR_frm input; keep the CSR stable until this uop completes
        # before programming the next rounding mode.
        await env.finish(timeout_cycles=80, observe_cycles=0)
    await env.finish(timeout_cycles=80, observe_cycles=2)
    check_writebacks(ut_check, "M-FRM-ROUND", expected, env.events)
