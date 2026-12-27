"""Additional core-operation scenarios for native coverage expansion."""

from __future__ import annotations

import random
import struct

import pytest

from suites.backend.int_region.testbenches.exu_block.transactions import ChannelRequest


ALU_FU = 1 << 6
BJU_FU = 1 << 2
DIV_FU = 1 << 8
MUL_FU = 1 << 7
I2F_FU = 1 << 3
BKU_FU = 1 << 10
VSET_FU = 1 << 19

ALU_SUB = 0b011_0000
ALU_AND = 0b100_0000
ALU_SLL = 0b000_0001
ALU_ADD = 0b010_0010
BNE = 0b000_001
BLT = 0b000_100
BGE = 0b000_101
BLTU = 0b001_000
BGEU = 0b001_001
DIV = 0b10000
DIVU = 0b10010
REM = 0b10001
DIVW = 0b10100
REMW = 0b10101
DIVUW = 0b10110
REMUW = 0b10111
MUL = 0b00000
MULH = 0b00001
MULHSU = 0b00010
MULHU = 0b00011
MULW = 0b00100
I2F_S32_F16 = 0b1100_0000
I2F_S32_F32 = 0b1_0100_0000
I2F_S32_F64 = 0b1_1100_0000
I2F_S64_F64 = 0b1_1110_0000
BKU_CTZ = 0b001_010
BKU_CPOP = 0b001_100
BKU_CLZ = 0b001_000
BKU_CLMUL = 0b000_000
BKU_CLMULH = 0b000_001
BKU_CLMULR = 0b000_010
BKU_XPERMN = 0b000_100
BKU_XPERMB = 0b000_101
VSETVLI = 0b00000
VSETIVLI = 0b00011
READVL = 0b10010
MASK64 = (1 << 64) - 1


def _signed(value: int, bits: int) -> int:
    mask = (1 << bits) - 1
    value &= mask
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def _trunc_div(a: int, b: int) -> int:
    quotient = abs(a) // abs(b)
    return -quotient if (a < 0) != (b < 0) else quotient


def _div_oracle(opcode: int, src0: int, src1: int) -> int:
    is_w = bool(opcode & 0b100)
    is_unsigned = bool(opcode & 0b010)
    is_rem = bool(opcode & 0b001)
    if is_w:
        a = src0 & 0xFFFFFFFF
        b = src1 & 0xFFFFFFFF
        if not is_unsigned:
            a = _signed(a, 32)
            b = _signed(b, 32)
        quotient = _trunc_div(a, b)
        remainder = a - quotient * b
        value = (remainder if is_rem else quotient) & 0xFFFFFFFF
        return _signed(value, 32) & MASK64
    a = src0 & MASK64
    b = src1 & MASK64
    if not is_unsigned:
        a = _signed(a, 64)
        b = _signed(b, 64)
    quotient = _trunc_div(a, b)
    remainder = a - quotient * b
    return (remainder if is_rem else quotient) & MASK64


def _mul_oracle(opcode: int, src0: int, src1: int) -> int:
    is_w = bool(opcode & 0b100)
    is_hi = opcode & 0b11
    if is_w:
        product = _signed(src0 & 0xFFFFFFFF, 32) * _signed(src1 & 0xFFFFFFFF, 32)
        low = product & 0xFFFFFFFF
        return _signed(low, 32) & MASK64
    if is_hi == 0:
        return (src0 * src1) & MASK64
    if is_hi == 1:
        return ((_signed(src0, 64) * _signed(src1, 64)) >> 64) & MASK64
    if is_hi == 2:
        return ((_signed(src0, 64) * (src1 & MASK64)) >> 64) & MASK64
    return (((src0 & MASK64) * (src1 & MASK64)) >> 64) & MASK64


def _branch_taken(opcode: int, src0: int, src1: int) -> int:
    kind = (opcode >> 1) & 0x7
    invert = opcode & 1
    a = src0 & MASK64
    b = src1 & MASK64
    if kind == 0:
        condition = a == b
    elif kind == 2:
        condition = _signed(a, 64) < _signed(b, 64)
    elif kind == 4:
        condition = a < b
    else:
        raise ValueError(f"unsupported branch opcode {opcode:#x}")
    return int(condition ^ bool(invert))


def _vset_decode(vtype: int) -> tuple[int, int, int, int, int, int]:
    vlmul = vtype & 0x7
    vsew = (vtype >> 3) & 0x7
    vta = (vtype >> 6) & 1
    vma = (vtype >> 7) & 1
    reserved = (vtype >> 8) & 0x7
    illegal = int(reserved != 0 or vsew > 3 or vlmul == 4)
    if illegal:
        return 0, 0, 0, 0, 1, 0
    if vlmul not in (0, 1, 2, 3):
        raise ValueError(f"unsupported fractional vlmul {vlmul}")
    lmul = 1 << vlmul
    vlmax = 128 * lmul // (8 << vsew)
    return vsew, vlmul, vta, vma, 0, vlmax


def _f16_bits(value: int) -> int:
    return struct.unpack(">H", struct.pack(">e", float(value)))[0]


def _f32_bits(value: int) -> int:
    return struct.unpack(">I", struct.pack(">f", float(value)))[0]


def _f64_bits(value: int) -> int:
    return struct.unpack(">Q", struct.pack(">d", float(value)))[0]


def _clmul_oracle(opcode: int, src0: int, src1: int) -> int:
    product = 0
    for bit in range(64):
        if (src0 >> bit) & 1:
            product ^= src1 << bit
    if opcode == BKU_CLMULH:
        return (product >> 64) & MASK64
    if opcode == BKU_CLMULR:
        return (product >> 63) & MASK64
    return product & MASK64


def _xpermn_oracle(src0: int, src1: int) -> int:
    result = 0
    for index in range(16):
        selector = (src1 >> (4 * index)) & 0xF
        nibble = (src0 >> (4 * selector)) & 0xF
        result |= nibble << (4 * index)
    return result


def _xpermb_oracle(src0: int, src1: int) -> int:
    result = 0
    for index in range(8):
        selector = (src1 >> (8 * index)) & 0xFF
        value = 0 if selector & 0xF8 else (src0 >> (8 * selector)) & 0xFF
        result |= value << (8 * index)
    return result


