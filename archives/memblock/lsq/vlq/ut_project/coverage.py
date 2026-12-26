"""Functional coverage model for the VirtualLoadQueue Toffee unit test.

Stage 7 coverage groups (C-IFACE..C-CAPACITY) for the requirements in
ut_project/docs/spec/design/VirtualLoadQueue.md and the behaviour classes and
scenarios in ut_project/docs/spec/verification/VirtualLoadQueue.md.

Traceability: every CoverGroupDef maps one behaviour group (G-*) to its
checkpoint (C-*) and requirement (VLQ-*); each CoverPointDef description repeats
the checkpoint ID. VLQ-EMPTY / C-EMPTY is intentionally not a captured group:
the generated top has no io_lqEmpty port, so the spec keeps it open and
unobservable (no fake bin is created for it).

Sampling contract: the monitor captures one immutable rising-edge snapshot, the
independent checker compares it, and the same snapshot goes to
VirtualLoadQueueCoverage.sample_snapshot(snapshot) on the single consumption
path. Raw pin fields are required; event/ledger context fields are observations
made by the monitor and independent ledger (never DUT internals, never expected
values). Missing keys raise KeyError instead of zero-padding. Auxiliary
self-check groups use capture=False and stay isolated from formal DUT coverage.
"""

from __future__ import annotations

import inspect

from toffee import Bin, CoverGroupDef, CoverPointDef

__all__ = [
    "CHECKPOINT_TRACEABILITY",
    "COVERAGE_GROUPS",
    "COVERAGE_GROUP_DEFS",
    "OPEN_UNOBSERVABLE",
    "REQUIRED_SNAPSHOT_KEYS",
    "SNAPSHOT_CONTEXT_VALUES",
    "SAMPLING_ENTRY_TRACEABILITY",
    "AUX_SELFTEST_DEF",
    "VirtualLoadQueueCoverage",
    "instantiate_group",
    "validate_coverage_schema",
    "make_aux_selftest_group",
]


def _bins(*names: str):
    """Bins 1..N; derived feature value 0 means not-applicable and hits no bin."""
    return {name: Bin.values(index) for index, name in enumerate(names, start=1)}


CHECKPOINT_TRACEABILITY = {
    "G-IFACE": {
        "checkpoint": "C-IFACE",
        "requirement": "VLQ-IFACE",
        "scenarios": ("S-IFACE-BIND",),
        "observable": "Export-port valid-only outputs and invalid-payload isolation",
    },
    "G-RESET": {
        "checkpoint": "C-RESET",
        "requirement": "VLQ-RESET",
        "scenarios": (
            "S-RESET-EMPTY",
            "S-RESET-INFLIGHT",
            "S-RESET-RECOVER",
            "S-RESET-NOSYNCPIPE",
        ),
        "observable": "Reset contexts, post-reset baseline and new closure",
    },
    "G-ALLOC": {
        "checkpoint": "C-ALLOC",
        "requirement": "VLQ-INTERVAL",
        "scenarios": (
            "S-ALLOC-SINGLE",
            "S-ALLOC-MULTI",
            "S-ALLOC-ZERO-SPARSE",
            "S-ALLOC-ALL8",
        ),
        "observable": "Dispatch lane/numLsElem intervals and interval closure",
    },
    "G-COMPLETE": {
        "checkpoint": "C-COMPLETE",
        "requirement": "VLQ-COMPLETE",
        "scenarios": (
            "S-COMPLETE-NORMAL",
            "S-COMPLETE-NEEDREP",
            "S-COMPLETE-NOADDR",
            "S-COMPLETE-BOTH",
        ),
        "observable": "ldin writeback gates, suppression window and legal completion",
    },
    "G-RELEASE": {
        "checkpoint": "C-ORDER",
        "requirement": "VLQ-ORDER",
        "scenarios": (
            "S-ORDER-OOO",
            "S-ORDER-PARTIAL",
            "S-ORDER-MAX8",
            "S-ORDER-REDIRECT-EXCL",
        ),
        "observable": "lqDeq/ldWbPtr prefix order, size and conservation",
    },
    "G-TIMING": {
        "checkpoint": "C-TIMING",
        "requirement": "VLQ-TIMING",
        "scenarios": (
            "S-TIMING-PHASE",
            "S-TIMING-SAMECYCLE-WB",
            "S-TIMING-CONT-BATCH",
        ),
        "observable": "Two-phase N/N+1 release, same-cycle WB and continuous batches",
    },
    "G-WRAP": {
        "checkpoint": "C-REUSE",
        "requirement": "VLQ-REUSE",
        "scenarios": (
            "S-REUSE-WRAP",
            "S-REUSE-MULTILAP",
            "S-REUSE-OLD-SLOT",
        ),
        "observable": "mod-120 ldWbPtr wrap, flag, multi-lap and old-slot reuse",
    },
    "G-REDIRECT": {
        "checkpoint": "C-REDIRECT",
        "requirement": "VLQ-REDIRECT",
        "scenarios": (
            "S-REDIRECT-FLUSHAFTER",
            "S-REDIRECT-FLUSHITSELF",
            "S-REDIRECT-FORMERLATTER",
            "S-REDIRECT-ROBWRAP",
            "S-REDIRECT-ZERO",
            "S-REDIRECT-ALL",
            "S-REDIRECT-SAMEDISPATCH",
        ),
        "observable": "redirect level/isFormer, cancel scope and survivor release",
    },
    "G-RECOVER": {
        "checkpoint": "C-RECOVER",
        "requirement": "VLQ-RECOVER",
        "scenarios": (
            "S-RECOVER-SINGLE",
            "S-RECOVER-ADJACENT",
            "S-RECOVER-CONT",
            "S-RECOVER-OLDRELEASE",
            "S-RECOVER-TAIL-CLAMP",
        ),
        "observable": "Recovery phases, stall window, tail rewind and old release",
    },
    "G-RACE": {
        "checkpoint": "C-RACE",
        "requirement": "VLQ-RACE",
        "scenarios": (
            "S-RACE-WB-REDIRECT",
            "S-RACE-DISPATCH-REDIRECT",
            "S-RACE-RELEASE-RECOVER",
            "S-RACE-REUSE-AFTER-RECOVER",
        ),
        "observable": "Same-cycle overlaps, no revival and ledger conservation",
    },
    "G-IDLE": {
        "checkpoint": "C-IDLE",
        "requirement": "VLQ-IDLE",
        "scenarios": (
            "S-IDLE-EMPTY",
            "S-IDLE-OCCUPIED",
            "S-IDLE-PIPELINE",
            "S-IDLE-TOXIC",
        ),
        "observable": "Idle contexts, toxic payload isolation and drain stability",
    },
    "G-CAPACITY": {
        "checkpoint": "C-CAPACITY",
        "requirement": "VLQ-CAPACITY",
        "scenarios": (
            "S-CAP-EXACT120",
            "S-CAP-REMAIN1",
            "S-CAP-REMAIN2",
            "S-CAP-CROSSTAIL",
            "S-CAP-REDIRECT-FULL",
        ),
        "observable": "Capacity edges, no stream loss and ledger balance",
    },
}

