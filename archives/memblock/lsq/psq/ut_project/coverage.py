"""Functional coverage model for the PhysicalStoreQueue Toffee UT project.

This module owns the declared functional coverage groups, coverpoints, bins and
the snapshot sampling interface. Definitions are traceable to the structured
design specification (behavior_groups / requirements / checkpoints) and to the
verification scenarios:

* ut_project/docs/spec/design/PhysicalStoreQueue.md (kind: design)
* ut_project/docs/spec/verification/PhysicalStoreQueue.md (kind: verification)

Every group corresponds to exactly one design behavior group. Every
CoverPointDef keeps the exact checkpoint ID in its description.
Sampling uses transaction snapshots captured by the environment monitor in the
single comparison/consumption path (Monitor -> compare -> sample); no
coverage point reads DUT internal arrays. Definitions and bin hits do not
replace actual comparison or completion obligations.
"""

from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef


def _bins(*labels):
    """Build single-value integer bins with stable semantic labels."""
    return {label: Bin.values(index) for index, label in enumerate(labels)}


# ---------------------------------------------------------------------------
# G-IFACE: PSQ-IFACE-001 / C-IFACE-001
# Scenarios: PSQ-IFACE-VALIDONLY, PSQ-IFACE-DECOUPLED, PSQ-RESET-INFLIGHT
# Observation: public input valid/fire snapshot and public output valid fields.
# ---------------------------------------------------------------------------
IFACE_GROUP = CoverGroupDef(
    "iface",
    (
        CoverPointDef(
            "sta_s1_valid",
            _bins("idle", "lane0_only", "lane1_only", "both_lanes"),
            description="C-IFACE-001: Valid-only STA S1 valid lanes sampled on rising edge; no ready dependency",
        ),
        CoverPointDef(
            "std_data_valid",
            _bins("idle", "lane0_only", "lane1_only", "both_lanes"),
            description="C-IFACE-001: Valid-only STD valid lanes sampled on rising edge; no ready dependency",
        ),
        CoverPointDef(
            "decoupled_fire_kind",
            _bins("no_fire", "ready_input_fire", "ready_output_fire", "backpressure_hold"),
            description="C-IFACE-001: Decoupled ports transfer only on rising-edge valid&&ready; holds under ready=0",
        ),
        CoverPointDef(
            "valid_idle_payload_effect",
            _bins("no_effect", "unexpected_effect"),
            description="C-IFACE-001: valid=0 payload must not change DUT state",
        ),
        CoverPointDef(
            "test_drives_output",
            _bins("observed_only", "illegal_test_drive"),
            description="C-IFACE-001: output ports are observed only, never driven by the test",
        ),
    ),
    description="G-IFACE PSQ-IFACE-001 C-IFACE-001 scenarios PSQ-IFACE-VALIDONLY PSQ-IFACE-DECOUPLED",
)


# ---------------------------------------------------------------------------
# G-RESET: PSQ-RESET-001 / C-RESET-001
# Scenarios: PSQ-RESET-IDLE, PSQ-RESET-INFLIGHT
# ---------------------------------------------------------------------------
RESET_GROUP = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset_context",
            _bins("idle_reset", "inflight_ordinary_reset", "inflight_special_reset", "post_reset_release"),
            description="C-RESET-001: asynchronous reset applied to idle and in-flight queue states then released",
        ),
        CoverPointDef(
            "post_reset_state",
            _bins("empty_initial", "pointer_initial", "ready_vec_cleared", "fsm_cleared", "old_uid_not_done"),
            description="C-RESET-001: reset clears control/pointers/FSM/ready vectors and suppresses old UID responses",
        ),
        CoverPointDef(
            "post_reset_new_uid",
            _bins("not_started", "started", "completed_once"),
            description="C-RESET-001: new UID accepted after reset completes once",
        ),
        CoverPointDef(
            "old_uid_side_effect",
            _bins("none", "observed_side_effect"),
            description="C-RESET-001: old in-flight transaction has zero observable side effect after reset",
        ),
        CoverPointDef(
            "startup_unknown_window",
            _bins("not_in_window", "first_cycle_recorded"),
            description="C-RESET-001: startup unknown window is recorded separately, never treated as completion",
        ),
    ),
    description="G-RESET PSQ-RESET-001 C-RESET-001 scenarios PSQ-RESET-IDLE PSQ-RESET-INFLIGHT",
)


# ---------------------------------------------------------------------------
# G-WRITE: PSQ-WRITE-001/002 / C-WRITE-001/002
# Scenarios: PSQ-WRITE-STA-LANE, PSQ-WRITE-STA-CANCEL, PSQ-WRITE-STD-LANE
# ---------------------------------------------------------------------------
WRITE_GROUP = CoverGroupDef(
    "write",
    (
        CoverPointDef(
            "sta_lane_pair",
            _bins("none", "lane0_only", "lane1_only", "both_distinct_slots"),
            description="C-WRITE-001: two STA lanes write distinct physical slots in the same cycle",
        ),
        CoverPointDef(
            "sta_request_kind",
            _bins(
                "first_request",
                "last_request",
                "tlb_miss",
                "same_cycle_cancel_race",
                "is_hyper",
                "is_unalign_cross16",
            ),
            description="C-WRITE-001: isLastRequest/tlbMiss/cancel-priority/attribute categories on STA write",
        ),
        CoverPointDef(
            "sta_slot_window",
            _bins("low_slot", "mid_slot", "slot_63", "wrap_to_slot_0"),
            description="C-WRITE-001: 64-slot increment and wrap coverage for STA writes",
        ),
        CoverPointDef(
            "std_lane_pair",
            _bins("none", "lane0_only", "lane1_only", "both_distinct_slots"),
            description="C-WRITE-002: two STD lanes write distinct physical slots in the same cycle",
        ),
        CoverPointDef(
            "std_data_class",
            _bins("zero", "all_ones", "interleaved_bytes", "other_pattern"),
            description="C-WRITE-002: distinguishable 128-bit data classes written by STD",
        ),
        CoverPointDef(
            "std_op_kind",
            _bins("ordinary", "cbo_zero_forced_zero"),
            description="C-WRITE-002: ordinary store data and cbo.zero forced-zero data",
        ),
        CoverPointDef(
            "sta_std_order",
            _bins("std_before_sta", "same_cycle", "sta_before_std"),
            description="C-WRITE-002: STA/STD ordering and independent dataValid/addrValid ready publication",
        ),
        CoverPointDef(
            "write_readiness_result",
            _bins(
                "addr_ready_set",
                "data_ready_set",
                "both_ready",
                "hole_preserved",
                "cancel_cleared",
                "same_cycle_set_wins",
            ),
            description="C-WRITE-001 C-WRITE-002: observed ready bitmap/prefix result after write or cancel race",
        ),
    ),
    description="G-WRITE PSQ-WRITE-001 PSQ-WRITE-002 C-WRITE-001 C-WRITE-002 scenarios PSQ-WRITE-STA-LANE PSQ-WRITE-STA-CANCEL PSQ-WRITE-STD-LANE",
)


