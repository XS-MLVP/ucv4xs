"""Functional coverage model for the IssuePipeFaluFmul DUT.

This module is the single functional-coverage definition for the
``IssuePipeFaluFmul`` (FEX3 issue/exec interface) unit test.

Traceability
------------
Groups follow the behavior families ``G-*`` of
``docs/spec/design/IssuePipeFaluFmul.md`` and the coverage goals ``COV-*``
declared there.  Every cover point carries, in its ``description``, the
requirement (``R-*``), checkpoint (``C-*``), behavior group (``G-*``),
coverage goal (``COV-*``) and verification scenarios (``S-*``) it observes.
The authoritative mapping also lives in :data:`GROUP_METADATA` so the
consistency self-check can verify it mechanically.

Sampling contract
-----------------
Groups are *definitions* only; they are instantiated and bound to real
observations by the environment / monitor built in later stages.  Cover-point
fields are normalised categorical integers produced by the transition helpers
below from an immutable ``Snapshot`` taken from the DUT.  A bin being defined
or reached is never evidence that a field was compared or that behavior is
correct.

Auxiliary self-check groups are marked ``capture=False`` at instantiation so
they stay local to selftests and never enter the formal functional coverage
report; the official groups use the default capture behaviour.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Mapping, Tuple

from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    Execution,
    RisingEdge,
)


# ---------------------------------------------------------------------------
# Canonical identifiers (mirror the design / verification specifications)
# ---------------------------------------------------------------------------

DESIGN_REQUIREMENTS = (
    "R-ACCEPT",
    "R-PIPE",
    "R-WAIT",
    "R-WAIT-ENC",
    "R-PIPE-CANCEL-GATE",
    "R-FPREAD",
    "R-DISPATCH",
    "R-DISPATCH-OBS",
    "R-BYPASS",
    "R-BYPASS-OBS",
    "R-EXEC",
    "R-WAKEUP",
    "R-WAKEUP-TIMING",
    "R-RESP",
    "R-FLUSH",
    "R-RESET",
)

DESIGN_BEHAVIOR_GROUPS = (
    "G-ACCEPT",
    "G-PIPE",
    "G-FPREAD",
    "G-DISPATCH",
    "G-BYPASS",
    "G-EXEC",
    "G-RECOVERY",
)

DESIGN_CHECKPOINTS = (
    "C-ACCEPT-VALID",
    "C-FP-READ",
    "C-PIPE-ORDER",
    "C-EX0-DISPATCH",
    "C-BYPASS-SELECT",
    "C-COVER-BYPASS",
    "C-EXEC-WB",
    "C-WAKEUP",
    "C-RESP-CANCEL",
    "C-FLUSH",
    "C-RESET",
    "C-COVER-WAIT",
    "C-COVER-EMPTY",
    "C-WAIT-STAGE",
    "C-PIPE-CANCEL-GATE",
    "C-EX0-OBS-PHASE",
    "C-BYPASS-OBS",
    "C-WAKEUP-TIMING",
)

COVERAGE_GOALS = (
    "COV-PIPE",
    "COV-BYPASS",
    "COV-WAIT",
    "COV-EMPTY",
    "COV-RESP",
    "COV-RECOVERY",
)


# helper for readable bin declarations
def _codes(names):
    """Map ordered bin names to single-value toffee bins."""
    return {name: Bin.values(index) for index, name in enumerate(names)}


# ---------------------------------------------------------------------------
# G-ACCEPT: entry acceptance and same-cycle flush filtering  (R-ACCEPT)
# ---------------------------------------------------------------------------

G_ACCEPT = CoverGroupDef(
    "falu.issue.g_accept",
    (
        CoverPointDef(
            "accept_outcome",
            _codes(
                (
                    "accepted",
                    "flush_cancel_same_cycle",
                    "back_to_back",
                    "bubble",
                )
            ),
            description=(
                "C-ACCEPT-VALID; R-ACCEPT; G-ACCEPT; COV-EMPTY; "
                "S-ACCEPT-BASIC,S-ACCEPT-FLUSH-SAME,S-ACCEPT-BACKTOBACK,"
                "S-PIPE-BUBBLE; observe in_is0Next_valid/in_flush at the "
                "rising edge and the matched out_ex0_valid completion"
            ),
        ),
        CoverPointDef(
            "accept_flush_priority",
            _codes(("no_flush", "flush_same_cycle_cancel")),
            description=(
                "C-ACCEPT-VALID; R-ACCEPT; G-ACCEPT; observe that a "
                "same-cycle flush suppresses downstream completion for the "
                "cancelled uop identity"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# G-PIPE: stage advance, loadDependency aging, wait and cancel gating
# (R-PIPE, R-WAIT, R-WAIT-ENC, R-PIPE-CANCEL-GATE)
# ---------------------------------------------------------------------------

G_PIPE = CoverGroupDef(
    "falu.issue.g_pipe",
    (
        CoverPointDef(
            "wait_stage",
            _codes(
                (
                    "no_wait",
                    "is0_wait1_m2_mismatch",
                    "is1_wait2_m2_mismatch",
                    "wait_released",
                )
            ),
            description=(
                "C-COVER-WAIT,C-WAIT-STAGE; R-WAIT,R-WAIT-ENC; G-PIPE; "
                "COV-WAIT; S-WAIT-M2-MISMATCH,S-WAIT-ENC-IS0,S-WAIT-ENC-IS1; "
                "two-level fmaSrc3Wait encoding is inferred per OPEN-WAIT-ENC"
            ),
        ),
        CoverPointDef(
            "pipe_advance",
            _codes(
                (
                    "accepted_to_is1",
                    "is1_to_ex0",
                    "stalled",
                    "flushed",
                )
            ),
            description=(
                "C-PIPE-ORDER; R-PIPE; G-PIPE; COV-PIPE; "
                "S-PIPE-BUBBLE,S-ACCEPT-BACKTOBACK; observe is0/is1/ex0 "
                "advance and out_ex0_valid ordering"
            ),
        ),
        CoverPointDef(
            "cancel_gate",
            _codes(
                (
                    "none",
                    "rd_fail_is0",
                    "src_cancel_is0",
                    "src_cancel_is1",
                )
            ),
            description=(
                "C-PIPE-CANCEL-GATE; R-PIPE-CANCEL-GATE; G-PIPE; "
                "S-PIPE-CANCEL-RDFAIL,S-PIPE-CANCEL-SRC; blocking semantics "
                "are inferred and stay gap until design confirmation"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# G-FPREAD: FP register read requests  (R-FPREAD)
# ---------------------------------------------------------------------------

G_FPREAD = CoverGroupDef(
    "falu.issue.g_fpread",
    (
        CoverPointDef(
            "fpread_src0",
            _codes(("miss", "hit")),
            description=(
                "C-FP-READ; R-FPREAD; G-FPREAD; S-FPREAD-HIT,S-FPREAD-NOHIT; "
                "ren = fpRen & bypassDelay[1], addr = psrc, sampled on is1Next"
            ),
        ),
        CoverPointDef(
            "fpread_src1",
            _codes(("miss", "hit")),
            description=(
                "C-FP-READ; R-FPREAD; G-FPREAD; S-FPREAD-HIT,S-FPREAD-NOHIT; "
                "ren = fpRen & bypassDelay[1], addr = psrc, sampled on is1Next"
            ),
        ),
        CoverPointDef(
            "fpread_src2",
            _codes(("miss", "hit", "wait_blocked")),
            description=(
                "C-FP-READ; R-FPREAD; G-FPREAD; "
                "S-FPREAD-HIT,S-FPREAD-NOHIT,S-FPREAD-SRC2-WAIT0; src2 needs "
                "fpRen & bypassDelay[1] & (fmaSrc3Wait == 0)"
            ),
        ),
        CoverPointDef(
            "fpread_src2_wait",
            _codes(("wait0", "wait1")),
            description=(
                "C-FP-READ; R-FPREAD; G-FPREAD; S-FPREAD-SRC2-WAIT0; boundary "
                "of the src2 fmaSrc3Wait == 0 read condition"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# G-DISPATCH: ex0 dispatch fields and dynamic frm  (R-DISPATCH, R-DISPATCH-OBS)
# ---------------------------------------------------------------------------

G_DISPATCH = CoverGroupDef(
    "falu.issue.g_dispatch",
    (
        CoverPointDef(
            "dispatch_frm",
            _codes(("normal_frm", "all_ones_replaced_by_in_frm")),
            description=(
                "C-EX0-DISPATCH; R-DISPATCH; G-DISPATCH; COV-EMPTY; "
                "S-DISPATCH-FIELDS,S-DISPATCH-DYN-FRM; frm all ones replaced by "
                "live in_frm at the is1->ex0 register edge"
            ),
        ),
        CoverPointDef(
            "dispatch_phase",
            _codes(("ex0_next_entry", "out_ex0_registered_lag")),
            description=(
                "C-EX0-OBS-PHASE; R-DISPATCH-OBS; G-DISPATCH; S-EX0-LAG-PHASE; "
                "inferred: out_ex0_* lags the FEX3 ex0Next entry by one cycle"
            ),
        ),
        CoverPointDef(
            "dispatch_raw_rddata",
            _codes(("passthru", "observed")),
            description=(
                "C-EX0-DISPATCH; R-DISPATCH; G-DISPATCH; S-DISPATCH-FIELDS; "
                "out_ex0_bits_data_src_* equals the raw in_is1FpRdDataNext_* "
                "value (bypass selection is not visible at this port)"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# G-BYPASS: operand bypass control and selection  (R-BYPASS, R-BYPASS-OBS)
# ---------------------------------------------------------------------------

G_BYPASS = CoverGroupDef(
    "falu.issue.g_bypass",
    (
        CoverPointDef(
            "bypass_delay_src0",
            _codes(("delay0", "delay1", "delay2", "delay3")),
            description=(
                "C-BYPASS-SELECT,C-COVER-BYPASS; R-BYPASS; G-BYPASS; "
                "COV-BYPASS; S-BYPASS-DELAY-CTRL,S-BYPASS-SELECT-DELAY; delay "
                "0->wb0Next, 1->wb0, 2/3->fpRdData"
            ),
        ),
        CoverPointDef(
            "bypass_delay_src1",
            _codes(("delay0", "delay1", "delay2", "delay3")),
            description=(
                "C-BYPASS-SELECT,C-COVER-BYPASS; R-BYPASS; G-BYPASS; "
                "COV-BYPASS; S-BYPASS-DELAY-CTRL,S-BYPASS-SELECT-DELAY"
            ),
        ),
        CoverPointDef(
            "bypass_delay_src2",
            _codes(("delay0", "delay1", "delay2", "delay3")),
            description=(
                "C-BYPASS-SELECT,C-COVER-BYPASS; R-BYPASS; G-BYPASS; "
                "COV-BYPASS; S-BYPASS-DELAY-CTRL,S-BYPASS-SELECT-DELAY"
            ),
        ),
        CoverPointDef(
            "bypass_source_slot",
            _codes(("wb_slot_0_3", "load_m2_slot_4_6", "alias_7_equals_0",
                    "empty_source")),
            description=(
                "C-BYPASS-SELECT,C-BYPASS-OBS; R-BYPASS,R-BYPASS-OBS; "
                "G-BYPASS; COV-BYPASS,COV-EMPTY; "
                "S-BYPASS-DELAY-CTRL,S-BYPASS-SELECT-DELAY,S-BYPASS-SRCIDX7; "
                "selected value is internal to FltBypassNetwork"
            ),
        ),
        CoverPointDef(
            "empty_select",
            _codes(("no_source_empty", "single_source_empty",
                    "multi_source_empty")),
            description=(
                "C-COVER-EMPTY; R-BYPASS; G-BYPASS; COV-EMPTY; "
                "S-FPREAD-NOHIT,S-DISPATCH-DYN-FRM; empty selection on a valid "
                "ex0 uop, crossed with dynamic frm in G-DISPATCH"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# G-EXEC: FALU/FMUL writeback interface and wakeup  (R-EXEC, R-WAKEUP,
# R-WAKEUP-TIMING)
# ---------------------------------------------------------------------------

G_EXEC = CoverGroupDef(
    "falu.issue.g_exec",
    (
        CoverPointDef(
            "exec_class_latency",
            _codes(
                (
                    "falu_latency0",
                    "falu_latency1",
                    "falu_latency2",
                    "falu_latency3",
                    "fmul_latency0",
                    "fmul_latency1",
                    "fmul_latency2",
                    "fmul_latency3",
                )
            ),
            description=(
                "C-EXEC-WB; R-EXEC; G-EXEC; COV-PIPE; "
                "S-EXEC-FALU-WB,S-EXEC-FMUL-WB; fuType class x latency bins; "
                "numeric data stays OPEN-EXEC-01"
            ),
        ),
        CoverPointDef(
            "exec_writeback",
            _codes(("fpwen_write", "fpwen_zero_no_write", "no_fpwb")),
            description=(
                "C-EXEC-WB; R-EXEC; G-EXEC; COV-PIPE; "
                "S-EXEC-FALU-WB,S-EXEC-FMUL-WB,S-EXEC-NOFPWEN; no fpWen must "
                "not write the FP register file"
            ),
        ),
        CoverPointDef(
            "wakeup_m2_latency",
            _codes(
                (
                    "latency1_is0_aligned",
                    "latency2_is1_aligned",
                    "latency3_ex0_aligned",
                    "no_m2",
                    "fu_type14_negative_control",
                )
            ),
            description=(
                "C-WAKEUP,C-WAKEUP-TIMING; R-WAKEUP,R-WAKEUP-TIMING; G-EXEC; "
                "COV-PIPE; S-WAKEUP-M2-LAT,S-WAKEUP-M2-PHASE; M2 is registered "
                "one cycle late per inferred R-WAKEUP-TIMING"
            ),
        ),
        CoverPointDef(
            "wakeup_m4",
            _codes(("fmul_m4", "no_m4", "negative_control")),
            description=(
                "C-WAKEUP; R-WAKEUP; G-EXEC; COV-PIPE; S-WAKEUP-M4; M4 "
                "condition and isLoad==0 are inferred"
            ),
        ),
        CoverPointDef(
            "wakeup_m2_phase",
            _codes(("same_cycle", "next_cycle_registered")),
            description=(
                "C-WAKEUP-TIMING; R-WAKEUP-TIMING; G-EXEC; S-WAKEUP-M2-PHASE; "
                "inferred phase, gated by ~ex1LoadM4Cancel"
            ),
        ),
        CoverPointDef(
            "wakeup_loadm4_gate",
            _codes(("not_gated", "gated_by_loadm4cancel")),
            description=(
                "C-WAKEUP-TIMING; R-WAKEUP-TIMING; G-EXEC; "
                "S-WAKEUP-LOADM4-GATE; inferred internal gate"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# G-RECOVERY: per-source response, flush and reset recovery
# (R-RESP, R-FLUSH, R-RESET)
# ---------------------------------------------------------------------------

G_RECOVERY = CoverGroupDef(
    "falu.issue.g_recovery",
    (
        CoverPointDef(
            "resp_rd_fail",
            _codes(("no_rd_fail", "is0_rd_fail")),
            description=(
                "C-RESP-CANCEL; R-RESP; G-RECOVERY; COV-RESP; S-RESP-RDFAIL; "
                "out_is0Resp_fail with no success for the same identity"
            ),
        ),
        CoverPointDef(
            "resp_src_cancel_src0",
            _codes(
                (
                    "none",
                    "ex0_fail_lat1",
                    "ld_cancel_is0",
                    "ld_cancel_is1",
                    "ex0_load_cancel",
                    "ex1_load_m4",
                )
            ),
            description=(
                "C-RESP-CANCEL; R-RESP; G-RECOVERY; COV-RESP; "
                "S-RESP-EX0FAILLAT1,S-RESP-LDCANCEL; per-source fail/srcCancel "
                "domain for source 0"
            ),
        ),
        CoverPointDef(
            "resp_src_cancel_src1",
            _codes(
                (
                    "none",
                    "ex0_fail_lat1",
                    "ld_cancel_is0",
                    "ld_cancel_is1",
                    "ex0_load_cancel",
                    "ex1_load_m4",
                )
            ),
            description=(
                "C-RESP-CANCEL; R-RESP; G-RECOVERY; COV-RESP; "
                "S-RESP-EX0FAILLAT1,S-RESP-LDCANCEL; per-source domain, source 1"
            ),
        ),
        CoverPointDef(
            "resp_src_cancel_src2",
            _codes(
                (
                    "none",
                    "ex0_fail_lat1",
                    "ld_cancel_is0",
                    "ld_cancel_is1",
                    "ex0_load_cancel",
                    "ex1_load_m4",
                )
            ),
            description=(
                "C-RESP-CANCEL; R-RESP; G-RECOVERY; COV-RESP; "
                "S-RESP-EX0FAILLAT1,S-RESP-LDCANCEL; per-source domain, source 2"
            ),
        ),
        CoverPointDef(
            "resp_success_const",
            _codes(
                (
                    "is0_const_zero",
                    "is1_const_zero",
                    "ex0_success",
                    "ex0_success_excluded_by_load_or_wait2",
                    "ex1_load_m4_success",
                )
            ),
            description=(
                "C-RESP-CANCEL; R-RESP; G-RECOVERY; COV-RESP; "
                "S-RESP-SUCCESS-CONST; is0/is1 success constant 0, ex0 excludes "
                "load cancel and wait==2, ex1 only load M4"
            ),
        ),
        CoverPointDef(
            "flush_outcome",
            _codes(("none", "young_cancelled", "older_survive")),
            description=(
                "C-FLUSH; R-FLUSH; G-RECOVERY; COV-RECOVERY; "
                "S-FLUSH-YOUNG,S-FLUSH-OLDER-SURVIVE; robIdx/isFormer/level age "
                "comparison, same-cycle priority"
            ),
        ),
        CoverPointDef(
            "reset_recovery",
            _codes(("async_clear", "release_accept", "m2_wakeup_residue")),
            description=(
                "C-RESET; R-RESET; G-RECOVERY; COV-RECOVERY; "
                "S-RESET-ASYNC,S-RESET-RELEASE,S-RESET-WAKEUP-RESIDUE; M2 "
                "residue stays OPEN-RESET-WAKEUP-01 and is excluded from pass"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Auxiliary self-check group: local bookkeeping consistency, capture=False
# ---------------------------------------------------------------------------

SELFCHECK_ADAPTER = CoverGroupDef(
    "falu.issue.selfcheck.adapter",
    (
        CoverPointDef(
            "adapter_category_valid",
            _codes(("valid_category", "unknown_category")),
            description=(
                "SELFCHECK; auxiliary, capture=False; observes that normalised "
                "coverage adapters only emit declared category codes"
            ),
        ),
        CoverPointDef(
            "matrix_cell_classified",
            _codes(("classified", "unclassified")),
            description=(
                "SELFCHECK; auxiliary, capture=False; observes that every "
                "behavior x outcome matrix cell is classified"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Registry and traceability metadata
# ---------------------------------------------------------------------------

COVERAGE_GROUPS: Tuple[CoverGroupDef, ...] = (
    G_ACCEPT,
    G_PIPE,
    G_FPREAD,
    G_DISPATCH,
    G_BYPASS,
    G_EXEC,
    G_RECOVERY,
)

# alias kept for callers that prefer the shorter name
COVER_GROUPS = COVERAGE_GROUPS

GROUPS_BY_ID: Dict[str, CoverGroupDef] = {
    "G-ACCEPT": G_ACCEPT,
    "G-PIPE": G_PIPE,
    "G-FPREAD": G_FPREAD,
    "G-DISPATCH": G_DISPATCH,
    "G-BYPASS": G_BYPASS,
    "G-EXEC": G_EXEC,
    "G-RECOVERY": G_RECOVERY,
}

SELFCHECK_GROUPS: Tuple[CoverGroupDef, ...] = (SELFCHECK_ADAPTER,)


GROUP_METADATA: Mapping[str, Mapping[str, object]] = {
    "G-ACCEPT": {
        "group": G_ACCEPT,
        "requirements": ("R-ACCEPT",),
        "checkpoints": ("C-ACCEPT-VALID",),
        "goals": ("COV-EMPTY",),
        "scenarios": (
            "S-ACCEPT-BASIC",
            "S-ACCEPT-FLUSH-SAME",
            "S-ACCEPT-BACKTOBACK",
            "S-PIPE-BUBBLE",
        ),
        "observation": (
            "in_is0Next_valid/in_flush at the rising edge; matched "
            "out_ex0_valid, out_fpWbNext_* and wakeup completion"
        ),
    },
    "G-PIPE": {
        "group": G_PIPE,
        "requirements": ("R-PIPE", "R-WAIT", "R-WAIT-ENC",
                          "R-PIPE-CANCEL-GATE"),
        "checkpoints": ("C-PIPE-ORDER", "C-COVER-WAIT", "C-WAIT-STAGE",
                        "C-PIPE-CANCEL-GATE"),
        "goals": ("COV-PIPE", "COV-WAIT"),
        "scenarios": (
            "S-PIPE-BUBBLE",
            "S-WAIT-M2-MISMATCH",
            "S-WAIT-ENC-IS0",
            "S-WAIT-ENC-IS1",
            "S-PIPE-CANCEL-RDFAIL",
            "S-PIPE-CANCEL-SRC",
        ),
        "observation": (
            "is0/is1/ex0 advance, is1Next_valid/ex0Next_valid stalls, "
            "out_is0Resp_srcCancel_2 and wakeup suppression"
        ),
    },
    "G-FPREAD": {
        "group": G_FPREAD,
        "requirements": ("R-FPREAD",),
        "checkpoints": ("C-FP-READ",),
        "goals": (),
        "scenarios": (
            "S-FPREAD-HIT",
            "S-FPREAD-SRC2-WAIT0",
            "S-FPREAD-NOHIT",
        ),
        "observation": (
            "out_is0FpRdAddr_* ren/addr/robIdx/chanelIdx sampled on is1Next"
        ),
    },
    "G-DISPATCH": {
        "group": G_DISPATCH,
        "requirements": ("R-DISPATCH", "R-DISPATCH-OBS"),
        "checkpoints": ("C-EX0-DISPATCH", "C-EX0-OBS-PHASE"),
        "goals": ("COV-EMPTY",),
        "scenarios": (
            "S-DISPATCH-FIELDS",
            "S-DISPATCH-DYN-FRM",
            "S-EX0-LAG-PHASE",
        ),
        "observation": (
            "out_ex0_valid/bits_ctrl/bypassCtrl/data_src and dynamic frm at the "
            "registered ex0 phase"
        ),
    },
    "G-BYPASS": {
        "group": G_BYPASS,
        "requirements": ("R-BYPASS", "R-BYPASS-OBS"),
        "checkpoints": ("C-BYPASS-SELECT", "C-COVER-BYPASS", "C-BYPASS-OBS",
                        "C-COVER-EMPTY"),
        "goals": ("COV-BYPASS", "COV-EMPTY"),
        "scenarios": (
            "S-BYPASS-DELAY-CTRL",
            "S-BYPASS-SELECT-DELAY",
            "S-BYPASS-SRCIDX7",
            "S-BYPASS-RAW-RDDATA",
            "S-FPREAD-NOHIT",
        ),
        "observation": (
            "bypassDelay/bypassSource control, raw rdData passthru, and "
            "internal FltBypassNetwork selection (gap until internal probe)"
        ),
    },
    "G-EXEC": {
        "group": G_EXEC,
        "requirements": ("R-EXEC", "R-WAKEUP", "R-WAKEUP-TIMING"),
        "checkpoints": ("C-EXEC-WB", "C-WAKEUP", "C-WAKEUP-TIMING"),
        "goals": ("COV-PIPE",),
        "scenarios": (
            "S-EXEC-FALU-WB",
            "S-EXEC-FMUL-WB",
            "S-EXEC-NOFPWEN",
            "S-EXEC-NUMERIC",
            "S-WAKEUP-M2-LAT",
            "S-WAKEUP-M4",
            "S-WAKEUP-M2-PHASE",
            "S-WAKEUP-LOADM4-GATE",
        ),
        "observation": (
            "out_fpWbNext_wen/pdest/data, out_robWbNext_valid/robIdx/fflags, "
            "out_fpWbM2Wakeup_* and out_fpWbM4Wakeup_*; numeric data open"
        ),
    },
    "G-RECOVERY": {
        "group": G_RECOVERY,
        "requirements": ("R-RESP", "R-FLUSH", "R-RESET"),
        "checkpoints": ("C-RESP-CANCEL", "C-FLUSH", "C-RESET"),
        "goals": ("COV-RESP", "COV-RECOVERY"),
        "scenarios": (
            "S-RESP-RDFAIL",
            "S-RESP-EX0FAILLAT1",
            "S-RESP-LDCANCEL",
            "S-RESP-SUCCESS-CONST",
            "S-FLUSH-YOUNG",
            "S-FLUSH-OLDER-SURVIVE",
            "S-RESET-ASYNC",
            "S-RESET-RELEASE",
            "S-RESET-WAKEUP-RESIDUE",
        ),
        "observation": (
            "out_is0/is1/ex0/ex1Resp_* and out_ex0RespFailLat1Next; per-source "
            "fail/srcCancel/success and reset/flush recovery"
        ),
    },
}


# ---------------------------------------------------------------------------
# Per-cover-point semantics: legal stimulus, sampling phase, valid condition,
# comparison location, goal/weight/ignore and the checkpoints it implements.
#
# Modelling decisions (no bin was removed and no goal was lowered):
# * All normal bins keep the framework default goal 100.0 and weight 1 unless a
#   point is explicitly marked open/inferred below; open points stay in the
#   denominator and are reported as gaps, they are not ignored.
# * ``ignore`` is empty for every point.  No observed value is silently
#   discarded; open/inferred observations are recorded in ``gap_reason``.
# * COV-PIPE's "FALU/FMUL x latency 0-3" cross is encoded as eight composite
#   categorical bins in ``exec_class_latency`` instead of a separate CrossDef, so
#   the cross range is exactly the declared 2 x 4 product.
# ---------------------------------------------------------------------------

POINT_METADATA: Mapping[str, Mapping[str, object]] = {
    "accept_outcome": {
        "group": "G-ACCEPT",
        "checkpoints": ("C-ACCEPT-VALID",),
        "stimulus": "in_is0Next_valid with normal / same-cycle flush / "
                    "back-to-back / bubble",
        "phase": "rising edge of clock; completion on matched out_ex0_valid",
        "valid": "is0 valid or an explicit bubble cycle",
        "comparison": "checker rejects downstream completion for a cancelled "
                      "identity and settles accepted identities once",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "accept_flush_priority": {
        "group": "G-ACCEPT",
        "checkpoints": ("C-ACCEPT-VALID",),
        "stimulus": "valid uop with in_flush_valid same cycle and an older "
                    "control uop",
        "phase": "rising edge; cancelled identity tracked in a bounded window",
        "valid": "is0 valid and flush carries robIdx/isFormer/level",
        "comparison": "same-cycle flush suppresses the cancelled identity only",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "wait_stage": {
        "group": "G-PIPE",
        "checkpoints": ("C-COVER-WAIT", "C-WAIT-STAGE"),
        "stimulus": "fmaSrc3Wait=1/2 with mismatched M2, then matching M2",
        "phase": "per-cycle combinational stall, completion on out_ex0_valid",
        "valid": "valid uop with bypassSource_2 on an M2 vector slot",
        "comparison": "no advance until match, then exactly one release",
        "goal": 100.0, "weight": 1, "ignore": (),
        "gap_reason": "two-level wait encoding inferred (OPEN-WAIT-ENC)",
    },
    "pipe_advance": {
        "group": "G-PIPE",
        "checkpoints": ("C-PIPE-ORDER",),
        "stimulus": "back-to-back and bubble uop sequences",
        "phase": "rising edge per stage",
        "valid": "is0/is1 valid uop or bubble",
        "comparison": "A->B order preserved, exactly one ex0 dispatch each",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "cancel_gate": {
        "group": "G-PIPE",
        "checkpoints": ("C-PIPE-CANCEL-GATE",),
        "stimulus": "in_is0RdFail or source cancel matched to a bypass slot",
        "phase": "same-cycle combination gating next-stage valid",
        "valid": "valid is0/is1 uop with matching cancel source",
        "comparison": "next-stage valid cleared/blocked and response per source",
        "goal": 100.0, "weight": 1, "ignore": (),
        "gap_reason": "cancel-to-advance blocking semantics inferred",
    },
    "fpread_src0": {
        "group": "G-FPREAD",
        "checkpoints": ("C-FP-READ",),
        "stimulus": "fpRen_0=1 with bypassDelay_0=2/3 and a distinct psrc_0",
        "phase": "combinational on is1Next with RisingEdge(clock)",
        "valid": "is1Next valid for source 0",
        "comparison": "ren/addr/robIdx/chanelIdx match the read formula",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "fpread_src1": {
        "group": "G-FPREAD",
        "checkpoints": ("C-FP-READ",),
        "stimulus": "fpRen_1=1 with bypassDelay_1=2/3 and a distinct psrc_1",
        "phase": "combinational on is1Next with RisingEdge(clock)",
        "valid": "is1Next valid for source 1",
        "comparison": "ren/addr/robIdx/chanelIdx match the read formula",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "fpread_src2": {
        "group": "G-FPREAD",
        "checkpoints": ("C-FP-READ",),
        "stimulus": "fpRen_2=1, bypassDelay_2=2/3, fmaSrc3Wait=0 then 1",
        "phase": "combinational on is1Next with RisingEdge(clock)",
        "valid": "is1Next valid for source 2",
        "comparison": "ren requires fmaSrc3Wait==0 in addition to the formula",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "fpread_src2_wait": {
        "group": "G-FPREAD",
        "checkpoints": ("C-FP-READ",),
        "stimulus": "source-2 fmaSrc3Wait 0 then 1 boundary",
        "phase": "combinational on is1Next",
        "valid": "is1Next valid for source 2",
        "comparison": "out_is0FpRdAddr_2_ren follows the wait boundary",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "dispatch_frm": {
        "group": "G-DISPATCH",
        "checkpoints": ("C-EX0-DISPATCH",),
        "stimulus": "uop frm all ones with held live in_frm; normal frm control",
        "phase": "is1->ex0 register edge; observed at registered out_ex0",
        "valid": "ex0Next valid",
        "comparison": "all-ones replaces with the sampled in_frm, normal passes",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "dispatch_phase": {
        "group": "G-DISPATCH",
        "checkpoints": ("C-EX0-OBS-PHASE",),
        "stimulus": "continuous ex0Next-valid uops with internal in_uop_valid",
        "phase": "internal FEX3 entry vs registered out_ex0 one cycle later",
        "valid": "ex0Next valid",
        "comparison": "phase difference is one cycle; not use top port same-cycle",
        "goal": 100.0, "weight": 1, "ignore": (),
        "gap_reason": "registered-lag phase inferred (OPEN-EX0-PORT-PHASE)",
    },
    "dispatch_raw_rddata": {
        "group": "G-DISPATCH",
        "checkpoints": ("C-EX0-DISPATCH",),
        "stimulus": "known in_is1FpRdDataNext_*_data values",
        "phase": "registered out_ex0 data_src",
        "valid": "ex0 valid uop",
        "comparison": "out_ex0_bits_data_src_* equals raw rdData (not bypass)",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "bypass_delay_src0": {
        "group": "G-BYPASS",
        "checkpoints": ("C-BYPASS-SELECT", "C-COVER-BYPASS"),
        "stimulus": "bypassDelay_0 = 0/1/2/3 with fpRen and wb candidates",
        "phase": "combinational with ex0 dispatch",
        "valid": "ex0 valid uop carrying bypass control",
        "comparison": "delay 0->wb0Next, 1->wb0, 2/3->fpRdData (internal)",
        "goal": 100.0, "weight": 1, "ignore": (),
        "gap_reason": "selected value internal (OBS-BYPASS-SELECT)",
    },
    "bypass_delay_src1": {
        "group": "G-BYPASS",
        "checkpoints": ("C-BYPASS-SELECT", "C-COVER-BYPASS"),
        "stimulus": "bypassDelay_1 = 0/1/2/3 with fpRen and wb candidates",
        "phase": "combinational with ex0 dispatch",
        "valid": "ex0 valid uop carrying bypass control",
        "comparison": "delay 0->wb0Next, 1->wb0, 2/3->fpRdData (internal)",
        "goal": 100.0, "weight": 1, "ignore": (),
        "gap_reason": "selected value internal (OBS-BYPASS-SELECT)",
    },
    "bypass_delay_src2": {
        "group": "G-BYPASS",
        "checkpoints": ("C-BYPASS-SELECT", "C-COVER-BYPASS"),
        "stimulus": "bypassDelay_2 = 0/1/2/3 with fpRen and wb candidates",
        "phase": "combinational with ex0 dispatch",
        "valid": "ex0 valid uop carrying bypass control",
        "comparison": "delay 0->wb0Next, 1->wb0, 2/3->fpRdData (internal)",
        "goal": 100.0, "weight": 1, "ignore": (),
        "gap_reason": "selected value internal (OBS-BYPASS-SELECT)",
    },
    "bypass_source_slot": {
        "group": "G-BYPASS",
        "checkpoints": ("C-BYPASS-SELECT", "C-BYPASS-OBS"),
        "stimulus": "bypassSource idx 0-3, 4-6 load M2, 7 alias, empty",
        "phase": "combinational with ex0 dispatch",
        "valid": "ex0 valid uop",
        "comparison": "slot class mapping; idx 7 equals slot 0 (internal)",
        "goal": 100.0, "weight": 1, "ignore": (),
        "gap_reason": "alias and selected value internal (OBS-BYPASS-SELECT)",
    },
    "empty_select": {
        "group": "G-BYPASS",
        "checkpoints": ("C-COVER-EMPTY",),
        "stimulus": "valid ex0 uop with none/one/many fpRen=0 sources",
        "phase": "combinational with ex0 dispatch",
        "valid": "ex0 valid uop",
        "comparison": "empty selection counted for single/multi source",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "exec_class_latency": {
        "group": "G-EXEC",
        "checkpoints": ("C-EXEC-WB",),
        "stimulus": "FALU(latency2)/FMUL(latency3) representatives and latency "
                    "0-3 variants",
        "phase": "writeback relative to ex0 entry per latency",
        "valid": "FEX3 receives a valid uop",
        "comparison": "wb.fp/wb.rob fields and occurrence cycle; numeric open",
        "goal": 100.0, "weight": 1, "ignore": (),
        "gap_reason": "numeric data has no independent oracle (OPEN-EXEC-01)",
    },
    "exec_writeback": {
        "group": "G-EXEC",
        "checkpoints": ("C-EXEC-WB",),
        "stimulus": "fpWen=1 write and fpWen=0 no-write uops",
        "phase": "out_fpWbNext_* occurrence cycles",
        "valid": "ex0 uop delivered to FEX3",
        "comparison": "pdest/robIdx/fflags match uop; fpWen=0 no write",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "wakeup_m2_latency": {
        "group": "G-EXEC",
        "checkpoints": ("C-WAKEUP", "C-WAKEUP-TIMING"),
        "stimulus": "fuType[14]=0 fpWen=1 latency 1/2/3; fuType[14]=1 neg ctl",
        "phase": "M2 register one cycle late relative to trigger level",
        "valid": "no flush/wait/load cancel for the uop",
        "comparison": "wen/pdest at the latency-aligned level; neg ctl absent",
        "goal": 100.0, "weight": 1, "ignore": (),
        "gap_reason": "M2 phase and single-hot assumption inferred (OPEN-ENV-01)",
    },
    "wakeup_m4": {
        "group": "G-EXEC",
        "checkpoints": ("C-WAKEUP",),
        "stimulus": "FMUL fuType[12], opcode[5]=1, fmaSrc3LoadM4=0; neg ctl",
        "phase": "same-cycle combinational output",
        "valid": "matching FMUL condition without flush/wait",
        "comparison": "wen/pdest match; isLoad==0 (inferred)",
        "goal": 100.0, "weight": 1, "ignore": (),
        "gap_reason": "isLoad constant and priority inferred",
    },
    "wakeup_m2_phase": {
        "group": "G-EXEC",
        "checkpoints": ("C-WAKEUP-TIMING",),
        "stimulus": "M2-triggering uop plus ex1LoadM4Cancel construction",
        "phase": "registered M2 relative to trigger",
        "valid": "fpWen/latency condition holds",
        "comparison": "one-cycle-late phase and ~ex1LoadM4Cancel gating",
        "goal": 100.0, "weight": 1, "ignore": (),
        "gap_reason": "phase and gate inferred (OPEN-ENV-01)",
    },
    "wakeup_loadm4_gate": {
        "group": "G-EXEC",
        "checkpoints": ("C-WAKEUP-TIMING",),
        "stimulus": "load M4 uop with ld2Cancel on slot 4/5/6",
        "phase": "combinational gate on M2 wakeup",
        "valid": "fmaSrc3LoadM4=1 and fmaSrc3Wait==2",
        "comparison": "M2 suppressed and ex1 success reflects load M4",
        "goal": 100.0, "weight": 1, "ignore": (),
        "gap_reason": "internal gate inferred (OPEN-ENV-01)",
    },
    "resp_rd_fail": {
        "group": "G-RECOVERY",
        "checkpoints": ("C-RESP-CANCEL",),
        "stimulus": "in_is0RdFail=1 on valid uop plus no-fail control",
        "phase": "combinational is0 response",
        "valid": "is0 valid uop",
        "comparison": "fail=1 once and no success for the same identity",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "resp_src_cancel_src0": {
        "group": "G-RECOVERY",
        "checkpoints": ("C-RESP-CANCEL",),
        "stimulus": "ex0FailLat1 / ldCancel mapped to source 0; neg control",
        "phase": "is0 combinational, is1/ex0 registered, ex1 two cycles",
        "valid": "valid uop with bypass slot matching the source",
        "comparison": "per-source fail/srcCancel domain matches the slot",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "resp_src_cancel_src1": {
        "group": "G-RECOVERY",
        "checkpoints": ("C-RESP-CANCEL",),
        "stimulus": "ex0FailLat1 / ldCancel mapped to source 1; neg control",
        "phase": "is0 combinational, is1/ex0 registered, ex1 two cycles",
        "valid": "valid uop with bypass slot matching the source",
        "comparison": "per-source fail/srcCancel domain matches the slot",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "resp_src_cancel_src2": {
        "group": "G-RECOVERY",
        "checkpoints": ("C-RESP-CANCEL",),
        "stimulus": "ex0FailLat1 / ldCancel / wait mapped to source 2",
        "phase": "is0 combinational, is1/ex0 registered, ex1 two cycles",
        "valid": "valid uop with bypass slot matching the source",
        "comparison": "per-source fail/srcCancel domain matches the slot",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "resp_success_const": {
        "group": "G-RECOVERY",
        "checkpoints": ("C-RESP-CANCEL",),
        "stimulus": "normal completion plus load-cancel and wait==2 variants",
        "phase": "is0/is1 constant, ex0 registered, ex1 two cycles",
        "valid": "respective stage valid",
        "comparison": "is0/is1 success 0; ex0 excludes load/wait2; ex1 load M4",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "flush_outcome": {
        "group": "G-RECOVERY",
        "checkpoints": ("C-FLUSH",),
        "stimulus": "flush on a younger uop and on an older-survivor control",
        "phase": "same-cycle priority, effect next cycle",
        "valid": "in_flush_valid with robIdx/isFormer/level",
        "comparison": "young cancelled; older survives exactly once",
        "goal": 100.0, "weight": 1, "ignore": (),
    },
    "reset_recovery": {
        "group": "G-RECOVERY",
        "checkpoints": ("C-RESET",),
        "stimulus": "async reset with in-flight uops, then release and accept",
        "phase": "async level, next rising edge after release",
        "valid": "reset asserted or just released",
        "comparison": "valid/response cleared, no writeback, recovery accepts",
        "goal": 100.0, "weight": 1, "ignore": (),
        "gap_reason": "reset-window M2 wakeup residue open "
                      "(OPEN-RESET-WAKEUP-01)",
    },
}


def validate_coverage_points() -> Dict[str, object]:
    """Check per-point goal/weight/ignore/sampling semantics and coverage.

    This is bookkeeping only: it confirms every point has legal stimulus,
    sampling phase, valid condition, comparison location and a sane goal/
    weight, and that every checkpoint is implemented by at least one point.
    """
    errors = []
    seen = set()
    covered_checkpoints = set()
    for behavior_id, group_def in GROUPS_BY_ID.items():
        for point in group_def.points:
            seen.add(point.name)
            meta = POINT_METADATA.get(point.name)
            if meta is None:
                errors.append("%s missing point metadata" % point.name)
                continue
            if meta["group"] != behavior_id:
                errors.append("%s group mismatch %s/%s"
                              % (point.name, meta["group"], behavior_id))
            for key in ("stimulus", "phase", "valid", "comparison"):
                if not meta.get(key):
                    errors.append("%s missing %s" % (point.name, key))
            goal = float(meta.get("goal", 0.0))
            if not 0.0 < goal <= 100.0:
                errors.append("%s invalid goal %r" % (point.name, goal))
            if int(meta.get("weight", 0)) < 1:
                errors.append("%s invalid weight %r"
                              % (point.name, meta.get("weight")))
            if not isinstance(meta.get("ignore", ()), (tuple, list)):
                errors.append("%s invalid ignore %r"
                              % (point.name, meta.get("ignore")))
            for checkpoint in meta.get("checkpoints", ()):
                if checkpoint not in DESIGN_CHECKPOINTS:
                    errors.append("%s unknown checkpoint %s"
                                  % (point.name, checkpoint))
                covered_checkpoints.add(checkpoint)

    orphan = [name for name in POINT_METADATA if name not in seen]
    if orphan:
        errors.append("metadata for unknown points: %s" % (orphan,))
    missing = [c for c in DESIGN_CHECKPOINTS
               if c not in covered_checkpoints]
    if missing:
        errors.append("checkpoints with no cover point: %s" % (missing,))

    return {
        "points": len(seen),
        "checkpoints_covered": len(covered_checkpoints),
        "errors": len(errors),
        "messages": errors,
    }


# ---------------------------------------------------------------------------
# Immutable observation snapshot and normalisation helpers
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Snapshot:
    """A read-only set of raw DUT observations taken at one sampling edge.

    The environment/monitor fills the fields it actually observes and leaves
    the rest at their neutral defaults.  The helpers below turn them into the
    categorical integers consumed by the cover points; they never read the DUT
    and never derive an expected value.
    """

    # G-ACCEPT
    is0_valid: bool = False
    flush_valid: bool = False
    accepted: bool = False
    back_to_back: bool = False
    bubble: bool = False
    # G-PIPE
    wait_level: int = 0
    m2_match: bool = True
    advanced_to_is1: bool = False
    advanced_to_ex0: bool = False
    stalled: bool = False
    flush_cancelled: bool = False
    rd_fail: bool = False
    src_cancel_is0: bool = False
    src_cancel_is1: bool = False
    # G-FPREAD: per source (fpRen, bypassDelay, fmaSrc3Wait)
    fp_ren: Tuple[bool, bool, bool] = (False, False, False)
    bypass_delay: Tuple[int, int, int] = (0, 0, 0)
    fma_src3_wait: int = 0
    # G-DISPATCH
    frm_all_ones: bool = False
    ex0_next_entry: bool = False
    # G-BYPASS: per source bypassSource index (0-7)
    bypass_source: Tuple[int, int, int] = (0, 0, 0)
    # G-EXEC
    fu_type: Tuple[int, int] = (0, 0)
    latency: int = 0
    fp_wen: bool = False
    fp_wb_seen: bool = False
    m2_wen: bool = False
    m4_wen: bool = False
    is_load_m4: bool = False
    ex1_load_m4_cancel: bool = False
    # G-RECOVERY
    ex0_fail_lat1: Tuple[bool, bool, bool] = (False, False, False)
    ld_cancel: Tuple[int, int, int] = (0, 0, 0)
    ex0_success: bool = False
    ex0_success_excluded: bool = False
    ex1_success: bool = False
    flush_young_cancelled: bool = False
    flush_older_survive: bool = False
    reset_active: bool = False
    reset_release_accept: bool = False
    # extra raw observations used by the normalisers below
    raw_rddata_observed: bool = False
    rob_wb_seen: bool = False


def _fp_read_hit(snapshot: Snapshot, source: int) -> int:
    ren = snapshot.fp_ren[source]
    delay_lsb = (snapshot.bypass_delay[source] >> 1) & 0x1
    if source == 2 and snapshot.fma_src3_wait != 0:
        return 2
    return 1 if (ren and delay_lsb) else 0


def normalize_accept(snapshot: Snapshot) -> Dict[str, int]:
    if snapshot.flush_valid and snapshot.is0_valid and not snapshot.accepted:
        outcome = 1
    elif snapshot.back_to_back:
        outcome = 2
    elif snapshot.bubble:
        outcome = 3
    else:
        outcome = 0
    return {
        "accept_outcome": outcome,
        "accept_flush_priority": 1 if (snapshot.flush_valid
                                       and snapshot.is0_valid) else 0,
    }


def normalize_pipe(snapshot: Snapshot) -> Dict[str, int]:
    if snapshot.fma_src3_wait == 1 and not snapshot.m2_match:
        wait = 1
    elif snapshot.fma_src3_wait == 2 and not snapshot.m2_match:
        wait = 2
    elif snapshot.advanced_to_ex0:
        wait = 3
    else:
        wait = 0

    if snapshot.flush_cancelled:
        advance = 3
    elif snapshot.stalled:
        advance = 2
    elif snapshot.advanced_to_ex0:
        advance = 1
    else:
        advance = 0

    if snapshot.src_cancel_is1:
        gate = 3
    elif snapshot.src_cancel_is0:
        gate = 2
    elif snapshot.rd_fail:
        gate = 1
    else:
        gate = 0
    return {
        "wait_stage": wait,
        "pipe_advance": advance,
        "cancel_gate": gate,
    }


def normalize_fpread(snapshot: Snapshot) -> Dict[str, int]:
    return {
        "fpread_src0": _fp_read_hit(snapshot, 0),
        "fpread_src1": _fp_read_hit(snapshot, 1),
        "fpread_src2": _fp_read_hit(snapshot, 2),
        "fpread_src2_wait": 0 if snapshot.fma_src3_wait == 0 else 1,
    }


def normalize_dispatch(snapshot: Snapshot) -> Dict[str, int]:
    return {
        "dispatch_frm": 1 if snapshot.frm_all_ones else 0,
        "dispatch_phase": 0 if snapshot.ex0_next_entry else 1,
        "dispatch_raw_rddata": 0 if snapshot.raw_rddata_observed else 1,
    }


def _slot_class(index: int) -> int:
    if index == 7:
        return 2
    if 4 <= index <= 6:
        return 1
    return 0


def normalize_bypass(snapshot: Snapshot) -> Dict[str, int]:
    result: Dict[str, int] = {}
    empty = 0
    for source in range(3):
        result["bypass_delay_src%d" % source] = (
            snapshot.bypass_delay[source] & 0x3
        )
        if not snapshot.fp_ren[source]:
            empty += 1
    if not any(snapshot.fp_ren):
        result["bypass_source_slot"] = 3
    else:
        result["bypass_source_slot"] = _slot_class(snapshot.bypass_source[2])
    if empty == 0:
        result["empty_select"] = 0
    elif empty == 1:
        result["empty_select"] = 1
    else:
        result["empty_select"] = 2
    return result


def normalize_exec(snapshot: Snapshot) -> Dict[str, int]:
    is_fmul = bool(snapshot.fu_type[0] & 0x1000) or bool(
        snapshot.fu_type[1] & 0x1000
    )
    latency = snapshot.latency & 0x3
    class_latency = (4 if is_fmul else 0) + latency

    if snapshot.fp_wb_seen and snapshot.fp_wen:
        writeback = 0
    elif (snapshot.rob_wb_seen or snapshot.fp_wb_seen) and not snapshot.fp_wen:
        writeback = 1
    else:
        writeback = 2

    if not snapshot.m2_wen:
        if snapshot.fu_type[0] & 0x4000:
            m2 = 4
        else:
            m2 = 3
    elif latency == 1:
        m2 = 0
    elif latency == 2:
        m2 = 1
    else:
        m2 = 2

    if snapshot.m4_wen:
        m4 = 0
    elif snapshot.is_load_m4:
        m4 = 1
    else:
        m4 = 2
    return {
        "exec_class_latency": class_latency,
        "exec_writeback": writeback,
        "wakeup_m2_latency": m2,
        "wakeup_m4": m4,
        "wakeup_m2_phase": 1 if snapshot.m2_wen else 0,
        "wakeup_loadm4_gate": 1 if snapshot.ex1_load_m4_cancel else 0,
    }


def _resp_cancel_code(snapshot: Snapshot, source: int) -> int:
    if snapshot.ex1_success:
        return 5
    if snapshot.ex0_success_excluded:
        return 4
    if snapshot.ld_cancel[source]:
        return 3
    if snapshot.ex0_fail_lat1[source]:
        return 1
    if snapshot.src_cancel_is0:
        return 2
    return 0


def normalize_recovery(snapshot: Snapshot) -> Dict[str, int]:
    if snapshot.ex1_success:
        success = 4
    elif snapshot.ex0_success_excluded:
        success = 3
    elif snapshot.ex0_success:
        success = 2
    elif snapshot.is0_valid:
        success = 0
    else:
        success = 1

    if snapshot.flush_young_cancelled:
        flush = 1
    elif snapshot.flush_older_survive:
        flush = 2
    else:
        flush = 0

    if snapshot.reset_active and snapshot.m2_wen:
        reset = 2
    elif snapshot.reset_active:
        reset = 0
    elif snapshot.reset_release_accept:
        reset = 1
    else:
        reset = 0

    return {
        "resp_rd_fail": 1 if snapshot.rd_fail else 0,
        "resp_src_cancel_src0": _resp_cancel_code(snapshot, 0),
        "resp_src_cancel_src1": _resp_cancel_code(snapshot, 1),
        "resp_src_cancel_src2": _resp_cancel_code(snapshot, 2),
        "resp_success_const": success,
        "flush_outcome": flush,
        "reset_recovery": reset,
    }


NORMALIZERS = {
    "G-ACCEPT": normalize_accept,
    "G-PIPE": normalize_pipe,
    "G-FPREAD": normalize_fpread,
    "G-DISPATCH": normalize_dispatch,
    "G-BYPASS": normalize_bypass,
    "G-EXEC": normalize_exec,
    "G-RECOVERY": normalize_recovery,
}


def sample_snapshot(snapshot: Snapshot, groups=None) -> Dict[str, Dict[str, int]]:
    """Return normalised cover-point fields for the requested behavior groups.

    This is the sampling interface the environment/monitor calls on the same
    consumed snapshot it compares.  It only normalises observations; it does
    not compute or assert a correct DUT response.
    """
    selected = tuple(GROUPS_BY_ID) if groups is None else tuple(groups)
    result: Dict[str, Dict[str, int]] = {}
    for behavior_id in selected:
        if behavior_id not in NORMALIZERS:
            raise KeyError("unknown behavior group: %r" % (behavior_id,))
        result[behavior_id] = NORMALIZERS[behavior_id](snapshot)
    return result


def build_selfcheck_group():
    """Instantiate the auxiliary self-check group with capture disabled."""
    return SELFCHECK_ADAPTER.instantiate(
        "falu.issue.selfcheck.adapter", capture=False
    )


def validate_traceability() -> Dict[str, int]:
    """Mechanical consistency check of the coverage definitions.

    Confirms every declared group, requirement, checkpoint and coverage goal is
    known and that every behavior family is covered.  This only proves the
    bookkeeping is complete; it does not prove any bin, oracle or result.
    """
    errors = []
    if tuple(GROUPS_BY_ID) != DESIGN_BEHAVIOR_GROUPS:
        errors.append("behavior group set/order mismatch")

    for behavior_id, meta in GROUP_METADATA.items():
        for requirement in meta["requirements"]:
            if requirement not in DESIGN_REQUIREMENTS:
                errors.append("%s unknown requirement %s"
                              % (behavior_id, requirement))
        for checkpoint in meta["checkpoints"]:
            if checkpoint not in DESIGN_CHECKPOINTS:
                errors.append("%s unknown checkpoint %s"
                              % (behavior_id, checkpoint))
        for goal in meta["goals"]:
            if goal not in COVERAGE_GOALS:
                errors.append("%s unknown coverage goal %s"
                              % (behavior_id, goal))
        if not meta["observation"]:
            errors.append("%s missing observation object" % behavior_id)

    covered_requirements = set()
    covered_checkpoints = set()
    covered_goals = set()
    for meta in GROUP_METADATA.values():
        covered_requirements.update(meta["requirements"])
        covered_checkpoints.update(meta["checkpoints"])
        covered_goals.update(meta["goals"])

    missing_requirements = [r for r in DESIGN_REQUIREMENTS
                            if r not in covered_requirements]
    missing_goals = [g for g in COVERAGE_GOALS if g not in covered_goals]
    if missing_requirements:
        errors.append("uncovered requirements: %s" % (missing_requirements,))
    if missing_goals:
        errors.append("uncovered goals: %s" % (missing_goals,))

    return {
        "groups": len(COVERAGE_GROUPS),
        "requirements_covered": len(covered_requirements),
        "checkpoints_covered": len(covered_checkpoints),
        "goals_covered": len(covered_goals),
        "errors": len(errors),
        "messages": errors,
    }


# ---------------------------------------------------------------------------
# Explicit checkpoint -> coverage implementation registry
# ---------------------------------------------------------------------------

def _point_names(group_def) -> Tuple[str, ...]:
    return tuple(point.name for point in group_def.points)


def _build_checkpoint_registry() -> Dict[str, Dict[str, object]]:
    registry: Dict[str, Dict[str, object]] = {}
    for behavior_id, meta in GROUP_METADATA.items():
        group_def = meta["group"]
        points = _point_names(group_def)
        for checkpoint in meta["checkpoints"]:
            entry = registry.setdefault(
                checkpoint,
                {
                    "checkpoint": checkpoint,
                    "behavior_group": behavior_id,
                    "group": group_def.name,
                    "cover_points": [],
                    "sampling_entry": "CoverageSampler.sample",
                    "sampling_phase": (
                        "monitor snapshot on the rising edge after all "
                        "channel values are captured in the same cycle"
                    ),
                    "comparison_location": "checker.py / tests (later stage)",
                    "status": "connected",
                },
            )
            for point in points:
                if point not in entry["cover_points"]:
                    entry["cover_points"].append(point)
    return registry


# Registry keyed by design checkpoint id.  A cover group being connected here
# is not evidence that a bin was hit, that a field was compared, or that the
# behavior is correct.
COVERAGE_CHECKS: Dict[str, Dict[str, object]] = _build_checkpoint_registry()
coverage_checks = COVERAGE_CHECKS
CHECKPOINT_COVERAGE = COVERAGE_CHECKS

# Groups whose normalized fields can alternatively be bound directly to clocked
# signal sources; all groups still support transaction-snapshot sampling.
DIRECT_BIND_GROUPS = ("G-FPREAD", "G-DISPATCH")


class CoverageSampler:
    """Instantiate official groups and sample them from a consumed snapshot.

    The monitor computes :class:`Snapshot` after taking all channel values in
    the same cycle and calls :meth:`sample` on the same consumption path where
    it updates comparison state.  Groups are registered with the shared
    ``Execution`` through :meth:`execution` so Toffee owns their lifecycle.
    """

    def __init__(self, capture=True):
        self.groups = {
            behavior_id: group_def.instantiate(
                group_def.name, capture=capture
            )
            for behavior_id, group_def in GROUPS_BY_ID.items()
        }

    def sample(self, snapshot: Snapshot, behavior_ids=None):
        fields = sample_snapshot(snapshot, behavior_ids)
        for behavior_id, values in fields.items():
            self.groups[behavior_id].sample(values)
        return fields

    def execution(self, backend) -> Execution:
        return Execution(backend, coverage=tuple(self.groups.values()))

    def report(self) -> Dict[str, Dict[str, object]]:
        return {
            behavior_id: group.report()
            for behavior_id, group in self.groups.items()
        }

    def reset(self) -> None:
        for group in self.groups.values():
            group.reset()


def build_execution(backend, clock=None, direct_fields=None, capture=True):
    """Create the shared ``Execution`` holding every official coverage group.

    ``direct_fields`` optionally maps a behavior group id to the field signal
    sources bound at ``RisingEdge(clock)``.  Groups without a direct binding are
    sampled by :class:`CoverageSampler` from transaction snapshots instead.
    """
    groups = []
    for behavior_id, group_def in GROUPS_BY_ID.items():
        group = group_def.instantiate(group_def.name, capture=capture)
        if direct_fields and behavior_id in direct_fields:
            if clock is None:
                raise ValueError(
                    "clock is required to bind %s" % behavior_id
                )
            group.bind(
                trigger=RisingEdge(clock),
                fields=dict(direct_fields[behavior_id]),
                strategy="auto",
            )
        groups.append(group)
    return Execution(backend, coverage=tuple(groups)), tuple(groups)


__all__ = [
    "DESIGN_REQUIREMENTS",
    "DESIGN_BEHAVIOR_GROUPS",
    "DESIGN_CHECKPOINTS",
    "COVERAGE_GOALS",
    "COVERAGE_GROUPS",
    "COVER_GROUPS",
    "GROUPS_BY_ID",
    "SELFCHECK_GROUPS",
    "GROUP_METADATA",
    "POINT_METADATA",
    "validate_coverage_points",
    "COVERAGE_CHECKS",
    "coverage_checks",
    "CHECKPOINT_COVERAGE",
    "DIRECT_BIND_GROUPS",
    "CoverageSampler",
    "build_execution",
    "Snapshot",
    "NORMALIZERS",
    "normalize_accept",
    "normalize_pipe",
    "normalize_fpread",
    "normalize_dispatch",
    "normalize_bypass",
    "normalize_exec",
    "normalize_recovery",
    "sample_snapshot",
    "build_selfcheck_group",
    "validate_traceability",
]