OPEN_UNOBSERVABLE = {
    "G-EMPTY": {
        "checkpoint": "C-EMPTY",
        "requirement": "VLQ-EMPTY",
        "scenarios": ("S-EMPTY-PORT",),
        "reason": "Generated top has no io_lqEmpty port; no legal observation path.",
    }
}

IFACE_COVERAGE_GROUP = CoverGroupDef(
    "vlq_iface",
    (
        CoverPointDef(
            "output_valid_presence",
            _bins("idle", "valid_event"),
            description="C-IFACE / VLQ-IFACE: idle vs valid output cycles (S-IFACE-BIND)",
        ),
        CoverPointDef(
            "deq_report_size",
            _bins("one", "partial", "max8"),
            description="C-IFACE / VLQ-IFACE: valid lqDeq report size class",
        ),
        CoverPointDef(
            "invalid_payload_poisoned",
            _bins("clean", "toxic"),
            description="C-IFACE / VLQ-IFACE: invalid payload toxicity (S-IDLE-TOXIC)",
        ),
    ),
)

RESET_COVERAGE_GROUP = CoverGroupDef(
    "vlq_reset",
    (
        CoverPointDef(
            "reset_context_class",
            _bins(
                "empty",
                "inflight",
                "prepared_release",
                "recovering",
                "nosyncpipe",
            ),
            description="C-RESET / VLQ-RESET: reset context S-RESET-*",
        ),
        CoverPointDef(
            "post_reset_baseline",
            _bins("clean_baseline"),
            description="C-RESET / VLQ-RESET: post-reset empty-pool baseline checked",
        ),
        CoverPointDef(
            "post_reset_new_closure",
            _bins("alloc_complete_release"),
            description="C-RESET / VLQ-RESET: new allocation-completion-release closure",
        ),
        CoverPointDef(
            "reset_leak_free",
            _bins("no_old_leak"),
            description="C-RESET / VLQ-RESET: no old batch/recovery leakage after reset",
        ),
    ),
)

ALLOC_COVERAGE_GROUP = CoverGroupDef(
    "vlq_alloc",
    (
        CoverPointDef(
            "num_ls_elem",
            _bins(
                "zero",
                "one",
                "two",
                "three",
                "five",
                "sixteen",
            ),
            description="C-ALLOC / VLQ-INTERVAL: per-lane numLsElem 0/1/2/3/5/16",
        ),
        CoverPointDef(
            "lane_shape",
            _bins("single", "sparse", "all8"),
            description="C-ALLOC / VLQ-INTERVAL: single/sparse/all-8 lane dispatch",
        ),
        CoverPointDef(
            "total_stream_class",
            _bins("one", "two", "three", "multi_4_to_15", "max16", "multi_lane_over16"),
            description="C-ALLOC / VLQ-INTERVAL: total allocated streams class",
        ),
        CoverPointDef(
            "interval_closure",
            _bins("released", "recovered"),
            description="C-ALLOC / VLQ-INTERVAL: interval settled by release or recovery",
        ),
    ),
)

COMPLETE_COVERAGE_GROUP = CoverGroupDef(
    "vlq_complete",
    (
        CoverPointDef(
            "wb_gate_kind",
            _bins("normal", "need_rep_only", "no_addr_only", "both_suppressed"),
            description="C-COMPLETE / VLQ-COMPLETE: ldin gate combinations S-COMPLETE-*",
        ),
        CoverPointDef(
            "suppress_repeat_ge2",
            _bins("repeated_suppression"),
            description="C-COMPLETE / VLQ-COMPLETE: at least two repeated suppressed WBs",
        ),
        CoverPointDef(
            "head_blocked_ge3",
            _bins("blocked_three_edges"),
            description="C-COMPLETE / VLQ-COMPLETE: head did not advance for 3 edges",
        ),
        CoverPointDef(
            "completion_once",
            _bins("legal_complete_once"),
            description="C-COMPLETE / VLQ-COMPLETE: one legal completion per lifecycle",
        ),
        CoverPointDef(
            "distinct_wb_same_cycle",
            _bins("distinct_same_cycle"),
            description="C-COMPLETE / VLQ-COMPLETE: same-cycle WB addresses distinct",
        ),
    ),
)

RELEASE_COVERAGE_GROUP = CoverGroupDef(
    "vlq_release",
    (
        CoverPointDef(
            "release_prefix_pattern",
            _bins("ooo_young_blocked", "partial_prefix", "max8_split", "redirect_excluded"),
            description="C-ORDER / VLQ-ORDER: prefix pattern S-ORDER-*",
        ),
        CoverPointDef(
            "release_batch_size",
            _bins("one", "partial", "max8"),
            description="C-ORDER / VLQ-ORDER: reported lqDeq batch size class",
        ),
        CoverPointDef(
            "release_conservation",
            _bins("balanced"),
            description="C-ORDER / VLQ-ORDER: released counts and pointer balanced",
        ),
        CoverPointDef(
            "young_completed_blocked",
            _bins("young_cannot_pass_head"),
            description="C-ORDER / VLQ-ORDER: younger completed entry cannot pass head",
        ),
    ),
)

