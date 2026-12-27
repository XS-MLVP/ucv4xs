"""Formal functional coverage for v_best_offset_prefetch.

Each covergroup maps one verification checkpoint to the real transaction
attribute observed after the corresponding DUT snapshot has been compared.
Call :func:`sample_checkpoint` from the monitor/checker integration point;
do not sample planned stimulus or an expected-only model result.

The positive bins cover the active/planned outcomes in
``docs/spec/verification/v_best_offset_prefetch.md``. Outcomes that remain
``gap`` or ``out-of-domain`` in that contract are intentionally not converted
into positive coverage goals.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

NOT_APPLICABLE = "__not_applicable__"


TRAIN_HANDSHAKE_DEF = CoverGroupDef(
    "FG-TRAIN.CK-TRAIN-HANDSHAKE",
    (
        CoverPointDef(
            "handshake",
            {
                "accepted": Bin.values("accepted"),
                "rejected_hold": Bin.values("rejected_hold"),
            },
            description=(
                "[CK-TRAIN-HANDSHAKE] Rising-edge io_train_valid/io_train_ready "
                "classification sampled after the accepted-history model checks "
                "candidate and learning consequences."
            ),
        ),
        CoverPointDef(
            "effect",
            {
                "candidate_and_learning": Bin.values("candidate_and_learning"),
                "no_new_work": Bin.values("no_new_work"),
            },
            description=(
                "[CK-TRAIN-HANDSHAKE] End-to-end effect observed on io_req_valid, "
                "io_tlb_req_req_valid and the checked learning consequences."
            ),
        ),
    ),
    (
        CrossDef(
            "handshake_x_effect",
            ("handshake", "effect"),
            include=(
                ("accepted", "candidate_and_learning"),
                ("rejected_hold", "no_new_work"),
            ),
            description=(
                "[CK-TRAIN-HANDSHAKE] Pairs each handshake decision with its "
                "independently checked absence or presence of side effects."
            ),
        ),
    ),
    description=(
        "[FG-TRAIN] [FC-TRAIN-HANDSHAKE] [CK-TRAIN-HANDSHAKE] Real DUT "
        "io_train_valid/io_train_ready and downstream effect summary."
    ),
)

TRAIN_CONCURRENT_DEF = CoverGroupDef(
    "FG-TRAIN.CK-TRAIN-CONCURRENT",
    (
        CoverPointDef(
            "enable_mode",
            {
                "disabled": Bin.values("disabled"),
                "enabled": Bin.values("enabled"),
            },
            description=(
                "[CK-TRAIN-CONCURRENT] io_enable value at an accepted training "
                "transaction, sampled only after the concurrent obligations are checked."
            ),
        ),
        CoverPointDef(
            "consequence",
            {
                "learning_only": Bin.values("learning_only"),
                "candidate_and_learning": Bin.values("candidate_and_learning"),
            },
            description=(
                "[CK-TRAIN-CONCURRENT] Observed candidate issue combined with the "
                "checked delay, teacher and student learning consequences."
            ),
        ),
    ),
    (
        CrossDef(
            "enable_x_consequence",
            ("enable_mode", "consequence"),
            include=(
                ("disabled", "learning_only"),
                ("enabled", "candidate_and_learning"),
            ),
            description=(
                "[CK-TRAIN-CONCURRENT] Distinguishes enable-disabled learning-only "
                "behavior from enable-enabled candidate plus learning behavior."
            ),
        ),
    ),
    description=(
        "[FG-TRAIN] [FC-TRAIN-CONCURRENT] [CK-TRAIN-CONCURRENT] Accepted "
        "training io_enable and real DUT consequence summary."
    ),
)

ISSUE_ADDRESS_DEF = CoverGroupDef(
    "FG-ISSUE.CK-ISSUE-ADDRESS",
    (
        CoverPointDef(
            "page_path",
            {
                "same_page_direct": Bin.values("same_page_direct"),
                "cross_page_tlb": Bin.values("cross_page_tlb"),
            },
            description=(
                "[CK-ISSUE-ADDRESS] Observed request route after comparing candidate "
                "address arithmetic against io_req and io_tlb_req_req outputs."
            ),
        ),
        CoverPointDef(
            "offset_sign",
            {
                "zero": Bin.ignore(Bin.values("zero")),
                "positive": Bin.values("positive"),
                "negative": Bin.values("negative"),
            },
            description=(
                "[CK-ISSUE-ADDRESS] Selected ten-bit two's-complement offset class "
                "for the accepted training transaction; zero is retained as an "
                "excluded diagnostic because fixed reset history cannot select it."
            ),
        ),
    ),
    (
        CrossDef(
            "page_path_x_offset_sign",
            ("page_path", "offset_sign"),
            include=(
                ("same_page_direct", "positive"),
                ("same_page_direct", "negative"),
                ("cross_page_tlb", "positive"),
                ("cross_page_tlb", "negative"),
            ),
            description=(
                "[CK-ISSUE-ADDRESS] Pairs every reachable page-boundary route with "
                "the sign of the independently predicted offset."
            ),
        ),
    ),
    description=(
        "[FG-ISSUE] [FC-ISSUE-CALC] [CK-ISSUE-ADDRESS] Candidate page route and "
        "signed-offset class sampled from real DUT output transactions."
    ),
)

ISSUE_GATES_DEF = CoverGroupDef(
    "FG-ISSUE.CK-ISSUE-GATES",
    (
        CoverPointDef(
            "gate_decision",
            {
                "admitted": Bin.values("admitted"),
                "suppressed": Bin.values("suppressed"),
            },
            description=(
                "[CK-ISSUE-GATES] Whether an accepted training candidate reached "
                "the request buffer path, after checking real output behavior."
            ),
        ),
        CoverPointDef(
            "effect",
            {
                "candidate_and_learning": Bin.values("candidate_and_learning"),
                "learning_only": Bin.values("learning_only"),
            },
            description=(
                "[CK-ISSUE-GATES] Combined observed candidate effect and checked "
                "learning side effects for the gated transaction."
            ),
        ),
        CoverPointDef(
            "gate_cause",
            {
                "enable_disabled": Bin.values("enable_disabled"),
                "selection_disabled": Bin.values("selection_disabled"),
                "issue_gate_blocked": Bin.values("issue_gate_blocked"),
                "fdbk_depth_zero": Bin.values("fdbk_depth_zero"),
                "all_admit": Bin.values("all_admit"),
            },
            description=(
                "[CK-ISSUE-GATES] Independently predicted dominant admission cause "
                "for the accepted transaction history."
            ),
        ),
    ),
    (
        CrossDef(
            "decision_x_effect",
            ("gate_decision", "effect"),
            include=(
                ("admitted", "candidate_and_learning"),
                ("suppressed", "learning_only"),
            ),
            description=(
                "[CK-ISSUE-GATES] Checks that admission and suppression retain "
                "their contractually distinct side-effect signatures."
            ),
        ),
    ),
    description=(
        "[FG-ISSUE] [FC-ISSUE-GATING] [CK-ISSUE-GATES] Gate decision, cause and "
        "learning side effects from real DUT output and consequence checks."
    ),
)

FDBK_DEPTH_DEF = CoverGroupDef(
    "FG-ISSUE.CK-FDBK-DEPTH",
    (
        CoverPointDef(
            "fdbk_degree",
            {
                "zero": Bin.values("zero"),
                "one": Bin.values("one"),
                "two": Bin.values("two"),
                "three": Bin.values("three"),
            },
            description=(
                "[CK-FDBK-DEPTH] io_fdbkDegree value sampled at the candidate-buffer "
                "entry phase of a controlled comparison history."
            ),
        ),
        CoverPointDef(
            "gate_result",
            {
                "suppressed": Bin.values("suppressed"),
                "admitted": Bin.values("admitted"),
            },
            description=(
                "[CK-FDBK-DEPTH] Observed candidate admission result for the selected "
                "feedback-depth encoding."
            ),
        ),
        CoverPointDef(
            "cdp_pf_depth",
            {
                "zero": Bin.values("zero"),
            },
            description=(
                "[CK-FDBK-DEPTH] io_req_bits_cdpPfDepth observed on each delivered "
                "request; not applicable when no request is emitted."
            ),
        ),
    ),
    (
        CrossDef(
            "degree_x_gate_result",
            ("fdbk_degree", "gate_result"),
            include=(
                ("zero", "suppressed"),
                ("one", "admitted"),
                ("two", "admitted"),
                ("three", "admitted"),
            ),
            description=(
                "[CK-FDBK-DEPTH] Pairs each legal feedback-depth encoding with the "
                "observed zero/nonzero admission behavior."
            ),
        ),
    ),
    description=(
        "[FG-ISSUE] [FC-FDBK-DEPTH] [CK-FDBK-DEPTH] Controlled io_fdbkDegree "
        "comparison and real request admission/output-depth observation."
    ),
)

DELAY_LATENCY_DEF = CoverGroupDef(
    "FG-TEACHER.CK-DELAY-LATENCY",
    (
        CoverPointDef(
            "delay_value",
            {
                "zero": Bin.values("zero"),
                "one": Bin.values("one"),
                "two": Bin.values("two"),
                "mid": Bin.values("mid"),
                "max_1023": Bin.values("max_1023"),
            },
            description=(
                "[CK-DELAY-LATENCY] Accepted delay-feedback value class sampled "
                "after the FIFO countdown effect is checked on real DUT outputs."
            ),
        ),
        CoverPointDef(
            "fifo_effect",
            {
                "ordered_expected": Bin.values("ordered_expected"),
            },
            description=(
                "[CK-DELAY-LATENCY] The observed teacher/student consequence matched "
                "the independent FIFO countdown and identity model."
            ),
        ),
    ),
    (
        CrossDef(
            "delay_x_effect",
            ("delay_value", "fifo_effect"),
            include=(
                ("zero", "ordered_expected"),
                ("one", "ordered_expected"),
                ("two", "ordered_expected"),
                ("mid", "ordered_expected"),
                ("max_1023", "ordered_expected"),
            ),
            description=(
                "[CK-DELAY-LATENCY] Requires every planned delay boundary to be "
                "observed with its checked ordered effect."
            ),
        ),
    ),
    description=(
        "[FG-TEACHER] [FC-DELAY-FEEDBACK] [CK-DELAY-LATENCY] Delay value and "
        "real downstream consequence sampled after independent FIFO comparison."
    ),
)

DELAY_BACKPRESSURE_DEF = CoverGroupDef(
    "FG-TEACHER.CK-DELAY-BACKPRESSURE",
    (
        CoverPointDef(
            "block_pattern",
            {
                "sustained": Bin.values("sustained"),
                "sparse": Bin.values("sparse"),
            },
            description=(
                "[CK-DELAY-BACKPRESSURE] Read-block pattern applied while sixteen "
                "accepted delay items were outstanding."
            ),
        ),
        CoverPointDef(
            "fifo_outcome",
            {
                "all_16_ordered": Bin.values("all_16_ordered"),
            },
            description=(
                "[CK-DELAY-BACKPRESSURE] Real consequences confirmed that all sixteen "
                "items retained order, identity and one-time consumption."
            ),
        ),
    ),
    (
        CrossDef(
            "pattern_x_outcome",
            ("block_pattern", "fifo_outcome"),
            include=(
                ("sustained", "all_16_ordered"),
                ("sparse", "all_16_ordered"),
            ),
            description=(
                "[CK-DELAY-BACKPRESSURE] Requires ordered full-capacity behavior "
                "under both sustained and sparse read blocking."
            ),
        ),
    ),
    description=(
        "[FG-TEACHER] [FC-DELAY-FEEDBACK] [CK-DELAY-BACKPRESSURE] Backpressure "
        "pattern and checked sixteen-item FIFO outcome."
    ),
)

RECENT_MATCH_DEF = CoverGroupDef(
    "FG-TEACHER.CK-RECENT-MATCH",
    (
        CoverPointDef(
            "lookup_case",
            {
                "hash_collision_hit": Bin.values("hash_collision_hit"),
                "same_tag_other_set_miss": Bin.values("same_tag_other_set_miss"),
                "different_tag_same_set_miss": Bin.values("different_tag_same_set_miss"),
                "positive_offset_hit": Bin.values("positive_offset_hit"),
                "negative_offset_hit": Bin.values("negative_offset_hit"),
                "offset_mismatch_miss": Bin.values("offset_mismatch_miss"),
                "high_bits_ignored_hit": Bin.values("high_bits_ignored_hit"),
            },
            description=(
                "[CK-RECENT-MATCH] Independently predicted address/tag/offset lookup "
                "case for a checked recent-request-table result."
            ),
        ),
        CoverPointDef(
            "lookup_result",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description=(
                "[CK-RECENT-MATCH] Observed hit/miss effect mapped to the correct "
                "teacher candidate pointer and checked against the software model."
            ),
        ),
    ),
    (
        CrossDef(
            "case_x_result",
            ("lookup_case", "lookup_result"),
            include=(
                ("hash_collision_hit", "hit"),
                ("same_tag_other_set_miss", "miss"),
                ("different_tag_same_set_miss", "miss"),
                ("positive_offset_hit", "hit"),
                ("negative_offset_hit", "hit"),
                ("offset_mismatch_miss", "miss"),
                ("high_bits_ignored_hit", "hit"),
            ),
            description=(
                "[CK-RECENT-MATCH] Pairs every planned collision, tag, set and signed "
                "offset case with its independently expected hit/miss result."
            ),
        ),
    ),
    description=(
        "[FG-TEACHER] [FC-RECENT-MATCH] [CK-RECENT-MATCH] Address lookup case "
        "and real DUT hit/miss attribution after comparison."
    ),
)

TEACHER_PHASE_DEF = CoverGroupDef(
    "FG-TEACHER.CK-TEACHER-PHASE",
    (
        CoverPointDef(
            "phase_outcome",
            {
                "select_strict_better": Bin.values("select_strict_better"),
                "terminate_score_31": Bin.values("terminate_score_31"),
                "terminate_round_limit": Bin.values("terminate_round_limit"),
            },
            description=(
                "[CK-TEACHER-PHASE] Observed phase commit outcome after the teacher "
                "score history and subsequent candidate behavior are checked."
            ),
        ),
        CoverPointDef(
            "comparison_rule",
            {
                "strict_better_replaces": Bin.values("strict_better_replaces"),
                "tie_keeps_first": Bin.values("tie_keeps_first"),
                "score_saturates_31": Bin.values("score_saturates_31"),
                "round_49_continues": Bin.values("round_49_continues"),
                "round_50_terminates": Bin.values("round_50_terminates"),
                "selected_score_enables_prefetch": Bin.values(
                    "selected_score_enables_prefetch"
                ),
            },
            description=(
                "[CK-TEACHER-PHASE] Score, tie and round-boundary rule exercised by "
                "a checked teacher history, classified from the resulting real DUT effect."
            ),
        ),
    ),
    (),
    description=(
        "[FG-TEACHER] [FC-TEACHER-PHASE] [CK-TEACHER-PHASE] Teacher phase outcome "
        "and score/round rule observed through real candidate behavior."
    ),
)

STUDENT_FILTER_DEF = CoverGroupDef(
    "FG-STUDENT.CK-STUDENT-FILTER",
    (
        CoverPointDef(
            "filter_action",
            {
                "first_write": Bin.values("first_write"),
                "repeat_update": Bin.values("repeat_update"),
                "bit_zero": Bin.values("bit_zero"),
                "bit_sixtythree": Bin.values("bit_sixtythree"),
                "four_pool_update": Bin.values("four_pool_update"),
                "clear": Bin.values("clear"),
                "clear_reuse": Bin.values("clear_reuse"),
            },
            description=(
                "[CK-STUDENT-FILTER] Filter-table action or boundary exercised by a "
                "real training/delay-feedback history and inferred from checked selection."
            ),
        ),
        CoverPointDef(
            "observable_effect",
            {
                "ranking_changed": Bin.values("ranking_changed"),
                "old_coverage_removed": Bin.values("old_coverage_removed"),
            },
            description=(
                "[CK-STUDENT-FILTER] Observable selection effect used to prove the "
                "filter action changed ranking or removed old coverage after clear."
            ),
        ),
    ),
    (
        CrossDef(
            "action_x_effect",
            ("filter_action", "observable_effect"),
            include=(
                ("first_write", "ranking_changed"),
                ("repeat_update", "ranking_changed"),
                ("bit_zero", "ranking_changed"),
                ("bit_sixtythree", "ranking_changed"),
                ("four_pool_update", "ranking_changed"),
                ("clear", "old_coverage_removed"),
                ("clear_reuse", "old_coverage_removed"),
            ),
            description=(
                "[CK-STUDENT-FILTER] Requires every planned filter boundary to be "
                "observed with a checked ranking or clear effect."
            ),
        ),
    ),
    description=(
        "[FG-STUDENT] [FC-STUDENT-FILTER] [CK-STUDENT-FILTER] Filter action and "
        "externally observable selection effect."
    ),
)

STUDENT_POOL_DEF = CoverGroupDef(
    "FG-STUDENT.CK-STUDENT-POOL",
    (
        CoverPointDef(
            "pool_action",
            {
                "empty_insert": Bin.values("empty_insert"),
                "partial_insert": Bin.values("partial_insert"),
                "duplicate_suppressed": Bin.values("duplicate_suppressed"),
                "full_replace": Bin.values("full_replace"),
                "tie_victim_high_slot": Bin.ignore(
                    Bin.values("tie_victim_high_slot")
                ),
                "teacher_issue_disabled": Bin.values("teacher_issue_disabled"),
            },
            description=(
                "[CK-STUDENT-POOL] Student-pool transition classified from a checked "
                "teacher submission and the next externally observed selection; "
                "exact victim tie is an excluded diagnostic because duplicate pool "
                "offsets are rejected before victim selection."
            ),
        ),
        CoverPointDef(
            "observable_selection",
            {
                "expected_offset": Bin.values("expected_offset"),
                "no_immediate_selection": Bin.values("no_immediate_selection"),
            },
            description=(
                "[CK-STUDENT-POOL] Observed subsequent candidate offset relative to "
                "the independent student-pool model."
            ),
        ),
    ),
    (
        CrossDef(
            "action_x_selection",
            ("pool_action", "observable_selection"),
            include=(
                ("empty_insert", "expected_offset"),
                ("partial_insert", "expected_offset"),
                ("duplicate_suppressed", "no_immediate_selection"),
                ("full_replace", "expected_offset"),
                ("teacher_issue_disabled", "no_immediate_selection"),
            ),
            description=(
                "[CK-STUDENT-POOL] Pairs each planned insert, duplicate, replace or "
                "disabled-issue action with its checked next-stage selection."
            ),
        ),
    ),
    description=(
        "[FG-STUDENT] [FC-STUDENT-POOL] [CK-STUDENT-POOL] Student-pool transition "
        "and real subsequent candidate selection."
    ),
)

REQ_DEDUP_DEF = CoverGroupDef(
    "FG-REQUEST.CK-REQ-DEDUP",
    (
        CoverPointDef(
            "dedup_case",
            {
                "unique_1_to_16": Bin.values("unique_1_to_16"),
                "same_page_drop": Bin.values("same_page_drop"),
                "same_full_key_drop": Bin.values("same_full_key_drop"),
                "capacity_17_drop": Bin.values("capacity_17_drop"),
            },
            description=(
                "[CK-REQ-DEDUP] Request-buffer admission case classified from real "
                "candidate histories and checked against the independent accepted set."
            ),
        ),
        CoverPointDef(
            "delivery_effect",
            {
                "once": Bin.values("once"),
                "none": Bin.values("none"),
            },
            description=(
                "[CK-REQ-DEDUP] Final real output multiplicity for the unique or "
                "dropped candidate identity."
            ),
        ),
    ),
    (
        CrossDef(
            "case_x_delivery",
            ("dedup_case", "delivery_effect"),
            include=(
                ("unique_1_to_16", "once"),
                ("same_page_drop", "none"),
                ("same_full_key_drop", "none"),
                ("capacity_17_drop", "none"),
            ),
            description=(
                "[CK-REQ-DEDUP] Requires unique identities to deliver once and every "
                "planned duplicate/capacity drop to deliver nothing."
            ),
        ),
    ),
    description=(
        "[FG-REQUEST] [FC-REQ-ACCEPT] [CK-REQ-DEDUP] Request dedup/capacity case "
        "and checked real delivery multiplicity."
    ),
)

REQ_TLB_PATH_DEF = CoverGroupDef(
    "FG-REQUEST.CK-REQ-TLB-PATH",
    (
        CoverPointDef(
            "path_case",
            {
                "same_page_direct": Bin.values("same_page_direct"),
                "normal_translate": Bin.values("normal_translate"),
                "gpf_filter": Bin.values("gpf_filter"),
                "pf_filter": Bin.values("pf_filter"),
                "af_filter": Bin.values("af_filter"),
                "pmp_load_filter": Bin.values("pmp_load_filter"),
                "pmp_mmio_filter": Bin.values("pmp_mmio_filter"),
                "pbmt0_keep": Bin.values("pbmt0_keep"),
                "pbmt1_filter": Bin.values("pbmt1_filter"),
                "pbmt2_filter": Bin.values("pbmt2_filter"),
                "pbmt3_keep": Bin.values("pbmt3_keep"),
            },
            description=(
                "[CK-REQ-TLB-PATH] Direct-page, normal TLB and exception/PMP/PBMT "
                "result case classified from a checked real DUT transaction."
            ),
        ),
        CoverPointDef(
            "route_result",
            {
                "direct_no_tlb": Bin.values("direct_no_tlb"),
                "tlb_translated": Bin.values("tlb_translated"),
                "tlb_filtered": Bin.values("tlb_filtered"),
            },
            description=(
                "[CK-REQ-TLB-PATH] Observed route and final result after comparing "
                "io_tlb_req_req_valid, io_req_valid and physical-address payloads."
            ),
        ),
    ),
    (
        CrossDef(
            "path_x_route",
            ("path_case", "route_result"),
            include=(
                ("same_page_direct", "direct_no_tlb"),
                ("normal_translate", "tlb_translated"),
                ("gpf_filter", "tlb_filtered"),
                ("pf_filter", "tlb_filtered"),
                ("af_filter", "tlb_filtered"),
                ("pmp_load_filter", "tlb_filtered"),
                ("pmp_mmio_filter", "tlb_filtered"),
                ("pbmt0_keep", "tlb_translated"),
                ("pbmt1_filter", "tlb_filtered"),
                ("pbmt2_filter", "tlb_filtered"),
                ("pbmt3_keep", "tlb_translated"),
            ),
            description=(
                "[CK-REQ-TLB-PATH] Pairs every planned direct, translated and "
                "filtered path with its independently checked route result."
            ),
        ),
    ),
    description=(
        "[FG-REQUEST] [FC-REQ-TLB-FILTER] [CK-REQ-TLB-PATH] TLB/PMP/PBMT path "
        "case and real output route."
    ),
)

REQ_MISS_REPLAY_DEF = CoverGroupDef(
    "FG-REQUEST.CK-REQ-MISS-REPLAY",
    (
        CoverPointDef(
            "replay_case",
            {
                "first_miss_then_success": Bin.values("first_miss_then_success"),
                "second_miss_drop": Bin.values("second_miss_drop"),
            },
            description=(
                "[CK-REQ-MISS-REPLAY] Miss/replay history driven through the real "
                "TLB response path and classified by the independent replay model."
            ),
        ),
        CoverPointDef(
            "completion_effect",
            {
                "one_physical_output": Bin.values("one_physical_output"),
                "no_output_other_slot_progress": Bin.values(
                    "no_output_other_slot_progress"
                ),
            },
            description=(
                "[CK-REQ-MISS-REPLAY] Final output completion checked after the "
                "first-retry or second-miss history drained."
            ),
        ),
    ),
    (
        CrossDef(
            "replay_x_completion",
            ("replay_case", "completion_effect"),
            include=(
                ("first_miss_then_success", "one_physical_output"),
                ("second_miss_drop", "no_output_other_slot_progress"),
            ),
            description=(
                "[CK-REQ-MISS-REPLAY] Requires the retry-success and retry-drop "
                "histories to end in their distinct checked completion outcomes."
            ),
        ),
    ),
    description=(
        "[FG-REQUEST] [FC-REQ-TLB-FILTER] [CK-REQ-MISS-REPLAY] TLB miss history "
        "and real DUT replay completion."
    ),
)

REQ_OUTPUT_DEF = CoverGroupDef(
    "FG-REQUEST.CK-REQ-OUTPUT",
    (
        CoverPointDef(
            "output_event",
            {
                "identity_delivered": Bin.values("identity_delivered"),
                "ready_zero_no_consume": Bin.values("ready_zero_no_consume"),
            },
            description=(
                "[CK-REQ-OUTPUT] Real io_req_valid/io_req_ready event sampled after "
                "checking identity delivery and ready-zero non-consumption."
            ),
        ),
        CoverPointDef(
            "delivery_effect",
            {
                "one_for_handshake": Bin.values("one_for_handshake"),
                "none_when_stalled": Bin.values("none_when_stalled"),
            },
            description=(
                "[CK-REQ-OUTPUT] Number of identities consumed by the observed event."
            ),
        ),
        CoverPointDef(
            "identity_fields",
            {
                "full_identity_matched": Bin.values("full_identity_matched"),
            },
            description=(
                "[CK-REQ-OUTPUT] tag, set, vaddr, needT and source matched the same "
                "accepted training identity on the delivered handshake."
            ),
        ),
        CoverPointDef(
            "cdp_pf_depth",
            {
                "zero": Bin.values("zero"),
            },
            description=(
                "[CK-REQ-OUTPUT] io_req_bits_cdpPfDepth observed as 00 on a delivered "
                "handshake; not applicable when ready is zero."
            ),
        ),
    ),
    (
        CrossDef(
            "event_x_delivery",
            ("output_event", "delivery_effect"),
            include=(
                ("identity_delivered", "one_for_handshake"),
                ("ready_zero_no_consume", "none_when_stalled"),
            ),
            description=(
                "[CK-REQ-OUTPUT] Pairs a real delivery or ready-zero stall with its "
                "checked consumption count."
            ),
        ),
    ),
    description=(
        "[FG-REQUEST] [FC-REQ-OUTPUT] [CK-REQ-OUTPUT] Output handshake event, "
        "identity fields and checked consumption effect."
    ),
)

OUTPUT_BACKPRESSURE_DEF = CoverGroupDef(
    "FG-REQUEST.CK-OUTPUT-BACKPRESSURE",
    (
        CoverPointDef(
            "backpressure_phase",
            {
                "stalled": Bin.values("stalled"),
                "resumed": Bin.values("resumed"),
            },
            description=(
                "[CK-OUTPUT-BACKPRESSURE] Observed io_req_ready=0 stall or post-stall "
                "recovery phase for a previously valid output."
            ),
        ),
        CoverPointDef(
            "consume_effect",
            {
                "no_consume": Bin.values("no_consume"),
                "single_consume": Bin.values("single_consume"),
            },
            description=(
                "[CK-OUTPUT-BACKPRESSURE] Checked consumption effect: none during "
                "stall and exactly one item on the first resumed handshake."
            ),
        ),
    ),
    (
        CrossDef(
            "phase_x_consume",
            ("backpressure_phase", "consume_effect"),
            include=(
                ("stalled", "no_consume"),
                ("resumed", "single_consume"),
            ),
            description=(
                "[CK-OUTPUT-BACKPRESSURE] Requires stalled and resumed phases to "
                "show their distinct checked consumption behavior."
            ),
        ),
    ),
    description=(
        "[FG-REQUEST] [FC-OUTPUT-STABILITY] [CK-OUTPUT-BACKPRESSURE] Real output "
        "stall/resume phase and checked consumption effect."
    ),
)

TLB_ALIGNMENT_DEF = CoverGroupDef(
    "FG-REQUEST.CK-TLB-ALIGNMENT",
    (
        CoverPointDef(
            "request_count",
            {
                "counted_once": Bin.values("counted_once"),
            },
            description=(
                "[CK-TLB-ALIGNMENT] Each accepted cross-page candidate produced one "
                "attributable io_tlb_req_req_valid transaction in the request ledger."
            ),
        ),
        CoverPointDef(
            "request_vaddr",
            {
                "matched": Bin.values("matched"),
            },
            description=(
                "[CK-TLB-ALIGNMENT] The emitted io_tlb_req_req_bits_vaddr matched "
                "the independent candidate-address calculation."
            ),
        ),
    ),
    (),
    description=(
        "[FG-REQUEST] [FC-TLB-PROTOCOL] [CK-TLB-ALIGNMENT] Real TLB request "
        "count and vaddr attribution sampled before response-dependent checks."
    ),
)

RESET_ACTIVE_DEF = CoverGroupDef(
    "FG-RESET.CK-RESET-ACTIVE",
    (
        CoverPointDef(
            "inflight_state",
            {
                "teacher_scan": Bin.values("teacher_scan"),
                "student_commit": Bin.values("student_commit"),
                "delay_feedback": Bin.values("delay_feedback"),
                "tlb_request": Bin.values("tlb_request"),
                "output_backpressure": Bin.values("output_backpressure"),
            },
            description=(
                "[CK-RESET-ACTIVE] In-flight state present when the asynchronous "
                "reset pulse was applied, established from real prior DUT activity."
            ),
        ),
        CoverPointDef(
            "reset_outcome",
            {
                "visible_cancelled": Bin.values("visible_cancelled"),
                "new_session_expected": Bin.values("new_session_expected"),
            },
            description=(
                "[CK-RESET-ACTIVE] Checked reset cancellation or post-release new "
                "session outcome observed at top-level valid and payload ports."
            ),
        ),
        CoverPointDef(
            "pulse_width",
            {
                "single_cycle": Bin.values("single_cycle"),
                "multi_cycle": Bin.values("multi_cycle"),
            },
            description=(
                "[CK-RESET-ACTIVE] Reset pulse width applied while the classified "
                "in-flight state was present."
            ),
        ),
    ),
    (
        CrossDef(
            "state_x_cancel",
            ("inflight_state", "reset_outcome"),
            include=(
                ("teacher_scan", "visible_cancelled"),
                ("student_commit", "visible_cancelled"),
                ("delay_feedback", "visible_cancelled"),
                ("tlb_request", "visible_cancelled"),
                ("output_backpressure", "visible_cancelled"),
            ),
            description=(
                "[CK-RESET-ACTIVE] Requires visible cancellation to be observed from "
                "each of the five required in-flight states."
            ),
        ),
    ),
    description=(
        "[FG-RESET] [FC-RESET-CONTROL] [CK-RESET-ACTIVE] In-flight state, pulse "
        "width and checked cancellation/new-session result."
    ),
)

RESET_RECOVERY_DEF = CoverGroupDef(
    "FG-RESET.CK-RESET-RECOVERY",
    (
        CoverPointDef(
            "release_phase",
            {
                "clock_low": Bin.values("clock_low"),
                "clock_high": Bin.values("clock_high"),
            },
            description=(
                "[CK-RESET-RECOVERY] Clock phase at which reset was released before "
                "the required 256-cycle clean recovery window."
            ),
        ),
        CoverPointDef(
            "recovery_result",
            {
                "clean_expected_output": Bin.values("clean_expected_output"),
            },
            description=(
                "[CK-RESET-RECOVERY] Same independent training history produced the "
                "expected output with no old-session residue after clean recovery."
            ),
        ),
        CoverPointDef(
            "scan_condition",
            {
                "hold_zero_256_cycles": Bin.values("hold_zero_256_cycles"),
            },
            description=(
                "[CK-RESET-RECOVERY] ram_hold remained zero for at least 256 rising "
                "edges before the recovery history started."
            ),
        ),
    ),
    (
        CrossDef(
            "phase_x_recovery",
            ("release_phase", "recovery_result"),
            include=(
                ("clock_low", "clean_expected_output"),
                ("clock_high", "clean_expected_output"),
            ),
            description=(
                "[CK-RESET-RECOVERY] Requires clean checked recovery for both reset "
                "release phases."
            ),
        ),
    ),
    description=(
        "[FG-RESET] [FC-RESET-CONTROL] [CK-RESET-RECOVERY] Reset release phase and "
        "checked clean post-scan new-session result."
    ),
)

RESET_SCAN_DEF = CoverGroupDef(
    "FG-RESET.CK-RESET-SRAM-SCAN",
    (
        CoverPointDef(
            "scan_case",
            {
                "wait_256_clean": Bin.values("wait_256_clean"),
                "wait_257_clean": Bin.values("wait_257_clean"),
            },
            description=(
                "[CK-RESET-SRAM-SCAN] Planned post-reset wait boundary before a "
                "teacher-visible recent-table lookup was started."
            ),
        ),
        CoverPointDef(
            "scan_result",
            {
                "clean_expected": Bin.values("clean_expected"),
            },
            description=(
                "[CK-RESET-SRAM-SCAN] Real candidate/learning result matched the "
                "independent post-scan model for the selected wait boundary."
            ),
        ),
    ),
    (
        CrossDef(
            "case_x_result",
            ("scan_case", "scan_result"),
            include=(
                ("wait_256_clean", "clean_expected"),
                ("wait_257_clean", "clean_expected"),
            ),
            description=(
                "[CK-RESET-SRAM-SCAN] Requires clean checked behavior at both planned "
                "post-scan wait boundaries."
            ),
        ),
    ),
    description=(
        "[FG-RESET] [FC-RESET-SCAN] [CK-RESET-SRAM-SCAN] Post-reset scan wait "
        "boundary and checked real DUT lookup consequence."
    ),
)

SRAM_HOLD_DEF = CoverGroupDef(
    "FG-MEM.CK-SRAM-HOLD",
    (
        CoverPointDef(
            "sram_target",
            {
                "recent_request_table": Bin.values("recent_request_table"),
                "student_filter_0": Bin.values("student_filter_0"),
                "student_filter_1": Bin.values("student_filter_1"),
                "student_filter_2": Bin.values("student_filter_2"),
                "student_filter_3": Bin.values("student_filter_3"),
            },
            description=(
                "[CK-SRAM-HOLD] One of the five exported SRAM wrapper instances "
                "exercised by a real business or external access sequence."
            ),
        ),
        CoverPointDef(
            "hold_case",
            {
                "business_write_visible": Bin.values("business_write_visible"),
                "external_write_visible": Bin.values("external_write_visible"),
                "business_write_blocked": Bin.values("business_write_blocked"),
                "external_write_blocked": Bin.values("external_write_blocked"),
                "read_continues": Bin.values("read_continues"),
            },
            description=(
                "[CK-SRAM-HOLD] Checked wrapper consequence under ram_hold=0/1 for "
                "business or external write and continued read behavior."
            ),
        ),
        CoverPointDef(
            "access_source",
            {
                "business": Bin.values("business"),
                "external_mbist": Bin.values("external_mbist"),
            },
            description=(
                "[CK-SRAM-HOLD] Access path that produced the classified hold case."
            ),
        ),
    ),
    (
        CrossDef(
            "target_x_hold_case",
            ("sram_target", "hold_case"),
            include=(
                ("recent_request_table", "business_write_visible"),
                ("recent_request_table", "external_write_visible"),
                ("recent_request_table", "business_write_blocked"),
                ("recent_request_table", "external_write_blocked"),
                ("recent_request_table", "read_continues"),
                ("student_filter_0", "business_write_visible"),
                ("student_filter_0", "external_write_visible"),
                ("student_filter_0", "business_write_blocked"),
                ("student_filter_0", "external_write_blocked"),
                ("student_filter_0", "read_continues"),
                ("student_filter_1", "business_write_visible"),
                ("student_filter_1", "external_write_visible"),
                ("student_filter_1", "business_write_blocked"),
                ("student_filter_1", "external_write_blocked"),
                ("student_filter_1", "read_continues"),
                ("student_filter_2", "business_write_visible"),
                ("student_filter_2", "external_write_visible"),
                ("student_filter_2", "business_write_blocked"),
                ("student_filter_2", "external_write_blocked"),
                ("student_filter_2", "read_continues"),
                ("student_filter_3", "business_write_visible"),
                ("student_filter_3", "external_write_visible"),
                ("student_filter_3", "business_write_blocked"),
                ("student_filter_3", "external_write_blocked"),
                ("student_filter_3", "read_continues"),
            ),
            description=(
                "[CK-SRAM-HOLD] Requires every SRAM instance to be checked across "
                "business/external write visibility, blocked writes and continued reads."
            ),
        ),
    ),
    description=(
        "[FG-MEM] [FC-SRAM-WRAPPER] [CK-SRAM-HOLD] SRAM instance, access source "
        "and checked hold=0/1 wrapper consequence."
    ),
)

MBIST_ACCESS_DEF = CoverGroupDef(
    "FG-MEM.CK-MBIST-ACCESS",
    (
        CoverPointDef(
            "sram_target",
            {
                "recent_request_table": Bin.values("recent_request_table"),
                "student_filter_0": Bin.values("student_filter_0"),
                "student_filter_1": Bin.values("student_filter_1"),
                "student_filter_2": Bin.values("student_filter_2"),
                "student_filter_3": Bin.values("student_filter_3"),
            },
            description=(
                "[CK-MBIST-ACCESS] One of the five exported SRAM wrapper instances "
                "driven through the checked external-control characterization."
            ),
        ),
        CoverPointDef(
            "ack",
            {
                "internal": Bin.values("internal"),
                "external": Bin.values("external"),
            },
            description=(
                "[CK-MBIST-ACCESS] External-access ack value applied for the checked "
                "control characterization."
            ),
        ),
        CoverPointDef(
            "access_mode",
            {
                "read": Bin.values("read"),
                "write": Bin.values("write"),
                "read_write": Bin.values("read_write"),
                "idle": Bin.values("idle"),
            },
            description=(
                "[CK-MBIST-ACCESS] External re/we combination driven on the selected "
                "wrapper port."
            ),
        ),
        CoverPointDef(
            "address_relation",
            {
                "same": Bin.values("same"),
                "different": Bin.values("different"),
            },
            description=(
                "[CK-MBIST-ACCESS] Whether external addr and addr_rd were equal or "
                "distinct during the checked characterization."
            ),
        ),
        CoverPointDef(
            "mask_select",
            {
                "selected_none": Bin.values("selected_none"),
                "selected_sparse": Bin.values("selected_sparse"),
                "selected_all": Bin.values("selected_all"),
            },
            description=(
                "[CK-MBIST-ACCESS] selectedOH/wmask combination: no external mask "
                "selection, sparse selected lanes, or all lanes selected."
            ),
        ),
        CoverPointDef(
            "hold",
            {
                "released": Bin.values("released"),
                "held": Bin.values("held"),
            },
            description=(
                "[CK-MBIST-ACCESS] ram_hold value during the external-control "
                "characterization."
            ),
        ),
    ),
    (
        CrossDef(
            "target_x_ack",
            ("sram_target", "ack"),
            include=(
                ("recent_request_table", "internal"),
                ("recent_request_table", "external"),
                ("student_filter_0", "internal"),
                ("student_filter_0", "external"),
                ("student_filter_1", "internal"),
                ("student_filter_1", "external"),
                ("student_filter_2", "internal"),
                ("student_filter_2", "external"),
                ("student_filter_3", "internal"),
                ("student_filter_3", "external"),
            ),
            description=(
                "[CK-MBIST-ACCESS] Requires internal and external ack characterization "
                "on every SRAM wrapper instance."
            ),
        ),
        CrossDef(
            "ack_x_mode",
            ("ack", "access_mode"),
            include=(
                ("internal", "read"),
                ("internal", "write"),
                ("internal", "read_write"),
                ("internal", "idle"),
                ("external", "read"),
                ("external", "write"),
                ("external", "read_write"),
                ("external", "idle"),
            ),
            description=(
                "[CK-MBIST-ACCESS] Pairs internal and external access selection with "
                "all four re/we control combinations."
            ),
        ),
        CrossDef(
            "ack_x_hold",
            ("ack", "hold"),
            include=(
                ("internal", "released"),
                ("internal", "held"),
                ("external", "released"),
                ("external", "held"),
            ),
            description=(
                "[CK-MBIST-ACCESS] Pairs internal/external access selection with "
                "released and held ram_hold control."
            ),
        ),
    ),
    description=(
        "[FG-MEM] [FC-MBIST-CONTRACT] [CK-MBIST-ACCESS] Five-wrapper MBIST "
        "control characterization sampled from real top-level rdata/business effects."
    ),
)


TRAIN_HANDSHAKE_COVERAGE = TRAIN_HANDSHAKE_DEF.instantiate(
    "v_best_offset_prefetch.fg_train.ck_train_handshake"
)
TRAIN_CONCURRENT_COVERAGE = TRAIN_CONCURRENT_DEF.instantiate(
    "v_best_offset_prefetch.fg_train.ck_train_concurrent"
)
ISSUE_ADDRESS_COVERAGE = ISSUE_ADDRESS_DEF.instantiate(
    "v_best_offset_prefetch.fg_issue.ck_issue_address"
)
ISSUE_GATES_COVERAGE = ISSUE_GATES_DEF.instantiate(
    "v_best_offset_prefetch.fg_issue.ck_issue_gates"
)
FDBK_DEPTH_COVERAGE = FDBK_DEPTH_DEF.instantiate(
    "v_best_offset_prefetch.fg_issue.ck_fdbk_depth"
)
DELAY_LATENCY_COVERAGE = DELAY_LATENCY_DEF.instantiate(
    "v_best_offset_prefetch.fg_teacher.ck_delay_latency"
)
DELAY_BACKPRESSURE_COVERAGE = DELAY_BACKPRESSURE_DEF.instantiate(
    "v_best_offset_prefetch.fg_teacher.ck_delay_backpressure"
)
RECENT_MATCH_COVERAGE = RECENT_MATCH_DEF.instantiate(
    "v_best_offset_prefetch.fg_teacher.ck_recent_match"
)
TEACHER_PHASE_COVERAGE = TEACHER_PHASE_DEF.instantiate(
    "v_best_offset_prefetch.fg_teacher.ck_teacher_phase"
)
STUDENT_FILTER_COVERAGE = STUDENT_FILTER_DEF.instantiate(
    "v_best_offset_prefetch.fg_student.ck_student_filter"
)
STUDENT_POOL_COVERAGE = STUDENT_POOL_DEF.instantiate(
    "v_best_offset_prefetch.fg_student.ck_student_pool"
)
REQ_DEDUP_COVERAGE = REQ_DEDUP_DEF.instantiate(
    "v_best_offset_prefetch.fg_request.ck_req_dedup"
)
REQ_TLB_PATH_COVERAGE = REQ_TLB_PATH_DEF.instantiate(
    "v_best_offset_prefetch.fg_request.ck_req_tlb_path"
)
REQ_MISS_REPLAY_COVERAGE = REQ_MISS_REPLAY_DEF.instantiate(
    "v_best_offset_prefetch.fg_request.ck_req_miss_replay"
)
REQ_OUTPUT_COVERAGE = REQ_OUTPUT_DEF.instantiate(
    "v_best_offset_prefetch.fg_request.ck_req_output"
)
OUTPUT_BACKPRESSURE_COVERAGE = OUTPUT_BACKPRESSURE_DEF.instantiate(
    "v_best_offset_prefetch.fg_request.ck_output_backpressure"
)
TLB_ALIGNMENT_COVERAGE = TLB_ALIGNMENT_DEF.instantiate(
    "v_best_offset_prefetch.fg_request.ck_tlb_alignment"
)
RESET_ACTIVE_COVERAGE = RESET_ACTIVE_DEF.instantiate(
    "v_best_offset_prefetch.fg_reset.ck_reset_active"
)
RESET_RECOVERY_COVERAGE = RESET_RECOVERY_DEF.instantiate(
    "v_best_offset_prefetch.fg_reset.ck_reset_recovery"
)
RESET_SCAN_COVERAGE = RESET_SCAN_DEF.instantiate(
    "v_best_offset_prefetch.fg_reset.ck_reset_sram_scan"
)
SRAM_HOLD_COVERAGE = SRAM_HOLD_DEF.instantiate(
    "v_best_offset_prefetch.fg_mem.ck_sram_hold"
)
MBIST_ACCESS_COVERAGE = MBIST_ACCESS_DEF.instantiate(
    "v_best_offset_prefetch.fg_mem.ck_mbist_access"
)


FORMAL_GROUPS: dict[str, Any] = {
    "CK-TRAIN-HANDSHAKE": TRAIN_HANDSHAKE_COVERAGE,
    "CK-TRAIN-CONCURRENT": TRAIN_CONCURRENT_COVERAGE,
    "CK-ISSUE-ADDRESS": ISSUE_ADDRESS_COVERAGE,
    "CK-ISSUE-GATES": ISSUE_GATES_COVERAGE,
    "CK-FDBK-DEPTH": FDBK_DEPTH_COVERAGE,
    "CK-DELAY-LATENCY": DELAY_LATENCY_COVERAGE,
    "CK-DELAY-BACKPRESSURE": DELAY_BACKPRESSURE_COVERAGE,
    "CK-RECENT-MATCH": RECENT_MATCH_COVERAGE,
    "CK-TEACHER-PHASE": TEACHER_PHASE_COVERAGE,
    "CK-STUDENT-FILTER": STUDENT_FILTER_COVERAGE,
    "CK-STUDENT-POOL": STUDENT_POOL_COVERAGE,
    "CK-REQ-DEDUP": REQ_DEDUP_COVERAGE,
    "CK-REQ-TLB-PATH": REQ_TLB_PATH_COVERAGE,
    "CK-REQ-MISS-REPLAY": REQ_MISS_REPLAY_COVERAGE,
    "CK-REQ-OUTPUT": REQ_OUTPUT_COVERAGE,
    "CK-OUTPUT-BACKPRESSURE": OUTPUT_BACKPRESSURE_COVERAGE,
    "CK-TLB-ALIGNMENT": TLB_ALIGNMENT_COVERAGE,
    "CK-RESET-ACTIVE": RESET_ACTIVE_COVERAGE,
    "CK-RESET-RECOVERY": RESET_RECOVERY_COVERAGE,
    "CK-RESET-SRAM-SCAN": RESET_SCAN_COVERAGE,
    "CK-SRAM-HOLD": SRAM_HOLD_COVERAGE,
    "CK-MBIST-ACCESS": MBIST_ACCESS_COVERAGE,
}

POINT_NAMES: dict[str, tuple[str, ...]] = {
    "CK-TRAIN-HANDSHAKE": ("handshake", "effect"),
    "CK-TRAIN-CONCURRENT": ("enable_mode", "consequence"),
    "CK-ISSUE-ADDRESS": ("page_path", "offset_sign"),
    "CK-ISSUE-GATES": ("gate_decision", "effect", "gate_cause"),
    "CK-FDBK-DEPTH": ("fdbk_degree", "gate_result", "cdp_pf_depth"),
    "CK-DELAY-LATENCY": ("delay_value", "fifo_effect"),
    "CK-DELAY-BACKPRESSURE": ("block_pattern", "fifo_outcome"),
    "CK-RECENT-MATCH": ("lookup_case", "lookup_result"),
    "CK-TEACHER-PHASE": ("phase_outcome", "comparison_rule"),
    "CK-STUDENT-FILTER": ("filter_action", "observable_effect"),
    "CK-STUDENT-POOL": ("pool_action", "observable_selection"),
    "CK-REQ-DEDUP": ("dedup_case", "delivery_effect"),
    "CK-REQ-TLB-PATH": ("path_case", "route_result"),
    "CK-REQ-MISS-REPLAY": ("replay_case", "completion_effect"),
    "CK-REQ-OUTPUT": (
        "output_event",
        "delivery_effect",
        "identity_fields",
        "cdp_pf_depth",
    ),
    "CK-OUTPUT-BACKPRESSURE": ("backpressure_phase", "consume_effect"),
    "CK-TLB-ALIGNMENT": ("request_count", "request_vaddr"),
    "CK-RESET-ACTIVE": ("inflight_state", "reset_outcome", "pulse_width"),
    "CK-RESET-RECOVERY": ("release_phase", "recovery_result", "scan_condition"),
    "CK-RESET-SRAM-SCAN": ("scan_case", "scan_result"),
    "CK-SRAM-HOLD": ("sram_target", "hold_case", "access_source"),
    "CK-MBIST-ACCESS": (
        "sram_target",
        "ack",
        "access_mode",
        "address_relation",
        "mask_select",
        "hold",
    ),
}


def sample_checkpoint(
    checkpoint: str,
    values: Mapping[str, Any],
    *,
    metadata: Mapping[str, Any] | None = None,
) -> Any:
    """Sample one formal checkpoint from a real, already checked DUT snapshot.

    ``values`` supplies only the points relevant to the observed event. Every
    other point receives the unmatched sentinel so the group remains
    countable without inventing an applicable bin. Callers must pass a point
    value only after the corresponding real DUT field or consequence has been
    observed and compared with its independent expectation.
    """

    try:
        names = POINT_NAMES[checkpoint]
    except KeyError as exc:
        raise KeyError(f"unknown coverage checkpoint: {checkpoint}") from exc

    unknown = set(values) - set(names)
    if unknown:
        raise ValueError(
            f"{checkpoint} has unknown coverage points: {sorted(unknown)}"
        )

    payload = {name: values.get(name, NOT_APPLICABLE) for name in names}
    match checkpoint:
        case "CK-TRAIN-HANDSHAKE":
            return TRAIN_HANDSHAKE_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-TRAIN-CONCURRENT":
            return TRAIN_CONCURRENT_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-ISSUE-ADDRESS":
            return ISSUE_ADDRESS_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-ISSUE-GATES":
            return ISSUE_GATES_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-FDBK-DEPTH":
            return FDBK_DEPTH_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-DELAY-LATENCY":
            return DELAY_LATENCY_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-DELAY-BACKPRESSURE":
            return DELAY_BACKPRESSURE_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-RECENT-MATCH":
            return RECENT_MATCH_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-TEACHER-PHASE":
            return TEACHER_PHASE_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-STUDENT-FILTER":
            return STUDENT_FILTER_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-STUDENT-POOL":
            return STUDENT_POOL_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-REQ-DEDUP":
            return REQ_DEDUP_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-REQ-TLB-PATH":
            return REQ_TLB_PATH_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-REQ-MISS-REPLAY":
            return REQ_MISS_REPLAY_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-REQ-OUTPUT":
            return REQ_OUTPUT_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-OUTPUT-BACKPRESSURE":
            return OUTPUT_BACKPRESSURE_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-TLB-ALIGNMENT":
            return TLB_ALIGNMENT_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-RESET-ACTIVE":
            return RESET_ACTIVE_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-RESET-RECOVERY":
            return RESET_RECOVERY_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-RESET-SRAM-SCAN":
            return RESET_SCAN_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-SRAM-HOLD":
            return SRAM_HOLD_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case "CK-MBIST-ACCESS":
            return MBIST_ACCESS_COVERAGE.sample(
                payload, metadata=metadata, details=False
            )
        case _:
            raise AssertionError(f"missing formal sampler for {checkpoint}")


COVERAGE_GROUPS = tuple(FORMAL_GROUPS.values())

__all__ = [
    "COVERAGE_GROUPS",
    "FORMAL_GROUPS",
    "NOT_APPLICABLE",
    "POINT_NAMES",
    "sample_checkpoint",
]
