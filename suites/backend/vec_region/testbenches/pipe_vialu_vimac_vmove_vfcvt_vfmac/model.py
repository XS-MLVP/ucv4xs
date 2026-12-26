"""Independent reference model for IssuePipeVialuVimacVmoveVfcvtVfmac tests.

Basis level: inferred (task documents={} gives no confirmed independent spec).
The algorithms are written from architectural vector/ISA rules and port-level
contracts, not copied from RTL branches. Encodings that were only observed in
RTL (immType/fuType/opcode maps) are noted and must be reviewed when an
independent spec is supplied.
"""

import struct

MASK128 = (1 << 128) - 1


# ---- immediate extension (RISC-V vector scalar immediate pattern) ----------
def imm_extend(imm5, imm_type, vsew):
    """Expand 5-bit immediate to 128 bits per {vsew,immType}.

    Inferred mapping: vsew 0..3 -> element bytes 1,2,4,8; immType 8/9 ->
    signed(sign=imm5[4])/zero extension per element; any other key -> 0.
    """
    imm5 &= 0x1F
    if imm_type not in (8, 9) or vsew not in (0, 1, 2, 3):
        return 0
    elem_bits = 8 << vsew
    sign_ext = (imm_type & 1) == 0
    if sign_ext and (imm5 & 0x10):
        raw = imm5 | (~0x1F & ((1 << elem_bits) - 1))
    else:
        raw = imm5
    elem_mask = (1 << elem_bits) - 1
    value = raw & elem_mask
    out = 0
    for i in range(128 // elem_bits):
        out |= value << (i * elem_bits)
    return out & MASK128


def source_operands(imm128, vp_rd, vp_ren, fp_ren):
    """Independent source selection rule for is2Next src_0..2 (inferred)."""
    src = []
    for i in range(3):
        if vp_ren[i]:
            val = vp_rd[i]
        elif i == 0 and fp_ren[0]:
            val = 0
        else:
            val = imm128
        src.append(val & MASK128)
    return tuple(src)


# ---- read address and response predicates ----------------------------------
def read_addr_expected(uop, is1_next_valid):
    """Return expected (fp_ren, vp_ren bits, v0_ren, vl_ren, addrs...)."""
    fp_ren = int(bool(is1_next_valid and uop.fpRen_0 and uop.bypassDelay_0 & 0x2))
    vp_bits = 0
    for i, ren in enumerate((uop.vpRen_0, uop.vpRen_1, uop.vpRen_2)):
        if is1_next_valid and ren:
            vp_bits |= 1 << i
    v0_ren = int(bool(is1_next_valid and uop.psrcV0_valid))
    vl_ren = int(bool(is1_next_valid and uop.psrcVl_valid))
    addr = {
        "fp0": uop.psrc_0,
        "vp0": uop.psrc_0 & 0x7F,
        "vp1": uop.psrc_1 & 0x7F,
        "vp2": uop.psrc_2 & 0x7F,
        "v0": uop.psrcV0_bits & 0x1F,
        "vl": uop.psrcVl_bits & 0x1F,
    }
    return fp_ren, vp_bits, v0_ren, vl_ren, addr


def response_expected(is0_valid, rd_fail, ld_cancel, is1_valid, fp_rd_fail, is2_next_valid):
    """Return (is0_fail, is0_success, is1_fail, is1_success) per port contract."""
    return (
        int(bool(is0_valid and rd_fail and ld_cancel)),
        0,
        int(bool(is1_valid and fp_rd_fail)),
        int(bool(is2_next_valid)),
    )


# ---- bypass selection ------------------------------------------------------
def bypass_expected(ren_kind, delay, source_idx, sew, direct_val, fp_wb_vals, vp_wb_vals, fp_rd_val, gp_ren=0):
    """Independent BypassNetwork model for one source.

    ren_kind in {"none","gp","fp","vp"}; vp_wb_vals[0..2] correspond to the
    three connected WB buses in delay order 0,1,2; delay 3 selects direct read.
    fp source selection (src0 only in RTL/inferred): delay==1 selects fpWb1
    entry and broadcasts by sew; delay bit1 selects fpRdData broadcast; other
    fp delay returns 0.  Any ren clears the direct register input except the
    128-bit direct path when no ren is active.
    """
    def broadcast(elem, width_bits):
        mask = (1 << width_bits) - 1
        v = elem & mask
        out = 0
        for i in range(128 // width_bits):
            out |= v << (i * width_bits)
        return out & MASK128

    if ren_kind == "none":
        return direct_val & MASK128
    if ren_kind == "vp":
        if delay in (0, 1, 2):
            return vp_wb_vals[delay] & MASK128
        return direct_val & MASK128
    if ren_kind == "fp":
        if delay == 1:
            sel = fp_wb_vals[source_idx & 0x7]
            bw = 8 << (sew & 3)
            return broadcast(sel, bw)
        if delay & 2:
            bw = 8 << (sew & 3)
            return broadcast(fp_rd_val, bw)
        return 0
    # gp ren: no gp bypass data path in this source selector (inferred/observed)
    return 0


# ---- MergeUnit byte model --------------------------------------------------
def merge_bytes(vd, old_vd, active_byte_mask, vta, vma):
    """Independent 16-byte tail/mask merge model.

    active_byte_mask bit i=1 means lane i is active (take vd byte).  Inactive
    bytes become 0xFF when agnostic applies (vta for tail; vma for masked-off
    under independent RVV reading; this model treats both as agnostic when the
    corresponding bit is set), else old_vd.
    """
    out = 0
    for i in range(16):
        vd_b = (vd >> (8 * i)) & 0xFF
        old_b = (old_vd >> (8 * i)) & 0xFF
        if (active_byte_mask >> i) & 1:
            b = vd_b
        elif (vta or vma):
            b = 0xFF
        else:
            b = old_b
        out |= b << (8 * i)
    return out & MASK128


def vl_byte_mask(vl, vsew, uop_idx=0, vm=1, v0_mask=0):
    """Independent active byte mask for a uopIdx=0 vector beat (inferred)."""
    if vm:
        mask = 0xFFFF
    else:
        mask = v0_mask & 0xFFFF
    if uop_idx != 0:
        return 0
    nbytes = min(max(vl, 0) * (1 << vsew), 16)
    vlmask = (1 << nbytes) - 1
    return mask & vlmask


# ---- integer/vector move and logical ALU -----------------------------------
def elem_apply(a, b, sew, op):
    """Apply elementwise integer op over 128-bit operands."""
    bits = 8 << sew
    mask = (1 << bits) - 1
    out = 0
    for i in range(128 // bits):
        x = (a >> (i * bits)) & mask
        y = (b >> (i * bits)) & mask
        if op == "and":
            r = x & y
        elif op == "or":
            r = x | y
        elif op == "xor":
            r = x ^ y
        elif op == "mul":
            r = (x * y) & mask
        else:
            raise ValueError(op)
        out |= r << (i * bits)
    return out & MASK128


def vmove_expected(opcode, vsew, vm, mask, vs1, vs2):
    """Independent VectorMove byte-level model for VMove opcode[4:0]."""
    op5 = opcode & 0x1F
    group = (op5 >> 2) & 0x7
    sew = vsew & 3
    bits = 8 << sew
    emask = (1 << bits) - 1
    if group == 2:  # 0b010 -> vmv nr, output vs2
        return vs2 & MASK128
    if group == 5 or group == 3 or group == 4:  # vs1 copy paths
        return vs1 & MASK128
    if group == 6:
        # low 64-bit sign extension of vs2 element, upper 64 zero
        e = vs2 & emask
        if e & (1 << (bits - 1)):
            e |= (~emask) & ((1 << 64) - 1)
        return e & ((1 << 64) - 1)
    if group == 0 or group == 1:
        # merge(vs2, vs1 or broadcast vs1 by element width)
        if op5 & 4:
            e = vs1 & emask
            v1 = 0
            for i in range(128 // bits):
                v1 |= e << (i * bits)
        else:
            v1 = vs1 & MASK128
        if vm:
            return v1
        out = 0
        for byte in range(16):
            sel = (mask >> byte) & 1
            src = v1 if sel else vs2
            out |= src & (0xFF << (8 * byte))
        return out & MASK128
    return 0


# ---- floating point models -------------------------------------------------
def fp32_words(vec128):
    return [struct.unpack("<f", struct.pack("<I", (vec128 >> (32 * i)) & 0xFFFFFFFF))[0] for i in range(4)]


def fp32_pack(vals):
    out = 0
    for i, v in enumerate(vals):
        u = struct.unpack("<I", struct.pack("<f", v))[0]
        out |= u << (32 * i)
    return out


def fp32_add(a128, b128):
    """Independent IEEE-754 binary32 lane add (round-to-nearest-even)."""
    a = fp32_words(a128)
    b = fp32_words(b128)
    return fp32_pack([x + y for x, y in zip(a, b)])


def fp32_sub(a128, b128):
    a = fp32_words(a128)
    b = fp32_words(b128)
    return fp32_pack([x - y for x, y in zip(a, b)])


def wakeup_expected(levels, pdest_list):
    """Independent wakeup condition model over 4 pre-ex stages.

    levels: list of (valid, vpWen, fuType, latency, pdest) for is0..ex0.
    Returns (wen, pdest_expected_or_set, delay=0).  The per-level condition is
    inferred; simultaneous multi-level wakeup is reported as colliding targets.
    """
    hits = []
    for idx, (valid, vpwen, futype, latency, pdest) in enumerate(levels):
        suppress = ((futype >> 23) & 1) or ((futype >> 25) & 1)
        if valid and vpwen and not suppress and (latency & 7) == idx:
            hits.append(pdest & 0x7F)
    wen = int(bool(hits))
    return wen, hits, 0


def int_vec_op(a, b, sew, op):
    """Independent elementwise integer add/sub/mul/logic over 128-bit operands."""
    bits = 8 << (sew & 3)
    mask = (1 << bits) - 1
    out = 0
    for i in range(128 // bits):
        x = (a >> (i * bits)) & mask
        y = (b >> (i * bits)) & mask
        if op == "add":
            r = (x + y) & mask
        elif op == "sub":
            r = (x - y) & mask
        elif op == "mul":
            r = (x * y) & mask
        elif op == "and":
            r = x & y
        elif op == "or":
            r = x | y
        elif op == "xor":
            r = x ^ y
        else:
            raise ValueError(op)
        out |= r << (i * bits)
    return out & MASK128


def saturating_add(a, b, sew, signed=True):
    """Independent elementwise saturating add.

    Returns (128-bit saturated result, list of per-lane overflow flags).
    """
    bits = 8 << (sew & 3)
    emask = (1 << bits) - 1
    smin = -(1 << (bits - 1)) if signed else 0
    smax = (1 << (bits - 1)) - 1 if signed else emask
    out = 0
    flags = []
    for i in range(128 // bits):
        x = (a >> (i * bits)) & emask
        y = (b >> (i * bits)) & emask
        if signed:
            if x & (1 << (bits - 1)):
                x -= 1 << bits
            if y & (1 << (bits - 1)):
                y -= 1 << bits
        s = x + y
        ov = s < smin or s > smax
        if ov:
            r = smin if s < smin else smax
        else:
            r = s
        out |= (r & emask) << (i * bits)
        flags.append(1 if ov else 0)
    return out & MASK128, flags


def merge_unit_bytes(vd, old_vd, mask16, end_bytes, vta, vma):
    """Independent 16-byte tail/mask merge model.

    end_bytes is the count of in-range bytes (0..16). mask16 bit i=1 marks an
    unmasked lane. Active = endMask & mask; tail bytes outside endMask use vta
    (0xFF when agnostic else oldVd); masked-off bytes inside endMask use vma
    (0xFF when agnostic else oldVd).
    """
    end_mask = (1 << max(0, min(16, end_bytes))) - 1
    mask16 &= 0xFFFF
    active = end_mask & mask16
    agnostic = 0
    if vma:
        agnostic |= end_mask & (~mask16 & 0xFFFF)
    if vta:
        agnostic |= (~end_mask) & 0xFFFF
    out = 0
    for i in range(16):
        if (active >> i) & 1:
            b = (vd >> (8 * i)) & 0xFF
        elif (agnostic >> i) & 1:
            b = 0xFF
        else:
            b = (old_vd >> (8 * i)) & 0xFF
        out |= b << (8 * i)
    return out & MASK128


def end_bytes_expected(vl, vsew, uop_idx=0, widen=False, whole_vmove=False):
    """Independent in_data_end byte count inferred from vl/eew/uopIdx contract."""
    if whole_vmove:
        return 16
    eew_oh = (1 << ((vsew & 3) + (1 if widen else 0))) & 0xF
    if eew_oh == 0:
        vlmap = 0
    else:
        idx = eew_oh.bit_length() - 1
        vlmap = (vl >> (4 - idx)) & 0xF
    if uop_idx == vlmap:
        val = 0
        if eew_oh & 1:
            val |= vl & 0xF
        if eew_oh & 2:
            val |= (vl & 0x7) << 1
        if eew_oh & 4:
            val |= (vl & 0x3) << 2
        if eew_oh & 8:
            val |= (vl & 0x1) << 3
    else:
        val = 0
    return (val | ((1 if uop_idx < vlmap else 0) << 4)) & 0x1F


def vmove_fp_data(vd64, opcode_low2):
    """Independent VMove fp writeback width/NaN-boxing by opcode[1:0].

    RISC-V scalar fp NaN-boxing fills upper bits with ones for narrower values.
    """
    op = opcode_low2 & 0x3
    if op == 1:
        return ((~0xFFFF) & ((1 << 64) - 1)) | (vd64 & 0xFFFF)
    if op == 2:
        return ((~0xFFFFFFFF) & ((1 << 64) - 1)) | (vd64 & 0xFFFFFFFF)
    if op == 3:
        return vd64 & ((1 << 64) - 1)
    return 0


def fp32_mul(a128, b128):
    a = fp32_words(a128)
    b = fp32_words(b128)
    return fp32_pack([x * y for x, y in zip(a, b)])


def fp32_fma(a128, b128, c128):
    a = fp32_words(a128)
    b = fp32_words(b128)
    c = fp32_words(c128)
    return fp32_pack([x * y + z for x, y, z in zip(a, b, c)])


def int32_to_fp32_bits(x, signed=True):
    """Return (32-bit float bits, NX flag) for int32 -> fp32 round-to-nearest-even."""
    if signed and x >= 0x80000000:
        x -= 0x100000000
    f = float(x)
    u = struct.unpack("<I", struct.pack("<f", f))[0]
    back = struct.unpack("<f", struct.pack("<I", u))[0]
    nx = 1 if back != f else 0
    return u, nx


def int32_vec_to_fp32(vec128, signed=True):
    """Convert 4 int32 lanes to fp32 lanes; returns (bits128, aggregate_NX)."""
    out = 0
    nx_any = 0
    for i in range(4):
        x = (vec128 >> (32 * i)) & 0xFFFFFFFF
        u, nx = int32_to_fp32_bits(x, signed=signed)
        out |= u << (32 * i)
        nx_any |= nx
    return out, nx_any


def pack_words32(words):
    out = 0
    for i, w in enumerate(words):
        out |= (w & 0xFFFFFFFF) << (32 * i)
    return out


def fp32_word_bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def int_vec_shift_left(a, b, sew):
    """Independent elementwise logical left shift by vs1 low bits (RISC-V vector)."""
    bits = 8 << (sew & 3)
    emask = (1 << bits) - 1
    amt_mask = bits - 1
    out = 0
    for i in range(128 // bits):
        x = (a >> (i * bits)) & emask
        y = (b >> (i * bits)) & amt_mask
        out |= ((x << y) & emask) << (i * bits)
    return out & MASK128


def fp32_vec_to_int32(vec128, signed=True, rounding="rne"):
    """Independent fp32 -> int32 conversion (finite values, round-to-nearest-even)."""
    out = 0
    for i in range(4):
        u = (vec128 >> (32 * i)) & 0xFFFFFFFF
        f = struct.unpack("<f", struct.pack("<I", u))[0]
        if rounding == "rne":
            r = int(round(f))
        else:
            raise ValueError(rounding)
        if signed:
            r &= 0xFFFFFFFF
        else:
            r &= 0xFFFFFFFF
        out |= r << (32 * i)
    return out & MASK128


def flush_cancel_expected(rob_flag, rob_value, rob_isFormer,
                          flush_flag, flush_value, flush_isFormer, level):
    """Independent circular ROB flush rule (inferred from spec/RTL structure).

    Younger is modeled as circular index age: same flag compares value > flush;
    different flag wraps so value <= flush is younger. level=1 additionally
    cancels the same entry when isFormer matches; flushing a former half also
    cancels a non-former half of the same entry.
    """
    same = (rob_flag == flush_flag) and (rob_value == flush_value)
    level_hit = bool(level) and same and (rob_isFormer == flush_isFormer)
    age_hit = ((rob_flag ^ flush_flag ^ (1 if rob_value > flush_value else 0)) & 1) == 1
    former_hit = same and (not rob_isFormer) and bool(flush_isFormer)
    return bool(level_hit or age_hit or former_hit)


__all__ = [
    "imm_extend",
    "source_operands",
    "read_addr_expected",
    "response_expected",
    "bypass_expected",
    "merge_bytes",
    "vl_byte_mask",
    "elem_apply",
    "vmove_expected",
    "fp32_words",
    "fp32_pack",
    "fp32_add",
    "fp32_sub",
    "fp32_mul",
    "fp32_fma",
    "int_vec_op",
    "saturating_add",
    "merge_unit_bytes",
    "end_bytes_expected",
    "vmove_fp_data",
    "int32_to_fp32_bits",
    "int32_vec_to_fp32",
    "pack_words32",
    "fp32_word_bits",
    "int_vec_shift_left",
    "fp32_vec_to_int32",
    "flush_cancel_expected",
    "wakeup_expected",
]
