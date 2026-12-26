"""Functional coverage model for the AMOALU Toffee UT project.

The DUT is a purely combinational byte-masked ALU with ports
io_mask[7:0], io_cmd[4:0], io_lhs[63:0], io_rhs[63:0] and io_out[63:0].
There is no clock, reset, valid/ready handshake, backpressure or state.
Accordingly, every formal group in this module is sampled from a same-tick
combinational port snapshot through Toffee's manual transaction sample() path
(contract kind "transaction"); no clock edge or handshake sampling phase is
invented.

Traceability to the design/verification specification is kept in the
GROUP_TRACEABILITY, BEHAVIOR_GROUP_MAP and REQUIREMENT_GROUP_MAP tables below
and is embedded in each CoverGroupDef / CoverPointDef description.  A pure
Python consistency self-check (traceability_issues) cross-checks these tables
against the declared IDs in ut_project/docs/spec.

Auxiliary self-check groups use capture=False and are used only for local
report() assertions; they never contribute formal DUT coverage.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


MASK64 = (1 << 64) - 1
ALT_PATTERNS = (0x5555555555555555, 0xAAAAAAAAAAAAAAAA)

# ---------------------------------------------------------------------------
# Shared mask / command classification helpers
# ---------------------------------------------------------------------------


def _masks_with_popcount(count: int) -> tuple[int, ...]:
    return tuple(mask for mask in range(256) if mask.bit_count() == count)


POPCOUNT_MASKS: dict[str, tuple[int, ...]] = {
    "p0": _masks_with_popcount(0),
    "p1": _masks_with_popcount(1),
    "p2": _masks_with_popcount(2),
    "p3": _masks_with_popcount(3),
    "p4_plus": tuple(mask for mask in range(256) if mask.bit_count() >= 4),
}

SINGLE_BYTE_MASKS = tuple(1 << i for i in range(8))
ALIGNED_HALFWORD_MASKS = (0x03, 0x0C, 0x30, 0xC0)
MISALIGNED_P2_MASKS = tuple(
    mask for mask in POPCOUNT_MASKS["p2"] if mask not in ALIGNED_HALFWORD_MASKS
)
MULTI_BYTE_MIXED_MASKS = tuple(
    mask for mask in range(256) if 2 <= mask.bit_count() <= 7
)

OP_CMD_BINS = (
    "add",
    "xor",
    "or",
    "and",
    "min_signed",
    "max_signed",
    "min_unsigned",
    "max_unsigned",
)
CMD_BIN_VALUES = {
    "add": (0x8,),
    "xor": (0x9,),
    "or": (0xA,),
    "and": (0xB,),
    "min_signed": (0xC,),
    "max_signed": (0xD,),
    "min_unsigned": (0xE,),
    "max_unsigned": (0xF,),
}
POP_BINS = ("p0", "p1", "p2", "p3", "p4_plus")
BYTE_LANE_BINS = tuple("byte_lane_%d" % i for i in range(8))
HALFWORD_LANE_BINS = tuple("halfword_lane_%d" % i for i in range(4))
NARROW_LANE_BINS = BYTE_LANE_BINS + HALFWORD_LANE_BINS


def _popcount_class(mask: int) -> str:
    pc = mask.bit_count()
    if pc == 0:
        return "p0"
    if pc == 1:
        return "p1"
    if pc == 2:
        return "p2"
    if pc == 3:
        return "p3"
    return "p4_plus"


def _mask_merge_mode(mask: int) -> str:
    if mask == 0:
        return "all_zero"
    if mask == 0xFF:
        return "all_one"
    if mask.bit_count() == 1:
        return "single_byte"
    return "multi_byte_mixed"


def _lane_class(mask: int) -> str | None:
    pc = mask.bit_count()
    if pc == 1:
        return "byte_lane_%d" % (mask.bit_length() - 1)
    if mask in ALIGNED_HALFWORD_MASKS:
        return "halfword_lane_%d" % ALIGNED_HALFWORD_MASKS.index(mask)
    if pc == 2:
        return "non_contiguous_p2"
    return None


def _narrow_lane_values(lane: str, lhs: int, rhs: int) -> tuple[int, int, int]:
    index = int(lane.split("_")[-1])
    if lane.startswith("byte_lane_"):
        shift = 8 * index
        return 8, (lhs >> shift) & 0xFF, (rhs >> shift) & 0xFF
    shift = 16 * index
    return 16, (lhs >> shift) & 0xFFFF, (rhs >> shift) & 0xFFFF


def _selected_compare_domain(
    lhs: int, rhs: int, mask: int
) -> tuple[int, int, int] | None:
    pc = mask.bit_count()
    if pc < 4:
        if pc in (0, 3):
            return None
        lane = _lane_class(mask)
        if lane is None or lane == "non_contiguous_p2":
            return None
        return _narrow_lane_values(lane, lhs, rhs)
    if mask & 0x10:
        return 64, lhs, rhs
    return 32, lhs & 0xFFFFFFFF, rhs & 0xFFFFFFFF


def _signed_compare(a: int, b: int, width: int, signed: bool) -> tuple[bool, bool]:
    if signed:
        sign = 1 << (width - 1)
        span = 1 << width
        sa = a - span if a & sign else a
        sb = b - span if b & sign else b
    else:
        sa, sb = a, b
    return sa < sb, sa == sb


def _cmp_less(lhs: int, rhs: int, cmd: int, mask: int) -> bool:
    signed = cmd in (0xC, 0xD)
    domain = _selected_compare_domain(lhs, rhs, mask)
    if domain is None:
        # Inferred RTL odd/misaligned path: narrowLessResult is fixed 0.
        return False
    width, a, b = domain
    less, _ = _signed_compare(a, b, width, signed)
    return less


def _cmp_result_applicable(mask: int) -> bool:
    pc = mask.bit_count()
    if pc in (0, 3) or pc >= 4:
        return True
    lane = _lane_class(mask)
    return lane is not None and lane != "non_contiguous_p2"


def _cmp_relation(lhs: int, rhs: int, cmd: int, mask: int) -> str:
    domain = _selected_compare_domain(lhs, rhs, mask)
    if domain is None:
        return "not_applicable"
    width, a, b = domain
    signed = cmd in (0xC, 0xD)
    less, equal = _signed_compare(a, b, width, signed)
    if less:
        return "lhs_lt_rhs"
    if equal:
        return "lhs_eq_rhs"
    return "lhs_gt_rhs"


def _cmp_sign_opposite(lhs: int, rhs: int, mask: int) -> str:
    domain = _selected_compare_domain(lhs, rhs, mask)
    if domain is None:
        return "not_applicable"
    width, a, b = domain
    sign = 1 << (width - 1)
    return "sign_opposite" if bool(a & sign) != bool(b & sign) else "same_sign"


def _cmp_sign_boundary(lhs: int, rhs: int, mask: int) -> str:
    domain = _selected_compare_domain(lhs, rhs, mask)
    if domain is None:
        return "not_applicable"
    width, a, b = domain
    extreme = 1 << (width - 1)
    opposite = extreme - 1
    if (a, b) not in ((extreme, opposite), (opposite, extreme)):
        return "not_applicable"
    return {
        8: "narrow8_min_max",
        16: "narrow16_min_max",
        32: "wide32_min_max",
        64: "wide64_min_max",
    }[width]


def _add_carry_class(lhs: int, rhs: int, mask: int) -> str:
    lane = _lane_class(mask)
    if lane is None or lane == "non_contiguous_p2":
        return "not_applicable"
    if lane.startswith("byte_lane_"):
        index = int(lane.split("_")[-1])
        shift = 8 * index
        a = (lhs >> shift) & 0xFF
        b = (rhs >> shift) & 0xFF
        return "lane_wrap_carry" if a + b >= 256 else "no_carry"
    index = int(lane.split("_")[-1])
    shift = 16 * index
    a16 = (lhs >> shift) & 0xFFFF
    b16 = (rhs >> shift) & 0xFFFF
    if a16 + b16 >= 65536:
        return "lane_wrap_carry"
    if (a16 & 0xFF) + (b16 & 0xFF) >= 256:
        return "internal_byte_carry"
    return "no_carry"


def _add_wide_carry_class(lhs: int, rhs: int, mask: int) -> str:
    mask3 = (mask >> 3) & 1
    low32_carry = ((lhs & 0xFFFFFFFF) + (rhs & 0xFFFFFFFF)) >= (1 << 32)
    bit63_carry = (lhs + rhs) >= (1 << 64)
    if mask3 == 0:
        return "bit31_carry_cut_mask3_0" if low32_carry else "mask3_0_no_carry"
    if bit63_carry:
        return "bit63_carry_propagated_mask3_1"
    if low32_carry:
        return "bit31_carry_propagated_mask3_1"
    return "mask3_1_no_carry"


def _single_bit(value: int) -> bool:
    return value != 0 and (value & (value - 1)) == 0


def _add_operand_boundary(lhs: int, rhs: int) -> str:
    if lhs == 0 and rhs == 0:
        return "zero"
    if lhs == MASK64 and rhs == MASK64:
        return "all_ones"
    if _single_bit(lhs) or _single_bit(rhs):
        return "single_bit"
    return "other"


def _logic_operand_pattern(lhs: int, rhs: int) -> str:
    if lhs == 0 and rhs == 0:
        return "zero"
    if lhs == MASK64 and rhs == MASK64:
        return "all_ones"
    if lhs in ALT_PATTERNS or rhs in ALT_PATTERNS:
        return "alternating"
    if _single_bit(lhs) or _single_bit(rhs):
        return "single_bit"
    return "other"


# ---------------------------------------------------------------------------
# Traceability tables (behavior group -> requirement -> checkpoint -> scenario)
# ---------------------------------------------------------------------------

GROUP_TRACEABILITY: dict[str, dict[str, Any]] = {
    "amoalu_interface_mask": {
        "behavior_group": "G-IFACE",
        "requirements": ("A-IFACE", "A-MASK"),
        "checkpoints": ("C-IFACE", "C-MASK"),
        "scenarios": ("S-IFACE-COMBO", "S-MASK-MERGE"),
        "observation": (
            "same-tick combinational snapshot of io_mask, io_cmd, io_lhs, io_rhs, io_out"
        ),
        "sampling": (
            "manual transaction sample() after input drive, combinational settle and "
            "independent comparison; no clock edge, reset or handshake phase"
        ),
        "points": (
            "cmd_code",
            "cmd_family",
            "mask_popcount",
            "mask_merge_mode",
            "byte0_merge_source",
            "byte1_merge_source",
            "byte2_merge_source",
            "byte3_merge_source",
            "byte4_merge_source",
            "byte5_merge_source",
            "byte6_merge_source",
            "byte7_merge_source",
        ),
        "crosses": ("cmd_x_popcount", "cmd_family_x_merge"),
    },
    "amoalu_add": {
        "behavior_group": "G-ADD",
        "requirements": ("A-ADD-NARROW", "A-ADD-WIDE", "A-ADD-ODD"),
        "checkpoints": ("C-ADD-NARROW", "C-ADD-WIDE", "C-ADD-ODD"),
        "scenarios": (
            "S-ADD-NARROW-P1",
            "S-ADD-NARROW-P2",
            "S-ADD-WIDE-CARRY",
            "S-ADD-ODD",
        ),
        "observation": (
            "same-tick combinational snapshot of io_mask, io_cmd, io_lhs, io_rhs, io_out"
        ),
        "sampling": (
            "manual transaction sample() after independent comparison of io_out; "
            "non-contiguous popcount=2 masks remain deferred/ignored (O-MASK-DOMAIN)"
        ),
        "points": (
            "add_narrow_lane",
            "add_carry_class",
            "add_wide_mask3",
            "add_wide_carry_class",
            "add_odd_popcount",
            "add_operand_boundary",
        ),
        "crosses": ("add_lane_x_carry",),
    },
    "amoalu_logic": {
        "behavior_group": "G-LOGIC",
        "requirements": ("A-LOGIC-AND", "A-LOGIC-XOR", "A-LOGIC-OR"),
        "checkpoints": ("C-LOGIC-AND", "C-LOGIC-XOR", "C-LOGIC-OR"),
        "scenarios": ("S-LOGIC-AND", "S-LOGIC-XOR", "S-LOGIC-OR"),
        "observation": (
            "same-tick combinational snapshot of io_mask, io_cmd, io_lhs, io_rhs, io_out"
        ),
        "sampling": (
            "manual transaction sample() after independent comparison of io_out"
        ),
        "points": (
            "logic_cmd",
            "logic_operand_pattern",
            "logic_mask_mode",
        ),
        "crosses": ("logic_cmd_x_pattern", "logic_cmd_x_mask"),
    },
    "amoalu_cmp": {
        "behavior_group": "G-CMP",
        "requirements": ("A-CMP-NARROW", "A-CMP-WIDE", "A-CMP-ODD"),
        "checkpoints": ("C-CMP-NARROW", "C-CMP-WIDE", "C-CMP-ODD"),
        "scenarios": (
            "S-CMP-NARROW-P1",
            "S-CMP-NARROW-P2",
            "S-CMP-WIDE-64",
            "S-CMP-WIDE-32",
            "S-CMP-ODD",
        ),
        "observation": (
            "same-tick combinational snapshot of io_mask, io_cmd, io_lhs, io_rhs, io_out"
        ),
        "sampling": (
            "manual transaction sample() after independent comparison of io_out; "
            "classification uses the inferred mask[4] wide-compare rule and leaves "
            "non-contiguous popcount=2 masks deferred/ignored (O-MASK-DOMAIN, O-WIDE-CMP)"
        ),
        "points": (
            "cmp_cmd",
            "cmp_signedness",
            "cmp_narrow_lane",
            "cmp_wide_select",
            "cmp_relation",
            "cmp_sign_opposite",
            "cmp_sign_boundary",
            "cmp_result_domain",
            "cmp_selection_outcome",
            "cmp_odd_popcount",
        ),
        "crosses": (
            "cmp_cmd_x_relation",
            "cmp_cmd_x_wide_select",
            "cmp_cmd_x_narrow_lane",
            "cmp_cmd_x_selection",
        ),
    },
    "amoalu_default": {
        "behavior_group": "G-DEFAULT",
        "requirements": ("A-CMD-DEFAULT",),
        "checkpoints": ("C-CMD-DEFAULT",),
        "scenarios": ("S-CMD-DEFAULT",),
        "observation": (
            "same-tick combinational snapshot of io_mask, io_cmd, io_lhs, io_rhs, io_out"
        ),
        "sampling": (
            "manual transaction sample() after independent comparison of io_out; "
            "command encodings remain inferred/open (O-CMD-ENC)"
        ),
        "points": (
            "default_cmd",
            "default_mask_mode",
            "default_operand_distinct",
        ),
        "crosses": ("default_cmd_x_mask_mode",),
    },
}

BEHAVIOR_GROUP_MAP: dict[str, dict[str, Any]] = {
    "G-IFACE": {
        "requirements": ("A-IFACE", "A-MASK"),
        "checkpoints": ("C-IFACE", "C-MASK"),
        "coverage_group": "amoalu_interface_mask",
    },
    "G-ADD": {
        "requirements": ("A-ADD-NARROW", "A-ADD-WIDE", "A-ADD-ODD"),
        "checkpoints": ("C-ADD-NARROW", "C-ADD-WIDE", "C-ADD-ODD"),
        "coverage_group": "amoalu_add",
    },
    "G-LOGIC": {
        "requirements": ("A-LOGIC-AND", "A-LOGIC-XOR", "A-LOGIC-OR"),
        "checkpoints": ("C-LOGIC-AND", "C-LOGIC-XOR", "C-LOGIC-OR"),
        "coverage_group": "amoalu_logic",
    },
    "G-CMP": {
        "requirements": ("A-CMP-NARROW", "A-CMP-WIDE", "A-CMP-ODD"),
        "checkpoints": ("C-CMP-NARROW", "C-CMP-WIDE", "C-CMP-ODD"),
        "coverage_group": "amoalu_cmp",
    },
    "G-DEFAULT": {
        "requirements": ("A-CMD-DEFAULT",),
        "checkpoints": ("C-CMD-DEFAULT",),
        "coverage_group": "amoalu_default",
    },
    "G-UNMASKED": {
        "requirements": ("A-UNMASKED",),
        "checkpoints": ("C-UNMASKED",),
        "coverage_group": None,
        "disposition": (
            "deferred/unobservable (O-UNMASKED): AMOALU.sv exports only io_out; "
            "out_unmasked cannot be sampled at the real DUT boundary"
        ),
    },
}

REQUIREMENT_GROUP_MAP: dict[str, dict[str, Any]] = {
    "A-IFACE": {
        "coverage_groups": ("amoalu_interface_mask",),
        "points": ("cmd_code", "cmd_family", "cmd_x_popcount"),
        "status": "active",
    },
    "A-MASK": {
        "coverage_groups": ("amoalu_interface_mask",),
        "points": (
            "mask_popcount",
            "mask_merge_mode",
            "byte0_merge_source",
            "byte1_merge_source",
            "byte2_merge_source",
            "byte3_merge_source",
            "byte4_merge_source",
            "byte5_merge_source",
            "byte6_merge_source",
            "byte7_merge_source",
            "cmd_family_x_merge",
        ),
        "status": "active",
    },
    "A-ADD-NARROW": {
        "coverage_groups": ("amoalu_add",),
        "points": ("add_narrow_lane", "add_carry_class", "add_lane_x_carry"),
        "status": "active",
    },
    "A-ADD-WIDE": {
        "coverage_groups": ("amoalu_add",),
        "points": ("add_wide_mask3", "add_wide_carry_class"),
        "status": "active",
    },
    "A-ADD-ODD": {
        "coverage_groups": ("amoalu_add",),
        "points": ("add_odd_popcount",),
        "status": "active",
    },
    "A-LOGIC-AND": {
        "coverage_groups": ("amoalu_logic",),
        "points": ("logic_cmd", "logic_operand_pattern", "logic_mask_mode"),
        "status": "active",
    },
    "A-LOGIC-XOR": {
        "coverage_groups": ("amoalu_logic",),
        "points": ("logic_cmd", "logic_operand_pattern", "logic_mask_mode"),
        "status": "active",
    },
    "A-LOGIC-OR": {
        "coverage_groups": ("amoalu_logic",),
        "points": ("logic_cmd", "logic_operand_pattern", "logic_mask_mode"),
        "status": "active",
    },
    "A-CMP-NARROW": {
        "coverage_groups": ("amoalu_cmp",),
        "points": ("cmp_narrow_lane", "cmp_cmd_x_narrow_lane"),
        "status": "active",
    },
    "A-CMP-WIDE": {
        "coverage_groups": ("amoalu_cmp",),
        "points": ("cmp_wide_select", "cmp_cmd_x_wide_select"),
        "status": "active",
    },
    "A-CMP-ODD": {
        "coverage_groups": ("amoalu_cmp",),
        "points": ("cmp_odd_popcount",),
        "status": "active",
    },
    "A-CMD-DEFAULT": {
        "coverage_groups": ("amoalu_default",),
        "points": ("default_cmd", "default_mask_mode", "default_cmd_x_mask_mode"),
        "status": "active",
    },
    "A-UNMASKED": {
        "coverage_groups": (),
        "points": (),
        "status": "deferred",
        "reason": (
            "O-UNMASKED: out_unmasked is not exported by AMOALU.sv; no port-level "
            "observation exists, so no formal bin is created"
        ),
    },
}

DEFERRED_COVERAGE_ITEMS: tuple[dict[str, str], ...] = (
    {
        "scenario": "S-ADD-NARROW-MISALIGNED",
        "requirement": "A-ADD-NARROW",
        "bin": "amoalu_add.add_narrow_lane.non_contiguous_p2 (Bin.ignore)",
        "reason": (
            "O-MASK-DOMAIN: non-contiguous/misaligned popcount=2 masks are deferred "
            "until the producer mask contract is confirmed; the bin is recorded as "
            "ignore so it stays visible without entering normal pass counts"
        ),
    },
    {
        "scenario": "S-CMP-NARROW-NONCONTIG",
        "requirement": "A-CMP-NARROW",
        "bin": "amoalu_cmp.cmp_narrow_lane.non_contiguous_p2 (Bin.ignore)",
        "reason": (
            "O-MASK-DOMAIN: non-contiguous popcount=2 Mux1H OR/zero paths are deferred "
            "until the producer mask contract is confirmed; recorded as ignore"
        ),
    },
    {
        "scenario": "S-UNMASKED",
        "requirement": "A-UNMASKED",
        "bin": "none (no exported port)",
        "reason": (
            "O-UNMASKED: AMOALU.sv has no out_unmasked port, so the field cannot be "
            "sampled at the DUT boundary; remains unproven"
        ),
    },
    {
        "scenario": "unclassified_cmd_0x10_0x1f",
        "requirement": "A-CMD-DEFAULT",
        "bin": "amoalu_interface_mask.cmd_code.unclassified_high and cmd_family.unclassified_high (Bin.ignore)",
        "reason": (
            "O-CMD-ENC: io_cmd is 5 bits; RTL treats 0x10-0x1F like the default minmax "
            "branch returning rhs, but the specification only defines 0x8-0xF and "
            "0x0-0x7.  These encodings are unclassified/open, recorded as ignore and "
            "excluded from normal pass counts"
        ),
    },
)


def _group_description(name: str) -> str:
    trace = GROUP_TRACEABILITY[name]
    return (
        "behavior_group=%s; requirements=%s; checkpoints=%s; scenarios=%s; "
        "observation=%s; sampling=%s"
        % (
            trace["behavior_group"],
            ",".join(trace["requirements"]),
            ",".join(trace["checkpoints"]),
            ",".join(trace["scenarios"]),
            trace["observation"],
            trace["sampling"],
        )
    )


# ---------------------------------------------------------------------------
# Formal functional coverage groups
# ---------------------------------------------------------------------------

IFACE_CMD_POP_INCLUDE = tuple(
    (cmd, pop) for cmd in OP_CMD_BINS for pop in POP_BINS
)
IFACE_FAMILY_MERGE_INCLUDE = tuple(
    (family, mode)
    for family in ("add", "logic", "cmp", "default_reserved")
    for mode in ("all_zero", "all_one", "single_byte", "multi_byte_mixed")
)

CMD_CODE_BINS = {
    name: Bin.values(*CMD_BIN_VALUES[name]) for name in OP_CMD_BINS
}
CMD_CODE_BINS["default_reserved"] = Bin.values(*range(0x0, 0x8))
CMD_CODE_BINS["unclassified_high"] = Bin.ignore(Bin.values(*range(0x10, 0x20)))

CMD_FAMILY_BINS = {
    "add": Bin.values(0x8),
    "logic": Bin.values(0x9, 0xA, 0xB),
    "cmp": Bin.values(0xC, 0xD, 0xE, 0xF),
    "default_reserved": Bin.values(*range(0x0, 0x8)),
    "unclassified_high": Bin.ignore(Bin.values(*range(0x10, 0x20))),
}

MASK_POPCOUNT_BINS = {
    name: Bin.values(*POPCOUNT_MASKS[name]) for name in POP_BINS
}

MASK_MERGE_MODE_BINS = {
    "all_zero": Bin.values(0),
    "all_one": Bin.values(0xFF),
    "single_byte": Bin.values(*SINGLE_BYTE_MASKS),
    "multi_byte_mixed": Bin.values(*MULTI_BYTE_MIXED_MASKS),
}

_BYTE_MERGE_POINTS = tuple(
    CoverPointDef(
        "byte%d_merge_source" % i,
        {
            "from_lhs": Bin.values(
                *[mask for mask in range(256) if not ((mask >> i) & 1)]
            ),
            "from_op": Bin.values(
                *[mask for mask in range(256) if (mask >> i) & 1]
            ),
        },
        source="io_mask",
        description=(
            "C-MASK/A-MASK/S-MASK-MERGE: byte lane %d mask bit selects lhs byte "
            "(0) or operation result byte (1)" % i
        ),
    )
    for i in range(8)
)

IFACE_MASK_GROUP = CoverGroupDef(
    "amoalu_interface_mask",
    (
        CoverPointDef(
            "cmd_code",
            CMD_CODE_BINS,
            source="io_cmd",
            description=(
                "C-IFACE/A-IFACE/S-IFACE-COMBO: recognized 8 opcodes 0x8-0xF, "
                "default_reserved 0x0-0x7 (C-CMD-DEFAULT/A-CMD-DEFAULT), "
                "unclassified_high 0x10-0x1F ignored (O-CMD-ENC)"
            ),
        ),
        CoverPointDef(
            "cmd_family",
            CMD_FAMILY_BINS,
            source="io_cmd",
            description=(
                "C-IFACE/A-IFACE/S-IFACE-COMBO: command family add/logic/cmp/default; "
                "unclassified 0x10-0x1F ignored (O-CMD-ENC)"
            ),
        ),
        CoverPointDef(
            "mask_popcount",
            MASK_POPCOUNT_BINS,
            source="io_mask",
            description=(
                "C-IFACE/A-IFACE/A-MASK: mask popcount classes 0,1,2,3,>=4 from "
                "design coverage target"
            ),
        ),
        CoverPointDef(
            "mask_merge_mode",
            MASK_MERGE_MODE_BINS,
            source="io_mask",
            description=(
                "C-MASK/A-MASK/S-MASK-MERGE: all-zero, all-one, single-byte and "
                "multi-byte mixed mask merge modes"
            ),
        ),
        *_BYTE_MERGE_POINTS,
    ),
    crosses=(
        CrossDef(
            "cmd_x_popcount",
            ("cmd_code", "mask_popcount"),
            include=IFACE_CMD_POP_INCLUDE,
            description=(
                "C-IFACE/A-IFACE design coverage target: 8 recognized command codes "
                "x mask popcount classes (0,1,2,3,>=4)"
            ),
        ),
        CrossDef(
            "cmd_family_x_merge",
            ("cmd_family", "mask_merge_mode"),
            include=IFACE_FAMILY_MERGE_INCLUDE,
            description=(
                "C-MASK/A-MASK/S-MASK-MERGE: command family x mask merge mode"
            ),
        ),
    ),
    description=_group_description("amoalu_interface_mask"),
)


ADD_LANE_CARRY_INCLUDE = tuple(
    [(lane, "no_carry") for lane in BYTE_LANE_BINS]
    + [(lane, "lane_wrap_carry") for lane in BYTE_LANE_BINS]
    + [
        (lane, carry)
        for lane in HALFWORD_LANE_BINS
        for carry in ("no_carry", "internal_byte_carry", "lane_wrap_carry")
    ]
)

ADD_NARROW_LANE_BINS = {
    "byte_lane_%d" % i: Bin.values(SINGLE_BYTE_MASKS[i]) for i in range(8)
}
ADD_NARROW_LANE_BINS.update(
    {
        "halfword_lane_%d" % i: Bin.values(ALIGNED_HALFWORD_MASKS[i])
        for i in range(4)
    }
)
ADD_NARROW_LANE_BINS["non_contiguous_p2"] = Bin.ignore(
    Bin.values(*MISALIGNED_P2_MASKS)
)

ADD_GROUP = CoverGroupDef(
    "amoalu_add",
    (
        CoverPointDef(
            "add_narrow_lane",
            ADD_NARROW_LANE_BINS,
            description=(
                "C-ADD-NARROW/A-ADD-NARROW/S-ADD-NARROW-P1,P2: 8 byte lanes and 4 "
                "aligned halfword lanes; non_contiguous_p2 ignored as deferred "
                "S-ADD-NARROW-MISALIGNED (O-MASK-DOMAIN)"
            ),
        ),
        CoverPointDef(
            "add_carry_class",
            {
                "no_carry": Bin.values("no_carry"),
                "internal_byte_carry": Bin.values("internal_byte_carry"),
                "lane_wrap_carry": Bin.values("lane_wrap_carry"),
            },
            description=(
                "C-ADD-NARROW/A-ADD-NARROW/S-ADD-NARROW-P1,P2: no carry, halfword "
                "low-byte-to-high-byte carry, and lane wrap carry boundaries"
            ),
        ),
        CoverPointDef(
            "add_wide_mask3",
            {"mask3_0": Bin.values(0), "mask3_1": Bin.values(1)},
            description=(
                "C-ADD-WIDE/A-ADD-WIDE/S-ADD-WIDE-CARRY: mask[3] selects bit31 "
                "carry cut (0) or full propagation (1) for popcount>=4"
            ),
        ),
        CoverPointDef(
            "add_wide_carry_class",
            {
                "bit31_carry_cut_mask3_0": Bin.values("bit31_carry_cut_mask3_0"),
                "bit31_carry_propagated_mask3_1": Bin.values(
                    "bit31_carry_propagated_mask3_1"
                ),
                "bit63_carry_propagated_mask3_1": Bin.values(
                    "bit63_carry_propagated_mask3_1"
                ),
                "mask3_0_no_carry": Bin.values("mask3_0_no_carry"),
                "mask3_1_no_carry": Bin.values("mask3_1_no_carry"),
            },
            description=(
                "C-ADD-WIDE/A-ADD-WIDE/S-ADD-WIDE-CARRY: bit31 carry cut vs "
                "propagation and bit63 carry boundary classes"
            ),
        ),
        CoverPointDef(
            "add_odd_popcount",
            {
                "popcount_0": Bin.values("popcount_0"),
                "popcount_3": Bin.values("popcount_3"),
            },
            description=(
                "C-ADD-ODD/A-ADD-ODD/S-ADD-ODD: popcount=0 and popcount=3 narrow "
                "no-match characterization (O-MASK-DOMAIN open)"
            ),
        ),
        CoverPointDef(
            "add_operand_boundary",
            {
                "zero": Bin.values("zero"),
                "all_ones": Bin.values("all_ones"),
                "single_bit": Bin.values("single_bit"),
                "other": Bin.values("other"),
            },
            description=(
                "C-ADD-NARROW/C-ADD-WIDE: operand boundary classes zero, all-ones, "
                "single-bit and other"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "add_lane_x_carry",
            ("add_narrow_lane", "add_carry_class"),
            include=ADD_LANE_CARRY_INCLUDE,
            description=(
                "C-ADD-NARROW/A-ADD-NARROW: narrow lane selection x carry boundary "
                "classes for popcount=1/2 aligned lanes"
            ),
        ),
    ),
    description=_group_description("amoalu_add"),
)


LOGIC_CMD_X_PATTERN_INCLUDE = tuple(
    (cmd, pattern)
    for cmd in ("and", "xor", "or")
    for pattern in ("zero", "all_ones", "alternating", "single_bit", "other")
)
LOGIC_CMD_X_MASK_INCLUDE = tuple(
    (cmd, mode)
    for cmd in ("and", "xor", "or")
    for mode in ("all_zero", "all_one", "single_byte", "multi_byte_mixed")
)

LOGIC_GROUP = CoverGroupDef(
    "amoalu_logic",
    (
        CoverPointDef(
            "logic_cmd",
            {
                "and": Bin.values("and"),
                "xor": Bin.values("xor"),
                "or": Bin.values("or"),
            },
            description=(
                "C-LOGIC-AND/XOR/OR: A-LOGIC-AND (0xB), A-LOGIC-XOR (0x9), "
                "A-LOGIC-OR (0xA) command classes"
            ),
        ),
        CoverPointDef(
            "logic_operand_pattern",
            {
                "zero": Bin.values("zero"),
                "all_ones": Bin.values("all_ones"),
                "alternating": Bin.values("alternating"),
                "single_bit": Bin.values("single_bit"),
                "other": Bin.values("other"),
            },
            description=(
                "C-LOGIC-AND/XOR/OR: operand boundary classes zero, all-ones, "
                "alternating, single-bit and other"
            ),
        ),
        CoverPointDef(
            "logic_mask_mode",
            {
                "all_zero": Bin.values("all_zero"),
                "all_one": Bin.values("all_one"),
                "single_byte": Bin.values("single_byte"),
                "multi_byte_mixed": Bin.values("multi_byte_mixed"),
            },
            description=(
                "C-LOGIC-AND/XOR/OR: byte-mask merge modes under logic commands"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "logic_cmd_x_pattern",
            ("logic_cmd", "logic_operand_pattern"),
            include=LOGIC_CMD_X_PATTERN_INCLUDE,
            description=(
                "C-LOGIC-AND/XOR/OR: logic command x operand boundary pattern"
            ),
        ),
        CrossDef(
            "logic_cmd_x_mask",
            ("logic_cmd", "logic_mask_mode"),
            include=LOGIC_CMD_X_MASK_INCLUDE,
            description="C-LOGIC-AND/XOR/OR: logic command x mask merge mode",
        ),
    ),
    description=_group_description("amoalu_logic"),
)


CMP_NARROW_LANE_BINS = {
    "byte_lane_%d" % i: Bin.values(SINGLE_BYTE_MASKS[i]) for i in range(8)
}
CMP_NARROW_LANE_BINS.update(
    {
        "halfword_lane_%d" % i: Bin.values(ALIGNED_HALFWORD_MASKS[i])
        for i in range(4)
    }
)
CMP_NARROW_LANE_BINS["non_contiguous_p2"] = Bin.ignore(
    Bin.values(*MISALIGNED_P2_MASKS)
)

CMP_CMDS = ("min_signed", "max_signed", "min_unsigned", "max_unsigned")
CMP_RELATIONS = ("lhs_lt_rhs", "lhs_eq_rhs", "lhs_gt_rhs")
CMP_WIDE_SELECTS = (
    "wide_64_mask4_1",
    "low_32_mask4_0_mask2_0",
    "low_32_mask4_0_mask2_1",
)

CMP_CMD_X_RELATION_INCLUDE = tuple(
    (cmd, relation) for cmd in CMP_CMDS for relation in CMP_RELATIONS
)
CMP_CMD_X_WIDE_SELECT_INCLUDE = tuple(
    (cmd, select) for cmd in CMP_CMDS for select in CMP_WIDE_SELECTS
)
CMP_CMD_X_NARROW_LANE_INCLUDE = tuple(
    (cmd, lane) for cmd in CMP_CMDS for lane in NARROW_LANE_BINS
)
CMP_CMD_X_SELECTION_INCLUDE = tuple(
    (cmd, outcome)
    for cmd in CMP_CMDS
    for outcome in ("selected_lhs", "selected_rhs")
)

CMP_GROUP = CoverGroupDef(
    "amoalu_cmp",
    (
        CoverPointDef(
            "cmp_cmd",
            {
                "min_signed": Bin.values("min_signed"),
                "max_signed": Bin.values("max_signed"),
                "min_unsigned": Bin.values("min_unsigned"),
                "max_unsigned": Bin.values("max_unsigned"),
            },
            description=(
                "C-CMP-NARROW/C-CMP-WIDE/C-CMP-ODD: min/max signed/unsigned "
                "command classes 0xC-0xF"
            ),
        ),
        CoverPointDef(
            "cmp_signedness",
            {
                "signed": Bin.values("signed"),
                "unsigned": Bin.values("unsigned"),
            },
            description=(
                "C-CMP-NARROW/C-CMP-WIDE: signed (0xC/0xD) and unsigned (0xE/0xF) "
                "comparison domains"
            ),
        ),
        CoverPointDef(
            "cmp_narrow_lane",
            CMP_NARROW_LANE_BINS,
            description=(
                "C-CMP-NARROW/A-CMP-NARROW/S-CMP-NARROW-P1,P2: 8 byte lanes and 4 "
                "aligned halfword lanes; non_contiguous_p2 ignored as deferred "
                "S-CMP-NARROW-NONCONTIG (O-MASK-DOMAIN)"
            ),
        ),
        CoverPointDef(
            "cmp_wide_select",
            {
                "wide_64_mask4_1": Bin.values("wide_64_mask4_1"),
                "low_32_mask4_0_mask2_0": Bin.values("low_32_mask4_0_mask2_0"),
                "low_32_mask4_0_mask2_1": Bin.values("low_32_mask4_0_mask2_1"),
            },
            description=(
                "C-CMP-WIDE/A-CMP-WIDE/S-CMP-WIDE-64,S-CMP-WIDE-32: mask[4]=1 "
                "64-bit compare and mask[4]=0 low-32 compare with mask[2]=0/1"
            ),
        ),
        CoverPointDef(
            "cmp_relation",
            {
                "lhs_lt_rhs": Bin.values("lhs_lt_rhs"),
                "lhs_eq_rhs": Bin.values("lhs_eq_rhs"),
                "lhs_gt_rhs": Bin.values("lhs_gt_rhs"),
            },
            description=(
                "C-CMP-NARROW/C-CMP-WIDE: comparison relation lhs<rhs, lhs=rhs, "
                "lhs>rhs in the selected narrow/wide domain"
            ),
        ),
        CoverPointDef(
            "cmp_sign_opposite",
            {
                "same_sign": Bin.values("same_sign"),
                "sign_opposite": Bin.values("sign_opposite"),
            },
            description=(
                "C-CMP-NARROW/C-CMP-WIDE: sign-bit same vs opposite operand pairs"
            ),
        ),
        CoverPointDef(
            "cmp_sign_boundary",
            {
                "narrow8_min_max": Bin.values("narrow8_min_max"),
                "narrow16_min_max": Bin.values("narrow16_min_max"),
                "wide32_min_max": Bin.values("wide32_min_max"),
                "wide64_min_max": Bin.values("wide64_min_max"),
            },
            description=(
                "C-CMP-NARROW/C-CMP-WIDE: 0x80/0x7F, 0x8000/0x7FFF, "
                "0x80000000/0x7FFFFFFF and 64-bit sign boundary pairs"
            ),
        ),
        CoverPointDef(
            "cmp_result_domain",
            {
                "min_lhs": Bin.values("min_lhs"),
                "min_rhs": Bin.values("min_rhs"),
                "max_lhs": Bin.values("max_lhs"),
                "max_rhs": Bin.values("max_rhs"),
            },
            description=(
                "C-CMP-NARROW/C-CMP-WIDE/C-CMP-ODD: min/max result domain selecting "
                "lhs or rhs"
            ),
        ),
        CoverPointDef(
            "cmp_selection_outcome",
            {
                "selected_lhs": Bin.values("selected_lhs"),
                "selected_rhs": Bin.values("selected_rhs"),
            },
            description=(
                "C-CMP-NARROW/C-CMP-WIDE/C-CMP-ODD: observable min/max selection "
                "outcome lhs or rhs"
            ),
        ),
        CoverPointDef(
            "cmp_odd_popcount",
            {
                "popcount_0": Bin.values("popcount_0"),
                "popcount_3": Bin.values("popcount_3"),
            },
            description=(
                "C-CMP-ODD/A-CMP-ODD/S-CMP-ODD: popcount=0 and popcount=3 less=0 "
                "characterization (O-MASK-DOMAIN open)"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "cmp_cmd_x_relation",
            ("cmp_cmd", "cmp_relation"),
            include=CMP_CMD_X_RELATION_INCLUDE,
            description="C-CMP-NARROW/C-CMP-WIDE: comparison command x relation",
        ),
        CrossDef(
            "cmp_cmd_x_wide_select",
            ("cmp_cmd", "cmp_wide_select"),
            include=CMP_CMD_X_WIDE_SELECT_INCLUDE,
            description=(
                "C-CMP-WIDE/A-CMP-WIDE/S-CMP-WIDE-64,S-CMP-WIDE-32: comparison "
                "command x wide/low-32 select"
            ),
        ),
        CrossDef(
            "cmp_cmd_x_narrow_lane",
            ("cmp_cmd", "cmp_narrow_lane"),
            include=CMP_CMD_X_NARROW_LANE_INCLUDE,
            description=(
                "C-CMP-NARROW/A-CMP-NARROW/S-CMP-NARROW-P1,P2: comparison command x "
                "narrow lane selection"
            ),
        ),
        CrossDef(
            "cmp_cmd_x_selection",
            ("cmp_cmd", "cmp_selection_outcome"),
            include=CMP_CMD_X_SELECTION_INCLUDE,
            description=(
                "C-CMP-NARROW/C-CMP-WIDE/C-CMP-ODD: comparison command x selection "
                "outcome"
            ),
        ),
    ),
    description=_group_description("amoalu_cmp"),
)


DEFAULT_CMD_X_MASK_INCLUDE = tuple(
    ("cmd_%d" % cmd, mode)
    for cmd in range(8)
    for mode in ("all_zero", "all_one", "single_byte", "multi_byte_mixed")
)

DEFAULT_GROUP = CoverGroupDef(
    "amoalu_default",
    (
        CoverPointDef(
            "default_cmd",
            {"cmd_%d" % cmd: Bin.values(cmd) for cmd in range(8)},
            description=(
                "C-CMD-DEFAULT/A-CMD-DEFAULT/S-CMD-DEFAULT: default command codes "
                "0x0-0x7 (O-CMD-ENC open)"
            ),
        ),
        CoverPointDef(
            "default_mask_mode",
            {
                "all_zero": Bin.values("all_zero"),
                "all_one": Bin.values("all_one"),
                "single_byte": Bin.values("single_byte"),
                "multi_byte_mixed": Bin.values("multi_byte_mixed"),
            },
            description=(
                "C-CMD-DEFAULT/S-CMD-DEFAULT: mask merge modes under default commands"
            ),
        ),
        CoverPointDef(
            "default_operand_distinct",
            {
                "lhs_eq_rhs": Bin.values("lhs_eq_rhs"),
                "lhs_ne_rhs": Bin.values("lhs_ne_rhs"),
            },
            description=(
                "C-CMD-DEFAULT/S-CMD-DEFAULT: equal and distinct lhs/rhs operand "
                "samples under default commands"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "default_cmd_x_mask_mode",
            ("default_cmd", "default_mask_mode"),
            include=DEFAULT_CMD_X_MASK_INCLUDE,
            description=(
                "C-CMD-DEFAULT/A-CMD-DEFAULT/S-CMD-DEFAULT: default command x mask "
                "merge mode"
            ),
        ),
    ),
    description=_group_description("amoalu_default"),
)


FORMAL_GROUP_DEFS: dict[str, CoverGroupDef] = {
    "amoalu_interface_mask": IFACE_MASK_GROUP,
    "amoalu_add": ADD_GROUP,
    "amoalu_logic": LOGIC_GROUP,
    "amoalu_cmp": CMP_GROUP,
    "amoalu_default": DEFAULT_GROUP,
}

FORMAL_INSTANCE_NAMES: dict[str, str] = {
    "amoalu_interface_mask": "amoalu.interface_mask",
    "amoalu_add": "amoalu.add",
    "amoalu_logic": "amoalu.logic",
    "amoalu_cmp": "amoalu.cmp",
    "amoalu_default": "amoalu.default",
}

FORMAL_SAMPLING_CONTRACT = "AMOALU-combinational-transaction-sample"

# ---------------------------------------------------------------------------
# Auxiliary self-check group (capture=False; local assertions only)
# ---------------------------------------------------------------------------

SELFTEST_GROUP = CoverGroupDef(
    "amoalu_coverage_selftest",
    (
        CoverPointDef(
            "selftest_cmd",
            {
                "add": Bin.values(0x8),
                "logic_or": Bin.values(0xA),
                "other": Bin.ranges((0, 7), (9, 9), (11, 31)),
            },
            description=(
                "SELFTEST-ONLY: local coverage model self-check; no DUT functional credit"
            ),
        ),
        CoverPointDef(
            "selftest_mask_pop",
            {
                "p0": Bin.values(0),
                "p1": Bin.values(1),
                "p2": Bin.values(2),
                "p3_plus": Bin.range(3, 8),
            },
            description=(
                "SELFTEST-ONLY: local coverage model self-check; no DUT functional credit"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "selftest_cmd_x_pop",
            ("selftest_cmd", "selftest_mask_pop"),
            description=(
                "SELFTEST-ONLY: local cross-bin self-check; no DUT functional credit"
            ),
        ),
    ),
    description=(
        "Auxiliary capture=False coverage self-check group; used only for local "
        "report() assertions and excluded from formal DUT functional coverage"
    ),
)


# ---------------------------------------------------------------------------
# Coverage model policy (goal, threshold, weight, ignore, cross scope)
# ---------------------------------------------------------------------------

COVERAGE_MODEL_POLICY: dict[str, str] = {
    "goal_policy": (
        "All formal groups, points and crosses keep goal=100.0; no goal was "
        "lowered and no normal bin was deleted to obtain green results."
    ),
    "threshold_policy": (
        "Every normal bin requires at_least=1 hit; weight=1 on every point and "
        "cross so functional coverage is unweighted bin coverage."
    ),
    "ignore_policy": (
        "Only deferred/open items are recorded as Bin.ignore: non_contiguous_p2 "
        "in add_narrow_lane and cmp_narrow_lane (S-ADD-NARROW-MISALIGNED / "
        "S-CMP-NARROW-NONCONTIG, O-MASK-DOMAIN) and unclassified_high in cmd_code "
        "and cmd_family (io_cmd 0x10-0x1F, O-CMD-ENC). Ignore bins stay visible "
        "in schema/report counts but are excluded from the goal denominator; they "
        "are not normal pass credit."
    ),
    "cross_policy": (
        "Cross include lists contain only reachable normal-bin combinations: "
        "8 recognized opcodes x 5 popcount classes; command family x merge mode; "
        "8 byte lanes and 4 aligned halfword lanes x applicable carry classes; "
        "logic command x operand pattern/mask mode; comparison command x "
        "relation/wide select/narrow lane/selection; default cmd 0x0-0x7 x mask "
        "mode. Ignore bins and impossible lane/carry or command/selection "
        "combinations are excluded from cross include."
    ),
    "unobservable_policy": (
        "A-UNMASKED/G-UNMASKED/C-UNMASKED have no exported port and no formal "
        "bins or sampling entry; they remain deferred/unproven."
    ),
}


# ---------------------------------------------------------------------------
# Transaction snapshot and sampling interface
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AmoaluPortSnapshot:
    """Immutable same-tick combinational snapshot of the AMOALU ports."""

    io_mask: int
    io_cmd: int
    io_lhs: int
    io_rhs: int
    io_out: int


def snapshot_from_dut(dut: Any) -> AmoaluPortSnapshot:
    """Read one same-tick combinational snapshot from a real AMOALU DUT.

    Call this only after driving the inputs, letting combinational evaluation
    settle (for example RefreshComb or await CombStable) and completing the
    independent comparison of io_out.  No clock or handshake edge is involved.
    """

    def _read(port: Any) -> int:
        value = getattr(port, "value", port)
        return int(value)

    return AmoaluPortSnapshot(
        io_mask=_read(dut.io_mask),
        io_cmd=_read(dut.io_cmd),
        io_lhs=_read(dut.io_lhs),
        io_rhs=_read(dut.io_rhs),
        io_out=_read(dut.io_out),
    )


def _snapshot_fields(snapshot: Any) -> dict[str, int]:
    if isinstance(snapshot, AmoaluPortSnapshot):
        return {
            "io_mask": snapshot.io_mask,
            "io_cmd": snapshot.io_cmd,
            "io_lhs": snapshot.io_lhs,
            "io_rhs": snapshot.io_rhs,
            "io_out": snapshot.io_out,
        }
    if isinstance(snapshot, Mapping):
        keys = ("io_mask", "io_cmd", "io_lhs", "io_rhs", "io_out")
        missing = [key for key in keys if key not in snapshot]
        if missing:
            raise ValueError("snapshot missing ports: %s" % ",".join(missing))
        return {key: int(snapshot[key]) for key in keys}
    keys = ("io_mask", "io_cmd", "io_lhs", "io_rhs", "io_out")
    if not all(hasattr(snapshot, key) for key in keys):
        raise TypeError(
            "snapshot must be AmoaluPortSnapshot, a mapping or expose "
            "io_mask/io_cmd/io_lhs/io_rhs/io_out"
        )
    return {key: int(getattr(snapshot, key)) for key in keys}


def _validate_ports(fields: Mapping[str, int]) -> None:
    if not 0 <= fields["io_mask"] <= 0xFF:
        raise ValueError("io_mask must be an 8-bit value")
    if not 0 <= fields["io_cmd"] <= 0x1F:
        raise ValueError("io_cmd must be a 5-bit value")
    for key in ("io_lhs", "io_rhs", "io_out"):
        if not 0 <= fields[key] <= MASK64:
            raise ValueError("%s must be a 64-bit value" % key)


def derive_coverage_fields(
    *,
    io_mask: int,
    io_cmd: int,
    io_lhs: int,
    io_rhs: int,
    io_out: int,
) -> dict[str, Any]:
    """Derive all point fields from one same-tick combinational port snapshot.

    The raw port values are kept in the returned mapping so every sample is
    traceable to the observed io_mask/io_cmd/io_lhs/io_rhs/io_out snapshot.
    Derived classification is input-domain bookkeeping only; it never replaces
    the independent expected-value comparison of io_out.
    """

    raw = {
        "io_mask": int(io_mask),
        "io_cmd": int(io_cmd),
        "io_lhs": int(io_lhs),
        "io_rhs": int(io_rhs),
        "io_out": int(io_out),
    }
    _validate_ports(raw)
    mask = raw["io_mask"]
    cmd = raw["io_cmd"]
    lhs = raw["io_lhs"]
    rhs = raw["io_rhs"]
    pc = mask.bit_count()

    if cmd == 0x8:
        family = "add"
    elif cmd in (0x9, 0xA, 0xB):
        family = "logic"
    elif cmd in (0xC, 0xD, 0xE, 0xF):
        family = "cmp"
    elif 0 <= cmd <= 7:
        family = "default_reserved"
    else:
        family = "unclassified_high"

    lane = _lane_class(mask)
    is_add = cmd == 0x8
    logic_cmd = {0x9: "xor", 0xA: "or", 0xB: "and"}.get(cmd)
    cmp_cmd = {
        0xC: "min_signed",
        0xD: "max_signed",
        0xE: "min_unsigned",
        0xF: "max_unsigned",
    }.get(cmd)
    is_cmp = cmp_cmd is not None
    is_default = 0 <= cmd <= 7

    fields: dict[str, Any] = dict(raw)
    fields["cmd_family"] = family

    # ADD group fields
    fields["add_narrow_lane"] = (
        mask if is_add and pc in (1, 2) and lane is not None else -1
    )
    fields["add_carry_class"] = (
        _add_carry_class(lhs, rhs, mask)
        if is_add and pc in (1, 2) and lane in NARROW_LANE_BINS
        else "not_applicable"
    )
    fields["add_wide_mask3"] = (
        ((mask >> 3) & 1) if is_add and pc >= 4 else -1
    )
    fields["add_wide_carry_class"] = (
        _add_wide_carry_class(lhs, rhs, mask)
        if is_add and pc >= 4
        else "not_applicable"
    )
    fields["add_odd_popcount"] = (
        "popcount_%d" % pc
        if is_add and pc in (0, 3)
        else "not_applicable"
    )
    fields["add_operand_boundary"] = (
        _add_operand_boundary(lhs, rhs) if is_add else "not_applicable"
    )

    # LOGIC group fields
    fields["logic_cmd"] = logic_cmd or "not_applicable"
    fields["logic_operand_pattern"] = (
        _logic_operand_pattern(lhs, rhs)
        if logic_cmd is not None
        else "not_applicable"
    )
    fields["logic_mask_mode"] = (
        _mask_merge_mode(mask)
        if logic_cmd is not None
        else "not_applicable"
    )

    # CMP group fields
    fields["cmp_cmd"] = cmp_cmd or "not_applicable"
    fields["cmp_signedness"] = (
        ("signed" if cmd in (0xC, 0xD) else "unsigned")
        if is_cmp
        else "not_applicable"
    )
    fields["cmp_narrow_lane"] = (
        mask if is_cmp and pc in (1, 2) and lane is not None else -1
    )
    if is_cmp and pc >= 4:
        if mask & 0x10:
            wide_select = "wide_64_mask4_1"
        elif mask & 0x04:
            wide_select = "low_32_mask4_0_mask2_1"
        else:
            wide_select = "low_32_mask4_0_mask2_0"
    else:
        wide_select = "not_applicable"
    fields["cmp_wide_select"] = wide_select
    fields["cmp_relation"] = (
        _cmp_relation(lhs, rhs, cmd, mask) if is_cmp else "not_applicable"
    )
    fields["cmp_sign_opposite"] = (
        _cmp_sign_opposite(lhs, rhs, mask) if is_cmp else "not_applicable"
    )
    fields["cmp_sign_boundary"] = (
        _cmp_sign_boundary(lhs, rhs, mask) if is_cmp else "not_applicable"
    )
    if is_cmp and _cmp_result_applicable(mask):
        less = _cmp_less(lhs, rhs, cmd, mask)
        is_min = cmd in (0xC, 0xE)
        selected_lhs = (is_min and less) or ((not is_min) and (not less))
        fields["cmp_result_domain"] = (
            ("min_" if is_min else "max_") + ("lhs" if selected_lhs else "rhs")
        )
        fields["cmp_selection_outcome"] = (
            "selected_lhs" if selected_lhs else "selected_rhs"
        )
    else:
        fields["cmp_result_domain"] = "not_applicable"
        fields["cmp_selection_outcome"] = "not_applicable"
    fields["cmp_odd_popcount"] = (
        "popcount_%d" % pc
        if is_cmp and pc in (0, 3)
        else "not_applicable"
    )

    # DEFAULT group fields
    # The default_cmd point bins match integer command codes 0..7
    # (Bin.values(cmd)); the sampled field must therefore carry the integer
    # io_cmd value, not the bin name string.
    fields["default_cmd"] = cmd if is_default else -1
    fields["default_mask_mode"] = (
        _mask_merge_mode(mask) if is_default else "not_applicable"
    )
    fields["default_operand_distinct"] = (
        ("lhs_ne_rhs" if lhs != rhs else "lhs_eq_rhs")
        if is_default
        else "not_applicable"
    )
    return fields


def instantiate_amoalu_groups(*, capture: bool = True) -> dict[str, Any]:
    """Instantiate the formal AMOALU functional coverage groups.

    Formal groups use capture=True and are sampled only through
    sample_amoalu_transaction() after an independently compared transaction.
    Passing capture=False yields local, unregistered copies for self-tests.
    """

    return {
        name: FORMAL_GROUP_DEFS[name].instantiate(
            FORMAL_INSTANCE_NAMES[name],
            contract=FORMAL_SAMPLING_CONTRACT,
            capture=capture,
        )
        for name in FORMAL_GROUP_DEFS
    }


def sample_amoalu_transaction(
    groups: Mapping[str, Any],
    snapshot: Any,
    *,
    compared: bool = False,
    metadata: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Sample one pure-combinational, independently compared transaction.

    The DUT has no clock, reset, valid/ready or state.  The caller must drive
    io_mask/io_cmd/io_lhs/io_rhs, let combinational evaluation settle, sample
    io_out and finish the independent comparison; only then pass compared=True.
    """

    if compared is not True:
        raise ValueError(
            "formal AMOALU functional coverage only samples independently "
            "compared transactions; pass compared=True after io_out comparison"
        )
    raw = _snapshot_fields(snapshot)
    _validate_ports(raw)
    fields = derive_coverage_fields(**raw)
    meta = {
        "io_mask": raw["io_mask"],
        "io_cmd": raw["io_cmd"],
        "io_lhs": raw["io_lhs"],
        "io_rhs": raw["io_rhs"],
        "io_out": raw["io_out"],
        "compared": True,
    }
    if metadata:
        meta.update(dict(metadata))
    results: dict[str, Any] = {}
    for name, group in groups.items():
        results[name] = group.sample(fields, metadata=meta)
    return results