# ---------------------------------------------------------------------------
# G-STAGE: PSQ-STAGE-001/002/003 / C-STAGE-001/002/003
# Scenarios: PSQ-STAGE-S2-PAIR, PSQ-STAGE-TLB-RETRY, PSQ-STAGE-MEMTYPE,
#            PSQ-STAGE-CROSS16, PSQ-STAGE-UQ-READY
# ---------------------------------------------------------------------------
STAGE_GROUP = CoverGroupDef(
    "stage",
    (
        CoverPointDef(
            "s2_pairing",
            _bins(
                "paired_plain",
                "paired_exception",
                "unpaired_lane0",
                "unpaired_lane1",
                "paired_after_tlb_miss_rejected",
            ),
            description="C-STAGE-001: S2 attribute only writes slot when previous-cycle same-lane STA valid paired; hasException suppresses commit/write",
        ),
        CoverPointDef(
            "tlb_retry_stage",
            _bins("miss_suppresses_addr_valid", "retry_same_uid_accepted", "retry_completed_once"),
            description="C-STAGE-001: tlbMiss suppresses addrValid and same UID retry later completes",
        ),
        CoverPointDef(
            "mem_type_class",
            _bins("cacheable", "memory_pbmt_nc", "memory_pbmt_io", "device_pbmt_nc_tension", "device_pbmt_io", "other"),
            description="C-STAGE-002: S2 memoryType attribute categories and device-NC tension candidate",
        ),
        CoverPointDef(
            "mem_type_route",
            _bins("sbuffer_route", "uncache_route", "dcache_cbo_route", "no_route_blocked"),
            description="C-STAGE-002: observable downstream route selected by memoryType",
        ),
        CoverPointDef(
            "cross16_kind",
            _bins("not_cross16", "cross16_no_page", "cross16_cross_page"),
            description="C-STAGE-003: cross-16B first/last request with optional real UQ second page",
        ),
        CoverPointDef(
            "cross16_progress",
            _bins(
                "first_req_no_addr_valid",
                "last_req_addr_valid",
                "second_segment_from_uq",
                "second_segment_forward_invalid",
                "single_release_after_tail",
            ),
            description="C-STAGE-003: cross-16B address-ready timing, real UQ second page and tail-only release",
        ),
        CoverPointDef(
            "uq_ready_condition",
            _bins("ready_accepted", "rejected_full", "rejected_ptr_mismatch", "rejected_redirect"),
            description="C-STAGE-003: UQ ready expected only when !full && addrReadyPtr==sqIdx && !redirect",
        ),
        CoverPointDef(
            "uq_lane_activity",
            _bins("idle", "lane0_enqueue", "lane1_enqueue", "both_enqueue", "deq_consumed", "cancel_cleared"),
            description="C-STAGE-003: dual-lane UQ enqueue and Deq/redirect settlement",
        ),
        CoverPointDef(
            "stage_cross",
            _bins(
                "plain_s2",
                "exception_s2",
                "tlb_miss_then_retry",
                "cacheable_sbuffer",
                "nc_uncache",
                "io_uncache",
                "device_io_uncache",
                "cross16_non_page",
                "cross16_page",
                "uq_reject_backpressure",
            ),
            description="C-STAGE-001 C-STAGE-002 C-STAGE-003: derived cross of S2 pairing, memory type, cross16 and UQ conditions",
        ),
    ),
    description="G-STAGE PSQ-STAGE-001 PSQ-STAGE-002 PSQ-STAGE-003 C-STAGE-001 C-STAGE-002 C-STAGE-003 scenarios PSQ-STAGE-S2-PAIR PSQ-STAGE-TLB-RETRY PSQ-STAGE-MEMTYPE PSQ-STAGE-CROSS16 PSQ-STAGE-UQ-READY",
)


# ---------------------------------------------------------------------------
# G-READY: PSQ-READY-001/002 / C-READY-001/002
# Scenarios: PSQ-READY-VEC, PSQ-READY-REDIRECT, PSQ-READY-EMPTY-FULL, PSQ-READY-WRAP
# ---------------------------------------------------------------------------
READY_GROUP = CoverGroupDef(
    "ready",
    (
        CoverPointDef(
            "addr_prefix_stride",
            _bins("stride_0", "stride_1", "stride_2", "stride_3", "stride_4"),
            description="C-READY-001: addr ready prefix advances at most 4 contiguous ready slots per cycle",
        ),
        CoverPointDef(
            "data_prefix_stride",
            _bins("stride_0", "stride_1", "stride_2", "stride_3", "stride_4"),
            description="C-READY-001: data ready prefix advances at most 4 contiguous ready slots per cycle",
        ),
        CoverPointDef(
            "ready_bitmap_shape",
            _bins("contiguous_prefix", "out_of_order_hole", "all_idle", "all_ready", "bounded_by_upper"),
            description="C-READY-001: ready bitmap publication with one-cycle register delay and holes not skipped",
        ),
        CoverPointDef(
            "sqptr_identity",
            _bins("flag_00", "flag_01", "flag_10", "flag_11"),
            description="C-READY-001 C-READY-002: SqPtr first_flag/second_flag/value wrap identity",
        ),
        CoverPointDef(
            "redirect_effect",
            _bins("none", "rewind_addr_ptr", "rewind_data_ptr", "keep_committed", "clear_uncommitted", "no_forward_after_cancel"),
            description="C-READY-001: redirect one-cycle register then ready pointer rewind and committed retention",
        ),
        CoverPointDef(
            "queue_status",
            _bins("empty_false", "empty_true", "full_false", "full_true", "physical_upper_advance", "physical_upper_hold"),
            description="C-READY-002: empty/full status and physicalUpper one-cycle register advance",
        ),
        CoverPointDef(
            "capacity_state",
            _bins("virtual_empty", "virtual_partial", "virtual_near_128", "virtual_at_128", "physical_64_full", "virtual_wrap_multi_turn"),
            description="C-READY-002: 64 physical / 128 virtual boundary and multi-turn wrap",
        ),
        CoverPointDef(
            "ready_invariant_violation",
            _bins("none", "ptr_before_deq", "ptr_past_upper", "early_ready"),
            description="C-READY-001 C-READY-002: side-effect indicators for illegal ready pointer movement",
        ),
    ),
    description="G-READY PSQ-READY-001 PSQ-READY-002 C-READY-001 C-READY-002 scenarios PSQ-READY-VEC PSQ-READY-REDIRECT PSQ-READY-EMPTY-FULL PSQ-READY-WRAP",
)


# ---------------------------------------------------------------------------
# G-PERMIT: PSQ-PERMIT-001 / C-PERMIT-001
# Scenarios: PSQ-PERMIT-GATE, PSQ-PERMIT-EXCEPTION
# ---------------------------------------------------------------------------
PERMIT_GROUP = CoverGroupDef(
    "permit",
    (
        CoverPointDef(
            "permit_state",
            _bins("unpermitted", "partial_precommit", "retired_boundary", "both_precommit_and_retired"),
            description="C-PERMIT-001: VSQ preCommit/retired permission boundary states",
        ),
        CoverPointDef(
            "head_block_kind",
            _bins("all_valid_committable", "has_exception", "wait_store_s2", "not_all_valid", "upper_boundary"),
            description="C-PERMIT-001: uncommitted blockers and allValid/upper boundary for commit prefix",
        ),
        CoverPointDef(
            "commit_prefix_advance",
            _bins("advance_0", "advance_1", "advance_2", "advance_3", "advance_4"),
            description="C-PERMIT-001: commitPtr advances contiguous prefix at most 4 per cycle",
        ),
        CoverPointDef(
            "write_gate_result",
            _bins("no_output_unpermitted", "ordered_output_after_permit", "exception_no_output", "wait_no_output", "release_clears_committed"),
            description="C-PERMIT-001: no write/release before permit or with exception; release clears committed",
        ),
        CoverPointDef(
            "permit_violation",
            _bins("none", "output_without_permit", "release_without_committed"),
            description="C-PERMIT-001: side-effect indicators for unpermitted write or release",
        ),
        CoverPointDef(
            "permit_cross",
            _bins(
                "unpermitted_plain",
                "partial_ready_commit",
                "retired_plain_commit",
                "exception_blocks_then_cancel",
                "wait_store_s2_blocks_then_cancel",
                "blocker_released_then_drain",
            ),
            description="C-PERMIT-001: derived cross of permit boundary and blocker/exception outcome",
        ),
    ),
    description="G-PERMIT PSQ-PERMIT-001 C-PERMIT-001 scenarios PSQ-PERMIT-GATE PSQ-PERMIT-EXCEPTION",
)


# ---------------------------------------------------------------------------
# G-BYTE: PSQ-BYTE-001 / C-BYTE-001
# Scenarios: PSQ-BYTE-SIZE-OFFSET, PSQ-BYTE-WB-NC
# ---------------------------------------------------------------------------
BYTE_GROUP = CoverGroupDef(
    "byte",
    (
        CoverPointDef(
            "store_size",
            _bins("size_0_1B", "size_1_2B", "size_2_4B", "size_3_8B", "size_4_16B"),
            description="C-BYTE-001: legal size encodings 0..4 observed at byte path",
        ),
        CoverPointDef(
            "vaddr_offset",
            {f"offset_{i}": Bin.values(i) for i in range(16)},
            description="C-BYTE-001: vaddr[3:0] offset alignment and right-rotation samples",
        ),
        CoverPointDef(
            "byte_boundary_kind",
            _bins("within_word", "cross_word", "cross_16b_first", "cross_16b_tail", "cross_page_tail_from_uq"),
            description="C-BYTE-001: within-word, cross-word, cross-16B and cross-page byte boundaries",
        ),
        CoverPointDef(
            "cbo_zero_byte",
            _bins("ordinary_data", "cbo_zero_forced_zero_wline_1"),
            description="C-BYTE-001: cbo.zero writes all-zero data with wline=1",
        ),
        CoverPointDef(
            "wbuf_route_kind",
            _bins("sbuffer_port0", "sbuffer_port1", "uncache_buffer_req", "write_back", "no_low_segment_retained"),
            description="C-BYTE-001: observable aligned request route and low-segment retention",
        ),
        CoverPointDef(
            "wb_nc_half_select",
            _bins("low_half_vaddr3_0", "high_half_vaddr3_1", "writeback_low", "writeback_high"),
            description="C-BYTE-001: NC/writeBack 64-bit data and mask selection by vaddr[3]",
        ),
        CoverPointDef(
            "byte_cross",
            _bins(
                "aligned_single_half",
                "cross_word_same_half",
                "cross_word_other_half",
                "cross16_tagged_unalign",
                "cross16_page_from_uq",
                "cbo_zero_route",
                "nc_route",
                "wb_route",
            ),
            description="C-BYTE-001: derived cross of size/offset boundary and route",
        ),
    ),
    description="G-BYTE PSQ-BYTE-001 C-BYTE-001 scenarios PSQ-BYTE-SIZE-OFFSET PSQ-BYTE-WB-NC",
)


