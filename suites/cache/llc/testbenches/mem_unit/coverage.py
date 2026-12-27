"""Functional coverage model for ``llc/mem_unit`` (XiangShan LLC MemUnit).

The module implements the Toffee functional coverage model derived from
``docs/spec/design/mem_unit.md`` (``FG-*`` / ``FC-*``) and
``docs/spec/verification/mem_unit.md`` (``CK-*`` / ``S-*`` / ``behavior_matrix``).

Traceability
------------
* One formal cover group per design behavior group (``FG-*``), except the open
  contract group ``FG-CONTRACT`` (``FC-LEGAL-DOMAIN`` has no planned units and
  stays ``open``; its audit lives in the auxiliary group below).
* Each of the 26 checkpoints has one primary cover point / cross whose
  ``description`` is exactly the checkpoint ID (for example
  ``description="CK-ALLOC-S6"``), so batch reconciliation is mechanical.
  Additional points may retain human-readable ``[CK-...]`` associations.
* Formal groups (``capture=True``) carry positive-weight bins that a compliant
  DUT reaches under legal stimulus.  Observation-only diagnostics for ``open``
  or ``gap`` requirements use ``weight=0`` bins and never block the functional
  goal.  The auxiliary group is instantiated with ``capture=False`` and is
  excluded from formal functional coverage JSON.
* Goals stay at the task policy (``COVERAGE-POLICY.json`` /
  ``toffee-default-goals``): 100% for every positive-weight group, point and
  cross.  No bin is dropped or relaxed.

Sampling interface
------------------
The DUT is observed at a cycle-level transaction snapshot by the environment
monitor.  Each call to a ``MemUnitCoverage.sample_*`` helper supplies the
observations of one clock edge (or one observed event).  Every payload key is
listed in ``SAMPLE_KEYS`` and is derived only from real DUT ports
(``io_fromMainPipe_*``, ``io_urgentRead_*``, ``io_snRxrsp_*``,
``io_rnRxdat_*``, ``io_rnRxrsp_*``, ``io_txreq_*``, ``io_txdat_*``,
``io_bypassData_*``, ``io_memInfo_*``, ``io_respInfo_*`` and ``reset``); no
internal RTL state is read.  Points whose event did not occur are skipped via
``iff`` gates (``gate_*`` keys).

The helpers only classify observed facts; correctness of the observed values
is decided by ``ut_check`` / scoreboard comparisons against the independent
model.  ``sample_alloc``, ``sample_txreq`` and ``sample_txdat`` are also called
on cycles without activity so that population classes (candidate count,
request presence) are counted.
"""

from __future__ import annotations

from suites.cache.llc import ROOT as SUITE_ROOT

import re
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping

import yaml
from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff

if TYPE_CHECKING:  # pragma: no cover - import only for type checkers
    from toffee import CoverGroup

COVERAGE_CONTRACT = "mem_unit.functional-model/v1"
DUT_NAME = "mem_unit"
DEFAULT_GOAL = 100.0

# ---------------------------------------------------------------------------
# FG-ALLOC - s6/s4 task allocation, lowest empty slot, full/bypass suppression
# ---------------------------------------------------------------------------

FG_ALLOC = CoverGroupDef(
    "FG-ALLOC",
    (
        CoverPointDef(
            "s6_alloc_outcome",
            {
                "accepted_empty": Bin.values("accepted_empty"),
                "accepted_hole": Bin.values("accepted_hole"),
                "accepted_one_free": Bin.values("accepted_one_free"),
                "dropped_full": Bin.values("dropped_full"),
            },
            source="s6_alloc_outcome",
            iff=Iff.equals("gate_s6_valid", True),
            goal=DEFAULT_GOAL,
            description="CK-ALLOC-S6",
        ),
        CoverPointDef(
            "s6_alloc_target",
            {
                "slot_0": Bin.values("slot_0"),
                "slot_1_14": Bin.values("slot_1_14"),
                "slot_15": Bin.values("slot_15"),
            },
            source="s6_alloc_target",
            iff=Iff.equals("gate_s6_accepted", True),
            goal=DEFAULT_GOAL,
            description="[CK-ALLOC-S6] lowest-numbered empty slot written by an accepted s6 alloc, read from next-cycle io_memInfo valid bits",
        ),
        CoverPointDef(
            "s6_data_pattern",
            {
                "distinct_beats": Bin.values("distinct_beats"),
                "both_zero": Bin.values("both_zero"),
                "both_ones": Bin.values("both_ones"),
                "single_bit_walk": Bin.values("single_bit_walk"),
            },
            source="s6_data_pattern",
            iff=Iff.equals("gate_s6_accepted", True),
            goal=DEFAULT_GOAL,
            description="[CK-ALLOC-S6] accepted s6 two-beat data pattern observed on io_fromMainPipe_alloc_s6_bits_data_* at the acceptance edge",
        ),
        CoverPointDef(
            "s4_alloc_outcome",
            {
                "accepted_empty": Bin.values("accepted_empty"),
                "accepted_hole": Bin.values("accepted_hole"),
                "accepted_one_free": Bin.values("accepted_one_free"),
                "dropped_full": Bin.values("dropped_full"),
                "dropped_s6_took_last": Bin.values("dropped_s6_took_last"),
                "suppressed_by_bypass": Bin.values("suppressed_by_bypass"),
            },
            source="s4_alloc_outcome",
            iff=Iff.equals("gate_s4_valid", True),
            goal=DEFAULT_GOAL,
            description="CK-ALLOC-S4",
        ),
        CoverPointDef(
            "s4_init_w_datrsp",
            {
                "zero": Bin.values("zero"),
                "one": Bin.values("one"),
            },
            source="s4_init_w_datrsp",
            iff=Iff.equals("gate_s4_accepted", True),
            goal=DEFAULT_GOAL,
            description="[CK-ALLOC-S4, CK-STATE-WDATRSP] io_fromMainPipe_alloc_s4_bits_state_w_datRsp observed on an accepted s4 allocation",
        ),
        CoverPointDef(
            "s4_init_s_issuedat",
            {
                "zero": Bin.values("zero"),
                "one": Bin.values("one"),
            },
            source="s4_init_s_issuedat",
            iff=Iff.equals("gate_s4_accepted", True),
            goal=DEFAULT_GOAL,
            description="[CK-ALLOC-S4, CK-STATE-ISSUEDAT] io_fromMainPipe_alloc_s4_bits_state_s_issueDat observed on an accepted s4 allocation",
        ),
        CoverPointDef(
            "s4_init_w_dbid",
            {
                "zero": Bin.values("zero"),
                "one": Bin.values("one"),
            },
            source="s4_init_w_dbid",
            iff=Iff.equals("gate_s4_accepted", True),
            goal=DEFAULT_GOAL,
            description="[CK-ALLOC-S4, CK-STATE-WDBID] io_fromMainPipe_alloc_s4_bits_state_w_dbid observed on an accepted s4 allocation",
        ),
        CoverPointDef(
            "s4_init_w_comp",
            {
                "zero": Bin.values("zero"),
                "one": Bin.values("one"),
            },
            source="s4_init_w_comp",
            iff=Iff.equals("gate_s4_accepted", True),
            goal=DEFAULT_GOAL,
            description="[CK-ALLOC-S4, CK-STATE-WCOMP] io_fromMainPipe_alloc_s4_bits_state_w_comp observed on an accepted s4 allocation",
        ),
        CoverPointDef(
            "s4_forced_profile",
            {
                "forced_defaults_observed": Bin.values("forced_defaults_observed"),
            },
            source="s4_forced_profile",
            iff=Iff.equals("gate_s4_txreq_observed", True),
            goal=DEFAULT_GOAL,
            description="[CK-ALLOC-S4] s4 task observed on io_txreq with the forced CHI defaults (size=6, order=0, expCompAck=0, allowRetry=1, memAttr*=0, snpAttr=0)",
        ),
        CoverPointDef(
            "alloc_occupancy",
            {
                "empty": Bin.values("empty"),
                "partial": Bin.values("partial"),
                "one_free": Bin.values("one_free"),
                "full": Bin.values("full"),
            },
            source="alloc_occupancy",
            iff=Iff.equals("gate_any_alloc_valid", True),
            goal=DEFAULT_GOAL,
            description="CK-ALLOC-FULL",
        ),
        CoverPointDef(
            "alloc_reuse_boundary",
            {
                "release_same_cycle_not_reused": Bin.values("release_same_cycle_not_reused"),
                "reused_next_cycle": Bin.values("reused_next_cycle"),
            },
            source="alloc_reuse_boundary",
            iff=Iff.equals("gate_free_alloc_boundary", True),
            goal=DEFAULT_GOAL,
            description="[CK-ALLOC-FULL] allocation at the release boundary: same-cycle release is not reused, the freed slot is reusable on the following cycle",
        ),
        CoverPointDef(
            "simul_pair_relation",
            {
                "empty_buffer_pair": Bin.values("empty_buffer_pair"),
                "hole_buffer_pair": Bin.values("hole_buffer_pair"),
            },
            source="simul_pair_relation",
            iff=Iff.equals("gate_simul_both_accepted", True),
            goal=DEFAULT_GOAL,
            description="CK-ALLOC-SIMUL",
        ),
        CoverPointDef(
            "s6_request_present",
            {
                "absent": Bin.values("absent"),
                "present": Bin.values("present"),
            },
            source="s6_request_present",
            goal=DEFAULT_GOAL,
            description="[CK-ALLOC-SIMUL, CK-ALLOC-FULL] per-cycle presence of io_fromMainPipe_alloc_s6_valid",
        ),
        CoverPointDef(
            "s4_request_present",
            {
                "absent": Bin.values("absent"),
                "present": Bin.values("present"),
            },
            source="s4_request_present",
            goal=DEFAULT_GOAL,
            description="[CK-ALLOC-SIMUL, CK-ALLOC-FULL] per-cycle presence of io_fromMainPipe_alloc_s4_valid",
        ),
    ),
    (
        CrossDef(
            "s6_x_s4_request",
            ("s6_request_present", "s4_request_present"),
            description="[CK-ALLOC-SIMUL] per-cycle cross of s6 and s4 alloc request presence (absent/present x absent/present)",
        ),
        CrossDef(
            "s4_init_w_datrsp_x_w_dbid",
            ("s4_init_w_datrsp", "s4_init_w_dbid"),
            description="[CK-ALLOC-S4, CK-STATE-WDATRSP, CK-STATE-WDBID] accepted s4 initial w_datRsp x w_dbid state combinations",
        ),
    ),
    goal=DEFAULT_GOAL,
    description="CK-ALLOC-S6 CK-ALLOC-S4 CK-ALLOC-FULL CK-ALLOC-SIMUL: [FG-ALLOC] s6/s4 allocation behavior for FC-ALLOC-S6, FC-ALLOC-S4, FC-ALLOC-FULL and FC-ALLOC-SIMUL; observed on io_fromMainPipe_alloc_s6/s4_* and io_memInfo_*",
)