TIMING_COVERAGE_GROUP = CoverGroupDef(
    "vlq_timing",
    (
        CoverPointDef(
            "timing_phase_event",
            _bins(
                "n_select",
                "n1_advance_report",
                "idle_no_repeat",
                "same_cycle_wb_not_zero_latency",
            ),
            description="C-TIMING / VLQ-TIMING: two-phase N/N+1 observations",
        ),
        CoverPointDef(
            "continuous_batch_mode",
            _bins("single_batch", "continuous_batches"),
            description="C-TIMING / VLQ-TIMING: S-TIMING-PHASE and S-TIMING-CONT-BATCH",
        ),
        CoverPointDef(
            "no_repeat_scan_observed",
            _bins("no_duplicate_old_head"),
            description="C-TIMING / VLQ-TIMING: prepared batch not rescanned/reported",
        ),
    ),
)

WRAP_COVERAGE_GROUP = CoverGroupDef(
    "vlq_wrap",
    (
        CoverPointDef(
            "wb_ptr_flag",
            _bins("flag0", "flag1"),
            description="C-REUSE / VLQ-REUSE: observed ldWbPtr flag values",
        ),
        CoverPointDef(
            "wrap_direction",
            _bins("forward_119_to_0", "backward_0_to_119"),
            description="C-REUSE / VLQ-REUSE: mod-120 pointer wrap directions (S-REUSE-WRAP)",
        ),
        CoverPointDef(
            "reuse_stage",
            _bins("before_new_wb_no_release", "after_new_wb_released"),
            description="C-REUSE / VLQ-REUSE: old-slot reuse two-stage observation",
        ),
        CoverPointDef(
            "multi_lap",
            _bins("two_laps_observed"),
            description="C-REUSE / VLQ-REUSE: more than two laps with flag sequence (S-REUSE-MULTILAP)",
        ),
    ),
)

REDIRECT_COVERAGE_GROUP = CoverGroupDef(
    "vlq_redirect",
    (
        CoverPointDef(
            "redirect_mode",
            _bins("flush_after", "flush_itself"),
            description="C-REDIRECT / VLQ-REDIRECT: redirect level=0/1 S-REDIRECT-*",
        ),
        CoverPointDef(
            "redirect_is_former",
            _bins("former", "latter"),
            description="C-REDIRECT / VLQ-REDIRECT: isFormer identity boundary",
        ),
        CoverPointDef(
            "cancel_scope",
            _bins("zero", "partial", "all"),
            description="C-REDIRECT / VLQ-REDIRECT: zero/partial/all cancellation",
        ),
        CoverPointDef(
            "rob_wrap_redirect",
            _bins("rob_wrap"),
            description="C-REDIRECT / VLQ-REDIRECT: ROB ring wrap boundary (S-REDIRECT-ROBWRAP)",
        ),
        CoverPointDef(
            "same_dispatch_cancelled",
            _bins("same_cycle_dispatch_cancelled"),
            description="C-REDIRECT / VLQ-REDIRECT: same-cycle dispatch stream count cancelled",
        ),
        CoverPointDef(
            "cancelled_not_released",
            _bins("cancelled_never_released"),
            description="C-REDIRECT / VLQ-REDIRECT: cancelled entries never released",
        ),
        CoverPointDef(
            "survivor_released",
            _bins("survivor_released"),
            description="C-REDIRECT / VLQ-REDIRECT: surviving older entry actually released",
        ),
    ),
)

RECOVER_COVERAGE_GROUP = CoverGroupDef(
    "vlq_recover",
    (
        CoverPointDef(
            "recover_kind",
            _bins("single", "adjacent", "continuous"),
            description="C-RECOVER / VLQ-RECOVER: single/adjacent/continuous recovery",
        ),
        CoverPointDef(
            "recover_phase",
            _bins(
                "n_capture_stall",
                "n1_capture_count",
                "n2_rewind_redirect",
                "n3_stall_release",
            ),
            description="C-RECOVER / VLQ-RECOVER: observed N..N+3 recovery phases",
        ),
        CoverPointDef(
            "old_release_during_recover",
            _bins("old_entry_released"),
            description="C-RECOVER / VLQ-RECOVER: S-RECOVER-OLDRELEASE",
        ),
        CoverPointDef(
            "recover_tail_class",
            _bins("normal", "clamped_to_new_head", "cross_physical_zero"),
            description="C-RECOVER / VLQ-RECOVER: S-RECOVER-TAIL-CLAMP",
        ),
        CoverPointDef(
            "recover_stall_released",
            _bins("stall_released_without_new_redirect"),
            description="C-RECOVER / VLQ-RECOVER: stall release without a new redirect",
        ),
    ),
)

RACE_COVERAGE_GROUP = CoverGroupDef(
    "vlq_race",
    (
        CoverPointDef(
            "race_kind",
            _bins(
                "wb_redirect",
                "dispatch_redirect",
                "release_recover",
                "reuse_after_recover",
            ),
            description="C-RACE / VLQ-RACE: overlap kinds S-RACE-*",
        ),
        CoverPointDef(
            "ledger_conserved",
            _bins("alloc_eq_release_plus_cancel_plus_inflight"),
            description="C-RACE / VLQ-RACE: concurrent ledger conservation",
        ),
        CoverPointDef(
            "cancelled_not_revived",
            _bins("cancelled_entry_not_revived"),
            description="C-RACE / VLQ-RACE: same-cycle WB does not revive cancelled entry",
        ),
        CoverPointDef(
            "reuse_no_release_before_wb",
            _bins("reuse_not_released_before_new_wb"),
            description="C-RACE / VLQ-RACE: reused slot not released before new WB",
        ),
    ),
)

IDLE_COVERAGE_GROUP = CoverGroupDef(
    "vlq_idle",
    (
        CoverPointDef(
            "idle_context",
            _bins("empty", "occupied", "prepared_release", "recovering"),
            description="C-IDLE / VLQ-IDLE: idle context S-IDLE-*",
        ),
        CoverPointDef(
            "idle_invalid_payload",
            _bins("clean", "toxic"),
            description="C-IDLE / VLQ-IDLE: invalid payload toxicity during idle (S-IDLE-TOXIC)",
        ),
        CoverPointDef(
            "idle_drain_stable",
            _bins("stable_after_drain"),
            description="C-IDLE / VLQ-IDLE: outputs stable after pipeline drain",
        ),
        CoverPointDef(
            "idle_pipeline_advanced",
            _bins("pipeline_progress_only"),
            description="C-IDLE / VLQ-IDLE: only unfinished pipeline advances on idle cycles",
        ),
    ),
)