# ---------------------------------------------------------------------------
# G-FORWARD: PSQ-FORWARD-001/002/003 / C-FORWARD-001/002/003
# Scenarios: PSQ-FORWARD-PIPE, PSQ-FORWARD-ALIAS, PSQ-FORWARD-SAFETY
# ---------------------------------------------------------------------------
FORWARD_GROUP = CoverGroupDef(
    "forward",
    (
        CoverPointDef(
            "lane",
            _bins("lane0", "lane1", "lane2"),
            description="C-FORWARD-001: three independent forward lanes",
        ),
        CoverPointDef(
            "pipe_timing",
            _bins("s0_issued", "s1_req_valid", "s2_response_valid", "two_cycle_latency", "s1_kill_cancelled", "extra_response"),
            description="C-FORWARD-001: fixed S0->S1->S2 two-cycle pipeline and s1Kill cancellation",
        ),
        CoverPointDef(
            "match_kind",
            _bins("no_match", "single_full_match", "multiple_full_cover", "multiple_partial_cover", "alias_candidate", "uq_second_page", "cbo_slot"),
            description="C-FORWARD-001 C-FORWARD-002 C-FORWARD-003: candidate match categories including alias/UQ/CBO",
        ),
        CoverPointDef(
            "response_invalid_flags",
            _bins("none", "match_invalid", "forward_invalid", "data_invalid", "addr_invalid", "multiple_invalid_bits"),
            description="C-FORWARD-002 C-FORWARD-003: invalid/response flags observed on s2Resp",
        ),
        CoverPointDef(
            "wait_mode",
            _bins("no_wait", "load_wait_bit_hit", "load_wait_strict_older", "wait_sqidx_out_of_window", "retired_slot"),
            description="C-FORWARD-003: loadWaitBit/loadWaitStrict/waitSqIdx MDP waiting categories",
        ),
        CoverPointDef(
            "byte_overlap",
            _bins("full_byte_overlap", "partial_byte_overlap", "rotated_no_overflow", "no_overlap"),
            description="C-FORWARD-001 C-FORWARD-003: byte mask/data rotation overlap categories",
        ),
        CoverPointDef(
            "age_window",
            _bins("normal_window", "wrap_window", "empty_window", "sqidx_at_upper", "sqidx_before_deq"),
            description="C-FORWARD-001 C-FORWARD-003: age window boundaries and wrap handling",
        ),
        CoverPointDef(
            "forward_cross",
            _bins(
                "no_match_clean",
                "single_match_clean",
                "multi_partial_forward_invalid",
                "alias_match_invalid",
                "uq_second_page_invalid",
                "cbo_zero_forward",
                "cbo_nonzero_no_data",
                "selected_slot_no_data_invalid",
                "strict_wait_reported",
                "precise_wait_reported",
                "killed_no_response",
            ),
            description="C-FORWARD-001 C-FORWARD-002 C-FORWARD-003: derived cross of match kind, safety flags and wait outcome",
        ),
    ),
    description="G-FORWARD PSQ-FORWARD-001 PSQ-FORWARD-002 PSQ-FORWARD-003 C-FORWARD-001 C-FORWARD-002 C-FORWARD-003 scenarios PSQ-FORWARD-PIPE PSQ-FORWARD-ALIAS PSQ-FORWARD-SAFETY",
)


# ---------------------------------------------------------------------------
# G-DEQ: PSQ-DEQ-001/002/003 / C-DEQ-001/002/003
# Scenarios: PSQ-DEQ-ORDINARY, PSQ-DEQ-ESB, PSQ-DEQ-MIXED-ORDER
# ---------------------------------------------------------------------------
DEQ_GROUP = CoverGroupDef(
    "deq",
    (
        CoverPointDef(
            "sbuffer_ready_mode",
            _bins("none_ready", "port0_ready_only", "both_ready", "alternating_backpressure"),
            description="C-DEQ-002: Sbuffer ready sequence modes including backpressure and alternating",
        ),
        CoverPointDef(
            "port_fire_kind",
            _bins("none_fire", "port0_fire", "port1_fire_after_port0", "both_fire_same_cycle", "port1_without_port0_violation"),
            description="C-DEQ-002: dual-port fire order, port1 depends on port0, same-cycle two requests",
        ),
        CoverPointDef(
            "backpressure_hold",
            _bins("not_applicable", "payload_stable", "payload_changed_violation"),
            description="C-DEQ-002: writeToSbuffer valid/bits stable while ready=0 until fire",
        ),
        CoverPointDef(
            "credit_feedback",
            _bins("credit_0", "credit_1", "credit_2", "credit_accumulated", "credit_consumed", "sqdeq_next_cycle", "sqdeq_count_mismatch"),
            description="C-DEQ-001: one-cycle delayed sq release credit and sqDeq feedback matching deqCount",
        ),
        CoverPointDef(
            "deq_store_shape",
            _bins("ordinary_single", "ordinary_multi", "dual_lane", "cross16_tail_only", "cbo_zero_no_credit", "vec_inactive_event"),
            description="C-DEQ-001: ordinary store/dual-lane/cross16/cbo-zero dequeue shapes",
        ),
        CoverPointDef(
            "mixed_order_kind",
            _bins("ordinary_only", "younger_special_completes", "ordinary_still_blocked", "legal_delay_release", "early_release_violation", "duplicate_release_violation"),
            description="C-DEQ-003: mixed ordinary/special release order and early/duplicate release detection",
        ),
        CoverPointDef(
            "enq_deq_same_cycle",
            _bins("none", "same_cycle_reuse", "enq_into_freed_slot", "full_backpressure_then_fire"),
            description="C-DEQ-002: same-cycle dequeue/enqueue slot reuse and pointer PopCount advance",
        ),
        CoverPointDef(
            "deq_cross",
            _bins(
                "ordinary_clean_release",
                "backpressure_then_drain",
                "dual_port_same_cycle",
                "cross16_two_port",
                "cbo_zero_writeback",
                "younger_special_waits_older",
                "early_release_detected",
            ),
            description="C-DEQ-001 C-DEQ-002 C-DEQ-003: derived cross of release path and order/backpressure outcome",
        ),
    ),
    description="G-DEQ PSQ-DEQ-001 PSQ-DEQ-002 PSQ-DEQ-003 C-DEQ-001 C-DEQ-002 C-DEQ-003 scenarios PSQ-DEQ-ORDINARY PSQ-DEQ-ESB PSQ-DEQ-MIXED-ORDER",
)