@pytest.mark.api
@pytest.mark.scenario("SC-ALU-EXTENDED")
async def test_alu_extended_operations(exu_block_env, exu_block_check):
    """Exercise legal sub, and, and sll operations on the real ALU0."""
    env = exu_block_env
    ut_check = exu_block_check
    cases = (
        ("M-ALU-SUB", "alu_sub", ALU_SUB, 0x8000000000000005, 0x0000000000000003),
        ("M-ALU-AND", "alu_and", ALU_AND, 0xAAAAAAAAAAAAAAAA, 0xF0F0F0F0F0F0F0F0),
        ("M-ALU-SLL", "alu_sll", ALU_SLL, 0x0000000000000001, 63),
        ("M-ALU-SLL", "alu_sll", ALU_SLL, 0x0000000000000001, 33),
        ("M-ALU-SLL", "alu_sll", ALU_SLL, 0x0000000000000001, 0),
    )
    for index, (matrix_id, event, opcode, src0, src1) in enumerate(cases):
        req = ChannelRequest(
            channel="0_0",
            fu_type=ALU_FU,
            op_type=opcode,
            src0=src0,
            src1=src1,
            rob_value=0x30 + index,
            pdest=0x20 + index,
        )
        response = await env.execute(req, timeout_cycles=8)
        env.sample_event("alu", event)
        if opcode == ALU_SUB:
            expected_result = (src0 - src1) & MASK64
        elif opcode == ALU_AND:
            expected_result = src0 & src1
        else:
            expected_result = (src0 << (src1 & 63)) & MASK64
        actual = {
            "valid": response.valid,
            "toIntRf_valid": response.to_int_rf_valid,
            "result": response.result,
            "pdest": response.pdest,
            "rob_value": response.rob_value,
        }
        expected = {
            "valid": 1,
            "toIntRf_valid": 1,
            "result": expected_result,
            "pdest": 0x20 + index,
            "rob_value": 0x30 + index,
        }
        ut_check(matrix_id, expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-BKU-COUNT")
async def test_bku_count_and_clmul(exu_block_env, exu_block_check):
    """Exercise ctz, cpop, and carryless multiply on the real ALU3."""
    env = exu_block_env
    ut_check = exu_block_check
    cases = (
        ("M-BKU-CTZ", "ctz", BKU_CTZ, 0x0000000000001000, 0),
        ("M-BKU-CPOP", "cpop", BKU_CPOP, 0x000000000000001F, 0),
        ("M-BKU-CPOP", "cpop", BKU_CPOP, 0xFFFFFF0000000000, 0),
        ("M-BKU-CLZ-COUNT", "clz", BKU_CLZ, 1 << 23, 0),
        ("M-BKU-CLZ-COUNT", "clz", BKU_CLZ, 1 << 47, 0),
        ("M-BKU-CLZ-COUNT", "clz", BKU_CLZ, 0, 0),
        ("M-BKU-CLMUL", "clmul", BKU_CLMUL, 0x3, 0x5),
        ("M-BKU-CLMULH", "clmulh", BKU_CLMULH, MASK64, MASK64),
        ("M-BKU-CLMULR", "clmulr", BKU_CLMULR, MASK64, MASK64),
        ("M-BKU-XPERMN", "xpermn", BKU_XPERMN, 0xFEDCBA9876543210, 0xFEDCBA9876543210),
        ("M-BKU-XPERMB", "xpermb", BKU_XPERMB, 0x0123456789ABCDEF, 0x8006050403020100),
        ("M-BKU-CLMUL", "clmul", BKU_CLMUL, 0xAAAAAAAAAAAAAAAA, 0x5555555555555555),
        ("M-BKU-CLMULH", "clmulh", BKU_CLMULH, 0x0123456789ABCDEF, 0xFEDCBA9876543210),
        ("M-BKU-CLMULR", "clmulr", BKU_CLMULR, 0x0123456789ABCDEF, 0xFEDCBA9876543210),
        ("M-BKU-CLMUL", "clmul", BKU_CLMUL, 0x8000000000000001, 0x7FFFFFFFFFFFFFFF),
        ("M-BKU-CLMULH", "clmulh", BKU_CLMULH, 0xAAAAAAAAAAAAAAAA, 0xCCCCCCCCCCCCCCCC),
        ("M-BKU-CLMULR", "clmulr", BKU_CLMULR, 0xF0F0F0F0F0F0F0F0, 0x0F0F0F0F0F0F0F0F),
        ("M-BKU-CLMUL", "clmul", BKU_CLMUL, 0x0F0F0F0F0F0F0F0F, 0xF0F0F0F0F0F0F0F0),
        ("M-BKU-CLMUL", "clmul", BKU_CLMUL, 0x123456789ABCDEF0, 0x0FEDCBA987654321),
    )
    for index, (matrix_id, event, opcode, src0, src1) in enumerate(cases):
        req = ChannelRequest(
            channel="3_0",
            fu_type=BKU_FU,
            op_type=opcode,
            src0=src0,
            src1=src1,
            rob_value=0x40 + index,
            pdest=0x30 + index,
        )
        response = await env.execute(req, timeout_cycles=64)
        env.sample_event("bku", event)
        if opcode == BKU_CTZ:
            expected_result = (src0 & -src0).bit_length() - 1
        elif opcode == BKU_CLZ:
            expected_result = 64 - src0.bit_length()
        elif opcode == BKU_CPOP:
            expected_result = src0.bit_count()
        elif opcode in (BKU_CLMUL, BKU_CLMULH, BKU_CLMULR):
            expected_result = _clmul_oracle(opcode, src0, src1)
        elif opcode == BKU_XPERMN:
            expected_result = _xpermn_oracle(src0, src1)
        else:
            expected_result = _xpermb_oracle(src0, src1)
        actual = {
            "valid": response.valid,
            "toIntRf_valid": response.to_int_rf_valid,
            "result": response.result,
            "pdest": response.pdest,
            "rob_value": response.rob_value,
        }
        expected = {
            "valid": 1,
            "toIntRf_valid": 1,
            "result": expected_result,
            "pdest": 0x30 + index,
            "rob_value": 0x40 + index,
        }
        ut_check(matrix_id, expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-ALU-EXTENDED")
async def test_alu_on_alu3_pipe(exu_block_env, exu_block_check):
    """Exercise the ALU path of the shared ALU3/BKU/VSet execution unit."""
    env = exu_block_env
    ut_check = exu_block_check
    src0 = 0xDEADBEEFCAFEBABE
    src1 = 0x0F0F0F0F0F0F0F0F
    req = ChannelRequest(
        channel="3_0",
        fu_type=ALU_FU,
        op_type=ALU_AND,
        src0=src0,
        src1=src1,
        rob_flag=1,
        rob_value=0x50,
        pdest=0x40,
    )
    response = await env.execute(req, timeout_cycles=8)
    env.sample_event("alu", "alu_and")
    actual = {
        "valid": response.valid,
        "toIntRf_valid": response.to_int_rf_valid,
        "result": response.result,
        "pdest": response.pdest,
        "rob_flag": response.rob_flag,
        "rob_value": response.rob_value,
    }
    expected = {
        "valid": 1,
        "toIntRf_valid": 1,
        "result": src0 & src1,
        "pdest": 0x40,
        "rob_flag": 1,
        "rob_value": 0x50,
    }
    ut_check("M-ALU-AND", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-ALU-EXTENDED")
async def test_alu_wrapper_pipes_and_metadata(exu_block_env, exu_block_check):
    """Exercise ALU1/ALU2 pipes with full-width operands and identity bits."""
    env = exu_block_env
    ut_check = exu_block_check
    cases = (
        ("1_0", ALU_AND, 0xFFFFFFFFFFFFFFFF, 0xFFFFFFFFFFFFFFFF, 0xE1, 0xF1),
        ("2_0", ALU_ADD, 0xAAAAAAAAAAAAAAAA, 0x5555555555555555, 0xE8, 0xF8),
        ("2_0", ALU_ADD, 0x123456789ABCDEF0, MASK64, 0xE9, 0xF9),
    )
    for channel, opcode, src0, src1, pdest, rob in cases:
        req = ChannelRequest(
            channel=channel,
            fu_type=ALU_FU,
            op_type=opcode,
            src0=src0,
            src1=src1,
            rob_flag=1,
            rob_value=rob,
            rob_is_former=1,
            pdest=pdest,
        )
        response = await env.execute(req, timeout_cycles=8)
        env.sample_event("alu", "alu_and" if opcode == ALU_AND else "alu")
        prefix = f"out_{channel}_"
        expected_result = (
            src0 & src1 if opcode == ALU_AND else (src0 + src1) & MASK64
        )
        actual = {
            "valid": response.valid,
            "toIntRf_valid": response.to_int_rf_valid,
            "result": response.result,
            "pdest": response.pdest,
            "rob_flag": response.rob_flag,
            "rob_value": response.rob_value,
            "rob_is_former": response.rob_is_former,
        }
        expected = {
            "valid": 1,
            "toIntRf_valid": 1,
            "result": expected_result,
            "pdest": pdest,
            "rob_flag": 1,
            "rob_value": rob,
            "rob_is_former": 1,
        }
        ut_check("M-ALU-PIPES", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-VSET-READVL")
async def test_vset_readvl_value_sweep(exu_block_env, exu_block_check):
    """Read back legal VL values and register indices for width coverage."""
    env = exu_block_env
    ut_check = exu_block_check
    cases = (
        (0x55, 0x58, 0x48, 0x16),
        (0x80, 0x59, 0x49, 0x17),
        (0x01, 0x7F, 0xBF, 0x08),
    )
    for vl, rob, pdest, pdest_vl in cases:
        req = ChannelRequest(
            channel="3_0",
            fu_type=VSET_FU,
            op_type=READVL,
            src0=0,
            src1=0,
            rob_value=rob,
            pdest=pdest,
            extra={
                "bits_ctrl_vlWen": 0,
                "bits_toRF_pdestVl": pdest_vl,
                "bits_data_vl": vl,
            },
        )
        response = await env.execute(req, timeout_cycles=16)
        env.sample_event("vset", "readvl")
        actual = {
            "valid": response.valid,
            "vl": response.result,
            "vl_valid": response.to_int_rf_valid,
            "vl_rf": response.vl_rf,
            "vl_rf_valid": response.vl_rf_valid,
            "pdest": response.pdest,
            "pdestVl": response.pdest_vl,
            "vtype_valid": response.vtype_valid,
            "rob_value": response.rob_value,
        }
        expected = {
            "valid": 1,
            "vl": vl,
            "vl_valid": 1,
            "vl_rf": vl,
            "vl_rf_valid": 0,
            "pdest": pdest,
            "pdestVl": pdest_vl,
            "vtype_valid": 0,
            "rob_value": rob,
        }
        ut_check("M-VSET-READVL", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-BJU")
async def test_branch_variants(exu_block_env, exu_block_check):
    """Exercise the remaining compare/type branch opcodes on BJU0."""
    env = exu_block_env
    ut_check = exu_block_check
    base_extra = {
        "bits_data_pc": 0x1000,
        "bits_data_imm": 0x20,
        "bits_data_nextPcOffset": 0,
        "bits_ctrl_predictInfo_predTaken": 0,
        "bits_ctrl_predictInfo_target": 0,
        "bits_ctrl_ftqIdx_flag": 0,
        "bits_ctrl_ftqIdx_value": 0x11,
        "bits_ctrl_ftqOffset": 3,
    }
    cases = (
        ("bne", BNE, 0x0000080000000800, 0x0000080000000801, 0x40),
        ("blt", BLT, 0xFFFFFFFFFFFFFFFB, 0x0000000000000003, 0x41),
        ("bge", BGE, 0x0000000000000007, 0xFFFFFFFFFFFFFFF9, 0x42),
        ("bltu", BLTU, 0x0000000000000001, 0x8000000000000000, 0x43),
        ("bgeu", BGEU, 0xFFFFFFFFFFFFFFFF, 0x0000000000000001, 0x44),
    )
    for event, opcode, src0, src1, rob in cases:
        req = ChannelRequest(
            channel="0_1",
            fu_type=BJU_FU,
            op_type=opcode,
            src0=src0,
            src1=src1,
            rob_value=rob,
            extra=base_extra,
        )
        response = await env.execute(req, timeout_cycles=8)
        env.sample_event("bju", event)
        taken = _branch_taken(opcode, src0, src1)
        actual = {
            "toRob_valid": response.to_rob_valid,
            "redirect_valid": response.redirect_valid,
            "taken": response.redirect_taken,
            "mispredict": response.redirect_mispredict,
            "target": response.redirect_target,
            "resolve_valid": response.resolve_valid,
            "resolve_taken": response.resolve_taken,
            "resolve_mispredict": response.resolve_mispredict,
            "resolve_target": response.resolve_target,
            "rob_value": response.rob_value,
        }
        expected = {
            "toRob_valid": 1,
            "redirect_valid": taken,
            "taken": taken,
            "mispredict": taken,
            "target": 0x1020,
            "resolve_valid": 1,
            "resolve_taken": taken,
            "resolve_mispredict": taken,
            "resolve_target": 0x1020 >> 1,
            "rob_value": rob,
        }
        ut_check("M-BJU-OPCODE", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-DIV")
async def test_div_variants(exu_block_env, exu_block_check):
    """Exercise signed, remainder, and word divider variants."""
    env = exu_block_env
    ut_check = exu_block_check
    cases = (
        ("M-DIV-SIGNED", "div", DIV, 0xFFFFFFFFFFFFFC18, 7, 0x41, 0x61),
        ("M-DIV-REM", "rem", REM, 0xFFFFFFFFFFFFFC18, 7, 0x42, 0x62),
        ("M-DIV-W", "divw", DIVW, 0x00000000FFFFFF9C, 7, 0x43, 0x63),
        ("M-DIV-W", "remw", REMW, 0x00000000FFFFFF9C, 7, 0x44, 0x64),
        ("M-DIV-W", "divuw", DIVUW, 0x00000000FFFFFF9C, 7, 0x45, 0x65),
        ("M-DIV-W", "remuw", REMUW, 0x00000000FFFFFF9C, 7, 0x46, 0x66),
    )
    for matrix_id, event, opcode, src0, src1, rob, pdest in cases:
        req = ChannelRequest(
            channel="1_0",
            fu_type=DIV_FU,
            op_type=opcode,
            src0=src0,
            src1=src1,
            rob_value=rob,
            pdest=pdest,
        )
        response = await env.execute(req, timeout_cycles=256)
        env.sample_event("div", event)
        actual = {
            "valid": response.valid,
            "toIntRf_valid": response.to_int_rf_valid,
            "result": response.result,
            "pdest": response.pdest,
            "rob_value": response.rob_value,
        }
        expected = {
            "valid": 1,
            "toIntRf_valid": 1,
            "result": _div_oracle(opcode, src0, src1),
            "pdest": pdest,
            "rob_value": rob,
        }
        ut_check(matrix_id, expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-MUL")
async def test_mul_variants(exu_block_env, exu_block_check):
    """Exercise high-half and word multiply variants on both multiply pipes."""
    env = exu_block_env
    ut_check = exu_block_check
    cases = (
        ("M-MUL-HIGH", "mulh", MULH, "4_0", 0x8000000000000001, 0x0000000000000003, 0x47, 0x67),
        ("M-MUL-HIGH", "mulhsu", MULHSU, "5_0", 0x8000000000000000, 0xFFFFFFFFFFFFFFFF, 0x48, 0x68),
        ("M-MUL-HIGH", "mulhu", MULHU, "4_0", 0xFFFFFFFFFFFFFFFF, 0xFFFFFFFFFFFFFFFF, 0x49, 0x69),
        ("M-MUL-W", "mulw", MULW, "5_0", 0x00000000FFFFFFFB, 0x0000000000000007, 0x4A, 0x6A),
    )
    for matrix_id, event, opcode, channel, src0, src1, rob, pdest in cases:
        req = ChannelRequest(
            channel=channel,
            fu_type=MUL_FU,
            op_type=opcode,
            src0=src0,
            src1=src1,
            rob_value=rob,
            pdest=pdest,
        )
        response = await env.execute(req, timeout_cycles=16)
        env.sample_event("mul", event)
        prefix = f"out_{channel}_"
        actual = {
            "valid": response.valid,
            "toIntRf_valid": response.to_int_rf_valid,
            "result": response.result,
            "pdest": response.pdest,
            "rob_value": response.rob_value,
        }
        expected = {
            "valid": 1,
            "toIntRf_valid": 1,
            "result": _mul_oracle(opcode, src0, src1),
            "pdest": pdest,
            "rob_value": rob,
        }
        ut_check(matrix_id, expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-I2F")
async def test_i2f_conversions(exu_block_env, exu_block_check):
    """Exercise exact nonzero integer-to-FP16/FP32/FP64 conversions."""
    env = exu_block_env
    ut_check = exu_block_check
    cases = (
        ("s32_f16", I2F_S32_F16, 42, 0x51, 0x71, 0xFFFFFFFFFFFF0000 | _f16_bits(42)),
        ("s32_f32", I2F_S32_F32, 42, 0x52, 0x72, 0xFFFFFFFF00000000 | _f32_bits(42)),
        ("s32_f32_neg", I2F_S32_F32, (-7) & 0xFFFFFFFF, 0x53, 0x73, 0xFFFFFFFF00000000 | _f32_bits(-7)),
        ("s32_f64", I2F_S32_F64, 42, 0x54, 0x74, _f64_bits(42)),
        ("s64_f64", I2F_S64_F64, 42, 0x55, 0x75, _f64_bits(42)),
        ("s64_f64_neg", I2F_S64_F64, (-7) & MASK64, 0x56, 0x76, _f64_bits(-7)),
    )
    for event, opcode, src0, rob, pdest, expected_result in cases:
        req = ChannelRequest(
            channel="2_0",
            fu_type=I2F_FU,
            op_type=opcode,
            src0=src0,
            src1=0,
            rob_value=rob,
            pdest=pdest,
            extra={
                "bits_ctrl_fpWen": 1,
                "bits_ctrl_fflagsWen": 1,
                "bits_ctrl_frm": 0,
                "bits_data_imm": 0,
            },
        )
        response = await env.execute(req, timeout_cycles=64)
        env.sample_event("i2f", event)
        actual = {
            "valid": response.valid,
            "toFpRf_valid": response.to_fp_rf_valid,
            "toFpRf_bits": response.to_fp_rf_bits,
            "fflags": response.fflags,
            "fflagsWen": response.fflags_wen,
            "pdest": response.pdest,
            "rob_value": response.rob_value,
        }
        expected = {
            "valid": 1,
            "toFpRf_valid": 1,
            "toFpRf_bits": expected_result,
            "fflags": 0,
            "fflagsWen": 1,
            "pdest": pdest,
            "rob_value": rob,
        }
        ut_check("M-I2F-NONZERO", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-I2F")
async def test_i2f_rounding_and_high_bits(exu_block_env, exu_block_check):
    """Exercise inexact/overflow conversions, rounding mode, and result bits."""
    env = exu_block_env
    ut_check = exu_block_check
    cases = (
        # event, opcode, src0, frm, expected_result, expected_fflags, rob, pdest
        (
            "s32_f32",
            I2F_S32_F32,
            0x7FFFFFFF,
            0,
            0xFFFFFFFF00000000 | 0x4F000000,
            0b00001,
            0x58,
            0x78,
        ),
        (
            "s64_f64",
            I2F_S64_F64,
            (1 << 53) + 1,
            0,
            _f64_bits(1 << 53),
            0b00001,
            0x59,
            0x79,
        ),
        (
            "s32_f16",
            I2F_S32_F16,
            0x7FFFFFFF,
            0,
            0xFFFFFFFFFFFF7C00,
            0b00101,
            0x5A,
            0x7A,
        ),
        (
            "s64_f64",
            I2F_S64_F64,
            1 << 62,
            0,
            _f64_bits(1 << 62),
            0,
            0x5B,
            0x7B,
        ),
        (
            "s32_f32",
            I2F_S32_F32,
            42,
            1,
            0xFFFFFFFF00000000 | _f32_bits(42),
            0,
            0x5C,
            0x7C,
        ),
        (
            "s32_f64",
            I2F_S32_F64,
            1,
            0,
            _f64_bits(1),
            0,
            0x5D,
            0x7D,
        ),
    )
    for event, opcode, src0, frm, expected_result, expected_fflags, rob, pdest in cases:
        req = ChannelRequest(
            channel="2_0",
            fu_type=I2F_FU,
            op_type=opcode,
            src0=src0,
            src1=0,
            rob_flag=1,
            rob_value=rob,
            pdest=pdest,
            extra={
                "bits_ctrl_fpWen": 1,
                "bits_ctrl_fflagsWen": 1,
                "bits_ctrl_frm": frm,
                "bits_data_imm": 0,
            },
        )
        response = await env.execute(req, timeout_cycles=64)
        env.sample_event("i2f", event)
        if event == "s32_f32" and src0 == 0x7FFFFFFF:
            env.sample_event("i2f", "s32_f32_inexact")
        elif event == "s64_f64" and src0 == (1 << 53) + 1:
            env.sample_event("i2f", "s64_f64_inexact")
        elif event == "s32_f16":
            env.sample_event("i2f", "s32_f16_overflow")
        elif event == "s32_f32" and frm == 1:
            env.sample_event("i2f", "frm_rtz")
        actual = {
            "valid": response.valid,
            "toFpRf_valid": response.to_fp_rf_valid,
            "toFpRf_bits": response.to_fp_rf_bits,
            "fflags": response.fflags,
            "fflagsWen": response.fflags_wen,
            "rob_flag": response.rob_flag,
            "pdest": response.pdest,
            "rob_value": response.rob_value,
        }
        expected = {
            "valid": 1,
            "toFpRf_valid": 1,
            "toFpRf_bits": expected_result,
            "fflags": expected_fflags,
            "fflagsWen": 1,
            "rob_flag": 1,
            "pdest": pdest,
            "rob_value": rob,
        }
        ut_check("M-I2F-ROUNDING", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-I2F")
async def test_i2f_move_high_bit_sweep(exu_block_env, exu_block_check):
    """Exercise I2F move with source bits that toggle result[26,56,61]."""
    env = exu_block_env
    ut_check = exu_block_check
    src0 = 0x2100000004000000
    req = ChannelRequest(
        channel="2_0",
        fu_type=I2F_FU,
        op_type=0b1_0001_1000,
        src0=src0,
        src1=0,
        rob_value=0x5E,
        pdest=0x7E,
        extra={
            "bits_ctrl_fpWen": 1,
            "bits_ctrl_fflagsWen": 1,
            "bits_ctrl_frm": 0,
            "bits_data_imm": 0,
        },
    )
    response = await env.execute(req, timeout_cycles=64)
    env.sample_event("i2f", "move")
    actual = {
        "valid": response.valid,
        "toFpRf_valid": response.to_fp_rf_valid,
        "toFpRf_bits": response.to_fp_rf_bits,
        "pdest": response.pdest,
        "rob_value": response.rob_value,
    }
    expected = {
        "valid": 1,
        "toFpRf_valid": 1,
        "toFpRf_bits": 0xFFFFFFFF00000000 | (src0 & 0xFFFFFFFF),
        "pdest": 0x7E,
        "rob_value": 0x5E,
    }
    ut_check("M-I2F-MOVE", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-VSET-LEGAL")
async def test_vset_immediate_forms(exu_block_env, exu_block_check):
    """Exercise vsetvli/vsetivli immediate vtype and AVL encodings."""
    env = exu_block_env
    ut_check = exu_block_check
    cases = (
        ("vsetvli", VSETVLI, 0x10, 3, 0x10, 0x60, 0x26),
        ("vsetvli", VSETVLI, 0x09, 5, 0x09, 0x61, 0x27),
        ("vsetvli", VSETVLI, 0x18, 5, 0x18, 0x62, 0x28),
        ("vsetvli", VSETVLI, 0x12, 5, 0x12, 0x63, 0x29),
        ("vsetvli", VSETVLI, 0xD0, 3, 0xD0, 0x64, 0x2A),
        ("vsetvli", VSETVLI, 0x720, 3, 0x720, 0x65, 0x2B),
        ("vsetivli", VSETIVLI, 0x10, 5, (5 << 10) | 0x10, 0x66, 0x2C),
        ("vsetivli", VSETIVLI, 0x00, 31, 31 << 10, 0x67, 0x2D),
    )
    for event, opcode, vtype, avl, data_imm, rob, pdest in cases:
        vsew, vlmul, vta, vma, illegal, vlmax = _vset_decode(vtype)
        vl = 0 if illegal else min(avl, vlmax)
        req = ChannelRequest(
            channel="3_0",
            fu_type=VSET_FU,
            op_type=opcode,
            src0=avl if opcode == VSETVLI else 0,
            src1=0,
            rob_value=rob,
            pdest=pdest,
            extra={
                "bits_ctrl_vlWen": 1,
                "bits_toRF_pdestVl": pdest & 0x1F,
                "bits_data_imm": data_imm,
            },
        )
        response = await env.execute(req, timeout_cycles=16)
        env.sample_event("vset", event)
        actual = {
            "valid": response.valid,
            "vl": response.result,
            "vl_valid": response.to_int_rf_valid,
            "vl_rf": response.vl_rf,
            "vl_rf_valid": response.vl_rf_valid,
            "pdest": response.pdest,
            "pdestVl": response.pdest_vl,
            "illegal": response.illegal,
            "vma": response.vma,
            "vta": response.vta,
            "vsew": response.vsew,
            "vlmul": response.vlmul,
            "rob_value": response.rob_value,
        }
        expected = {
            "valid": 1,
            "vl": vl,
            "vl_valid": 1,
            "vl_rf": vl,
            "vl_rf_valid": 1,
            "pdest": pdest,
            "pdestVl": pdest & 0x1F,
            "illegal": illegal,
            "vma": 0 if illegal else vma,
            "vta": 0 if illegal else vta,
            "vsew": vsew,
            "vlmul": vlmul,
            "rob_value": rob,
        }
        ut_check("M-VSET-IMMEDIATE", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-BJU")
async def test_branch_large_immediate(exu_block_env, exu_block_check):
    """Exercise a 21-bit branch immediate that toggles upper immediate bits."""
    env = exu_block_env
    ut_check = exu_block_check
    pc = 0x1000
    imm = 0x1FFFFF
    target = (pc + _signed(imm & 0x7FFF, 15)) & ((1 << 51) - 1)
    req = ChannelRequest(
        channel="0_1",
        fu_type=BJU_FU,
        op_type=BNE,
        src0=1,
        src1=2,
        rob_value=0x45,
        extra={
            "bits_data_pc": pc,
            "bits_data_imm": imm,
            "bits_data_nextPcOffset": 0,
            "bits_ctrl_predictInfo_predTaken": 0,
            "bits_ctrl_predictInfo_target": 0,
            "bits_ctrl_ftqIdx_flag": 0,
            "bits_ctrl_ftqIdx_value": 0x11,
            "bits_ctrl_ftqOffset": 3,
        },
    )
    response = await env.execute(req, timeout_cycles=8)
    env.sample_event("bju", "bne")
    actual = {
        "toRob_valid": response.to_rob_valid,
        "redirect_valid": response.redirect_valid,
        "taken": response.redirect_taken,
        "mispredict": response.redirect_mispredict,
        "target": response.redirect_target,
        "resolve_valid": response.resolve_valid,
        "resolve_target": response.resolve_target,
        "rob_value": response.rob_value,
    }
    expected = {
        "toRob_valid": 1,
        "redirect_valid": 1,
        "taken": 1,
        "mispredict": 1,
        "target": target,
        "resolve_valid": 1,
        "resolve_target": target >> 1,
        "rob_value": 0x45,
    }
    ut_check("M-BJU-OPCODE", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-FLUSH")
async def test_div_flush_former(exu_block_env, exu_block_check):
    """Cancel a DIV whose ROB entry is marked as former."""
    env = exu_block_env
    ut_check = exu_block_check
    fields = ChannelRequest(
        channel="1_0",
        fu_type=DIV_FU,
        op_type=DIVU,
        src0=1000,
        src1=7,
        rob_value=0x77,
        rob_is_former=1,
        pdest=0x47,
    ).to_fields()
    await env.offer("1_0", fields, timeout_cycles=32)
    await env.drive_flush(rob_value=0x77, level=1, rob_flag=0, is_former=1)
    await env.advance(1)
    env.clear_inputs()
    unexpected = await env.observe_quiet(cycles=128)
    follow = ChannelRequest(
        channel="1_0",
        fu_type=DIV_FU,
        op_type=DIVU,
        src0=1000,
        src1=7,
        rob_value=0x78,
        rob_is_former=0,
        pdest=0x48,
    )
    response = await env.execute(follow, timeout_cycles=256)
    env.sample_event("control", "flush_cancel")
    actual = {
        "cancelled_responses": len(unexpected),
        "followup_result": response.result,
        "followup_pdest": response.pdest,
        "followup_rob": response.rob_value,
    }
    expected = {
        "cancelled_responses": 0,
        "followup_result": 1000 // 7,
        "followup_pdest": 0x48,
        "followup_rob": 0x78,
    }
    ut_check("M-FLUSH-CANCEL", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-BKU-COUNT")
async def test_clmul_random_patterns(exu_block_env, exu_block_check):
    """Exercise deterministic random CLMUL operands for internal partial sums."""
    env = exu_block_env
    ut_check = exu_block_check
    rng = random.Random(0xC1A0)
    for index in range(32):
        src0 = rng.getrandbits(64)
        src1 = rng.getrandbits(64)
        req = ChannelRequest(
            channel="3_0",
            fu_type=BKU_FU,
            op_type=BKU_CLMUL,
            src0=src0,
            src1=src1,
            rob_value=0x80 + index,
            pdest=0x50 + index,
        )
        response = await env.execute(req, timeout_cycles=64)
        env.sample_event("bku", "clmul")
        actual = {
            "valid": response.valid,
            "toIntRf_valid": response.to_int_rf_valid,
            "result": response.result,
            "pdest": response.pdest,
            "rob_value": response.rob_value,
        }
        expected = {
            "valid": 1,
            "toIntRf_valid": 1,
            "result": _clmul_oracle(BKU_CLMUL, src0, src1),
            "pdest": 0x50 + index,
            "rob_value": 0x80 + index,
        }
        ut_check("M-BKU-CLMUL", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-DIV")
async def test_div_wide_patterns(exu_block_env, exu_block_check):
    """Exercise wide divider source patterns and pdest bit 7."""
    env = exu_block_env
    ut_check = exu_block_check
    cases = (
        (DIVU, MASK64, MASK64, 0x81, 0x87),
        (DIVU, 0xAAAAAAAAAAAAAAAA, 0x5555555555555555, 0x82, 0x88),
        (DIVU, 0xFFFFFFFF00000000, 0x00000000FFFFFFFF, 0x83, 0x89),
    )
    for opcode, src0, src1, rob, pdest in cases:
        req = ChannelRequest(
            channel="1_0",
            fu_type=DIV_FU,
            op_type=opcode,
            src0=src0,
            src1=src1,
            rob_value=rob,
            pdest=pdest,
        )
        response = await env.execute(req, timeout_cycles=256)
        env.sample_event("div", "divu")
        actual = {
            "valid": response.valid,
            "toIntRf_valid": response.to_int_rf_valid,
            "result": response.result,
            "pdest": response.pdest,
            "rob_value": response.rob_value,
        }
        expected = {
            "valid": 1,
            "toIntRf_valid": 1,
            "result": _div_oracle(opcode, src0, src1),
            "pdest": pdest,
            "rob_value": rob,
        }
        ut_check("M-DIV-U32", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-MUL")
async def test_mul_wide_patterns(exu_block_env, exu_block_check):
    """Exercise wide multiply operands across both multiply pipes."""
    env = exu_block_env
    ut_check = exu_block_check
    cases = (
        ("M-MUL-LOW", "alu4", MUL, "4_0", MASK64, MASK64, 0x84, 0x8A),
        ("M-MUL-LOW", "alu5", MUL, "5_0", 0xAAAAAAAAAAAAAAAA, 0x5555555555555555, 0x85, 0x8B),
        ("M-MUL-HIGH", "mulh", MULH, "4_0", MASK64, MASK64, 0x86, 0x8C),
        ("M-MUL-HIGH", "mulhsu", MULHSU, "5_0", 0x7FFFFFFFFFFFFFFF, MASK64, 0x87, 0x8D),
    )
    for matrix_id, event, opcode, channel, src0, src1, rob, pdest in cases:
        req = ChannelRequest(
            channel=channel,
            fu_type=MUL_FU,
            op_type=opcode,
            src0=src0,
            src1=src1,
            rob_value=rob,
            pdest=pdest,
        )
        response = await env.execute(req, timeout_cycles=16)
        env.sample_event("mul", event)
        prefix = f"out_{channel}_"
        actual = {
            "valid": response.valid,
            "toIntRf_valid": response.to_int_rf_valid,
            "result": response.result,
            "pdest": response.pdest,
            "rob_value": response.rob_value,
        }
        expected = {
            "valid": 1,
            "toIntRf_valid": 1,
            "result": _mul_oracle(opcode, src0, src1),
            "pdest": pdest,
            "rob_value": rob,
        }
        ut_check(matrix_id, expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-BJU")
async def test_branch_high_pc(exu_block_env, exu_block_check):
    """Exercise a taken branch at a PC whose bit 29 is set."""
    env = exu_block_env
    ut_check = exu_block_check
    pc = 0x20000000
    imm = 0x20
    target = (pc + _signed(imm & 0x7FFF, 15)) & ((1 << 51) - 1)
    req = ChannelRequest(
        channel="0_1",
        fu_type=BJU_FU,
        op_type=BNE,
        src0=1,
        src1=2,
        rob_value=0x46,
        extra={
            "bits_data_pc": pc,
            "bits_data_imm": imm,
            "bits_data_nextPcOffset": 0,
            "bits_ctrl_predictInfo_predTaken": 0,
            "bits_ctrl_predictInfo_target": 0,
            "bits_ctrl_ftqIdx_flag": 0,
            "bits_ctrl_ftqIdx_value": 0x11,
            "bits_ctrl_ftqOffset": 3,
        },
    )
    response = await env.execute(req, timeout_cycles=8)
    env.sample_event("bju", "bne")
    actual = {
        "toRob_valid": response.to_rob_valid,
        "redirect_valid": response.redirect_valid,
        "taken": response.redirect_taken,
        "mispredict": response.redirect_mispredict,
        "target": response.redirect_target,
        "full_target": response.redirect_full_target,
        "resolve_valid": response.resolve_valid,
        "resolve_target": response.resolve_target,
        "rob_value": response.rob_value,
    }
    expected = {
        "toRob_valid": 1,
        "redirect_valid": 1,
        "taken": 1,
        "mispredict": 1,
        "target": target,
        "full_target": target,
        "resolve_valid": 1,
        "resolve_target": target >> 1,
        "rob_value": 0x46,
    }
    ut_check("M-BJU-OPCODE", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-I2F")
async def test_i2f_move_path(exu_block_env, exu_block_check):
    """Exercise the I2F move path with FP32 NaN-boxing."""
    env = exu_block_env
    ut_check = exu_block_check
    src0 = 0xDEADBEEF12345678
    req = ChannelRequest(
        channel="2_0",
        fu_type=I2F_FU,
        op_type=0b1_0001_1000,
        src0=src0,
        src1=0,
        rob_value=0x57,
        pdest=0x77,
        extra={
            "bits_ctrl_fpWen": 1,
            "bits_ctrl_fflagsWen": 1,
            "bits_ctrl_frm": 0,
            "bits_data_imm": 0,
        },
    )
    response = await env.execute(req, timeout_cycles=64)
    env.sample_event("i2f", "move")
    actual = {
        "valid": response.valid,
        "toFpRf_valid": response.to_fp_rf_valid,
        "toFpRf_bits": response.to_fp_rf_bits,
        "fflags": response.fflags,
        "fflagsWen": response.fflags_wen,
        "pdest": response.pdest,
        "rob_value": response.rob_value,
    }
    expected = {
        "valid": 1,
        "toFpRf_valid": 1,
        "toFpRf_bits": 0xFFFFFFFF00000000 | (src0 & 0xFFFFFFFF),
        "fflags": 0,
        "fflagsWen": 1,
        "pdest": 0x77,
        "rob_value": 0x57,
    }
    ut_check("M-I2F-MOVE", expected=expected, actual=actual)



@pytest.mark.api
@pytest.mark.scenario("SC-BJU")
async def test_branch_metadata_and_high_target(exu_block_env, exu_block_check):
    """Exercise BJU metadata, FTQ identity, and high PC/target bits."""
    env = exu_block_env
    ut_check = exu_block_check
    pc_bits = (
        5,
        14,
        15,
        16,
        17,
        19,
        20,
        21,
        22,
        23,
        25,
        27,
        30,
        31,
        32,
        34,
        37,
        39,
        42,
        45,
        46,
        48,
    )
    pc = sum(1 << bit for bit in pc_bits)
    imm = MASK64
    target = (pc + _signed(imm & 0x7FFF, 15)) & ((1 << 51) - 1)
    rob = 0xD3
    req = ChannelRequest(
        channel="0_1",
        fu_type=BJU_FU,
        op_type=BNE,
        src0=1,
        src1=2,
        rob_flag=1,
        rob_value=rob,
        rob_is_former=1,
        extra={
            "bits_data_pc": pc,
            "bits_data_imm": imm,
            "bits_data_nextPcOffset": 0,
            "bits_ctrl_predictInfo_predTaken": 0,
            "bits_ctrl_predictInfo_target": 0,
            "bits_ctrl_ftqIdx_flag": 1,
            "bits_ctrl_ftqIdx_value": 0x3F,
            "bits_ctrl_ftqOffset": 0x1F,
        },
    )
    response = await env.execute(req, timeout_cycles=8)
    env.sample_event("bju", "bne")
    actual = {
        "toRob_valid": response.to_rob_valid,
        "redirect_valid": response.redirect_valid,
        "taken": response.redirect_taken,
        "mispredict": response.redirect_mispredict,
        "target": response.redirect_target,
        "full_target": response.redirect_full_target,
        "redirect_ftq_flag": response.redirect_ftq_flag,
        "redirect_ftq_value": response.redirect_ftq_value,
        "redirect_ftq_offset": response.redirect_ftq_offset,
        "redirect_rob_flag": response.redirect_rob_flag,
        "redirect_rob_value": response.redirect_rob_value,
        "redirect_rob_former": response.redirect_rob_former,
        "resolve_valid": response.resolve_valid,
        "resolve_pc": response.resolve_pc,
        "resolve_target": response.resolve_target,
        "resolve_ftq_flag": response.resolve_ftq_flag,
        "resolve_ftq_value": response.resolve_ftq_value,
        "resolve_ftq_offset": response.resolve_ftq_offset,
    }
    expected = {
        "toRob_valid": 1,
        "redirect_valid": 1,
        "taken": 1,
        "mispredict": 1,
        "target": target,
        "full_target": target,
        "redirect_ftq_flag": 1,
        "redirect_ftq_value": 0x3F,
        "redirect_ftq_offset": 0x1F,
        "redirect_rob_flag": 1,
        "redirect_rob_value": rob,
        "redirect_rob_former": 1,
        "resolve_valid": 1,
        "resolve_pc": pc >> 1,
        "resolve_target": target >> 1,
        "resolve_ftq_flag": 1,
        "resolve_ftq_value": 0x3F,
        "resolve_ftq_offset": 0x1F,
    }
    ut_check("M-BJU-METADATA", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-DIV")
async def test_div_former_metadata(exu_block_env, exu_block_check):
    """Exercise a non-cancelled DIV carrying isFormer and ROB flag metadata."""
    env = exu_block_env
    ut_check = exu_block_check
    req = ChannelRequest(
        channel="1_0",
        fu_type=DIV_FU,
        op_type=DIVU,
        src0=1000,
        src1=7,
        rob_flag=1,
        rob_value=0xD4,
        rob_is_former=1,
        pdest=0xE4,
    )
    response = await env.execute(req, timeout_cycles=256)
    env.sample_event("div", "divu")
    actual = {
        "valid": response.valid,
        "toIntRf_valid": response.to_int_rf_valid,
        "result": response.result,
        "pdest": response.pdest,
        "rob_flag": response.rob_flag,
        "rob_value": response.rob_value,
        "rob_is_former": response.rob_is_former,
    }
    expected = {
        "valid": 1,
        "toIntRf_valid": 1,
        "result": 1000 // 7,
        "pdest": 0xE4,
        "rob_flag": 1,
        "rob_value": 0xD4,
        "rob_is_former": 1,
    }
    ut_check("M-DIV-U32", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("SC-CROSS")
async def test_f2i_data_in_forwarding(exu_block_env, exu_block_check):
    """Exercise F2I cross data forwarding with identity and payload bits."""
    env = exu_block_env
    ut_check = exu_block_check
    pdest = 0xC2
    data = 0
    for bit in (10, 11, 18, 19, 21, 22, 26, 29, 30, 31, 37, 46, 48, 50, 59, 61):
        data |= 1 << bit
    await env.drive_f2i_forward(pdest, data)
    response = await env.wait_for_integer_valid(
        "3_0",
        timeout_cycles=1,
    )
    env.sample_event("control", "f2i_forward")
    env.clear_inputs()
    quiet = await env.observe_quiet(cycles=2)
    actual = {
        "toIntRf_valid": response.to_int_rf_valid,
        "toIntRf_bits": response.result,
        "pdest": response.pdest,
        "residual_responses": len(quiet),
    }
    expected = {
        "toIntRf_valid": 1,
        "toIntRf_bits": data,
        "pdest": pdest,
        "residual_responses": 0,
    }
    ut_check("M-CROSS-F2I", expected=expected, actual=actual)
