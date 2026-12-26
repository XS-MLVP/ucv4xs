"""Independent IEEE-754 / RISC-V floating-point reference model.

Source of truth for expectations is the public RISC-V F/D/Zfh semantics and
IEEE-754 arithmetic implemented here with exact rational arithmetic and
decimal high-precision square roots. It does not read DUT signals or copy the
RTL algorithms.

Values are 64-bit register encodings: F16 and F32 are NaN-boxed (upper bits
ones) on outputs; F64 is the full 64-bit pattern. fflags use the RISC-V bit
layout: NX=1, UF=2, OF=4, DZ=8, NV=16.
"""

from __future__ import annotations

import math
from decimal import Decimal, localcontext
from fractions import Fraction

from suites.backend.fp_region.testbenches.region.transactions import FMT_F16, FMT_F32, FMT_F64

NX = 1
UF = 2
OF = 4
DZ = 8
NV = 16

FORMATS = {
    FMT_F16: (5, 10, 15),
    FMT_F32: (8, 23, 31),
    FMT_F64: (11, 52, 63),
}
BOX = {
    FMT_F16: 0xFFFFFFFFFFFF0000,
    FMT_F32: 0xFFFFFFFF00000000,
    FMT_F64: 0,
}
CANON_NAN = {
    FMT_F16: 0x7E00,
    FMT_F32: 0x7FC00000,
    FMT_F64: 0x7FF8000000000000,
}


def _fmt(fmt):
    if fmt not in FORMATS:
        raise ValueError(f"unsupported format {fmt}")
    return FORMATS[fmt]


def _raw(fmt, bits):
    e, m, total = _fmt(fmt)
    return bits & ((1 << (e + m + 1)) - 1)


def box_value(fmt, raw):
    return BOX[fmt] | raw


def canon_nan(fmt):
    return box_value(fmt, CANON_NAN[fmt])


def decode(fmt, bits):
    e_bits, m_bits, _ = _fmt(fmt)
    raw = _raw(fmt, bits)
    bias = (1 << (e_bits - 1)) - 1
    sign = (raw >> (e_bits + m_bits)) & 1
    exp = (raw >> m_bits) & ((1 << e_bits) - 1)
    frac = raw & ((1 << m_bits) - 1)
    if exp == (1 << e_bits) - 1:
        if frac == 0:
            return {"kind": "inf", "sign": sign, "raw": raw, "snan": False}
        snan = ((frac >> (m_bits - 1)) & 1) == 0
        return {"kind": "nan", "sign": sign, "raw": raw, "snan": snan}
    if exp == 0:
        if frac == 0:
            return {"kind": "zero", "sign": sign, "raw": raw, "snan": False}
        mag = Fraction(frac, 1) * Fraction(1, 1 << (m_bits - bias + e_bits - 1 - e_bits + bias - 0)) if False else None
        # subnormal value = frac * 2^(1-bias-M)
        mag = Fraction(frac) * (Fraction(2) ** (1 - bias - m_bits))
        return {"kind": "finite", "sign": sign, "mag": mag, "raw": raw, "snan": False}
    mant = (1 << m_bits) | frac
    exp_unbiased = exp - bias
    mag = Fraction(mant) * (Fraction(2) ** (exp_unbiased - m_bits))
    return {"kind": "finite", "sign": sign, "mag": mag, "raw": raw, "snan": False}


def _value(d):
    if d["kind"] == "zero":
        return Fraction(0)
    if d["kind"] == "finite":
        return -d["mag"] if d["sign"] else d["mag"]
    return None


def _round_up(rm, sign, q, rem):
    if rem == 0:
        return False
    if rm == 0:
        half = Fraction(1, 2)
        if rem > half:
            return True
        if rem < half:
            return False
        return (q & 1) == 1
    if rm == 1:
        return False
    if rm == 2:
        return sign == 1
    if rm == 3:
        return sign == 0
    if rm == 4:
        return rem >= Fraction(1, 2)
    raise ValueError(f"unsupported rounding mode {rm}")


def _floor_log2(mag):
    p, q = mag.numerator, mag.denominator
    e = p.bit_length() - q.bit_length()
    if e >= 0:
        if p < (q << e):
            e -= 1
    else:
        if (p << (-e)) < q:
            e -= 1
    return e