CAPACITY_COVERAGE_GROUP = CoverGroupDef(
    "vlq_capacity",
    (
        CoverPointDef(
            "capacity_edge",
            _bins("exact120", "remain1", "remain2", "cross_tail", "redirect_near_full"),
            description="C-CAPACITY / VLQ-CAPACITY: capacity edges S-CAP-*",
        ),
        CoverPointDef(
            "capacity_no_loss",
            _bins("no_stream_loss_or_overwrite"),
            description="C-CAPACITY / VLQ-CAPACITY: legal capacity input loses no stream",
        ),
        CoverPointDef(
            "capacity_ledger_balanced",
            _bins("ledger_balanced"),
            description="C-CAPACITY / VLQ-CAPACITY: release counts and pointer balanced",
        ),
    ),
)

AUX_SELFTEST_DEF = CoverGroupDef(
    "vlq_coverage_selfcheck_aux",
    (
        CoverPointDef(
            "schema_consistency",
            _bins("schema_consistent"),
            description="SELFTEST: coverage group/checkpoint traceability self-check",
        ),
        CoverPointDef(
            "paired_control",
            _bins("legal_rule", "inverted_rule"),
            description="SELFTEST: legal and inverted rule control on a local aux group",
        ),
    ),
)

COVERAGE_GROUP_DEFS = (
    IFACE_COVERAGE_GROUP,
    RESET_COVERAGE_GROUP,
    ALLOC_COVERAGE_GROUP,
    COMPLETE_COVERAGE_GROUP,
    RELEASE_COVERAGE_GROUP,
    TIMING_COVERAGE_GROUP,
    WRAP_COVERAGE_GROUP,
    REDIRECT_COVERAGE_GROUP,
    RECOVER_COVERAGE_GROUP,
    RACE_COVERAGE_GROUP,
    IDLE_COVERAGE_GROUP,
    CAPACITY_COVERAGE_GROUP,
)

COVERAGE_GROUPS = {
    "iface": IFACE_COVERAGE_GROUP,
    "reset": RESET_COVERAGE_GROUP,
    "alloc": ALLOC_COVERAGE_GROUP,
    "complete": COMPLETE_COVERAGE_GROUP,
    "release": RELEASE_COVERAGE_GROUP,
    "timing": TIMING_COVERAGE_GROUP,
    "wrap": WRAP_COVERAGE_GROUP,
    "redirect": REDIRECT_COVERAGE_GROUP,
    "recover": RECOVER_COVERAGE_GROUP,
    "race": RACE_COVERAGE_GROUP,
    "idle": IDLE_COVERAGE_GROUP,
    "capacity": CAPACITY_COVERAGE_GROUP,
}

EXPECTED_BEHAVIOR_GROUPS = (
    "G-IFACE",
    "G-RESET",
    "G-ALLOC",
    "G-COMPLETE",
    "G-RELEASE",
    "G-TIMING",
    "G-EMPTY",
    "G-WRAP",
    "G-REDIRECT",
    "G-RECOVER",
    "G-RACE",
    "G-IDLE",
    "G-CAPACITY",
)
EXPECTED_CHECKPOINTS = (
    "C-IFACE",
    "C-RESET",
    "C-ALLOC",
    "C-COMPLETE",
    "C-ORDER",
    "C-TIMING",
    "C-EMPTY",
    "C-REUSE",
    "C-REDIRECT",
    "C-RECOVER",
    "C-RACE",
    "C-IDLE",
    "C-CAPACITY",
)
EXPECTED_REQUIREMENTS = (
    "VLQ-IFACE",
    "VLQ-RESET",
    "VLQ-INTERVAL",
    "VLQ-COMPLETE",
    "VLQ-ORDER",
    "VLQ-TIMING",
    "VLQ-EMPTY",
    "VLQ-REUSE",
    "VLQ-REDIRECT",
    "VLQ-RECOVER",
    "VLQ-RACE",
    "VLQ-IDLE",
    "VLQ-CAPACITY",
)

REQUIRED_SNAPSHOT_KEYS = (
    # Rising-edge pin snapshot (observed values, never DUT internals).
    "reset",
    "enq_valid_mask",
    "enq_num_ls_elem",
    "ldin_valid_mask",
    "ldin_lq_idx",
    "ldin_update_addr_valid_mask",
    "ldin_need_rep_mask",
    "redirect_valid",
    "redirect_level",
    "redirect_rob_flag",
    "redirect_rob_value",
    "redirect_is_former",
    "deq_valid",
    "deq_bits",
    "ld_wb_ptr_flag",
    "ld_wb_ptr_value",
    "redirect_out_valid",
    "redirect_out_flag",
    "redirect_out_value",
    "recover_stall",
    # Monitor/ledger classification of observed legal events.
    "toxic_invalid_payload",
    "reset_context",
    "post_reset_baseline",
    "post_reset_new_closure",
    "reset_leak_free",
    "interval_closure",
    "suppress_repeat_ge2",
    "head_blocked_ge3",
    "completion_once",
    "release_prefix_pattern",
    "release_conservation",
    "young_completed_blocked",
    "timing_phase_event",
    "continuous_batch_mode",
    "no_repeat_scan_observed",
    "reuse_stage",
    "multi_lap_observed",
    "cancel_scope",
    "rob_wrap_redirect",
    "redirect_same_dispatch_cancelled",
    "cancelled_not_released",
    "survivor_released",
    "recover_kind",
    "recover_phase",
    "old_release_during_recover",
    "recover_tail_class",
    "recover_stall_released",
    "race_event",
    "race_ledger_balanced",
    "race_cancelled_not_revived",
    "race_reuse_no_release_before_wb",
    "idle_context",
    "idle_drain_stable",
    "idle_pipeline_advanced",
    "capacity_event",
    "capacity_no_loss",
    "capacity_ledger_balanced",
    "wrap_backward_observed",
)

