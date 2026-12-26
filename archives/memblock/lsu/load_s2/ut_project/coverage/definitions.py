"""Declarative functional coverage schema for LoadUnitS2.

Each CoverGroupDef corresponds to one behavior group from
`ut_project/docs/spec/design/LoadUnitS2.md` and every CoverPointDef keeps its
checkpoint, requirement and scenario identifiers in its description.  The
three static checkpoints have no hardware sample path and are declared in
`STATIC_CHECKPOINTS` instead of receiving synthetic runtime bins.
"""

from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef

BEHAVIOR_GROUP_IDS = (
    "G-PIPE", "G-PAYLOAD", "G-RESET", "G-FWD", "G-CLASS", "G-EXC", "G-CAUSE",
    "G-FAST", "G-QUERY", "G-STATUS", "G-TRAIN", "G-COMB", "G-PERF", "G-LEGAL",
    "G-OBS", "G-VERSION",
)

CHECKPOINT_IDS = (
    "C-PIPE-ADVANCE", "C-PIPE-KILL", "C-PIPE-HWPREF",
    "C-PAYLOAD-LOAD", "C-PAYLOAD-HOLD", "C-PAYLOAD-KILLWRITE",
    "C-RESET-VALID",
    "C-FWD-COVER", "C-FWD-SQINVALID",
    "C-CLASS-NCMMIO", "C-CLASS-REPLAY",
    "C-AF-SOURCES", "C-AF-PMP", "C-AM", "C-HWE",
    "C-CAUSE-GATING-HPREC", "C-CAUSE-GATING-SPECIAL", "C-CAUSE-STORE",
    "C-CAUSE-MEM", "C-CAUSE-NUKE",
    "C-FAST-ELIG", "C-FAST-PATHS", "C-RRBANK",
    "C-QUERY-REQ", "C-QUERY-NACK",
    "C-STATUS-WAKE", "C-STATUS-FIELDS",
    "C-TRAIN", "C-MISC", "C-PERF",
    "C-LEGAL-DOMAIN", "C-OBS-GAP", "C-VERSION-PARAM",
)

STATIC_CHECKPOINTS = {
    "C-LEGAL-DOMAIN": (
        "S2-LEGAL-DOMAIN | S-LEGAL-DOMAIN (deferred) | static producer-encoding checklist; "
        "no runtime bin because the independent producer contract is absent. next_action: "
        "obtain written encoding/legal-domain contracts from upstream interface owners."
    ),
    "C-OBS-GAP": (
        "S2-OBS-GAP | S-OBS-GAP (deferred) | static observation-precision matrix; missing ports "
        "(kill, specialMode, ready, debugInfo, prefetchTrain.pc/refillLatency, query extras) "
        "cannot be sampled from the current RTL. next_action: design-owner confirmation."
    ),
    "C-VERSION-PARAM": (
        "S2-VERSION-PARAM | S-VERSION-PARAM (deferred) | static file-hash/parameter identity "
        "review; not a hardware observation. next_action: authoritative commit and "
        "ExeUnitParams/Parameters configuration."
    ),
}


def _point(name, values, description, *, illegal=(), ignore=()):
    bins = {str(value): Bin.values(value) for value in values}
    bins.update({str(value): Bin.illegal(Bin.values(value)) for value in illegal})
    bins.update({str(value): Bin.ignore(Bin.values(value)) for value in ignore})
    return CoverPointDef(name, bins, description=description)