def instantiate_selftest_group() -> Any:
    """Instantiate the auxiliary capture=False coverage self-check group."""

    return SELFTEST_GROUP.instantiate(
        "amoalu.coverage_selftest",
        contract="AMOALU-coverage-selftest",
        capture=False,
    )


def sample_selftest(
    group: Any,
    *,
    cmd: int,
    mask_pop: int,
    metadata: Mapping[str, Any] | None = None,
) -> Any:
    """Local-only sample for the auxiliary capture=False self-check group."""

    return group.sample(
        {"selftest_cmd": cmd, "selftest_mask_pop": mask_pop},
        metadata=metadata,
    )


# ---------------------------------------------------------------------------
# Checkpoint -> coverage implementation / sampling entry map
# ---------------------------------------------------------------------------

CHECKPOINT_COVERAGE_MAP: dict[str, dict[str, Any]] = {
    "C-IFACE": {
        "group": "amoalu_interface_mask",
        "points": ("cmd_code", "cmd_family", "mask_popcount", "cmd_x_popcount"),
        "sampling_entry": "sample_amoalu_transaction",
        "stimulus_observation": (
            "multiple mask/cmd/lhs/rhs vectors and repeated/single-change inputs; "
            "same-tick io_mask/io_cmd/io_lhs/io_rhs/io_out snapshot"
        ),
    },
    "C-MASK": {
        "group": "amoalu_interface_mask",
        "points": (
            "mask_merge_mode",
            "byte0_merge_source",
            "byte1_merge_source",
            "byte2_merge_source",
            "byte3_merge_source",
            "byte4_merge_source",
            "byte5_merge_source",
            "byte6_merge_source",
            "byte7_merge_source",
            "cmd_family_x_merge",
        ),
        "sampling_entry": "sample_amoalu_transaction",
        "stimulus_observation": (
            "mask 0x00/0xFF/single/mixed across command families; compare all 8 "
            "byte channels in io_out"
        ),
    },
    "C-ADD-NARROW": {
        "group": "amoalu_add",
        "points": (
            "add_narrow_lane",
            "add_carry_class",
            "add_lane_x_carry",
            "add_operand_boundary",
        ),
        "sampling_entry": "sample_amoalu_transaction",
        "stimulus_observation": (
            "cmd=0x8 popcount=1/2 aligned masks with carry boundaries; same-tick "
            "io_out comparison"
        ),
    },
    "C-ADD-WIDE": {
        "group": "amoalu_add",
        "points": (
            "add_wide_mask3",
            "add_wide_carry_class",
            "add_operand_boundary",
        ),
        "sampling_entry": "sample_amoalu_transaction",
        "stimulus_observation": (
            "cmd=0x8 popcount>=4 with mask[3]=0/1 and bit31/bit32/bit63 carry "
            "boundaries; same-tick io_out comparison"
        ),
    },
    "C-ADD-ODD": {
        "group": "amoalu_add",
        "points": ("add_odd_popcount", "add_operand_boundary"),
        "sampling_entry": "sample_amoalu_transaction",
        "stimulus_observation": (
            "cmd=0x8 popcount=3/0 representative masks; characterization only "
            "while O-MASK-DOMAIN is open"
        ),
    },
    "C-LOGIC-AND": {
        "group": "amoalu_logic",
        "points": (
            "logic_cmd",
            "logic_operand_pattern",
            "logic_mask_mode",
            "logic_cmd_x_pattern",
            "logic_cmd_x_mask",
        ),
        "sampling_entry": "sample_amoalu_transaction",
        "stimulus_observation": (
            "cmd=0xB with boundary/random operands and multiple masks; same-tick "
            "io_out comparison"
        ),
    },
    "C-LOGIC-XOR": {
        "group": "amoalu_logic",
        "points": (
            "logic_cmd",
            "logic_operand_pattern",
            "logic_mask_mode",
            "logic_cmd_x_pattern",
            "logic_cmd_x_mask",
        ),
        "sampling_entry": "sample_amoalu_transaction",
        "stimulus_observation": (
            "cmd=0x9 with boundary/random operands and multiple masks; same-tick "
            "io_out comparison"
        ),
    },
    "C-LOGIC-OR": {
        "group": "amoalu_logic",
        "points": (
            "logic_cmd",
            "logic_operand_pattern",
            "logic_mask_mode",
            "logic_cmd_x_pattern",
            "logic_cmd_x_mask",
        ),
        "sampling_entry": "sample_amoalu_transaction",
        "stimulus_observation": (
            "cmd=0xA with boundary/random operands and multiple masks; same-tick "
            "io_out comparison"
        ),
    },
    "C-CMP-NARROW": {
        "group": "amoalu_cmp",
        "points": (
            "cmp_cmd",
            "cmp_signedness",
            "cmp_narrow_lane",
            "cmp_relation",
            "cmp_sign_opposite",
            "cmp_sign_boundary",
            "cmp_result_domain",
            "cmp_selection_outcome",
            "cmp_cmd_x_relation",
            "cmp_cmd_x_narrow_lane",
            "cmp_cmd_x_selection",
        ),
        "sampling_entry": "sample_amoalu_transaction",
        "stimulus_observation": (
            "cmd 0xC-0xF popcount=1/2 aligned lanes with <,=,> and sign boundaries; "
            "same-tick io_out comparison"
        ),
    },
    "C-CMP-WIDE": {
        "group": "amoalu_cmp",
        "points": (
            "cmp_cmd",
            "cmp_signedness",
            "cmp_wide_select",
            "cmp_relation",
            "cmp_sign_opposite",
            "cmp_sign_boundary",
            "cmp_result_domain",
            "cmp_selection_outcome",
            "cmp_cmd_x_relation",
            "cmp_cmd_x_wide_select",
            "cmp_cmd_x_selection",
        ),
        "sampling_entry": "sample_amoalu_transaction",
        "stimulus_observation": (
            "cmd 0xC-0xF popcount>=4 mask[4]=1/0 and mask[2] change; same-tick "
            "io_out comparison"
        ),
    },
    "C-CMP-ODD": {
        "group": "amoalu_cmp",
        "points": (
            "cmp_cmd",
            "cmp_odd_popcount",
            "cmp_result_domain",
            "cmp_selection_outcome",
            "cmp_cmd_x_selection",
        ),
        "sampling_entry": "sample_amoalu_transaction",
        "stimulus_observation": (
            "cmd 0xC-0xF popcount=0/3 representative masks; characterization only "
            "while O-MASK-DOMAIN is open"
        ),
    },
    "C-CMD-DEFAULT": {
        "group": "amoalu_default",
        "points": (
            "default_cmd",
            "default_mask_mode",
            "default_operand_distinct",
            "default_cmd_x_mask_mode",
        ),
        "sampling_entry": "sample_amoalu_transaction",
        "stimulus_observation": (
            "cmd 0x0-0x7 with multiple masks and equal/distinct operands; "
            "same-tick io_out comparison"
        ),
    },
    "C-UNMASKED": {
        "group": None,
        "points": (),
        "sampling_entry": None,
        "disposition": (
            "deferred/unobservable (O-UNMASKED): AMOALU.sv exports only io_out; "
            "no port-level sampling entry exists"
        ),
    },
}


