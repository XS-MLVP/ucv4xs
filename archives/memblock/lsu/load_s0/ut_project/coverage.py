"""Functional coverage model for LoadUnitS0 (Toffee CoverGroupDef/CoverPointDef).

Behavior families follow ut_project/docs/spec/design/LoadUnitS0.md and scenario
classes follow ut_project/docs/spec/verification/LoadUnitS0.md.  Every formal
cover group is one behavior family; cover points and bins record the class of
an observed transaction/cycle.  Sampling is transaction-level and must be
invoked from the single monitor/checker consume path *after* the independent
oracle comparison for that observation.  A bin hit proves only that a class was
observed; it never substitutes for the comparison itself.

Observation objects (valid phase only):
  * io_pipeOut_bits_* are sampled only when io_pipeOut_valid == 1
  * combinational request outputs are sampled only in their valid phase
  * io_is128Req and the four source ready outputs are sampled combinationally

Formal groups use capture=True (default).  The auxiliary self-check group
uses capture=False so selftest sampling and local assertions stay out of the
formal functional coverage JSON.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef

# ---------------------------------------------------------------------------
# Traceability constants (checked by tests/test_coverage_model_selftest.py)
# ---------------------------------------------------------------------------
BEHAVIOR_GROUP_IDS = (
    "G-LANE",
    "G-ORDER",
    "G-ARB",
    "G-ALIGN",
    "G-128",
    "G-TLB",
    "G-DCACHE",
    "G-FWD",
    "G-WAKEUP",
    "G-REG",
    "G-LEGAL",
    "G-OBS",
)

REQUIREMENT_IDS = (
    "R-LANE-ENTR",
    "R-LANE-LDIN",
    "R-LANE-FIELDS",
    "R-ORDER-SPLIT",
    "R-ORDER-YOUNG",
    "R-ARB-PRIO",
    "R-ARB-READY",
    "R-ALIGN",
    "R-ALIGN-CROSS",
    "R-128",
    "R-TLB-REQ",
    "R-TLB-FIELDS",
    "R-DCACHE-REQ",
    "R-DCACHE-FIELDS",
    "R-FWD-SQSB",
    "R-FWD-REPLAY",
    "R-WAKEUP",
    "R-REG-PIPEOUT",
    "R-PERF",
    "R-LRQALLOC",
    "R-CLK-RESET",
    "R-HANDSHAKE",
    "R-LEGAL-DOMAIN",
    "R-RESET-UNDEF",
    "R-OBS-PORT",
)

# Exact checkpoint identifiers from docs/spec/design/LoadUnitS0.md (25).
CHECKPOINT_IDS = (
    "C-LANE-ENTR",
    "C-LANE-LDIN",
    "C-LANE-FIELDS",
    "C-ORDER-SPLIT",
    "C-ORDER-YOUNG",
    "C-ARB-PRIO",
    "C-ARB-READY",
    "C-ALIGN",
    "C-ALIGN-CROSS",
    "C-128",
    "C-TLB-REQ",
    "C-TLB-FIELDS",
    "C-DCACHE-REQ",
    "C-DCACHE-FIELDS",
    "C-FWD-SQSB",
    "C-FWD-REPLAY",
    "C-WAKEUP",
    "C-REG-PIPEOUT",
    "C-PERF",
    "C-LRQALLOC",
    "C-CLK-RESET",
    "C-HANDSHAKE",
    "C-LEGAL-DOMAIN",
    "C-RESET-UNDEF",
    "C-OBS-PORT",
)

SCENARIO_IDS = (
    "S-LANE-ENTR",
    "S-LANE-LDIN-ADDR",
    "S-LANE-LDIN-OP",
    "S-LANE-FIELDS",
    "S-ORDER-SPLIT",
    "S-ORDER-YOUNG",
    "S-ARB-PRIO",
    "S-ARB-READY",
    "S-ALIGN-MATRIX",
    "S-ALIGN-CROSS",
    "S-128-IS128",
    "S-TLB-REQ",
    "S-TLB-FIELDS",
    "S-DCACHE-REQ",
    "S-DCACHE-FIELDS",
    "S-FWD-SQSB",
    "S-FWD-REPLAY",
    "S-WAKEUP",
    "S-REG-PIPEOUT",
    "S-REG-PIPEOUT-HOLD",
    "S-PERF",
    "S-LRQALLOC",
    "S-CLK-RESET",
    "S-HANDSHAKE",
    "S-LEGAL-DOMAIN",
    "S-RESET-UNDEF",
    "S-OBS-PORT",
    "S-OBS-PORT-DOMAIN",
    "S-DOWNSTREAM-RESP",
)

BEHAVIOR_TRACEABILITY = {
    "G-LANE": {
        "coverage_group": "lane",
        "requirements": ("R-LANE-ENTR", "R-LANE-LDIN", "R-LANE-FIELDS"),
        "checkpoints": ("C-LANE-ENTR", "C-LANE-LDIN", "C-LANE-FIELDS"),
        "scenarios": ("S-LANE-ENTR", "S-LANE-LDIN-ADDR", "S-LANE-LDIN-OP", "S-LANE-FIELDS"),
        "observation": "io_pipeOut_bits_* when io_pipeOut_valid=1 (entrance, vaddr, fullva, size, mask, accessType_*, noQuery, replayQueueIdx, paddr, mshrId)",
    },
    "G-ORDER": {
        "coverage_group": "order",
        "requirements": ("R-ORDER-SPLIT", "R-ORDER-YOUNG"),
        "checkpoints": ("C-ORDER-SPLIT", "C-ORDER-YOUNG"),
        "scenarios": ("S-ORDER-SPLIT", "S-ORDER-YOUNG"),
        "observation": "io_replay_ready only when io_replay_valid=1; pipeOut selected source entrance and io_pipeOut_valid; lqIdx inputs",
    },
    "G-ARB": {
        "coverage_group": "arb",
        "requirements": ("R-ARB-PRIO", "R-ARB-READY"),
        "checkpoints": ("C-ARB-PRIO", "C-ARB-READY"),
        "scenarios": ("S-ARB-PRIO", "S-ARB-READY"),
        "observation": "io_unalignTail_ready/io_replay_ready/io_fastReplay_ready/io_ldin_ready, io_pipeOut_bits_entrance, io_pipeOut_valid, io_dcacheReq_ready",
    },
    "G-ALIGN": {
        "coverage_group": "align",
        "requirements": ("R-ALIGN", "R-ALIGN-CROSS"),
        "checkpoints": ("C-ALIGN", "C-ALIGN-CROSS"),
        "scenarios": ("S-ALIGN-MATRIX", "S-ALIGN-CROSS"),
        "observation": "io_pipeOut_bits_align, io_pipeOut_bits_unalignHead, io_wakeup_valid, io_is128Req",
    },
    "G-128": {
        "coverage_group": "is128",
        "requirements": ("R-128",),
        "checkpoints": ("C-128",),
        "scenarios": ("S-128-IS128",),
        "observation": "io_is128Req combinationally, pipeOut selected source and io_pipeOut_valid",
    },
    "G-TLB": {
        "coverage_group": "tlb",
        "requirements": ("R-TLB-REQ", "R-TLB-FIELDS"),
        "checkpoints": ("C-TLB-REQ", "C-TLB-FIELDS"),
        "scenarios": ("S-TLB-REQ", "S-TLB-FIELDS"),
        "observation": "io_tlbReq_valid and io_tlbReq_bits_* only when valid=1",
    },
    "G-DCACHE": {
        "coverage_group": "dcache",
        "requirements": ("R-DCACHE-REQ", "R-DCACHE-FIELDS"),
        "checkpoints": ("C-DCACHE-REQ", "C-DCACHE-FIELDS"),
        "scenarios": ("S-DCACHE-REQ", "S-DCACHE-FIELDS"),
        "observation": "io_dcacheReq_valid and io_dcacheReq_bits_* only when valid=1",
    },
    "G-FWD": {
        "coverage_group": "fwd",
        "requirements": ("R-FWD-SQSB", "R-FWD-REPLAY"),
        "checkpoints": ("C-FWD-SQSB", "C-FWD-REPLAY"),
        "scenarios": ("S-FWD-SQSB", "S-FWD-REPLAY"),
        "observation": "io_sqSbForwardReq_*, io_uncacheForwardReq_*, io_mshrForwardReq_*, io_tldForwardReq_*, io_uncacheBypassReq_* only in valid phase",
    },
    "G-WAKEUP": {
        "coverage_group": "wakeup",
        "requirements": ("R-WAKEUP",),
        "checkpoints": ("C-WAKEUP",),
        "scenarios": ("S-WAKEUP",),
        "observation": "io_wakeup_valid and io_wakeup_bits_rfWen/fpWen/pdest only when valid=1",
    },
    "G-REG": {
        "coverage_group": "reg",
        "requirements": ("R-REG-PIPEOUT", "R-PERF", "R-LRQALLOC"),
        "checkpoints": ("C-REG-PIPEOUT", "C-PERF", "C-LRQALLOC"),
        "scenarios": ("S-REG-PIPEOUT", "S-REG-PIPEOUT-HOLD", "S-PERF", "S-LRQALLOC"),
        "observation": "io_pipeOut_valid and io_pipeOut_bits_* at valid=1, io_perf_0_value[5:0], io_perf_1_value[5:0], io_lrqAlloc_valid/bits",
    },
    "G-LEGAL": {
        "coverage_group": "legal",
        "requirements": ("R-CLK-RESET", "R-HANDSHAKE", "R-LEGAL-DOMAIN", "R-RESET-UNDEF"),
        "checkpoints": ("C-CLK-RESET", "C-HANDSHAKE", "C-LEGAL-DOMAIN", "C-RESET-UNDEF"),
        "scenarios": ("S-CLK-RESET", "S-HANDSHAKE", "S-LEGAL-DOMAIN", "S-RESET-UNDEF"),
        "observation": "four source ready outputs, valid&ready acceptance, reset effect on io_pipeOut_valid, combinational output valid phases",
    },
    "G-OBS": {
        "coverage_group": "obs",
        "requirements": ("R-OBS-PORT",),
        "checkpoints": ("C-OBS-PORT",),
        "scenarios": ("S-OBS-PORT", "S-OBS-PORT-DOMAIN", "S-DOWNSTREAM-RESP"),
        "observation": "exported valid-phase output groups and their field domains; open OBS-01..18 fields have no goaled bin",
    },
}


# ---------------------------------------------------------------------------
# Checkpoint -> coverage implementation / planned sampling entry (25 checkpoints)
# ---------------------------------------------------------------------------
# Every active checkpoint names the group, cover point(s) and the sampling
# method that the environment consume path will call after comparison.  The two
# open checkpoints (C-LEGAL-DOMAIN, C-RESET-UNDEF) stay recorded without goaled
# bins until an independent owner contract exists.
CHECKPOINT_COVERAGE = {
    "C-LANE-ENTR": {
        "group": "lane",
        "points": ("selected_source",),
        "sampling": "sample_lane",
        "status": "active",
    },
    "C-LANE-LDIN": {
        "group": "lane",
        "points": ("ldin_addr_class", "ldin_size", "ldin_opcode_class"),
        "sampling": "sample_lane",
        "status": "active",
    },
    "C-LANE-FIELDS": {
        "group": "lane",
        "points": ("selected_source", "lane_contention"),
        "sampling": "sample_lane",
        "status": "active",
    },
    "C-ORDER-SPLIT": {
        "group": "order",
        "points": ("replay_entrance_class", "ready_care_class"),
        "sampling": "sample_order",
        "status": "active",
    },
    "C-ORDER-YOUNG": {
        "group": "order",
        "points": ("ring_relation", "replay_outcome"),
        "sampling": "sample_order",
        "status": "active",
    },
    "C-ARB-PRIO": {
        "group": "arb",
        "points": ("request_vector", "priority_winner", "blocked_source"),
        "sampling": "sample_arb",
        "status": "active",
    },
    "C-ARB-READY": {
        "group": "arb",
        "points": ("arb_outcome",),
        "sampling": "sample_arb",
        "status": "active",
    },
    "C-ALIGN": {
        "group": "align",
        "points": ("align_result", "align_size", "align_offset_class", "no_align_check_kind"),
        "sampling": "sample_align",
        "status": "active",
    },
    "C-ALIGN-CROSS": {
        "group": "align",
        "points": ("cross_bank_class",),
        "sampling": "sample_align",
        "status": "active",
    },
    "C-128": {
        "group": "is128",
        "points": ("is128_value", "is128_branch", "is128_ready_phase"),
        "sampling": "sample_is128",
        "status": "active",
    },
    "C-TLB-REQ": {
        "group": "tlb",
        "points": ("tlb_valid_source", "tlb_vaddr_chain", "tlb_outcome", "tlb_cross_lane_class"),
        "sampling": "sample_tlb",
        "status": "active",
    },
    "C-TLB-FIELDS": {
        "group": "tlb",
        "points": ("tlb_hyper_class", "tlb_prefetch_class"),
        "sampling": "sample_tlb",
        "status": "active",
    },
    "C-DCACHE-REQ": {
        "group": "dcache",
        "points": ("dcache_outcome", "dcache_ready_phase"),
        "sampling": "sample_dcache",
        "status": "active",
    },
    "C-DCACHE-FIELDS": {
        "group": "dcache",
        "points": ("dcache_cmd_class", "dcache_instrtype_class", "dcache_lane_source"),
        "sampling": "sample_dcache",
        "status": "active",
    },
    "C-FWD-SQSB": {
        "group": "fwd",
        "points": ("sqsb_source", "sqsb_valid_class"),
        "sampling": "sample_fwd",
        "status": "active",
    },
    "C-FWD-REPLAY": {
        "group": "fwd",
        "points": (
            "uncache_forward_outcome",
            "dchannel_forward_outcome",
            "bypass_kind",
            "forward_gate_source",
        ),
        "sampling": "sample_fwd",
        "status": "active",
    },
    "C-WAKEUP": {
        "group": "wakeup",
        "points": ("wakeup_class", "wakeup_winner"),
        "sampling": "sample_wakeup",
        "status": "active",
    },
    "C-REG-PIPEOUT": {
        "group": "reg",
        "points": ("pipeout_event",),
        "sampling": "sample_reg",
        "status": "active",
    },
    "C-PERF": {
        "group": "reg",
        "points": ("perf0_level", "perf1_level"),
        "sampling": "sample_reg",
        "status": "active",
    },
    "C-LRQALLOC": {
        "group": "reg",
        "points": ("lrqalloc_class",),
        "sampling": "sample_reg",
        "status": "active",
    },
    "C-CLK-RESET": {
        "group": "legal",
        "points": ("reset_context",),
        "sampling": "sample_legal",
        "status": "active",
    },
    "C-HANDSHAKE": {
        "group": "legal",
        "points": ("accepted_lane", "handshake_state", "lane_valid_count"),
        "sampling": "sample_legal",
        "status": "active",
    },
    "C-LEGAL-DOMAIN": {
        "group": "legal",
        "points": (),
        "sampling": None,
        "status": "deferred-open",
        "reason": "S-LEGAL-DOMAIN gap: no owner-approved upstream legal-domain contract; no goaled bin until confirmed.",
    },
    "C-RESET-UNDEF": {
        "group": "legal",
        "points": (),
        "sampling": None,
        "status": "deferred-open",
        "reason": "S-RESET-UNDEF gap: data/perf register reset and invalid-cycle payload semantics unconfirmed; no goaled bin until confirmed.",
    },
    "C-OBS-PORT": {
        "group": "obs",
        "points": ("observed_output_group", "observation_mode"),
        "sampling": "sample_obs",
        "status": "active",
    },
}


# ---------------------------------------------------------------------------
# Coverage classification helpers (stimulus/outcome classes, not oracle checks)
# ---------------------------------------------------------------------------
PRIORITY_ORDER = ("unalignTail", "replayHi", "fastReplay", "replayLo", "ldin")


def request_vector_label(
    valid_unalign_tail: int | bool,
    valid_replay: int | bool,
    replay_entrance_bit1: int | bool,
    valid_fast_replay: int | bool,
    valid_ldin: int | bool,
) -> str:
    """Stable label for a legal request vector (replayHi/replayLo exclusive)."""
    parts = []
    if valid_unalign_tail:
        parts.append("U")
    if valid_replay:
        parts.append("RH" if replay_entrance_bit1 else "RL")
    if valid_fast_replay:
        parts.append("F")
    if valid_ldin:
        parts.append("L")
    return "none" if not parts else "_".join(parts)


def _build_request_vector_bins() -> dict[str, Any]:
    bins: dict[str, Any] = {}
    for unalign_tail in (0, 1):
        for replay in (0, 1):
            entrance_options = (0, 1) if replay else (0,)
            for replay_hi in entrance_options:
                for fast_replay in (0, 1):
                    for ldin in (0, 1):
                        label = request_vector_label(unalign_tail, replay, replay_hi, fast_replay, ldin)
                        bins[label] = Bin.values(label)
    return bins


REQUEST_VECTOR_BINS = _build_request_vector_bins()


def active_source_set(
    valid_unalign_tail: int | bool,
    valid_replay: int | bool,
    replay_entrance_bit1: int | bool,
    valid_fast_replay: int | bool,
    valid_ldin: int | bool,
) -> tuple[str, ...]:
    """Return active source identities in priority order."""
    active = []
    if valid_unalign_tail:
        active.append("unalignTail")
    if valid_replay:
        active.append("replayHi" if replay_entrance_bit1 else "replayLo")
    if valid_fast_replay:
        active.append("fastReplay")
    if valid_ldin:
        active.append("ldin")
    return tuple(active)


def priority_winner_label(active_sources: Iterable[str]) -> str:
    active = set(active_sources)
    for name in PRIORITY_ORDER:
        if name in active:
            return name
    return "none"


def blocked_source_class(active_sources: Iterable[str]) -> str:
    """Lowest-priority active source blocked by a higher-priority active source."""
    ordered = [name for name in PRIORITY_ORDER if name in set(active_sources)]
    if len(ordered) <= 1:
        return "none"
    return ordered[-1]


def ldin_addr_class(src0: int, imm: int) -> str:
    """Classify an ldin src_0/imm pair against the R-LANE-LDIN boundary classes."""
    low50 = src0 & ((1 << 50) - 1)
    sext = imm & 0xFFF
    if sext & 0x800:
        sext -= 0x1000
    total = low50 + sext
    if (src0 >> 50) != 0:
        return "src0_high_nonzero"
    if (imm >> 12) != 0:
        return "imm_high_nonzero"
    if imm & 0x800:
        return "imm_negative"
    if imm == 0:
        return "imm_zero"
    if total < 0 or total >= (1 << 50):
        return "low50_carry_out"
    return "plain"


def ldin_opcode_class(fu_op_type: int) -> str:
    fu = fu_op_type & 0xFFF
    if fu == 0:
        return "op_0"
    if fu == 1:
        return "op_1"
    if fu == 5:
        return "op_5"
    if fu & 1:
        return "prefetch_other"
    return "scalar_other"


def ring_relation_class(
    ldin_valid: int | bool,
    replay_flag: int | bool,
    replay_value: int,
    ldin_flag: int | bool,
    ldin_value: int,
) -> str:
    """Class of ringGreater(replay, ldin) = flag_a ^ flag_b ^ (value_a > value_b)."""
    if not ldin_valid:
        return "ldin_absent"
    r_flag = int(bool(replay_flag))
    l_flag = int(bool(ldin_flag))
    r_value = replay_value & 0x7F
    l_value = ldin_value & 0x7F
    greater = bool(r_flag ^ l_flag ^ (1 if r_value > l_value else 0))
    if r_flag == l_flag:
        if r_value == l_value:
            return "equal_same_flag"
        return "greater_same_flag" if greater else "less_same_flag"
    return "flag_diff_greater" if greater else "flag_diff_less"


def replay_outcome_class(
    entrance_bit1: int | bool,
    replay_ready: int | bool,
    ldin_valid: int | bool,
    ring_greater: int | bool,
) -> str:
    """Observed replay decision for a valid replay cycle."""
    if entrance_bit1:
        return "hi_accepted" if replay_ready else "blocked"
    if ldin_valid and ring_greater:
        return "young_dropped"
    return "lo_accepted" if replay_ready else "blocked"


def align_offset_class(vaddr: int) -> str:
    low = vaddr & 0xF
    if low == 0:
        return "offset_zero"
    lowest = low & -low
    return {
        1: "offset_bit0_lowest",
        2: "offset_bit1_lowest",
        4: "offset_bit2_lowest",
        8: "offset_bit3_lowest",
    }[lowest]


def no_align_check_kind(always_unalign: int | bool, instr_type_bit2: int | bool) -> str:
    if always_unalign:
        return "unalign_tail_force"
    if instr_type_bit2:
        return "prefetch_force"
    return "normal_check"


def cross_bank_class(no_align_check: int | bool, up_bound: int) -> str:
    if no_align_check:
        return "no_align_check"
    if up_bound >= 16:
        return "cross_16b"
    if up_bound == 15:
        return "boundary_15"
    return "within_bank"


def is128_branch_class(
    unalign_tail_valid: int | bool,
    any_selected_lane: int | bool,
    no_align_check: int | bool,
    up_bound: int,
    vaddr: int,
) -> str:
    if unalign_tail_valid:
        return "tail_force"
    if not any_selected_lane:
        return "idle"
    if no_align_check:
        return "blocked_no_align_check"
    if up_bound >= 16:
        return "blocked_cross_16b"
    if vaddr & 0x8:
        return "blocked_vaddr_bit3"
    if (up_bound >> 3) & 1:
        return "cross8_condition"
    return "blocked_up_bound_lt8"


def is128_ready_phase_class(unalign_tail_valid: int | bool, dcache_ready: int | bool) -> str:
    if unalign_tail_valid:
        return "tail_ready1" if dcache_ready else "tail_ready0"
    return "nontail_ready1" if dcache_ready else "nontail_ready0"


def tlb_valid_source_class(tlb_sources: Iterable[str]) -> str:
    names = set(tlb_sources)
    ordered = [name for name in ("unalignTail", "replayHi", "replayLo", "ldin") if name in names]
    if not ordered:
        return "none"
    if len(ordered) > 1:
        return "multi"
    return ordered[0]


def tlb_vaddr_chain_class(tlb_sources: Iterable[str]) -> str:
    names = set(tlb_sources)
    for name in ("unalignTail", "replayHi", "replayLo", "ldin"):
        if name in names:
            return name
    return "none"


def tlb_hyper_class(tlb_fu_op_type: int) -> str:
    fu = tlb_fu_op_type & 0x7F
    if not (fu & 0x40) or (fu & 0x01):
        return "none"
    if fu & 0x20:
        return "hlvx"
    return "hyperinst_only"


def tlb_prefetch_class(instr_type_bit2: int | bool, pft_type_bit1: int | bool, pft_coh: int | bool) -> str:
    if not instr_type_bit2:
        return "no_prefetch"
    if pft_type_bit1:
        return "prefetch_pft1_no_hwp"
    return "hwp_write_cmd3" if pft_coh else "hwp_read_cmd2"


def tlb_cross_lane_class(
    tlb_sources: Iterable[str],
    fast_replay_valid: int | bool,
    ldin_valid: int | bool,
) -> str:
    names = set(tlb_sources)
    if fast_replay_valid and ldin_valid:
        return "fastreplay_plus_ldin"
    if len(names) > 1:
        return "multi_tlb_source"
    if names:
        return "single_source"
    return "none"


def dcache_outcome_class(
    arb_out_valid: int | bool,
    instr_type_bit2: int | bool,
    pft_type_bit0: int | bool,
    uncache_replay: int | bool,
) -> str:
    if not arb_out_valid:
        return "no_arb_valid"
    if instr_type_bit2 and pft_type_bit0:
        return "suppressed_prefetch_i"
    if uncache_replay:
        return "suppressed_uncache_replay"
    return "issued"


def dcache_cmd_class(instr_type_bit2: int | bool, pft_coh: int | bool) -> str:
    if not instr_type_bit2:
        return "cmd_0"
    return "cmd_3" if pft_coh else "cmd_2"


def dcache_instrtype_class(instr_type_bit2: int | bool) -> str:
    return "instrtype_3" if instr_type_bit2 else "instrtype_0"


def pipeout_event_class(reset_active: int | bool, arb_valid: int | bool, dcache_ready: int | bool) -> str:
    if reset_active:
        return "reset_clear"
    if arb_valid and dcache_ready:
        return "accepted_update"
    if arb_valid and not dcache_ready:
        return "backpressure_hold"
    return "idle_deassert"


def lrqalloc_class(
    ldin_valid: int | bool,
    ldin_fuop_bit0: int | bool,
    higher_valid: int | bool,
    dcache_ready: int | bool,
) -> str:
    if not ldin_valid:
        return "no_ldin"
    if higher_valid:
        return "blocked_by_higher"
    if not dcache_ready:
        return "ready0_blocked"
    return "prefetch_no_alloc" if ldin_fuop_bit0 else "scalar_alloc"


def handshake_state_class(any_valid: int | bool, dcache_ready: int | bool) -> str:
    if any_valid:
        return "ready1_active" if dcache_ready else "dcache_ready0_backpressure"
    return "ready1_idle" if dcache_ready else "ready0_idle"


def reset_context_class(reset_active: int | bool, any_valid: int | bool, dcache_ready: int | bool) -> str:
    if not reset_active:
        return "no_reset"
    if not any_valid:
        return "idle_reset"
    if dcache_ready:
        return "valid_reset"
    return "backpressure_reset"


def wakeup_class(
    wakeup_valid: int | bool,
    need_any: int | bool,
    cross_bank: int | bool,
    nonscalar_accepted: int | bool,
) -> str:
    if wakeup_valid:
        return "valid_normal"
    if need_any and cross_bank:
        return "crossbank_suppressed"
    if nonscalar_accepted:
        return "nonscalar_no_need"
    return "idle"


def forward_gate_class(
    replay_valid: int | bool,
    entrance_bit1: int | bool,
    replay_field: int | bool,
    replay_hi_ready: int | bool,
    ldin_valid: int | bool,
    ldin_field: int | bool,
) -> str:
    if replay_valid and entrance_bit1 and replay_field:
        return "replayHi_accepted_field" if replay_hi_ready else "replayHi_blocked_field"
    if replay_valid and not entrance_bit1 and replay_field:
        return "replayLo_field_set"
    if ldin_valid and ldin_field:
        return "ldin_field_set"
    return "no_field_set"


# ---------------------------------------------------------------------------
# Formal behavior-family cover group definitions (12 groups, goal 100%)
# ---------------------------------------------------------------------------
LANE_COVERAGE = CoverGroupDef(
    "lane",
    (
        CoverPointDef(
            "selected_source",
            {name: Bin.values(name) for name in PRIORITY_ORDER},
            description="C-LANE-ENTR / C-LANE-FIELDS: selected source identity observed on io_pipeOut_bits_entrance when io_pipeOut_valid=1.",
        ),
        CoverPointDef(
            "ldin_addr_class",
            {
                "src0_high_nonzero": Bin.values("src0_high_nonzero"),
                "low50_carry_out": Bin.values("low50_carry_out"),
                "imm_high_nonzero": Bin.values("imm_high_nonzero"),
                "imm_negative": Bin.values("imm_negative"),
                "imm_zero": Bin.values("imm_zero"),
                "plain": Bin.values("plain"),
            },
            description="C-LANE-LDIN: ldin src_0/imm boundary class for vaddr/fullva independent truncation; sampled only when selected_source=ldin.",
        ),
        CoverPointDef(
            "ldin_size",
            {f"size_{s}": Bin.values(s) for s in range(8)},
            description="C-LANE-LDIN: ldin size=fuOpType[3:1] observed on io_pipeOut_bits_size; sampled only when selected_source=ldin.",
        ),
        CoverPointDef(
            "ldin_opcode_class",
            {
                "op_0": Bin.values("op_0"),
                "op_1": Bin.values("op_1"),
                "op_5": Bin.values("op_5"),
                "scalar_other": Bin.values("scalar_other"),
                "prefetch_other": Bin.values("prefetch_other"),
            },
            description="C-LANE-LDIN: ldin fuOpType opcode class (instrType/pftType/pftCoh/noQuery/mask); sampled only when selected_source=ldin.",
        ),
        CoverPointDef(
            "lane_contention",
            {"single_lane": Bin.values("single_lane"), "multi_lane": Bin.values("multi_lane")},
            description="C-LANE-FIELDS: single accepted lane vs same-cycle multi-lane arbitration selected source.",
        ),
    ),
    description=(
        "G-LANE behavior family; requirements R-LANE-ENTR, R-LANE-LDIN, R-LANE-FIELDS; "
        "checkpoints C-LANE-ENTR, C-LANE-LDIN, C-LANE-FIELDS; "
        "scenarios S-LANE-ENTR, S-LANE-LDIN-ADDR, S-LANE-LDIN-OP, S-LANE-FIELDS; "
        "observation object: io_pipeOut_bits_* sampled only when io_pipeOut_valid=1."
    ),
)

ORDER_COVERAGE = CoverGroupDef(
    "order",
    (
        CoverPointDef(
            "replay_entrance_class",
            {"hi": Bin.values("hi"), "lo": Bin.values("lo")},
            description="C-ORDER-SPLIT: replay entrance[1] class (hi/lo) for a valid replay.",
        ),
        CoverPointDef(
            "ring_relation",
            {
                "ldin_absent": Bin.values("ldin_absent"),
                "equal_same_flag": Bin.values("equal_same_flag"),
                "greater_same_flag": Bin.values("greater_same_flag"),
                "less_same_flag": Bin.values("less_same_flag"),
                "flag_diff_greater": Bin.values("flag_diff_greater"),
                "flag_diff_less": Bin.values("flag_diff_less"),
            },
            description="C-ORDER-YOUNG: replay.lqIdx vs ldin.lqIdx ring relation (flag^flag^value>value) for valid replay.",
        ),
        CoverPointDef(
            "replay_outcome",
            {
                "hi_accepted": Bin.values("hi_accepted"),
                "lo_accepted": Bin.values("lo_accepted"),
                "young_dropped": Bin.values("young_dropped"),
                "blocked": Bin.values("blocked"),
            },
            description="C-ORDER-SPLIT / C-ORDER-YOUNG: observed replay decision (accepted hi/lo, dropped as younger replay, blocked).",
        ),
        CoverPointDef(
            "ready_care_class",
            {
                "valid_ready_high": Bin.values("valid_ready_high"),
                "valid_ready_low": Bin.values("valid_ready_low"),
            },
            description="C-ORDER-SPLIT: io_replay_ready classified only for io_replay_valid=1; invalid-cycle ready is don't-care and not sampled.",
        ),
    ),
    description=(
        "G-ORDER behavior family; requirements R-ORDER-SPLIT, R-ORDER-YOUNG; "
        "checkpoints C-ORDER-SPLIT, C-ORDER-YOUNG; scenarios S-ORDER-SPLIT, S-ORDER-YOUNG; "
        "observation object: io_replay_ready with io_replay_valid=1, pipeOut source entrance/io_pipeOut_valid, lqIdx inputs."
    ),
)

ARB_COVERAGE = CoverGroupDef(
    "arb",
    (
        CoverPointDef(
            "request_vector",
            REQUEST_VECTOR_BINS,
            description="C-ARB-PRIO: legal request vector from io_unalignTail_valid, io_replay_valid (+entrance[1] hi/lo), io_fastReplay_valid, io_ldin_valid (24 legal vectors).",
        ),
        CoverPointDef(
            "priority_winner",
            {name: Bin.values(name) for name in ("none", *PRIORITY_ORDER)},
            description="C-ARB-PRIO: fixed priority winner unalignTail>replayHi>fastReplay>replayLo>ldin.",
        ),
        CoverPointDef(
            "arb_outcome",
            {
                "idle": Bin.values("idle"),
                "accepted_winner": Bin.values("accepted_winner"),
                "backpressure_no_accept": Bin.values("backpressure_no_accept"),
            },
            description="C-ARB-READY: idle vs accepted winner vs io_dcacheReq_ready=0 backpressure.",
        ),
        CoverPointDef(
            "blocked_source",
            {name: Bin.values(name) for name in ("none", *PRIORITY_ORDER[1:])},
            description="C-ARB-PRIO: lowest-priority active source blocked by a higher-priority active source.",
        ),
    ),
    description=(
        "G-ARB behavior family; requirements R-ARB-PRIO, R-ARB-READY; "
        "checkpoints C-ARB-PRIO, C-ARB-READY; scenarios S-ARB-PRIO, S-ARB-READY; "
        "observation object: four source ready outputs, io_pipeOut_bits_entrance, io_pipeOut_valid, io_dcacheReq_ready."
    ),
)

ALIGN_COVERAGE = CoverGroupDef(
    "align",
    (
        CoverPointDef(
            "align_result",
            {"aligned": Bin.values("aligned"), "unaligned": Bin.values("unaligned")},
            description="C-ALIGN: io_pipeOut_bits_align for an accepted transaction.",
        ),
        CoverPointDef(
            "align_size",
            {f"size_{s}": Bin.values(s) for s in range(8)},
            description="C-ALIGN: accepted transaction size observed on io_pipeOut_bits_size.",
        ),
        CoverPointDef(
            "align_offset_class",
            {
                "offset_zero": Bin.values("offset_zero"),
                "offset_bit0_lowest": Bin.values("offset_bit0_lowest"),
                "offset_bit1_lowest": Bin.values("offset_bit1_lowest"),
                "offset_bit2_lowest": Bin.values("offset_bit2_lowest"),
                "offset_bit3_lowest": Bin.values("offset_bit3_lowest"),
            },
            description="C-ALIGN: vaddr[3:0] boundary class (lowest set bit) for the align check.",
        ),
        CoverPointDef(
            "no_align_check_kind",
            {
                "normal_check": Bin.values("normal_check"),
                "unalign_tail_force": Bin.values("unalign_tail_force"),
                "prefetch_force": Bin.values("prefetch_force"),
            },
            description="C-ALIGN: normal align check vs alwaysUnalign tail force vs instrType[2] prefetch noAlignCheck.",
        ),
        CoverPointDef(
            "cross_bank_class",
            {
                "within_bank": Bin.values("within_bank"),
                "boundary_15": Bin.values("boundary_15"),
                "cross_16b": Bin.values("cross_16b"),
                "no_align_check": Bin.values("no_align_check"),
            },
            description="C-ALIGN-CROSS: upBound boundary classes (upBound=15 vs >=16 vs noAlignCheck suppression).",
        ),
    ),
    description=(
        "G-ALIGN behavior family; requirements R-ALIGN, R-ALIGN-CROSS; "
        "checkpoints C-ALIGN, C-ALIGN-CROSS; scenarios S-ALIGN-MATRIX, S-ALIGN-CROSS; "
        "observation object: io_pipeOut_bits_align, io_pipeOut_bits_unalignHead, io_wakeup_valid, io_is128Req."
    ),
)

IS128_COVERAGE = CoverGroupDef(
    "is128",
    (
        CoverPointDef(
            "is128_value",
            {"is128_0": Bin.values("is128_0"), "is128_1": Bin.values("is128_1")},
            description="C-128: io_is128Req combinationally sampled (not gated by io_dcacheReq_ready).",
        ),
        CoverPointDef(
            "is128_branch",
            {
                "tail_force": Bin.values("tail_force"),
                "idle": Bin.values("idle"),
                "blocked_no_align_check": Bin.values("blocked_no_align_check"),
                "blocked_cross_16b": Bin.values("blocked_cross_16b"),
                "blocked_vaddr_bit3": Bin.values("blocked_vaddr_bit3"),
                "cross8_condition": Bin.values("cross8_condition"),
                "blocked_up_bound_lt8": Bin.values("blocked_up_bound_lt8"),
            },
            description="C-128: independent branch class of io_is128Req (tail branch vs cross-8B vs each blocking term vs idle).",
        ),
        CoverPointDef(
            "is128_ready_phase",
            {
                "tail_ready0": Bin.values("tail_ready0"),
                "tail_ready1": Bin.values("tail_ready1"),
                "nontail_ready0": Bin.values("nontail_ready0"),
                "nontail_ready1": Bin.values("nontail_ready1"),
            },
            description="C-128: io_is128Req sampled in ready=0/1 phases, including unalignTail during backpressure.",
        ),
    ),
    description=(
        "G-128 behavior family; requirement R-128; checkpoint C-128; scenario S-128-IS128; "
        "observation object: io_is128Req combinationally and pipeOut source/io_pipeOut_valid."
    ),
)

TLB_COVERAGE = CoverGroupDef(
    "tlb",
    (
        CoverPointDef(
            "tlb_valid_source",
            {
                "none": Bin.values("none"),
                "unalignTail": Bin.values("unalignTail"),
                "replayHi": Bin.values("replayHi"),
                "replayLo": Bin.values("replayLo"),
                "ldin": Bin.values("ldin"),
                "multi": Bin.values("multi"),
            },
            description="C-TLB-REQ: valid TLB source set (fastReplay excluded from valid sources).",
        ),
        CoverPointDef(
            "tlb_vaddr_chain",
            {
                "none": Bin.values("none"),
                "unalignTail": Bin.values("unalignTail"),
                "replayHi": Bin.values("replayHi"),
                "replayLo": Bin.values("replayLo"),
                "ldin": Bin.values("ldin"),
            },
            description="C-TLB-REQ: selected vaddr chain source unalignTail>replayHi>replayLo>ldin.",
        ),
        CoverPointDef(
            "tlb_outcome",
            {
                "tlb_valid": Bin.values("tlb_valid"),
                "backpressure_suppressed": Bin.values("backpressure_suppressed"),
                "fastreplay_only_no_tlb": Bin.values("fastreplay_only_no_tlb"),
                "idle_or_masked": Bin.values("idle_or_masked"),
            },
            description="C-TLB-REQ: io_tlbReq_valid outcome (valid, ready=0 suppressed, fastReplay-only, idle).",
        ),
        CoverPointDef(
            "tlb_hyper_class",
            {
                "none": Bin.values("none"),
                "hyperinst_only": Bin.values("hyperinst_only"),
                "hlvx": Bin.values("hlvx"),
            },
            description="C-TLB-FIELDS: hyperinst/hlvx class from tlbFuOpType[6]/[5]/[0]; sampled only when tlb_outcome=tlb_valid.",
        ),
        CoverPointDef(
            "tlb_prefetch_class",
            {
                "no_prefetch": Bin.values("no_prefetch"),
                "prefetch_pft1_no_hwp": Bin.values("prefetch_pft1_no_hwp"),
                "hwp_read_cmd2": Bin.values("hwp_read_cmd2"),
                "hwp_write_cmd3": Bin.values("hwp_write_cmd3"),
            },
            description="C-TLB-FIELDS: instrType[2] x pftType[1] x pftCoh class for cmd/isWritePrefetch/fromHwPrefetch; sampled only when tlb_outcome=tlb_valid.",
        ),
        CoverPointDef(
            "tlb_cross_lane_class",
            {
                "none": Bin.values("none"),
                "single_source": Bin.values("single_source"),
                "multi_tlb_source": Bin.values("multi_tlb_source"),
                "fastreplay_plus_ldin": Bin.values("fastreplay_plus_ldin"),
            },
            description="C-TLB-REQ / C-TLB-FIELDS: cross-lane class, explicitly including fastReplay+ldin same-cycle combination.",
        ),
    ),
    description=(
        "G-TLB behavior family; requirements R-TLB-REQ, R-TLB-FIELDS; "
        "checkpoints C-TLB-REQ, C-TLB-FIELDS; scenarios S-TLB-REQ, S-TLB-FIELDS; "
        "observation object: io_tlbReq_valid and io_tlbReq_bits_* only when valid=1."
    ),
)

DCACHE_COVERAGE = CoverGroupDef(
    "dcache",
    (
        CoverPointDef(
            "dcache_outcome",
            {
                "no_arb_valid": Bin.values("no_arb_valid"),
                "issued": Bin.values("issued"),
                "suppressed_prefetch_i": Bin.values("suppressed_prefetch_i"),
                "suppressed_uncache_replay": Bin.values("suppressed_uncache_replay"),
            },
            description="C-DCACHE-REQ: io_dcacheReq_valid outcome (idle, issued, prefetch_i suppression, uncacheReplay suppression).",
        ),
        CoverPointDef(
            "dcache_cmd_class",
            {
                "cmd_0": Bin.values("cmd_0"),
                "cmd_2": Bin.values("cmd_2"),
                "cmd_3": Bin.values("cmd_3"),
            },
            description="C-DCACHE-FIELDS: cmd class from instrType[2] and isWritePrefetch; sampled only when dcache_outcome=issued.",
        ),
        CoverPointDef(
            "dcache_instrtype_class",
            {
                "instrtype_0": Bin.values("instrtype_0"),
                "instrtype_3": Bin.values("instrtype_3"),
            },
            description="C-DCACHE-FIELDS: io_dcacheReq_bits_instrtype class (0 or 3); sampled only when dcache_outcome=issued.",
        ),
        CoverPointDef(
            "dcache_lane_source",
            {name: Bin.values(name) for name in PRIORITY_ORDER},
            description="C-DCACHE-FIELDS: source lane of the issued DCache fields; sampled only when dcache_outcome=issued.",
        ),
        CoverPointDef(
            "dcache_ready_phase",
            {
                "ready1_issued": Bin.values("ready1_issued"),
                "ready0_held": Bin.values("ready0_held"),
                "not_issued": Bin.values("not_issued"),
            },
            description="C-DCACHE-REQ: io_dcacheReq_valid sampled in ready=0/1 phases (valid not gated by ready).",
        ),
    ),
    description=(
        "G-DCACHE behavior family; requirements R-DCACHE-REQ, R-DCACHE-FIELDS; "
        "checkpoints C-DCACHE-REQ, C-DCACHE-FIELDS; scenarios S-DCACHE-REQ, S-DCACHE-FIELDS; "
        "observation object: io_dcacheReq_valid and io_dcacheReq_bits_* only when valid=1."
    ),
)

FWD_COVERAGE = CoverGroupDef(
    "fwd",
    (
        CoverPointDef(
            "sqsb_source",
            {name: Bin.values(name) for name in ("none", *PRIORITY_ORDER)},
            description="C-FWD-SQSB: io_sqSbForwardReq_valid source lane (valid follows arb.out_valid).",
        ),
        CoverPointDef(
            "sqsb_valid_class",
            {"sqsb_valid_0": Bin.values("sqsb_valid_0"), "sqsb_valid_1": Bin.values("sqsb_valid_1")},
            description="C-FWD-SQSB: io_sqSbForwardReq_valid value class.",
        ),
        CoverPointDef(
            "uncache_forward_outcome",
            {
                "fired": Bin.values("fired"),
                "blocked_ready0": Bin.values("blocked_ready0"),
                "not_requested": Bin.values("not_requested"),
            },
            description="C-FWD-REPLAY: io_uncacheForwardReq_valid gate outcome from replayHi acceptance and uncacheReplay.",
        ),
        CoverPointDef(
            "dchannel_forward_outcome",
            {
                "fired": Bin.values("fired"),
                "blocked_ready0": Bin.values("blocked_ready0"),
                "not_requested": Bin.values("not_requested"),
            },
            description="C-FWD-REPLAY: mshr/tld forward valid gate outcome from replayHi acceptance and forwardDChannel.",
        ),
        CoverPointDef(
            "bypass_kind",
            {
                "none": Bin.values("none"),
                "nc": Bin.values("nc"),
                "mmio": Bin.values("mmio"),
            },
            description="C-FWD-REPLAY: io_uncacheBypassReq valid/isNCReplay/isMMIOReplay class; bits compared only when valid=1.",
        ),
        CoverPointDef(
            "forward_gate_source",
            {
                "no_field_set": Bin.values("no_field_set"),
                "replayHi_accepted_field": Bin.values("replayHi_accepted_field"),
                "replayHi_blocked_field": Bin.values("replayHi_blocked_field"),
                "replayLo_field_set": Bin.values("replayLo_field_set"),
                "ldin_field_set": Bin.values("ldin_field_set"),
            },
            description="C-FWD-REPLAY: replayHi vs replayLo/ldin gate class; only accepted replayHi may fire uncache/mshr/tld forward.",
        ),
    ),
    description=(
        "G-FWD behavior family; requirements R-FWD-SQSB, R-FWD-REPLAY; "
        "checkpoints C-FWD-SQSB, C-FWD-REPLAY; scenarios S-FWD-SQSB, S-FWD-REPLAY; "
        "observation object: io_sqSbForwardReq_*, io_uncacheForwardReq_*, io_mshrForwardReq_*, io_tldForwardReq_*, io_uncacheBypassReq_* only in valid phase."
    ),
)

WAKEUP_COVERAGE = CoverGroupDef(
    "wakeup",
    (
        CoverPointDef(
            "wakeup_class",
            {
                "idle": Bin.values("idle"),
                "valid_normal": Bin.values("valid_normal"),
                "crossbank_suppressed": Bin.values("crossbank_suppressed"),
                "nonscalar_no_need": Bin.values("nonscalar_no_need"),
            },
            description="C-WAKEUP: io_wakeup_valid class (valid, crossBank suppression, nonscalar no-need, idle).",
        ),
        CoverPointDef(
            "wakeup_winner",
            {
                "none": Bin.values("none"),
                "need0": Bin.values("need0"),
                "need1": Bin.values("need1"),
                "need2": Bin.values("need2"),
                "need3": Bin.values("need3"),
                "needScalar": Bin.values("needScalar"),
            },
            description="C-WAKEUP: need selection priority need0>need1>need2>need3>needScalar observed on io_wakeup_valid=1.",
        ),
    ),
    description=(
        "G-WAKEUP behavior family; requirement R-WAKEUP; checkpoint C-WAKEUP; scenario S-WAKEUP; "
        "observation object: io_wakeup_valid and io_wakeup_bits_rfWen/fpWen/pdest only when valid=1."
    ),
)

REG_COVERAGE = CoverGroupDef(
    "reg",
    (
        CoverPointDef(
            "pipeout_event",
            {
                "accepted_update": Bin.values("accepted_update"),
                "idle_deassert": Bin.values("idle_deassert"),
                "backpressure_hold": Bin.values("backpressure_hold"),
                "reset_clear": Bin.values("reset_clear"),
            },
            description="C-REG-PIPEOUT: single-depth pipeOut update/hold/reset event class from pipeIn_valid and async reset.",
        ),
        CoverPointDef(
            "perf0_level",
            {"level_0": Bin.values("level_0"), "level_1": Bin.values("level_1")},
            description="C-PERF: io_perf_0_value[0] pulse level in the post-reset comparison window (two-cycle delayed pipeIn_valid event).",
        ),
        CoverPointDef(
            "perf1_level",
            {"level_0": Bin.values("level_0"), "level_1": Bin.values("level_1")},
            description="C-PERF: io_perf_1_value[0] pulse level in the post-reset comparison window (two-cycle delayed backpressure event).",
        ),
        CoverPointDef(
            "lrqalloc_class",
            {
                "scalar_alloc": Bin.values("scalar_alloc"),
                "prefetch_no_alloc": Bin.values("prefetch_no_alloc"),
                "blocked_by_higher": Bin.values("blocked_by_higher"),
                "ready0_blocked": Bin.values("ready0_blocked"),
                "no_ldin": Bin.values("no_ldin"),
            },
            description="C-LRQALLOC: io_lrqAlloc_valid class from in5_ready&ldin_valid and ldin.fuOpType[0].",
        ),
    ),
    description=(
        "G-REG behavior family; requirements R-REG-PIPEOUT, R-PERF, R-LRQALLOC; "
        "checkpoints C-REG-PIPEOUT, C-PERF, C-LRQALLOC; scenarios S-REG-PIPEOUT, S-PERF, S-LRQALLOC "
        "(S-REG-PIPEOUT-HOLD remains deferred/gap with no goaled bin); "
        "observation object: io_pipeOut_valid/io_pipeOut_bits_* at valid=1, io_perf_0/1_value[5:0], io_lrqAlloc_valid/bits."
    ),
)

LEGAL_COVERAGE = CoverGroupDef(
    "legal",
    (
        CoverPointDef(
            "accepted_lane",
            {
                "none": Bin.values("none"),
                "unalignTail": Bin.values("unalignTail"),
                "replay": Bin.values("replay"),
                "fastReplay": Bin.values("fastReplay"),
                "ldin": Bin.values("ldin"),
            },
            description="C-HANDSHAKE: valid&ready acceptance accounting per source (only real handshake counts as acceptance).",
        ),
        CoverPointDef(
            "handshake_state",
            {
                "ready1_idle": Bin.values("ready1_idle"),
                "ready1_active": Bin.values("ready1_active"),
                "ready0_idle": Bin.values("ready0_idle"),
                "dcache_ready0_backpressure": Bin.values("dcache_ready0_backpressure"),
            },
            description="C-HANDSHAKE: io_dcacheReq_ready backpressure vs active/idle handshake state.",
        ),
        CoverPointDef(
            "reset_context",
            {
                "no_reset": Bin.values("no_reset"),
                "idle_reset": Bin.values("idle_reset"),
                "valid_reset": Bin.values("valid_reset"),
                "backpressure_reset": Bin.values("backpressure_reset"),
            },
            description="C-CLK-RESET: async reset context (idle/valid/backpressure) and normal cycles; only async pipeOutValid clear is compared.",
        ),
        CoverPointDef(
            "lane_valid_count",
            {
                "zero": Bin.values("zero"),
                "single": Bin.values("single"),
                "multi": Bin.values("multi"),
            },
            description="C-HANDSHAKE: number of valid input lanes per cycle (zero/single/multi).",
        ),
    ),
    description=(
        "G-LEGAL behavior family; requirements R-CLK-RESET, R-HANDSHAKE, R-LEGAL-DOMAIN, R-RESET-UNDEF; "
        "checkpoints C-CLK-RESET, C-HANDSHAKE, C-LEGAL-DOMAIN, C-RESET-UNDEF; "
        "scenarios S-CLK-RESET, S-HANDSHAKE, S-LEGAL-DOMAIN, S-RESET-UNDEF; "
        "observation object: four source ready outputs, valid&ready acceptance, reset effect on io_pipeOut_valid. "
        "Open checkpoints C-LEGAL-DOMAIN and C-RESET-UNDEF are recorded for traceability and carry no goaled bin until an independent contract exists."
    ),
)

OBS_COVERAGE = CoverGroupDef(
    "obs",
    (
        CoverPointDef(
            "observed_output_group",
            {
                "pipeout": Bin.values("pipeout"),
                "tlb": Bin.values("tlb"),
                "dcache": Bin.values("dcache"),
                "sqsb": Bin.values("sqsb"),
                "uncache_mshr_tld_forward": Bin.values("uncache_mshr_tld_forward"),
                "bypass": Bin.values("bypass"),
                "wakeup": Bin.values("wakeup"),
                "lrqalloc": Bin.values("lrqalloc"),
                "is128": Bin.values("is128"),
            },
            description="C-OBS-PORT: exported observation groups actually compared in their valid phase.",
        ),
        CoverPointDef(
            "observation_mode",
            {
                "pipeout_valid_gated": Bin.values("pipeout_valid_gated"),
                "comb_valid_gated": Bin.values("comb_valid_gated"),
                "comb_ready_independent": Bin.values("comb_ready_independent"),
            },
            description="C-OBS-PORT: valid-phase gating mode of the observed output group (valid-gated pipeOut, valid-gated combinational, ready-independent is128Req).",
        ),
    ),
    description=(
        "G-OBS behavior family; requirement R-OBS-PORT; checkpoint C-OBS-PORT; "
        "scenarios S-OBS-PORT, S-OBS-PORT-DOMAIN, S-DOWNSTREAM-RESP; "
        "observation object: exported valid-phase output groups and field domains. "
        "Unexported/truncated OBS-01..18 fields stay open and have no goaled bin."
    ),
)

FORMAL_GROUP_DEFS: dict[str, CoverGroupDef] = {
    "lane": LANE_COVERAGE,
    "order": ORDER_COVERAGE,
    "arb": ARB_COVERAGE,
    "align": ALIGN_COVERAGE,
    "is128": IS128_COVERAGE,
    "tlb": TLB_COVERAGE,
    "dcache": DCACHE_COVERAGE,
    "fwd": FWD_COVERAGE,
    "wakeup": WAKEUP_COVERAGE,
    "reg": REG_COVERAGE,
    "legal": LEGAL_COVERAGE,
    "obs": OBS_COVERAGE,
}

# Auxiliary self-check group: capture=False keeps selftest sampling local.
AUX_SELFTEST_DEF = CoverGroupDef(
    "selftest.auxiliary",
    (
        CoverPointDef(
            "probe",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="Auxiliary local sampling probe; capture=False; not DUT functional coverage.",
        ),
        CoverPointDef(
            "stage",
            {"seen": Bin.values("seen"), "done": Bin.values("done")},
            description="Auxiliary local stage marker; capture=False; not DUT functional coverage.",
        ),
    ),
    description="Auxiliary self-check coverage group (capture=False) used only for local sampling and report() assertions; it is never part of the formal functional coverage JSON.",
)


def instantiate_formal_groups(
    *,
    capture: bool = True,
    instance_prefix: str = "LoadUnitS0",
) -> dict[str, Any]:
    """Instantiate the 12 formal groups (capture=True for production sampling)."""
    return {
        name: definition.instantiate(f"{instance_prefix}.{name}", capture=capture)
        for name, definition in FORMAL_GROUP_DEFS.items()
    }


def auxiliary_selftest_group(instance: str = "LoadUnitS0.selftest.auxiliary") -> Any:
    """Instantiate the capture=False auxiliary self-check group."""
    return AUX_SELFTEST_DEF.instantiate(instance, capture=False)


class LoadUnitS0Coverage:
    """Single-consume-path sampling facade for the formal LoadUnitS0 groups.

    Create one recorder per test (or per environment) and call the sample_*
    methods only after the monitor snapshot for that cycle/transaction has been
    compared by the checker.  Every point field is always present in the
    payload; fields not applicable to the current event use a sentinel
    ("n/a" or -1) that matches no bin.
    """

    def __init__(self, *, capture: bool = True, instance_prefix: str = "LoadUnitS0"):
        self.groups = instantiate_formal_groups(capture=capture, instance_prefix=instance_prefix)

    def sample_group(self, group: str, payload: Mapping[str, Any]) -> Any:
        if group not in self.groups:
            raise KeyError(f"unknown formal coverage group: {group!r}")
        return self.groups[group].sample(dict(payload))

    def report(self) -> dict[str, Any]:
        return {name: group.report() for name, group in self.groups.items()}

    def sample_lane(
        self,
        *,
        selected_source: str,
        ldin_addr_class: str = "n/a",
        ldin_size: int = -1,
        ldin_opcode_class: str = "n/a",
        lane_contention: str = "single_lane",
    ) -> Any:
        return self.sample_group(
            "lane",
            {
                "selected_source": selected_source,
                "ldin_addr_class": ldin_addr_class,
                "ldin_size": ldin_size,
                "ldin_opcode_class": ldin_opcode_class,
                "lane_contention": lane_contention,
            },
        )

    def sample_order(
        self,
        *,
        replay_entrance_class: str = "n/a",
        ring_relation: str = "n/a",
        replay_outcome: str = "n/a",
        ready_care_class: str = "n/a",
    ) -> Any:
        return self.sample_group(
            "order",
            {
                "replay_entrance_class": replay_entrance_class,
                "ring_relation": ring_relation,
                "replay_outcome": replay_outcome,
                "ready_care_class": ready_care_class,
            },
        )

    def sample_arb(
        self,
        *,
        request_vector: str,
        priority_winner: str,
        arb_outcome: str,
        blocked_source: str,
    ) -> Any:
        return self.sample_group(
            "arb",
            {
                "request_vector": request_vector,
                "priority_winner": priority_winner,
                "arb_outcome": arb_outcome,
                "blocked_source": blocked_source,
            },
        )

    def sample_align(
        self,
        *,
        align_result: str,
        align_size: int,
        align_offset_class: str,
        no_align_check_kind: str,
        cross_bank_class: str,
    ) -> Any:
        return self.sample_group(
            "align",
            {
                "align_result": align_result,
                "align_size": align_size,
                "align_offset_class": align_offset_class,
                "no_align_check_kind": no_align_check_kind,
                "cross_bank_class": cross_bank_class,
            },
        )

    def sample_is128(
        self,
        *,
        is128_value: str,
        is128_branch: str,
        is128_ready_phase: str,
    ) -> Any:
        return self.sample_group(
            "is128",
            {
                "is128_value": is128_value,
                "is128_branch": is128_branch,
                "is128_ready_phase": is128_ready_phase,
            },
        )

    def sample_tlb(
        self,
        *,
        tlb_valid_source: str,
        tlb_vaddr_chain: str,
        tlb_outcome: str,
        tlb_hyper_class: str = "n/a",
        tlb_prefetch_class: str = "n/a",
        tlb_cross_lane_class: str = "none",
    ) -> Any:
        return self.sample_group(
            "tlb",
            {
                "tlb_valid_source": tlb_valid_source,
                "tlb_vaddr_chain": tlb_vaddr_chain,
                "tlb_outcome": tlb_outcome,
                "tlb_hyper_class": tlb_hyper_class,
                "tlb_prefetch_class": tlb_prefetch_class,
                "tlb_cross_lane_class": tlb_cross_lane_class,
            },
        )

    def sample_dcache(
        self,
        *,
        dcache_outcome: str,
        dcache_cmd_class: str = "n/a",
        dcache_instrtype_class: str = "n/a",
        dcache_lane_source: str = "n/a",
        dcache_ready_phase: str = "not_issued",
    ) -> Any:
        return self.sample_group(
            "dcache",
            {
                "dcache_outcome": dcache_outcome,
                "dcache_cmd_class": dcache_cmd_class,
                "dcache_instrtype_class": dcache_instrtype_class,
                "dcache_lane_source": dcache_lane_source,
                "dcache_ready_phase": dcache_ready_phase,
            },
        )

    def sample_fwd(
        self,
        *,
        sqsb_source: str = "none",
        sqsb_valid_class: str = "sqsb_valid_0",
        uncache_forward_outcome: str = "not_requested",
        dchannel_forward_outcome: str = "not_requested",
        bypass_kind: str = "none",
        forward_gate_source: str = "no_field_set",
    ) -> Any:
        return self.sample_group(
            "fwd",
            {
                "sqsb_source": sqsb_source,
                "sqsb_valid_class": sqsb_valid_class,
                "uncache_forward_outcome": uncache_forward_outcome,
                "dchannel_forward_outcome": dchannel_forward_outcome,
                "bypass_kind": bypass_kind,
                "forward_gate_source": forward_gate_source,
            },
        )

    def sample_wakeup(
        self,
        *,
        wakeup_class: str = "idle",
        wakeup_winner: str = "none",
    ) -> Any:
        return self.sample_group(
            "wakeup",
            {"wakeup_class": wakeup_class, "wakeup_winner": wakeup_winner},
        )

    def sample_reg(
        self,
        *,
        pipeout_event: str = "idle_deassert",
        perf0_level: str = "n/a",
        perf1_level: str = "n/a",
        lrqalloc_class: str = "no_ldin",
    ) -> Any:
        return self.sample_group(
            "reg",
            {
                "pipeout_event": pipeout_event,
                "perf0_level": perf0_level,
                "perf1_level": perf1_level,
                "lrqalloc_class": lrqalloc_class,
            },
        )

    def sample_legal(
        self,
        *,
        accepted_lane: str = "none",
        handshake_state: str = "ready1_idle",
        reset_context: str = "no_reset",
        lane_valid_count: str = "zero",
    ) -> Any:
        return self.sample_group(
            "legal",
            {
                "accepted_lane": accepted_lane,
                "handshake_state": handshake_state,
                "reset_context": reset_context,
                "lane_valid_count": lane_valid_count,
            },
        )

    def sample_obs(self, *, observed_output_group: str, observation_mode: str) -> Any:
        return self.sample_group(
            "obs",
            {
                "observed_output_group": observed_output_group,
                "observation_mode": observation_mode,
            },
        )
