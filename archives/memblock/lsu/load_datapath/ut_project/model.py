"""Independent reference functions for LoadUnitDataPath.

These functions are derived from the candidate requirements in
docs/spec/verification/LoadUnitDataPath.md (merge priority, byte ordering,
logical right shift, head/tail merge, extension/NaN box table).  They never
read DUT internals or actual outputs; expected values are computed solely from
the public input history captured on the same rising edge.

All requirements remain inferred/open in the design spec because no
independent owner contract was provided at task start.  Using this oracle
proves agreement with the candidate model, not independently confirmed ISA
semantics.
"""

from __future__ import annotations

from transactions import MASK64, MASK128, S1Meta, S2Response

EXT_ZERO8 = frozenset({0x10, 0x50})
EXT_ZERO16 = frozenset({0x12, 0x52, 0x72})
EXT_ZERO32 = frozenset({0x14, 0x54, 0x74})
EXT_PASS64 = frozenset({0x06, 0x46})
EXT_SIGN8 = frozenset({0x00, 0x40})


def _byte(value: int, index: int) -> int:
    return (value >> (8 * index)) & 0xFF


def merge_data(meta: S1Meta, response: S2Response) -> int:
    """Byte-wise six-priority merge for one S2 valid beat."""
    raw_data = (
        response.uncache_bypass
        if (meta.is_nc_replay or meta.is_mmio_replay)
        else response.dcache
    )
    result = 0
    for index in range(16):
        bit = 1 << index
        if response.sq.mask & bit:
            byte = _byte(response.sq.data, index)
        elif meta.is_nc_replay and (response.uncache.mask & bit):
            byte = _byte(response.uncache.data, index)
        elif response.sbuffer.mask & bit:
            byte = _byte(response.sbuffer.data, index)
        elif response.mshr.mask & bit:
            byte = _byte(response.mshr.data, index)
        elif response.tld_valid:
            byte = _byte(response.tld_data, index)
        else:
            byte = _byte(raw_data, index)
        result |= byte << (8 * index)
    return result & MASK128


def shift_right(data: int, bank_offset: int) -> int:
    """Logical right shift by 8*bank_offset bits, zero filling high bits."""
    if not 0 <= bank_offset <= 15:
        raise ValueError(f"bank_offset out of range: {bank_offset}")
    return (data >> (8 * bank_offset)) & MASK128


def tail_merge(head_shifted: int, tail_data: int, head_offset: int) -> int:
    """Merge a tail beat with the previous head's shifted result.

    head_offset == 0 has no tail selection bit in the candidate model and
    yields only head_shifted.  For 1..15 the tail data is shifted left by
    8*(16-head_offset) bits and ORed with the head.
    """
    if not 0 <= head_offset <= 15:
        raise ValueError(f"head_offset out of range: {head_offset}")
    if head_offset == 0:
        return head_shifted & MASK128
    shifted_tail = (tail_data << (8 * (16 - head_offset))) & MASK128
    return (head_shifted | shifted_tail) & MASK128


def _sign_extend(value: int, bits: int) -> int:
    value &= (1 << bits) - 1
    sign = 1 << (bits - 1)
    if value & sign:
        return (value - (1 << bits)) & MASK64
    return value & MASK64


def extension_class(fu_op_type: int, fp_wen: bool) -> str:
    """Classify fuOpType/fpWen into the candidate extension table."""
    if fu_op_type in EXT_ZERO8:
        return "zero8"
    if fu_op_type in EXT_ZERO16:
        return "zero16"
    if fu_op_type in EXT_ZERO32:
        return "zero32"
    if fu_op_type in EXT_PASS64:
        return "pass64"
    if fu_op_type in EXT_SIGN8:
        return "sign8"
    if (fu_op_type == 0x02 and not fp_wen) or fu_op_type == 0x42:
        return "sign16"
    if (fu_op_type == 0x04 and not fp_wen) or fu_op_type == 0x44:
        return "sign32"
    if fu_op_type == 0x02 and fp_wen:
        return "nanbox16"
    if fu_op_type == 0x04 and fp_wen:
        return "nanbox32"
    return "unknown"


def extend_data(shift_data: int, fu_op_type: int, fp_wen: bool) -> int:
    """Compute io_s3ShiftAndExtData[127:0]; high 64 bits are always zero."""
    low = shift_data & MASK64
    kind = extension_class(fu_op_type, fp_wen)
    if kind == "zero8":
        result = low & 0xFF
    elif kind == "zero16":
        result = low & 0xFFFF
    elif kind == "zero32":
        result = low & 0xFFFFFFFF
    elif kind == "pass64":
        result = low
    elif kind == "sign8":
        result = _sign_extend(low & 0xFF, 8)
    elif kind == "sign16":
        result = _sign_extend(low & 0xFFFF, 16)
    elif kind == "sign32":
        result = _sign_extend(low & 0xFFFFFFFF, 32)
    elif kind == "nanbox16":
        result = (0xFFFFFFFFFFFF << 16) | (low & 0xFFFF)
    elif kind == "nanbox32":
        result = (0xFFFFFFFF << 32) | (low & 0xFFFFFFFF)
    else:
        result = 0
    return result & MASK64  # high 64 bits zero