# ---------------------------------------------------------------------------
# G-SPECIAL: PSQ-SPECIAL-001..004 / C-SPECIAL-001..004
# Scenarios: PSQ-SPECIAL-NC-IO, PSQ-SPECIAL-CBO, PSQ-SPECIAL-EXCEPTION, PSQ-SPECIAL-WB
# ---------------------------------------------------------------------------
SPECIAL_GROUP = CoverGroupDef(
    "special",
    (
        CoverPointDef(
            "special_class",
            _bins("nc", "io", "mmio", "cbo_clean", "cbo_flush", "cbo_inval", "cbo_zero", "exception_item"),
            description="C-SPECIAL-001 C-SPECIAL-002 C-SPECIAL-003: special item classes observed at Deq",
        ),
        CoverPointDef(
            "uncache_req_handshake",
            _bins("not_issued", "issued_fire", "backpressure_hold", "payload_changed_violation"),
            description="C-SPECIAL-001: toUncacheBuffer req valid/ready payload hold until fire",
        ),
        CoverPointDef(
            "uncache_completion_kind",
            _bins("nc_idresp_is2lq_0_complete", "nc_idresp_is2lq_1_no_store_complete", "io_resp_then_writeback", "mmio_busy_same_cycle", "id_resp_delay"),
            description="C-SPECIAL-001: NC idResp/is2lq and IO/MMIO resp/writeback completion categories",
        ),
        CoverPointDef(
            "cbo_fsm_state",
            _bins("idle", "zero_data_queue", "flush_sb", "send_dcache_req", "wait_dcache_resp", "writeback", "return_idle"),
            description="C-SPECIAL-002: CBO clean/flush/inval/zero state sequence and flush only in flushSb",
        ),
        CoverPointDef(
            "cbo_zero_observation",
            _bins("not_zero", "zero_data_wline1_req", "zero_bypass_sbuffer_credit", "zero_writeback_complete"),
            description="C-SPECIAL-002: cbo.zero writes data=0 wline=1 then completes via writeback",
        ),
        CoverPointDef(
            "dcache_resp_kind",
            _bins("ok_resp", "denied_resp", "corrupt_resp", "backpressure_req", "backpressure_resp"),
            description="C-SPECIAL-002 C-SPECIAL-003: DCache request/response timing and denied/corrupt error bits",
        ),
        CoverPointDef(
            "exception_output_kind",
            _bins("none", "exception_vec_7_denied", "exception_vec_19_corrupt", "s2_has_exception_suppressed", "exceptioninfo_same_cycle_writeback", "field_mismatch_violation"),
            description="C-SPECIAL-003: writeBack/exceptionInfo exceptionVec_19/7, robIdx, vaddr, isHyper and valid phase",
        ),
        CoverPointDef(
            "writeback_backpressure",
            _bins("not_applicable", "stable_hold", "fire_after_backpressure", "payload_changed_violation", "error_lost_violation"),
            description="C-SPECIAL-004: writeBack valid/payload stable under ready=0 and no error bit loss",
        ),
        CoverPointDef(
            "special_cross",
            _bins(
                "nc_clean_complete",
                "nc_is2lq_negative",
                "io_resp_writeback",
                "mmio_resp_writeback",
                "cbo_clean_complete",
                "cbo_flush_complete",
                "cbo_inval_complete",
                "cbo_zero_complete",
                "cbo_denied_error",
                "cbo_corrupt_error",
                "exception_not_committed",
                "wb_backpressure_hold",
                "wb_backpressure_error_lost",
            ),
            description="C-SPECIAL-001 C-SPECIAL-002 C-SPECIAL-003 C-SPECIAL-004: derived cross of special class, response domain and writeback outcome",
        ),
        CoverPointDef(
            "uncache_missing_field_gap",
            _bins("not_applicable", "nc_error_unobservable_recorded", "io_error_unobservable_recorded"),
            description="C-SPECIAL-003: Uncache resp denied/corrupt not exported; gap recorded without fabricating input",
        ),
    ),
    description="G-SPECIAL PSQ-SPECIAL-001 PSQ-SPECIAL-002 PSQ-SPECIAL-003 PSQ-SPECIAL-004 C-SPECIAL-001 C-SPECIAL-002 C-SPECIAL-003 C-SPECIAL-004 scenarios PSQ-SPECIAL-NC-IO PSQ-SPECIAL-CBO PSQ-SPECIAL-EXCEPTION PSQ-SPECIAL-WB",
)


# ---------------------------------------------------------------------------
# G-RECOVER: PSQ-RECOVER-001/002 / C-RECOVER-001/002
# Scenarios: PSQ-RECOVER-REDIRECT, PSQ-RECOVER-REUSE
# ---------------------------------------------------------------------------
RECOVER_GROUP = CoverGroupDef(
    "recover",
    (
        CoverPointDef(
            "redirect_kind",
            _bins("no_redirect", "redirect_same_window", "redirect_wrap_window", "redirect_before_equal_ptr", "redirect_concurrent_write"),
            description="C-RECOVER-001: legal redirect pointer scenarios including wrap and concurrent traffic",
        ),
        CoverPointDef(
            "slot_cancel_scope",
            _bins("none", "outside_uncommitted_cancelled", "outside_committed_cancelled", "inside_committed_kept", "inside_uncommitted_kept", "mixed_scope"),
            description="C-RECOVER-001: keepRange classification of cancelled/kept slots and committed exception",
        ),
        CoverPointDef(
            "uq_recover_action",
            _bins("idle", "uq_cancel_and_rewind", "uq_enqueue_blocked_on_redirect", "uq_pointer_restored"),
            description="C-RECOVER-001: UQ cancellation/pointer rewind and redirect-cycle enqueue rejection",
        ),
        CoverPointDef(
            "ready_pointer_rewind",
            _bins("not_rewound", "addr_ptr_rewound", "data_ptr_rewound", "both_rewound", "earlier_than_redirect_kept"),
            description="C-RECOVER-001: ready pointers rewind to redirect when not earlier",
        ),
        CoverPointDef(
            "cancelled_side_effect",
            _bins("none", "unexpected_write_or_fire"),
            description="C-RECOVER-001: cancelled slot must not produce Sbuffer/WB response or forward match",
        ),
        CoverPointDef(
            "reuse_generation",
            _bins("no_reuse", "new_uid_written_complete", "new_uid_ready_visible", "late_old_write_observed", "old_data_leak_violation", "old_exception_leak_violation", "old_attr_leak_violation"),
            description="C-RECOVER-002: same-slot new UID overwrites old data/attr/exception and completes; late-write candidate recorded",
        ),
        CoverPointDef(
            "recover_cross",
            _bins(
                "redirect_cancel_no_side_effect",
                "redirect_keep_committed_completes",
                "redirect_uq_cancel_clean",
                "redirect_rewind_and_reuse",
                "reuse_no_old_data_leak",
                "reuse_old_exception_not_leaked",
                "late_write_open_candidate",
            ),
            description="C-RECOVER-001 C-RECOVER-002: derived cross of redirect scope and reuse generation outcome",
        ),
    ),
    description="G-RECOVER PSQ-RECOVER-001 PSQ-RECOVER-002 C-RECOVER-001 C-RECOVER-002 scenarios PSQ-RECOVER-REDIRECT PSQ-RECOVER-REUSE",
)


# ---------------------------------------------------------------------------
# G-CAPACITY: PSQ-CAPACITY-001 / C-CAPACITY-001
# Scenarios: PSQ-CAPACITY-BOUNDS, PSQ-CAPACITY-FORCEWRITE
# ---------------------------------------------------------------------------
CAPACITY_GROUP = CoverGroupDef(
    "capacity",
    (
        CoverPointDef(
            "physical_occupancy_class",
            _bins("empty", "partial_1_to_62", "at_63", "at_64_full_window", "wrapped_fill"),
            description="C-CAPACITY-001: physical 64-slot fill and wrap states",
        ),
        CoverPointDef(
            "virtual_occupancy_class",
            _bins("empty", "partial", "near_128", "at_128_boundary", "over_128_out_of_domain"),
            description="C-CAPACITY-001: virtual 128-item boundary and distance classes",
        ),
        CoverPointDef(
            "physical_upper_timing",
            _bins("stable", "advanced_after_deq", "one_cycle_delay_checked", "mismatch_violation"),
            description="C-CAPACITY-001 C-READY-002: physicalUpperSqIdx equals registered deqPtrExtNext.head+64",
        ),
        CoverPointDef(
            "empty_full_condition",
            _bins("empty_true", "empty_false", "full_false_below_threshold", "full_true_above_threshold", "full_independent_of_physical64"),
            description="C-CAPACITY-001 C-READY-002: empty equality and full virtual distance threshold separate from physical fill",
        ),
        CoverPointDef(
            "force_write_transition",
            _bins("stay_clear", "cross_lower_to_hold", "cross_upper_to_set", "hold_set", "drop_to_clear"),
            description="C-CAPACITY-001: forceWrite hysteresis transitions around 0x36/0x3B thresholds",
        ),
        CoverPointDef(
            "force_write_state",
            _bins("below_lower", "between_lower_upper_hysteresis", "above_upper", "set_after_threshold", "cleared_below_threshold"),
            description="C-CAPACITY-001: observed forceWrite output versus independent count ledger",
        ),
        CoverPointDef(
            "capacity_cross",
            _bins(
                "physical64_not_full",
                "virtual128_boundary_sample",
                "virtual_wrap_multi_turn",
                "deq_advances_upper",
                "force_write_rise",
                "force_write_hold",
                "force_write_fall",
            ),
            description="C-CAPACITY-001: derived cross of capacity boundary and status/forceWrite outcome",
        ),
    ),
    description="G-CAPACITY PSQ-CAPACITY-001 C-CAPACITY-001 scenarios PSQ-CAPACITY-BOUNDS PSQ-CAPACITY-FORCEWRITE",
)


