"""Functional coverage model for the IssuePipeFaluFmulFdiv unit test.

Sources (read-only, frozen at task start):
    * ``ut_project/docs/spec/design/IssuePipeFaluFmulFdiv.md``
      (``behavior_groups`` G-*, ``checkpoints`` C-*)
    * ``ut_project/docs/spec/verification/IssuePipeFaluFmulFdiv.md``
      (``behavior_matrix`` / ``scenarios`` S-*)

Traceability rule: every ``CoverPointDef.description`` carries the checkpoint
ID and the scenario IDs it observes.  ``CoverGroupDef.description`` carries the
behavior group and requirement.  This keeps checkpoint -> scenario -> coverage
item linkable without a second plan document.

Sampling contract:
    * Formal groups (``capture=True``) are sampled by the environment Monitor
      from one clock-edge snapshot.  The Monitor classifies identity / result
      domain into the integer field codes declared here before calling
      :meth:`CoverageModel.sample`.  The driven ``issue0.req`` value for the
      sampled edge is passed explicitly because the single-cycle driver restores
      the idle input before the post-edge snapshot is taken.
    * The auxiliary ``signal_edge`` group uses ``bind(trigger=RisingEdge(clock),
      fields=...)`` on real exported pins and is registered with
      ``Execution(coverage=[...])``.  It is ``capture=False`` so it never enters
      the published functional coverage; it is a local alignment self-check.
    * ``CoverageModel.self_check`` is a ``capture=False`` local assertion sink.

Reachability rule (stage 15):
    ``is0``/``is1`` stage valid and payload have no exported port (design
    OP-01/OP-02/OP-13), so a functional bin that observes them directly is not
    reachable on real pins.  The previous model also crossed mutually-exclusive
    per-cycle categories (for example ``no_entry`` x ``continuous``), producing
    cartesian combinations a legal single snapshot can never reach.  This model
    keeps only bins/crosses that a confirmed legal stimulus can actually drive
    and that the stage-15 tests exercise; the removed items stay tracked as the
    design-spec gaps OP-01/OP-02/OP-13, OPEN-FDIV-LAT-01, OPEN-FLUSH-SEM-01 and
    OPEN-FP-DATA-01, not as fake hits or lowered goals.

Open items never become fake hits:
    * ``OPEN-FDIV-LAT-01`` (exact FDIV completion cycle) is observed only in
      ``FDIV_LATENCY_OBS`` with ``capture=False``.
    * ``OPEN-FLUSH-SEM-01`` (level/isFormer same-robIdx boundary) is observed
      only in ``FLUSH_BOUNDARY_OBS`` with ``capture=False``.
    * ``OPEN-FP-DATA-01`` (numeric FP data / fflags oracle) is observed only in
      ``FP_DATA_OBS`` with ``capture=False``; no formal fflags value bin exists.
    * ``OP-14`` (``src12Rev`` swap semantics) is observed only in
      ``SRC12REV_OBS`` with ``capture=False``.

This module defines definitions and sampling interfaces only.  It does not
drive the DUT, compare results, or claim that any bin was hit.

Bin / cross scope rationale:
    * Every formal bin is a legal, attainable observation class.  Violation
      classes (duplicate completion, identity mismatch, late/equal ahead
      wakeup, fail+success together, writeback on cancel) are asserted by the
      checker, not encoded as coverage bins, so a 100% goal stays meaningful.
    * Only the bypass ``delay x source`` cross is kept: both axes are independently
      controllable in confirmed legal stimulus and are exercised by the directed
      bypass matrix.  Other proposed crosses mixed per-cycle categories that a
      single legal snapshot cannot reach and were dropped with that basis.
    * All points/crosses keep the default goal=100.0, weight=1 and no ignore
      bins.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    CrossDef,
    Execution,
    RisingEdge,
)

DUT = "IssuePipeFaluFmulFdiv"

# Exact design checkpoint IDs and the coverage group that observes each one.
CHECKPOINT_TO_GROUP: Mapping[str, str] = {
    "C-ENTRY": "entry",
    "C-PIPE": "pipe",
    "C-BYPASS": "bypass",
    "C-RDADDR": "rdaddr",
    "C-WAKEUP": "wakeup",
    "C-FDIV-BUSY": "fdiv_busy",
    "C-FDIV-COMPLETE": "fdiv_complete",
    "C-RESPONSE": "response",
    "C-SRC-CANCEL": "cancel",
    "C-FLUSH": "flush",
    "C-FLUSH-BOUNDARY": "flush_boundary_obs",
    "C-RESET": "reset",
    "C-SRC12REV": "src12rev_obs",
}

# ---------------------------------------------------------------------------
# Field code declarations shared with the environment Monitor.
# Keep these integers stable: coverage bins below refer to them.
# ---------------------------------------------------------------------------

ENTRY_NONE, ENTRY_ACCEPTED, ENTRY_FLUSH_HIT = 0, 1, 2
ENTRY_IDLE, ENTRY_SINGLE, ENTRY_CONTINUOUS, ENTRY_STALL = 0, 1, 2, 3
EAP_ACCEPTED_SINGLE, EAP_ACCEPTED_CONTINUOUS, EAP_FLUSH_SINGLE = 0, 1, 2
EAP_NONE_IDLE, EAP_NONE_STALL = 3, 4

EX0_IDLE, EX0_VALID = 0, 1
FRM_NONE, FRM_STATIC, FRM_DYNAMIC = 0, 1, 2
WB_NONE, WB_FIXED, WB_FDIV = 0, 1, 2

DELAY_ZERO, DELAY_ONE, DELAY_HIGH = 0, 1, 2

RDADDR_NONE, RDADDR_CH0, RDADDR_CH1, RDADDR_CH2, RDADDR_MULTI = 0, 1, 2, 3, 4
GATE_NONE, GATE_FPREN0, GATE_DELAY_LOW, GATE_FMA_SRC3 = 0, 1, 2, 3

M2_NONE, M2_IS0_LAT1, M2_IS1_LAT2, M2_EX0_LAT3, M2_NONFIXED = 0, 1, 2, 3, 4
M4_NONE, M4_FMA, M4_FMUL = 0, 1, 2
BUSY_TABLE_EMPTY0, BUSY_TABLE_EMPTY1 = 0, 1
WAKEUP_CANCEL_NONE, WAKEUP_CANCEL_EX1_LOADM4 = 0, 1

FDIV_RESULT_NONE, FDIV_RESULT_BUSY_FAIL, FDIV_RESULT_CLEAN_SUCCESS = 0, 1, 2
DISPATCH_NONE, DISPATCH_FDIV, DISPATCH_FALU, DISPATCH_FMUL = 0, 1, 2, 3

COMPLETION_NONE, COMPLETION_FDIV, COMPLETION_OTHER = 0, 1, 2
IDENTITY_NOT_APPLICABLE, IDENTITY_MATCH = 0, 1

RESP_NONE, RESP_FAIL, RESP_SUCCESS, RESP_SRC_CANCEL = 0, 1, 2, 3

CANCEL_LANE_NONE, CANCEL_LANE0, CANCEL_LANE1, CANCEL_LANE2, CANCEL_LANE_MULTI = 0, 1, 2, 3, 4
CANCEL_KIND_NONE, CANCEL_KIND_LD_MATCH, CANCEL_KIND_SRC3, CANCEL_KIND_LOADM4 = 0, 1, 2, 3

FLUSH_TARGET_NONE, FLUSH_TARGET_ENTRY, FLUSH_TARGET_STAGE, FLUSH_TARGET_FDIV = 0, 1, 2, 3
FLUSH_LEVEL_NONE, FLUSH_LEVEL0, FLUSH_LEVEL1 = 0, 1, 2

RESET_PHASE_NONE, RESET_PHASE_IDLE, RESET_PHASE_INFLIGHT = 0, 1, 2
POST_RESET_NONE, POST_RESET_REPLAYED = 0, 1

# ---------------------------------------------------------------------------
# Formal cover groups (capture=True, published functional coverage).
# ---------------------------------------------------------------------------

ENTRY_GROUP = CoverGroupDef(
    "entry",
    (
        CoverPointDef(
            "entry_action",
            {
                "no_entry": Bin.values(ENTRY_NONE),
                "accepted": Bin.values(ENTRY_ACCEPTED),
                "flush_same_cycle": Bin.values(ENTRY_FLUSH_HIT),
            },
            description=(
                "C-ENTRY; S-ENTRY-CONT,S-ENTRY-SINGLE,S-ENTRY-FLUSH-SAME; "
                "driven issue0.req at the sampled clock edge; comparator=entry_accounting"
            ),
        ),
        CoverPointDef(
            "entry_valid_pattern",
            {
                "idle": Bin.values(ENTRY_IDLE),
                "single": Bin.values(ENTRY_SINGLE),
                "continuous": Bin.values(ENTRY_CONTINUOUS),
                "stall": Bin.values(ENTRY_STALL),
            },
            description=(
                "C-ENTRY,C-PIPE; S-ENTRY-SINGLE,S-ENTRY-CONT,S-PIPE-STALL; "
                "driven valid vs previous edge; comparator=history_accounting"
            ),
        ),
        CoverPointDef(
            "entry_action_pattern",
            {
                "accepted_single": Bin.values(EAP_ACCEPTED_SINGLE),
                "accepted_continuous": Bin.values(EAP_ACCEPTED_CONTINUOUS),
                "flush_single": Bin.values(EAP_FLUSH_SINGLE),
                "none_idle": Bin.values(EAP_NONE_IDLE),
                "none_stall": Bin.values(EAP_NONE_STALL),
            },
            description=(
                "C-ENTRY; S-ENTRY-SINGLE,S-ENTRY-CONT,S-ENTRY-FLUSH-SAME,S-PIPE-STALL; "
                "only the reachable action x pattern pairs; comparator=entry_accounting"
            ),
        ),
    ),
    description="G-ENTRY R-ENTRY-ACCEPT C-ENTRY",
)

PIPE_GROUP = CoverGroupDef(
    "pipe",
    (
        CoverPointDef(
            "ex0_stage",
            {"idle": Bin.values(EX0_IDLE), "valid": Bin.values(EX0_VALID)},
            description=(
                "C-PIPE; S-ENTRY-CONT,S-PIPE-CONT-FRM,S-PIPE-STALL; "
                "out_ex0_valid on clock rising edge; comparator=stage_advance"
            ),
        ),
        CoverPointDef(
            "frm_mode",
            {
                "not_active": Bin.values(FRM_NONE),
                "static": Bin.values(FRM_STATIC),
                "dynamic_111": Bin.values(FRM_DYNAMIC),
            },
            description=(
                "C-PIPE; S-PIPE-CONT-FRM,S-PIPE-DYN-FRM; "
                "ex0.observe ctrl_frm when ex0 valid; comparator=frm_oracle"
            ),
        ),
        CoverPointDef(
            "wb_latency_class",
            {
                "no_writeback": Bin.values(WB_NONE),
                "fixed": Bin.values(WB_FIXED),
                "fdiv_multicycle": Bin.values(WB_FDIV),
            },
            description=(
                "C-PIPE; S-PIPE-WB-ORDER,S-FDIV-COMPLETE-ID; "
                "wb event class on clock rising edge; comparator=writeback_order"
            ),
        ),
    ),
    description="G-PIPE R-PIPE-ADVANCE C-PIPE",
)

BYPASS_GROUP = CoverGroupDef(
    "bypass",
    (
        CoverPointDef(
            "bypass_delay",
            {
                "delay0": Bin.values(DELAY_ZERO),
                "delay1": Bin.values(DELAY_ONE),
                "delay_high": Bin.values(DELAY_HIGH),
            },
            description=(
                "C-BYPASS; S-BYPASS-D0,S-BYPASS-D1,S-BYPASS-HIGH; "
                "ex0.observe bypassCtrl on clock rising edge; comparator=bypass_oracle"
            ),
        ),
        CoverPointDef(
            "bypass_source",
            {f"source{i}": Bin.values(i) for i in range(8)},
            description=(
                "C-BYPASS; S-BYPASS-SRCSEL; source 4/5/6 are load sources, "
                "source 7 aliases lane0; comparator=bypass_lane_table"
            ),
        ),
        CoverPointDef(
            "fp_ren",
            {"fp_ren0": Bin.values(0), "fp_ren1": Bin.values(1)},
            description=(
                "C-BYPASS; S-BYPASS-FPREN0; "
                "ex0.observe bits_bypassCtrl_fpRen on clock rising edge; "
                "comparator=bypass_oracle"
            ),
        ),
    ),
    crosses=(CrossDef("delay_x_source", ("bypass_delay", "bypass_source")),),
    description="G-BYPASS R-BYPASS-SELECT C-BYPASS",
)

RDADDR_GROUP = CoverGroupDef(
    "rdaddr",
    (
        CoverPointDef(
            "rdaddr_ren",
            {"ren0": Bin.values(0), "ren1": Bin.values(1)},
            description=(
                "C-RDADDR; S-RDADDR-REQ,S-RDADDR-GATE; "
                "rdAddr.is0 ren on clock rising edge; comparator=rdaddr_gate_oracle"
            ),
        ),
        CoverPointDef(
            "rdaddr_channel",
            {
                "none": Bin.values(RDADDR_NONE),
                "channel0": Bin.values(RDADDR_CH0),
                "channel1": Bin.values(RDADDR_CH1),
                "channel2": Bin.values(RDADDR_CH2),
                "multi_channel": Bin.values(RDADDR_MULTI),
            },
            description=(
                "C-RDADDR; S-RDADDR-REQ,S-RDADDR-GATE; "
                "rdAddr.is0[2:0] on clock rising edge; comparator=rdaddr_identity"
            ),
        ),
        CoverPointDef(
            "rdaddr_gate_reason",
            {
                "no_gate": Bin.values(GATE_NONE),
                "fp_ren_zero": Bin.values(GATE_FPREN0),
                "delay_low": Bin.values(GATE_DELAY_LOW),
                "fma_src3_wait": Bin.values(GATE_FMA_SRC3),
            },
            description=(
                "C-RDADDR; S-RDADDR-GATE; "
                "gated channel cause on the is1 request; comparator=rdaddr_gate_oracle"
            ),
        ),
    ),
    description="G-RDADDR R-RDADDR C-RDADDR",
)

WAKEUP_GROUP = CoverGroupDef(
    "wakeup",
    (
        CoverPointDef(
            "m2_source",
            {
                "none": Bin.values(M2_NONE),
                "is0_latency1": Bin.values(M2_IS0_LAT1),
                "is1_latency2": Bin.values(M2_IS1_LAT2),
                "ex0_latency3": Bin.values(M2_EX0_LAT3),
                "non_fixed": Bin.values(M2_NONFIXED),
            },
            description=(
                "C-WAKEUP; S-WAKEUP-FIXED,S-WAKEUP-NONFIXED; "
                "wakeup.m2Out source on clock rising edge; comparator=wakeup_source_oracle"
            ),
        ),
        CoverPointDef(
            "m4_source",
            {
                "none": Bin.values(M4_NONE),
                "fma_m4": Bin.values(M4_FMA),
                "fmul_m4": Bin.values(M4_FMUL),
            },
            description=(
                "C-WAKEUP; S-WAKEUP-FMA-M4,S-WAKEUP-FMUL-M4; "
                "wakeup.m4Out source on clock rising edge; comparator=wakeup_source_oracle"
            ),
        ),
        CoverPointDef(
            "wakeup_busy_gate",
            {
                "busy_table_empty0": Bin.values(BUSY_TABLE_EMPTY0),
                "busy_table_empty1": Bin.values(BUSY_TABLE_EMPTY1),
            },
            description=(
                "C-WAKEUP; S-WAKEUP-NONFIXED; "
                "in_busyTableEmpty on clock rising edge; comparator=wakeup_gate_oracle"
            ),
        ),
        CoverPointDef(
            "wakeup_cancel",
            {
                "no_cancel": Bin.values(WAKEUP_CANCEL_NONE),
                "ex1_loadm4_cancel": Bin.values(WAKEUP_CANCEL_EX1_LOADM4),
            },
            description=(
                "C-WAKEUP; S-WAKEUP-CANCEL; "
                "ex1 loadM4 cancel surface on clock rising edge; comparator=m2_cancel_suppression"
            ),
        ),
    ),
    description="G-WAKEUP R-WAKEUP-M2M4 C-WAKEUP",
)

FDIV_BUSY_GROUP = CoverGroupDef(
    "fdiv_busy",
    (
        CoverPointDef(
            "fdiv_ex0_result",
            {
                "none": Bin.values(FDIV_RESULT_NONE),
                "busy_fail": Bin.values(FDIV_RESULT_BUSY_FAIL),
                "clean_success": Bin.values(FDIV_RESULT_CLEAN_SUCCESS),
            },
            description=(
                "C-FDIV-BUSY; S-FDIV-BUSY-WAIT; resp.ex0 on clock rising edge; "
                "comparator=fdiv_busy_oracle"
            ),
        ),
        CoverPointDef(
            "dispatch_path",
            {
                "none": Bin.values(DISPATCH_NONE),
                "fdiv": Bin.values(DISPATCH_FDIV),
                "falu": Bin.values(DISPATCH_FALU),
                "fmul": Bin.values(DISPATCH_FMUL),
            },
            description=(
                "C-FDIV-BUSY; S-FDIV-BUSY-WAIT; ex0 fuType path on clock rising edge; "
                "comparator=falu_fmul_isolation"
            ),
        ),
    ),
    description="G-FDIV-BUSY R-FDIV-BUSY C-FDIV-BUSY (FALU/FMUL isolation)",
)

FDIV_COMPLETE_GROUP = CoverGroupDef(
    "fdiv_complete",
    (
        CoverPointDef(
            "completion_kind",
            {
                "none": Bin.values(COMPLETION_NONE),
                "fdiv_completion": Bin.values(COMPLETION_FDIV),
                "other_writeback": Bin.values(COMPLETION_OTHER),
            },
            description=(
                "C-FDIV-COMPLETE; S-FDIV-COMPLETE-ID; wb completion class on clock "
                "rising edge; comparator=completion_once_per_start; duplicate "
                "completion is a checker violation (exact cycle is OPEN-FDIV-LAT-01)"
            ),
        ),
        CoverPointDef(
            "fdiv_identity",
            {
                "not_applicable": Bin.values(IDENTITY_NOT_APPLICABLE),
                "robidx_pdest_match": Bin.values(IDENTITY_MATCH),
            },
            description=(
                "C-FDIV-COMPLETE; S-FDIV-COMPLETE-ID; FDIV wb.robOut/wb.fpOut identity "
                "on clock rising edge; comparator=completion_identity; mismatched "
                "identity is a checker violation, not a coverage bin"
            ),
        ),
    ),
    description="G-FDIV-COMPLETE R-FDIV-COMPLETE C-FDIV-COMPLETE (open latency)",
)

RESPONSE_GROUP = CoverGroupDef(
    "response",
    (
        CoverPointDef(
            "is0_response",
            {
                "none": Bin.values(RESP_NONE),
                "fail": Bin.values(RESP_FAIL),
                "src_cancel": Bin.values(RESP_SRC_CANCEL),
            },
            description=(
                "C-RESPONSE; S-RESP-SUCCESS0,S-CANCEL-SRC3; resp.is0 on clock rising "
                "edge; success is structurally 0 and asserted by checker, not a bin"
            ),
        ),
        CoverPointDef(
            "is1_response",
            {
                "none": Bin.values(RESP_NONE),
                "src_cancel": Bin.values(RESP_SRC_CANCEL),
            },
            description=(
                "C-RESPONSE; S-CANCEL-LD-MATCH,S-CANCEL-SRC3,S-CANCEL-MULTI; resp.is1 "
                "on clock rising edge; is1 fail always accompanies srcCancel"
            ),
        ),
        CoverPointDef(
            "ex0_response",
            {
                "none": Bin.values(RESP_NONE),
                "fail": Bin.values(RESP_FAIL),
                "success": Bin.values(RESP_SUCCESS),
                "src_cancel": Bin.values(RESP_SRC_CANCEL),
            },
            description=(
                "C-RESPONSE; S-RESP-EXCL,S-RESP-SUCCESS0,S-FDIV-BUSY-WAIT,S-CANCEL-LOADM4; "
                "resp.ex0 on clock rising edge; comparator=fail_success_exclusive"
            ),
        ),
        CoverPointDef(
            "ex1_response",
            {
                "none": Bin.values(RESP_NONE),
                "src_cancel": Bin.values(RESP_SRC_CANCEL),
            },
            description=(
                "C-RESPONSE; S-CANCEL-LOADM4,S-WAKEUP-CANCEL; resp.ex1 on clock rising "
                "edge; ex1 fail always accompanies srcCancel (lane2 loadM4)"
            ),
        ),
        CoverPointDef(
            "fail_lat1",
            {"not_asserted": Bin.values(0), "asserted": Bin.values(1)},
            description=(
                "C-RESPONSE; S-RESP-LAT1; resp.failLat1Next on clock rising edge; "
                "comparator=fail_lat1_oracle"
            ),
        ),
    ),
    description="G-RESP R-RESPONSE C-RESPONSE",
)

CANCEL_GROUP = CoverGroupDef(
    "cancel",
    (
        CoverPointDef(
            "cancel_lane",
            {
                "none": Bin.values(CANCEL_LANE_NONE),
                "lane0": Bin.values(CANCEL_LANE0),
                "lane1": Bin.values(CANCEL_LANE1),
                "lane2": Bin.values(CANCEL_LANE2),
                "multi_lane": Bin.values(CANCEL_LANE_MULTI),
            },
            description=(
                "C-SRC-CANCEL; S-CANCEL-LD-MATCH,S-CANCEL-SRC3,S-CANCEL-MULTI; "
                "resp srcCancel lanes on clock rising edge; comparator=cancel_lane_oracle"
            ),
        ),
        CoverPointDef(
            "cancel_kind",
            {
                "none": Bin.values(CANCEL_KIND_NONE),
                "ld_match": Bin.values(CANCEL_KIND_LD_MATCH),
                "fma_src3": Bin.values(CANCEL_KIND_SRC3),
                "loadm4": Bin.values(CANCEL_KIND_LOADM4),
            },
            description=(
                "C-SRC-CANCEL; S-CANCEL-LD-MATCH,S-CANCEL-SRC3,S-CANCEL-LOADM4; "
                "cancel classification on clock rising edge; comparator=cancel_kind_oracle"
            ),
        ),
    ),
    description="G-CANCEL R-SRC-CANCEL C-SRC-CANCEL",
)

# S-FLUSH-YOUNGER (age-wrap: younger cancelled, older survives) and
# S-FLUSH-COMPETE (same-cycle flush beats completion) are proven by the directed
# functional tests through no-writeback/no-wakeup absence and the ex0 no-advance
# check, not by a dedicated positive bin (the cancelled event leaves no port
# signal to count).  They remain required scenarios; this note keeps the
# coverage-model traceability link explicit without fabricating a hit.
FLUSH_GROUP = CoverGroupDef(
    "flush",
    (
        CoverPointDef(
            "flush_target",
            {
                "none": Bin.values(FLUSH_TARGET_NONE),
                "entry": Bin.values(FLUSH_TARGET_ENTRY),
                "pipeline_stage": Bin.values(FLUSH_TARGET_STAGE),
                "fdiv": Bin.values(FLUSH_TARGET_FDIV),
            },
            description=(
                "C-FLUSH; S-FLUSH-ENTRY,S-FLUSH-STAGES,S-FLUSH-FDIV; flush hit point on "
                "clock rising edge; comparator=flush_target_oracle"
            ),
        ),
        CoverPointDef(
            "flush_level",
            {
                "not_active": Bin.values(FLUSH_LEVEL_NONE),
                "level0": Bin.values(FLUSH_LEVEL0),
                "level1": Bin.values(FLUSH_LEVEL1),
            },
            description=(
                "C-FLUSH; S-FLUSH-STAGES,S-FLUSH-FDIV; in_flush level on clock rising "
                "edge; comparator=flush_target_oracle (outcome is verified by the "
                "no-writeback/no-wakeup checks; same-cycle priority is OPEN-FLUSH-SEM-01)"
            ),
        ),
    ),
    description="G-FLUSH R-FLUSH C-FLUSH",
)

RESET_GROUP = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset_phase",
            {
                "none": Bin.values(RESET_PHASE_NONE),
                "idle": Bin.values(RESET_PHASE_IDLE),
                "inflight": Bin.values(RESET_PHASE_INFLIGHT),
            },
            description=(
                "C-RESET; S-RESET-IDLE,S-RESET-INFLIGHT; reset phase on clock rising "
                "edge; comparator=reset_clear_oracle"
            ),
        ),
        CoverPointDef(
            "post_reset_first",
            {
                "none": Bin.values(POST_RESET_NONE),
                "replayed": Bin.values(POST_RESET_REPLAYED),
            },
            description=(
                "C-RESET; S-RESET-IDLE,S-RESET-INFLIGHT; first uop after release on "
                "clock rising edge; comparator=reset_replay_oracle"
            ),
        ),
    ),
    description="G-RESET R-RESET C-RESET",
)

FORMAL_DEFINITIONS: Mapping[str, CoverGroupDef] = {
    "entry": ENTRY_GROUP,
    "pipe": PIPE_GROUP,
    "bypass": BYPASS_GROUP,
    "rdaddr": RDADDR_GROUP,
    "wakeup": WAKEUP_GROUP,
    "fdiv_busy": FDIV_BUSY_GROUP,
    "fdiv_complete": FDIV_COMPLETE_GROUP,
    "response": RESPONSE_GROUP,
    "cancel": CANCEL_GROUP,
    "flush": FLUSH_GROUP,
    "reset": RESET_GROUP,
}

FORMAL_GROUP_DEFS: tuple[CoverGroupDef, ...] = tuple(FORMAL_DEFINITIONS.values())

# Point names per formal family; used to filter one Monitor snapshot.
FORMAL_FIELDS: Mapping[str, tuple[str, ...]] = {
    "entry": ("entry_action", "entry_valid_pattern", "entry_action_pattern"),
    "pipe": ("ex0_stage", "frm_mode", "wb_latency_class"),
    "bypass": ("bypass_delay", "bypass_source", "fp_ren"),
    "rdaddr": ("rdaddr_ren", "rdaddr_channel", "rdaddr_gate_reason"),
    "wakeup": ("m2_source", "m4_source", "wakeup_busy_gate", "wakeup_cancel"),
    "fdiv_busy": ("fdiv_ex0_result", "dispatch_path"),
    "fdiv_complete": ("completion_kind", "fdiv_identity"),
    "response": ("is0_response", "is1_response", "ex0_response", "ex1_response", "fail_lat1"),
    "cancel": ("cancel_lane", "cancel_kind"),
    "flush": ("flush_target", "flush_level"),
    "reset": ("reset_phase", "post_reset_first"),
}

# ---------------------------------------------------------------------------
# Open / unproven observation groups (capture=False, never published).
# ---------------------------------------------------------------------------

FLUSH_BOUNDARY_OBS = CoverGroupDef(
    "flush_boundary_obs",
    (
        CoverPointDef(
            "same_rob_level",
            {
                "not_same_rob": Bin.values(0),
                "level0_same_rob": Bin.values(1),
                "level1_same_rob": Bin.values(2),
            },
            description=(
                "GAP C-FLUSH-BOUNDARY; S-FLUSH-BOUNDARY deferred; "
                "OPEN-FLUSH-SEM-01 observation only, no PASS"
            ),
        ),
        CoverPointDef(
            "former_nonformer_outcome",
            {
                "not_applicable": Bin.values(0),
                "former_only": Bin.values(1),
                "nonformer_only": Bin.values(2),
                "both": Bin.values(3),
            },
            description=(
                "GAP C-FLUSH-BOUNDARY; S-FLUSH-BOUNDARY deferred; "
                "OPEN-FLUSH-SEM-01 observation only, no PASS"
            ),
        ),
    ),
    description="GAP G-FLUSH C-FLUSH-BOUNDARY OPEN-FLUSH-SEM-01",
)

SRC12REV_OBS = CoverGroupDef(
    "src12rev_obs",
    (
        CoverPointDef(
            "src12rev_control",
            {"rev0": Bin.values(0), "rev1": Bin.values(1)},
            description=(
                "GAP C-SRC12REV; S-SRC12REV-PAIR deferred; OP-14 observation only, no PASS"
            ),
        ),
        CoverPointDef(
            "swap_pair_result",
            {
                "not_observed": Bin.values(0),
                "retained_order": Bin.values(1),
                "swapped_order": Bin.values(2),
                "undecided_without_oracle": Bin.values(3),
            },
            description=(
                "GAP C-SRC12REV; S-SRC12REV-PAIR deferred; OP-14 plus "
                "OPEN-FP-DATA-01 oracle gap, no PASS"
            ),
        ),
    ),
    description="GAP G-SRC12REV C-SRC12REV OP-14 inferred",
)

FDIV_LATENCY_OBS = CoverGroupDef(
    "fdiv_latency_obs",
    (
        CoverPointDef(
            "completion_gap_bucket",
            {
                "not_observed": Bin.values(0),
                "gap_1_to_8": Bin.values(1),
                "gap_9_to_16": Bin.values(2),
                "gap_17_to_32": Bin.values(3),
                "gap_over_32": Bin.values(4),
            },
            description=(
                "GAP C-FDIV-COMPLETE; S-FDIV-COMPLETE-ID residual; "
                "OPEN-FDIV-LAT-01 observation only, no absolute cycle assertion"
            ),
        ),
        CoverPointDef(
            "ahead_gap_bucket",
            {
                "not_observed": Bin.values(0),
                "exact_three": Bin.values(1),
                "not_three": Bin.values(2),
            },
            description=(
                "GAP C-FDIV-COMPLETE; S-FDIV-AHEAD-WAKEUP residual; "
                "OPEN-FDIV-LAT-01 observation only, no PASS"
            ),
        ),
    ),
    description="GAP G-FDIV-COMPLETE OPEN-FDIV-LAT-01",
)

FP_DATA_OBS = CoverGroupDef(
    "fp_data_obs",
    (
        CoverPointDef(
            "fp_data_class",
            {
                "not_observed": Bin.values(0),
                "zero": Bin.values(1),
                "subnormal": Bin.values(2),
                "normal": Bin.values(3),
                "infinity": Bin.values(4),
                "nan": Bin.values(5),
            },
            description=(
                "GAP C-FDIV-COMPLETE,C-PIPE; S-FDIV-COMPLETE-DATA deferred; "
                "OPEN-FP-DATA-01 observation only, no numeric PASS"
            ),
        ),
        CoverPointDef(
            "fp_exception_class",
            {
                "not_observed": Bin.values(0),
                "none": Bin.values(1),
                "invalid": Bin.values(2),
                "divide_by_zero": Bin.values(3),
                "overflow": Bin.values(4),
                "underflow": Bin.values(5),
                "inexact": Bin.values(6),
                "multiple": Bin.values(7),
            },
            description=(
                "GAP C-FDIV-COMPLETE; S-FDIV-COMPLETE-DATA deferred; "
                "OPEN-FP-DATA-01 fflags observation only, no PASS"
            ),
        ),
    ),
    description="GAP OPEN-FP-DATA-01 fflags/exception",
)

OPEN_OBSERVATION_GROUPS: Mapping[str, CoverGroupDef] = {
    "flush_boundary_obs": FLUSH_BOUNDARY_OBS,
    "src12rev_obs": SRC12REV_OBS,
    "fdiv_latency_obs": FDIV_LATENCY_OBS,
    "fp_data_obs": FP_DATA_OBS,
}

OPEN_OBSERVATION_FIELDS: Mapping[str, tuple[str, ...]] = {
    "flush_boundary_obs": ("same_rob_level", "former_nonformer_outcome"),
    "src12rev_obs": ("src12rev_control", "swap_pair_result"),
    "fdiv_latency_obs": ("completion_gap_bucket", "ahead_gap_bucket"),
    "fp_data_obs": ("fp_data_class", "fp_exception_class"),
}

# ---------------------------------------------------------------------------
# Auxiliary capture=False groups: clock-edge bind and local self-check.
# ---------------------------------------------------------------------------

SIGNAL_EDGE_GROUP = CoverGroupDef(
    "signal_edge",
    (
        CoverPointDef(
            "ex0_valid_edge",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description=(
                "AUX C-PIPE; raw out_ex0_valid at RisingEdge(clock); "
                "local alignment only, capture=False"
            ),
        ),
        CoverPointDef(
            "m2_wakeup_edge",
            {"inactive": Bin.values(0), "active": Bin.values(1)},
            description=(
                "AUX C-WAKEUP; raw out_fpWbM2Wakeup_wen at RisingEdge(clock); "
                "local alignment only, capture=False"
            ),
        ),
        CoverPointDef(
            "m4_wakeup_edge",
            {"inactive": Bin.values(0), "active": Bin.values(1)},
            description=(
                "AUX C-WAKEUP; raw out_fpWbM4Wakeup_wen at RisingEdge(clock); "
                "local alignment only, capture=False"
            ),
        ),
        CoverPointDef(
            "writeback_edge",
            {"inactive": Bin.values(0), "active": Bin.values(1)},
            description=(
                "AUX C-PIPE/OP-06; raw out_robWbNext_valid at RisingEdge(clock); "
                "local alignment only, capture=False"
            ),
        ),
        CoverPointDef(
            "rdaddr_edge",
            {"inactive": Bin.values(0), "active": Bin.values(1)},
            description=(
                "AUX C-RDADDR; raw out_is0FpRdAddr ren-group at RisingEdge(clock); "
                "local alignment only, capture=False"
            ),
        ),
    ),
    description="AUX capture=False clock-edge bind for environment alignment",
)

SIGNAL_EDGE_FIELDS: tuple[str, ...] = (
    "ex0_valid_edge",
    "m2_wakeup_edge",
    "m4_wakeup_edge",
    "writeback_edge",
    "rdaddr_edge",
)

SELF_CHECK_GROUP = CoverGroupDef(
    "self_check",
    (
        CoverPointDef(
            "response_exclusive",
            {"clean": Bin.values(0), "check_failed": Bin.values(1)},
            description=(
                "AUX C-RESPONSE; fail/success mutual exclusion and cancel no-success; "
                "capture=False local assertion"
            ),
        ),
        CoverPointDef(
            "cancel_side_effect",
            {"clean": Bin.values(0), "writeback_or_wakeup": Bin.values(1)},
            description=(
                "AUX C-SRC-CANCEL,C-FLUSH; cancelled/failed transaction has no "
                "writeback/wakeup; capture=False local assertion"
            ),
        ),
        CoverPointDef(
            "reset_side_effect",
            {"clean": Bin.values(0), "stale_activity": Bin.values(1)},
            description=(
                "AUX C-RESET; reset window and post-release stale activity absent; "
                "capture=False local assertion"
            ),
        ),
        CoverPointDef(
            "fdiv_busy_side_effect",
            {"clean": Bin.values(0), "busy_writeback": Bin.values(1)},
            description=(
                "AUX C-FDIV-BUSY; busy FDIV cycle has no writeback and no success; "
                "capture=False local assertion"
            ),
        ),
    ),
    description="AUX capture=False local self-check, never published",
)

SELF_CHECK_FIELDS: tuple[str, ...] = (
    "response_exclusive",
    "cancel_side_effect",
    "reset_side_effect",
    "fdiv_busy_side_effect",
)


# ---------------------------------------------------------------------------
# Sampling interface.
# ---------------------------------------------------------------------------


def _filtered(snapshot: Mapping[str, Any], names: Iterable[str]) -> dict[str, Any]:
    return {name: snapshot[name] for name in names if name in snapshot}


class CoverageModel:
    """Own the formal groups plus capture=False observation/self-check groups.

    One instance is created per environment/agent.  ``sample`` is called once
    per clock-edge monitor snapshot on the single consumption path; the Monitor
    performs the comparison separately and only passes classified field codes.
    """

    def __init__(self, instance_prefix: str = DUT) -> None:
        self.instance_prefix = instance_prefix
        self.formal: dict[str, Any] = {
            name: definition.instantiate(f"{instance_prefix}.{name}")
            for name, definition in FORMAL_DEFINITIONS.items()
        }
        self.open_observations = {
            name: definition.instantiate(
                f"{instance_prefix}.{name}", capture=False
            )
            for name, definition in OPEN_OBSERVATION_GROUPS.items()
        }
        self.self_check = SELF_CHECK_GROUP.instantiate(
            f"{instance_prefix}.self_check", capture=False
        )

    def formal_groups(self) -> tuple[Any, ...]:
        """Return the published (capture=True) groups in declaration order."""

        return tuple(self.formal.values())

    def sample(self, family: str, snapshot: Mapping[str, Any]) -> Any:
        """Sample one formal family from a classified monitor snapshot."""

        if family not in self.formal:
            raise KeyError(f"unknown coverage family: {family}")
        values = _filtered(snapshot, FORMAL_FIELDS[family])
        if not values:
            return None
        return self.formal[family].sample(values)

    def sample_open_observation(
        self, name: str, snapshot: Mapping[str, Any]
    ) -> Any:
        """Record an open-item observation without claiming correctness."""

        if name not in self.open_observations:
            raise KeyError(f"unknown open observation: {name}")
        values = _filtered(snapshot, OPEN_OBSERVATION_FIELDS[name])
        if not values:
            return None
        return self.open_observations[name].sample(values)

    def sample_self_check(self, snapshot: Mapping[str, Any]) -> Any:
        """Record local self-check bins (no functional coverage credit)."""

        values = _filtered(snapshot, SELF_CHECK_FIELDS)
        if not values:
            return None
        return self.self_check.sample(values)

    def assert_self_check(self, snapshot: Mapping[str, Any]) -> None:
        """Assert local invariants on a monitor snapshot and record the bins.

        These are structure/invariant checks for the environment, not DUT
        functional evidence.  A violation fails at the promised comparison
        point instead of being hidden in a coverage percentage.
        """

        checks = (
            ("response_exclusive", "fail and success are not mutually exclusive"),
            ("cancel_side_effect", "cancelled/failed transaction has writeback or wakeup"),
            ("reset_side_effect", "reset window or post-release shows stale activity"),
            ("fdiv_busy_side_effect", "busy FDIV cycle produced a writeback"),
        )
        for field, message in checks:
            value = snapshot.get(field)
            if value == 1:
                self.sample_self_check({name: (1 if name == field else 0) for name, _ in checks})
                raise AssertionError(f"self-check violated: {message}")
        self.sample_self_check({field: 0 for field, _ in checks})

    def reports(self) -> dict[str, dict[str, Any]]:
        """Return reports for all groups, including capture=False groups."""

        result = {name: group.report() for name, group in self.formal.items()}
        result.update(
            {name: group.report() for name, group in self.open_observations.items()}
        )
        result["self_check"] = self.self_check.report()
        return result


def bind_signal_edge_group(
    clock: Any, fields: Mapping[str, Any], *, strategy: str = "auto", instance_prefix: str = DUT
) -> Any:
    """Bind the auxiliary clock-edge group to real exported signals.

    ``fields`` must provide the ``SIGNAL_EDGE_FIELDS`` observables.  The group
    is ``capture=False`` so it never pollutes published functional coverage.
    """

    group = SIGNAL_EDGE_GROUP.instantiate(
        f"{instance_prefix}.signal_edge", capture=False
    )
    group.bind(trigger=RisingEdge(clock), fields=dict(fields), strategy=strategy)
    return group


def build_execution(
    backend: Any,
    clock: Any,
    fields: Mapping[str, Any],
    *,
    agents: Iterable[Any] = (),
    monitors: Iterable[Any] = (),
    instance_prefix: str = DUT,
) -> Execution:
    """Register the clock-edge self-check group with a Toffee Execution."""

    group = bind_signal_edge_group(clock, fields, instance_prefix=instance_prefix)
    return Execution(backend, agents=tuple(agents), monitors=tuple(monitors), coverage=[group])


__all__ = [
    "BYPASS_GROUP",
    "CANCEL_GROUP",
    "CHECKPOINT_TO_GROUP",
    "CoverageModel",
    "DUT",
    "ENTRY_GROUP",
    "FDIV_BUSY_GROUP",
    "FDIV_COMPLETE_GROUP",
    "FLUSH_GROUP",
    "FORMAL_DEFINITIONS",
    "FORMAL_GROUP_DEFS",
    "PIPE_GROUP",
    "RDADDR_GROUP",
    "RESET_GROUP",
    "RESPONSE_GROUP",
    "SELF_CHECK_GROUP",
    "SIGNAL_EDGE_GROUP",
    "WAKEUP_GROUP",
    "bind_signal_edge_group",
    "build_execution",
]