G_PIPE = CoverGroupDef(
    "G-PIPE",
    (
        _point("advance_case", (
            "idle", "valid_advanced", "valid_killed", "valid_prefetch_suppressed",
        ), "C-PIPE-ADVANCE | S2-PIPE-VALID | S-PIPE-ADV-NORMAL, S-PIPE-ADV-EXC-TRIGGER | "
           "observe io_pipeOut_valid for the resolved request with redirect-derived kill and "
           "instrType[2]. valid_not_advanced/valid_advanced_against_kill are illegal outcomes; "
           "valid_advanced_against_prefetch is ignored because S-PIPE-HWPREF-END conflict leaves "
           "the summary alternative (full prefetch advance) deferred while RTL suppresses it.",
           illegal=("valid_not_advanced", "valid_advanced_against_kill"),
           ignore=("valid_advanced_against_prefetch",)),
        _point("advance_exception_case", (
            "idle", "killed", "exc_valid", "exc_not_valid", "trigger_valid",
            "trigger_not_valid", "plain",
        ), "C-PIPE-ADVANCE | S2-PIPE-VALID | S-PIPE-ADV-EXC-TRIGGER | observe whether input "
           "exceptionVec/trigger samples still produce io_pipeOut_valid; exc_not_valid and "
           "trigger_not_valid are reachable when a prefetch (instrType[2]=1) request suppresses "
           "valid for a different reason, so they remain observed categories."),
        _point("kill_case", (
            "no_kill_transaction", "kill_cleared", "control_advanced", "control_not_advanced",
        ), "C-PIPE-KILL | S2-PIPE-VALID | S-PIPE-KILL-MATCH, S-PIPE-KILL-CONTROL | observe "
           "needFlush-derived kill from io_redirect_* and io_pipeIn_bits_uop_robIdx_* against "
           "io_pipeOut_valid; kill_not_cleared is illegal, while control_not_advanced is "
           "reachable when a non-kill prefetch request is suppressed.",
           illegal=("kill_not_cleared",)),
        _point("kill_dcache_kill", (
            "no_kill", "kill_raises_dcache_kill",
        ), "C-PIPE-KILL | S2-PIPE-VALID | S-PIPE-KILL-MATCH | observe io_dcacheKill when the "
           "redirect kill condition is present; kill_without_dcache_kill is illegal because "
           "io_dcacheKill is the OR of kill and the other cancellation sources.",
           illegal=("kill_without_dcache_kill",)),
        _point("hwpref_case", (
            "idle", "normal_load_advanced", "normal_load_not_advanced",
            "full_prefetch_suppressed", "hw_candidate_suppressed",
        ), "C-PIPE-HWPREF | S2-PIPE-VALID | S-PIPE-HWPREF-END (deferred conflict) | observe "
           "instrType[2]/pftType[1] prefetch classes against io_pipeOut_valid; normal_load_not_advanced "
           "is reachable under kill, hw_candidate_advanced is illegal, and full_prefetch_advanced "
           "is ignored because the summary/RTL suppression conflict S-PIPE-HWPREF-END is deferred.",
           illegal=("hw_candidate_advanced",),
           ignore=("full_prefetch_advanced",)),
    ),
    description="G-PIPE behavior group: pipeOutValid 1-cycle advance and kill/prefetch suppression.",
)

G_PAYLOAD = CoverGroupDef(
    "G-PAYLOAD",
    (
        _point("payload_load_case", (
            "idle", "valid_with_output", "valid_without_output",
        ), "C-PAYLOAD-LOAD | S2-PIPE-PAYLOAD | S-PAYLOAD-PASS-THROUGH | observe io_pipeOut_valid "
           "loading relative to the resolved request; output_without_input is illegal because "
           "pipeOutValid is gated by the previous request's valid.",
           illegal=("output_without_input",)),
        _point("payload_out_exception_nonzero", (0, 1),
               "C-PAYLOAD-LOAD | S2-PIPE-PAYLOAD | S-PAYLOAD-PASS-THROUGH | observe exported "
               "io_pipeOut_bits_uop_exceptionVec_* non-default values."),
        _point("payload_out_cause_nonzero", (0, 1),
               "C-PAYLOAD-LOAD | S2-PIPE-PAYLOAD | S-PAYLOAD-PASS-THROUGH | observe exported "
               "io_pipeOut_bits_cause_* non-default values."),
        _point("payload_out_addr_nonzero", (0, 1),
               "C-PAYLOAD-LOAD | S2-PIPE-PAYLOAD | S-PAYLOAD-PASS-THROUGH | observe exported "
               "paddr/vaddr/fullva non-default values."),
        _point("payload_out_mask_nonzero", (0, 1),
               "C-PAYLOAD-LOAD | S2-PIPE-PAYLOAD | S-PAYLOAD-PASS-THROUGH | observe exported mask."),
        _point("payload_out_identity_nonzero", (0, 1),
               "C-PAYLOAD-LOAD | S2-PIPE-PAYLOAD | S-PAYLOAD-PASS-THROUGH | observe exported "
               "robIdx/lqIdx/sqIdx/replayQueueIdx non-default values."),
        _point("payload_out_sideband_nonzero", (0, 1),
               "C-PAYLOAD-LOAD | S2-PIPE-PAYLOAD | S-PAYLOAD-PASS-THROUGH | observe exported "
               "mshrId/tlbId/tlbFull/handledByMSHR/sqIdx/nc/mmio/pmp_mmio fields."),
        _point("payload_out_control_nonzero", (0, 1),
               "C-PAYLOAD-LOAD | S2-PIPE-PAYLOAD | S-PAYLOAD-PASS-THROUGH | observe exported "
               "entrance/size/instrType/pftType/trigger fields."),
        _point("payload_hold_case", (
            "valid_transaction", "hold_after_valid", "post_reset_idle", "idle_other",
        ), "C-PAYLOAD-HOLD | S2-PIPE-PAYLOAD | S-PAYLOAD-HOLD-IDLE | observe payload equality "
           "between consecutive post-edge snapshots during idle cycles; changed_after_valid is "
           "illegal because payload registers hold during idle input cycles.",
           illegal=("changed_after_valid",)),
        _point("payload_idle_valid", (
            "not_idle", "idle_out_valid_low",
        ), "C-PAYLOAD-HOLD | S2-PIPE-PAYLOAD | S-PAYLOAD-HOLD-IDLE | observe io_pipeOut_valid "
           "during idle io_pipeIn_valid=0 cycles; idle_out_valid_high is illegal because valid is "
           "gated by the previous request's valid.",
           illegal=("idle_out_valid_high",)),
        _point("payload_kill_case", (
            "not_kill_valid", "kill_payload_changed", "kill_payload_unchanged",
        ), "C-PAYLOAD-KILLWRITE | S2-PIPE-PAYLOAD | S-PAYLOAD-KILL-WRITE | observe payload "
           "change on a valid+kill transaction."),
        _point("payload_kill_valid", (
            "not_kill_valid", "kill_valid_low",
        ), "C-PAYLOAD-KILLWRITE | S2-PIPE-PAYLOAD | S-PAYLOAD-KILL-WRITE | observe io_pipeOut_valid "
           "on a valid+kill transaction; kill_valid_high is illegal because kill suppresses valid.",
           illegal=("kill_valid_high",)),
    ),
    description="G-PAYLOAD behavior group: payload load, idle hold and kill-write observations.",
)

