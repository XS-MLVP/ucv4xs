"""Functional coverage definitions for the MemCtrl Toffee UT.

This module is the coverage artifact of the coverage-model stage. It is
importable without env/: the real transaction environment is implemented in a
later stage, so this file only declares groups, bins, the monitor sampling
interface and one auxiliary capture=False self-check group.

It never builds a DUT, runs a simulation, implements a driver/checker, or
claims that a bin was hit. A defined or hit bin is not functional evidence.

Traceability:
  ut_project/docs/spec/design/MemCtrl.md       (12 families, 13 requirements)
  ut_project/docs/spec/verification/MemCtrl.md (34 scenarios, D1..D9)
  Guide_Doc/ut-coverage.md

Formal groups use one sampling method each. transaction_snapshot groups are
sampled by the future monitor with sample_<group>(group, snapshot) on the
phase recorded in GROUP_CATALOG. The monitor reads the real DUT ports listed
in GROUP_CATALOG[i]['source']; expected values come from the independent
model/checker, never from this file and never from a DUT output. The single
direct-signal group is the auxiliary self-check group (capture=False) and is
bound with trigger=RisingEdge(clock), fields=...
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Sequence, Tuple

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge

# ---------------------------------------------------------------------------
# Category vocabularies shared by bins and the future monitor. Names follow
# the verification specification so scenarios and bins cannot silently drift.
# ---------------------------------------------------------------------------

SSIT_READ_OUTCOMES = ("hit", "miss")
SSIT_READ_LANES = ("lane0", "lane1", "lane2_7")
SSIT_READ_REN_RELATION = ("first_ren", "consecutive_ren", "hold_ren0")
SSIT_READ_PREEMPT = ("none", "lane0_preempted", "lane1_preempted", "both_preempted")
SSIT_READ_ALIAS = ("unique", "same_ssid_other_lane", "alias_pc_same_ssid")
SSIT_READ_STABILITY = (
    "stable_after_read", "drifted_after_read", "not_rechecked",
)

SSIT_UPDATE_MERGE = (
    "dual_hit_min", "dual_hit_equal", "single_hit_load",
    "single_hit_store", "both_miss",
)
SSIT_UPDATE_ADDRESS = ("distinct", "same_address")

STRICT_SET_EVENT = ("same_ssid_set", "different_ssid_no_set")
STRICT_THRESHOLD_PHASE = ("before_threshold", "at_threshold_clear", "after_threshold")
STRICT_TIMEOUT_CONFIG = ("timeout_0", "timeout_1", "timeout_other")
STRICT_RESULT = ("strict_1", "strict_0", "not_observed")
STRICT_RESET_CLEAR = ("reset_asserted", "released_read", "not_applicable")

DISPATCH_TABLE_STATE = ("empty", "one_way", "two_way")
DISPATCH_SAME_BUNDLE_STORE = ("absent", "present")
DISPATCH_CONFIG_COMBOS = (
    "000", "100", "010", "001", "110", "101", "valid0_no_spec_load1",
)
DISPATCH_CONFIG_ISSTORE_CROSS = (
    "000_load", "000_store", "100_load", "100_store",
    "010_load", "010_store", "001_load", "001_store",
    "110_load", "110_store", "101_load", "101_store",
    "valid0_no_spec_load1",
)
DISPATCH_ISSTORE = ("load", "store")
DISPATCH_WAIT_RESULT = ("shouldwait_1", "shouldwait_0")
DISPATCH_STRICT_RESULT = ("strict_1", "strict_0")
DISPATCH_SQIDX_SOURCE = ("same_bundle_earlier", "table_newest", "none")
DISPATCH_GROUP_REPRESENTATIVES = ("g0", "g1", "g31", "g32", "g62", "g63", "other")

LFST_ALLOC_FILL = ("empty_to_one", "one_to_two", "full_overwrite")
LFST_ALLOC_NEG = ("not_a_negative", "valid0", "isstore0")
LFST_ALLOC_SAME_CYCLE = ("no_redirect", "redirect_clear_priority")
LFST_ALLOC_OVERWRITE = ("oldest_not_selected", "no_overwrite")
LFST_ALLOC_POINTER = ("same_bundle_advanced", "no_same_bundle")
LFST_SSID_GROUPS = tuple("g%02d" % index for index in range(64))

STORE_CLEAR_CLASS = (
    "hit_selected", "miss_sqidx", "disabled_storeSetHit0", "dual_lane_hit",
)
STORE_CLEAR_LANE = ("lane0", "lane1", "both")
STORE_CLEAR_REMAINING = ("group_empty", "other_way_visible")
STORE_CLEAR_EFFECT = ("target_not_selected", "unrelated_preserved")

REDIRECT_CLEAR_CLASS = (
    "same_first_ge", "cross_first_lt", "pointer_equals", "value_wrap",
    "clear_group_all", "none_cleared",
)
REDIRECT_SURVIVOR = ("older_retained", "none_retained")
REDIRECT_SAME_CYCLE = ("redirect_only", "redirect_and_alloc_priority")
REDIRECT_POINTER_FLAGS = (
    "first0_second0", "first0_second1", "first1_second0", "first1_second1",
)

RESET_PHASES = (
    "asserted", "released_first", "scrub_complete_1024", "post_scrub_extra",
)
RESET_CLEARED_STATE = ("lfst_empty", "strict_zero")
RESET_SCRUB_ADDRS = (
    "000", "001", "1ff", "200", "3fe", "3ff", "per64_representative",
    "not_sampled",
)
RESET_REBUILD = ("update_visible", "alloc_visible", "not_rebuilt")
RESET_VALID_TREATMENT = (
    "scrubbed_known_zero", "unresolved_valid_one",
    "x_or_old_undecidable", "unscrubbed_not_judged",
)

TOPREG_DELAY = ("registered_1_cycle", "direct_same_cycle")
TOPREG_FIELDS = (
    "mempred", "store_issue", "csr", "redirect", "dispatch_req", "ssit_read",
)
TOPREG_FIRST_CYCLE = ("skipped_undefined_first_cycle", "defined_sample")
TOPREG_CONFIG_EFFECT = (
    "lvpred_disable", "storeset_wait_store", "no_spec_load", "lvpred_timeout",
)

SELFCHECK_VALID = ("zero", "one")
SELFCHECK_PHASE = ("even", "odd")


def _bins(*names: str) -> Dict[str, Any]:
    """Return a Toffee bin map where each semantic name has a stable code."""
    return {name: Bin.values(index) for index, name in enumerate(names)}


def _category(options: Sequence[str], value: Any, field: str) -> int:
    """Map a monitor category to its bin code, failing loudly on drift."""
    try:
        return tuple(options).index(value)
    except ValueError:
        raise ValueError(
            "coverage snapshot field %r has unsupported value %r; expected %r"
            % (field, value, tuple(options))
        )


def _define_group(name: str, points: Sequence[Any], capture: bool) -> Any:
    """Create a CoverGroupDef while keeping the capture flag portable."""
    try:
        return CoverGroupDef(name, tuple(points), capture=capture)
    except TypeError:
        definition = CoverGroupDef(name, tuple(points))
        try:
            setattr(definition, "capture", capture)
        except Exception:
            pass
        return definition


# ---------------------------------------------------------------------------
# Formal groups. Every point description carries the exact requirement and
# checkpoint IDs from the accepted design and verification specifications.
# ---------------------------------------------------------------------------

GROUP_SSIT_READ = _define_group(
    "memctrl.ssit_read",
    (
        CoverPointDef(
            "result_valid", _bins(*SSIT_READ_OUTCOMES),
            description=(
                "C-SSIT-READ / R-SSIT-READ: valid at the ren+1 result phase on "
                "io_ssit2Rename_i_valid; S-SSIT-READ-HIT, S-SSIT-READ-MISS"
            ),
        ),
        CoverPointDef(
            "lane_class", _bins(*SSIT_READ_LANES),
            description=(
                "C-SSIT-READ / R-SSIT-READ: lane0/lane1 are update-preemptible; "
                "lane2..7 keep their own raddr; S-SSIT-READ-PREEMPT"
            ),
        ),
        CoverPointDef(
            "ren_relation", _bins(*SSIT_READ_REN_RELATION),
            description=(
                "C-SSIT-READ / R-SSIT-READ: first ren, back-to-back ren and "
                "ren=0 hold must be distinguishable; S-SSIT-READ-HIT/MISS"
            ),
        ),
        CoverPointDef(
            "update_preempt", _bins(*SSIT_READ_PREEMPT),
            description=(
                "C-SSIT-READ / R-SSIT-READ: registered update_valid replaces "
                "lane0 with ldpc and lane1 with stpc at the SSIT edge; "
                "S-SSIT-READ-PREEMPT, S-SSIT-READ-BYPASS"
            ),
        ),
        CoverPointDef(
            "ssid_alias", _bins(*SSIT_READ_ALIAS),
            description=(
                "C-SSIT-READ / R-SSIT-READ: distinct ssid, same ssid across "
                "lanes, and folded-PC alias of one ssid; CK-COVER-SSID-ALIAS; "
                "T1-SSIT-READ"
            ),
        ),
        CoverPointDef(
            "read_stability", _bins(*SSIT_READ_STABILITY),
            description=(
                "C-SSIT-READ / R-SSIT-READ: a read must not modify the table; "
                "re-reading the same legal address after the result phase must "
                "return the same valid/ssid/strict fields; T1-SSIT-READ"
            ),
        ),
    ),
    capture=True,
)

GROUP_SSIT_UPDATE = _define_group(
    "memctrl.ssit_update",
    (
        CoverPointDef(
            "merge_class", _bins(*SSIT_UPDATE_MERGE),
            description=(
                "C-SSIT-UPDATE / R-SSIT-UPDATE: dual hit takes the smaller old "
                "ssid, single-side hit propagates the old value, both-miss "
                "writes the new ssid; S-SSIT-UPDATE-MERGE"
            ),
        ),
        CoverPointDef(
            "address_relation", _bins(*SSIT_UPDATE_ADDRESS),
            description=(
                "C-SSIT-UPDATE / R-SSIT-UPDATE: distinct ldpc/stpc versus the "
                "same-address masked second port; S-SSIT-UPDATE-SAMEADDR"
            ),
        ),
    ),
    capture=True,
)

GROUP_SSIT_STRICT = _define_group(
    "memctrl.ssit_strict",
    (
        CoverPointDef(
            "set_event", _bins(*STRICT_SET_EVENT),
            description=(
                "C-SSIT-STRICT / R-SSIT-STRICT: strict set only when load and "
                "store are valid with the same computed ssid; S-STRICT-SET"
            ),
        ),
        CoverPointDef(
            "threshold_phase", _bins(*STRICT_THRESHOLD_PHASE),
            description=(
                "C-SSIT-STRICT / R-SSIT-STRICT: 14'h2000 (8192) edge threshold, "
                "independent of lvpred_timeout; S-STRICT-THRESHOLD-CLEAR"
            ),
        ),
        CoverPointDef(
            "timeout_config", _bins(*STRICT_TIMEOUT_CONFIG),
            description=(
                "C-SSIT-STRICT / R-SSIT-STRICT: repeat the threshold with two "
                "lvpred_timeout values; clearing must not change with timeout"
            ),
        ),
        CoverPointDef(
            "strict_result", _bins(*STRICT_RESULT),
            description=(
                "C-SSIT-STRICT / R-SSIT-STRICT: io_ssit2Rename_i_strict at the "
                "ren+1 result phase; write-edge same-cycle read is pre-write"
            ),
        ),
        CoverPointDef(
            "reset_clear", _bins(*STRICT_RESET_CLEAR),
            description=(
                "C-SSIT-STRICT / R-SSIT-STRICT and C-RESET / R-RESET: strict=0 "
                "asserted/released; strict=0 never proves valid was cleared; "
                "S-RESET-CLEAR, S-OD07-STRICT-VALID-PHASE"
            ),
        ),
    ),
    capture=True,
)

GROUP_DISPATCH_WAIT = _define_group(
    "memctrl.dispatch_wait",
    (
        CoverPointDef(
            "table_state", _bins(*DISPATCH_TABLE_STATE),
            description=(
                "C-DISPATCH-WAIT / R-DISPATCH-WAIT: independent LFST model "
                "empty/one-way/two-way; S-DISPATCH-HIT, S-DISPATCH-MISS"
            ),
        ),
        CoverPointDef(
            "same_bundle_store", _bins(*DISPATCH_SAME_BUNDLE_STORE),
            description=(
                "C-DISPATCH-WAIT / R-DISPATCH-WAIT: earlier same-ssid store in "
                "the bundle changes the selected sqIdx; S-DISPATCH-SAMEBUNDLE"
            ),
        ),
        CoverPointDef(
            "config_combo", _bins(*DISPATCH_CONFIG_COMBOS),
            description=(
                "C-DISPATCH-WAIT / R-DISPATCH-WAIT: (lvpred_disable, "
                "storeset_wait_store, no_spec_load) = 000/100/010/001/110/101 "
                "plus req.valid=0 and no_spec_load=1 control; "
                "S-DISPATCH-CONFIG-TRIM"
            ),
        ),
        CoverPointDef(
            "isstore", _bins(*DISPATCH_ISSTORE),
            description=(
                "C-DISPATCH-WAIT / R-DISPATCH-WAIT: load versus store selects "
                "the storeset_wait_store trimming branch"
            ),
        ),
        CoverPointDef(
            "wait_result", _bins(*DISPATCH_WAIT_RESULT),
            description=(
                "C-DISPATCH-WAIT / R-DISPATCH-WAIT: "
                "io_dispatchLFSTio_resp_i_bits_shouldWait sampled with "
                "req.valid=1; S-DISPATCH-HIT, S-DISPATCH-MISS"
            ),
        ),
        CoverPointDef(
            "strict_wait_result", _bins(*DISPATCH_STRICT_RESULT),
            description=(
                "C-DISPATCH-WAIT / R-DISPATCH-WAIT: "
                "io_dispatchLFSTio_resp_i_bits_strictShouldWait is not trimmed "
                "by lvpred_disable"
            ),
        ),
        CoverPointDef(
            "sqidx_source", _bins(*DISPATCH_SQIDX_SOURCE),
            description=(
                "C-DISPATCH-WAIT / R-DISPATCH-WAIT: sqIdx from the earlier "
                "same-bundle store or newest valid way; shouldWait=0 remains out "
                "of comparison per OD-02; S-OD02-SQIDX-UNDEF"
            ),
        ),
        CoverPointDef(
            "group_representative", _bins(*DISPATCH_GROUP_REPRESENTATIVES),
            description=(
                "C-DISPATCH-WAIT / R-DISPATCH-WAIT: representative ssid groups "
                "0,1,31,32,62,63 plus other; verification sampling rationale"
            ),
        ),
        CoverPointDef(
            "config_isstore_cross", _bins(*DISPATCH_CONFIG_ISSTORE_CROSS),
            description=(
                "C-DISPATCH-WAIT / R-DISPATCH-WAIT: required cross of the three "
                "CSR switches with isstore, plus the req.valid=0 and "
                "no_spec_load=1 control; T4-DISPATCH-WAIT, D5"
            ),
        ),
    ),
    capture=True,
)

GROUP_LFST_ALLOC = _define_group(
    "memctrl.lfst_alloc",
    (
        CoverPointDef(
            "fill_transition", _bins(*LFST_ALLOC_FILL),
            description=(
                "C-LFST-ALLOC / R-LFST-ALLOC: empty-to-one, one-to-two, and "
                "full overwrite of the oldest item; S-LFST-ALLOC-2WAY"
            ),
        ),
        CoverPointDef(
            "ssid_group", _bins(*LFST_SSID_GROUPS),
            description=(
                "C-LFST-ALLOC / R-LFST-ALLOC: every one of the 64 ssid groups "
                "for the 2-way-full obligation; CK-COVER-FULL-2WAY, "
                "S-LFST-ALLOC-FULL"
            ),
        ),
        CoverPointDef(
            "neg_control", _bins(*LFST_ALLOC_NEG),
            description=(
                "C-LFST-ALLOC / R-LFST-ALLOC: req.valid=0 and isstore=0 must "
                "not allocate; S-LFST-ALLOC-NEG"
            ),
        ),
        CoverPointDef(
            "same_cycle", _bins(*LFST_ALLOC_SAME_CYCLE),
            description=(
                "C-LFST-ALLOC / R-LFST-ALLOC and C-LFST-REDIRECT / "
                "R-LFST-REDIRECT: redirect clear has priority over a same-edge "
                "allocation; S-REDIRECT-PRIORITY"
            ),
        ),
        CoverPointDef(
            "overwrite", _bins(*LFST_ALLOC_OVERWRITE),
            description=(
                "C-LFST-ALLOC / R-LFST-ALLOC: overwritten oldest sqIdx must not "
                "be selectable again; OD-03 limits same-cycle two-way view"
            ),
        ),
        CoverPointDef(
            "write_pointer", _bins(*LFST_ALLOC_POINTER),
            description=(
                "C-LFST-ALLOC / R-LFST-ALLOC: an earlier same-bundle store of "
                "the same ssid advances the write pointer, so allocPtr becomes "
                "write_pointer-1; S-DISPATCH-SAMEBUNDLE, T5-LFST-ALLOC"
            ),
        ),
    ),
    capture=True,
)

GROUP_LFST_STORE_CLEAR = _define_group(
    "memctrl.lfst_store_clear",
    (
        CoverPointDef(
            "clear_class", _bins(*STORE_CLEAR_CLASS),
            description=(
                "C-LFST-STORE-CLEAR / R-LFST-STORE-CLEAR: hit selected item, "
                "sqIdx mismatch, storeSetHit=0, and two-lane same-edge clear; "
                "S-STORE-CLEAR-HIT/MISS/DUAL"
            ),
        ),
        CoverPointDef(
            "lane", _bins(*STORE_CLEAR_LANE),
            description=(
                "C-LFST-STORE-CLEAR / R-LFST-STORE-CLEAR: io_stIn_0 and "
                "io_stIn_1 are independent clear lanes"
            ),
        ),
        CoverPointDef(
            "remaining", _bins(*STORE_CLEAR_REMAINING),
            description=(
                "C-LFST-STORE-CLEAR / R-LFST-STORE-CLEAR: after clear the group "
                "may be empty or the other way still visible; shouldWait alone "
                "is insufficient; S-STORE-CLEAR-HIT"
            ),
        ),
        CoverPointDef(
            "target_effect", _bins(*STORE_CLEAR_EFFECT),
            description=(
                "C-LFST-STORE-CLEAR / R-LFST-STORE-CLEAR: target sqIdx no "
                "longer selected while unrelated way remains; SC-GAP-01 keeps "
                "the non-selected way outside this claim"
            ),
        ),
    ),
    capture=True,
)

GROUP_LFST_REDIRECT = _define_group(
    "memctrl.lfst_redirect",
    (
        CoverPointDef(
            "clear_class", _bins(*REDIRECT_CLEAR_CLASS),
            description=(
                "C-LFST-REDIRECT / R-LFST-REDIRECT: first_flag-same clears "
                "{second_flag,value} >= pointer, first_flag-different clears the "
                "smaller side; pointer-equal, value wrap and clear-all are "
                "boundaries; S-REDIRECT-CLEAR"
            ),
        ),
        CoverPointDef(
            "survivor", _bins(*REDIRECT_SURVIVOR),
            description=(
                "C-LFST-REDIRECT / R-LFST-REDIRECT: the older item must survive "
                "when it is outside the clear set; S-REDIRECT-CLEAR"
            ),
        ),
        CoverPointDef(
            "same_cycle_alloc", _bins(*REDIRECT_SAME_CYCLE),
            description=(
                "C-LFST-REDIRECT / R-LFST-REDIRECT: redirect clear is applied "
                "before a same-edge allocation in the final valid expression; "
                "S-REDIRECT-PRIORITY"
            ),
        ),
        CoverPointDef(
            "pointer_flags", _bins(*REDIRECT_POINTER_FLAGS),
            description=(
                "C-LFST-REDIRECT / R-LFST-REDIRECT: both flag bits of the 8-bit "
                "ring pointer are exercised, including the 0x3F to 0x00 wrap"
            ),
        ),
    ),
    capture=True,
)

GROUP_RESET_RECOVERY = _define_group(
    "memctrl.reset_recovery",
    (
        CoverPointDef(
            "phase", _bins(*RESET_PHASES),
            description=(
                "C-RESET / R-RESET: reset asserted, release first edge, full "
                "1024-edge scrub completion, and post-scrub extra observation; "
                "S-RESET-CLEAR, S-RESET-SCRUB-1024"
            ),
        ),
        CoverPointDef(
            "cleared_state", _bins(*RESET_CLEARED_STATE),
            description=(
                "C-RESET / R-RESET: LFST has no valid item and SSIT strict reads "
                "0; strict=0 does not prove valid was cleared"
            ),
        ),
        CoverPointDef(
            "scrub_addr_class", _bins(*RESET_SCRUB_ADDRS),
            description=(
                "C-RESET / R-RESET: scrub sentinels 0x000,0x001,0x1FF,0x200, "
                "0x3FE,0x3FF plus one representative per 64-address region; the "
                "full order comes from the independent scrub model"
            ),
        ),
        CoverPointDef(
            "rebuild", _bins(*RESET_REBUILD),
            description=(
                "C-RESET / R-RESET: after scrub a new SSIT update and a new LFST "
                "allocation become visible again; S-RESET-REBUILD"
            ),
        ),
        CoverPointDef(
            "valid_treatment", _bins(*RESET_VALID_TREATMENT),
            description=(
                "C-UNINIT / R-UNINIT observable part only: scrubbed addresses "
                "may be judged valid=0; valid=1 with an unknown source is "
                "unresolved; X/old values and never-written addresses are "
                "classified, never PASS/FAIL; S-UNINIT-READ (open), T10-UNINIT"
            ),
        ),
    ),
    capture=True,
)

GROUP_TOP_REG = _define_group(
    "memctrl.top_reg",
    (
        CoverPointDef(
            "delay_class", _bins(*TOPREG_DELAY),
            description=(
                "C-TOP-REG / R-TOP-REG: registered mempred/storeIssue/csr fields "
                "take effect exactly one cycle later while redirect, "
                "dispatch.req and SSIT read ports are same-cycle; "
                "S-TOPREG-DELAY, S-TOPREG-DIRECT"
            ),
        ),
        CoverPointDef(
            "field_class", _bins(*TOPREG_FIELDS),
            description=(
                "C-TOP-REG / R-TOP-REG: the 19 top-level registers are observed "
                "only through downstream effects, never by direct read; OD-06"
            ),
        ),
        CoverPointDef(
            "first_cycle", _bins(*TOPREG_FIRST_CYCLE),
            description=(
                "C-TOP-REG / R-TOP-REG: the first cycle after reset release is "
                "undefined for the unreset 19 registers and is not a defined "
                "sample; R-UNINIT"
            ),
        ),
        CoverPointDef(
            "config_effect", _bins(*TOPREG_CONFIG_EFFECT),
            description=(
                "C-TOP-REG / R-TOP-REG: each CSR field is observed at its "
                "post-register effect cycle: lvpred_disable, "
                "storeset_wait_store, no_spec_load, lvpred_timeout"
            ),
        ),
    ),
    capture=True,
)

# ---------------------------------------------------------------------------
# Auxiliary self-check group. capture=False and not functional coverage.
# ---------------------------------------------------------------------------

GROUP_SELFCHECK_PROBE = _define_group(
    "memctrl.selfcheck.probe",
    (
        CoverPointDef(
            "probe_valid", _bins(*SELFCHECK_VALID),
            description=(
                "SELFCHECK ONLY: local one-bit signal sanity probe. This group is "
                "capture=False and makes no R-*/C-* functional claim."
            ),
        ),
        CoverPointDef(
            "phase_parity", _bins(*SELFCHECK_PHASE),
            description=(
                "SELFCHECK ONLY: local sampling-phase parity probe used by "
                "report() assertions; does not model DUT behaviour."
            ),
        ),
    ),
    capture=False,
)

# ---------------------------------------------------------------------------
# Catalog: group name to checkpoint, requirement, scenario and sampling
# contract. This is the machine-readable traceability source.
# ---------------------------------------------------------------------------

GROUP_CATALOG = (
    {
        "group": "memctrl.ssit_read",
        "definition": GROUP_SSIT_READ,
        "checkpoints": ("C-SSIT-READ",),
        "requirements": ("R-SSIT-READ",),
        "scenarios": (
            "S-SSIT-READ-HIT", "S-SSIT-READ-MISS", "S-SSIT-READ-PREEMPT",
            "S-SSIT-READ-BYPASS", "S-OD07-STRICT-VALID-PHASE",
        ),
        "sampling": "transaction_snapshot",
        "phase": (
            "Sample io_ssit2Rename_0..7 valid/ssid/strict on the cycle after a "
            "ren edge; conflict categories come from the registered update/ren "
            "history at that edge, never from the result value."
        ),
        "source": (
            "io_ssit2Rename_0..7_valid/ssid/strict, io_mdpFoldPcVecVld_0..7, "
            "io_mdpFlodPcVec_0..7, io_memPredUpdate_valid/ldpc/stpc"
        ),
        "stimulus_entry": (
            "legal update history plus 8-lane ren from S-SSIT-READ-* "
            "docs/spec/verification/MemCtrl.md"
        ),
        "check_entry": (
            "later env/checker compares against the independent SSIT shadow "
            "array; coverage.py does not generate expected values"
        ),
        "capture": True,
    },
    {
        "group": "memctrl.ssit_update",
        "definition": GROUP_SSIT_UPDATE,
        "checkpoints": ("C-SSIT-UPDATE",),
        "requirements": ("R-SSIT-UPDATE",),
        "scenarios": ("S-SSIT-UPDATE-MERGE", "S-SSIT-UPDATE-SAMEADDR"),
        "sampling": "transaction_snapshot",
        "phase": (
            "Sample on the accepted io_memPredUpdate edge and classify from the "
            "accepted update history; read-back is compared later at >=5 cycles "
            "on io_ssit2Rename_*."
        ),
        "source": (
            "io_memPredUpdate_valid, io_memPredUpdate_ldpc, "
            "io_memPredUpdate_stpc"
        ),
        "stimulus_entry": "legal ldpc/stpc updates from S-SSIT-UPDATE-*",
        "check_entry": (
            "later env/checker compares the post-write read-back against the "
            "independent dual-port merge model"
        ),
        "capture": True,
    },
    {
        "group": "memctrl.ssit_strict",
        "definition": GROUP_SSIT_STRICT,
        "checkpoints": ("C-SSIT-STRICT",),
        "requirements": ("R-SSIT-STRICT",),
        "scenarios": (
            "S-STRICT-SET", "S-STRICT-THRESHOLD-CLEAR",
            "S-OD07-STRICT-VALID-PHASE",
        ),
        "sampling": "transaction_snapshot",
        "phase": (
            "Sample strict at the ren+1 result phase; threshold_phase and "
            "set_event come from the independent strict model at the write edge. "
            "A write-edge same-cycle read is recorded as pre-write only."
        ),
        "source": (
            "io_ssit2Rename_0..7_strict, io_memPredUpdate_valid/ldpc/stpc, "
            "io_csrCtrl_lvpred_timeout"
        ),
        "stimulus_entry": (
            "load/store same-ssid update then 8191/8193-edge window from "
            "S-STRICT-SET and S-STRICT-THRESHOLD-CLEAR"
        ),
        "check_entry": (
            "later env/checker compares set/clear against the independent strict "
            "bit model; full-table claims are limited to read addresses"
        ),
        "capture": True,
    },
    {
        "group": "memctrl.dispatch_wait",
        "definition": GROUP_DISPATCH_WAIT,
        "checkpoints": ("C-DISPATCH-WAIT",),
        "requirements": ("R-DISPATCH-WAIT",),
        "scenarios": (
            "S-DISPATCH-HIT", "S-DISPATCH-MISS", "S-DISPATCH-SAMEBUNDLE",
            "S-DISPATCH-CONFIG-TRIM", "S-OD01-RESP-NOREQ",
            "S-OD02-SQIDX-UNDEF",
        ),
        "sampling": "transaction_snapshot",
        "phase": (
            "Sample io_dispatchLFSTio_resp_i_* on the same edge as "
            "io_dispatchLFSTio_req_i_valid=1. req.valid=0 samples are only the "
            "no_spec_load control and define no request or sqIdx result."
        ),
        "source": (
            "io_dispatchLFSTio_req_0..7_valid/isstore/ssid/sqIdx_*, "
            "io_dispatchLFSTio_resp_0..7_shouldWait/strictShouldWait/sqIdx_*, "
            "io_csrCtrl_lvpred_disable/no_spec_load/storeset_wait_store"
        ),
        "stimulus_entry": "legal dispatch bundle and CSR config from S-DISPATCH-*",
        "check_entry": (
            "later env/checker compares against the independent 64x2 LFST model "
            "and boolean trim model; shouldWait=0 sqIdx stays out per OD-02"
        ),
        "capture": True,
    },
    {
        "group": "memctrl.lfst_alloc",
        "definition": GROUP_LFST_ALLOC,
        "checkpoints": ("C-LFST-ALLOC",),
        "requirements": ("R-LFST-ALLOC",),
        "scenarios": (
            "S-LFST-ALLOC-2WAY", "S-LFST-ALLOC-FULL", "S-LFST-ALLOC-NEG",
            "S-OD03-TWO-WAY-SAMECYCLE", "S-REDIRECT-PRIORITY",
        ),
        "sampling": "transaction_snapshot",
        "phase": (
            "Sample on the accepted dispatch allocation edge; fill_transition, "
            "overwrite and same_cycle come from the independent model before and "
            "after that edge. A same-edge query observes the pre-write state."
        ),
        "source": (
            "io_dispatchLFSTio_req_0..7_valid/isstore/ssid/sqIdx_*, "
            "io_sqRedirectPtr_valid/first_flag/second_flag/value"
        ),
        "stimulus_entry": (
            "legal store allocations including >2 per group and negative "
            "controls from S-LFST-ALLOC-*"
        ),
        "check_entry": (
            "later env/checker compares selected sqIdx and survival against the "
            "independent 64x2 table model; bins alone are not PASS evidence"
        ),
        "capture": True,
    },
    {
        "group": "memctrl.lfst_store_clear",
        "definition": GROUP_LFST_STORE_CLEAR,
        "checkpoints": ("C-LFST-STORE-CLEAR",),
        "requirements": ("R-LFST-STORE-CLEAR",),
        "scenarios": (
            "S-STORE-CLEAR-HIT", "S-STORE-CLEAR-MISS", "S-STORE-CLEAR-DUAL",
        ),
        "sampling": "transaction_snapshot",
        "phase": (
            "Sample on the accepted io_stIn_0/1 edge; the clear takes effect "
            "about two cycles later (top register + LFST edge). The monitor "
            "later queries at >=2 cycles and compares the selected sqIdx."
        ),
        "source": (
            "io_stIn_0/1_valid/ssid/sqIdx_first_flag/sqIdx_second_flag/"
            "sqIdx_value/storeSetHit, io_dispatchLFSTio_req_i_valid, "
            "io_dispatchLFSTio_resp_i_shouldWait/sqIdx_*"
        ),
        "stimulus_entry": "legal store.issue hit/miss/dual-lane from S-STORE-CLEAR-*",
        "check_entry": (
            "later env/checker compares the post-clear selected sqIdx against the "
            "independent LFST model; shouldWait alone is insufficient"
        ),
        "capture": True,
    },
    {
        "group": "memctrl.lfst_redirect",
        "definition": GROUP_LFST_REDIRECT,
        "checkpoints": ("C-LFST-REDIRECT",),
        "requirements": ("R-LFST-REDIRECT",),
        "scenarios": ("S-REDIRECT-CLEAR", "S-REDIRECT-PRIORITY"),
        "sampling": "transaction_snapshot",
        "phase": (
            "Sample on the io_sqRedirectPtr_valid edge and classify with the "
            "independent ring-comparison model. A same-edge allocation records "
            "the clear-priority bin; the post-edge query supplies survival."
        ),
        "source": (
            "io_sqRedirectPtr_valid/first_flag/second_flag/value, "
            "io_dispatchLFSTio_req_i_valid/isstore/ssid/sqIdx_*, "
            "io_dispatchLFSTio_resp_i_shouldWait/sqIdx_*"
        ),
        "stimulus_entry": (
            "legal pointer boundaries (equal, newer-by-one, older-by-one, "
            "0x3F to 0x00 wrap, whole group) from S-REDIRECT-*"
        ),
        "check_entry": (
            "later env/checker compares the surviving set against the "
            "independent 8-bit ring model; OD-03/OD-04 limit group claims"
        ),
        "capture": True,
    },
    {
        "group": "memctrl.reset_recovery",
        "definition": GROUP_RESET_RECOVERY,
        "checkpoints": ("C-RESET", "C-UNINIT"),
        "requirements": ("R-RESET", "R-UNINIT"),
        "scenarios": (
            "S-RESET-CLEAR", "S-RESET-SCRUB-1024", "S-RESET-REBUILD",
            "S-OD04-FULL-TABLE-EMPTY", "S-UNINIT-READ",
        ),
        "sampling": "transaction_snapshot",
        "phase": (
            "Sample around the asynchronous reset (asserted, release first edge, "
            "1024-edge scrub completion, one extra edge). Scrub address order is "
            "classified from the independent 0..0x3FF model, not a DUT counter; "
            "unscrubbed addresses remain not judged."
        ),
        "source": (
            "reset, io_dispatchLFSTio_req_i_valid, "
            "io_dispatchLFSTio_resp_i_shouldWait, io_ssit2Rename_i_valid/strict, "
            "io_mdpFoldPcVecVld_i, io_mdpFlodPcVec_i"
        ),
        "stimulus_entry": (
            "asynchronous reset pulse with pre-existing LFST/SSIT/strict state "
            "then rebuild from S-RESET-*"
        ),
        "check_entry": (
            "later env/checker compares cleared state and scrubbed read "
            "addresses against the independent reset/scrub model; unresolved "
            "valid values are classified, never PASS/FAIL"
        ),
        "capture": True,
    },
    {
        "group": "memctrl.top_reg",
        "definition": GROUP_TOP_REG,
        "checkpoints": ("C-TOP-REG",),
        "requirements": ("R-TOP-REG",),
        "scenarios": ("S-TOPREG-DELAY", "S-TOPREG-DIRECT"),
        "sampling": "transaction_snapshot",
        "phase": (
            "Sample the downstream effect cycle of each externally applied "
            "field: registered mempred/storeIssue/csr fields appear exactly one "
            "cycle later; redirect/dispatch.req/SSIT ren appear same-cycle. The "
            "first cycle after reset release is skipped."
        ),
        "source": (
            "io_memPredUpdate_*, io_stIn_0/1_*, io_csrCtrl_*, io_sqRedirectPtr_*, "
            "io_dispatchLFSTio_req_i_*, io_dispatchLFSTio_resp_i_*, "
            "io_mdpFoldPcVecVld_i, io_mdpFlodPcVec_i, io_ssit2Rename_i_*"
        ),
        "stimulus_entry": (
            "per-field apply edge plus effect edge from S-TOPREG-DELAY and "
            "S-TOPREG-DIRECT"
        ),
        "check_entry": (
            "later env/checker compares downstream effects against the "
            "independent per-cycle input history; 19 registers are never read "
            "directly (OD-06)"
        ),
        "capture": True,
    },
)

AUX_GROUP_CATALOG = (
    {
        "group": "memctrl.selfcheck.probe",
        "definition": GROUP_SELFCHECK_PROBE,
        "checkpoints": (),
        "requirements": (),
        "scenarios": (),
        "sampling": "direct_signal_bind",
        "phase": "RisingEdge(clock) with fields to a real one-bit probe signal",
        "source": "one local real signal plus the DUT clock",
        "stimulus_entry": "self-check fixture only; no functional scenario",
        "check_entry": "selfcheck_report() local report assertion only",
        "capture": False,
    },
)

# Explicit group -> checkpoint -> scenario constants table required by the
# stage. GROUP_CATALOG remains the single source of truth; this derived table
# keeps the mapping visible in one place and is re-checked by verify_catalog().
GROUP_TRACE_TABLE = {
    entry["group"]: {
        "checkpoint": entry["checkpoints"],
        "scenario": entry["scenarios"],
    }
    for entry in GROUP_CATALOG
}

# Category vocabulary from docs/spec/verification/MemCtrl.md. The verification
# spec requires T0..T11 / H-LEGAL-INPUT to survive into coverage bins and test
# scenario markers, so the mapping is explicit and machine-checked.
GROUP_CATEGORIES = {
    "memctrl.top_reg": ("T0-TOP-REG",),
    "memctrl.ssit_read": ("T1-SSIT-READ",),
    "memctrl.ssit_update": ("T2-SSIT-UPDATE",),
    "memctrl.ssit_strict": ("T3-SSIT-STRICT",),
    "memctrl.dispatch_wait": ("T4-DISPATCH-WAIT",),
    "memctrl.lfst_alloc": ("T5-LFST-ALLOC",),
    "memctrl.lfst_store_clear": ("T6-LFST-STORE-CLEAR",),
    "memctrl.lfst_redirect": ("T7-LFST-REDIRECT",),
    "memctrl.reset_recovery": ("T8-RESET-RECOVERY", "T10-UNINIT"),
}

CHECKPOINT_CATEGORIES = {
    "C-TOP-REG": ("T0-TOP-REG",),
    "C-SSIT-READ": ("T1-SSIT-READ",),
    "C-SSIT-UPDATE": ("T2-SSIT-UPDATE",),
    "C-SSIT-STRICT": ("T3-SSIT-STRICT",),
    "C-DISPATCH-WAIT": ("T4-DISPATCH-WAIT",),
    "C-LFST-ALLOC": ("T5-LFST-ALLOC",),
    "C-LFST-STORE-CLEAR": ("T6-LFST-STORE-CLEAR",),
    "C-LFST-REDIRECT": ("T7-LFST-REDIRECT",),
    "C-RESET": ("T8-RESET-RECOVERY",),
    "C-UNINIT": ("T10-UNINIT",),
    "C-PARAMS": ("T9-PARAMS",),
    "C-SCRUB-PERIOD": ("T11-SCRUB-PERIOD",),
    "C-LEGAL-INPUT": ("H-LEGAL-INPUT",),
}

# Coverage-model policy. The accepted design spec records no quantitative
# percentage or per-bin minimum (EXIT-02 is open), so no threshold is invented
# here and no declared bin is ignored or down-weighted. A reached bin is still
# only a sampling fact, not a field comparison and not hardware PASS.
COVERAGE_POLICY = {
    "goal": (
        "reach every declared formal bin on legal stimulus; no quantitative "
        "percentage or per-bin minimum is defined by the accepted specs"
    ),
    "hit_threshold": (
        "one observed occurrence per declared bin before a scenario may claim "
        "that bin was reached; reached is not a comparison and not PASS"
    ),
    "weight": "uniform; no bin is down-weighted and no weighted goal is used",
    "ignore": (),
    "cross_scope": (
        "DISPATCH_CONFIG_ISSTORE_CROSS is the required CSR x isstore cross, "
        "including the req.valid=0/no_spec_load control; no other full "
        "Cartesian product is claimed"
    ),
    "open_scope": (
        "C-PARAMS is static only; C-SCRUB-PERIOD and C-LEGAL-INPUT have no "
        "fabricated dynamic bins; C-UNINIT bins classify values and never "
        "judge them PASS/FAIL"
    ),
}

# Machine-readable checkpoint -> coverage-implementation association consumed by
# the stage 7.2.1 batch check. One entry per design checkpoint from
# ut_project/docs/spec/design/MemCtrl.md. Each entry records the concrete group,
# its semantic points, the intended sampling entry/phase, the legal stimulus
# entry and the comparison location. Static/open checkpoints are marked with a
# status and reason instead of a fabricated dynamic bin. Presence here is a
# definition association only: it is not a hit, not a run, and not PASS.
coverage_checks = {
    "C-TOP-REG": {
        "requirement": "R-TOP-REG",
        "group": "memctrl.top_reg",
        "coverage_points": ("delay_class", "field_class", "first_cycle", "config_effect"),
        "sampling_entry": "sample_top_reg",
        "sampling_method": "transaction_snapshot",
        "phase": "downstream effect cycle of each applied field; reset-release first cycle skipped",
        "legal_stimulus": "S-TOPREG-DELAY / S-TOPREG-DIRECT",
        "comparison": "later env/checker vs independent per-cycle input history; 19 registers never read",
        "status": "implemented",
    },
    "C-SSIT-READ": {
        "requirement": "R-SSIT-READ",
        "group": "memctrl.ssit_read",
        "coverage_points": ("result_valid", "lane_class", "ren_relation", "update_preempt", "ssid_alias", "read_stability"),
        "sampling_entry": "sample_ssit_read",
        "sampling_method": "transaction_snapshot",
        "phase": "ren+1 result phase; conflict classes from registered update/ren history, never from result",
        "legal_stimulus": "S-SSIT-READ-HIT/MISS/PREEMPT/BYPASS",
        "comparison": "later env/checker vs independent SSIT shadow array per lane/address/field",
        "status": "implemented",
    },
    "C-SSIT-UPDATE": {
        "requirement": "R-SSIT-UPDATE",
        "group": "memctrl.ssit_update",
        "coverage_points": ("merge_class", "address_relation"),
        "sampling_entry": "sample_ssit_update",
        "sampling_method": "transaction_snapshot",
        "phase": "accepted io_memPredUpdate edge; read-back compared later at >=5 cycles",
        "legal_stimulus": "S-SSIT-UPDATE-MERGE / S-SSIT-UPDATE-SAMEADDR",
        "comparison": "later env/checker vs independent dual-port merge model",
        "status": "implemented",
    },
    "C-SSIT-STRICT": {
        "requirement": "R-SSIT-STRICT",
        "group": "memctrl.ssit_strict",
        "coverage_points": ("set_event", "threshold_phase", "timeout_config", "strict_result", "reset_clear"),
        "sampling_entry": "sample_ssit_strict",
        "sampling_method": "transaction_snapshot",
        "phase": "ren+1 result phase; write-edge same-cycle read recorded as pre-write only",
        "legal_stimulus": "S-STRICT-SET / S-STRICT-THRESHOLD-CLEAR",
        "comparison": "later env/checker vs independent strict bit model; claims limited to read addresses",
        "status": "implemented",
    },
    "C-DISPATCH-WAIT": {
        "requirement": "R-DISPATCH-WAIT",
        "group": "memctrl.dispatch_wait",
        "coverage_points": ("table_state", "same_bundle_store", "config_combo", "config_isstore_cross", "isstore", "wait_result", "strict_wait_result", "sqidx_source", "group_representative"),
        "sampling_entry": "sample_dispatch_wait",
        "sampling_method": "transaction_snapshot",
        "phase": "same edge as io_dispatchLFSTio_req_i_valid=1; valid=0 is only the no_spec_load control",
        "legal_stimulus": "S-DISPATCH-HIT/MISS/SAMEBUNDLE/CONFIG-TRIM",
        "comparison": "later env/checker vs independent 64x2 LFST and boolean trim model",
        "status": "implemented",
    },
    "C-LFST-ALLOC": {
        "requirement": "R-LFST-ALLOC",
        "group": "memctrl.lfst_alloc",
        "coverage_points": ("fill_transition", "ssid_group", "neg_control", "same_cycle", "overwrite", "write_pointer"),
        "sampling_entry": "sample_lfst_alloc",
        "sampling_method": "transaction_snapshot",
        "phase": "accepted dispatch allocation edge; same-edge query observes pre-write state",
        "legal_stimulus": "S-LFST-ALLOC-2WAY/FULL/NEG; S-OD03-TWO-WAY-SAMECYCLE",
        "comparison": "later env/checker vs independent 64x2 table model; bins alone are not PASS",
        "status": "implemented",
    },
    "C-LFST-STORE-CLEAR": {
        "requirement": "R-LFST-STORE-CLEAR",
        "group": "memctrl.lfst_store_clear",
        "coverage_points": ("clear_class", "lane", "remaining", "target_effect"),
        "sampling_entry": "sample_lfst_store_clear",
        "sampling_method": "transaction_snapshot",
        "phase": "accepted io_stIn_0/1 edge; effect queried later at >=2 cycles",
        "legal_stimulus": "S-STORE-CLEAR-HIT/MISS/DUAL",
        "comparison": "later env/checker vs independent LFST model; shouldWait alone insufficient",
        "status": "implemented",
    },
    "C-LFST-REDIRECT": {
        "requirement": "R-LFST-REDIRECT",
        "group": "memctrl.lfst_redirect",
        "coverage_points": ("clear_class", "survivor", "same_cycle_alloc", "pointer_flags"),
        "sampling_entry": "sample_lfst_redirect",
        "sampling_method": "transaction_snapshot",
        "phase": "io_sqRedirectPtr_valid edge; same-edge allocation records clear priority",
        "legal_stimulus": "S-REDIRECT-CLEAR / S-REDIRECT-PRIORITY",
        "comparison": "later env/checker vs independent 8-bit ring model; OD-03/OD-04 bound claims",
        "status": "implemented",
    },
    "C-RESET": {
        "requirement": "R-RESET",
        "group": "memctrl.reset_recovery",
        "coverage_points": ("phase", "cleared_state", "scrub_addr_class", "rebuild"),
        "sampling_entry": "sample_reset_recovery",
        "sampling_method": "transaction_snapshot",
        "phase": "around async reset: asserted, release first edge, 1024-edge scrub completion, one extra edge",
        "legal_stimulus": "S-RESET-CLEAR / S-RESET-SCRUB-1024 / S-RESET-REBUILD",
        "comparison": "later env/checker vs independent reset/scrub model; unresolved valid not PASS/FAIL",
        "status": "implemented",
    },
    "C-UNINIT": {
        "requirement": "R-UNINIT",
        "group": "memctrl.reset_recovery",
        "coverage_points": ("valid_treatment",),
        "sampling_entry": "sample_reset_recovery",
        "sampling_method": "transaction_snapshot",
        "phase": "reset/scrub observation; unscrubbed addresses recorded as not_judged",
        "legal_stimulus": "S-UNINIT-READ",
        "comparison": "later env/checker classifies scrubbed-known-zero vs unscrubbed-not-judged",
        "status": "implemented",
    },
    "C-PARAMS": {
        "requirement": "R-PARAMS",
        "group": "memctrl.top_reg",
        "coverage_points": ("config_effect", "field_class"),
        "sampling_entry": "sample_top_reg",
        "sampling_method": "transaction_snapshot",
        "phase": "only the observable downstream effect of lvpred_timeout and the three 1-bit CSR switches",
        "legal_stimulus": "S-PARAMS-GENERIC (static) plus S-TOPREG-DELAY/TOPREG-DIRECT effect runs",
        "comparison": "static capacity/width/threshold check in the design spec; no fabricated constant bins",
        "status": "static_observable_only",
        "reason": "C-PARAMS is a static check; only its observable downstream effects are covered.",
    },
    "C-SCRUB-PERIOD": {
        "requirement": "R-SCRUB-PERIOD",
        "group": "memctrl.reset_recovery",
        "coverage_points": ("scrub_addr_class",),
        "sampling_entry": "sample_reset_recovery",
        "sampling_method": "transaction_snapshot",
        "phase": "observable 1024-edge scrub address classes; trigger period is not binned",
        "legal_stimulus": "S-SCRUB-PERIOD (open) plus S-RESET-SCRUB-1024 observable run",
        "comparison": "open trigger contract: only observable valid transitions are classified",
        "status": "open_period_observable_only",
        "reason": "Scrub trigger bit slice/shift/counter init not independently confirmed; no trigger bins built.",
    },
    "C-LEGAL-INPUT": {
        "requirement": "R-LEGAL-INPUT",
        "group": "unbuilt:C-LEGAL-INPUT",
        "coverage_points": (),
        "sampling_entry": None,
        "sampling_method": None,
        "phase": "no sampling edge: legal source domain is an open contract",
        "legal_stimulus": "S-LEGAL-INPUT-DOMAIN (open)",
        "comparison": "no comparator until the producer/CSR/rename interfaces define the legal domain and reset sequence",
        "status": "open_domain_not_built",
        "reason": "Legal input domain and reset sequence are open (OPEN-ENV-01); no dynamic bin is fabricated.",
    },
}

# Checkpoints intentionally not given a fabricated dynamic group.
UNBUILT_CHECKPOINTS = {
    "C-PARAMS": {
        "requirement": "R-PARAMS",
        "scenario": "S-PARAMS-GENERIC",
        "reason": (
            "Static capacity/width/threshold check only; a dynamic bin would "
            "pretend to observe constants with no functional transaction."
        ),
        "next_action": "Keep the static check in the design/verification spec.",
    },
    "C-SCRUB-PERIOD": {
        "requirement": "R-SCRUB-PERIOD",
        "scenario": "S-SCRUB-PERIOD",
        "reason": (
            "Runtime periodic valid-bit scrub trigger is open (bit slice, shift "
            "and counter initial value not independently confirmed). Only "
            "observable valid transitions are allowed; no trigger bins built."
        ),
        "next_action": (
            "Build trigger bins only after the design owner confirms the "
            "contract; keep S-SCRUB-PERIOD deferred."
        ),
    },
    "C-LEGAL-INPUT": {
        "requirement": "R-LEGAL-INPUT",
        "scenario": "S-LEGAL-INPUT",
        "reason": (
            "Legal folded-PC/ssid/sqIdx/CSR encodings are open; a bin for an "
            "unconfirmed encoding would turn port pressure into fake coverage."
        ),
        "next_action": (
            "Build legal-domain bins after the architecture/CSR/rename "
            "interface contract is supplied."
        ),
    },
    "C-UNINIT-OPEN-VALUES": {
        "requirement": "R-UNINIT",
        "scenario": "S-UNINIT-READ",
        "reason": (
            "The observable classification is kept in memctrl.reset_recovery "
            "valid_treatment; X/old/unresolved values are not encoded as bins "
            "and are never PASS/FAIL."
        ),
        "next_action": (
            "Close after the design/integration owner confirms valid semantics "
            "and pre-initialisation requirements."
        ),
    },
}


# ---------------------------------------------------------------------------
# Sampling interface. A snapshot is a plain mapping produced by the future
# monitor from real ports at the phase above. It is never produced by reading
# a DUT output to build the expected answer.
# ---------------------------------------------------------------------------


def _emit(group: Any, values: Mapping[str, Any]) -> Any:
    """Send one snapshot to a Toffee coverage group instance."""
    if group is None:
        raise TypeError("a Toffee coverage group instance is required")
    sample = getattr(group, "sample", None)
    if sample is None:
        raise TypeError(
            "coverage group %r has no sample() interface; pass the instantiated "
            "CoverGroupDef to the future monitor" % (group,)
        )
    payload = dict(values)
    try:
        return sample(payload)
    except TypeError:
        return sample(**payload)


def sample_ssit_read(group: Any, snapshot: Mapping[str, Any]) -> Any:
    """Sample memctrl.ssit_read from a real-port result snapshot."""
    lane = int(snapshot["lane_index"])
    if lane < 0 or lane > 7:
        raise ValueError("lane_index must be 0..7, got %r" % (lane,))
    lane_class = "lane0" if lane == 0 else ("lane1" if lane == 1 else "lane2_7")
    return _emit(
        group,
        {
            "result_valid": _category(
                SSIT_READ_OUTCOMES, snapshot["outcome"], "outcome"
            ),
            "lane_class": _category(SSIT_READ_LANES, lane_class, "lane_class"),
            "ren_relation": _category(
                SSIT_READ_REN_RELATION, snapshot["ren_relation"], "ren_relation"
            ),
            "update_preempt": _category(
                SSIT_READ_PREEMPT, snapshot["preempt_class"], "preempt_class"
            ),
            "ssid_alias": _category(
                SSIT_READ_ALIAS, snapshot["alias_class"], "alias_class"
            ),
            "read_stability": _category(
                SSIT_READ_STABILITY,
                snapshot["read_stability"],
                "read_stability",
            ),
        },
    )


def sample_ssit_update(group: Any, snapshot: Mapping[str, Any]) -> Any:
    """Sample memctrl.ssit_update from an accepted-update snapshot."""
    return _emit(
        group,
        {
            "merge_class": _category(
                SSIT_UPDATE_MERGE, snapshot["merge_class"], "merge_class"
            ),
            "address_relation": _category(
                SSIT_UPDATE_ADDRESS, snapshot["address_relation"], "address_relation"
            ),
        },
    )


def sample_ssit_strict(group: Any, snapshot: Mapping[str, Any]) -> Any:
    """Sample memctrl.ssit_strict at a strict observation window."""
    return _emit(
        group,
        {
            "set_event": _category(
                STRICT_SET_EVENT, snapshot["set_event"], "set_event"
            ),
            "threshold_phase": _category(
                STRICT_THRESHOLD_PHASE, snapshot["threshold_phase"], "threshold_phase"
            ),
            "timeout_config": _category(
                STRICT_TIMEOUT_CONFIG, snapshot["timeout_config"], "timeout_config"
            ),
            "strict_result": _category(
                STRICT_RESULT, snapshot["strict_result"], "strict_result"
            ),
            "reset_clear": _category(
                STRICT_RESET_CLEAR, snapshot["reset_clear"], "reset_clear"
            ),
        },
    )


def _config_combo(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, Sequence):
        bits = tuple(value)
        if len(bits) != 3:
            raise ValueError("config_bits must have three elements, got %r" % (bits,))
        return "".join("1" if bit else "0" for bit in bits)
    raise ValueError("config_bits must be a 3-bit sequence or a declared string")


def _group_representative(ssid: int) -> str:
    if ssid in (0, 1, 31, 32, 62, 63):
        return "g%d" % ssid
    return "other"


def sample_dispatch_wait(group: Any, snapshot: Mapping[str, Any]) -> Any:
    """Sample memctrl.dispatch_wait on a req.valid sampling edge."""
    ssid = int(snapshot["ssid"])
    if ssid < 0 or ssid > 63:
        raise ValueError("ssid must be 0..63, got %r" % (ssid,))
    combo = _config_combo(snapshot["config_bits"])
    isstore = snapshot["isstore"]
    if combo == "valid0_no_spec_load1":
        cross = combo
    else:
        cross = "%s_%s" % (combo, isstore)
    return _emit(
        group,
        {
            "table_state": _category(
                DISPATCH_TABLE_STATE, snapshot["table_state"], "table_state"
            ),
            "same_bundle_store": _category(
                DISPATCH_SAME_BUNDLE_STORE,
                snapshot["same_bundle_store"],
                "same_bundle_store",
            ),
            "config_combo": _category(
                DISPATCH_CONFIG_COMBOS, combo, "config_bits"
            ),
            "config_isstore_cross": _category(
                DISPATCH_CONFIG_ISSTORE_CROSS, cross, "config_isstore_cross"
            ),
            "isstore": _category(
                DISPATCH_ISSTORE, snapshot["isstore"], "isstore"
            ),
            "wait_result": _category(
                DISPATCH_WAIT_RESULT, snapshot["wait_result"], "wait_result"
            ),
            "strict_wait_result": _category(
                DISPATCH_STRICT_RESULT, snapshot["strict_result"], "strict_result"
            ),
            "sqidx_source": _category(
                DISPATCH_SQIDX_SOURCE, snapshot["sqidx_source"], "sqidx_source"
            ),
            "group_representative": _category(
                DISPATCH_GROUP_REPRESENTATIVES,
                _group_representative(ssid),
                "group_representative",
            ),
        },
    )


def sample_lfst_alloc(group: Any, snapshot: Mapping[str, Any]) -> Any:
    """Sample memctrl.lfst_alloc at an accepted allocation edge."""
    ssid = int(snapshot["ssid"])
    if ssid < 0 or ssid > 63:
        raise ValueError("ssid must be 0..63, got %r" % (ssid,))
    return _emit(
        group,
        {
            "fill_transition": _category(
                LFST_ALLOC_FILL, snapshot["fill_transition"], "fill_transition"
            ),
            "ssid_group": _category(LFST_SSID_GROUPS, "g%02d" % ssid, "ssid"),
            "neg_control": _category(
                LFST_ALLOC_NEG, snapshot["neg_control"], "neg_control"
            ),
            "same_cycle": _category(
                LFST_ALLOC_SAME_CYCLE, snapshot["same_cycle"], "same_cycle"
            ),
            "overwrite": _category(
                LFST_ALLOC_OVERWRITE, snapshot["overwrite"], "overwrite"
            ),
            "write_pointer": _category(
                LFST_ALLOC_POINTER,
                snapshot["write_pointer"],
                "write_pointer",
            ),
        },
    )


def sample_lfst_store_clear(group: Any, snapshot: Mapping[str, Any]) -> Any:
    """Sample memctrl.lfst_store_clear at an accepted store.issue edge."""
    return _emit(
        group,
        {
            "clear_class": _category(
                STORE_CLEAR_CLASS, snapshot["clear_class"], "clear_class"
            ),
            "lane": _category(STORE_CLEAR_LANE, snapshot["lane"], "lane"),
            "remaining": _category(
                STORE_CLEAR_REMAINING, snapshot["remaining"], "remaining"
            ),
            "target_effect": _category(
                STORE_CLEAR_EFFECT, snapshot["target_effect"], "target_effect"
            ),
        },
    )


def sample_lfst_redirect(group: Any, snapshot: Mapping[str, Any]) -> Any:
    """Sample memctrl.lfst_redirect at a redirect edge."""
    return _emit(
        group,
        {
            "clear_class": _category(
                REDIRECT_CLEAR_CLASS, snapshot["clear_class"], "clear_class"
            ),
            "survivor": _category(
                REDIRECT_SURVIVOR, snapshot["survivor"], "survivor"
            ),
            "same_cycle_alloc": _category(
                REDIRECT_SAME_CYCLE, snapshot["same_cycle_alloc"], "same_cycle_alloc"
            ),
            "pointer_flags": _category(
                REDIRECT_POINTER_FLAGS, snapshot["pointer_flags"], "pointer_flags"
            ),
        },
    )


def _scrub_addr_class(addr: Any) -> str:
    if addr is None or addr == "none":
        return "not_sampled"
    value = int(addr)
    mapping = {
        0x000: "000",
        0x001: "001",
        0x1FF: "1ff",
        0x200: "200",
        0x3FE: "3fe",
        0x3FF: "3ff",
    }
    if value in mapping:
        return mapping[value]
    if 0 <= value <= 0x3FF and value % 64 == 0:
        return "per64_representative"
    return "not_sampled"


def sample_reset_recovery(group: Any, snapshot: Mapping[str, Any]) -> Any:
    """Sample memctrl.reset_recovery around the reset/scrub window."""
    return _emit(
        group,
        {
            "phase": _category(RESET_PHASES, snapshot["phase"], "phase"),
            "cleared_state": _category(
                RESET_CLEARED_STATE, snapshot["cleared_state"], "cleared_state"
            ),
            "scrub_addr_class": _category(
                RESET_SCRUB_ADDRS,
                _scrub_addr_class(snapshot.get("scrub_addr")),
                "scrub_addr",
            ),
            "rebuild": _category(RESET_REBUILD, snapshot["rebuild"], "rebuild"),
            "valid_treatment": _category(
                RESET_VALID_TREATMENT, snapshot["valid_treatment"], "valid_treatment"
            ),
        },
    )


def sample_top_reg(group: Any, snapshot: Mapping[str, Any]) -> Any:
    """Sample memctrl.top_reg at the downstream effect cycle of a field."""
    return _emit(
        group,
        {
            "delay_class": _category(
                TOPREG_DELAY, snapshot["delay_class"], "delay_class"
            ),
            "field_class": _category(
                TOPREG_FIELDS, snapshot["field_class"], "field_class"
            ),
            "first_cycle": _category(
                TOPREG_FIRST_CYCLE, snapshot["first_cycle"], "first_cycle"
            ),
            "config_effect": _category(
                TOPREG_CONFIG_EFFECT, snapshot["config_effect"], "config_effect"
            ),
        },
    )


def sample_selfcheck(group: Any, snapshot: Mapping[str, Any]) -> Any:
    """Manually sample the auxiliary group when a direct bind is not desired."""
    return _emit(
        group,
        {
            "probe_valid": _category(
                SELFCHECK_VALID, snapshot["probe_valid"], "probe_valid"
            ),
            "phase_parity": _category(
                SELFCHECK_PHASE, snapshot["phase_parity"], "phase_parity"
            ),
        },
    )


# Group -> transaction-snapshot sampler. The future monitor captures one real
# snapshot from the ports listed in GROUP_CATALOG on the recorded phase and
# calls the matching entry in the same consumer path that performs the
# independent field comparison. Definition completeness is checked locally by
# verify_catalog(); this table does not claim that any entry has run.
SNAPSHOT_SAMPLERS = {
    "memctrl.ssit_read": sample_ssit_read,
    "memctrl.ssit_update": sample_ssit_update,
    "memctrl.ssit_strict": sample_ssit_strict,
    "memctrl.dispatch_wait": sample_dispatch_wait,
    "memctrl.lfst_alloc": sample_lfst_alloc,
    "memctrl.lfst_store_clear": sample_lfst_store_clear,
    "memctrl.lfst_redirect": sample_lfst_redirect,
    "memctrl.reset_recovery": sample_reset_recovery,
    "memctrl.top_reg": sample_top_reg,
}


# ---------------------------------------------------------------------------
# Real-sampling readiness for the single monitor consumer.
#
# GROUP_CATALOG already records each formal group's sampling phase and real
# source pins.  This table records, per formal group, whether its snapshot
# sampler is bound to the live MemCtrlSnapshot in the current environment
# ("wired") or still waits for an independent model that the accepted
# design/verification specs stage for a later model/env phase
# ("pending_model").  A pending group keeps its sampler and its real source
# pins, but the single consumer emits no bin for it: classifying those bins
# from DUT outputs, or from the deliberately partial env/model.py oracle, would
# fabricate coverage.  This is a readiness record only -- not a hit, not a run,
# not a field comparison and not a PASS.  The checker remains the sole
# expected-value oracle; no payload is generated from a DUT output here.
SAMPLING_READINESS = {
    "memctrl.top_reg": {
        "state": "wired",
        "model": "local per-cycle CSR input history + registered-delay shadow",
        "sampler": "sample_top_reg",
    },
    "memctrl.ssit_read": {
        "state": "pending_model",
        "model": "independent 1024-entry SSIT read model + per-lane ren/update history",
        "why": (
            "outcome, ren_relation, update_preempt, ssid_alias and read_stability "
            "must come from an independent SSIT shadow and the accepted ren/update "
            "history; env/model.py SsitShadow is a partial fixed-answer oracle and "
            "does not classify the general read stream"
        ),
    },
    "memctrl.ssit_update": {
        "state": "pending_model",
        "model": "independent SSIT dual-write merge model",
        "why": (
            "merge_class needs the pre-write old ssid of both endpoints; only a "
            "full merge model, not the constrained SsitShadow, can classify it"
        ),
    },
    "memctrl.ssit_strict": {
        "state": "pending_model",
        "model": "independent per-address strict model with the 14'h2000 (8192-edge) threshold counter",
        "why": (
            "set_event, threshold_phase and reset_clear need a strict-bit model and "
            "the exact 8192-edge counter; no such model exists in this stage"
        ),
    },
    "memctrl.dispatch_wait": {
        "state": "pending_model",
        "model": "independent 64x2 LFST model driven by the accepted input history",
        "why": (
            "table_state, same_bundle_store and sqidx_source need the modelled group "
            "population and newest-item selection; the observable wait/strict/config "
            "fields alone cannot complete the payload"
        ),
    },
    "memctrl.lfst_alloc": {
        "state": "pending_model",
        "model": "independent 64x2 LFST allocation/overwrite model",
        "why": (
            "fill_transition, overwrite and write_pointer need the modelled table "
            "state and allocPtr history"
        ),
    },
    "memctrl.lfst_store_clear": {
        "state": "pending_model",
        "model": "independent 64x2 LFST clear model",
        "why": (
            "clear_class, remaining and target_effect need the modelled surviving "
            "set; the store pins alone cannot distinguish hit/miss/dual"
        ),
    },
    "memctrl.lfst_redirect": {
        "state": "pending_model",
        "model": "independent 8-bit ring clear model",
        "why": (
            "clear_class and survivor need the modelled held items and ring rule; "
            "pointer_flags and same_cycle_alloc alone are insufficient"
        ),
    },
    "memctrl.reset_recovery": {
        "state": "pending_model",
        "model": "independent reset/scrub model (LFST clear, strict clear, 1024-edge valid scrub)",
        "why": (
            "phase, cleared_state, scrub_addr_class, rebuild and valid_treatment "
            "need the modelled reset/scrub sequence; the scrub address stream is "
            "not exported and is never read from DUT state"
        ),
    },
}

# Formal groups whose live snapshot emission still awaits a full independent
# model.  Kept explicit so the later model/env stage flips these to "wired" by
# supplying the payload builder, without changing the single-consumer path.
PENDING_SAMPLING_GROUPS = tuple(
    name for name, entry in SAMPLING_READINESS.items()
    if entry["state"] == "pending_model"
)


def sampling_plan() -> Dict[str, Dict[str, Any]]:
    """Return the per-formal-group sampling readiness (definition, not hits)."""

    return {name: dict(entry) for name, entry in SAMPLING_READINESS.items()}


def sample_group_snapshot(
    group_name: str, group: Any, snapshot: Mapping[str, Any]
) -> Any:
    """Sample one formal group from a real-port monitor snapshot."""
    sampler = SNAPSHOT_SAMPLERS.get(group_name)
    if sampler is None:
        raise KeyError(
            "no transaction-snapshot sampler for formal group %r" % (group_name,)
        )
    return sampler(group, snapshot)


# ---------------------------------------------------------------------------
# Assembly helpers. The future environment owns the real clock, backend and
# Execution; this module supplies instantiated groups, the Execution(coverage=...)
# registration entry and the auxiliary direct-signal bind wrapper.
# ---------------------------------------------------------------------------


def instantiate_formal_groups() -> Dict[str, Any]:
    """Return one instantiated instance per formal group, keyed by name."""
    return {
        entry["group"]: entry["definition"].instantiate(entry["group"])
        for entry in GROUP_CATALOG
    }


def coverage_execution(
    backend: Any,
    groups: Any = None,
    *,
    agents: Sequence[Any] = (),
    drivers: Sequence[Any] = (),
    monitors: Sequence[Any] = (),
) -> Any:
    """Register coverage and the applicable components with one Execution.

    The root env calls this once after the driver and monitor are assembled and
    passes the same components it would otherwise hand to Execution::

        execution = coverage_execution(
            backend, groups, drivers=(driver,), monitors=(monitor,)
        )

    One Execution owns the single clock advancer, the driver, the monitor and
    the coverage groups, so there is no second stepping path. The groups in this
    module use the transaction-snapshot method, so the monitor is their owner;
    it must call sample_group_snapshot in the same consumer path that compares
    the fields. This helper never generates expected data and never drives or
    resets anything on its own.
    """
    if groups is None:
        groups = instantiate_formal_groups()
    group_list = (
        list(groups.values()) if isinstance(groups, Mapping) else list(groups)
    )
    # Every formal group in this project uses the transaction_snapshot method:
    # the monitor consumer calls sample_group_snapshot() on the same immutable
    # snapshot that the checker compares.  Such a group has no phase binding
    # and cannot be an Execution.coverage entry (Toffee rejects an unbound
    # group).  Only an explicitly bound direct-signal group belongs to the
    # Execution's passive phase sampling; the transaction groups stay with the
    # single monitor consumer.
    bound_groups = [
        group for group in group_list
        if getattr(group, "_binding", None) is not None
    ]
    execution = Execution(
        backend,
        agents=tuple(agents),
        drivers=tuple(drivers),
        monitors=tuple(monitors),
        coverage=bound_groups,
    )
    execution.transaction_snapshot_groups = tuple(
        group for group in group_list if group not in bound_groups
    )
    return execution


def instantiate_selfcheck_group() -> Any:
    """Instantiate the capture=False auxiliary group without binding it."""
    return GROUP_SELFCHECK_PROBE.instantiate("memctrl.selfcheck.probe")


def bind_selfcheck_group(clock: Any, probe_valid: Any) -> Any:
    """Bind the auxiliary group to a real clock and one-bit signal.

    This is the only direct-signal binding. It is capture=False and must never
    be used as functional coverage evidence.
    """
    group = instantiate_selfcheck_group()
    group.bind(
        trigger=RisingEdge(clock),
        fields={"probe_valid": probe_valid},
        strategy="auto",
    )
    return group


def selfcheck_report(group: Any) -> Any:
    """Run the auxiliary group local report() and assert it produced data."""
    report = group.report()
    if report is None:
        raise AssertionError(
            "selfcheck group report() returned None; expected local hit data"
        )
    return report


def group_names() -> Tuple[str, ...]:
    """Return formal group names followed by auxiliary group names."""
    return tuple(entry["group"] for entry in GROUP_CATALOG) + tuple(
        entry["group"] for entry in AUX_GROUP_CATALOG
    )


def verify_catalog() -> None:
    """Check local traceability bookkeeping; not functional evidence."""
    names = [entry["group"] for entry in GROUP_CATALOG]
    aux_names = [entry["group"] for entry in AUX_GROUP_CATALOG]
    if len(names) != len(set(names)):
        raise AssertionError("duplicate formal coverage group name")
    if len(aux_names) != len(set(aux_names)):
        raise AssertionError("duplicate auxiliary coverage group name")
    if set(names) & set(aux_names):
        raise AssertionError("formal and auxiliary group names overlap")
    for entry in GROUP_CATALOG:
        if not entry["checkpoints"]:
            raise AssertionError("formal group %s has no checkpoint" % entry["group"])
        if not entry["scenarios"]:
            raise AssertionError("formal group %s has no scenario" % entry["group"])
        for checkpoint in entry["checkpoints"]:
            if not checkpoint.startswith("C-"):
                raise AssertionError("bad checkpoint id %r" % checkpoint)
        for scenario in entry["scenarios"]:
            if not scenario.startswith("S-"):
                raise AssertionError("bad scenario id %r" % scenario)
        if entry["sampling"] not in (
            "transaction_snapshot",
            "direct_signal_bind",
        ):
            raise AssertionError("bad sampling method %r" % entry["sampling"])
    for entry in AUX_GROUP_CATALOG:
        if entry["capture"] is not False:
            raise AssertionError("auxiliary group must be capture=False")
        if entry["checkpoints"] or entry["requirements"] or entry["scenarios"]:
            raise AssertionError("auxiliary group must not claim traceability")
    expected_checkpoints = {
        "C-TOP-REG", "C-SSIT-READ", "C-SSIT-UPDATE", "C-SSIT-STRICT",
        "C-DISPATCH-WAIT", "C-LFST-ALLOC", "C-LFST-STORE-CLEAR",
        "C-LFST-REDIRECT", "C-RESET", "C-UNINIT",
    }
    declared = set()
    for entry in GROUP_CATALOG:
        declared.update(entry["checkpoints"])
    missing = expected_checkpoints - declared
    if missing:
        raise AssertionError(
            "checkpoints without a formal group: %r" % sorted(missing)
        )
    required_unbuilt = {"C-PARAMS", "C-SCRUB-PERIOD", "C-LEGAL-INPUT"}
    if required_unbuilt - set(UNBUILT_CHECKPOINTS):
        raise AssertionError("open/static checkpoints must be listed as unbuilt")
    if set(GROUP_TRACE_TABLE) != set(names):
        raise AssertionError("trace table must cover every formal group")
    for entry in GROUP_CATALOG:
        row = GROUP_TRACE_TABLE[entry["group"]]
        if row["checkpoint"] != entry["checkpoints"] or row["scenario"] != entry["scenarios"]:
            raise AssertionError(
                "trace table drift for %s" % entry["group"]
            )
        if entry["group"] not in SNAPSHOT_SAMPLERS:
            raise AssertionError(
                "formal group %s has no transaction-snapshot sampler"
                % entry["group"]
            )
    if set(SNAPSHOT_SAMPLERS) != set(names):
        raise AssertionError(
            "snapshot sampler table must cover exactly the formal groups"
        )
    if set(SAMPLING_READINESS) != set(names):
        raise AssertionError(
            "sampling readiness must cover exactly the formal groups"
        )
    for name, entry in SAMPLING_READINESS.items():
        if entry["state"] not in ("wired", "pending_model"):
            raise AssertionError(
                "bad sampling readiness state %r for %s"
                % (entry["state"], name)
            )
        if name in PENDING_SAMPLING_GROUPS and not entry.get("why"):
            raise AssertionError(
                "pending sampling group %s must record a why" % name
            )
        if entry["state"] == "wired" and entry.get("sampler") not in (
            "sample_top_reg",
        ) and name != "memctrl.top_reg":
            raise AssertionError(
                "wired group %s names an unknown sampler %r"
                % (name, entry.get("sampler"))
            )
    if set(PENDING_SAMPLING_GROUPS) & {"memctrl.top_reg"}:
        raise AssertionError("top_reg must stay wired, not pending")
    if set(GROUP_CATEGORIES) != set(names):
        raise AssertionError(
            "category map must cover exactly the formal groups"
        )
    if set(CHECKPOINT_CATEGORIES) != set(coverage_checks):
        raise AssertionError(
            "category map must cover exactly the 13 coverage checkpoints"
        )
    for checkpoint, entry in coverage_checks.items():
        # Static/open checkpoints (C-PARAMS, C-SCRUB-PERIOD) reuse the
        # observable group of another checkpoint but own a distinct category
        # (T9/T11) that is intentionally not a formal-group category.  They are
        # listed in UNBUILT_CHECKPOINTS, so the group->category subset rule
        # does not apply; forcing them into the owning group's categories would
        # invent a built dynamic group the accepted specs deliberately do not
        # define.
        if checkpoint in UNBUILT_CHECKPOINTS:
            continue
        group = entry["group"]
        if group in GROUP_CATEGORIES:
            if not set(CHECKPOINT_CATEGORIES[checkpoint]) <= set(
                GROUP_CATEGORIES[group]
            ):
                raise AssertionError(
                    "category drift between %s and %s" % (checkpoint, group)
                )
    if COVERAGE_POLICY["ignore"]:
        raise AssertionError(
            "formal coverage must not ignore declared bins"
        )


verify_catalog()

__all__ = [
    "AUX_GROUP_CATALOG",
    "CHECKPOINT_CATEGORIES",
    "COVERAGE_POLICY",
    "GROUP_CATALOG",
    "GROUP_CATEGORIES",
    "GROUP_DISPATCH_WAIT",
    "GROUP_LFST_ALLOC",
    "GROUP_LFST_REDIRECT",
    "GROUP_LFST_STORE_CLEAR",
    "GROUP_RESET_RECOVERY",
    "GROUP_SELFCHECK_PROBE",
    "GROUP_SSIT_READ",
    "GROUP_SSIT_STRICT",
    "GROUP_SSIT_UPDATE",
    "GROUP_TOP_REG",
    "GROUP_TRACE_TABLE",
    "PENDING_SAMPLING_GROUPS",
    "SAMPLING_READINESS",
    "SNAPSHOT_SAMPLERS",
    "UNBUILT_CHECKPOINTS",
    "bind_selfcheck_group",
    "coverage_checks",
    "coverage_execution",
    "group_names",
    "instantiate_formal_groups",
    "instantiate_selfcheck_group",
    "sample_dispatch_wait",
    "sample_group_snapshot",
    "sample_lfst_alloc",
    "sample_lfst_redirect",
    "sample_lfst_store_clear",
    "sample_reset_recovery",
    "sample_selfcheck",
    "sample_ssit_read",
    "sample_ssit_strict",
    "sample_ssit_update",
    "sample_top_reg",
    "sampling_plan",
    "selfcheck_report",
    "verify_catalog",
]