def round_mag(fmt, sign, mag, rm=0, *, flags=None):
    """Round a non-negative exact Fraction to fmt, returning boxed bits."""
    if flags is None:
        flags = [0]
    e_bits, m_bits, _ = _fmt(fmt)
    bias = (1 << (e_bits - 1)) - 1
    emin = 1 - bias
    emax = bias
    max_exp_field = (1 << e_bits) - 2

    if mag == 0:
        raw = sign << (e_bits + m_bits)
        return box_value(fmt, raw)

    e = _floor_log2(mag)
    if e > emax:
        # overflow before rounding
        flags[0] |= OF | NX
        to_inf = rm == 0 or (rm == 3 and sign == 0) or (rm == 2 and sign == 1)
        if to_inf:
            raw = (sign << (e_bits + m_bits)) | ((1 << e_bits) - 1) << m_bits
        else:
            raw = (sign << (e_bits + m_bits)) | (max_exp_field << m_bits) | ((1 << m_bits) - 1)
        return box_value(fmt, raw)

    if e >= emin:
        scale_e = e - m_bits
        scaled = mag / (Fraction(2) ** scale_e) if scale_e >= 0 else mag * (Fraction(2) ** (-scale_e))
        q = scaled.numerator // scaled.denominator
        rem = scaled - q
        inc = _round_up(rm, sign, q, rem)
        inexact = rem != 0
        q += 1 if inc else 0
        if q == (1 << (m_bits + 1)):
            q >>= 1
            e += 1
        if e > emax:
            flags[0] |= OF | NX
            to_inf = rm == 0 or (rm == 3 and sign == 0) or (rm == 2 and sign == 1)
            if to_inf:
                raw = (sign << (e_bits + m_bits)) | ((1 << e_bits) - 1) << m_bits
            else:
                raw = (sign << (e_bits + m_bits)) | (max_exp_field << m_bits) | ((1 << m_bits) - 1)
            return box_value(fmt, raw)
        if inexact:
            flags[0] |= NX
        exp_field = e + bias
        frac = q & ((1 << m_bits) - 1)
        raw = (sign << (e_bits + m_bits)) | (exp_field << m_bits) | frac
        return box_value(fmt, raw)

    # subnormal range
    scale_e = emin - m_bits
    scaled = mag * (Fraction(2) ** (-scale_e))
    q = scaled.numerator // scaled.denominator
    rem = scaled - q
    inc = _round_up(rm, sign, q, rem)
    inexact = rem != 0
    q += 1 if inc else 0
    if q >= (1 << m_bits):
        # rounded up to minimum normal; after-rounding tininess is not tiny
        exp_field = 1
        frac = 0
        raw = (sign << (e_bits + m_bits)) | (exp_field << m_bits) | frac
        if inexact:
            flags[0] |= NX
        return box_value(fmt, raw)
    if inexact:
        flags[0] |= NX | UF
    raw = (sign << (e_bits + m_bits)) | q
    return box_value(fmt, raw)


def _zero_bits(fmt, sign):
    e_bits, m_bits, _ = _fmt(fmt)
    return box_value(fmt, sign << (e_bits + m_bits))


def _inf_bits(fmt, sign):
    e_bits, m_bits, _ = _fmt(fmt)
    return box_value(fmt, (sign << (e_bits + m_bits)) | (((1 << e_bits) - 1) << m_bits))


def _nan_result(fmt, flags, a=None, b=None, c=None):
    if (a is not None and a["kind"] == "nan" and a["snan"]) or (
        b is not None and b["kind"] == "nan" and b["snan"]
    ) or (c is not None and c["kind"] == "nan" and c["snan"]):
        flags[0] |= NV
    return canon_nan(fmt)


def _resolve_rm(fmt_rm, csr_frm=None):
    if fmt_rm == 7:
        if csr_frm is None:
            raise ValueError("dynamic frm needs csr_frm")
        return csr_frm
    return fmt_rm


