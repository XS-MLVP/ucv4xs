"""Known-answer self-checks for the independent reference model."""
from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.region import model as m
from suites.backend.fp_region.testbenches.region.transactions import FMT_F16, FMT_F32, FMT_F64


def f32(bits):
    return 0xFFFFFFFF00000000 | (bits & 0xFFFFFFFF)


def f16(bits):
    return 0xFFFFFFFFFFFF0000 | (bits & 0xFFFF)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_fadd_known_answers(region__model):
    model = region__model
    assert model is m
    a, b = f32(0x3F800000), f32(0x40000000)  # 1.0 + 2.0
    assert m.fadd(FMT_F32, a, b) == (f32(0x40400000), 0)
    assert m.fadd(FMT_F32, a, b, sub=True) == (f32(0xBF800000), 0)
    assert m.fadd(FMT_F64, 0x3FF0000000000000, 0x4000000000000000) == (0x4008000000000000, 0)
    assert m.fadd(FMT_F16, f16(0x3C00), f16(0x4000)) == (f16(0x4200), 0)
    # Inf + -Inf invalid, NaN propagation, signaling NaN
    assert m.fadd(FMT_F32, f32(0x7F800000), f32(0xFF800000)) == (f32(0x7FC00000), m.NV)
    assert m.fadd(FMT_F32, f32(0x7FC00000), b) == (f32(0x7FC00000), 0)
    assert m.fadd(FMT_F32, f32(0x7F800001), b) == (f32(0x7FC00000), m.NV)
    # overflow and inexact subnormal underflow
    assert m.fmul(FMT_F32, f32(0x7F7FFFFF), f32(0x40000000)) == (f32(0x7F800000), m.OF | m.NX)
    assert m.fmul(FMT_F32, f32(0x00000001), f32(0x3F000000)) == (f32(0x00000000), m.UF | m.NX)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_mul_fma_div_sqrt_known_answers(region__model):
    model = region__model
    assert model is m
    a, b, c = f32(0x3F800000), f32(0x40000000), f32(0x40800000)
    assert m.fmul(FMT_F32, a, b) == (f32(0x40000000), 0)
    assert m.fma(FMT_F32, a, b, c) == (f32(0x40C00000), 0)
    assert m.fma(FMT_F32, a, b, c, subtract=True) == (f32(0xC0000000), 0)
    assert m.fdiv(FMT_F32, a, b) == (f32(0x3F000000), 0)
    assert m.fdiv(FMT_F32, a, f32(0x00000000)) == (f32(0x7F800000), m.DZ)
    assert m.fdiv(FMT_F32, f32(0x00000000), f32(0x00000000)) == (f32(0x7FC00000), m.NV)
    assert m.fsqrt(FMT_F32, f32(0x40800000)) == (f32(0x40000000), 0)
    root2, flags = m.fsqrt(FMT_F32, f32(0x40000000))
    assert root2 == f32(0x3FB504F3)
    assert flags == m.NX
    assert m.fsqrt(FMT_F32, f32(0xBF800000)) == (f32(0x7FC00000), m.NV)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_misc_ops_and_compare(region__model):
    model = region__model
    assert model is m
    a, b = f32(0x3F800000), f32(0xBF800000)
    assert m.fminmax(FMT_F32, a, b) == (f32(0xBF800000), 0)
    assert m.fminmax(FMT_F32, a, b, is_max=True) == (f32(0x3F800000), 0)
    assert m.fminmax(FMT_F32, f32(0x7FC00000), a) == (a, 0)
    assert m.fsgnj(FMT_F32, a, b) == (b, 0)
    assert m.fsgnj(FMT_F32, a, b, negate=True) == (a, 0)
    assert m.fsgnj(FMT_F32, a, b, xor=True) == (b, 0)
    assert m.fcmp(FMT_F32, "feq", a, a) == (1, 0)
    assert m.fcmp(FMT_F32, "feq", a, b) == (0, 0)
    assert m.fcmp(FMT_F32, "flt", b, a) == (1, 0)
    assert m.fcmp(FMT_F32, "fle", a, a) == (1, 0)
    assert m.fcmp(FMT_F32, "fclass", a, a) == (0x40, 0)
    assert m.fcmp(FMT_F32, "fclass", f32(0xFF800000), a) == (0x01, 0)
    assert m.fcmp(FMT_F32, "flt", f32(0x7FC00000), a) == (0, m.NV)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_conversions_known_answers(region__model):
    model = region__model
    assert model is m
    assert m.fp2int(FMT_F32, f32(0x40200000), 32, signed=True, rm=0) == (2, m.NX)  # 2.5 RNE -> 2
    assert m.fp2int(FMT_F32, f32(0x40200000), 32, signed=True, rm=3) == (3, m.NX)
    assert m.fp2int(FMT_F32, f32(0xBF800000), 32, signed=False, rm=0) == (0, m.NV)
    assert m.fp2int(FMT_F64, 0x3FF0000000000000, 64, signed=True) == (1, 0)
    assert m.fp2int(FMT_F64, 0x7FF8000000000000, 64, signed=True) == (0x7FFFFFFFFFFFFFFF, m.NV)
    assert m.int2fp(32, True, 0xFFFFFFFB, FMT_F32) == (f32(0xC0A00000), 0)  # -5.0f32
    assert m.fp2fp(FMT_F32, FMT_F64, 0x3FF0000000000000) == (f32(0x3F800000), 0)
    assert m.fp2fp(FMT_F64, FMT_F32, f32(0x3F800000)) == (0x3FF0000000000000, 0)
    assert m.fp2fp(FMT_F16, FMT_F32, f32(0x3F800000)) == (f16(0x3C00), 0)
    assert m.fp2fp(FMT_F32, FMT_F16, f16(0x3C00)) == (f32(0x3F800000), 0)
    assert m.fmv_x_w(f32(0xBF800000), 32) == 0xFFFFFFFFBF800000
    assert m.fmv_w_x(0xFFFFFFFFBF800000, FMT_F32) == f32(0xBF800000)