G_RESET = CoverGroupDef(
    "G-RESET",
    (
        _point("reset_valid_case", (
            "running", "reset_asserted_valid_low",
            "reset_released_idle", "reset_released_first_valid",
        ), "C-RESET-VALID | S2-RESET | S-RESET-ASYNC-CLEAR | observe reset and io_pipeOut_valid "
           "across assertion/release snapshots; reset_asserted_valid_high is illegal because the "
           "asynchronous reset clears pipeOutValid immediately.",
           illegal=("reset_asserted_valid_high",)),
        _point("reset_payload_case", (
            "not_reset", "reset_payload_zero", "reset_payload_nonzero",
            "post_reset_first_payload_zero", "post_reset_first_payload_nonzero",
        ), "C-RESET-VALID | S2-RESET | S-RESET-PAYLOAD-PERF (deferred open) | observe payload "
           "values around reset without treating uninitialised values as expected."),
    ),
    description="G-RESET behavior group: asynchronous pipeOutValid clear and reset boundary.",
)

G_FWD = CoverGroupDef(
    "G-FWD",
    (
        _point("fwd_full_forward", (0, 1),
               "C-FWD-COVER | S2-FWD | S-FWD-COVER-FULL, S-FWD-PARTIAL-BOUNDARY | independent "
               "forward-cover classification from five actual forward masks/valid and pipeIn mask."),
        _point("fwd_need_dcache", (0, 1),
               "C-FWD-COVER | S2-FWD | S-FWD-COVER-FULL | needDCacheAccess classification from "
               "observed forward model, classification inputs and uncacheReplay."),
        _point("fwd_mask_class", ("zero", "single_byte", "multi_partial", "full16"),
               "C-FWD-COVER | S2-FWD | S-FWD-PARTIAL-BOUNDARY | observe io_pipeIn_bits_mask classes."),
        _point("fwd_cover_terms", (0, 1, 2, 3),
               "C-FWD-COVER | S2-FWD | S-FWD-COVER-FULL | number of satisfied coverage terms "
               "(store union, MSHR, TLD)."),
        _point("fwd_store_union", (0, 1),
               "C-FWD-COVER | S2-FWD | S-FWD-COVER-FULL | store union term with sqDataInvalid gate."),
        _point("fwd_mshr_cover", (0, 1),
               "C-FWD-COVER | S2-FWD | S-FWD-COVER-FULL | MSHR forward mask coverage term."),
        _point("fwd_tld_cover", (0, 1),
               "C-FWD-COVER | S2-FWD | S-FWD-COVER-FULL | TLD forward valid coverage term."),
        _point("fwd_cover_origin", (
            "tld_valid", "mask_zero", "store_and_mshr_full", "store_union_full",
            "mshr_full", "not_full",
        ), "C-FWD-COVER | S2-FWD | S-FWD-PARTIAL-BOUNDARY | classify the observed fullForward origin."),
        _point("fwd_sqinvalid_case", ("sq0_dinv0", "sq0_dinv1", "sq1_dinv0", "sq1_dinv1"),
               "C-FWD-SQINVALID | S2-FWD | S-FWD-SQINVALID | observe all sqForwardResp.valid x "
               "sqForwardResp.bits.dataInvalid.valid combinations."),
    ),
    description="G-FWD behavior group: five-source forward byte coverage and sqDataInvalid gate.",
)