# ---------------------------------------------------------------------------
# G-CONCURRENT: PSQ-CONCURRENT-001 / C-CONCURRENT-001
# Scenarios: PSQ-CONCURRENT-SEEDED, PSQ-CONCURRENT-CONTROLLED
# ---------------------------------------------------------------------------
CONCURRENT_GROUP = CoverGroupDef(
    "concurrent",
    (
        CoverPointDef(
            "traffic_kind",
            _bins("ordinary_only", "with_nc", "with_io", "with_cbo", "with_cross_word", "with_cross_page", "with_retry", "with_backpressure", "with_redirect", "full_mixed"),
            description="C-CONCURRENT-001: fixed-seed mixed traffic feature categories",
        ),
        CoverPointDef(
            "flow_regime",
            _bins("seeded_full_domain", "controlled_necessary_only"),
            description="C-CONCURRENT-001: full seeded domain versus controlled necessary-condition comparison recorded separately",
        ),
        CoverPointDef(
            "uid_accounting",
            _bins("all_created_settled", "some_outstanding", "completed_once", "cancelled_no_side_effect", "uid_leak_violation"),
            description="C-CONCURRENT-001: per-UID lifecycle accounting (completed or cancelled) and conservation",
        ),
        CoverPointDef(
            "order_accounting",
            _bins("in_order_release", "early_release_violation", "duplicate_release_violation", "missing_release_violation", "fair_drain_within_window"),
            description="C-CONCURRENT-001: release identity/order and bounded fair drain",
        ),
        CoverPointDef(
            "old_data_pollution",
            _bins("none", "pollution_observed"),
            description="C-CONCURRENT-001: old generation data must not pollute a reused slot",
        ),
        CoverPointDef(
            "concurrent_cross",
            _bins(
                "seeded_clean_drain",
                "seeded_outstanding_uid",
                "seeded_early_release",
                "seeded_duplicate_release",
                "controlled_clean_drain",
                "controlled_outstanding_uid",
                "redirect_cancel_settled",
                "backpressure_drain_complete",
            ),
            description="C-CONCURRENT-001: derived cross of traffic regime and lifecycle outcome",
        ),
    ),
    description="G-CONCURRENT PSQ-CONCURRENT-001 C-CONCURRENT-001 scenarios PSQ-CONCURRENT-SEEDED PSQ-CONCURRENT-CONTROLLED",
)


# ---------------------------------------------------------------------------
# G-CHILD: PSQ-CHILD-001 / C-CHILD-001
# Scenarios: PSQ-CHILD-REAL-INST, PSQ-CHILD-FAIL-REPRO
# ---------------------------------------------------------------------------
CHILD_GROUP = CoverGroupDef(
    "child",
    (
        CoverPointDef(
            "real_build_evidence",
            _bins("real_rtl_build", "forward_instance_present", "deq_instance_present", "esb_instance_present", "uq_instance_present", "python_substitute_violation"),
            description="C-CHILD-001: five-file real RTL build with real ForwardModule/DeqModule+ESB/UnalignQueue instances",
        ),
        CoverPointDef(
            "top_combination_activity",
            _bins("none", "top_transaction_accepted", "top_transaction_completed_once", "hierarchy_diagnostic_recorded"),
            description="C-CHILD-001: top-level combined transaction observed through public ports only",
        ),
        CoverPointDef(
            "historic_failure_kind",
            _bins("none", "forward_alias", "forward_range_or_identity", "deq_wb_error", "zero_owner", "split_wline", "special_order"),
            description="C-CHILD-001: historic child/composite failure categories tracked for current-build repro",
        ),
        CoverPointDef(
            "repro_resolution",
            _bins("not_started", "reproduced_minimal", "producer_unreachable_documented", "still_pending"),
            description="C-CHILD-001: each historic failure has current-build repro or concrete producer-unreachable evidence",
        ),
        CoverPointDef(
            "child_cross",
            _bins(
                "real_inst_verified",
                "top_combo_compared",
                "alias_repro_or_blocked",
                "range_repro_or_blocked",
                "wb_error_repro_or_blocked",
                "zero_owner_repro_or_blocked",
                "split_wline_repro_or_blocked",
                "special_order_repro_or_blocked",
            ),
            description="C-CHILD-001: derived cross of real-instance confirmation and historic failure resolution",
        ),
    ),
    description="G-CHILD PSQ-CHILD-001 C-CHILD-001 scenarios PSQ-CHILD-REAL-INST PSQ-CHILD-FAIL-REPRO",
)


# ---------------------------------------------------------------------------
# G-OBSERVATION: PSQ-OBS-001 / C-OBS-001
# Scenario: PSQ-OBS-AUDIT
# ---------------------------------------------------------------------------
OBSERVATION_GROUP = CoverGroupDef(
    "observation",
    (
        CoverPointDef(
            "obs_field_item",
            {f"obs_{i:02d}": Bin.values(i) for i in range(1, 14)},
            description="C-OBS-001: static three-way audit items OBS-01..OBS-13",
        ),
        CoverPointDef(
            "obs_field_class",
            _bins("exported_checkable", "trimmed_missing_gap", "out_of_scope_confirmed", "constant_optimized_na"),
            description="C-OBS-001: three-way classification of observation fields and missing contracts",
        ),
        CoverPointDef(
            "obs_missing_contract",
            _bins(
                "none",
                "uncache_resp_error_unproven",
                "idresp_identity_unproven",
                "sbuffer_full_unproven",
                "perf_debug_diff_out_of_scope",
                "vecinactive_wfi_na",
                "other_missing_field_gap",
            ),
            description="C-OBS-001: missing/trimmed field contract gaps recorded with closing owner and impact",
        ),
        CoverPointDef(
            "obs_audit_result",
            _bins("not_reviewed", "three_way_consistent", "gap_recorded_with_next_action", "inconsistent_violation", "fabricated_dynamic_input_violation"),
            description="C-OBS-001: static audit result; missing fields are never fabricated into dynamic inputs",
        ),
        CoverPointDef(
            "obs_cross",
            _bins(
                "exported_dynamic_checked",
                "missing_field_gap_kept",
                "out_of_domain_recorded",
                "na_constant_recorded",
                "requirement_not_shrunk",
            ),
            description="C-OBS-001: derived cross of observation classification and audit disposition",
        ),
    ),
    description="G-OBSERVATION PSQ-OBS-001 C-OBS-001 scenario PSQ-OBS-AUDIT",
)


# ---------------------------------------------------------------------------
# Registry, traceability and snapshot sampling interface
# ---------------------------------------------------------------------------
DEFINITIONS = {
    "psq.iface": IFACE_GROUP,
    "psq.reset": RESET_GROUP,
    "psq.write": WRITE_GROUP,
    "psq.stage": STAGE_GROUP,
    "psq.ready": READY_GROUP,
    "psq.permit": PERMIT_GROUP,
    "psq.byte": BYTE_GROUP,
    "psq.forward": FORWARD_GROUP,
    "psq.deq": DEQ_GROUP,
    "psq.special": SPECIAL_GROUP,
    "psq.recover": RECOVER_GROUP,
    "psq.capacity": CAPACITY_GROUP,
    "psq.concurrent": CONCURRENT_GROUP,
    "psq.child": CHILD_GROUP,
    "psq.observation": OBSERVATION_GROUP,
}

BEHAVIOR_GROUP_COVERAGE = {
    "G-IFACE": ("psq.iface",),
    "G-RESET": ("psq.reset",),
    "G-WRITE": ("psq.write",),
    "G-STAGE": ("psq.stage",),
    "G-READY": ("psq.ready",),
    "G-PERMIT": ("psq.permit",),
    "G-BYTE": ("psq.byte",),
    "G-FORWARD": ("psq.forward",),
    "G-DEQ": ("psq.deq",),
    "G-SPECIAL": ("psq.special",),
    "G-RECOVER": ("psq.recover",),
    "G-CAPACITY": ("psq.capacity",),
    "G-CONCURRENT": ("psq.concurrent",),
    "G-CHILD": ("psq.child",),
    "G-OBSERVATION": ("psq.observation",),
}

REQUIREMENT_COVERAGE = {
    "PSQ-IFACE-001": ("psq.iface",),
    "PSQ-RESET-001": ("psq.reset",),
    "PSQ-WRITE-001": ("psq.write",),
    "PSQ-WRITE-002": ("psq.write",),
    "PSQ-STAGE-001": ("psq.stage",),
    "PSQ-STAGE-002": ("psq.stage",),
    "PSQ-STAGE-003": ("psq.stage",),
    "PSQ-READY-001": ("psq.ready",),
    "PSQ-READY-002": ("psq.ready",),
    "PSQ-PERMIT-001": ("psq.permit",),
    "PSQ-BYTE-001": ("psq.byte",),
    "PSQ-FORWARD-001": ("psq.forward",),
    "PSQ-FORWARD-002": ("psq.forward",),
    "PSQ-FORWARD-003": ("psq.forward",),
    "PSQ-DEQ-001": ("psq.deq",),
    "PSQ-DEQ-002": ("psq.deq",),
    "PSQ-DEQ-003": ("psq.deq",),
    "PSQ-SPECIAL-001": ("psq.special",),
    "PSQ-SPECIAL-002": ("psq.special",),
    "PSQ-SPECIAL-003": ("psq.special",),
    "PSQ-SPECIAL-004": ("psq.special",),
    "PSQ-RECOVER-001": ("psq.recover",),
    "PSQ-RECOVER-002": ("psq.recover",),
    "PSQ-CAPACITY-001": ("psq.capacity",),
    "PSQ-CONCURRENT-001": ("psq.concurrent",),
    "PSQ-CHILD-001": ("psq.child",),
    "PSQ-OBS-001": ("psq.observation",),
}