def fadd(fmt, a_bits, b_bits, rm=0, *, sub=False, csr_frm=None):
    rm = _resolve_rm(rm, csr_frm)
    flags = [0]
    a = decode(fmt, a_bits)
    b = decode(fmt, b_bits)
    b_sign = b["sign"] ^ (1 if sub else 0)
    if a["kind"] == "nan" or b["kind"] == "nan":
        return _nan_result(fmt, flags, a, b), flags[0]
    if a["kind"] == "inf" or b["kind"] == "inf":
        if a["kind"] == "inf" and b["kind"] == "inf" and a["sign"] != b_sign:
            flags[0] |= NV
            return canon_nan(fmt), flags[0]
        if a["kind"] == "inf":
            return _inf_bits(fmt, a["sign"]), flags[0]
        return _inf_bits(fmt, b_sign), flags[0]
    av = _value(a)
    bv = -_value(b) if sub else _value(b)
    exact = av + bv
    if exact == 0:
        a_zero = a["kind"] == "zero"
        b_zero = b["kind"] == "zero"
        if a_zero and b_zero:
            sign = a["sign"] if a["sign"] == b_sign else (1 if rm == 2 else 0)
        else:
            sign = 1 if rm == 2 else 0
        return _zero_bits(fmt, sign), flags[0]
    sign = 1 if exact < 0 else 0
    return round_mag(fmt, sign, abs(exact), rm, flags=flags), flags[0]


def fmul(fmt, a_bits, b_bits, rm=0, *, csr_frm=None):
    rm = _resolve_rm(rm, csr_frm)
    flags = [0]
    a = decode(fmt, a_bits)
    b = decode(fmt, b_bits)
    if a["kind"] == "nan" or b["kind"] == "nan":
        return _nan_result(fmt, flags, a, b), flags[0]
    sign = a["sign"] ^ b["sign"]
    if (a["kind"] == "inf" and b["kind"] == "zero") or (b["kind"] == "inf" and a["kind"] == "zero"):
        flags[0] |= NV
        return canon_nan(fmt), flags[0]
    if a["kind"] == "inf" or b["kind"] == "inf":
        return _inf_bits(fmt, sign), flags[0]
    if a["kind"] == "zero" or b["kind"] == "zero":
        return _zero_bits(fmt, sign), flags[0]
    exact = _value(a) * _value(b)
    return round_mag(fmt, sign, abs(exact), rm, flags=flags), flags[0]


def fma(fmt, a_bits, b_bits, c_bits, rm=0, *, subtract=False, csr_frm=None):
    rm = _resolve_rm(rm, csr_frm)
    flags = [0]
    a = decode(fmt, a_bits)
    b = decode(fmt, b_bits)
    c = decode(fmt, c_bits)
    if a["kind"] == "nan" or b["kind"] == "nan" or c["kind"] == "nan":
        return _nan_result(fmt, flags, a, b, c), flags[0]
    if (a["kind"] == "inf" and b["kind"] == "zero") or (b["kind"] == "inf" and a["kind"] == "zero"):
        flags[0] |= NV
        return canon_nan(fmt), flags[0]
    p_sign = a["sign"] ^ b["sign"]
    c_sign = c["sign"] ^ (1 if subtract else 0)
    if a["kind"] == "inf" or b["kind"] == "inf":
        if c["kind"] == "inf" and p_sign != c_sign:
            flags[0] |= NV
            return canon_nan(fmt), flags[0]
        return _inf_bits(fmt, p_sign), flags[0]
    if c["kind"] == "inf":
        return _inf_bits(fmt, c_sign), flags[0]
    if a["kind"] == "zero" or b["kind"] == "zero":
        pv = Fraction(0)
        p_zero = True
    else:
        pv = _value(a) * _value(b)
        p_zero = False
    cv = -_value(c) if subtract else _value(c)
    exact = pv + cv
    if exact == 0:
        c_zero = c["kind"] == "zero"
        if p_zero and c_zero:
            sign = p_sign if p_sign == c_sign else (1 if rm == 2 else 0)
        else:
            sign = 1 if rm == 2 else 0
        return _zero_bits(fmt, sign), flags[0]
    sign = 1 if exact < 0 else 0
    return round_mag(fmt, sign, abs(exact), rm, flags=flags), flags[0]


def _cmp_values(a, b):
    # returns -1, 0, 1 for finite/inf values (NaN excluded)
    def key(d):
        if d["kind"] == "inf":
            return Fraction(10) ** 1000 if d["sign"] == 0 else -(Fraction(10) ** 1000)
        v = _value(d)
        return v
    ka, kb = key(a), key(b)
    return (ka > kb) - (ka < kb)