G_CLASS = CoverGroupDef(
    "G-CLASS",
    (
        _point("class_outcome", ("fault_or_miss_blocked", "normal", "nc", "mmio"),
               "C-CLASS-NCMMIO | S2-CLASS | S-CLASS-NCMMIO, S-CLASS-FAULT-BLOCK | classification "
               "from observed tlbAccessResult/pbmt/pmp_mmio/exception inputs."),
        _point("class_fault_block", ("eligible", "blocked_by_fault_or_miss"),
               "C-CLASS-NCMMIO | S2-CLASS | S-CLASS-FAULT-BLOCK | observe fault bits 5/13/21 or "
               "TLB miss blocking mmioBase."),
        _point("class_pbmt", (0, 1, 2, 3),
               "C-CLASS-NCMMIO | S2-CLASS | S-CLASS-NCMMIO | observe io_pipeIn_bits_pbmt classes."),
        _point("class_pmp_mmio", (0, 1),
               "C-CLASS-NCMMIO | S2-CLASS | S-CLASS-NCMMIO | observe io_pmp_mmio input."),
        _point("class_observed_bits", (0, 1, 2, 4, 5, 6),
               "C-CLASS-NCMMIO | S2-CLASS | S-CLASS-NCMMIO | observe registered io_pipeOut_bits "
               "nc/mmio/pmp_mmio combinations; values 3 and 7 are illegal because isNC and isMMIO "
               "are mutually exclusive pbmt classifications.",
               illegal=(3, 7)),
        _point("class_replay_combo", (0, 1, 2, 3),
               "C-CLASS-REPLAY | S2-CLASS | S-CLASS-REPLAY-DERIVE | observe uncacheReplay x ncReplay "
               "input combinations."),
        _point("class_replay_out_combo", (0, 1, 2, 3),
               "C-CLASS-REPLAY | S2-CLASS | S-CLASS-REPLAY-DERIVE | observe registered replay labels."),
        _point("class_cause0_observed", (0, 1),
               "C-CLASS-REPLAY | S2-CLASS | S-CLASS-REPLAY-DERIVE | observe cause_0 output for "
               "uncache replay derivation."),
    ),
    description="G-CLASS behavior group: NC/MMIO classification and uncache replay derivation.",
)

G_EXC = CoverGroupDef(
    "G-EXC",
    (
        _point("af_source_case", (
            "none", "input_exc5", "instr_uncache", "unalign_mmio", "mshr_denied",
            "tld_denied", "bypass_nderr", "pmp_ld_hit", "pmp_hlvx_hit", "multiple",
        ), "C-AF-SOURCES | S2-AF | S-AF-SOURCES, S-AF-PMP-LD, S-AF-PMP-HLVX (deferred) | observe "
           "each AF source condition from real forward/pmp/class inputs."),
        _point("af_observed", (0, 1),
               "C-AF-SOURCES | S2-AF | S-AF-SOURCES | observe io_pipeOut_bits_uop_exceptionVec_5."),
        _point("pmp_access_case", (
            "no_pmp", "ld_hit", "ld_miss", "instr_hlvx_hit", "instr_hlvx_miss",
            "instr_nonhlvx_hit", "instr_nonhlvx_miss",
        ), "C-AF-PMP | S2-AF | S-AF-PMP-LD, S-AF-PMP-HLVX | observe pmp_ld/pmp_instr/fuOpType/tlb "
           "hit combinations; HLVX conflict remains open."),
        _point("am_block_case", (
            "am_condition", "blocked_align", "blocked_instr_type0", "blocked_not_nc",
            "blocked_pmp_unaccessable", "blocked_multiple",
        ), "C-AM | S2-AM | S-AM-TRUTH | observe align x instrType[0] x isNC x pmpUnaccessable "
           "factors from real inputs."),
        _point("am_observed", (0, 1),
               "C-AM | S2-AM | S-AM-TRUTH | observe io_pipeOut_bits_uop_exceptionVec_4."),
        _point("hwe_source_case", (
            "none", "input_exc19", "mshr_corrupt", "tld_corrupt", "bypass_derr",
            "mshr_denied_blocked", "tld_denied_blocked", "mshr_corrupt_invalid_ignored",
            "tld_corrupt_invalid_ignored", "multiple",
        ), "C-HWE | S2-HWE | S-HWE-SOURCES | observe HWE sources and denied/valid gate controls."),
        _point("hwe_observed", (0, 1),
               "C-HWE | S2-HWE | S-HWE-SOURCES | observe io_pipeOut_bits_uop_exceptionVec_19."),
    ),
    description="G-EXC behavior group: AF/AM/HWE exception recomputation observations.",
)