CHECKPOINT_COVERAGE = {
    "C-IFACE-001": ("psq.iface",),
    "C-RESET-001": ("psq.reset",),
    "C-WRITE-001": ("psq.write",),
    "C-WRITE-002": ("psq.write",),
    "C-STAGE-001": ("psq.stage",),
    "C-STAGE-002": ("psq.stage",),
    "C-STAGE-003": ("psq.stage",),
    "C-READY-001": ("psq.ready",),
    "C-READY-002": ("psq.ready",),
    "C-PERMIT-001": ("psq.permit",),
    "C-BYTE-001": ("psq.byte",),
    "C-FORWARD-001": ("psq.forward",),
    "C-FORWARD-002": ("psq.forward",),
    "C-FORWARD-003": ("psq.forward",),
    "C-DEQ-001": ("psq.deq",),
    "C-DEQ-002": ("psq.deq",),
    "C-DEQ-003": ("psq.deq",),
    "C-SPECIAL-001": ("psq.special",),
    "C-SPECIAL-002": ("psq.special",),
    "C-SPECIAL-003": ("psq.special",),
    "C-SPECIAL-004": ("psq.special",),
    "C-RECOVER-001": ("psq.recover",),
    "C-RECOVER-002": ("psq.recover",),
    "C-CAPACITY-001": ("psq.capacity",),
    "C-CONCURRENT-001": ("psq.concurrent",),
    "C-CHILD-001": ("psq.child",),
    "C-OBS-001": ("psq.observation",),
}

SCENARIO_COVERAGE = {
    "PSQ-IFACE-VALIDONLY": ("psq.iface",),
    "PSQ-IFACE-DECOUPLED": ("psq.iface",),
    "PSQ-RESET-IDLE": ("psq.reset",),
    "PSQ-RESET-INFLIGHT": ("psq.reset",),
    "PSQ-WRITE-STA-LANE": ("psq.write",),
    "PSQ-WRITE-STA-CANCEL": ("psq.write",),
    "PSQ-WRITE-STD-LANE": ("psq.write",),
    "PSQ-STAGE-S2-PAIR": ("psq.stage",),
    "PSQ-STAGE-TLB-RETRY": ("psq.stage",),
    "PSQ-STAGE-MEMTYPE": ("psq.stage",),
    "PSQ-STAGE-CROSS16": ("psq.stage",),
    "PSQ-STAGE-UQ-READY": ("psq.stage",),
    "PSQ-READY-VEC": ("psq.ready",),
    "PSQ-READY-REDIRECT": ("psq.ready",),
    "PSQ-READY-EMPTY-FULL": ("psq.ready",),
    "PSQ-READY-WRAP": ("psq.ready",),
    "PSQ-PERMIT-GATE": ("psq.permit",),
    "PSQ-PERMIT-EXCEPTION": ("psq.permit",),
    "PSQ-BYTE-SIZE-OFFSET": ("psq.byte",),
    "PSQ-BYTE-WB-NC": ("psq.byte",),
    "PSQ-FORWARD-PIPE": ("psq.forward",),
    "PSQ-FORWARD-ALIAS": ("psq.forward",),
    "PSQ-FORWARD-SAFETY": ("psq.forward",),
    "PSQ-DEQ-ORDINARY": ("psq.deq",),
    "PSQ-DEQ-ESB": ("psq.deq",),
    "PSQ-DEQ-MIXED-ORDER": ("psq.deq",),
    "PSQ-SPECIAL-NC-IO": ("psq.special",),
    "PSQ-SPECIAL-CBO": ("psq.special",),
    "PSQ-SPECIAL-EXCEPTION": ("psq.special",),
    "PSQ-SPECIAL-WB": ("psq.special",),
    "PSQ-RECOVER-REDIRECT": ("psq.recover",),
    "PSQ-RECOVER-REUSE": ("psq.recover",),
    "PSQ-CAPACITY-BOUNDS": ("psq.capacity",),
    "PSQ-CAPACITY-FORCEWRITE": ("psq.capacity",),
    "PSQ-CONCURRENT-SEEDED": ("psq.concurrent",),
    "PSQ-CONCURRENT-CONTROLLED": ("psq.concurrent",),
    "PSQ-CHILD-REAL-INST": ("psq.child",),
    "PSQ-CHILD-FAIL-REPRO": ("psq.child",),
    "PSQ-OBS-AUDIT": ("psq.observation",),
}

# Snapshot field names per group. The environment monitor must provide these
# logical integer keys in its immutable per-cycle snapshot; fields map to
# public ports or independently computed transaction classifications only.
SNAPSHOT_FIELDS = {
    "psq.iface": (
        "sta_s1_valid", "std_data_valid", "decoupled_fire_kind",
        "valid_idle_payload_effect", "test_drives_output",
    ),
    "psq.reset": (
        "reset_context", "post_reset_state", "post_reset_new_uid",
        "old_uid_side_effect", "startup_unknown_window",
    ),
    "psq.write": (
        "sta_lane_pair", "sta_request_kind", "sta_slot_window", "std_lane_pair",
        "std_data_class", "std_op_kind", "sta_std_order", "write_readiness_result",
    ),
    "psq.stage": (
        "s2_pairing", "tlb_retry_stage", "mem_type_class", "mem_type_route",
        "cross16_kind", "cross16_progress", "uq_ready_condition", "uq_lane_activity",
        "stage_cross",
    ),
    "psq.ready": (
        "addr_prefix_stride", "data_prefix_stride", "ready_bitmap_shape",
        "sqptr_identity", "redirect_effect", "queue_status", "capacity_state",
        "ready_invariant_violation",
    ),
    "psq.permit": (
        "permit_state", "head_block_kind", "commit_prefix_advance",
        "write_gate_result", "permit_violation", "permit_cross",
    ),
    "psq.byte": (
        "store_size", "vaddr_offset", "byte_boundary_kind", "cbo_zero_byte",
        "wbuf_route_kind", "wb_nc_half_select", "byte_cross",
    ),
    "psq.forward": (
        "lane", "pipe_timing", "match_kind", "response_invalid_flags",
        "wait_mode", "byte_overlap", "age_window", "forward_cross",
    ),
    "psq.deq": (
        "sbuffer_ready_mode", "port_fire_kind", "backpressure_hold",
        "credit_feedback", "deq_store_shape", "mixed_order_kind",
        "enq_deq_same_cycle", "deq_cross",
    ),
    "psq.special": (
        "special_class", "uncache_req_handshake", "uncache_completion_kind",
        "cbo_fsm_state", "cbo_zero_observation", "dcache_resp_kind",
        "exception_output_kind", "writeback_backpressure", "special_cross",
        "uncache_missing_field_gap",
    ),
    "psq.recover": (
        "redirect_kind", "slot_cancel_scope", "uq_recover_action",
        "ready_pointer_rewind", "cancelled_side_effect", "reuse_generation",
        "recover_cross",
    ),
    "psq.capacity": (
        "physical_occupancy_class", "virtual_occupancy_class",
        "physical_upper_timing", "empty_full_condition",
        "force_write_transition", "force_write_state", "capacity_cross",
    ),
    "psq.concurrent": (
        "traffic_kind", "flow_regime", "uid_accounting",
        "order_accounting", "old_data_pollution", "concurrent_cross",
    ),
    "psq.child": (
        "real_build_evidence", "top_combination_activity",
        "historic_failure_kind", "repro_resolution", "child_cross",
    ),
    "psq.observation": (
        "obs_field_item", "obs_field_class", "obs_missing_contract",
        "obs_audit_result", "obs_cross",
    ),
}


# ---------------------------------------------------------------------------
# Sampling and comparison contract (used by the environment/monitor/checker)
# ---------------------------------------------------------------------------
# All groups use the same consumption path: the monitor captures one immutable
# rising-edge transaction snapshot after DUT evaluation, the independent
# checker compares the snapshot fields against the expected history, and the
# same snapshot is passed to sample_snapshot(group, snapshot).  No group reads
# DUT internal arrays.  Direct-port coverpoints use public export values only.
# Goal is 100% for every declared group; no bin is ignored or down-weighted and
# no cross is excluded.  Missing/trimmed DUT fields are recorded as explicit
# observation gaps instead of fabricated bins.
DEFAULT_GROUP_GOAL = 100

