"""Independent reference model for the IssuePipeVialu functional scenarios.

Nothing here reads a DUT output to build an expected value.  The models below
encode documented / ISA-level rules only:

* ``expand_imm``       -- the 5-bit immediate expansion for the supported
  ``immType[3:1] == 4'b100`` family.  It reproduces the ISA sign/zero choice
  (``immType[0]``) and element granularity (``vsew`` 0..3 => 8/16/32/64 bit)
  from the confirmed ``#P-IMM-SEL`` rule, not from a DUT observation.
* ``OPC`` / ``alu_logic`` -- a deliberately small, independently predictable
  logic-operation subset (AND/OR/XOR/VANDN/VORN).  The 128-bit result is a
  bitwise function of the two source operands and is exact for the whole word.
* ``bypass_src``      -- the documented ``#P-BYPASS`` select: any
  gp/fp/vp ren masks the register read data, and an active ``vpRen`` selects
  ``vpWbM1``/``vpWb0``/``vpWb1`` for delay 0/1/2 or falls back to the read data
  for delay 3.  Broadcast channels are supplied by the test as distinct values.
* ``fixpoint_max64``  -- a signed 64-bit VMAX reference used only for the one
  latency=1 writeback scenario.  ``src_0 < src_1`` is chosen by the stimulus so
  the result is ``src_1`` independent of comparator implementation.
* ``writeback_lat0`` / ``writeback_lat1_max`` -- the merge unit is driven with
  ``vm=1``, ``vl=0`` and ``uopIdx=0`` in those scenarios, so every byte lane is
  active and the merged writeback equals the ALU result (``#P-EXEC-WB``).

The module is a *reference*, not a proof of the DUT.  A mismatch is a real
failure of the comparison and must be triaged, never "fixed" by reading the DUT.
"""

from __future__ import annotations

MASK64 = (1 << 64) - 1
MASK128 = (1 << 128) - 1

# Opcode encodings decoded from the documented opcode field groups (the low
# three groups are the ones the small logic subset needs).
OPC = {
    "and": 0x140,   # opcode[11:8]=1, opcode[7:5]=2
    "or": 0x240,    # opcode[11:8]=2, opcode[7:5]=2
    "xor": 0x340,   # opcode[11:8]=3, opcode[7:5]=2
    "vandn": 0x040,  # opcode[11:8]=0, opcode[7:5]=2 -> vs2 & ~vs1
    "vorn": 0x440,   # opcode[11:8]=4, opcode[7:5]=2 -> vs2 | ~vs1
}

# VMAX (signed) selected through the fixpoint path: sel64, isMaxMin, isMax,
# isSigned.  Only the latency=1 portion of the DUT reaches this path.
OPC_VMAX64 = 0xF03


def lane_width(vsew: int) -> int:
    return 8 << (vsew & 0x3)


def expand_imm(imm: int, imm_type: int, vsew: int) -> int:
    """Expand ``imm[4:0]`` for the supported ``immType[3:1] == 4'b100`` codes.

    Any other ``immType`` selects no row and produces 0 (the guard the RTL uses
    is the same documented ``{vsew, immType}`` family; this is an ISA-level
    reconstruction, not a copy of a DUT value).
    """

    if (imm_type >> 1) != 0b100:
        return 0
    width = lane_width(vsew)
    value = imm & 0x1F
    if (imm_type & 1) == 0:  # sign-extend the 5-bit immediate from bit 4
        ext = value | ((~0 << 5) if (value & 0x10) else 0)
        ext &= (1 << width) - 1
    else:  # zero-extend
        ext = value
    lanes = 128 // width
    result = 0
    for lane in range(lanes):
        result |= ext << (lane * width)
    return result & MASK128


def alu_logic(op: str, src0: int, src1: int) -> int:
    """Reference result of the small logic subset (a=src_0, b=src_1)."""

    a = src0 & MASK128
    b = src1 & MASK128
    if op == "and":
        return a & b
    if op == "or":
        return a | b
    if op == "xor":
        return a ^ b
    if op == "vandn":
        return b & ~a & MASK128
    if op == "vorn":
        return (b | ~a) & MASK128
    raise ValueError(f"unsupported logic op {op!r}")


def bypass_src(
    *,
    rd_data: int,
    gp_ren: int,
    fp_ren: int,
    vp_ren: int,
    delay: int,
    index: int,
    wb_m1,
    wb_w0,
    wb_w1,
) -> int:
    """Model one BypassNetwork output (``#P-BYPASS`` + OPEN-ENV-02)."""

    value = 0
    if gp_ren or fp_ren or vp_ren:
        value |= 0  # read data masked when any ren is active
    else:
        value |= rd_data & MASK128
    if vp_ren:
        lane = index & 0x7
        if delay == 0:
            value |= wb_m1[lane] & MASK128
        elif delay == 1:
            value |= wb_w0[lane] & MASK128
        elif delay == 2:
            value |= wb_w1[lane] & MASK128
        elif delay == 3:
            value |= rd_data & MASK128
    return value & MASK128


def _signed64(value: int) -> int:
    value &= MASK64
    return value - (1 << 64) if value >> 63 else value


def fixpoint_max64(src0: int, src1: int) -> int:
    """Signed per-64-bit-lane max used for the latency=1 scenario."""

    out = 0
    for lane in range(2):
        a = (src0 >> (64 * lane)) & MASK64
        b = (src1 >> (64 * lane)) & MASK64
        chosen = b if _signed64(b) > _signed64(a) else a
        out |= chosen << (64 * lane)
    return out & MASK128


def writeback_lat0(op: str, src0: int, src1: int) -> int:
    return alu_logic(op, src0, src1)


def writeback_lat1_max(src0: int, src1: int) -> int:
    return fixpoint_max64(src0, src1)