G_CAUSE = CoverGroupDef(
    "G-CAUSE",
    (
        _point("trouble_maker_observed", (0, 1),
               "C-CAUSE-GATING-HPREC | S2-CAUSE-GATING | S-CAUSE-TROUBLEMAKER | observe "
               "io_pipeOut_bits_troubleMaker."),
        _point("gating_combo", tuple(
            "it2%d_exc%d_mmioreplay%d" % (i, e, m)
            for i in (0, 1) for e in (0, 1) for m in (0, 1)
        ), "C-CAUSE-GATING-HPREC | S2-CAUSE-GATING | S-CAUSE-TROUBLEMAKER, "
           "S-CAUSE-TRIGGER-CONFLICT (deferred) | observe instrType[2] x observed exception x "
           "isMMIOReplay gating combinations."),
        _point("cause_or_observed", (0, 1),
               "C-CAUSE-GATING-HPREC | S2-CAUSE-GATING | S-CAUSE-TROUBLEMAKER | observe causeOrR."),
        _point("cause3_combo", (
            "tm0_miss0_special0_cause30", "tm0_miss1_special0_cause30",
            "tm0_miss0_special1_cause31", "tm0_miss1_special1_cause31",
            "tm1_miss0_special0_cause30", "tm1_miss0_special1_cause31",
            "tm1_miss1_special0_cause31", "tm1_miss1_special1_cause31",
        ), "C-CAUSE-GATING-SPECIAL | S2-CAUSE-GATING | S-CAUSE-SPECIAL-CAUSE3 | observe "
           "troubleMaker x tlbAccessResult[2] x specialModeReplay x cause_3 combinations; the "
           "other 8 of 16 combinations are illegal because cause_3=(tm&miss)|special.",
           illegal=(
               "tm0_miss0_special1_cause30", "tm0_miss1_special1_cause30",
               "tm0_miss0_special0_cause31", "tm0_miss1_special0_cause31",
               "tm1_miss0_special0_cause31", "tm1_miss1_special0_cause30",
               "tm1_miss0_special1_cause30", "tm1_miss1_special1_cause30",
           )),
        _point("store_cause_bits", tuple(range(16)),
               "C-CAUSE-STORE | S2-CAUSE-STORE | S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0 | "
               "observe registered cause_0/1/2/4 combination bits."),
        _point("store_trigger_case", (
            "none", "data_invalid", "forward_invalid", "addr_invalid",
            "uncache_nonreplay", "replay_reason", "multiple",
        ), "C-CAUSE-STORE | S2-CAUSE-STORE | S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0 | "
           "observe store/forward trigger sources from real forward and replay inputs."),
        _point("mem_cause_bits", tuple(range(8)),
               "C-CAUSE-MEM | S2-CAUSE-MEM | S-CAUSE-MEM-NEEDDC | observe registered cause_5/6/8 bits."),
        _point("need_dcache", (0, 1),
               "C-CAUSE-MEM | S2-CAUSE-MEM | S-CAUSE-MEM-NEEDDC | observe needDCacheAccess "
               "classification."),
        _point("mem_trigger_case", (
            "none", "mshr_nack", "dcache_miss", "bank_conflict", "unalign_fast_path", "multiple",
        ), "C-CAUSE-MEM | S2-CAUSE-MEM | S-CAUSE-MEM-NEEDDC | observe memory cause input triggers."),
        _point("nuke_match_case", (
            "none", "sta0_match_effective", "sta1_match_effective", "both_match_effective",
            "sta_masked_by_tlb_miss", "cause11_label", "cause11_under_tlb_miss",
        ), "C-CAUSE-NUKE | S2-CAUSE-NUKE | S-CAUSE-NUKE-MATCH | observe staNukeQuery match, "
           "tlb-miss gate and cause_11 label combinations."),
        _point("nuke_age_case", (
            "no_sta_request", "same_idx_isformer_older", "same_idx_reverse_not_older",
            "same_idx_same_former", "wrap_value_boundary_older", "wrap_value_boundary_not_older",
            "flag_value_older", "flag_value_not_older",
        ), "C-CAUSE-NUKE | S2-CAUSE-NUKE | S-CAUSE-NUKE-AGE | observe robIdx ring age/isFormer "
           "classes between pipeIn and staNukeQueryReq."),
        _point("nack_cause_observed", (0, 1, 2, 3),
               "C-CAUSE-NACK-9-10 | S2-CAUSE-NUKE | S-CAUSE-NACK-9-10 | observe registered "
               "cause_9/cause_10 combination bits."),
        _point("nack_trigger_case", (
            "query_invalid", "no_nack", "rar_nack", "raw_nack", "both_nack",
        ), "C-CAUSE-NACK-9-10 | S2-CAUSE-NUKE | S-CAUSE-NACK-9-10 | observe query valid with "
           "rar/raw ready handshake combinations."),
    ),
    description="G-CAUSE behavior group: troubleMaker gating and replay cause observations.",
)