# ---------------------------------------------------------------------------
# FG-STATE - per-slot state transitions (s_issueReq/s_issueDat/w_datRsp/w_dbid/w_comp)
# ---------------------------------------------------------------------------

FG_STATE = CoverGroupDef(
    "FG-STATE",
    (
        CoverPointDef(
            "txreq_hs_slot_effect",
            {
                "opcode_1d_kept": Bin.values("opcode_1d_kept"),
                "non_1d_freed_next": Bin.values("non_1d_freed_next"),
            },
            source="txreq_hs_slot_effect",
            iff=Iff.equals("gate_txreq_real_hs", True),
            goal=DEFAULT_GOAL,
            description="CK-STATE-ISSUEREQ",
        ),
        CoverPointDef(
            "urgent_txreq_slot_effect",
            {
                "buffered_slot_state_unchanged": Bin.values("buffered_slot_state_unchanged"),
            },
            source="urgent_txreq_slot_effect",
            iff=Iff.equals("gate_urgent_real_hs", True),
            goal=DEFAULT_GOAL,
            description="[CK-STATE-ISSUEREQ, CK-STATE-FREE-OTHER] urgentRead handshake occupying txreq leaves buffered arbitration slots untouched (no s_issueReq set, no release)",
        ),
        CoverPointDef(
            "realloc_after_release",
            {
                "state_reset_on_realloc": Bin.values("state_reset_on_realloc"),
            },
            source="realloc_after_release",
            iff=Iff.equals("gate_realloc_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-STATE-ISSUEREQ] slot re-allocated after a release starts with reset state (no stale s_issueReq/txdat qualification)",
        ),
        CoverPointDef(
            "txdat_hs_slot_effect",
            {
                "issuedat_set_no_repeat": Bin.values("issuedat_set_no_repeat"),
                "freed_when_other_ready": Bin.values("freed_when_other_ready"),
                "stays_when_not_all_ready": Bin.values("stays_when_not_all_ready"),
            },
            source="txdat_hs_slot_effect",
            iff=Iff.equals("gate_txdat_hs", True),
            goal=DEFAULT_GOAL,
            description="CK-STATE-ISSUEDAT",
        ),
        CoverPointDef(
            "s_issuedat_qualification",
            {
                "candidate_when_not_issuedat": Bin.values("candidate_when_not_issuedat"),
                "excluded_when_issuedat": Bin.values("excluded_when_issuedat"),
            },
            source="s_issuedat_qualification",
            iff=Iff.equals("gate_txdat_qualifier_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-STATE-ISSUEDAT] 0x1D slot with w_datRsp/s_issueReq/w_dbid is a txdat candidate only while s_issueDat=0",
        ),
        CoverPointDef(
            "wdatrsp_source",
            {
                "s6_alloc_sets_one": Bin.values("s6_alloc_sets_one"),
                "s4_alloc_zero": Bin.values("s4_alloc_zero"),
                "s4_alloc_one": Bin.values("s4_alloc_one"),
                "rnrxdat_single_beat_keeps_zero": Bin.values("rnrxdat_single_beat_keeps_zero"),
                "rnrxdat_dup_same_beat_keeps_zero": Bin.values("rnrxdat_dup_same_beat_keeps_zero"),
                "rnrxdat_both_beats_sets_one": Bin.values("rnrxdat_both_beats_sets_one"),
            },
            source="wdatrsp_source",
            iff=Iff.equals("gate_wdatrsp_event", True),
            goal=DEFAULT_GOAL,
            description="CK-STATE-WDATRSP",
        ),
        CoverPointDef(
            "wdbid_source",
            {
                "sn_05_sets_one": Bin.values("sn_05_sets_one"),
                "sn_06_sets_one": Bin.values("sn_06_sets_one"),
                "sn_04_keeps_zero": Bin.values("sn_04_keeps_zero"),
                "sn_other_keeps_zero": Bin.values("sn_other_keeps_zero"),
                "s4_init_zero": Bin.values("s4_init_zero"),
                "s4_init_one": Bin.values("s4_init_one"),
                "s6_init_zero": Bin.values("s6_init_zero"),
            },
            source="wdbid_source",
            iff=Iff.equals("gate_wdbid_event", True),
            goal=DEFAULT_GOAL,
            description="CK-STATE-WDBID",
        ),
        CoverPointDef(
            "wcomp_source",
            {
                "sn_05_sets_one": Bin.values("sn_05_sets_one"),
                "sn_04_sets_one": Bin.values("sn_04_sets_one"),
                "sn_06_keeps_zero": Bin.values("sn_06_keeps_zero"),
                "sn_other_keeps_zero": Bin.values("sn_other_keeps_zero"),
                "s4_init_zero": Bin.values("s4_init_zero"),
                "s4_init_one": Bin.values("s4_init_one"),
                "s6_init_zero": Bin.values("s6_init_zero"),
            },
            source="wcomp_source",
            iff=Iff.equals("gate_wcomp_event", True),
            goal=DEFAULT_GOAL,
            description="CK-STATE-WCOMP",
        ),
        CoverPointDef(
            "free_0x1d_completion",
            {
                "five_conditions_complete": Bin.values("five_conditions_complete"),
                "rnrxrsp_match": Bin.values("rnrxrsp_match"),
                "rnrxdat_error_resp0": Bin.values("rnrxdat_error_resp0"),
            },
            source="free_0x1d_completion",
            iff=Iff.equals("gate_free_0x1d_completion_event", True),
            goal=DEFAULT_GOAL,
            description="CK-STATE-FREE-0X1D",
        ),
        CoverPointDef(
            "free_0x1d_retention",
            {
                "partial_conditions_stay": Bin.values("partial_conditions_stay"),
                "rnrxrsp_nomatch_no_effect": Bin.values("rnrxrsp_nomatch_no_effect"),
                "rnrxdat_error_nomatch_no_effect": Bin.values("rnrxdat_error_nomatch_no_effect"),
                "same_cycle_release_not_reallocated": Bin.values("same_cycle_release_not_reallocated"),
            },
            source="free_0x1d_retention",
            iff=Iff.equals("gate_free_0x1d_retention_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-STATE-FREE-0X1D] 0x1D slot retention boundaries: missing completion condition, non-matching rnRxrsp/rnRxdat, same-cycle release not reallocated",
        ),
        CoverPointDef(
            "free_0x1d_arb_cleared",
            {
                "absent_from_txreq": Bin.values("absent_from_txreq"),
                "absent_from_txdat": Bin.values("absent_from_txdat"),
            },
            source="free_0x1d_arb_cleared",
            iff=Iff.equals("gate_freed_0x1d_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-STATE-FREE-0X1D] a freed 0x1D slot no longer appears in io_txreq or io_txdat arbitration",
        ),
        CoverPointDef(
            "free_other_path",
            {
                "txreq_real_hs_frees": Bin.values("txreq_real_hs_frees"),
                "urgent_hs_does_not_free": Bin.values("urgent_hs_does_not_free"),
                "rnrxdat_no_effect": Bin.values("rnrxdat_no_effect"),
                "rnrxrsp_no_effect": Bin.values("rnrxrsp_no_effect"),
                "no_txdat_candidate": Bin.values("no_txdat_candidate"),
            },
            source="free_other_path",
            iff=Iff.equals("gate_free_other_event", True),
            goal=DEFAULT_GOAL,
            description="CK-STATE-FREE-OTHER",
        ),
    ),
    goal=DEFAULT_GOAL,
    description="CK-STATE-ISSUEREQ CK-STATE-ISSUEDAT CK-STATE-WDATRSP CK-STATE-WDBID CK-STATE-WCOMP CK-STATE-FREE-0X1D CK-STATE-FREE-OTHER: [FG-STATE] per-slot state transitions for FC-STATE-ISSUEREQ, FC-STATE-ISSUEDAT, FC-STATE-WDATRSP, FC-STATE-WDBID, FC-STATE-WCOMP, FC-STATE-FREE-0X1D and FC-STATE-FREE-OTHER; observed through io_memInfo_*, io_txreq_*, io_txdat_*, io_snRxrsp_*, io_rnRxdat_* and io_rnRxrsp_*",
)

# ---------------------------------------------------------------------------
# FG-TXREQ - txreq round-robin arbitration, urgentRead direct path, respInfo block
# ---------------------------------------------------------------------------

FG_TXREQ = CoverGroupDef(
    "FG-TXREQ",
    (
        CoverPointDef(
            "txreq_candidate_count",
            {
                "no_candidate": Bin.values("no_candidate"),
                "single_candidate": Bin.values("single_candidate"),
                "multi_candidate": Bin.values("multi_candidate"),
            },
            source="txreq_candidate_count",
            goal=DEFAULT_GOAL,
            description="[CK-TXREQ-ARB] per-cycle population of txreq candidates (valid & w_datRsp & ~s_issueReq slots derived from io_memInfo_*)",
        ),
        CoverPointDef(
            "txreq_selected_slot",
            {
                "slot_0": Bin.values("slot_0"),
                "slot_nonzero": Bin.values("slot_nonzero"),
            },
            source="txreq_selected_slot",
            iff=Iff.equals("gate_arb_selected_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-TXREQ-ARB] slot selected by the txreq arbiter as reflected by io_txreq_bits task fields",
        ),
        CoverPointDef(
            "txreq_arb_rotation",
            {
                "first_after_reset_lowest": Bin.values("first_after_reset_lowest"),
                "subsequent_rotates": Bin.values("subsequent_rotates"),
            },
            source="txreq_arb_rotation",
            iff=Iff.equals("gate_arb_rotation_event", True),
            goal=DEFAULT_GOAL,
            description="CK-TXREQ-ARB",
        ),
        CoverPointDef(
            "txreq_ready0_advance",
            {
                "advanced_while_ready0": Bin.values("advanced_while_ready0"),
            },
            source="txreq_ready0_advance",
            iff=Iff.equals("gate_ready0_advance_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-TXREQ-ARB] io_txreq_ready=0 over multiple candidates still advances the arbiter selection (recorded R2 behavior)",
        ),
        CoverPointDef(
            "txreq_payload_profile",
            {
                "fields_match_selected_slot": Bin.values("fields_match_selected_slot"),
            },
            source="txreq_payload_profile",
            iff=Iff.equals("gate_arb_payload_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-TXREQ-ARB] io_txreq_bits fields match the selected candidate slot payload",
        ),
        CoverPointDef(
            "urgent_ready_mode",
            {
                "idle_txreq_ready0": Bin.values("idle_txreq_ready0"),
                "idle_txreq_ready1": Bin.values("idle_txreq_ready1"),
                "direct_txreq_ready0": Bin.values("direct_txreq_ready0"),
                "direct_txreq_ready1": Bin.values("direct_txreq_ready1"),
                "bypass_ur_ready1": Bin.values("bypass_ur_ready1"),
                "bypass_ur_bypass_s4_ready0": Bin.values("bypass_ur_bypass_s4_ready0"),
            },
            source="urgent_ready_mode",
            iff=Iff.equals("gate_urgent_ready_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-TXREQ-URGENT] io_urgentRead_ready combinations observed for urgentRead_valid x txreq_ready x bypass_ur x bypass_s4",
        ),
        CoverPointDef(
            "urgent_txreq_override",
            {
                "over_buffer_candidate": Bin.values("over_buffer_candidate"),
                "no_buffer_candidate": Bin.values("no_buffer_candidate"),
            },
            source="urgent_txreq_override",
            iff=Iff.equals("gate_urgent_override_event", True),
            goal=DEFAULT_GOAL,
            description="CK-TXREQ-URGENT",
        ),
        CoverPointDef(
            "urgent_fixed_encoding",
            {
                "fixed_0x04_size6_allowretry1": Bin.values("fixed_0x04_size6_allowretry1"),
            },
            source="urgent_fixed_encoding",
            iff=Iff.equals("gate_urgent_direct_payload_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-TXREQ-URGENT] urgentRead txreq carries the fixed encoding chiOpcode=0x04, size=6, allowRetry=1, order=0, expCompAck=0, memAttr*=0, snpAttr=0",
        ),
        CoverPointDef(
            "urgent_field_passthrough",
            {
                "fields_passthrough": Bin.values("fields_passthrough"),
            },
            source="urgent_field_passthrough",
            iff=Iff.equals("gate_urgent_direct_payload_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-TXREQ-URGENT] urgentRead set/bank/tag/tgtID/srcID/txnID/pCrdType pass through to io_txreq_bits",
        ),
        CoverPointDef(
            "urgent_no_slot_side_effect",
            {
                "no_slot_side_effect": Bin.values("no_slot_side_effect"),
            },
            source="urgent_no_slot_side_effect",
            iff=Iff.equals("gate_urgent_no_side_effect_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-TXREQ-URGENT] urgentRead txreq handshake produces no s_issueReq or release side effect on arbitration slots",
        ),
        CoverPointDef(
            "respinfo_block_case",
            {
                "matched_0x1d_blocked": Bin.values("matched_0x1d_blocked"),
                "mismatch_not_blocked": Bin.values("mismatch_not_blocked"),
                "non_1d_selected_not_blocked": Bin.values("non_1d_selected_not_blocked"),
                "blocked_cycle_arb_advanced": Bin.values("blocked_cycle_arb_advanced"),
                "unblocked_recovers": Bin.values("unblocked_recovers"),
                "urgent_unblocked_while_respinfo_active": Bin.values("urgent_unblocked_while_respinfo_active"),
            },
            source="respinfo_block_case",
            iff=Iff.equals("gate_respinfo_block_event", True),
            goal=DEFAULT_GOAL,
            description="CK-TXREQ-BLOCK",
        ),
        CoverPointDef(
            "txreq_ready0_stability_diag",
            {
                "held_stable": Bin.values("held_stable"),
                "changed_while_ready0": Bin.values("changed_while_ready0"),
            },
            source="txreq_ready0_stability_diag",
            iff=Iff.equals("gate_ready0_stability_event", True),
            weight=0,
            goal=DEFAULT_GOAL,
            description="CK-TXREQ-STABLE",
        ),
    ),
    goal=DEFAULT_GOAL,
    description="CK-TXREQ-ARB CK-TXREQ-URGENT CK-TXREQ-BLOCK CK-TXREQ-STABLE: [FG-TXREQ] txreq arbitration, urgentRead direct path and respInfo blocking for FC-TXREQ-ARB, FC-TXREQ-URGENT, FC-TXREQ-BLOCK and FC-TXREQ-STABLE; observed on io_txreq_*, io_urgentRead_*, io_respInfo_* and io_memInfo_*",
)

# ---------------------------------------------------------------------------
# FG-TXDAT - txdat round-robin arbitration and two-beat data payload
# ---------------------------------------------------------------------------

FG_TXDAT = CoverGroupDef(
    "FG-TXDAT",
    (
        CoverPointDef(
            "txdat_candidate_count",
            {
                "no_candidate": Bin.values("no_candidate"),
                "single_candidate": Bin.values("single_candidate"),
                "multi_candidate": Bin.values("multi_candidate"),
            },
            source="txdat_candidate_count",
            goal=DEFAULT_GOAL,
            description="[CK-TXDAT-ARB] per-cycle population of txdat candidates (valid & w_datRsp & opcode==0x1D & s_issueReq & w_dbid & ~s_issueDat slots derived from io_memInfo_*)",
        ),
        CoverPointDef(
            "txdat_candidate_filter",
            {
                "eligible_all_conditions": Bin.values("eligible_all_conditions"),
                "ineligible_missing_issue_req": Bin.values("ineligible_missing_issue_req"),
                "ineligible_missing_w_dbid": Bin.values("ineligible_missing_w_dbid"),
                "ineligible_already_issuedat": Bin.values("ineligible_already_issuedat"),
                "ineligible_missing_w_datrsp": Bin.values("ineligible_missing_w_datrsp"),
                "ineligible_non_1d": Bin.values("ineligible_non_1d"),
            },
            source="txdat_candidate_filter",
            iff=Iff.equals("gate_txdat_filter_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-TXDAT-ARB] txdat eligibility boundaries observed via io_txdat_valid and io_memInfo_*: all conditions, or each missing condition",
        ),
        CoverPointDef(
            "txdat_arb_selection",
            {
                "first_after_reset_lowest": Bin.values("first_after_reset_lowest"),
                "rotates_after_handshake": Bin.values("rotates_after_handshake"),
            },
            source="txdat_arb_selection",
            iff=Iff.equals("gate_txdat_selection_event", True),
            goal=DEFAULT_GOAL,
            description="CK-TXDAT-ARB",
        ),
        CoverPointDef(
            "txdat_ready0_hold",
            {
                "selection_held": Bin.values("selection_held"),
            },
            source="txdat_ready0_hold",
            iff=Iff.equals("gate_txdat_ready0_hold_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-TXDAT-ARB] io_txdat_ready=0 keeps the txdat selection and payload stable (arbiter io_out_ready gated)",
        ),
        CoverPointDef(
            "txdat_payload_profile",
            {
                "fields_and_data_match_selected_slot": Bin.values("fields_and_data_match_selected_slot"),
            },
            source="txdat_payload_profile",
            iff=Iff.equals("gate_txdat_payload_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-TXDAT-ARB] io_txdat_bits task fields and both 256-bit data beats match the selected slot",
        ),
        CoverPointDef(
            "txdat_hs_effect",
            {
                "no_repeat_next": Bin.values("no_repeat_next"),
                "freed_next_when_other_ready": Bin.values("freed_next_when_other_ready"),
                "stays_next_when_not_ready": Bin.values("stays_next_when_not_ready"),
            },
            source="txdat_hs_effect",
            iff=Iff.equals("gate_txdat_hs_event", True),
            goal=DEFAULT_GOAL,
            description="CK-TXDAT-HS",
        ),
        CoverPointDef(
            "txdat_ready0_no_hs",
            {
                "no_handshake_no_issuedat_change": Bin.values("no_handshake_no_issuedat_change"),
            },
            source="txdat_ready0_no_hs",
            iff=Iff.equals("gate_txdat_ready0_no_hs_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-TXDAT-HS] io_txdat_valid=1 with io_txdat_ready=0 performs no handshake and does not set s_issueDat",
        ),
    ),
    goal=DEFAULT_GOAL,
    description="CK-TXDAT-ARB CK-TXDAT-HS: [FG-TXDAT] txdat arbitration and handshake behavior for FC-TXDAT-ARB and FC-TXDAT-HS; observed on io_txdat_* and io_memInfo_*",
)

# ---------------------------------------------------------------------------
# FG-RESP - snRxrsp, rnRxdat and rnRxrsp matching, updates and release
# ---------------------------------------------------------------------------

FG_RESP = CoverGroupDef(
    "FG-RESP",
    (
        CoverPointDef(
            "sn_rxrsp_match_opcode",
            {
                "op_05": Bin.values("op_05"),
                "op_06": Bin.values("op_06"),
                "op_04": Bin.values("op_04"),
                "op_other": Bin.values("op_other"),
            },
            source="sn_rxrsp_match_opcode",
            iff=Iff.equals("gate_sn_rxrsp_matched_event", True),
            goal=DEFAULT_GOAL,
            description="CK-RESP-SN",
        ),
        CoverPointDef(
            "sn_rxrsp_nomatch",
            {
                "txnid_mismatch": Bin.values("txnid_mismatch"),
                "non_issue_req_slot": Bin.values("non_issue_req_slot"),
            },
            source="sn_rxrsp_nomatch",
            iff=Iff.equals("gate_sn_rxrsp_nomatch_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-RESP-SN] snRxrsp with no matching slot (txnID mismatch or s_issueReq=0) leaves all slots unchanged",
        ),
        CoverPointDef(
            "sn_rxrsp_txdat_outcome",
            {
                "enters_txdat_after_dbid": Bin.values("enters_txdat_after_dbid"),
                "no_txdat_without_dbid": Bin.values("no_txdat_without_dbid"),
                "txdat_already_issued": Bin.values("txdat_already_issued"),
            },
            source="sn_rxrsp_txdat_outcome",
            iff=Iff.equals("gate_sn_rxrsp_matched_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-RESP-SN] snRxrsp effect on txdat candidate visibility: 0x05/0x06 enable w_dbid, 0x04/other do not, already-issued slot stays excluded",
        ),
        CoverPointDef(
            "rnrxdat_beat_case",
            {
                "beat0_single_keeps_zero": Bin.values("beat0_single_keeps_zero"),
                "beat1_single_keeps_zero": Bin.values("beat1_single_keeps_zero"),
                "both_beats_inorder_sets_one": Bin.values("both_beats_inorder_sets_one"),
                "both_beats_reverse_sets_one": Bin.values("both_beats_reverse_sets_one"),
                "duplicate_same_beat_keeps_zero": Bin.values("duplicate_same_beat_keeps_zero"),
                "error_resp0_frees": Bin.values("error_resp0_frees"),
                "nomatch_no_effect": Bin.values("nomatch_no_effect"),
            },
            source="rnrxdat_beat_case",
            iff=Iff.equals("gate_rnrxdat_event", True),
            goal=DEFAULT_GOAL,
            description="CK-RESP-RNXDAT",
        ),
        CoverPointDef(
            "rnrxdat_beat_map",
            {
                "dataid0_maps_data0": Bin.values("dataid0_maps_data0"),
                "dataid1_maps_data1": Bin.values("dataid1_maps_data1"),
            },
            source="rnrxdat_beat_map",
            iff=Iff.equals("gate_rnrxdat_beats_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-RESP-RNXDAT] rnRxdat beat routing by dataID[1] observed in later io_txdat two-beat payload",
        ),
        CoverPointDef(
            "rnrxrsp_case",
            {
                "match_frees_next": Bin.values("match_frees_next"),
                "nomatch_no_effect": Bin.values("nomatch_no_effect"),
                "wdatrsp1_predicate_no_effect": Bin.values("wdatrsp1_predicate_no_effect"),
                "non_1d_predicate_no_effect": Bin.values("non_1d_predicate_no_effect"),
            },
            source="rnrxrsp_case",
            iff=Iff.equals("gate_rnrxrsp_event", True),
            goal=DEFAULT_GOAL,
            description="CK-RESP-RNXRSP",
        ),
    ),
    (
        CrossDef(
            "sn_opcode_x_txdat_outcome",
            ("sn_rxrsp_match_opcode", "sn_rxrsp_txdat_outcome"),
            include=(
                ("op_05", "enters_txdat_after_dbid"),
                ("op_06", "enters_txdat_after_dbid"),
                ("op_04", "no_txdat_without_dbid"),
                ("op_other", "no_txdat_without_dbid"),
            ),
            description="[CK-RESP-SN] matched snRxrsp opcode x txdat candidate outcome cross (0x05/0x06 enable w_dbid, 0x04/other do not)",
        ),
    ),
    goal=DEFAULT_GOAL,
    description="CK-RESP-SN CK-RESP-RNXDAT CK-RESP-RNXRSP: [FG-RESP] response matching and state updates for FC-RESP-SN, FC-RESP-RNXDAT and FC-RESP-RNXRSP; observed on io_snRxrsp_*, io_rnRxdat_*, io_rnRxrsp_* and io_memInfo_*",
)

# ---------------------------------------------------------------------------
# FG-BYPASS - urgentRead and s4 bypass conflict detection and two-beat data
# ---------------------------------------------------------------------------

FG_BYPASS = CoverGroupDef(
    "FG-BYPASS",
    (
        CoverPointDef(
            "bypass_ur_trigger",
            {
                "buffered_0x1d_conflict": Bin.values("buffered_0x1d_conflict"),
                "same_cycle_s6_0x1d_conflict": Bin.values("same_cycle_s6_0x1d_conflict"),
                "s6_conflict_full_buffer": Bin.values("s6_conflict_full_buffer"),
                "no_conflict_to_txreq": Bin.values("no_conflict_to_txreq"),
                "non_1d_slot_no_conflict": Bin.values("non_1d_slot_no_conflict"),
                "diff_tagset_no_conflict": Bin.values("diff_tagset_no_conflict"),
            },
            source="bypass_ur_trigger",
            iff=Iff.equals("gate_bypass_ur_request_event", True),
            goal=DEFAULT_GOAL,
            description="CK-BYPASS-UR",
        ),
        CoverPointDef(
            "bypass_s4_trigger",
            {
                "buffered_0x1d_conflict_no_alloc": Bin.values("buffered_0x1d_conflict_no_alloc"),
                "same_cycle_s6_0x1d_conflict_no_alloc": Bin.values("same_cycle_s6_0x1d_conflict_no_alloc"),
                "s6_conflict_full_buffer": Bin.values("s6_conflict_full_buffer"),
                "no_conflict_normal_alloc": Bin.values("no_conflict_normal_alloc"),
                "same_tagset_diff_bank_conflict": Bin.values(
                    "same_tagset_diff_bank_conflict"
                ),
            },
            source="bypass_s4_trigger",
            iff=Iff.equals("gate_bypass_s4_request_event", True),
            goal=DEFAULT_GOAL,
            description="CK-BYPASS-S4",
        ),
        CoverPointDef(
            "bypass_output_owner",
            {
                "urgent_txnid_opcode04": Bin.values("urgent_txnid_opcode04"),
                "s4_txnid_opcode04": Bin.values("s4_txnid_opcode04"),
            },
            source="bypass_output_owner",
            iff=Iff.equals("gate_bypass_output_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-BYPASS-UR, CK-BYPASS-S4] io_bypassData_0/1 output carries the requesting urgentRead or s4 txnID with opcode 0x04",
        ),
        CoverPointDef(
            "bypass_source",
            {
                "lowest_buffered_conflict_slot": Bin.values("lowest_buffered_conflict_slot"),
                "same_cycle_s6_item": Bin.values("same_cycle_s6_item"),
            },
            source="bypass_source",
            iff=Iff.equals("gate_bypass_output_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-BYPASS-UR, CK-BYPASS-S4] bypass two-beat data source: lowest-numbered conflicting buffered slot or the same-cycle s6 item",
        ),
        CoverPointDef(
            "bypass_valid_pulse",
            {
                "single_cycle_valid": Bin.values("single_cycle_valid"),
            },
            source="bypass_valid_pulse",
            iff=Iff.equals("gate_bypass_output_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-BYPASS-UR, CK-BYPASS-S4] io_bypassData_0/1_valid is asserted for exactly one cycle after the conflict cycle",
        ),
        CoverPointDef(
            "bypass_b1_dataid",
            {
                "dataid_2_observed": Bin.values("dataid_2_observed"),
            },
            source="bypass_b1_dataid",
            iff=Iff.equals("gate_bypass_output_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-BYPASS-UR] io_bypassData_1_bits_dataID equals 2'h2 while bypassData_0 carries no dataID",
        ),
        CoverPointDef(
            "bypass_not_txreq",
            {
                "not_sent_via_txreq": Bin.values("not_sent_via_txreq"),
            },
            source="bypass_not_txreq",
            iff=Iff.equals("gate_bypass_ur_output_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-BYPASS-UR] an urgentRead accepted by the bypass path is not also sent through io_txreq",
        ),
        CoverPointDef(
            "bypass_priority_owner",
            {
                "s4_wins_txnid_and_data": Bin.values("s4_wins_txnid_and_data"),
            },
            source="bypass_priority_owner",
            iff=Iff.equals("gate_bypass_priority_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-BYPASS-UR] bypass_s4 wins over bypass_ur in the same cycle: bypass output txnID and data belong to the s4 request",
        ),
        CoverPointDef(
            "bypass_priority_urgent_ready",
            {
                "urgent_ready_0_when_both_bypass": Bin.values("urgent_ready_0_when_both_bypass"),
            },
            source="bypass_priority_urgent_ready",
            iff=Iff.equals("gate_bypass_priority_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-BYPASS-UR] io_urgentRead_ready is 0 when bypass_ur and bypass_s4 occur in the same cycle",
        ),
    ),
    goal=DEFAULT_GOAL,
    description="CK-BYPASS-UR CK-BYPASS-S4: [FG-BYPASS] urgentRead/s4 bypass conflict detection, two-beat data output and priority for FC-BYPASS-UR and FC-BYPASS-S4; observed on io_urgentRead_*, io_fromMainPipe_alloc_s4/s6_* and io_bypassData_0/1_*",
)

# ---------------------------------------------------------------------------
# FG-MEMINFO - 16-slot memInfo mapping
# ---------------------------------------------------------------------------

FG_MEMINFO = CoverGroupDef(
    "FG-MEMINFO",
    (
        CoverPointDef(
            "meminfo_transition",
            {
                "alloc_reflected": Bin.values("alloc_reflected"),
                "state_wdatrsp_reflected": Bin.values("state_wdatrsp_reflected"),
                "free_clears_valid": Bin.values("free_clears_valid"),
            },
            source="meminfo_transition",
            iff=Iff.equals("gate_meminfo_transition_event", True),
            goal=DEFAULT_GOAL,
            description="CK-MEMINFO",
        ),
        CoverPointDef(
            "meminfo_stability",
            {
                "untouched_slots_stable": Bin.values("untouched_slots_stable"),
                "field_values_match": Bin.values("field_values_match"),
            },
            source="meminfo_stability",
            iff=Iff.equals("gate_meminfo_stability_event", True),
            goal=DEFAULT_GOAL,
            description="[CK-MEMINFO] untouched io_memInfo_* slots keep their prior values with no cross-slot corruption and exported fields match the slot state",
        ),
    ),
    goal=DEFAULT_GOAL,
    description="CK-MEMINFO: [FG-MEMINFO] continuous 16-slot io_memInfo_i_* mapping for FC-MEMINFO (valid/set/tag/opcode/reqID/w_datRsp)",
)

# ---------------------------------------------------------------------------
# FG-RESET - high-active asynchronous reset and in-flight cancellation gap
# ---------------------------------------------------------------------------

FG_RESET = CoverGroupDef(
    "FG-RESET",
    (
        CoverPointDef(
            "reset_case",
            {
                "buffer_cleared": Bin.values("buffer_cleared"),
                "outputs_quiet": Bin.values("outputs_quiet"),
                "arb_state_cleared": Bin.values("arb_state_cleared"),
                "realloc_after_reset": Bin.values("realloc_after_reset"),
            },
            source="reset_case",
            iff=Iff.equals("gate_reset_event", True),
            goal=DEFAULT_GOAL,
            description="CK-RESET",
        ),
        CoverPointDef(
            "reset_inflight_diag",
            {
                "inflight_reset_observed": Bin.values("inflight_reset_observed"),
            },
            source="reset_inflight_diag",
            iff=Iff.equals("gate_reset_inflight_event", True),
            weight=0,
            goal=DEFAULT_GOAL,
            description="CK-RESET-INFLIGHT",
        ),
    ),
    goal=DEFAULT_GOAL,
    description="CK-RESET CK-RESET-INFLIGHT: [FG-RESET] asynchronous reset clearing and post-reset behavior for FC-RESET and FC-RESET-INFLIGHT; observed on reset, io_memInfo_*, io_txreq_*, io_txdat_* and io_bypassData_*",
)

# ---------------------------------------------------------------------------
# Auxiliary capture=False group: coverage-model consistency self-check
# ---------------------------------------------------------------------------

AUX_COVERAGE_AUDIT = CoverGroupDef(
    "AUX-COVERAGE-AUDIT",
    (
        CoverPointDef(
            "traceability_audit",
            {
                "requirement_closure_ok": Bin.values("requirement_closure_ok"),
                "reference_pairing_ok": Bin.values("reference_pairing_ok"),
                "scenario_status_ok": Bin.values("scenario_status_ok"),
                "coverage_link_ok": Bin.values("coverage_link_ok"),
            },
            source="traceability_audit",
            goal=DEFAULT_GOAL,
            description="Auxiliary self-check (capture=False, local report only): verification-spec requirement closure, reference pairing, scenario status and CK-to-coverage linkage audit results",
        ),
        # FC-LEGAL-DOMAIN is open because no independent CHI/interface contract is
        # available.  This capture=False, weight=0 diagnostic only records the
        # checkpoint linkage; its gate is permanently false and it is never a hit.
        CoverPointDef(
            "legal_domain_open_diag",
            {
                "open_contract_not_measured": Bin.values("open_contract_not_measured"),
            },
            source="legal_domain_open_diag",
            iff=Iff.equals("gate_legal_domain_open_diag", True),
            weight=0,
            goal=DEFAULT_GOAL,
            description="CK-LEGAL-DOMAIN",
        ),
    ),
    goal=DEFAULT_GOAL,
    description="CK-LEGAL-DOMAIN: Auxiliary coverage-model traceability audit group; instantiated with capture=False so it never contributes to formal functional coverage; FC-LEGAL-DOMAIN remains open and is not modeled as a hit target",
)

FORMAL_GROUP_DEFS: dict[str, CoverGroupDef] = {
    "FG-ALLOC": FG_ALLOC,
    "FG-STATE": FG_STATE,
    "FG-TXREQ": FG_TXREQ,
    "FG-TXDAT": FG_TXDAT,
    "FG-RESP": FG_RESP,
    "FG-BYPASS": FG_BYPASS,
    "FG-MEMINFO": FG_MEMINFO,
    "FG-RESET": FG_RESET,
}

# Payload keys required by each sampling helper.  Missing keys raise instead of
# silently sampling a default value.
SAMPLE_KEYS: dict[str, frozenset[str]] = {
    "alloc": frozenset(
        {
            "gate_any_alloc_valid",
            "gate_free_alloc_boundary",
            "gate_s4_accepted",
            "gate_s4_txreq_observed",
            "gate_s4_valid",
            "gate_s6_accepted",
            "gate_s6_valid",
            "gate_simul_both_accepted",
            "alloc_occupancy",
            "alloc_reuse_boundary",
            "s4_alloc_outcome",
            "s4_forced_profile",
            "s4_init_s_issuedat",
            "s4_init_w_comp",
            "s4_init_w_datrsp",
            "s4_init_w_dbid",
            "s4_request_present",
            "s6_alloc_outcome",
            "s6_alloc_target",
            "s6_data_pattern",
            "s6_request_present",
            "simul_pair_relation",
        }
    ),
    "state": frozenset(
        {
            "gate_freed_0x1d_event",
            "gate_free_0x1d_completion_event",
            "gate_free_0x1d_retention_event",
            "gate_free_other_event",
            "gate_realloc_event",
            "gate_txdat_hs",
            "gate_txdat_qualifier_event",
            "gate_txreq_real_hs",
            "gate_urgent_real_hs",
            "gate_wcomp_event",
            "gate_wdatrsp_event",
            "gate_wdbid_event",
            "free_0x1d_arb_cleared",
            "free_0x1d_completion",
            "free_0x1d_retention",
            "free_other_path",
            "realloc_after_release",
            "s_issuedat_qualification",
            "txdat_hs_slot_effect",
            "txreq_hs_slot_effect",
            "urgent_txreq_slot_effect",
            "wcomp_source",
            "wdatrsp_source",
            "wdbid_source",
        }
    ),
    "txreq": frozenset(
        {
            "gate_arb_payload_event",
            "gate_arb_rotation_event",
            "gate_arb_selected_event",
            "gate_ready0_advance_event",
            "gate_ready0_stability_event",
            "gate_respinfo_block_event",
            "gate_urgent_direct_payload_event",
            "gate_urgent_no_side_effect_event",
            "gate_urgent_override_event",
            "gate_urgent_ready_event",
            "respinfo_block_case",
            "txreq_arb_rotation",
            "txreq_candidate_count",
            "txreq_payload_profile",
            "txreq_ready0_advance",
            "txreq_ready0_stability_diag",
            "txreq_selected_slot",
            "urgent_field_passthrough",
            "urgent_fixed_encoding",
            "urgent_no_slot_side_effect",
            "urgent_ready_mode",
            "urgent_txreq_override",
        }
    ),
    "txdat": frozenset(
        {
            "gate_txdat_filter_event",
            "gate_txdat_hs_event",
            "gate_txdat_payload_event",
            "gate_txdat_ready0_hold_event",
            "gate_txdat_ready0_no_hs_event",
            "gate_txdat_selection_event",
            "txdat_arb_selection",
            "txdat_candidate_count",
            "txdat_candidate_filter",
            "txdat_hs_effect",
            "txdat_payload_profile",
            "txdat_ready0_hold",
            "txdat_ready0_no_hs",
        }
    ),
    "resp": frozenset(
        {
            "gate_rnrxdat_beats_event",
            "gate_rnrxdat_event",
            "gate_rnrxrsp_event",
            "gate_sn_rxrsp_matched_event",
            "gate_sn_rxrsp_nomatch_event",
            "rnrxdat_beat_case",
            "rnrxdat_beat_map",
            "rnrxrsp_case",
            "sn_rxrsp_match_opcode",
            "sn_rxrsp_nomatch",
            "sn_rxrsp_txdat_outcome",
        }
    ),
    "bypass": frozenset(
        {
            "gate_bypass_output_event",
            "gate_bypass_priority_event",
            "gate_bypass_s4_request_event",
            "gate_bypass_ur_output_event",
            "gate_bypass_ur_request_event",
            "bypass_b1_dataid",
            "bypass_not_txreq",
            "bypass_output_owner",
            "bypass_priority_owner",
            "bypass_priority_urgent_ready",
            "bypass_s4_trigger",
            "bypass_source",
            "bypass_ur_trigger",
            "bypass_valid_pulse",
        }
    ),
    "meminfo": frozenset(
        {
            "gate_meminfo_stability_event",
            "gate_meminfo_transition_event",
            "meminfo_stability",
            "meminfo_transition",
        }
    ),
    "reset": frozenset(
        {
            "gate_reset_event",
            "gate_reset_inflight_event",
            "reset_case",
            "reset_inflight_diag",
        }
    ),
    "audit": frozenset(
        {
            "gate_legal_domain_open_diag",
            "legal_domain_open_diag",
            "traceability_audit",
        }
    ),
}


class MemUnitCoverage:
    """Owns one instance of every formal cover group plus the auxiliary audit group.

    Hand one instance to the environment monitor and call the ``sample_*``
    helpers with observations derived from real DUT ports at each sampled edge.
    The auxiliary group is instantiated with ``capture=False``; it is used only
    for local ``report()`` self-checks and never appears in formal functional
    coverage JSON.
    """

    FORMAL_ATTRS: tuple[tuple[str, str], ...] = (
        ("alloc", "FG-ALLOC"),
        ("state", "FG-STATE"),
        ("txreq", "FG-TXREQ"),
        ("txdat", "FG-TXDAT"),
        ("resp", "FG-RESP"),
        ("bypass", "FG-BYPASS"),
        ("meminfo", "FG-MEMINFO"),
        ("reset", "FG-RESET"),
    )

    def __init__(self, *, instance_prefix: str = DUT_NAME, run_id: str | None = None) -> None:
        self.instance_prefix = instance_prefix
        for attr, name in self.FORMAL_ATTRS:
            group = FORMAL_GROUP_DEFS[name].instantiate(
                f"{instance_prefix}.{name}",
                run_id=run_id,
                contract=COVERAGE_CONTRACT,
            )
            setattr(self, attr, group)
        self.audit = AUX_COVERAGE_AUDIT.instantiate(
            f"{instance_prefix}.AUX-COVERAGE-AUDIT",
            run_id=run_id,
            contract=f"{COVERAGE_CONTRACT}/audit",
            capture=False,
        )

    # -- generic sampling -------------------------------------------------
    @staticmethod
    def _sample(group: "CoverGroup", keys: frozenset[str], payload: Mapping[str, Any]) -> None:
        missing = sorted(k for k in keys if k not in payload)
        if missing:
            raise KeyError(f"coverage sample missing keys: {missing}")
        group.sample(dict(payload), details=False)

    def sample_alloc(self, payload: Mapping[str, Any]) -> None:
        """Sample FG-ALLOC facts for one clock edge (periodic presence/occupancy + event gates)."""
        self._sample(self.alloc, SAMPLE_KEYS["alloc"], payload)

    def sample_state(self, payload: Mapping[str, Any]) -> None:
        """Sample FG-STATE facts for observed allocation/handshake/response state events."""
        self._sample(self.state, SAMPLE_KEYS["state"], payload)

    def sample_txreq(self, payload: Mapping[str, Any]) -> None:
        """Sample FG-TXREQ facts for one clock edge."""
        self._sample(self.txreq, SAMPLE_KEYS["txreq"], payload)

    def sample_txdat(self, payload: Mapping[str, Any]) -> None:
        """Sample FG-TXDAT facts for one clock edge."""
        self._sample(self.txdat, SAMPLE_KEYS["txdat"], payload)

    def sample_resp(self, payload: Mapping[str, Any]) -> None:
        """Sample FG-RESP facts for observed snRxrsp/rnRxdat/rnRxrsp events."""
        self._sample(self.resp, SAMPLE_KEYS["resp"], payload)

    def sample_bypass(self, payload: Mapping[str, Any]) -> None:
        """Sample FG-BYPASS facts for observed urgentRead/s4 conflict and output events."""
        self._sample(self.bypass, SAMPLE_KEYS["bypass"], payload)

    def sample_meminfo(self, payload: Mapping[str, Any]) -> None:
        """Sample FG-MEMINFO facts for observed memInfo mapping/state events."""
        self._sample(self.meminfo, SAMPLE_KEYS["meminfo"], payload)

    def sample_reset(self, payload: Mapping[str, Any]) -> None:
        """Sample FG-RESET facts for reset assertion, release and post-reset events."""
        self._sample(self.reset, SAMPLE_KEYS["reset"], payload)

    def sample_audit(self, audit: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Run the traceability audit and locally sample the capture=False audit group."""
        result = dict(audit) if audit is not None else audit_traceability()
        for key in (
            "requirement_closure_ok",
            "reference_pairing_ok",
            "scenario_status_ok",
            "coverage_link_ok",
        ):
            if result.get(key):
                self._sample(
                    self.audit,
                    SAMPLE_KEYS["audit"],
                    {
                        "gate_legal_domain_open_diag": False,
                        "legal_domain_open_diag": "open_contract_not_measured",
                        "traceability_audit": key,
                    },
                )
        return result

    # -- reporting --------------------------------------------------------
    def report(self) -> dict[str, Any]:
        """Return per-group reports keyed by formal group id plus the auxiliary audit group."""
        reports: dict[str, Any] = {}
        for attr, name in self.FORMAL_ATTRS:
            reports[name] = getattr(self, attr).report()
        reports["AUX-COVERAGE-AUDIT"] = self.audit.report()
        return reports


# ---------------------------------------------------------------------------
# Verification-spec traceability audit (consistency self-check)
# ---------------------------------------------------------------------------

VALID_MATRIX_STATUSES = frozenset({"planned", "gap", "na", "out-of-domain"})
VALID_SCENARIO_STATUSES = frozenset({"active", "deferred", "out-of-domain"})


def _extract_yaml_blocks(text: str) -> list[str]:
    blocks: list[str] = []
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        if lines[index].strip() == "```yaml":
            body: list[str] = []
            index += 1
            while index < len(lines) and lines[index].strip() != "```":
                body.append(lines[index])
                index += 1
            blocks.append("\n".join(body))
        index += 1
    return blocks


def parse_spec_block(text: str, kind: str) -> dict[str, Any]:
    """Parse the typed YAML block whose top-level ``kind`` matches ``kind``."""
    for block in _extract_yaml_blocks(text):
        parsed = yaml.safe_load(block)
        if isinstance(parsed, dict) and parsed.get("kind") == kind:
            return parsed
    raise ValueError(f"no ```yaml block with kind: {kind!r} found")


def _parse_inline_list(value: Any) -> list[str]:
    if isinstance(value, (list, tuple, set)):
        return [str(token).strip() for token in value if str(token).strip()]
    stripped = str(value or "").strip()
    if stripped.startswith("[") and stripped.endswith("]"):
        stripped = stripped[1:-1].strip()
    if not stripped:
        return []
    return [token.strip() for token in stripped.split(",") if token.strip()]


def _description_ck_associations(source: str) -> set[str]:
    """Collect CK ids from every coverage ``description="..."`` literal."""
    associations: set[str] = set()
    for body in re.findall(r'description="([^"]*)"', source):
        associations.update(re.findall(r"CK-[A-Z0-9-]+", body))
    return associations


def audit_traceability(
    *,
    design_spec: Path | None = None,
    verification_spec: Path | None = None,
    coverage_source: str | None = None,
) -> dict[str, Any]:
    """Check requirement closure, reference pairing and CK coverage links.

    The audit only proves bookkeeping consistency between the design spec, the
    verification spec and the CK associations declared in this module; it does
    not prove hardware behavior or oracle independence.
    """
    root = SUITE_ROOT
    design_path = design_spec or root / "docs/spec/design/mem_unit.md"
    verification_path = verification_spec or root / "docs/spec/verification/mem_unit.md"

    design = parse_spec_block(design_path.read_text(encoding="utf-8"), "design")
    verification = parse_spec_block(verification_path.read_text(encoding="utf-8"), "verification")

    fg_requirements: dict[str, set[str]] = {}
    for group in design.get("behavior_groups", []):
        fg_requirements[group["id"]] = set(_parse_inline_list(group.get("requirements", "[]")))

    requirements = {row["id"]: row for row in design.get("requirements", [])}
    checkpoints = {row["id"]: row for row in design.get("checkpoints", [])}
    scenarios = {row["id"]: row for row in verification.get("scenarios", [])}
    matrix = verification.get("behavior_matrix", [])

    scenarios_by_req: dict[str, list[dict[str, str]]] = {}
    for scenario in scenarios.values():
        scenarios_by_req.setdefault(scenario.get("requirement", ""), []).append(scenario)

    matrix_by_ck: dict[str, list[dict[str, str]]] = {}
    for row in matrix:
        matrix_by_ck.setdefault(row.get("checkpoint", ""), []).append(row)

    errors: dict[str, list[str]] = {
        "requirement_closure": [],
        "reference_pairing": [],
        "scenario_status": [],
        "coverage_link": [],
    }

    # 1. Requirement closure: every FC has >=1 scenario and >=1 active scenario;
    #    every CK is referenced by >=1 behavior_matrix row; every FC belongs to one FG.
    fc_owner: dict[str, list[str]] = {}
    for fg, reqs in fg_requirements.items():
        for req in reqs:
            fc_owner.setdefault(req, []).append(fg)
    for req in sorted(requirements):
        owned = fc_owner.get(req, [])
        if len(owned) != 1:
            errors["requirement_closure"].append(f"{req}: owned by {len(owned)} behavior_groups ({owned})")
        req_scenarios = scenarios_by_req.get(req, [])
        if not req_scenarios:
            errors["requirement_closure"].append(f"{req}: no verification scenario")
        if not any(s.get("status") == "active" for s in req_scenarios):
            errors["requirement_closure"].append(f"{req}: no active scenario")
    for fg, reqs in fg_requirements.items():
        if not reqs:
            errors["requirement_closure"].append(f"{fg}: no requirements")
        for req in reqs:
            if req not in requirements:
                errors["requirement_closure"].append(f"{fg}: references unknown requirement {req}")
    for ck in sorted(checkpoints):
        if ck not in matrix_by_ck:
            errors["requirement_closure"].append(f"{ck}: not referenced by any behavior_matrix row")

    # 2. Reference pairing: unique ids, matrix rows point to existing and
    #    same-FC scenario/checkpoint, planned rows target active scenarios, gaps have reasons.
    for label, collection in (
        ("requirements", design.get("requirements", [])),
        ("checkpoints", design.get("checkpoints", [])),
        ("scenarios", verification.get("scenarios", [])),
        ("behavior_matrix", matrix),
    ):
        seen: set[str] = set()
        for row in collection:
            rid = row.get("id", "")
            if rid in seen:
                errors["reference_pairing"].append(f"duplicate {label} id: {rid}")
            seen.add(rid)

    for row in matrix:
        mid = row.get("id", "<missing>")
        sid = row.get("scenario", "")
        ck = row.get("checkpoint", "")
        status = row.get("status", "")
        if sid not in scenarios:
            errors["reference_pairing"].append(f"{mid}: unknown scenario {sid}")
            continue
        if ck not in checkpoints:
            errors["reference_pairing"].append(f"{mid}: unknown checkpoint {ck}")
            continue
        scenario_req = scenarios[sid].get("requirement", "")
        checkpoint_req = checkpoints[ck].get("requirement", "")
        if scenario_req != checkpoint_req:
            errors["reference_pairing"].append(
                f"{mid}: scenario {sid} ({scenario_req}) and checkpoint {ck} ({checkpoint_req}) belong to different FC"
            )
        if status not in VALID_MATRIX_STATUSES:
            errors["reference_pairing"].append(f"{mid}: invalid status {status!r}")
        if status == "planned" and scenarios[sid].get("status") != "active":
            errors["reference_pairing"].append(f"{mid}: planned row targets non-active scenario {sid}")
        if status in {"gap", "na", "out-of-domain"} and not row.get("reason"):
            errors["reference_pairing"].append(f"{mid}: {status} row missing reason")

    # 3. Scenario status: valid statuses, deferred/out-of-domain need reasons.
    for sid, scenario in sorted(scenarios.items()):
        status = scenario.get("status", "")
        if status not in VALID_SCENARIO_STATUSES:
            errors["scenario_status"].append(f"{sid}: invalid status {status!r}")
        if status in {"deferred", "out-of-domain"} and not scenario.get("reason"):
            errors["scenario_status"].append(f"{sid}: {status} scenario missing reason")
        if scenario.get("requirement", "") not in requirements:
            errors["scenario_status"].append(f"{sid}: unknown requirement {scenario.get('requirement', '')}")

    # 4. Coverage link: every CK with a planned matrix row is associated with a
    #    formal cover point/cross; associations reference known CK ids.
    source = coverage_source if coverage_source is not None else Path(__file__).read_text(encoding="utf-8")
    declared_cks = _description_ck_associations(source)
    planned_cks = {row["checkpoint"] for row in matrix if row.get("status") == "planned"}
    for ck in sorted(planned_cks - declared_cks):
        errors["coverage_link"].append(f"{ck}: planned matrix rows have no coverage point/cross association")
    for ck in sorted(declared_cks - set(checkpoints)):
        errors["coverage_link"].append(f"{ck}: coverage association references unknown checkpoint")

    return {
        "ok": not any(errors.values()),
        "requirement_closure_ok": not errors["requirement_closure"],
        "reference_pairing_ok": not errors["reference_pairing"],
        "scenario_status_ok": not errors["scenario_status"],
        "coverage_link_ok": not errors["coverage_link"],
        "declared_cks": sorted(declared_cks),
        "planned_cks": sorted(planned_cks),
        "errors": errors,
    }


__all__ = [
    "AUX_COVERAGE_AUDIT",
    "COVERAGE_CONTRACT",
    "DEFAULT_GOAL",
    "DUT_NAME",
    "FG_ALLOC",
    "FG_BYPASS",
    "FG_MEMINFO",
    "FG_RESET",
    "FG_RESP",
    "FG_STATE",
    "FG_TXDAT",
    "FG_TXREQ",
    "FORMAL_GROUP_DEFS",
    "MemUnitCoverage",
    "SAMPLE_KEYS",
    "audit_traceability",
    "parse_spec_block",
]