def fminmax(fmt, a_bits, b_bits, *, is_max=False):
    flags = [0]
    a = decode(fmt, a_bits)
    b = decode(fmt, b_bits)
    both_nan = a["kind"] == "nan" and b["kind"] == "nan"
    if both_nan:
        return _nan_result(fmt, flags, a, b), flags[0]
    if a["kind"] == "nan" or b["kind"] == "nan":
        if a["snan"] or b["snan"]:
            flags[0] |= NV
        other = b if a["kind"] == "nan" else a
        if other["kind"] == "zero":
            return _zero_bits(fmt, other["sign"]), flags[0]
        return box_value(fmt, other["raw"]), flags[0]
    if a["kind"] == "zero" and b["kind"] == "zero":
        if is_max:
            return _zero_bits(fmt, 0), flags[0]
        return _zero_bits(fmt, a["sign"] | b["sign"]), flags[0]
    cmp = _cmp_values(a, b)
    if cmp == 0:
        chosen = b if is_max else a
    elif (cmp < 0) != is_max:
        chosen = a
    else:
        chosen = b
    return box_value(fmt, chosen["raw"]), flags[0]


def fsgnj(fmt, a_bits, b_bits, *, negate=False, xor=False):
    e_bits, m_bits, _ = _fmt(fmt)
    a = decode(fmt, a_bits)
    b = decode(fmt, b_bits)
    a_sign = a["sign"]
    b_sign = b["sign"]
    if xor:
        sign = a_sign ^ b_sign
    else:
        sign = b_sign ^ (1 if negate else 0)
    raw_a = a["raw"]
    sign_mask = 1 << (e_bits + m_bits)
    raw = (raw_a & ~sign_mask) | (sign << (e_bits + m_bits))
    return box_value(fmt, raw), 0


def fdiv(fmt, a_bits, b_bits, rm=0, *, csr_frm=None):
    rm = _resolve_rm(rm, csr_frm)
    flags = [0]
    a = decode(fmt, a_bits)
    b = decode(fmt, b_bits)
    if a["kind"] == "nan" or b["kind"] == "nan":
        return _nan_result(fmt, flags, a, b), flags[0]
    sign = a["sign"] ^ b["sign"]
    if (a["kind"] == "zero" and b["kind"] == "zero") or (a["kind"] == "inf" and b["kind"] == "inf"):
        flags[0] |= NV
        return canon_nan(fmt), flags[0]
    if a["kind"] == "zero" or b["kind"] == "inf":
        return _zero_bits(fmt, sign), flags[0]
    if b["kind"] == "zero":
        flags[0] |= DZ
        return _inf_bits(fmt, sign), flags[0]
    if a["kind"] == "inf":
        return _inf_bits(fmt, sign), flags[0]
    exact = _value(a) / _value(b)
    return round_mag(fmt, sign, abs(exact), rm, flags=flags), flags[0]


def _isqrt_fraction_exact(mag):
    p, q = mag.numerator, mag.denominator
    rp, rq = math.isqrt(p), math.isqrt(q)
    if rp * rp == p and rq * rq == q:
        return Fraction(rp, rq)
    return None


def fsqrt(fmt, a_bits, rm=0, *, csr_frm=None):
    rm = _resolve_rm(rm, csr_frm)
    flags = [0]
    a = decode(fmt, a_bits)
    if a["kind"] == "nan":
        return _nan_result(fmt, flags, a), flags[0]
    if a["kind"] == "zero":
        return _zero_bits(fmt, a["sign"]), flags[0]
    if a["sign"] == 1:
        flags[0] |= NV
        return canon_nan(fmt), flags[0]
    if a["kind"] == "inf":
        return _inf_bits(fmt, 0), flags[0]
    mag = a["mag"]
    exact = _isqrt_fraction_exact(mag)
    if exact is not None:
        return round_mag(fmt, 0, exact, rm, flags=flags), flags[0]
    with localcontext() as ctx:
        ctx.prec = 160
        d = Decimal(mag.numerator) / Decimal(mag.denominator)
        s = d.sqrt()
        approx = Fraction(s)
    out = round_mag(fmt, 0, approx, rm, flags=flags)
    # irrational positive sqrt is inexact unless it rounds exactly; still NX
    flags[0] |= NX
    return out, flags[0]


def _round_int_mag(mag, rm, sign):
    q = mag.numerator // mag.denominator
    rem = mag - q
    inc = _round_up(rm, sign, q, rem)
    return q + (1 if inc else 0), rem != 0