G_FAST = CoverGroupDef(
    "G-FAST",
    (
        _point("fast_elig_case", (
            "eligible", "blocked_entrance2", "blocked_unalign", "blocked_tlb_miss",
            "blocked_special_mode", "blocked_multiple",
        ), "C-FAST-ELIG | S2-FAST | S-FAST-ELIG | observe fastReplayEligible blocker factors from "
           "entrance/unalignHead/tlbAccessResult[2]/specialModeReplay."),
        _point("fast_nuke_first_case", (
            "none", "sta0_sqidx_match", "sta1_sqidx_match", "pipe_label", "multiple",
        ), "C-FAST-ELIG | S2-FAST | S-FAST-ELIG | observe nukeFirst sources (sta sqIdx match and "
           "pipeIn.fastReplayNukeFirst)."),
        _point("fast_std_write_case", (
            "none", "current0", "current1", "previous0", "previous1", "multiple",
        ), "C-FAST-ELIG | S2-FAST | S-FAST-ELIG | observe stdDataWrite four-slot index matches."),
        _point("fast_path_case", (
            "pipe_label_set", "cause5_path", "bank_conflict_path", "cause11_path",
            "cause4_path", "no_fast_replay",
        ), "C-FAST-PATHS | S2-FAST | S-FAST-PATHS | observe shouldFastReplay with registered cause "
           "path patterns; fast_replay_other is ignored because the four contract paths are "
           "exhaustive and mirror the classifier branches (no reachable other combination).",
           ignore=("fast_replay_other",)),
        _point("fast_exception_combo", (
            "exception_fast_replay", "exception_no_fast_replay",
            "no_exception_fast_replay", "no_exception_no_fast_replay",
        ), "C-FAST-PATHS | S2-FAST | S-FAST-PATHS | observe ~exception blocking against "
           "shouldFastReplay."),
        _point("rrbank_case", (
            "grant_without_candidate", "candidate_observed", "not_valid", "blocked_by_kill",
            "blocked_by_ineligible", "blocked_by_no_bank_conflict", "blocked_by_no_dcache_rr",
        ), "C-RRBANK | S2-RRBANK | S-RRBANK-CANDIDATE | observe rrBankConflictFastReplayCandidate "
           "with kill/eligibility/bankConflict/dcacheRRBankConflict and grant; "
           "candidate_expected_absent is illegal because the candidate is the exact AND of its "
           "enabled terms.",
           illegal=("candidate_expected_absent",)),
        _point("rrbank_reg_combo", (0, 1, 2, 3),
               "C-RRBANK | S2-RRBANK | S-RRBANK-CANDIDATE | observe registered "
               "rrBankConflictFastReplay and grant bits."),
        _point("rrbank_dcache_rr_in", (0, 1),
               "C-RRBANK | S2-RRBANK | S-RRBANK-CANDIDATE | observe io_dcacheRRBankConflict input."),
    ),
    description="G-FAST behavior group: fast replay eligibility/paths and RR-bank candidate.",
)

G_QUERY = CoverGroupDef(
    "G-QUERY",
    (
        _point("query_valid_case", (
            "issued", "blocked_multiple", "blocked_instr_type2", "blocked_mmio_replay",
            "blocked_cause11_label", "blocked_pipe_invalid",
        ), "C-QUERY-REQ | S2-QUERY | S-QUERY-REQ | observe io_rar/rawNukeQueryReq_valid with "
           "isMMIOReplay/instrType[2]/cause_11/pipeIn_valid blockers."),
        _point("query_data_valid_combo", (0, 3),
               "C-QUERY-REQ | S2-QUERY | S-QUERY-REQ | observe rar/raw dataValid output bits; "
               "values 1 and 2 are illegal because rar and raw dataValid share the same contract "
               "formula and RTL wire.",
               illegal=(1, 2)),
        _point("query_data_source_case", (
            "none", "full_forward", "nc_replay", "need_dcache_data_valid", "multiple",
        ), "C-QUERY-REQ | S2-QUERY | S-QUERY-REQ | observe dataValid source classification."),
        _point("query_payload_nonzero", (0, 1),
               "C-QUERY-REQ | S2-QUERY | S-QUERY-REQ | observe exported rar/raw query payload fields."),
        _point("query_rar_nc_observed", (0, 1),
               "C-QUERY-REQ | S2-QUERY | S-QUERY-REQ | observe rar query nc output."),
        _point("query_nack_handshake", (
            "query_invalid", "no_nack", "rar_nack", "raw_nack", "both_nack",
        ), "C-QUERY-NACK | S2-QUERY | S-QUERY-NACK | observe queryValid x rar/raw ready combinations."),
        _point("query_nack_cause_observed", (0, 1, 2, 3),
               "C-QUERY-NACK | S2-QUERY | S-QUERY-NACK | observe registered cause_9/cause_10 bits."),
    ),
    description="G-QUERY behavior group: RAR/RAW nuke query request and nack observations.",
)