SNAPSHOT_CONTEXT_VALUES = {
    "reset_context": (
        "",
        "empty",
        "inflight",
        "prepared_release",
        "recovering",
        "nosyncpipe",
    ),
    "interval_closure": ("", "released", "recovered"),
    "release_prefix_pattern": (
        "",
        "ooo_young_blocked",
        "partial_prefix",
        "max8_split",
        "redirect_excluded",
    ),
    "timing_phase_event": (
        "",
        "n_select",
        "n1_advance_report",
        "idle_no_repeat",
        "same_cycle_wb_not_zero_latency",
    ),
    "continuous_batch_mode": ("", "single_batch", "continuous_batches"),
    "reuse_stage": ("", "before_new_wb_no_release", "after_new_wb_released"),
    "cancel_scope": ("", "zero", "partial", "all"),
    "recover_kind": ("", "single", "adjacent", "continuous"),
    "recover_phase": (
        "",
        "n_capture_stall",
        "n1_capture_count",
        "n2_rewind_redirect",
        "n3_stall_release",
    ),
    "recover_tail_class": ("", "normal", "clamped_to_new_head", "cross_physical_zero"),
    "race_event": (
        "",
        "wb_redirect",
        "dispatch_redirect",
        "release_recover",
        "reuse_after_recover",
    ),
    "idle_context": ("", "empty", "occupied", "prepared_release", "recovering"),
    "capacity_event": (
        "",
        "exact120",
        "remain1",
        "remain2",
        "cross_tail",
        "redirect_near_full",
    ),
}

_RESET_CONTEXT_MAP = {
    "empty": 1,
    "inflight": 2,
    "prepared_release": 3,
    "recovering": 4,
    "nosyncpipe": 5,
}
_RELEASE_PREFIX_MAP = {
    "ooo_young_blocked": 1,
    "partial_prefix": 2,
    "max8_split": 3,
    "redirect_excluded": 4,
}
_TIMING_PHASE_MAP = {
    "n_select": 1,
    "n1_advance_report": 2,
    "idle_no_repeat": 3,
    "same_cycle_wb_not_zero_latency": 4,
}
_CONTINUOUS_BATCH_MAP = {"single_batch": 1, "continuous_batches": 2}
_REUSE_STAGE_MAP = {"before_new_wb_no_release": 1, "after_new_wb_released": 2}
_CANCEL_SCOPE_MAP = {"zero": 1, "partial": 2, "all": 3}
_RECOVER_KIND_MAP = {"single": 1, "adjacent": 2, "continuous": 3}
_RECOVER_PHASE_MAP = {
    "n_capture_stall": 1,
    "n1_capture_count": 2,
    "n2_rewind_redirect": 3,
    "n3_stall_release": 4,
}
_RECOVER_TAIL_MAP = {
    "normal": 1,
    "clamped_to_new_head": 2,
    "cross_physical_zero": 3,
}
_RACE_EVENT_MAP = {
    "wb_redirect": 1,
    "dispatch_redirect": 2,
    "release_recover": 3,
    "reuse_after_recover": 4,
}
_IDLE_CONTEXT_MAP = {
    "empty": 1,
    "occupied": 2,
    "prepared_release": 3,
    "recovering": 4,
}
_CAPACITY_EVENT_MAP = {
    "exact120": 1,
    "remain1": 2,
    "remain2": 3,
    "cross_tail": 4,
    "redirect_near_full": 5,
}
_INTERVAL_CLOSURE_MAP = {"released": 1, "recovered": 2}
_NUM_LS_ELEM_BIN = {0: 1, 1: 2, 2: 3, 3: 4, 5: 5, 16: 6}


def _validate_snapshot(snapshot):
    if not isinstance(snapshot, dict):
        raise TypeError("coverage snapshot must be a dict")
    missing = [key for key in REQUIRED_SNAPSHOT_KEYS if key not in snapshot]
    if missing:
        raise KeyError("coverage snapshot missing keys: " + ", ".join(missing))
    for key, allowed in SNAPSHOT_CONTEXT_VALUES.items():
        value = snapshot[key]
        if value not in allowed:
            raise ValueError(
                "coverage snapshot %s=%r not in %r" % (key, value, allowed)
            )
    elements = snapshot["enq_num_ls_elem"]
    if len(elements) != 8:
        raise ValueError("enq_num_ls_elem must have 8 lanes")
    if len(snapshot["ldin_lq_idx"]) != 3:
        raise ValueError("ldin_lq_idx must have 3 lanes")
    mask = int(snapshot["enq_valid_mask"])
    if mask < 0 or mask > 0xFF:
        raise ValueError("enq_valid_mask out of range")
    for name in ("ldin_valid_mask", "ldin_update_addr_valid_mask", "ldin_need_rep_mask"):
        if int(snapshot[name]) < 0 or int(snapshot[name]) > 0x7:
            raise ValueError("%s out of range" % name)


def _mapped(table, value):
    return table.get(value, 0)


def instantiate_group(definition, name, capture=True):
    """Instantiate a CoverGroupDef, passing capture=False when supported."""
    try:
        params = inspect.signature(definition.instantiate).parameters
    except (TypeError, ValueError):
        params = {}
    kwargs = {}
    if "capture" in params:
        kwargs["capture"] = capture
    group = definition.instantiate(name, **kwargs)
    if not capture and "capture" not in params:
        try:
            group.capture = False
        except Exception as exc:  # pragma: no cover - depends on toffee build
            raise RuntimeError(
                "cannot disable capture on auxiliary coverage group %s" % name
            ) from exc
    return group


def make_aux_selftest_group():
    """Auxiliary capture=False self-check group (isolated from formal coverage)."""
    return instantiate_group(AUX_SELFTEST_DEF, "vlq.coverage_selfcheck_aux", capture=False)