def fp2int(fmt, bits, width, *, signed=True, rm=0, csr_frm=None):
    rm = _resolve_rm(rm, csr_frm)
    if width not in (16, 32, 64):
        raise ValueError("width must 16/32/64")
    flags = [0]
    a = decode(fmt, bits)
    umax = (1 << width) - 1
    smax = (1 << (width - 1)) - 1
    smin = -(1 << (width - 1))

    def saturate_max():
        return smax if signed else umax

    def saturate_min():
        return smin if signed else 0

    if a["kind"] == "nan":
        flags[0] |= NV
        value = saturate_max()
    elif a["kind"] == "inf":
        flags[0] |= NV
        value = saturate_max() if a["sign"] == 0 else saturate_min()
    else:
        val = _value(a)
        sign = 1 if val < 0 else 0
        q, inexact = _round_int_mag(abs(val), rm, sign)
        signed_q = -q if sign else q
        if signed_q > (smax if signed else umax):
            flags[0] |= NV
            value = saturate_max()
        elif signed_q < (smin if signed else 0):
            flags[0] |= NV
            value = saturate_min()
        else:
            if inexact:
                flags[0] |= NX
            value = signed_q
    # 32/16-bit destinations are sign-extended to XLEN by RTL output path
    if width < 64:
        mask = (1 << width) - 1
        v = value & mask
        if v & (1 << (width - 1)):
            v = (v - (1 << width)) & ((1 << 64) - 1)
        value = v
    else:
        value &= (1 << 64) - 1
    return value, flags[0]


def int2fp(width, signed, raw_value, fmt, rm=0, *, csr_frm=None):
    rm = _resolve_rm(rm, csr_frm)
    flags = [0]
    raw_value &= (1 << width) - 1
    if signed and (raw_value & (1 << (width - 1))):
        value = raw_value - (1 << width)
    else:
        value = raw_value
    sign = 1 if value < 0 else 0
    return round_mag(fmt, sign, Fraction(abs(value)), rm, flags=flags), flags[0]


def fp2fp(dst_fmt, src_fmt, bits, rm=0, *, csr_frm=None):
    rm = _resolve_rm(rm, csr_frm)
    flags = [0]
    a = decode(src_fmt, bits)
    if a["kind"] == "nan":
        return _nan_result(src_fmt, flags, a) if False else canon_nan(dst_fmt), (NV if a["snan"] else 0)
    if a["kind"] == "inf":
        return _inf_bits(dst_fmt, a["sign"]), 0
    if a["kind"] == "zero":
        return _zero_bits(dst_fmt, a["sign"]), 0
    return round_mag(dst_fmt, a["sign"], a["mag"], rm, flags=flags), flags[0]


def fmv_x_w(bits, width=32):
    raw = bits & ((1 << width) - 1)
    if width == 32 and (raw & 0x80000000):
        return 0xFFFFFFFF00000000 | raw
    return raw


def fmv_w_x(value, fmt=FMT_F32):
    if fmt == FMT_F32:
        return box_value(FMT_F32, value & 0xFFFFFFFF)
    return value & ((1 << 64) - 1)


def fcmp(fmt, kind, a_bits, b_bits):
    flags = [0]
    a = decode(fmt, a_bits)
    b = decode(fmt, b_bits)
    any_nan = a["kind"] == "nan" or b["kind"] == "nan"
    any_snan = (a["kind"] == "nan" and a["snan"]) or (b["kind"] == "nan" and b["snan"])
    if kind == "fclass":
        d = a
        if d["kind"] == "nan":
            bit = 8 if d["snan"] else 9
        elif d["kind"] == "inf":
            bit = 0 if d["sign"] else 7
        elif d["kind"] == "zero":
            bit = 3 if d["sign"] else 4
        else:
            # determine subnormal vs normal from exponent bits
            e_bits, m_bits, _ = _fmt(fmt)
            raw = d["raw"]
            exp = (raw >> m_bits) & ((1 << e_bits) - 1)
            sub = exp == 0
            if d["sign"]:
                bit = 2 if sub else 1
            else:
                bit = 5 if sub else 6
        return (1 << bit), flags[0]
    if kind in ("feq", "fltq", "fleq"):
        if any_snan:
            flags[0] |= NV
    else:  # flt/fle signal on any NaN
        if any_nan:
            flags[0] |= NV
    if any_nan:
        return 0, flags[0]
    cmp = _cmp_values(a, b)
    if kind == "feq":
        result = 1 if cmp == 0 else 0
    elif kind in ("flt", "fltq"):
        result = 1 if cmp < 0 else 0
    elif kind in ("fle", "fleq"):
        result = 1 if cmp <= 0 else 0
    else:
        raise ValueError(f"unknown compare kind {kind}")
    return result, flags[0]
