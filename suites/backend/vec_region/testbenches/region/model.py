"""Independent software reference model for VecRegionModule test operations.

Source and applicability:
- ISA-level vector integer/bitwise/convert semantics and the immediate format
  contract documented in docs/spec/design/VecRegionModule.md (all basis
  inferred from the derived specification; no confirmed independent document).
- Identity is carried separately from payload: ROB identity is robIdx_value,
  vector destination identity is pdest, vstd identity is sqIdx/opcode.  Payload
  comparisons use the full 128-bit little-endian vector register value; units
  are bytes/elements selected by vsew; granularity is per-lane for arithmetic
  and per-transaction for identity.

No function reads live DUT outputs or reuses RTL internal signals.  Unsupported
operations (floating-point FMA/CVT special values, saturation flags) are kept
out of the model and remain declared gaps in the verification specification.
"""

from __future__ import annotations

import struct

MASK128 = (1 << 128) - 1


def imm_pattern(imm: int, sel_imm: int, vsew: int) -> int:
    """Build the replicated immediate vector for selImm 8 (signed) or 9 (unsigned)."""
    if sel_imm not in (8, 9):
        raise ValueError(f"unsupported selImm: {sel_imm}")
    if not 0 <= vsew <= 3:
        raise ValueError(f"unsupported vsew: {vsew}")
    if not 0 <= imm < 32:
        raise ValueError(f"imm out of 5-bit range: {imm}")
    lane_bits = 8 << vsew
    signed = sel_imm == 8
    value = imm
    if signed and (imm & 0x10):
        value = imm - 32
    mask = (1 << lane_bits) - 1
    lane = value & mask
    result = 0
    for lane_index in range(128 // lane_bits):
        result |= lane << (lane_index * lane_bits)
    return result


def alu_and(a: int, b: int) -> int:
    return (a & b) & MASK128


def alu_xor(a: int, b: int) -> int:
    return (a ^ b) & MASK128


def move_passthrough(a: int) -> int:
    return a & MASK128


def mac_u8(a: int, b: int) -> int:
    """Unsigned 8-bit elementwise multiply, keeping the low 8 bits per lane."""
    result = 0
    for i in range(16):
        av = (a >> (8 * i)) & 0xFF
        bv = (b >> (8 * i)) & 0xFF
        result |= ((av * bv) & 0xFF) << (8 * i)
    return result


def cvt_i32_to_f32(a: int) -> int:
    """Signed 32-bit integer to IEEE-754 binary32, four lanes."""
    result = 0
    for i in range(4):
        raw = (a >> (32 * i)) & 0xFFFFFFFF
        signed = raw - (1 << 32) if raw & 0x80000000 else raw
        bits = struct.unpack("<I", struct.pack("<f", float(signed)))[0]
        result |= bits << (32 * i)
    return result


def div_u32(dividend: int, divisor: int) -> int:
    """Unsigned 32-bit elementwise integer quotient, four lanes."""
    result = 0
    for i in range(4):
        dvd = (dividend >> (32 * i)) & 0xFFFFFFFF
        dvs = (divisor >> (32 * i)) & 0xFFFFFFFF
        if dvs == 0:
            raise ValueError("division by zero is outside the legal input domain")
        result |= (dvd // dvs) << (32 * i)
    return result


def div_u32_remainder(dividend: int, divisor: int) -> int:
    """Unsigned 32-bit elementwise integer remainder, four lanes."""
    result = 0
    for i in range(4):
        dvd = (dividend >> (32 * i)) & 0xFFFFFFFF
        dvs = (divisor >> (32 * i)) & 0xFFFFFFFF
        if dvs == 0:
            raise ValueError("division by zero is outside the legal input domain")
        result |= (dvd % dvs) << (32 * i)
    return result


def vstd_expected_payload(register_value: int) -> int:
    """Expected store payload equals the addressed vector register contents."""
    return register_value & MASK128


def data_class(value: int) -> int:
    """Classify a 128-bit result: 0=zero, 1=all-ones, 2=other."""
    value &= MASK128
    if value == 0:
        return 0
    if value == MASK128:
        return 1
    return 2


def _fp_lanes(value, width):
    mask = (1 << width) - 1
    return [(value >> (i * width)) & mask for i in range(128 // width)]


def _pack_lanes(values, width):
    mask = (1 << width) - 1
    result = 0
    for i, value in enumerate(values):
        result |= (value & mask) << (i * width)
    return result


def fp_lanes_from_float(values, width):
    """Pack 128-bit vector lanes from Python floats for fp16/fp32/fp64."""
    fmt = {16: "e", 32: "f", 64: "d"}[width]
    count = 128 // width
    if len(values) != count:
        raise ValueError(f"expected {count} lanes for {width}-bit format")
    packed = []
    for value in values:
        packed.append(int.from_bytes(struct.pack("<" + fmt, value), "little"))
    return _pack_lanes(packed, width)


def fp_binop(a, b, width, op):
    """Elementwise IEEE-754 add/mul/div over 128-bit lanes of fp16/fp32/fp64."""
    if op not in ("add", "mul", "div"):
        raise ValueError(f"unsupported fp binop: {op}")
    fmt = {16: "e", 32: "f", 64: "d"}[width]
    nbytes = width // 8
    out = []
    for av, bv in zip(_fp_lanes(a, width), _fp_lanes(b, width)):
        fa = struct.unpack("<" + fmt, av.to_bytes(nbytes, "little"))[0]
        fb = struct.unpack("<" + fmt, bv.to_bytes(nbytes, "little"))[0]
        if op == "add":
            fr = fa + fb
        elif op == "mul":
            fr = fa * fb
        else:
            if fb == 0:
                raise ValueError("division by zero is outside the legal input domain")
            fr = fa / fb
        out.append(int.from_bytes(struct.pack("<" + fmt, fr), "little"))
    return _pack_lanes(out, width)


def fp_fma(a, b, c, width):
    """Elementwise fused-multiply-add reference for exactly representable operands."""
    fmt = {16: "e", 32: "f", 64: "d"}[width]
    nbytes = width // 8
    out = []
    for av, bv, cv in zip(_fp_lanes(a, width), _fp_lanes(b, width), _fp_lanes(c, width)):
        fa = struct.unpack("<" + fmt, av.to_bytes(nbytes, "little"))[0]
        fb = struct.unpack("<" + fmt, bv.to_bytes(nbytes, "little"))[0]
        fc = struct.unpack("<" + fmt, cv.to_bytes(nbytes, "little"))[0]
        fr = fa * fb + fc
        out.append(int.from_bytes(struct.pack("<" + fmt, fr), "little"))
    return _pack_lanes(out, width)


def fp_sqrt(a, width):
    """Elementwise IEEE-754 square root over 128-bit lanes of fp16/fp32/fp64."""
    import math

    fmt = {16: "e", 32: "f", 64: "d"}[width]
    nbytes = width // 8
    out = []
    for av in _fp_lanes(a, width):
        fa = struct.unpack("<" + fmt, av.to_bytes(nbytes, "little"))[0]
        if fa < 0:
            raise ValueError("sqrt of negative value is outside the legal input domain")
        fr = math.sqrt(fa)
        out.append(int.from_bytes(struct.pack("<" + fmt, fr), "little"))
    return _pack_lanes(out, width)


def fp_narrow_to_64(src0, src1, in_width, out_width):
    """Narrow two 128-bit source registers into 128-bit output (two 64-bit halves).

    The lower 64-bit result half comes from psrc_1 (src1) and the upper half
    from psrc_0 (src0), matching the VectorCvt dual-slice packing contract.
    """
    in_fmt = {32: "f", 64: "d"}[in_width]
    out_fmt = {16: "e", 32: "f"}[out_width]
    in_lanes = 128 // in_width

    def narrow_reg(reg):
        packed = 0
        for i in range(in_lanes):
            raw = (reg >> (i * in_width)) & ((1 << in_width) - 1)
            fv = struct.unpack("<" + in_fmt, raw.to_bytes(in_width // 8, "little"))[0]
            bits = int.from_bytes(struct.pack("<" + out_fmt, fv), "little")
            packed |= bits << (i * out_width)
        return packed

    return narrow_reg(src1) | (narrow_reg(src0) << 64)


def int_narrow_to_fp(src0, src1, in_width, out_width):
    """Narrow signed integer lanes from two source registers to packed fp lanes."""
    out_fmt = {16: "e", 32: "f"}[out_width]
    in_lanes = 128 // in_width

    def convert_reg(reg):
        packed = 0
        for i in range(in_lanes):
            raw = (reg >> (i * in_width)) & ((1 << in_width) - 1)
            if raw & (1 << (in_width - 1)):
                raw -= 1 << in_width
            bits = int.from_bytes(struct.pack("<" + out_fmt, float(raw)), "little")
            packed |= bits << (i * out_width)
        return packed

    return convert_reg(src1) | (convert_reg(src0) << 64)


def div_unsigned(dividend, divisor, width):
    """Unsigned integer quotient over 128-bit lanes of 8/16/32/64-bit width."""
    mask = (1 << width) - 1
    if width not in (8, 16, 32, 64):
        raise ValueError(f"unsupported integer divide width: {width}")
    result = 0
    for i in range(128 // width):
        dvd = (dividend >> (i * width)) & mask
        dvs = (divisor >> (i * width)) & mask
        if dvs == 0:
            raise ValueError("division by zero is outside the legal input domain")
        result |= (dvd // dvs) << (i * width)
    return result


# RISC-V fflags bit assignments (inferred from RTL/ISA convention).
FFLAG_NX = 0x01
FFLAG_UF = 0x02
FFLAG_OF = 0x04
FFLAG_DZ = 0x08
FFLAG_NV = 0x10