def _call_sample(group, values):
    """Call Toffee group.sample either as mapping or keyword fields."""
    sample = group.sample
    try:
        params = list(inspect.signature(sample).parameters.values())
    except (TypeError, ValueError):
        sample(**values)
        return
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params):
        sample(**values)
        return
    keyword_names = {
        p.name
        for p in params
        if p.kind
        in (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
    }
    if values and set(values).issubset(keyword_names):
        sample(**values)
    elif len(params) >= 1:
        sample(values)
    else:
        sample(**values)


SAMPLING_ENTRY_TRACEABILITY = {
    "G-IFACE": {
        "checkpoint": "C-IFACE",
        "group_instance": "vlq.iface",
        "sample_method": "_sample_iface",
        "snapshot_fields": (
            "deq_valid", "deq_bits", "redirect_out_valid", "recover_stall",
            "toxic_invalid_payload",
        ),
    },
    "G-RESET": {
        "checkpoint": "C-RESET",
        "group_instance": "vlq.reset",
        "sample_method": "_sample_reset",
        "snapshot_fields": (
            "reset", "reset_context", "post_reset_baseline",
            "post_reset_new_closure", "reset_leak_free",
        ),
    },
    "G-ALLOC": {
        "checkpoint": "C-ALLOC",
        "group_instance": "vlq.alloc",
        "sample_method": "_sample_alloc",
        "snapshot_fields": (
            "enq_valid_mask", "enq_num_ls_elem", "interval_closure",
        ),
    },
    "G-COMPLETE": {
        "checkpoint": "C-COMPLETE",
        "group_instance": "vlq.complete",
        "sample_method": "_sample_complete",
        "snapshot_fields": (
            "ldin_valid_mask", "ldin_lq_idx", "ldin_update_addr_valid_mask",
            "ldin_need_rep_mask", "suppress_repeat_ge2", "head_blocked_ge3",
            "completion_once",
        ),
    },
    "G-RELEASE": {
        "checkpoint": "C-ORDER",
        "group_instance": "vlq.release",
        "sample_method": "_sample_release",
        "snapshot_fields": (
            "deq_valid", "deq_bits", "release_prefix_pattern",
            "release_conservation", "young_completed_blocked",
        ),
    },
    "G-TIMING": {
        "checkpoint": "C-TIMING",
        "group_instance": "vlq.timing",
        "sample_method": "_sample_timing",
        "snapshot_fields": (
            "timing_phase_event", "continuous_batch_mode",
            "no_repeat_scan_observed",
        ),
    },
    "G-WRAP": {
        "checkpoint": "C-REUSE",
        "group_instance": "vlq.wrap",
        "sample_method": "_sample_wrap",
        "snapshot_fields": (
            "ld_wb_ptr_flag", "ld_wb_ptr_value", "reuse_stage",
            "multi_lap_observed", "reset",
        ),
    },
    "G-REDIRECT": {
        "checkpoint": "C-REDIRECT",
        "group_instance": "vlq.redirect",
        "sample_method": "_sample_redirect",
        "snapshot_fields": (
            "redirect_valid", "redirect_level", "redirect_is_former",
            "cancel_scope", "rob_wrap_redirect",
            "redirect_same_dispatch_cancelled", "cancelled_not_released",
            "survivor_released",
        ),
    },
    "G-RECOVER": {
        "checkpoint": "C-RECOVER",
        "group_instance": "vlq.recover",
        "sample_method": "_sample_recover",
        "snapshot_fields": (
            "recover_kind", "recover_phase", "old_release_during_recover",
            "recover_tail_class", "recover_stall_released",
        ),
    },
    "G-RACE": {
        "checkpoint": "C-RACE",
        "group_instance": "vlq.race",
        "sample_method": "_sample_race",
        "snapshot_fields": (
            "race_event", "race_ledger_balanced",
            "race_cancelled_not_revived", "race_reuse_no_release_before_wb",
        ),
    },
    "G-IDLE": {
        "checkpoint": "C-IDLE",
        "group_instance": "vlq.idle",
        "sample_method": "_sample_idle",
        "snapshot_fields": (
            "enq_valid_mask", "ldin_valid_mask", "redirect_valid", "reset",
            "idle_context", "toxic_invalid_payload", "idle_drain_stable",
            "idle_pipeline_advanced",
        ),
    },
    "G-CAPACITY": {
        "checkpoint": "C-CAPACITY",
        "group_instance": "vlq.capacity",
        "sample_method": "_sample_capacity",
        "snapshot_fields": (
            "capacity_event", "capacity_no_loss", "capacity_ledger_balanced",
        ),
    },
}


class VirtualLoadQueueCoverage:
    """Functional coverage instances fed by the single monitor snapshot path."""

    def __init__(self, capture=True):
        self.capture = bool(capture)
        self.groups = {
            key: instantiate_group(definition, "vlq.%s" % key, capture=capture)
            for key, definition in COVERAGE_GROUPS.items()
        }
        self._prev_wb_ptr = None

    def _sample(self, key, values):
        _call_sample(self.groups[key], values)

    def sample_snapshot(self, snapshot):
        """Sample all formal groups from one immutable rising-edge snapshot."""
        _validate_snapshot(snapshot)
        s = snapshot
        self._sample_iface(s)
        self._sample_reset(s)
        self._sample_alloc(s)
        self._sample_complete(s)
        self._sample_release(s)
        self._sample_timing(s)
        self._sample_wrap(s)
        self._sample_redirect(s)
        self._sample_recover(s)
        self._sample_race(s)
        self._sample_idle(s)
        self._sample_capacity(s)
        return self

    def _sample_iface(self, s):
        deq_valid = int(s["deq_valid"])
        has_event = bool(
            deq_valid or int(s["redirect_out_valid"]) or int(s["recover_stall"])
        )
        size = 0
        if deq_valid:
            bits = int(s["deq_bits"])
            if bits == 1:
                size = 1
            elif 2 <= bits <= 7:
                size = 2
            elif bits == 8:
                size = 3
        self._sample(
            "iface",
            {
                "output_valid_presence": 2 if has_event else 1,
                "deq_report_size": size,
                "invalid_payload_poisoned": 2 if s["toxic_invalid_payload"] else 1,
            },
        )

    def _sample_reset(self, s):
        context = s["reset_context"]
        context_class = (
            _RESET_CONTEXT_MAP.get(context, 0) if int(s["reset"]) else 0
        )
        self._sample(
            "reset",
            {
                "reset_context_class": context_class,
                "post_reset_baseline": 1 if s["post_reset_baseline"] else 0,
                "post_reset_new_closure": 1 if s["post_reset_new_closure"] else 0,
                "reset_leak_free": 1 if s["reset_leak_free"] else 0,
            },
        )

    def _sample_alloc(self, s):
        mask = int(s["enq_valid_mask"])
        elements = s["enq_num_ls_elem"]
        closure = _mapped(_INTERVAL_CLOSURE_MAP, s["interval_closure"])
        lanes = [lane for lane in range(8) if (mask >> lane) & 1]
        if not lanes:
            if closure:
                self._sample(
                    "alloc",
                    {
                        "num_ls_elem": 0,
                        "lane_shape": 0,
                        "total_stream_class": 0,
                        "interval_closure": closure,
                    },
                )
            return
        count = len(lanes)
        shape = 1 if count == 1 else (2 if count < 8 else 3)
        total = sum(int(elements[lane]) for lane in lanes)
        if total == 1:
            total_class = 1
        elif total == 2:
            total_class = 2
        elif total == 3:
            total_class = 3
        elif 4 <= total <= 15:
            total_class = 4
        elif total == 16:
            total_class = 5
        else:
            total_class = 6
        first = True
        for lane in lanes:
            value = int(elements[lane])
            self._sample(
                "alloc",
                {
                    "num_ls_elem": _NUM_LS_ELEM_BIN.get(value, 0),
                    "lane_shape": shape,
                    "total_stream_class": total_class,
                    "interval_closure": closure if first else 0,
                },
            )
            first = False

    def _sample_complete(self, s):
        mask = int(s["ldin_valid_mask"])
        addr = int(s["ldin_update_addr_valid_mask"])
        rep = int(s["ldin_need_rep_mask"])
        indices = s["ldin_lq_idx"]
        lanes = [lane for lane in range(3) if (mask >> lane) & 1]
        distinct = 0
        if len(lanes) >= 2:
            used = [int(indices[lane]) for lane in lanes]
            distinct = 1 if len(set(used)) == len(used) else 0
        common = {
            "suppress_repeat_ge2": 1 if s["suppress_repeat_ge2"] else 0,
            "head_blocked_ge3": 1 if s["head_blocked_ge3"] else 0,
            "completion_once": 1 if s["completion_once"] else 0,
            "distinct_wb_same_cycle": distinct,
        }
        if not lanes:
            values = dict(common)
            values["wb_gate_kind"] = 0
            self._sample("complete", values)
            return
        for lane in lanes:
            addr_valid = bool((addr >> lane) & 1)
            need_rep = bool((rep >> lane) & 1)
            if not need_rep and addr_valid:
                gate = 1
            elif need_rep and addr_valid:
                gate = 2
            elif not need_rep and not addr_valid:
                gate = 3
            else:
                gate = 4
            values = dict(common)
            values["wb_gate_kind"] = gate
            self._sample("complete", values)

    def _sample_release(self, s):
        batch = 0
        if int(s["deq_valid"]):
            bits = int(s["deq_bits"])
            if bits == 1:
                batch = 1
            elif 2 <= bits <= 7:
                batch = 2
            elif bits == 8:
                batch = 3
        self._sample(
            "release",
            {
                "release_prefix_pattern": _mapped(
                    _RELEASE_PREFIX_MAP, s["release_prefix_pattern"]
                ),
                "release_batch_size": batch,
                "release_conservation": 1 if s["release_conservation"] else 0,
                "young_completed_blocked": 1 if s["young_completed_blocked"] else 0,
            },
        )

    def _sample_timing(self, s):
        self._sample(
            "timing",
            {
                "timing_phase_event": _mapped(
                    _TIMING_PHASE_MAP, s["timing_phase_event"]
                ),
                "continuous_batch_mode": _mapped(
                    _CONTINUOUS_BATCH_MAP, s["continuous_batch_mode"]
                ),
                "no_repeat_scan_observed": 1
                if s["no_repeat_scan_observed"]
                else 0,
            },
        )

    def _sample_wrap(self, s):
        flag = int(s["ld_wb_ptr_flag"])
        value = int(s["ld_wb_ptr_value"])
        flag_bin = 1 if flag == 0 else (2 if flag == 1 else 0)
        wrap = 0
        if self._prev_wb_ptr is not None and not int(s["reset"]):
            if self._prev_wb_ptr == 119 and value == 0:
                wrap = 1
            elif self._prev_wb_ptr == 0 and value == 119:
                wrap = 2
        if s["wrap_backward_observed"] and wrap != 1:
            wrap = 2
        self._prev_wb_ptr = value
        self._sample(
            "wrap",
            {
                "wb_ptr_flag": flag_bin,
                "wrap_direction": wrap,
                "reuse_stage": _mapped(_REUSE_STAGE_MAP, s["reuse_stage"]),
                "multi_lap": 1 if s["multi_lap_observed"] else 0,
            },
        )

    def _sample_redirect(self, s):
        redirect_valid = int(s["redirect_valid"])
        mode = 0
        is_former = 0
        if redirect_valid:
            mode = 1 if not int(s["redirect_level"]) else 2
            is_former = 1 if int(s["redirect_is_former"]) else 2
        self._sample(
            "redirect",
            {
                "redirect_mode": mode,
                "redirect_is_former": is_former,
                "cancel_scope": _mapped(_CANCEL_SCOPE_MAP, s["cancel_scope"])
                if redirect_valid
                else 0,
                "rob_wrap_redirect": 1 if s["rob_wrap_redirect"] else 0,
                "same_dispatch_cancelled": 1
                if s["redirect_same_dispatch_cancelled"]
                else 0,
                "cancelled_not_released": 1 if s["cancelled_not_released"] else 0,
                "survivor_released": 1 if s["survivor_released"] else 0,
            },
        )

    def _sample_recover(self, s):
        self._sample(
            "recover",
            {
                "recover_kind": _mapped(_RECOVER_KIND_MAP, s["recover_kind"]),
                "recover_phase": _mapped(_RECOVER_PHASE_MAP, s["recover_phase"]),
                "old_release_during_recover": 1
                if s["old_release_during_recover"]
                else 0,
                "recover_tail_class": _mapped(
                    _RECOVER_TAIL_MAP, s["recover_tail_class"]
                ),
                "recover_stall_released": 1
                if s["recover_stall_released"]
                else 0,
            },
        )

    def _sample_race(self, s):
        self._sample(
            "race",
            {
                "race_kind": _mapped(_RACE_EVENT_MAP, s["race_event"]),
                "ledger_conserved": 1 if s["race_ledger_balanced"] else 0,
                "cancelled_not_revived": 1
                if s["race_cancelled_not_revived"]
                else 0,
                "reuse_no_release_before_wb": 1
                if s["race_reuse_no_release_before_wb"]
                else 0,
            },
        )

    def _sample_idle(self, s):
        all_idle = not (
            int(s["enq_valid_mask"])
            or int(s["ldin_valid_mask"])
            or int(s["redirect_valid"])
            or int(s["reset"])
        )
        idle_context = (
            _mapped(_IDLE_CONTEXT_MAP, s["idle_context"]) if all_idle else 0
        )
        if all_idle:
            idle_payload = 2 if s["toxic_invalid_payload"] else 1
        else:
            idle_payload = 0
        self._sample(
            "idle",
            {
                "idle_context": idle_context,
                "idle_invalid_payload": idle_payload,
                "idle_drain_stable": 1 if s["idle_drain_stable"] else 0,
                "idle_pipeline_advanced": 1
                if s["idle_pipeline_advanced"]
                else 0,
            },
        )

    def _sample_capacity(self, s):
        self._sample(
            "capacity",
            {
                "capacity_edge": _mapped(_CAPACITY_EVENT_MAP, s["capacity_event"]),
                "capacity_no_loss": 1 if s["capacity_no_loss"] else 0,
                "capacity_ledger_balanced": 1
                if s["capacity_ledger_balanced"]
                else 0,
            },
        )


COVERAGE_MODEL_META = {
    "goal_percent": 100,
    "weight": "uniform default; no weight overrides and no lowered goal",
    "ignore_bins": "none; C-EMPTY stays open in OPEN_UNOBSERVABLE, not an ignored fake bin",
    "cross_policy": (
        "necessary crosses are derived categorical coverpoints in one sampling path: "
        "wb_gate_kind (need_rep x updateAddrValid), lane_shape/total_stream_class "
        "(lane shape x numLsElem bounds), redirect_mode/redirect_is_former/cancel_scope, "
        "timing_phase_event/continuous_batch_mode, recover_kind/recover_phase"
    ),
    "sampling_phase": (
        "clock rising-edge monitor snapshot captured after inputs settle and outputs "
        "update; compared by the independent checker before the same snapshot is passed "
        "to sample_snapshot; auxiliary self-check groups use capture=False"
    ),
    "compare_location": (
        "environment monitor snapshot -> independent checker comparison -> "
        "VirtualLoadQueueCoverage.sample_snapshot (wired in the environment stage)"
    ),
}

VALIDITY_CONDITIONS = {
    "G-IFACE": "every observed edge; deq_report_size only when lqDeq_valid=1; toxic bin records valid=0 payload poisoning",
    "G-RESET": "reset_context_class only when reset=1; post-reset flags only when the observed check is true",
    "G-ALLOC": "one sample per valid dispatch lane; interval_closure only when release/recovery closure is observed",
    "G-COMPLETE": "one sample per valid ldin lane; distinct only with >=2 same-cycle valid lanes; obligation bins only when observed true",
    "G-RELEASE": "batch size only when lqDeq_valid=1; pattern/conservation/blocking bins from observed ledger events",
    "G-TIMING": "phase/continuous bins only for observed phase classifications; no-repeat bin only when observed",
    "G-WRAP": "flag every edge; wrap transition on real ldWbPtr value change excluding reset; reuse/multi-lap bins when observed",
    "G-REDIRECT": "mode/isFormer/cancel_scope only when redirect_valid=1; ROB-wrap/same-dispatch/obligation bins when observed",
    "G-RECOVER": "kind/phase/tail only for observed recovery events; old-release and stall-release bins when observed",
    "G-RACE": "race_kind only for observed same-cycle overlaps; ledger/no-revival/reuse bins when observed true",
    "G-IDLE": "context/payload only when all input valids=0 and reset=0; drain/pipeline bins when observed",
    "G-CAPACITY": "capacity_edge only at observed legal capacity boundary; no-loss/ledger bins when observed true",
}


def validate_coverage_schema():
    """Static traceability self-check; proves bookkeeping only, not DUT behaviour."""
    actual_groups = set(CHECKPOINT_TRACEABILITY) | set(OPEN_UNOBSERVABLE)
    if actual_groups != set(EXPECTED_BEHAVIOR_GROUPS):
        raise AssertionError(
            "coverage behavior groups mismatch: %r" % sorted(actual_groups)
        )
    rows = list(CHECKPOINT_TRACEABILITY.values()) + list(
        OPEN_UNOBSERVABLE.values()
    )
    checkpoints = [row["checkpoint"] for row in rows]
    requirements = [row["requirement"] for row in rows]
    if sorted(checkpoints) != sorted(EXPECTED_CHECKPOINTS):
        raise AssertionError("coverage checkpoint traceability mismatch: %r" % checkpoints)
    if sorted(requirements) != sorted(EXPECTED_REQUIREMENTS):
        raise AssertionError(
            "coverage requirement traceability mismatch: %r" % requirements
        )
    scenario_map = {}
    for group, row in list(CHECKPOINT_TRACEABILITY.items()) + list(
        OPEN_UNOBSERVABLE.items()
    ):
        for scenario in row["scenarios"]:
            if scenario in scenario_map:
                raise AssertionError(
                    "scenario %s mapped to both %s and %s"
                    % (scenario, scenario_map[scenario], group)
                )
            scenario_map[scenario] = group
    if len(COVERAGE_GROUP_DEFS) != len(CHECKPOINT_TRACEABILITY):
        raise AssertionError("formal coverage group definitions are incomplete")
    if set(SAMPLING_ENTRY_TRACEABILITY) != set(CHECKPOINT_TRACEABILITY):
        raise AssertionError("coverage sampling entry traceability is incomplete")
    for group_id, entry in SAMPLING_ENTRY_TRACEABILITY.items():
        if entry["checkpoint"] != CHECKPOINT_TRACEABILITY[group_id]["checkpoint"]:
            raise AssertionError("sampling entry checkpoint mismatch for " + group_id)
        if entry["sample_method"] not in dir(VirtualLoadQueueCoverage):
            raise AssertionError("sampling method missing for " + group_id)
    if set(VALIDITY_CONDITIONS) != set(CHECKPOINT_TRACEABILITY):
        raise AssertionError("coverage validity conditions are incomplete")
    if COVERAGE_MODEL_META["goal_percent"] != 100:
        raise AssertionError("coverage goal must stay at the task default 100%")
    return {
        "groups": len(CHECKPOINT_TRACEABILITY),
        "checkpoints": len(checkpoints),
        "scenarios": len(scenario_map),
    }