G_STATUS = CoverGroupDef(
    "G-STATUS",
    (
        _point("wake_case", (
            "allowed", "blocked_cause_or_r", "blocked_fast_replay", "blocked_uncache",
            "blocked_exception", "blocked_prefetch", "blocked_multiple",
        ), "C-STATUS-WAKE | S2-STATUS | S-STATUS-WAKE-COMMON, S-STATUS-WAKE-CONFLICT (deferred) | "
           "observe shouldWakeup blockers from causeOrR/fastReplay/isUncache/exception/instrType[2]."),
        _point("wake_observed", (0, 1),
               "C-STATUS-WAKE | S2-STATUS | S-STATUS-WAKE-COMMON | observe shouldWakeup."),
        _point("writeback_observed", (0, 1),
               "C-STATUS-WAKE | S2-STATUS | S-STATUS-WAKE-COMMON | observe shouldWriteback."),
        _point("wake_conflict_case", ("common", "trigger_nonzero", "prefetch_flag_nonzero"),
               "C-STATUS-WAKE | S2-STATUS | S-STATUS-WAKE-CONFLICT (deferred) | record trigger and "
               "prefetch-flag samples for the open summary/RTL conflict without judging either side."),
        _point("match_invalid_case", (
            "none", "from_sq", "from_sbuffer", "from_uncache", "multiple", "suppressed_by_tm",
        ), "C-STATUS-FIELDS | S2-STATUS | S-STATUS-FIELDS | observe matchInvalid source forwarding "
           "and troubleMaker gating."),
        _point("match_invalid_observed", (0, 1),
               "C-STATUS-FIELDS | S2-STATUS | S-STATUS-FIELDS | observe io_pipeOut_bits_matchInvalid."),
        _point("status_ids_nonzero", (0, 1),
               "C-STATUS-FIELDS | S2-STATUS | S-STATUS-FIELDS | observe mshrId/tlbId/handledByMSHR."),
        _point("status_sqidx_nonzero", (0, 1),
               "C-STATUS-FIELDS | S2-STATUS | S-STATUS-FIELDS | observe dataInvalidSqIdx/addrInvalidSqIdx."),
        _point("status_tlb_full", (0, 1),
               "C-STATUS-FIELDS | S2-STATUS | S-STATUS-FIELDS | observe tlbFull."),
        _point("status_replay_flags", tuple(range(8)),
               "C-STATUS-FIELDS | S2-STATUS | S-STATUS-FIELDS | observe uncacheReplay/ncReplay/"
               "specialModeReplay output combinations."),
    ),
    description="G-STATUS behavior group: wakeup/writeback/matchInvalid and status output fields.",
)

G_TRAIN = CoverGroupDef(
    "G-TRAIN",
    (
        _point("train_valid_case", (
            "issued", "blocked_multiple", "blocked_pipe_invalid", "blocked_tlb_not_hit",
            "blocked_exception", "blocked_uncache", "blocked_uncache_replay",
            "blocked_not_first_issue", "blocked_instr_type1",
        ), "C-TRAIN | S2-TRAIN | S-TRAIN-VALID-GATE, S-CAUSE-TRIGGER-CONFLICT (deferred) | observe "
           "io_prefetchTrain_valid gate factors from real inputs."),
        _point("train_addr_nonzero", (0, 1),
               "C-TRAIN | S2-TRAIN | S-TRAIN-BITS | observe exported robIdx/vaddr/paddr training bits."),
        _point("train_miss", (0, 1),
               "C-TRAIN | S2-TRAIN | S-TRAIN-BITS | observe dcache miss training bit."),
        _point("train_meta_source", tuple(range(8)),
               "C-TRAIN | S2-TRAIN | S-TRAIN-BITS | observe metaSource training field."),
        _point("train_first_issue", (0, 1),
               "C-TRAIN | S2-TRAIN | S-TRAIN-BITS | observe isFirstIssue training bit."),
        _point("train_hw_prefetch", (0, 1),
               "C-TRAIN | S2-TRAIN | S-TRAIN-BITS | observe isHwPrefetch training bit."),
    ),
    description="G-TRAIN behavior group: prefetchTrain valid gating and exported bits; "
                "pc/refillLatency remain an observation gap (S-OBS-GAP).",
)