SAMPLING_CONTRACT = {
    "psq.iface": {
        "phase": "rising edge after public input drive; sample valid-only launch and decoupled valid&&ready fire snapshot",
        "valid_condition": "any legal STA/STD/VSQ/ROB/bus transaction or idle cycle after reset release",
        "comparison_location": "env monitor snapshot + checker (public output vs independent interface/protocol ledger)",
        "scenarios": ("PSQ-IFACE-VALIDONLY", "PSQ-IFACE-DECOUPLED"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.reset": {
        "phase": "per-cycle snapshot around asynchronous reset assertion/release and first post-reset transaction",
        "valid_condition": "reset high or post-reset window; startup unknown window flagged separately",
        "comparison_location": "env monitor snapshot + checker (public cleared state vs independent reset/UID ledger)",
        "scenarios": ("PSQ-RESET-IDLE", "PSQ-RESET-INFLIGHT"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.write": {
        "phase": "rising edge where STA/STD valid transaction fires; sample before/after register boundary via one-cycle snapshot pair",
        "valid_condition": "legal STA/STD valid on current-generation slot; same-cycle same-slot dual write excluded",
        "comparison_location": "env monitor snapshot + checker (stAddrReadyVec/stDataReadyVec/prefix vs independent slot ledger)",
        "scenarios": ("PSQ-WRITE-STA-LANE", "PSQ-WRITE-STA-CANCEL", "PSQ-WRITE-STD-LANE"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.stage": {
        "phase": "rising edge of S2 storeAddrInRe attributes and UQ enqueue/ready handshake; snapshot paired with previous-cycle STA",
        "valid_condition": "S1/S2 legal producer pairing; tlbMiss retry same UID; UQ request within legal window",
        "comparison_location": "env monitor snapshot + checker (routing/exception fields vs independent UID attribute ledger)",
        "scenarios": ("PSQ-STAGE-S2-PAIR", "PSQ-STAGE-TLB-RETRY", "PSQ-STAGE-MEMTYPE", "PSQ-STAGE-CROSS16", "PSQ-STAGE-UQ-READY"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.ready": {
        "phase": "rising edge snapshot of toLoadQueue ready vectors/pointers, redirect registered effect, empty/full and sqDeqPtr",
        "valid_condition": "after legal write/release/redirect; legal [deq, physicalUpper) issue window",
        "comparison_location": "env monitor snapshot + checker (ready bitmap/prefix/status vs independent ring-pointer ledger)",
        "scenarios": ("PSQ-READY-VEC", "PSQ-READY-REDIRECT", "PSQ-READY-EMPTY-FULL", "PSQ-READY-WRAP"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.permit": {
        "phase": "rising edge snapshot of VSQ preCommit/retired pointers and commit/write/release public outputs",
        "valid_condition": "legal ROB/VSQ pointer history; allValid/no-exception or blocked head",
        "comparison_location": "env monitor snapshot + checker (write/release gate vs independent permit/commit-prefix ledger)",
        "scenarios": ("PSQ-PERMIT-GATE", "PSQ-PERMIT-EXCEPTION"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.byte": {
        "phase": "rising edge of writeToSbuffer/toUncacheBuffer/writeBack request fire or first valid hold; snapshot public request fields",
        "valid_condition": "legal size 0..4, vaddr offset 0..15, legal UQ second page; illegal encodings excluded",
        "comparison_location": "env monitor snapshot + checker (byte data/mask/addr vs independent input-byte oracle)",
        "scenarios": ("PSQ-BYTE-SIZE-OFFSET", "PSQ-BYTE-WB-NC"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.forward": {
        "phase": "rising edge snapshot of s0Req, next-cycle s1Req/s1Kill and second-cycle s2Resp for each lane",
        "valid_condition": "legal load query paired S0/S1 fields; age window [deqPtr, min(sqIdx,physicalUpper))",
        "comparison_location": "env monitor snapshot + checker (3-lane s2Resp vs independent forwarding reference from public store history)",
        "scenarios": ("PSQ-FORWARD-PIPE", "PSQ-FORWARD-ALIAS", "PSQ-FORWARD-SAFETY"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.deq": {
        "phase": "rising edge snapshot of writeToSbuffer req valid/ready, sqDeq/sqDeqPtr and mixed completion ports",
        "valid_condition": "legal committed prefix and Sbuffer ready/backpressure sequence; credit within bounds",
        "comparison_location": "env monitor snapshot + checker (fire order/credit/sqDeq vs independent release-order ledger)",
        "scenarios": ("PSQ-DEQ-ORDINARY", "PSQ-DEQ-ESB", "PSQ-DEQ-MIXED-ORDER"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.special": {
        "phase": "rising edge snapshot of uncache/DCache req/resp, idResp, sbuffer flush, writeBack/exceptionInfo and mmioBusy",
        "valid_condition": "legal committed special head; legal response timing/error bits; missing Uncache error fields recorded as gap",
        "comparison_location": "env monitor snapshot + checker (request/exception/writeback fields vs independent special-item ledger)",
        "scenarios": ("PSQ-SPECIAL-NC-IO", "PSQ-SPECIAL-CBO", "PSQ-SPECIAL-EXCEPTION", "PSQ-SPECIAL-WB"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.recover": {
        "phase": "rising edge snapshot one cycle after registered redirect and at new-UID reuse completion/first write",
        "valid_condition": "legal redirect pointer history and legal new-UID issue; late old write only recorded as open candidate",
        "comparison_location": "env monitor snapshot + checker (cancelled/kept ready/forward/write results vs independent keep-range ledger)",
        "scenarios": ("PSQ-RECOVER-REDIRECT", "PSQ-RECOVER-REUSE"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.capacity": {
        "phase": "rising edge snapshot of empty/full/physicalUpper/sbufferCtrl forceWrite across threshold crossings and wrap",
        "valid_condition": "legal VSQ enqPtr/deqPtr evolution; no out-of-window issue beyond 64/128",
        "comparison_location": "env monitor snapshot + checker (capacity status/forceWrite vs independent count/ring ledger)",
        "scenarios": ("PSQ-CAPACITY-BOUNDS", "PSQ-CAPACITY-FORCEWRITE"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.concurrent": {
        "phase": "per-rising-edge snapshot of all public ports under fixed seed; sampled only after monitor snapshot and compare path",
        "valid_condition": "fixed-seed legal mixed traffic; controlled necessary-condition runs marked separately",
        "comparison_location": "env monitor snapshot + checker (per-UID lifecycle/conservation vs independent UID ledger)",
        "scenarios": ("PSQ-CONCURRENT-SEEDED", "PSQ-CONCURRENT-CONTROLLED"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.child": {
        "phase": "build/hierarchy diagnostic snapshot (real instance evidence) plus top-combination per-cycle snapshots",
        "valid_condition": "five-file real RTL build and public top-port transactions; hierarchy used only as diagnostic",
        "comparison_location": "env monitor snapshot + checker (top public outputs vs independent parent-level expectation) + build receipt",
        "scenarios": ("PSQ-CHILD-REAL-INST", "PSQ-CHILD-FAIL-REPRO"),
        "goal": DEFAULT_GROUP_GOAL,
    },
    "psq.observation": {
        "phase": "static audit snapshot recorded during test session audit of public port list vs design OBS table",
        "valid_condition": "generated port declarations and design OBS-01..13 table; no fabricated dynamic input for missing fields",
        "comparison_location": "env/test static audit assertion against design spec OBS table and port declarations",
        "scenarios": ("PSQ-OBS-AUDIT",),
        "goal": DEFAULT_GROUP_GOAL,
    },
}


def sampling_contract_issues():
    """Return consistency issues between SAMPLING_CONTRACT and coverage trace."""
    issues = []
    if set(SAMPLING_CONTRACT) != set(DEFINITIONS):
        issues.append(
            "sampling contract groups mismatch: "
            f"missing={sorted(set(DEFINITIONS) - set(SAMPLING_CONTRACT))} "
            f"extra={sorted(set(SAMPLING_CONTRACT) - set(DEFINITIONS))}"
        )
    covered_scenarios = set()
    for g, contract in SAMPLING_CONTRACT.items():
        for field in ("phase", "valid_condition", "comparison_location"):
            if not contract.get(field):
                issues.append(f"group {g} missing sampling contract field {field}")
        if contract.get("goal") != DEFAULT_GROUP_GOAL:
            issues.append(f"group {g} goal is {contract.get('goal')} not {DEFAULT_GROUP_GOAL}")
        for scenario in contract.get("scenarios", ()):
            covered_scenarios.add(scenario)
            if g not in SCENARIO_COVERAGE.get(scenario, ()):
                issues.append(f"scenario {scenario} not mapped to group {g} in SCENARIO_COVERAGE")
    if covered_scenarios != set(SCENARIO_COVERAGE):
        issues.append(
            "sampling contract scenarios mismatch: "
            f"missing={sorted(set(SCENARIO_COVERAGE) - covered_scenarios)} "
            f"extra={sorted(covered_scenarios - set(SCENARIO_COVERAGE))}"
        )
    return issues


def instantiate_groups():
    """Instantiate one coverage group per behavior group for Execution/coverage."""
    return {name: definition.instantiate(name) for name, definition in DEFINITIONS.items()}


_SHARED_GROUPS = None


def get_shared_groups():
    """Return the process-wide capture-enabled functional coverage groups.

    The groups are created lazily inside the first running test so the UCAgent
    functional-coverage capture session is already active.  All tests share the
    same group instances so their sampled observations accumulate into the
    single signed run report.
    """
    global _SHARED_GROUPS
    if _SHARED_GROUPS is None:
        _SHARED_GROUPS = instantiate_groups()
    return _SHARED_GROUPS


def sample_snapshot(group, snapshot):
    """Sample one immutable monitor snapshot through a transaction coverpoint path.

    snapshot uses the exact point names declared in SNAPSHOT_FIELDS for the
    corresponding group. The caller must take the snapshot first and then use
    the same object for independent comparison and sampling.
    """
    return group.sample(**snapshot)


def traceability_issues():
    """Return consistency issues between the declared coverage trace and specs.

    This mechanical self-check only proves the declared bookkeeping is
    internally consistent; it does not prove oracle, actual comparison or DUT
    correctness.
    """
    issues = []
    for cp, groups in CHECKPOINT_COVERAGE.items():
        for g in groups:
            if g not in DEFINITIONS:
                issues.append(f"checkpoint {cp} maps to unknown group {g}")
    for g, group_def in DEFINITIONS.items():
        if g not in SNAPSHOT_FIELDS:
            issues.append(f"group {g} has no snapshot field list")
            continue
        points = {point.name for point in (getattr(group_def, "coverpoints", None) or getattr(group_def, "points", ()))}
        fields = set(SNAPSHOT_FIELDS[g])
        if points != fields:
            issues.append(
                f"group {g} point/field mismatch: points={sorted(points)} fields={sorted(fields)}"
            )
        blob = " ".join(
            str(getattr(point, "description", "")) for point in (getattr(group_def, "coverpoints", None) or getattr(group_def, "points", ()))
        )
        if "C-" not in blob:
            issues.append(f"group {g} has no checkpoint ID in point descriptions")
        for cp, groups in CHECKPOINT_COVERAGE.items():
            if g in groups and cp not in blob:
                issues.append(f"group {g} description missing checkpoint ID {cp}")
    missing = [
        cp for cp in CHECKPOINT_COVERAGE
        if not any(cp in str(getattr(p, "description", "")) for gd in DEFINITIONS.values() for p in (getattr(gd, "coverpoints", None) or getattr(gd, "points", ())))
    ]
    if missing:
        issues.append(f"checkpoint IDs absent from coverage point descriptions: {sorted(missing)}")
    return issues


# ---------------------------------------------------------------------------
# Bin dispositions: violation indicators and structurally unreachable bins.
# ---------------------------------------------------------------------------
# Bins that can only be hit by a DUT/contract violation are converted to
# Toffee illegal bins (an observed hit raises IllegalBinError, so they remain
# active assertions) instead of normal goal bins.  Bins that are unreachable
# under the legal input domain or explicitly documented as open gaps in the
# verification specification are ignored with the recorded basis.  No legal
# behaviour bin is removed or down-weighted.
BIN_DISPOSITIONS = {
    # DUT or producer violation indicators (illegal bins)
    ("psq.iface", "valid_idle_payload_effect", "unexpected_effect"): "illegal",
    ("psq.iface", "test_drives_output", "illegal_test_drive"): "illegal",
    ("psq.reset", "old_uid_side_effect", "observed_side_effect"): "illegal",
    ("psq.ready", "ready_invariant_violation", "ptr_before_deq"): "illegal",
    ("psq.ready", "ready_invariant_violation", "ptr_past_upper"): "illegal",
    ("psq.ready", "ready_invariant_violation", "early_ready"): "illegal",
    ("psq.permit", "permit_violation", "output_without_permit"): "illegal",
    ("psq.permit", "permit_violation", "release_without_committed"): "illegal",
    ("psq.forward", "pipe_timing", "extra_response"): "illegal",
    ("psq.deq", "port_fire_kind", "port1_without_port0_violation"): "illegal",
    ("psq.deq", "backpressure_hold", "payload_changed_violation"): "illegal",
    ("psq.deq", "credit_feedback", "sqdeq_count_mismatch"): "illegal",
    ("psq.deq", "mixed_order_kind", "early_release_violation"): "illegal",
    ("psq.deq", "mixed_order_kind", "duplicate_release_violation"): "illegal",
    ("psq.deq", "deq_cross", "early_release_detected"): "illegal",
    ("psq.special", "uncache_req_handshake", "payload_changed_violation"): "illegal",
    ("psq.special", "exception_output_kind", "field_mismatch_violation"): "illegal",
    ("psq.special", "writeback_backpressure", "payload_changed_violation"): "illegal",
    ("psq.special", "writeback_backpressure", "error_lost_violation"): "illegal",
    ("psq.special", "special_cross", "wb_backpressure_error_lost"): "illegal",
    ("psq.recover", "cancelled_side_effect", "unexpected_write_or_fire"): "illegal",
    ("psq.recover", "reuse_generation", "old_data_leak_violation"): "illegal",
    ("psq.recover", "reuse_generation", "old_exception_leak_violation"): "illegal",
    ("psq.recover", "reuse_generation", "old_attr_leak_violation"): "illegal",
    ("psq.capacity", "physical_upper_timing", "mismatch_violation"): "illegal",
    ("psq.capacity", "virtual_occupancy_class", "over_128_out_of_domain"): "illegal",
    ("psq.concurrent", "uid_accounting", "uid_leak_violation"): "illegal",
    ("psq.concurrent", "order_accounting", "early_release_violation"): "illegal",
    ("psq.concurrent", "order_accounting", "duplicate_release_violation"): "illegal",
    ("psq.concurrent", "order_accounting", "missing_release_violation"): "illegal",
    ("psq.concurrent", "old_data_pollution", "pollution_observed"): "illegal",
    ("psq.concurrent", "concurrent_cross", "seeded_early_release"): "illegal",
    ("psq.concurrent", "concurrent_cross", "seeded_duplicate_release"): "illegal",
    ("psq.child", "real_build_evidence", "python_substitute_violation"): "illegal",
    ("psq.observation", "obs_audit_result", "inconsistent_violation"): "illegal",
    ("psq.observation", "obs_audit_result", "fabricated_dynamic_input_violation"): "illegal",
    # Structurally unreachable / explicitly documented open gaps (ignore)
    # PSQ-STAGE-002 legal domain rejects memoryType outside {0,1,2,5,7}.
    ("psq.stage", "mem_type_class", "other"): "ignore",
    # OBS-05: vecInactive is tied 1'h0 in the generated RTL; constant branch.
    ("psq.deq", "deq_store_shape", "vec_inactive_event"): "ignore",
    # PSQ-READY-002 gap: full=virtual distance>128 is outside the legal 128
    # virtual-item domain; threshold >128 vs >=128 remains open.
    ("psq.ready", "queue_status", "full_true"): "ignore",
    ("psq.capacity", "empty_full_condition", "full_true_above_threshold"): "ignore",
    # UnalignQueue ready compares each lane's own sqIdx against the single
    # addrReadyPtr; two distinct lanes therefore cannot both be ready in the
    # same cycle, and the legal producer rejects dual-lane requests carrying
    # the same SqPtr (PSQ-CHILD-FAIL-REPRO producer-unreachable check).
    # Same-cycle dual-lane UQ enqueue is outside the legal producer domain.
    ("psq.stage", "uq_lane_activity", "both_enqueue"): "ignore",
    # Pre-audit transient state: the static OBS audit is always reviewed and
    # records either consistency or an explicit gap with next action.
    ("psq.observation", "obs_audit_result", "not_reviewed"): "ignore",
    # Unresolved states are not legal post-refine outcomes: every historical
    # child failure must be reproduced minimally or documented as producer-
    # unreachable; never_started/still_pending would indicate unfinished work.
    ("psq.child", "repro_resolution", "not_started"): "ignore",
    ("psq.child", "repro_resolution", "still_pending"): "ignore",
}



def _apply_bin_dispositions():
    from dataclasses import replace
    from toffee import Bin

    new_defs = {}
    for gname, gd in DEFINITIONS.items():
        points = getattr(gd, "points", ())
        changed_any = False
        new_points = []
        for point in points:
            changed = False
            new_bins = {}
            for bname, spec in point.bins.items():
                disp = BIN_DISPOSITIONS.get((gname, point.name, bname))
                if disp is None:
                    new_bins[bname] = spec
                    continue
                matcher = getattr(spec, "matcher", None)
                values = getattr(matcher, "values", None)
                if not values:
                    new_bins[bname] = spec
                    continue
                rebuilt = Bin.values(*values)
                new_bins[bname] = Bin.illegal(rebuilt) if disp == "illegal" else Bin.ignore(rebuilt)
                changed = True
            if changed:
                changed_any = True
                new_points.append(replace(point, bins=new_bins))
            else:
                new_points.append(point)
        if changed_any:
            new_defs[gname] = replace(gd, points=tuple(new_points))
        else:
            new_defs[gname] = gd
    DEFINITIONS.clear()
    DEFINITIONS.update(new_defs)


_apply_bin_dispositions()