# ---------------------------------------------------------------------------
# Traceability / consistency self-check
# ---------------------------------------------------------------------------

_SPEC_DIR = Path(__file__).resolve().parent / "docs" / "spec"
_DESIGN_SPEC = _SPEC_DIR / "design" / "AMOALU.md"
_VERIFICATION_SPEC = _SPEC_DIR / "verification" / "AMOALU.md"


def _declared_spec_ids(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    return set(
        match.group(1)
        for match in re.finditer(
            r"^\s*-\s+(?:id|scenario):\s*([A-Za-z0-9_-]+)\s*$",
            text,
            re.MULTILINE,
        )
    )


def traceability_issues() -> list[str]:
    """Return consistency issues between coverage model and declared IDs.

    This mechanical check only proves the accounting tables agree; it does not
    prove oracle semantics, legal stimulus or that any comparison executed.
    """

    issues: list[str] = []
    group_names = set(FORMAL_GROUP_DEFS)
    trace_names = set(GROUP_TRACEABILITY)
    if group_names != trace_names:
        issues.append(
            "formal group/traceability mismatch: defs=%s trace=%s"
            % (sorted(group_names), sorted(trace_names))
        )
    if group_names != set(FORMAL_INSTANCE_NAMES):
        issues.append("formal group/instance name mismatch")

    for name, definition in FORMAL_GROUP_DEFS.items():
        schema = definition.to_dict()
        point_names = {point["name"] for point in schema["points"]}
        cross_names = {cross["name"] for cross in schema["crosses"]}
        trace = GROUP_TRACEABILITY.get(name)
        if trace is None:
            continue
        if set(trace["points"]) != point_names:
            issues.append(
                "%s point trace mismatch: declared=%s actual=%s"
                % (name, sorted(trace["points"]), sorted(point_names))
            )
        if set(trace["crosses"]) != cross_names:
            issues.append(
                "%s cross trace mismatch: declared=%s actual=%s"
                % (name, sorted(trace["crosses"]), sorted(cross_names))
            )
        description = definition.description
        for key in (
            ("behavior_group",)
            + tuple(trace["requirements"])
            + tuple(trace["checkpoints"])
            + tuple(trace["scenarios"])
        ):
            if key not in description:
                issues.append("%s description missing ID %s" % (name, key))
        for point in schema["points"]:
            if not point.get("description"):
                issues.append("%s point %s lacks description" % (name, point["name"]))
            elif not any(cp in point["description"] for cp in trace["checkpoints"]):
                issues.append(
                    "%s point %s description lacks checkpoint ID"
                    % (name, point["name"])
                )
        for cross in schema["crosses"]:
            if not cross.get("description"):
                issues.append("%s cross %s lacks description" % (name, cross["name"]))
            elif not any(cp in cross["description"] for cp in trace["checkpoints"]):
                issues.append(
                    "%s cross %s description lacks checkpoint ID"
                    % (name, cross["name"])
                )

    allowed_ignore_bins = {
        ("amoalu_interface_mask", "cmd_code", "unclassified_high"),
        ("amoalu_interface_mask", "cmd_family", "unclassified_high"),
        ("amoalu_add", "add_narrow_lane", "non_contiguous_p2"),
        ("amoalu_cmp", "cmp_narrow_lane", "non_contiguous_p2"),
    }
    seen_ignore_bins: set[tuple[str, str, str]] = set()
    for name, definition in FORMAL_GROUP_DEFS.items():
        schema = definition.to_dict()
        if float(schema.get("goal", 0.0)) != 100.0:
            issues.append("%s goal must stay 100.0" % name)
        point_bins = {}
        for point in schema["points"]:
            point_bins[point["name"]] = {
                item["name"]: item.get("kind", "normal")
                for item in point["bins"]
            }
            if float(point.get("goal", 0.0)) != 100.0:
                issues.append("%s point %s goal must stay 100.0" % (name, point["name"]))
            if int(point.get("weight", 1)) != 1:
                issues.append("%s point %s weight must stay 1" % (name, point["name"]))
            for item in point["bins"]:
                kind = item.get("kind", "normal")
                if kind == "normal":
                    if int(item.get("at_least", 1)) < 1:
                        issues.append(
                            "%s point %s bin %s requires at_least >= 1"
                            % (name, point["name"], item["name"])
                        )
                elif kind == "ignore":
                    seen_ignore_bins.add((name, point["name"], item["name"]))
                else:
                    issues.append(
                        "%s point %s bin %s has unexpected kind %s"
                        % (name, point["name"], item["name"], kind)
                    )
        for cross in schema["crosses"]:
            if float(cross.get("goal", 0.0)) != 100.0:
                issues.append("%s cross %s goal must stay 100.0" % (name, cross["name"]))
            if int(cross.get("weight", 1)) != 1:
                issues.append("%s cross %s weight must stay 1" % (name, cross["name"]))
            if int(cross.get("at_least", 1)) < 1:
                issues.append(
                    "%s cross %s requires at_least >= 1" % (name, cross["name"])
                )
            include = cross.get("include")
            if include is None:
                issues.append(
                    "%s cross %s must declare explicit reachable include scope"
                    % (name, cross["name"])
                )
                continue
            seen_combos = set()
            for combo in include:
                combo_key = tuple(combo)
                if combo_key in seen_combos:
                    issues.append(
                        "%s cross %s has duplicate include %s"
                        % (name, cross["name"], combo_key)
                    )
                seen_combos.add(combo_key)
                if len(combo) != len(cross["points"]):
                    issues.append(
                        "%s cross %s include %s has wrong arity"
                        % (name, cross["name"], combo_key)
                    )
                    continue
                for point_name, bin_name in zip(cross["points"], combo):
                    if point_name not in point_bins:
                        issues.append(
                            "%s cross %s references missing point %s"
                            % (name, cross["name"], point_name)
                        )
                    elif bin_name not in point_bins[point_name]:
                        issues.append(
                            "%s cross %s include references missing bin %s.%s"
                            % (name, cross["name"], point_name, bin_name)
                        )
                    elif point_bins[point_name][bin_name] == "ignore":
                        issues.append(
                            "%s cross %s include must not use ignore bin %s.%s"
                            % (name, cross["name"], point_name, bin_name)
                        )
    if seen_ignore_bins != allowed_ignore_bins:
        issues.append(
            "ignore bin set mismatch: actual=%s allowed=%s"
            % (sorted(seen_ignore_bins), sorted(allowed_ignore_bins))
        )

    for behavior_group, info in BEHAVIOR_GROUP_MAP.items():
        coverage_group = info.get("coverage_group")
        if coverage_group is None:
            if not info.get("disposition"):
                issues.append(
                    "%s has no coverage group and no disposition" % behavior_group
                )
            continue
        if coverage_group not in FORMAL_GROUP_DEFS:
            issues.append(
                "%s references missing coverage group %s"
                % (behavior_group, coverage_group)
            )
            continue
        trace = GROUP_TRACEABILITY[coverage_group]
        if trace["behavior_group"] != behavior_group:
            issues.append(
                "%s coverage group %s belongs to %s"
                % (behavior_group, coverage_group, trace["behavior_group"])
            )
        for requirement in info["requirements"]:
            if requirement not in trace["requirements"]:
                issues.append(
                    "%s requirement %s not in group trace"
                    % (behavior_group, requirement)
                )
        for checkpoint in info["checkpoints"]:
            if checkpoint not in trace["checkpoints"]:
                issues.append(
                    "%s checkpoint %s not in group trace"
                    % (behavior_group, checkpoint)
                )

    all_trace_requirements = set()
    all_trace_checkpoints = set()
    all_trace_scenarios = set()
    for trace in GROUP_TRACEABILITY.values():
        all_trace_requirements.update(trace["requirements"])
        all_trace_checkpoints.update(trace["checkpoints"])
        all_trace_scenarios.update(trace["scenarios"])

    for requirement, info in REQUIREMENT_GROUP_MAP.items():
        status = info.get("status")
        if status not in ("active", "deferred"):
            issues.append("requirement %s has invalid status %s" % (requirement, status))
        if status == "deferred":
            if not info.get("reason"):
                issues.append("deferred requirement %s lacks reason" % requirement)
            continue
        if not info.get("coverage_groups"):
            issues.append("active requirement %s has no coverage group" % requirement)
        for coverage_group in info.get("coverage_groups", ()):
            if coverage_group not in FORMAL_GROUP_DEFS:
                issues.append(
                    "requirement %s references missing group %s"
                    % (requirement, coverage_group)
                )
                continue
            schema = FORMAL_GROUP_DEFS[coverage_group].to_dict()
            point_names = {p["name"] for p in schema["points"]}
            cross_names = {c["name"] for c in schema["crosses"]}
            for point in info.get("points", ()):
                if point not in point_names and point not in cross_names:
                    issues.append(
                        "requirement %s references missing point %s in %s"
                        % (requirement, point, coverage_group)
                    )
        if requirement not in all_trace_requirements:
            issues.append(
                "active requirement %s not referenced by any group trace"
                % requirement
            )

    all_behavior_checkpoints = set()
    for info in BEHAVIOR_GROUP_MAP.values():
        all_behavior_checkpoints.update(info.get("checkpoints", ()))
    if set(CHECKPOINT_COVERAGE_MAP) != all_behavior_checkpoints:
        issues.append(
            "checkpoint coverage map mismatch: map=%s behavior=%s"
            % (sorted(CHECKPOINT_COVERAGE_MAP), sorted(all_behavior_checkpoints))
        )
    for checkpoint, info in CHECKPOINT_COVERAGE_MAP.items():
        group_name = info.get("group")
        if group_name is None:
            if not info.get("disposition"):
                issues.append(
                    "checkpoint %s has no group and no disposition" % checkpoint
                )
            continue
        if group_name not in FORMAL_GROUP_DEFS:
            issues.append(
                "checkpoint %s references missing group %s"
                % (checkpoint, group_name)
            )
            continue
        schema = FORMAL_GROUP_DEFS[group_name].to_dict()
        point_names = {p["name"] for p in schema["points"]}
        cross_names = {c["name"] for c in schema["crosses"]}
        for point in info.get("points", ()):
            if point not in point_names and point not in cross_names:
                issues.append(
                    "checkpoint %s references missing point %s in %s"
                    % (checkpoint, point, group_name)
                )
        if not info.get("sampling_entry"):
            issues.append("checkpoint %s lacks sampling entry" % checkpoint)

    deferred_scenarios = set()
    for item in DEFERRED_COVERAGE_ITEMS:
        scenario = item.get("scenario", "")
        if scenario.startswith("S-"):
            deferred_scenarios.add(scenario)
        if not item.get("reason"):
            issues.append("deferred coverage item %s lacks reason" % scenario)
        if item.get("requirement") not in REQUIREMENT_GROUP_MAP:
            issues.append(
                "deferred coverage item %s references unknown requirement %s"
                % (scenario, item.get("requirement"))
            )
    overlap = all_trace_scenarios & deferred_scenarios
    if overlap:
        issues.append(
            "scenarios both active and deferred: %s" % sorted(overlap)
        )

    if _DESIGN_SPEC.exists() and _VERIFICATION_SPEC.exists():
        design_ids = _declared_spec_ids(_DESIGN_SPEC)
        verification_ids = _declared_spec_ids(_VERIFICATION_SPEC)
        spec_groups = {x for x in design_ids if x.startswith("G-")}
        spec_requirements = {x for x in design_ids if x.startswith("A-")}
        spec_checkpoints = {x for x in design_ids if x.startswith("C-")}
        spec_scenarios = {x for x in verification_ids if x.startswith("S-")}
        if spec_groups != set(BEHAVIOR_GROUP_MAP):
            issues.append(
                "design behavior_groups mismatch: spec=%s map=%s"
                % (sorted(spec_groups), sorted(BEHAVIOR_GROUP_MAP))
            )
        if spec_requirements != set(REQUIREMENT_GROUP_MAP):
            issues.append(
                "design requirements mismatch: spec=%s map=%s"
                % (sorted(spec_requirements), sorted(REQUIREMENT_GROUP_MAP))
            )
        all_behavior_checkpoints = set()
        for info in BEHAVIOR_GROUP_MAP.values():
            all_behavior_checkpoints.update(info.get("checkpoints", ()))
        if spec_checkpoints != all_behavior_checkpoints:
            issues.append(
                "design checkpoints mismatch: spec=%s map=%s"
                % (sorted(spec_checkpoints), sorted(all_behavior_checkpoints))
            )
        if not all_trace_checkpoints.issubset(all_behavior_checkpoints):
            issues.append(
                "trace checkpoints not in behavior map: %s"
                % sorted(all_trace_checkpoints - all_behavior_checkpoints)
            )
        accounted_scenarios = all_trace_scenarios | deferred_scenarios
        if spec_scenarios != accounted_scenarios:
            issues.append(
                "verification scenarios mismatch: spec=%s accounted=%s"
                % (sorted(spec_scenarios), sorted(accounted_scenarios))
            )
    else:
        issues.append(
            "spec files missing for traceability self-check: %s, %s"
            % (_DESIGN_SPEC, _VERIFICATION_SPEC)
        )
    return issues


def assert_traceability() -> None:
    issues = traceability_issues()
    if issues:
        raise AssertionError(
            "AMOALU coverage traceability issues:\n" + "\n".join(issues)
        )


__all__ = [
    "AmoaluPortSnapshot",
    "BEHAVIOR_GROUP_MAP",
    "CHECKPOINT_COVERAGE_MAP",
    "COVERAGE_MODEL_POLICY",
    "CMP_GROUP",
    "DEFERRED_COVERAGE_ITEMS",
    "DEFAULT_GROUP",
    "FORMAL_GROUP_DEFS",
    "FORMAL_INSTANCE_NAMES",
    "FORMAL_SAMPLING_CONTRACT",
    "GROUP_TRACEABILITY",
    "IFACE_MASK_GROUP",
    "LOGIC_GROUP",
    "REQUIREMENT_GROUP_MAP",
    "SELFTEST_GROUP",
    "ADD_GROUP",
    "assert_traceability",
    "derive_coverage_fields",
    "instantiate_amoalu_groups",
    "instantiate_selftest_group",
    "sample_amoalu_transaction",
    "sample_selftest",
    "snapshot_from_dut",
    "traceability_issues",
]