G_COMB = CoverGroupDef(
    "G-COMB",
    (
        _point("unalign_tail_combo", (0, 2, 4, 7),
               "C-MISC | S2-MISC | S-MISC-UNALIGN-TAIL | observe pipeIn_valid x entrance[0] x "
               "io_unalignTailValid combination; values 1/3/5/6 are illegal because "
               "io_unalignTailValid is exactly pipeIn_valid & entrance[0].",
               illegal=(1, 3, 5, 6)),
        _point("dcache_kill_source", (
            "none", "from_kill", "from_exception", "from_uncache",
            "from_uncache_replay", "from_special_mode", "multiple",
        ), "C-MISC | S2-MISC | S-MISC-DCACHEKILL | observe dcacheKill source conditions."),
        _point("dcache_kill_observed", (0, 1),
               "C-MISC | S2-MISC | S-MISC-DCACHEKILL | observe io_dcacheKill."),
    ),
    description="G-COMB behavior group: unalignTailValid and dcacheKill combinational outputs.",
)

G_PERF = CoverGroupDef(
    "G-PERF",
    (
        _point("perf_0_observed", (0, 1),
               "C-PERF | S2-PERF | S-PERF-PULSES | observe io_perf_0_value."),
        _point("perf_1_observed", (0, 1),
               "C-PERF | S2-PERF | S-PERF-PULSES | observe io_perf_1_value."),
        _point("perf_2_observed", (0, 1),
               "C-PERF | S2-PERF | S-PERF-PULSES | observe io_perf_2_value."),
        _point("perf_3_observed", (0,),
               "C-PERF | S2-PERF | S-PERF-PERF3 (deferred known LSU-HWPF-MISS-001) | observe "
               "io_perf_3_value without turning the known structural zero into a pass claim; "
               "value 1 is ignored because LSU-HWPF-MISS-001 makes perf_3 structurally zero and "
               "the independent expectation is still deferred.",
               ignore=(1,)),
        _point("perf_0_alignment", ("first_sample", "pulse_on_event", "quiet"),
               "C-PERF | S2-PERF | S-PERF-PULSES | observe perf_0 against the 2-register event of "
               "request t-2; missing_on_event/pulse_without_event are illegal two-stage alignment "
               "violations.",
               illegal=("missing_on_event", "pulse_without_event")),
        _point("perf_1_alignment", ("first_sample", "pulse_on_event", "quiet"),
               "C-PERF | S2-PERF | S-PERF-PULSES | observe perf_1 against the 2-register event of "
               "request t-2; missing_on_event/pulse_without_event are illegal two-stage alignment "
               "violations.",
               illegal=("missing_on_event", "pulse_without_event")),
        _point("perf_2_alignment", ("first_sample", "pulse_on_event", "quiet"),
               "C-PERF | S2-PERF | S-PERF-PULSES | observe perf_2 against the 2-register event of "
               "request t-2; missing_on_event/pulse_without_event are illegal two-stage alignment "
               "violations.",
               illegal=("missing_on_event", "pulse_without_event")),
        _point("perf_3_alignment", ("first_sample", "quiet"),
               "C-PERF | S2-PERF | S-PERF-PERF3 (deferred) | observe perf_3 alignment; known "
               "LSU-HWPF-MISS-001 makes the joint isHwPrefetch&cause_6 event structurally "
               "impossible, so pulse_on_event/missing_on_event are ignored as deferred and "
               "pulse_without_event is illegal (perf_3 cannot pulse).",
               illegal=("pulse_without_event",),
               ignore=("pulse_on_event", "missing_on_event")),
        _point("perf3_candidate_case", (
            "is_hwprefetch_only", "cause6_only", "neither",
        ), "C-PERF | S2-PERF | S-PERF-PERF3 | observe isHwPrefetch x cause_6 candidate classes; "
           "is_hwprefetch_and_cause6 is ignored because LSU-HWPF-MISS-001 makes the joint class "
           "structurally impossible and the independent expectation is deferred.",
           ignore=("is_hwprefetch_and_cause6",)),
    ),
    description="G-PERF behavior group: two-register perf event pulses and known perf_3 observation.",
)

FORMAL_GROUP_DEFS = {
    "G-PIPE": G_PIPE,
    "G-PAYLOAD": G_PAYLOAD,
    "G-RESET": G_RESET,
    "G-FWD": G_FWD,
    "G-CLASS": G_CLASS,
    "G-EXC": G_EXC,
    "G-CAUSE": G_CAUSE,
    "G-FAST": G_FAST,
    "G-QUERY": G_QUERY,
    "G-STATUS": G_STATUS,
    "G-TRAIN": G_TRAIN,
    "G-COMB": G_COMB,
    "G-PERF": G_PERF,
}

SELFTEST_PROBE = CoverGroupDef(
    "selftest_probe",
    (
        _point("probe_value", (0, 1),
               "SELFTEST-PROBE | auxiliary capture=False group for local report() assertions only; "
               "never contributes DUT functional coverage credit."),
    ),
    description="Auxiliary coverage-model self-check group; instantiated with capture=False.",
)
