"""Functional coverage model for the ResponseUnit ToffeeUT project.

The model is organized by the six design behavior groups (FG -> FC -> CK) from
``docs/spec/design/response_unit.md``.  Each formal point is transaction/event
sampled from the real DUT snapshot in the monitor/comparison path; no formal
point is bound directly to pins or sampled from predicted values.

Coverage counts only prove that a planned outcome was observed after a real DUT
comparison.  Correctness still belongs to ``ut_check`` assertions and waveform
evidence.  Unresolved validation-spec gaps are intentionally excluded from
positive-weight bins and remain tracked in the verification specification.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from toffee import Bin, CoverGroupDef, CoverPointDef


UNOBSERVED = "__unobserved__"

ALLOC_COVERAGE = CoverGroupDef(
    "response_unit_fg_alloc",
    (
        CoverPointDef(
            "alloc_select",
            {
                "single_s4_lowest": Bin.values("single_s4_lowest"),
                "single_s6_lowest": Bin.values("single_s6_lowest"),
                "dual_distinct": Bin.values("dual_distinct"),
                "dual_s6_first": Bin.values("dual_s6_first"),
                "full_drop": Bin.values("full_drop"),
                "will_free_no_reuse": Bin.values("will_free_no_reuse"),
            },
            goal=100.0,
            description=(
                "[CK-ALLOC-SELECT] DUT-measured 16-slot respInfo occupancy after "
                "an allocation edge, sampled once per compared allocation outcome "
                "(M-ALLOC-SELECT-SINGLE/DUAL/S6PRIO/FULL, M-ALLOC-WILLFREE-NOREUSE)."
            ),
        ),
        CoverPointDef(
            "alloc_s4",
            {
                "fields_loaded": Bin.values("fields_loaded"),
                "forced_status": Bin.values("forced_status"),
                "stale_data_preserved": Bin.values("stale_data_preserved"),
            },
            goal=100.0,
            description=(
                "[CK-ALLOC-S4] DUT-measured respInfo fields, forced status bits and "
                "later txdat data after an s4 allocation, sampled after the matching "
                "comparison (M-ALLOC-S4-LOAD/FORCED/DATAHOLD)."
            ),
        ),
        CoverPointDef(
            "alloc_s6",
            {
                "forced_status": Bin.values("forced_status"),
                "data_loaded_tx_ready": Bin.values("data_loaded_tx_ready"),
            },
            goal=100.0,
            description=(
                "[CK-ALLOC-S6] DUT-measured respInfo forced status and next-cycle "
                "tx readiness/data after an s6 allocation, sampled after comparison "
                "(M-ALLOC-S6-FORCED/DATA)."
            ),
        ),
        CoverPointDef(
            "alloc_free",
            {
                "will_free_comb_suppressed": Bin.values("will_free_comb_suppressed"),
                "next_cycle_valid_cleared": Bin.values("next_cycle_valid_cleared"),
                "release_cycle_no_reuse": Bin.values("release_cycle_no_reuse"),
                "slot_reused_after_release": Bin.values("slot_reused_after_release"),
                "missing_state_no_release": Bin.values("missing_state_no_release"),
            },
            goal=100.0,
            description=(
                "[CK-ALLOC-FREE] DUT-measured will_free visibility, release timing, "
                "non-reuse and negative missing-state behavior, sampled at the compared "
                "free boundary and reuse checks (M-ALLOC-FREE-COMB/CLEAR/NOREUSE/REUSE/NEG)."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-ALLOC: slot allocation/loading/release behavior; requirements "
        "FC-ALLOC-SELECT, FC-ALLOC-S4, FC-ALLOC-S6 and FC-ALLOC-FREE."
    ),
)

COLLECT_COVERAGE = CoverGroupDef(
    "response_unit_fg_collect",
    (
        CoverPointDef(
            "snrxdat",
            {
                "beat0_written": Bin.values("beat0_written"),
                "beat1_written": Bin.values("beat1_written"),
                "first_beat_wdatrsp_low": Bin.values("first_beat_wdatrsp_low"),
                "second_beat_wdatrsp_high": Bin.values("second_beat_wdatrsp_high"),
                "txdat_data_match": Bin.values("txdat_data_match"),
                "nomatch_no_side_effect": Bin.values("nomatch_no_side_effect"),
            },
            goal=100.0,
            description=(
                "[CK-SNRXDAT] DUT-measured data beats, w_datRsp and txdat snapshot "
                "after legal snRxdat inputs and mismatch negatives, sampled after the "
                "corresponding comparison (M-SNRXDAT-BEATS/WDATRSP/DATA/NOMATCH)."
            ),
        ),
        CoverPointDef(
            "rnrxdat",
            {
                "data_beat_written": Bin.values("data_beat_written"),
                "snp_state_updated": Bin.values("snp_state_updated"),
                "txdat_data_match": Bin.values("txdat_data_match"),
                "err_0x7_resp_bit2": Bin.values("err_0x7_resp_bit2"),
                "err_0x8_0x9_wcomp_clear": Bin.values("err_0x8_0x9_wcomp_clear"),
                "err_0x26_no_error_handling": Bin.values("err_0x26_no_error_handling"),
                "replsnp_no_side_effect": Bin.values("replsnp_no_side_effect"),
            },
            goal=100.0,
            description=(
                "[CK-RNRXDAT] DUT-measured rnRxdat beat/snp/w_datRsp/error outcomes "
                "and replSnp negative side-effect check, sampled after comparison "
                "(M-RNRXDAT-DATA/SNP/TXDAT/ERR-0x7/ERR-0x8/ERR-0x26/REPLSNP)."
            ),
        ),
        CoverPointDef(
            "bypass",
            {
                "bypass0_writes_data0": Bin.values("bypass0_writes_data0"),
                "bypass0_keeps_data1_old": Bin.values("bypass0_keeps_data1_old"),
                "bypass1_writes_selected_beat": Bin.values("bypass1_writes_selected_beat"),
                "priority_bypass1_over_bypass0": Bin.values("priority_bypass1_over_bypass0"),
                "priority_bypass0_over_rn": Bin.values("priority_bypass0_over_rn"),
                "priority_rn_over_sn": Bin.values("priority_rn_over_sn"),
                "unwritten_beat_keeps_old": Bin.values("unwritten_beat_keeps_old"),
            },
            goal=100.0,
            description=(
                "[CK-BYPASS] DUT-measured two-beat data and w_datRsp after bypass0/1 "
                "and same-cycle channel competition, sampled after comparison "
                "(M-BYPASS-0-DATA/0-OTHER/1-DATA/PRIO/OLD)."
            ),
        ),
        CoverPointDef(
            "snrxsp",
            {
                "opcode4_sets_wcomp": Bin.values("opcode4_sets_wcomp"),
                "opcode5_sets_wcomp": Bin.values("opcode5_sets_wcomp"),
                "txrsp_eligible_after_wcomp": Bin.values("txrsp_eligible_after_wcomp"),
                "rn_error_suppresses_wcomp": Bin.values("rn_error_suppresses_wcomp"),
                "nomatch_no_change": Bin.values("nomatch_no_change"),
            },
            goal=100.0,
            description=(
                "[CK-SNRXSP] DUT-measured w_comp effect on txrsp eligibility and "
                "error-suppression priority after snRxrsp, sampled after comparison "
                "(M-SNRXSP-SET/ELIG/SUPPRESS/NOMATCH)."
            ),
        ),
        CoverPointDef(
            "rnrxsp_snp",
            {
                "snpvec_updates_from_srcid": Bin.values("snpvec_updates_from_srcid"),
                "snp_done_no_update": Bin.values("snp_done_no_update"),
                "urgent_recalc_zero": Bin.values("urgent_recalc_zero"),
                "urgent_recalc_one": Bin.values("urgent_recalc_one"),
            },
            goal=100.0,
            description=(
                "[CK-RNRXSP-SNP] DUT-measured respInfo w_snpRsp and urgentRead "
                "visibility after rnRxrsp opcode 0x1, sampled after comparison "
                "(M-RNRXSP-SNP-UPDATE/URGENT-RECALC/SNP-DONE)."
            ),
        ),
        CoverPointDef(
            "compack",
            {
                "accepted_sets_compack": Bin.values("accepted_sets_compack"),
                "compack_triggers_release": Bin.values("compack_triggers_release"),
                "neg_scomp_zero": Bin.values("neg_scomp_zero"),
                "neg_wdatrsp_zero": Bin.values("neg_wdatrsp_zero"),
                "neg_already_compack": Bin.values("neg_already_compack"),
            },
            goal=100.0,
            description=(
                "[CK-RNRXSP-COMPACK] DUT-measured respInfo w_compack and six-bit "
                "release after rnRxrsp opcode 0x2, plus precondition negatives, "
                "sampled after comparison (M-COMPACK-SET/RELEASE/NEG)."
            ),
        ),
        CoverPointDef(
            "rn_combined",
            {
                "snpvec_merged": Bin.values("snpvec_merged"),
                "urgent_recalc_rnrxrsp_only": Bin.values("urgent_recalc_rnrxrsp_only"),
                "data_and_error_same_cycle": Bin.values("data_and_error_same_cycle"),
            },
            goal=100.0,
            description=(
                "[CK-RN-COMBINED] DUT-measured combined rnRxdat+rnRxrsp snpVec, "
                "urgentRead recalc, data and error outcome, sampled after comparison "
                "(M-RN-COMBINED-SNP/URGENT/DATA)."
            ),
        ),
        CoverPointDef(
            "match_unique",
            {
                "valid_reqid_match": Bin.values("valid_reqid_match"),
                "snrxdat_no_snp_precondition": Bin.values("snrxdat_no_snp_precondition"),
                "rnrxdat_replsnp_filtered": Bin.values("rnrxdat_replsnp_filtered"),
                "rnrxsp_snp_pending_filtered": Bin.values("rnrxsp_snp_pending_filtered"),
                "compack_precondition_filtered": Bin.values("compack_precondition_filtered"),
                "nomatch_no_effect": Bin.values("nomatch_no_effect"),
            },
            goal=100.0,
            description=(
                "[CK-MATCH-UNIQUE] DUT-measured slot-selection and precondition filter "
                "outcomes for valid reqID matches and negative inputs, sampled after "
                "comparison (M-MATCH-KEY/NOMATCH)."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-COLLECT: request-key matching and response/data merge behavior; "
        "requirements FC-SNRXDAT, FC-RNRXDAT, FC-BYPASS, FC-SNRXSP, "
        "FC-RNRXSP-SNP, FC-RNRXSP-COMPACK, FC-RN-COMBINED and FC-MATCH-UNIQUE."
    ),
)

OUTPUT_COVERAGE = CoverGroupDef(
    "response_unit_fg_output",
    (
        CoverPointDef(
            "txrsp",
            {
                "qualified_nonread": Bin.values("qualified_nonread"),
                "map_1b_to_05": Bin.values("map_1b_to_05"),
                "map_17_to_05": Bin.values("map_17_to_05"),
                "map_42_miss_to_05": Bin.values("map_42_miss_to_05"),
                "map_other_to_04": Bin.values("map_other_to_04"),
                "fields_match": Bin.values("fields_match"),
                "fires_without_compack": Bin.values("fires_without_compack"),
                "handshake_sets_scomp_release": Bin.values("handshake_sets_scomp_release"),
            },
            goal=100.0,
            description=(
                "[CK-TX-RSP] DUT-measured txrsp qualification, mapped opcode, payload, "
                "compack independence and handshake/release outcome, sampled after the "
                "corresponding comparison (M-TXRSP-QUALIFY/MAP/FIELDS/NOCOMPACK/HANDSHAKE)."
            ),
        ),
        CoverPointDef(
            "txdat",
            {
                "qualify_read_0x7": Bin.values("qualify_read_0x7"),
                "qualify_read_0x26": Bin.values("qualify_read_0x26"),
                "fields_and_beats_match": Bin.values("fields_and_beats_match"),
                "handshake_sets_scomp_release": Bin.values("handshake_sets_scomp_release"),
                "no_wcomp_required": Bin.values("no_wcomp_required"),
            },
            goal=100.0,
            description=(
                "[CK-TX-DAT] DUT-measured txdat read qualification, two-beat payload, "
                "w_comp independence and handshake/release outcome, sampled after "
                "comparison (M-TXDAT-QUALIFY/FIELDS/HANDSHAKE)."
            ),
        ),
        CoverPointDef(
            "txarb",
            {
                "round_robin_pending_evolution": Bin.values("round_robin_pending_evolution"),
                "two_channel_independent_scomp": Bin.values("two_channel_independent_scomp"),
                "all_eligible_served": Bin.values("all_eligible_served"),
            },
            goal=100.0,
            description=(
                "[CK-TX-ARB] DUT-measured selected-slot order, independent txrsp/txdat "
                "arbiters and bounded service of every eligible slot, sampled after "
                "comparison (M-TXARB-RR/TWOCH/NOSTARVE)."
            ),
        ),
        CoverPointDef(
            "txbp",
            {
                "out_valid_held_when_ready_low": Bin.values("out_valid_held_when_ready_low"),
                "arbitration_advances_only_on_handshake": Bin.values("arbitration_advances_only_on_handshake"),
                "comb_selection_changes_during_wait": Bin.values("comb_selection_changes_during_wait"),
            },
            goal=100.0,
            description=(
                "[CK-TX-BACKPRESSURE] DUT-measured out_valid during ready=0, state "
                "advance only on valid&ready, and combinational selection behavior "
                "while waiting, sampled after comparison (M-TXBP-VALID/COMB)."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-OUTPUT: txrsp/txdat qualification, arbitration, handshake and "
        "backpressure behavior; requirements FC-TX-RSP, FC-TX-DAT, FC-TX-ARB "
        "and FC-TX-BACKPRESSURE."
    ),
)

URGENT_COVERAGE = CoverGroupDef(
    "response_unit_fg_urgent",
    (
        CoverPointDef(
            "urgent",
            {
                "valid_after_recalc_zero": Bin.values("valid_after_recalc_zero"),
                "lowest_slot_priority": Bin.values("lowest_slot_priority"),
                "payload_matches_slot": Bin.values("payload_matches_slot"),
                "handshake_sets_surgent_no_repeat": Bin.values("handshake_sets_surgent_no_repeat"),
                "no_urgent_after_alloc": Bin.values("no_urgent_after_alloc"),
            },
            goal=100.0,
            description=(
                "[CK-URGENT] DUT-measured urgentRead valid, fixed lowest-slot choice, "
                "payload, handshake state update and allocation non-trigger, sampled "
                "after comparison (M-URGENT-RECALC/PRIO/HANDSHAKE/ALLOC)."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-URGENT: urgentRead trigger, selection and handshake behavior; "
        "requirement FC-URGENT."
    ),
)

INFO_COVERAGE = CoverGroupDef(
    "response_unit_fg_info",
    (
        CoverPointDef(
            "info_view",
            {
                "valid_masks_will_free": Bin.values("valid_masks_will_free"),
                "field_mapping_matches": Bin.values("field_mapping_matches"),
                "empty_and_released_cleared": Bin.values("empty_and_released_cleared"),
            },
            goal=100.0,
            description=(
                "[CK-INFO-VIEW] DUT-measured 16-slot respInfo valid masking, field "
                "mapping and cleared-slot visibility, sampled after comparison "
                "(M-INFO-VALID/FIELDS/CLEAR)."
            ),
        ),
        CoverPointDef(
            "info_compack",
            {
                "comb_visible_same_cycle": Bin.values("comb_visible_same_cycle"),
                "registered_next_cycle": Bin.values("registered_next_cycle"),
                "comb_ignores_preconditions": Bin.values("comb_ignores_preconditions"),
            },
            goal=100.0,
            description=(
                "[CK-INFO-COMPACK] DUT-measured respInfo w_compack on the same cycle "
                "and next cycle for accepted and non-accepted slots, sampled after "
                "comparison (M-INFO-COMPACK-COMB/REG)."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-INFO: respInfo status view and same-cycle w_compack exposure; "
        "requirements FC-INFO-VIEW and FC-INFO-COMPACK."
    ),
)

RESET_COVERAGE = CoverGroupDef(
    "response_unit_fg_reset",
    (
        CoverPointDef(
            "reset",
            {
                "assert_clears_all_slots_and_arb": Bin.values("assert_clears_all_slots_and_arb"),
                "release_outputs_zero_and_new_alloc": Bin.values("release_outputs_zero_and_new_alloc"),
                "reset_priority_over_concurrent_inputs": Bin.values("reset_priority_over_concurrent_inputs"),
            },
            goal=100.0,
            description=(
                "[CK-RESET] DUT-measured reset assertion clearing, release recovery "
                "and reset-vs-input/ready priority, sampled after comparison "
                "(M-RESET-ASSERT/RELEASE/CONCURRENT)."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RESET: observable asynchronous clear and post-reset recovery; "
        "requirement FC-RESET. In-flight cancellation/replay remains outside "
        "positive coverage pending an independent system contract."
    ),
)


GROUP_DEFINITIONS = {
    "alloc": ALLOC_COVERAGE,
    "collect": COLLECT_COVERAGE,
    "output": OUTPUT_COVERAGE,
    "urgent": URGENT_COVERAGE,
    "info": INFO_COVERAGE,
    "reset": RESET_COVERAGE,
}

INSTANCE_NAMES = {
    "alloc": "response_unit.fg_alloc",
    "collect": "response_unit.fg_collect",
    "output": "response_unit.fg_output",
    "urgent": "response_unit.fg_urgent",
    "info": "response_unit.fg_info",
    "reset": "response_unit.fg_reset",
}

COVERAGE_CONTRACT = "response_unit.functional-coverage/v1"

CK_POINT_MAP = {
    "CK-ALLOC-SELECT": "alloc_select",
    "CK-ALLOC-S4": "alloc_s4",
    "CK-ALLOC-S6": "alloc_s6",
    "CK-ALLOC-FREE": "alloc_free",
    "CK-SNRXDAT": "snrxdat",
    "CK-RNRXDAT": "rnrxdat",
    "CK-BYPASS": "bypass",
    "CK-SNRXSP": "snrxsp",
    "CK-RNRXSP-SNP": "rnrxsp_snp",
    "CK-RNRXSP-COMPACK": "compack",
    "CK-RN-COMBINED": "rn_combined",
    "CK-MATCH-UNIQUE": "match_unique",
    "CK-TX-RSP": "txrsp",
    "CK-TX-DAT": "txdat",
    "CK-TX-ARB": "txarb",
    "CK-TX-BACKPRESSURE": "txbp",
    "CK-URGENT": "urgent",
    "CK-INFO-VIEW": "info_view",
    "CK-INFO-COMPACK": "info_compack",
    "CK-RESET": "reset",
}

POINT_GROUP = {
    point: group
    for group, points in {
        "alloc": ("alloc_select", "alloc_s4", "alloc_s6", "alloc_free"),
        "collect": (
            "snrxdat",
            "rnrxdat",
            "bypass",
            "snrxsp",
            "rnrxsp_snp",
            "compack",
            "rn_combined",
            "match_unique",
        ),
        "output": ("txrsp", "txdat", "txarb", "txbp"),
        "urgent": ("urgent",),
        "info": ("info_view", "info_compack"),
        "reset": ("reset",),
    }.items()
    for point in points
}

GROUP_POINT_NAMES = {
    "alloc": ("alloc_select", "alloc_s4", "alloc_s6", "alloc_free"),
    "collect": (
        "snrxdat",
        "rnrxdat",
        "bypass",
        "snrxsp",
        "rnrxsp_snp",
        "compack",
        "rn_combined",
        "match_unique",
    ),
    "output": ("txrsp", "txdat", "txarb", "txbp"),
    "urgent": ("urgent",),
    "info": ("info_view", "info_compack"),
    "reset": ("reset",),
}

POINT_VALUES = {
    "alloc_select": (
        "single_s4_lowest",
        "single_s6_lowest",
        "dual_distinct",
        "dual_s6_first",
        "full_drop",
        "will_free_no_reuse",
    ),
    "alloc_s4": ("fields_loaded", "forced_status", "stale_data_preserved"),
    "alloc_s6": ("forced_status", "data_loaded_tx_ready"),
    "alloc_free": (
        "will_free_comb_suppressed",
        "next_cycle_valid_cleared",
        "release_cycle_no_reuse",
        "slot_reused_after_release",
        "missing_state_no_release",
    ),
    "snrxdat": (
        "beat0_written",
        "beat1_written",
        "first_beat_wdatrsp_low",
        "second_beat_wdatrsp_high",
        "txdat_data_match",
        "nomatch_no_side_effect",
    ),
    "rnrxdat": (
        "data_beat_written",
        "snp_state_updated",
        "txdat_data_match",
        "err_0x7_resp_bit2",
        "err_0x8_0x9_wcomp_clear",
        "err_0x26_no_error_handling",
        "replsnp_no_side_effect",
    ),
    "bypass": (
        "bypass0_writes_data0",
        "bypass0_keeps_data1_old",
        "bypass1_writes_selected_beat",
        "priority_bypass1_over_bypass0",
        "priority_bypass0_over_rn",
        "priority_rn_over_sn",
        "unwritten_beat_keeps_old",
    ),
    "snrxsp": (
        "opcode4_sets_wcomp",
        "opcode5_sets_wcomp",
        "txrsp_eligible_after_wcomp",
        "rn_error_suppresses_wcomp",
        "nomatch_no_change",
    ),
    "rnrxsp_snp": (
        "snpvec_updates_from_srcid",
        "snp_done_no_update",
        "urgent_recalc_zero",
        "urgent_recalc_one",
    ),
    "compack": (
        "accepted_sets_compack",
        "compack_triggers_release",
        "neg_scomp_zero",
        "neg_wdatrsp_zero",
        "neg_already_compack",
    ),
    "rn_combined": (
        "snpvec_merged",
        "urgent_recalc_rnrxrsp_only",
        "data_and_error_same_cycle",
    ),
    "match_unique": (
        "valid_reqid_match",
        "snrxdat_no_snp_precondition",
        "rnrxdat_replsnp_filtered",
        "rnrxsp_snp_pending_filtered",
        "compack_precondition_filtered",
        "nomatch_no_effect",
    ),
    "txrsp": (
        "qualified_nonread",
        "map_1b_to_05",
        "map_17_to_05",
        "map_42_miss_to_05",
        "map_other_to_04",
        "fields_match",
        "fires_without_compack",
        "handshake_sets_scomp_release",
    ),
    "txdat": (
        "qualify_read_0x7",
        "qualify_read_0x26",
        "fields_and_beats_match",
        "handshake_sets_scomp_release",
        "no_wcomp_required",
    ),
    "txarb": (
        "round_robin_pending_evolution",
        "two_channel_independent_scomp",
        "all_eligible_served",
    ),
    "txbp": (
        "out_valid_held_when_ready_low",
        "arbitration_advances_only_on_handshake",
        "comb_selection_changes_during_wait",
    ),
    "urgent": (
        "valid_after_recalc_zero",
        "lowest_slot_priority",
        "payload_matches_slot",
        "handshake_sets_surgent_no_repeat",
        "no_urgent_after_alloc",
    ),
    "info_view": (
        "valid_masks_will_free",
        "field_mapping_matches",
        "empty_and_released_cleared",
    ),
    "info_compack": (
        "comb_visible_same_cycle",
        "registered_next_cycle",
        "comb_ignores_preconditions",
    ),
    "reset": (
        "assert_clears_all_slots_and_arb",
        "release_outputs_zero_and_new_alloc",
        "reset_priority_over_concurrent_inputs",
    ),
}


# Planned matrix outcomes -> (coverage point, bin).  Every planned row in
# docs/spec/verification/response_unit.md is represented; unresolved gap rows
# (M-SNRXDAT-DUP, M-MATCH-DUP, M-TXBP-STABLE, M-URGENT-IDLE,
# M-INFO-COMPACK-CONTRACT, M-RESET-INFLIGHT) are intentionally absent.
MATRIX_OUTCOME_COVERAGE = {
    ("M-ALLOC-SELECT-SINGLE", "s4"): ("alloc_select", "single_s4_lowest"),
    ("M-ALLOC-SELECT-SINGLE", "s6"): ("alloc_select", "single_s6_lowest"),
    ("M-ALLOC-SELECT-DUAL", "default"): ("alloc_select", "dual_distinct"),
    ("M-ALLOC-SELECT-S6PRIO", "default"): ("alloc_select", "dual_s6_first"),
    ("M-ALLOC-SELECT-FULL", "default"): ("alloc_select", "full_drop"),
    ("M-ALLOC-WILLFREE-NOREUSE", "default"): ("alloc_select", "will_free_no_reuse"),
    ("M-ALLOC-S4-LOAD", "default"): ("alloc_s4", "fields_loaded"),
    ("M-ALLOC-S4-FORCED", "default"): ("alloc_s4", "forced_status"),
    ("M-ALLOC-S4-DATAHOLD", "default"): ("alloc_s4", "stale_data_preserved"),
    ("M-ALLOC-S6-FORCED", "default"): ("alloc_s6", "forced_status"),
    ("M-ALLOC-S6-DATA", "default"): ("alloc_s6", "data_loaded_tx_ready"),
    ("M-ALLOC-FREE-COMB", "default"): ("alloc_free", "will_free_comb_suppressed"),
    ("M-ALLOC-FREE-CLEAR", "default"): ("alloc_free", "next_cycle_valid_cleared"),
    ("M-ALLOC-FREE-NOREUSE", "default"): ("alloc_free", "release_cycle_no_reuse"),
    ("M-ALLOC-FREE-REUSE", "default"): ("alloc_free", "slot_reused_after_release"),
    ("M-ALLOC-FREE-NEG", "default"): ("alloc_free", "missing_state_no_release"),
    ("M-SNRXDAT-BEATS", "beat0"): ("snrxdat", "beat0_written"),
    ("M-SNRXDAT-BEATS", "beat1"): ("snrxdat", "beat1_written"),
    ("M-SNRXDAT-WDATRSP", "first_low"): ("snrxdat", "first_beat_wdatrsp_low"),
    ("M-SNRXDAT-WDATRSP", "second_high"): ("snrxdat", "second_beat_wdatrsp_high"),
    ("M-SNRXDAT-DATA", "default"): ("snrxdat", "txdat_data_match"),
    ("M-SNRXDAT-NOMATCH", "default"): ("snrxdat", "nomatch_no_side_effect"),
    ("M-RNRXDAT-DATA", "default"): ("rnrxdat", "data_beat_written"),
    ("M-RNRXDAT-SNP", "default"): ("rnrxdat", "snp_state_updated"),
    ("M-RNRXDAT-TXDAT", "default"): ("rnrxdat", "txdat_data_match"),
    ("M-RNRXDAT-ERR-0x7", "default"): ("rnrxdat", "err_0x7_resp_bit2"),
    ("M-RNRXDAT-ERR-0x8", "default"): ("rnrxdat", "err_0x8_0x9_wcomp_clear"),
    ("M-RNRXDAT-ERR-0x26", "default"): ("rnrxdat", "err_0x26_no_error_handling"),
    ("M-RNRXDAT-REPLSNP", "default"): ("rnrxdat", "replsnp_no_side_effect"),
    ("M-BYPASS-0-DATA", "default"): ("bypass", "bypass0_writes_data0"),
    ("M-BYPASS-0-OTHER", "default"): ("bypass", "bypass0_keeps_data1_old"),
    ("M-BYPASS-1-DATA", "default"): ("bypass", "bypass1_writes_selected_beat"),
    ("M-BYPASS-PRIO", "bypass1_over_bypass0"): ("bypass", "priority_bypass1_over_bypass0"),
    ("M-BYPASS-PRIO", "bypass0_over_rn"): ("bypass", "priority_bypass0_over_rn"),
    ("M-BYPASS-PRIO", "rn_over_sn"): ("bypass", "priority_rn_over_sn"),
    ("M-BYPASS-OLD", "default"): ("bypass", "unwritten_beat_keeps_old"),
    ("M-SNRXSP-SET", "opcode4"): ("snrxsp", "opcode4_sets_wcomp"),
    ("M-SNRXSP-SET", "opcode5"): ("snrxsp", "opcode5_sets_wcomp"),
    ("M-SNRXSP-ELIG", "default"): ("snrxsp", "txrsp_eligible_after_wcomp"),
    ("M-SNRXSP-SUPPRESS", "default"): ("snrxsp", "rn_error_suppresses_wcomp"),
    ("M-SNRXSP-NOMATCH", "default"): ("snrxsp", "nomatch_no_change"),
    ("M-RNRXSP-SNP-UPDATE", "default"): ("rnrxsp_snp", "snpvec_updates_from_srcid"),
    ("M-RNRXSP-SNP-DONE", "default"): ("rnrxsp_snp", "snp_done_no_update"),
    ("M-RNRXSP-URGENT-RECALC", "zero"): ("rnrxsp_snp", "urgent_recalc_zero"),
    ("M-RNRXSP-URGENT-RECALC", "one"): ("rnrxsp_snp", "urgent_recalc_one"),
    ("M-COMPACK-SET", "default"): ("compack", "accepted_sets_compack"),
    ("M-COMPACK-RELEASE", "default"): ("compack", "compack_triggers_release"),
    ("M-COMPACK-NEG", "scomp_zero"): ("compack", "neg_scomp_zero"),
    ("M-COMPACK-NEG", "wdatrsp_zero"): ("compack", "neg_wdatrsp_zero"),
    ("M-COMPACK-NEG", "already_compack"): ("compack", "neg_already_compack"),
    ("M-RN-COMBINED-SNP", "default"): ("rn_combined", "snpvec_merged"),
    ("M-RN-COMBINED-URGENT", "default"): ("rn_combined", "urgent_recalc_rnrxrsp_only"),
    ("M-RN-COMBINED-DATA", "default"): ("rn_combined", "data_and_error_same_cycle"),
    ("M-MATCH-KEY", "match"): ("match_unique", "valid_reqid_match"),
    ("M-MATCH-KEY", "snrxdat_no_snp_precondition"): ("match_unique", "snrxdat_no_snp_precondition"),
    ("M-MATCH-KEY", "rnrxdat_replsnp_filter"): ("match_unique", "rnrxdat_replsnp_filtered"),
    ("M-MATCH-KEY", "rnrxsp_snp_pending"): ("match_unique", "rnrxsp_snp_pending_filtered"),
    ("M-MATCH-KEY", "compack_precondition"): ("match_unique", "compack_precondition_filtered"),
    ("M-MATCH-NOMATCH", "default"): ("match_unique", "nomatch_no_effect"),
    ("M-TXRSP-QUALIFY", "default"): ("txrsp", "qualified_nonread"),
    ("M-TXRSP-MAP", "1b"): ("txrsp", "map_1b_to_05"),
    ("M-TXRSP-MAP", "17"): ("txrsp", "map_17_to_05"),
    ("M-TXRSP-MAP", "42_miss"): ("txrsp", "map_42_miss_to_05"),
    ("M-TXRSP-MAP", "other"): ("txrsp", "map_other_to_04"),
    ("M-TXRSP-FIELDS", "default"): ("txrsp", "fields_match"),
    ("M-TXRSP-NOCOMPACK", "default"): ("txrsp", "fires_without_compack"),
    ("M-TXRSP-HANDSHAKE", "default"): ("txrsp", "handshake_sets_scomp_release"),
    ("M-TXDAT-QUALIFY", "0x7"): ("txdat", "qualify_read_0x7"),
    ("M-TXDAT-QUALIFY", "0x26"): ("txdat", "qualify_read_0x26"),
    ("M-TXDAT-QUALIFY", "no_wcomp"): ("txdat", "no_wcomp_required"),
    ("M-TXDAT-FIELDS", "default"): ("txdat", "fields_and_beats_match"),
    ("M-TXDAT-HANDSHAKE", "default"): ("txdat", "handshake_sets_scomp_release"),
    ("M-TXARB-RR", "default"): ("txarb", "round_robin_pending_evolution"),
    ("M-TXARB-TWOCH", "default"): ("txarb", "two_channel_independent_scomp"),
    ("M-TXARB-NOSTARVE", "default"): ("txarb", "all_eligible_served"),
    ("M-TXBP-VALID", "out_valid"): ("txbp", "out_valid_held_when_ready_low"),
    ("M-TXBP-VALID", "only_handshake_advances"): ("txbp", "arbitration_advances_only_on_handshake"),
    ("M-TXBP-COMB", "default"): ("txbp", "comb_selection_changes_during_wait"),
    ("M-URGENT-RECALC", "default"): ("urgent", "valid_after_recalc_zero"),
    ("M-URGENT-PRIO", "priority"): ("urgent", "lowest_slot_priority"),
    ("M-URGENT-PRIO", "payload"): ("urgent", "payload_matches_slot"),
    ("M-URGENT-HANDSHAKE", "default"): ("urgent", "handshake_sets_surgent_no_repeat"),
    ("M-URGENT-ALLOC", "default"): ("urgent", "no_urgent_after_alloc"),
    ("M-INFO-VALID", "default"): ("info_view", "valid_masks_will_free"),
    ("M-INFO-FIELDS", "default"): ("info_view", "field_mapping_matches"),
    ("M-INFO-CLEAR", "default"): ("info_view", "empty_and_released_cleared"),
    ("M-INFO-COMPACK-COMB", "same_cycle"): ("info_compack", "comb_visible_same_cycle"),
    ("M-INFO-COMPACK-COMB", "ignores_preconditions"): ("info_compack", "comb_ignores_preconditions"),
    ("M-INFO-COMPACK-REG", "default"): ("info_compack", "registered_next_cycle"),
    ("M-RESET-ASSERT", "default"): ("reset", "assert_clears_all_slots_and_arb"),
    ("M-RESET-RELEASE", "default"): ("reset", "release_outputs_zero_and_new_alloc"),
    ("M-RESET-CONCURRENT", "default"): ("reset", "reset_priority_over_concurrent_inputs"),
}

PLANNED_MATRIX_IDS = (
    "M-ALLOC-SELECT-SINGLE",
    "M-ALLOC-SELECT-DUAL",
    "M-ALLOC-SELECT-S6PRIO",
    "M-ALLOC-SELECT-FULL",
    "M-ALLOC-WILLFREE-NOREUSE",
    "M-ALLOC-S4-LOAD",
    "M-ALLOC-S4-FORCED",
    "M-ALLOC-S4-DATAHOLD",
    "M-ALLOC-S6-FORCED",
    "M-ALLOC-S6-DATA",
    "M-ALLOC-FREE-COMB",
    "M-ALLOC-FREE-CLEAR",
    "M-ALLOC-FREE-NOREUSE",
    "M-ALLOC-FREE-REUSE",
    "M-ALLOC-FREE-NEG",
    "M-SNRXDAT-BEATS",
    "M-SNRXDAT-WDATRSP",
    "M-SNRXDAT-DATA",
    "M-SNRXDAT-NOMATCH",
    "M-RNRXDAT-DATA",
    "M-RNRXDAT-SNP",
    "M-RNRXDAT-TXDAT",
    "M-RNRXDAT-ERR-0x7",
    "M-RNRXDAT-ERR-0x8",
    "M-RNRXDAT-ERR-0x26",
    "M-RNRXDAT-REPLSNP",
    "M-BYPASS-0-DATA",
    "M-BYPASS-0-OTHER",
    "M-BYPASS-1-DATA",
    "M-BYPASS-PRIO",
    "M-BYPASS-OLD",
    "M-SNRXSP-SET",
    "M-SNRXSP-ELIG",
    "M-SNRXSP-SUPPRESS",
    "M-SNRXSP-NOMATCH",
    "M-RNRXSP-SNP-UPDATE",
    "M-RNRXSP-URGENT-RECALC",
    "M-RNRXSP-SNP-DONE",
    "M-COMPACK-SET",
    "M-COMPACK-RELEASE",
    "M-COMPACK-NEG",
    "M-RN-COMBINED-SNP",
    "M-RN-COMBINED-URGENT",
    "M-RN-COMBINED-DATA",
    "M-MATCH-KEY",
    "M-MATCH-NOMATCH",
    "M-TXRSP-QUALIFY",
    "M-TXRSP-MAP",
    "M-TXRSP-FIELDS",
    "M-TXRSP-NOCOMPACK",
    "M-TXRSP-HANDSHAKE",
    "M-TXDAT-QUALIFY",
    "M-TXDAT-FIELDS",
    "M-TXDAT-HANDSHAKE",
    "M-TXARB-RR",
    "M-TXARB-TWOCH",
    "M-TXARB-NOSTARVE",
    "M-TXBP-VALID",
    "M-TXBP-COMB",
    "M-URGENT-RECALC",
    "M-URGENT-PRIO",
    "M-URGENT-HANDSHAKE",
    "M-URGENT-ALLOC",
    "M-INFO-VALID",
    "M-INFO-FIELDS",
    "M-INFO-CLEAR",
    "M-INFO-COMPACK-COMB",
    "M-INFO-COMPACK-REG",
    "M-RESET-ASSERT",
    "M-RESET-RELEASE",
    "M-RESET-CONCURRENT",
)

GAP_MATRIX_IDS = (
    "M-SNRXDAT-DUP",
    "M-MATCH-DUP",
    "M-TXBP-STABLE",
    "M-URGENT-IDLE",
    "M-INFO-COMPACK-CONTRACT",
    "M-RESET-INFLIGHT",
)


@dataclass(frozen=True)
class CoverageGroups:
    """One coverage group instance for each design functional group."""

    alloc: Any
    collect: Any
    output: Any
    urgent: Any
    info: Any
    reset: Any

    def as_list(self) -> list[Any]:
        """Return all formal group instances for collection or inspection."""
        return [self.alloc, self.collect, self.output, self.urgent, self.info, self.reset]

    def reset_counts(self) -> None:
        """Clear counters while keeping the same formal definitions."""
        for group in self.as_list():
            group.reset()


ALLOC_GROUP = ALLOC_COVERAGE.instantiate(
    INSTANCE_NAMES["alloc"], contract=COVERAGE_CONTRACT
)
COLLECT_GROUP = COLLECT_COVERAGE.instantiate(
    INSTANCE_NAMES["collect"], contract=COVERAGE_CONTRACT
)
OUTPUT_GROUP = OUTPUT_COVERAGE.instantiate(
    INSTANCE_NAMES["output"], contract=COVERAGE_CONTRACT
)
URGENT_GROUP = URGENT_COVERAGE.instantiate(
    INSTANCE_NAMES["urgent"], contract=COVERAGE_CONTRACT
)
INFO_GROUP = INFO_COVERAGE.instantiate(
    INSTANCE_NAMES["info"], contract=COVERAGE_CONTRACT
)
RESET_GROUP = RESET_COVERAGE.instantiate(
    INSTANCE_NAMES["reset"], contract=COVERAGE_CONTRACT
)

FORMAL_GROUPS = CoverageGroups(
    alloc=ALLOC_GROUP,
    collect=COLLECT_GROUP,
    output=OUTPUT_GROUP,
    urgent=URGENT_GROUP,
    info=INFO_GROUP,
    reset=RESET_GROUP,
)

_RUN_ID: str | None = None
_RUN_METADATA: Mapping[str, Any] | None = None


def create_coverage(
    *,
    run_id: str | None = None,
    run_metadata: Mapping[str, Any] | None = None,
) -> CoverageGroups:
    """Return the formal coverage groups used by the current DUT run.

    The six formal groups are process-level instances: every real DUT case in
    one run samples the same formal group per design FG, so the aggregate
    counters describe that full run.  ``run_id`` and ``run_metadata`` are
    attached as default per-sample metadata and never reset existing counters.
    """
    self_check()
    global _RUN_ID, _RUN_METADATA
    _RUN_ID = run_id
    _RUN_METADATA = run_metadata
    return FORMAL_GROUPS


def _sample_metadata(
    metadata: Mapping[str, Any] | None,
) -> Mapping[str, Any] | None:
    merged: dict[str, Any] = dict(_RUN_METADATA or {})
    if _RUN_ID is not None:
        merged.setdefault("run_id", _RUN_ID)
    if metadata:
        merged.update(metadata)
    return merged or None


def sample_group_points(
    coverage: CoverageGroups | None,
    group_name: str,
    observations: Mapping[str, str],
    *,
    metadata: Mapping[str, Any] | None = None,
    details: bool = False,
) -> Any:
    """Sample one event for the named functional group.

    Points not observed in this event receive ``UNOBSERVED`` so they do not
    match any formal bin.  Call this only from the real DUT comparison path
    after capturing the DUT snapshot and running the independent ``ut_check``
    comparison; every supplied outcome is validated against the formal bins
    before ``sample()`` is called on the group instance for that FG.
    """
    if group_name not in GROUP_DEFINITIONS:
        raise ValueError(f"unknown functional group: {group_name}")
    if coverage is not None and coverage is not FORMAL_GROUPS:
        raise ValueError(
            "coverage must be the formal CoverageGroups returned by create_coverage()"
        )
    point_names = GROUP_POINT_NAMES[group_name]
    unexpected = set(observations) - set(point_names)
    if unexpected:
        raise ValueError(
            f"points {sorted(unexpected)} do not belong to coverage group {group_name!r}"
        )
    payload = {point: UNOBSERVED for point in point_names}
    for point, value in observations.items():
        allowed = POINT_VALUES[point]
        if value not in allowed:
            raise ValueError(
                f"value {value!r} is not a formal bin for point {point!r}; "
                f"expected one of {allowed}"
            )
        payload[point] = value
    sample_metadata = _sample_metadata(metadata)
    if group_name == "alloc":
        return ALLOC_GROUP.sample(payload, metadata=sample_metadata, details=details)
    if group_name == "collect":
        return COLLECT_GROUP.sample(payload, metadata=sample_metadata, details=details)
    if group_name == "output":
        return OUTPUT_GROUP.sample(payload, metadata=sample_metadata, details=details)
    if group_name == "urgent":
        return URGENT_GROUP.sample(payload, metadata=sample_metadata, details=details)
    if group_name == "info":
        return INFO_GROUP.sample(payload, metadata=sample_metadata, details=details)
    return RESET_GROUP.sample(payload, metadata=sample_metadata, details=details)


def sample_point(
    coverage: CoverageGroups,
    point_name: str,
    value: str,
    *,
    metadata: Mapping[str, Any] | None = None,
    details: bool = False,
) -> Any:
    """Sample one formal coverage point after its DUT comparison completed."""
    group_name = POINT_GROUP.get(point_name)
    if group_name is None:
        raise ValueError(f"unknown coverage point: {point_name}")
    return sample_group_points(
        coverage,
        group_name,
        {point_name: value},
        metadata=metadata,
        details=details,
    )


def sample_matrix_outcome(
    coverage: CoverageGroups,
    matrix_id: str,
    outcome: str = "default",
    *,
    metadata: Mapping[str, Any] | None = None,
    details: bool = False,
) -> Any:
    """Sample the bin tied to one planned verification-matrix outcome.

    Call this only after the corresponding real DUT snapshot was captured and
    the independent ``ut_check`` comparison for that matrix unit ran.
    """
    key = (matrix_id, outcome)
    mapping = MATRIX_OUTCOME_COVERAGE.get(key)
    if mapping is None:
        if matrix_id in GAP_MATRIX_IDS:
            raise ValueError(
                f"{matrix_id} is an unresolved gap and must not be sampled as a formal hit"
            )
        outcomes = sorted(
            outcome_key
            for (matrix, outcome_key) in MATRIX_OUTCOME_COVERAGE
            if matrix == matrix_id
        )
        if outcomes:
            raise ValueError(
                f"unknown outcome {outcome!r} for {matrix_id}; expected one of {outcomes}"
            )
        raise ValueError(f"unknown planned matrix row: {matrix_id}")
    point_name, bin_name = mapping
    return sample_point(
        coverage,
        point_name,
        bin_name,
        metadata=metadata,
        details=details,
    )


def self_check() -> dict[str, int]:
    """Verify coverage-to-checkpoint and matrix-to-bin traceability."""
    if len(CK_POINT_MAP) != 20:
        raise ValueError(f"expected 20 checkpoints, found {len(CK_POINT_MAP)}")
    if set(CK_POINT_MAP) == set():
        raise ValueError("no checkpoint-to-point mapping was declared")
    if len(GROUP_DEFINITIONS) != 6:
        raise ValueError(f"expected 6 functional groups, found {len(GROUP_DEFINITIONS)}")
    if len(POINT_VALUES) != 20:
        raise ValueError(f"expected 20 coverage points, found {len(POINT_VALUES)}")
    mapped_points = set(CK_POINT_MAP.values())
    if len(mapped_points) != len(CK_POINT_MAP):
        raise ValueError("multiple checkpoints map to the same coverage point")
    if mapped_points != set(POINT_VALUES):
        raise ValueError(
            "checkpoint points do not cover the formal coverage points: "
            f"missing={sorted(set(POINT_VALUES) - mapped_points)}, "
            f"extra={sorted(mapped_points - set(POINT_VALUES))}"
        )

    for ck_id, point_name in CK_POINT_MAP.items():
        if not ck_id.startswith("CK-"):
            raise ValueError(f"invalid checkpoint id: {ck_id}")
        if point_name not in POINT_GROUP:
            raise ValueError(f"{ck_id} maps to unknown point {point_name}")

    if len(POINT_GROUP) != len(POINT_VALUES):
        raise ValueError("point-to-group and point bin maps disagree")
    for point_name, group_name in POINT_GROUP.items():
        if group_name not in GROUP_DEFINITIONS:
            raise ValueError(f"point {point_name} has unknown group {group_name}")
        if point_name not in GROUP_POINT_NAMES[group_name]:
            raise ValueError(f"point {point_name} missing from group {group_name}")
        allowed = POINT_VALUES[point_name]
        if not allowed:
            raise ValueError(f"point {point_name} has no formal bins")
        if len(set(allowed)) != len(allowed):
            raise ValueError(f"point {point_name} has duplicate bin names")

    if len(set(PLANNED_MATRIX_IDS)) != len(PLANNED_MATRIX_IDS):
        raise ValueError("duplicate planned matrix row id")
    if len(set(GAP_MATRIX_IDS)) != len(GAP_MATRIX_IDS):
        raise ValueError("duplicate gap matrix row id")
    if set(PLANNED_MATRIX_IDS) & set(GAP_MATRIX_IDS):
        raise ValueError("a matrix row is marked both planned and gap")
    if len(PLANNED_MATRIX_IDS) != 71 or len(GAP_MATRIX_IDS) != 6:
        raise ValueError(
            "expected 71 planned and 6 gap matrix rows, found "
            f"{len(PLANNED_MATRIX_IDS)} planned and {len(GAP_MATRIX_IDS)} gap"
        )

    mapped_matrix_ids = {matrix_id for (matrix_id, _) in MATRIX_OUTCOME_COVERAGE}
    missing = set(PLANNED_MATRIX_IDS) - mapped_matrix_ids
    extra = mapped_matrix_ids - set(PLANNED_MATRIX_IDS)
    if missing or extra:
        raise ValueError(
            f"matrix coverage mismatch: missing={sorted(missing)}, extra={sorted(extra)}"
        )
    gap_mapped = mapped_matrix_ids & set(GAP_MATRIX_IDS)
    if gap_mapped:
        raise ValueError(f"gap matrix rows must not have formal bins: {sorted(gap_mapped)}")

    mapped_bins = list(MATRIX_OUTCOME_COVERAGE.values())
    if len(set(mapped_bins)) != len(mapped_bins):
        raise ValueError("multiple matrix outcomes map to the same formal bin")
    formal_bins = {
        (point_name, bin_name)
        for point_name, values in POINT_VALUES.items()
        for bin_name in values
    }
    unmapped_bins = formal_bins - set(mapped_bins)
    extra_bins = set(mapped_bins) - formal_bins
    if unmapped_bins or extra_bins:
        raise ValueError(
            "formal bin coverage mismatch: "
            f"unmapped={sorted(unmapped_bins)}, extra={sorted(extra_bins)}"
        )

    for (matrix_id, outcome), (point_name, bin_name) in MATRIX_OUTCOME_COVERAGE.items():
        if not matrix_id.startswith("M-"):
            raise ValueError(f"invalid matrix row id: {matrix_id}")
        if point_name not in POINT_VALUES:
            raise ValueError(f"{matrix_id}/{outcome} maps to unknown point {point_name}")
        if bin_name not in POINT_VALUES[point_name]:
            raise ValueError(
                f"{matrix_id}/{outcome} maps to unknown bin {bin_name!r} "
                f"for point {point_name}"
            )

    # Check the constructed definitions when their implementation exposes their
    # point containers, so drift between code and traceability maps is caught.
    for group_name, definition in GROUP_DEFINITIONS.items():
        points = getattr(definition, "points", None)
        if points is None:
            continue
        declared = tuple(getattr(point, "name", None) for point in points)
        expected = GROUP_POINT_NAMES[group_name]
        if declared != expected:
            raise ValueError(
                f"group {group_name} declared points {declared} != expected {expected}"
            )
        for point in points:
            name = getattr(point, "name", None)
            bins = getattr(point, "bins", None)
            if bins is not None and name in POINT_VALUES:
                declared_bins = tuple(bins)
                if declared_bins != POINT_VALUES[name]:
                    raise ValueError(
                        f"point {name} bins {declared_bins} != expected {POINT_VALUES[name]}"
                    )
            description = getattr(point, "description", "")
            ck_id = next(
                (ck for ck, mapped_point in CK_POINT_MAP.items() if mapped_point == name),
                None,
            )
            if ck_id is not None and not description.startswith(f"[{ck_id}]"):
                raise ValueError(
                    f"point {name} description must start with [{ck_id}]"
                )

    return {
        "checkpoints": len(CK_POINT_MAP),
        "groups": len(GROUP_DEFINITIONS),
        "points": len(POINT_VALUES),
        "bins": sum(len(values) for values in POINT_VALUES.values()),
        "planned_matrix_rows": len(PLANNED_MATRIX_IDS),
        "planned_outcomes": len(MATRIX_OUTCOME_COVERAGE),
        "gap_matrix_rows": len(GAP_MATRIX_IDS),
    }


__all__ = [
    "ALLOC_COVERAGE",
    "ALLOC_GROUP",
    "COLLECT_COVERAGE",
    "COLLECT_GROUP",
    "COVERAGE_CONTRACT",
    "CK_POINT_MAP",
    "CoverageGroups",
    "FORMAL_GROUPS",
    "GAP_MATRIX_IDS",
    "GROUP_DEFINITIONS",
    "GROUP_POINT_NAMES",
    "INFO_COVERAGE",
    "INFO_GROUP",
    "INSTANCE_NAMES",
    "MATRIX_OUTCOME_COVERAGE",
    "OUTPUT_COVERAGE",
    "OUTPUT_GROUP",
    "PLANNED_MATRIX_IDS",
    "POINT_GROUP",
    "POINT_VALUES",
    "RESET_COVERAGE",
    "RESET_GROUP",
    "UNOBSERVED",
    "URGENT_COVERAGE",
    "URGENT_GROUP",
    "create_coverage",
    "sample_group_points",
    "sample_matrix_outcome",
    "sample_point",
    "self_check",
]
