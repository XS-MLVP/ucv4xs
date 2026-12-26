"""Functional coverage model for the LsqWrapper DUT.

The model is organised by design-spec requirement IDs (FC-*). Each requirement
group contains coverage points whose descriptions start with the associated
checkpoint ID in square brackets, making the checkpoint-to-coverage-item
relationship explicit and machine-checkable.

Sampling policy:
- Formal groups are instantiated with capture=True and are sampled from real
  DUT transaction snapshots produced by the environment monitor/checker.
- Coverage values are categorical outcome labels derived from the actual DUT
  observation at the comparison checkpoint; expected values alone are never
  sampled as if they were DUT observations.
- Every bin represents a planned, legal scenario outcome from the verification
  specification. Gap/deferred items are intentionally not modelled as required
  bins.
- The task goal is the default 100% per group/point (GOAL below).
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

GOAL = 100.0


# FG-ALLOC / FC-ENQ-GATE / CK-ENQ-GATE
FC_ENQ_GATE = CoverGroupDef(
    "FC-ENQ-GATE",
    (
        CoverPointDef(
            "enq_gate_outcome",
            {
                "load_only_alloc": Bin.values("load_only_alloc"),
                "store_only_alloc": Bin.values("store_only_alloc"),
                "mask_valid0_no_alloc": Bin.values("mask_valid0_no_alloc"),
                "mask_needalloc0_no_alloc": Bin.values("mask_needalloc0_no_alloc"),
                "mixed_multilane_alloc": Bin.values("mixed_multilane_alloc"),
            },
            source="enq_gate_outcome",
            description=(
                "[CK-ENQ-GATE] Actual enq lane outcome observed from "
                "io_enq_req_i_valid/io_enq_needAlloc_i and the post-edge public "
                "queue allocation snapshot: load-only or store-only allocation, "
                "valid=0 or needAlloc=0 masked lane with no allocation, and "
                "mixed multi-lane allocation. Covers M-ENQ-GATE-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-ENQ-GATE: dispatch enq gating and branch allocation; "
        "sampled from enq request ports plus public queue allocation state."
    ),
)


# FG-ALLOC / FC-ALLOC-STATUS / CK-ALLOC-STATUS
FC_ALLOC_STATUS = CoverGroupDef(
    "FC-ALLOC-STATUS",
    (
        CoverPointDef(
            "alloc_status_event",
            {
                "ptr_alloc_consistent": Bin.values("ptr_alloc_consistent"),
                "ptr_complete_consistent": Bin.values("ptr_complete_consistent"),
                "empty_full_boundary": Bin.values("empty_full_boundary"),
                "mmio_busy_registered": Bin.values("mmio_busy_registered"),
            },
            source="alloc_status_event",
            description=(
                "[CK-ALLOC-STATUS] Actual public status/pointer observation on "
                "the post-event edge: consistent pointer advance after "
                "allocation or completion, sqEmpty boundary observation, and "
                "registered io_rob_mmioBusy update. Covers M-ALLOC-STATUS-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-ALLOC-STATUS: public queue pointers, empty/full status "
        "and registered rob.mmioBusy; sampled from public status ports."
    ),
)


# FG-LOAD / FC-RAW-QUERY / CK-RAW-QUERY
FC_RAW_QUERY = CoverGroupDef(
    "FC-RAW-QUERY",
    (
        CoverPointDef(
            "raw_query_outcome",
            {
                "accepted_conflict": Bin.values("accepted_conflict"),
                "accepted_noconflict": Bin.values("accepted_noconflict"),
                "revoked_no_consequence": Bin.values("revoked_no_consequence"),
                "backpressured_not_accepted": Bin.values("backpressured_not_accepted"),
            },
            source="raw_query_outcome",
            description=(
                "[CK-RAW-QUERY] Actual rawNukeQuery handshake and attributable "
                "visible outcome observed from req_valid/req_ready, rollback, "
                "mdpTrain and recovery ports: accepted conflict query with "
                "visible consequence, accepted non-conflict query with no "
                "spurious consequence, revoked query, and req_ready=0 query. "
                "Covers M-RAW-QUERY-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-RAW-QUERY: rawNukeQuery acceptance, conflict result and "
        "revoke/backpressure behavior; sampled from query handshake and public "
        "rollback/mdpTrain/recovery outputs."
    ),
)


# FG-LOAD / FC-RAR-QUERY / CK-RAR-QUERY
FC_RAR_QUERY = CoverGroupDef(
    "FC-RAR-QUERY",
    (
        CoverPointDef(
            "rar_query_outcome",
            {
                "same_line_nuke1": Bin.values("same_line_nuke1"),
                "different_line_nuke0": Bin.values("different_line_nuke0"),
                "nc_variant_rule_checked": Bin.values("nc_variant_rule_checked"),
                "revoked_no_nuke": Bin.values("revoked_no_nuke"),
                "backpressured_not_accepted": Bin.values("backpressured_not_accepted"),
            },
            source="rar_query_outcome",
            description=(
                "[CK-RAR-QUERY] Actual rarNukeQuery handshake and response "
                "observed from req_valid/req_ready and resp_valid/resp_nuke: "
                "same-line nuke=1 response, different-line nuke=0 response, "
                "nc variant checked against the independent rule, revoked query "
                "without nuke, and req_ready=0 query not accepted. Covers "
                "M-RAR-QUERY-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-RAR-QUERY: rarNukeQuery acceptance, response and "
        "revoke/backpressure behavior; sampled from query and response ports."
    ),
)


# FG-LOAD / FC-LDIN / CK-LDIN
FC_LDIN = CoverGroupDef(
    "FC-LDIN",
    (
        CoverPointDef(
            "ldin_outcome",
            {
                "normal_identity_attributed": Bin.values("normal_identity_attributed"),
                "nc_route_identity": Bin.values("nc_route_identity"),
                "mmio_route_identity": Bin.values("mmio_route_identity"),
            },
            source="ldin_outcome",
            description=(
                "[CK-LDIN] Actual Valid-only single-cycle ldin submit observed "
                "from io_ldu_ldin_l_valid/payload and the attributable later "
                "public result: normal Load identity attribution, NC bypass "
                "route identity, and MMIO bypass route identity. Covers "
                "M-LDIN-IDENTITY, M-LDIN-NO-READY and M-LDIN-NC-MMIO."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-LDIN: ldin single-cycle submit and subsequent visible "
        "identity routing; sampled from ldin valid/payload and later public "
        "replay/bypass/uncache/exception/status outputs."
    ),
)


# FG-LOAD / FC-REPLAY-OUT / CK-REPLAY-OUT
FC_REPLAY_OUT = CoverGroupDef(
    "FC-REPLAY-OUT",
    (
        CoverPointDef(
            "replay_outcome",
            {
                "single_delivery_payload_matched": Bin.values("single_delivery_payload_matched"),
                "backpressure_hold": Bin.values("backpressure_hold"),
                "backpressure_released_delivery": Bin.values("backpressure_released_delivery"),
                "multilane_distinct": Bin.values("multilane_distinct"),
            },
            source="replay_outcome",
            description=(
                "[CK-REPLAY-OUT] Actual replay valid/ready observation and "
                "payload snapshot: single delivery with payload match, "
                "backpressured hold, delivery completed after backpressure "
                "release, and distinct multi-lane delivery. Covers "
                "M-REPLAY-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-REPLAY-OUT: replay handshake, payload match, "
        "backpressure hold/completion and multi-lane identity; sampled from "
        "io_replay_l_valid/ready and the 40-field payload snapshot."
    ),
)


# FG-LOAD / FC-FORWARD / CK-FORWARD
FC_FORWARD = CoverGroupDef(
    "FC-FORWARD",
    (
        CoverPointDef(
            "forward_outcome",
            {
                "hit_mask_data_matched": Bin.values("hit_mask_data_matched"),
                "miss_no_data": Bin.values("miss_no_data"),
                "invalid_no_false_data": Bin.values("invalid_no_false_data"),
                "kill_no_response": Bin.values("kill_no_response"),
            },
            source="forward_outcome",
            description=(
                "[CK-FORWARD] Actual forward s0/s1/s2 query outcome from "
                "s2Resp forwardMask/forwardData/invalid fields: hit mask and "
                "byte data match, miss without false data, incomplete-store "
                "invalid without false forwarding, and s1Kill without "
                "unauthorized response. Covers M-FORWARD-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-FORWARD: forward hit/miss/invalid/kill results; "
        "sampled from forward s0/s1 requests and the s2Resp payload."
    ),
)


# FG-LOAD / FC-BYPASS / CK-BYPASS
FC_BYPASS = CoverGroupDef(
    "FC-BYPASS",
    (
        CoverPointDef(
            "bypass_outcome",
            {
                "nc_s1_paddr_s2_data": Bin.values("nc_s1_paddr_s2_data"),
                "mmio_response": Bin.values("mmio_response"),
                "multilane_distinct": Bin.values("multilane_distinct"),
                "no_ready_single_cycle": Bin.values("no_ready_single_cycle"),
            },
            source="bypass_outcome",
            description=(
                "[CK-BYPASS] Actual bypass s0Req/s1Resp/s2Resp observation from "
                "real NC or MMIO Load responses: NC s1 paddr and s2 data match, "
                "MMIO response match, multi-lane distinct responses, and "
                "single-cycle s0Req without ready producing one query. Covers "
                "M-BYPASS-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-BYPASS: bypass NC/MMIO response identity and "
        "multi-lane behavior; sampled from bypass s0/s1/s2 ports."
    ),
)


# FG-LOAD / FC-LRQ-ALLOC / CK-LRQ-ALLOC
FC_LRQ_ALLOC = CoverGroupDef(
    "FC-LRQ-ALLOC",
    (
        CoverPointDef(
            "lrq_alloc_outcome",
            {
                "single_index_assign": Bin.values("single_index_assign"),
                "credit_return_observed": Bin.values("credit_return_observed"),
                "multi_unique_indices": Bin.values("multi_unique_indices"),
                "credit_snapshot_observed": Bin.values("credit_snapshot_observed"),
            },
            source="lrq_alloc_outcome",
            description=(
                "[CK-LRQ-ALLOC] Actual lrqAllocIndex and lrqCreditUpdate "
                "observation from the real Load flow: single index assignment "
                "against the ledger, returned credit change, unique multi-lane "
                "indices, and credit snapshot at the boundary. Covers "
                "M-LRQ-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-LRQ-ALLOC: LRQ index assignment and credit update; "
        "sampled from io_lrqAlloc* and io_lrqCreditUpdate* outputs."
    ),
)


# FG-STORE / FC-STA / CK-STA
FC_STA = CoverGroupDef(
    "FC-STA",
    (
        CoverPointDef(
            "sta_outcome",
            {
                "basic_accept": Bin.values("basic_accept"),
                "s2_pair": Bin.values("s2_pair"),
                "s2_no_bleed": Bin.values("s2_no_bleed"),
                "uq_handshake": Bin.values("uq_handshake"),
                "uq_backpressure": Bin.values("uq_backpressure"),
                "sqid_generation_match": Bin.values("sqid_generation_match"),
            },
            source="sta_outcome",
            description=(
                "[CK-STA] Actual STA/S2/UQ observation from storeAddrIn, "
                "storeAddrInRe and unalignQueueReq: basic address accept, "
                "same-lane S2 pairing, no cross-Store S2 bleed, UQ valid&&ready "
                "accept, UQ ready=0 backpressure, and sqIdx generation ledger "
                "match. Covers M-STA-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-STA: Store address, S2 attributes and unaligned queue "
        "handshake; sampled from STA/S2/UQ ports and Store ledger."
    ),
)


# FG-STORE / FC-STD / CK-STD
FC_STD = CoverGroupDef(
    "FC-STD",
    (
        CoverPointDef(
            "std_outcome",
            {
                "data_in_sbuf": Bin.values("data_in_sbuf"),
                "data_in_forward": Bin.values("data_in_forward"),
                "multilane_distinct": Bin.values("multilane_distinct"),
                "identity_flags": Bin.values("identity_flags"),
                "valid_only_no_ready": Bin.values("valid_only_no_ready"),
            },
            source="std_outcome",
            description=(
                "[CK-STD] Actual Valid-only storeDataIn submit observed from "
                "io_std_storeDataIn_l_valid/payload and later public sbuffer or "
                "forward data: data reaches sbuffer, data reaches forward, "
                "multi-lane writes stay distinct, double-flag sqIdx selects the "
                "correct Store generation, and single-cycle valid needs no "
                "ready. Covers M-STD-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-STD: Store data submit and later visibility; sampled "
        "from STD ports and downstream sbuffer/forward payload snapshots."
    ),
)


# FG-STORE / FC-SBUF / CK-SBUF
FC_SBUF = CoverGroupDef(
    "FC-SBUF",
    (
        CoverPointDef(
            "sbuf_outcome",
            {
                "deliver_once_payload_matched": Bin.values("deliver_once_payload_matched"),
                "backpressure_hold": Bin.values("backpressure_hold"),
                "multilane_distinct": Bin.values("multilane_distinct"),
                "flush_no_loss": Bin.values("flush_no_loss"),
            },
            source="sbuf_outcome",
            description=(
                "[CK-SBUF] Actual sbuffer valid/ready observation and payload "
                "snapshot: exactly-once delivery with payload match, backpressure "
                "hold, distinct multi-lane delivery, and no loss across flush "
                "interaction. Covers M-SBUF-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-SBUF: sbuffer delivery, backpressure, multi-lane and "
        "flush interaction; sampled from sbuffer request and flush ports."
    ),
)


# FG-STORE / FC-MDP / CK-MDP
FC_MDP = CoverGroupDef(
    "FC-MDP",
    (
        CoverPointDef(
            "mdp_outcome",
            {
                "trigger_fields_match": Bin.values("trigger_fields_match"),
                "no_spurious_control": Bin.values("no_spurious_control"),
            },
            source="mdp_outcome",
            description=(
                "[CK-MDP] Actual mdpTrain_valid observation: real conflict "
                "trigger with visible FTQ/RVC fields matching the original "
                "Load/Store identity, and no-spurious-trigger negative control. "
                "Covers M-MDP-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-MDP: mdpTrain trigger and visible identity fields; "
        "sampled from io_mdpTrain_valid and payload ports."
    ),
)


# FG-UNCACHE / FC-UC-REQ / CK-UC-REQ
FC_UC_REQ = CoverGroupDef(
    "FC-UC-REQ",
    (
        CoverPointDef(
            "uc_req_outcome",
            {
                "load_req_fields": Bin.values("load_req_fields"),
                "store_req_fields": Bin.values("store_req_fields"),
                "arb_older_wins": Bin.values("arb_older_wins"),
                "arb_tie_store_wins": Bin.values("arb_tie_store_wins"),
                "busy_suppress": Bin.values("busy_suppress"),
                "idresp_no_clear": Bin.values("idresp_no_clear"),
                "resp_clears": Bin.values("resp_clears"),
                "outstanding_nc_idle": Bin.values("outstanding_nc_idle"),
                "response_routed": Bin.values("response_routed"),
                "backpressure_hold": Bin.values("backpressure_hold"),
            },
            source="uc_req_outcome",
            description=(
                "[CK-UC-REQ] Actual shared uncache request/response observation "
                "from io_uncache_req/idResp/resp and pendingstate behavior: Load "
                "or Store request fields, older-branch arbitration, same-ROB "
                "tie selects Store, busy suppress, idResp does not clear, resp "
                "clears to idle, outstanding+nc keeps idle, response routed by "
                "own is2lq, and ready=0 request hold. Covers M-UC-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-UC-REQ: shared uncache arbitration, pendingstate and "
        "response routing; sampled from uncache request/idResp/resp ports."
    ),
)


# FG-UNCACHE / FC-UC-MMIO / CK-UC-MMIO
FC_UC_MMIO = CoverGroupDef(
    "FC-UC-MMIO",
    (
        CoverPointDef(
            "uc_mmio_outcome",
            {
                "mmio_fields": Bin.values("mmio_fields"),
                "mmio_backpressure": Bin.values("mmio_backpressure"),
                "cmo_req": Bin.values("cmo_req"),
                "cmo_req_backpressure": Bin.values("cmo_req_backpressure"),
                "cmo_resp": Bin.values("cmo_resp"),
            },
            source="uc_mmio_outcome",
            description=(
                "[CK-UC-MMIO] Actual mmioStout/cmoOpReq/cmoOpResp handshake "
                "observation and field snapshot: MMIO Store fields, MMIO "
                "backpressure hold, CMO request, CMO request backpressure, and "
                "CMO response paired to its request. Covers M-UC-MMIO-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-UC-MMIO: MMIO writeback and CMO request/response "
        "handshakes; sampled from mmioStout and cmoOpReq/cmoOpResp ports."
    ),
)


# FG-RECOVER / FC-REDIR / CK-REDIR
FC_REDIR = CoverGroupDef(
    "FC-REDIR",
    (
        CoverPointDef(
            "redir_outcome",
            {
                "partial_cancel_no_ghost": Bin.values("partial_cancel_no_ghost"),
                "partial_retain_complete": Bin.values("partial_retain_complete"),
                "rollback_fields_match": Bin.values("rollback_fields_match"),
                "recover_ptr_consistent": Bin.values("recover_ptr_consistent"),
                "retired_store_preserved": Bin.values("retired_store_preserved"),
                "all_cancel": Bin.values("all_cancel"),
                "concurrent_no_ghost": Bin.values("concurrent_no_ghost"),
            },
            source="redir_outcome",
            description=(
                "[CK-REDIR] Actual brqRedirect aftermath observed from "
                "nuke_rollback/nack_rollback, toLsqEnqCtrl recovery pointers and "
                "later completion behavior: partial cancel with no ghost, "
                "unaffected older transactions complete, rollback fields match, "
                "recover pointer is consistent, retired Store side effect "
                "preserved, all in-flight cancelled, and concurrent request "
                "without ghost completion. Covers M-REDIR-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-REDIR: redirect cancellation, rollback outputs and "
        "recovery pointers; sampled from redirect/rollback/recovery ports and "
        "subsequent public completions."
    ),
)


# FG-RECOVER / FC-RESET / CK-RESET
FC_RESET = CoverGroupDef(
    "FC-RESET",
    (
        CoverPointDef(
            "reset_outcome",
            {
                "idle_no_spurious": Bin.values("idle_no_spurious"),
                "idle_pendingstate_idle": Bin.values("idle_pendingstate_idle"),
                "pipeline_no_spurious": Bin.values("pipeline_no_spurious"),
            },
            source="reset_outcome",
            description=(
                "[CK-RESET] Actual reset boundary observation from public outputs "
                "and post-reset legal transactions: reset while idle produces no "
                "spurious output, pendingstate returns idle, and reset with "
                "populated no-reset pipeline produces no spurious valid pulse. "
                "Covers M-RESET-IDLE-* and M-RESET-PIPELINE-NO-SPURIOUS."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-RESET: reset effect on public outputs and post-reset "
        "transactions; sampled around the reset edge and following cycles."
    ),
)


# FG-EXCEPTION / FC-EXC / CK-EXC
FC_EXC = CoverGroupDef(
    "FC-EXC",
    (
        CoverPointDef(
            "exc_outcome",
            {
                "load_fields_match": Bin.values("load_fields_match"),
                "load_no_false": Bin.values("load_no_false"),
                "store_fields_match": Bin.values("store_fields_match"),
                "store_no_false": Bin.values("store_no_false"),
            },
            source="exc_outcome",
            description=(
                "[CK-EXC] Actual ldExceptionInfo/stExceptionInfo valid and "
                "visible-field observation: Load exception fields match, "
                "non-exception Load produces no output, Store exception fields "
                "match, and non-exception Store produces no output. Covers "
                "M-EXC-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-EXC: visible Load/Store exception output and negative "
        "controls; sampled from exception output ports."
    ),
)


# FG-STATUS / FC-HINT-WAKE / CK-HINT-WAKE
FC_HINT_WAKE = CoverGroupDef(
    "FC-HINT-WAKE",
    (
        CoverPointDef(
            "hint_kind",
            {
                "release": Bin.values("release"),
                "load_wakeup": Bin.values("load_wakeup"),
                "l2_hint": Bin.values("l2_hint"),
                "tlb_hint": Bin.values("tlb_hint"),
                "wakeup_lrq": Bin.values("wakeup_lrq"),
            },
            source="hint_kind",
            description=(
                "[CK-HINT-WAKE] Actual hint/wakeup input category observed on "
                "the matching or non-matching control event: release, "
                "loadWakeup, l2_hint, tlb/fast_tlb hint, and wakeupToLRQ."
            ),
        ),
        CoverPointDef(
            "hint_match",
            {
                "match": Bin.values("match"),
                "nomatch": Bin.values("nomatch"),
            },
            source="hint_match",
            description=(
                "[CK-HINT-WAKE] Actual identity match result between the hint "
                "input and the in-flight Load: matching identity with allowed "
                "progress, or non-matching negative control with no effect on "
                "unrelated Loads."
            ),
        ),
    ),
    (
        CrossDef(
            "hint_kind_x_match",
            ("hint_kind", "hint_match"),
            description=(
                "[CK-HINT-WAKE] Every hint category must be exercised with both "
                "matching and non-matching identity controls. Covers "
                "M-HINT-RELEASE-*, M-HINT-WAKEUP-*, M-HINT-L2-*, M-HINT-TLB-* "
                "and M-HINT-WAKEUPLRQ-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-HINT-WAKE: release/loadWakeup/l2/tlb/wakeupToLRQ "
        "consumption and match gating; sampled from hint input ports and "
        "subsequent public replay/uncache/completion behavior."
    ),
)


# FG-STATUS / FC-PERF / CK-PERF
FC_PERF = CoverGroupDef(
    "FC-PERF",
    (
        CoverPointDef(
            "perf_outcome",
            {
                "no_async_clear": Bin.values("no_async_clear"),
                "no_comb_change": Bin.values("no_comb_change"),
            },
            source="perf_outcome",
            description=(
                "[CK-PERF] Actual io_perf_0..38_value observation around reset "
                "and mid-cycle input changes: registered outputs are not "
                "asynchronously cleared by reset, and do not change "
                "combinationally between clock edges. Covers M-PERF-REG-*."
            ),
        ),
    ),
    goal=GOAL,
    description=(
        "Requirement FC-PERF: observed register/no-reset properties of the 39 "
        "perf outputs; sampled from io_perf_0..38_value on clock/reset edges."
    ),
)


# Registry of formal requirement coverage groups (group name == design FC ID).
FORMAL_GROUPS: dict[str, CoverGroupDef] = {
    "FC-ENQ-GATE": FC_ENQ_GATE,
    "FC-ALLOC-STATUS": FC_ALLOC_STATUS,
    "FC-RAW-QUERY": FC_RAW_QUERY,
    "FC-RAR-QUERY": FC_RAR_QUERY,
    "FC-LDIN": FC_LDIN,
    "FC-REPLAY-OUT": FC_REPLAY_OUT,
    "FC-FORWARD": FC_FORWARD,
    "FC-BYPASS": FC_BYPASS,
    "FC-LRQ-ALLOC": FC_LRQ_ALLOC,
    "FC-STA": FC_STA,
    "FC-STD": FC_STD,
    "FC-SBUF": FC_SBUF,
    "FC-MDP": FC_MDP,
    "FC-UC-REQ": FC_UC_REQ,
    "FC-UC-MMIO": FC_UC_MMIO,
    "FC-REDIR": FC_REDIR,
    "FC-RESET": FC_RESET,
    "FC-EXC": FC_EXC,
    "FC-HINT-WAKE": FC_HINT_WAKE,
    "FC-PERF": FC_PERF,
}

# Checkpoint -> requirement coverage group (one checkpoint per FC in the spec).
CK_TO_GROUP: dict[str, str] = {
    "CK-ENQ-GATE": "FC-ENQ-GATE",
    "CK-ALLOC-STATUS": "FC-ALLOC-STATUS",
    "CK-RAW-QUERY": "FC-RAW-QUERY",
    "CK-RAR-QUERY": "FC-RAR-QUERY",
    "CK-LDIN": "FC-LDIN",
    "CK-REPLAY-OUT": "FC-REPLAY-OUT",
    "CK-FORWARD": "FC-FORWARD",
    "CK-BYPASS": "FC-BYPASS",
    "CK-LRQ-ALLOC": "FC-LRQ-ALLOC",
    "CK-STA": "FC-STA",
    "CK-STD": "FC-STD",
    "CK-SBUF": "FC-SBUF",
    "CK-MDP": "FC-MDP",
    "CK-UC-REQ": "FC-UC-REQ",
    "CK-UC-MMIO": "FC-UC-MMIO",
    "CK-REDIR": "FC-REDIR",
    "CK-RESET": "FC-RESET",
    "CK-EXC": "FC-EXC",
    "CK-HINT-WAKE": "FC-HINT-WAKE",
    "CK-PERF": "FC-PERF",
}

# Sample payload fields required by each formal group's coverage points.
SAMPLE_FIELDS: dict[str, tuple[str, ...]] = {
    "FC-ENQ-GATE": ("enq_gate_outcome",),
    "FC-ALLOC-STATUS": ("alloc_status_event",),
    "FC-RAW-QUERY": ("raw_query_outcome",),
    "FC-RAR-QUERY": ("rar_query_outcome",),
    "FC-LDIN": ("ldin_outcome",),
    "FC-REPLAY-OUT": ("replay_outcome",),
    "FC-FORWARD": ("forward_outcome",),
    "FC-BYPASS": ("bypass_outcome",),
    "FC-LRQ-ALLOC": ("lrq_alloc_outcome",),
    "FC-STA": ("sta_outcome",),
    "FC-STD": ("std_outcome",),
    "FC-SBUF": ("sbuf_outcome",),
    "FC-MDP": ("mdp_outcome",),
    "FC-UC-REQ": ("uc_req_outcome",),
    "FC-UC-MMIO": ("uc_mmio_outcome",),
    "FC-REDIR": ("redir_outcome",),
    "FC-RESET": ("reset_outcome",),
    "FC-EXC": ("exc_outcome",),
    "FC-HINT-WAKE": ("hint_kind", "hint_match"),
    "FC-PERF": ("perf_outcome",),
}


# ---------------------------------------------------------------------------
# Canonical instantiated formal coverage groups and sampling entry.
#
# One formal group instance per requirement FC; the instance name matches the
# design FC ID. These use the default capture=True so the run-level functional
# coverage report collects their real hits. The environment monitor/checker
# calls sample_checkpoint() (or LsqWrapperCoverage.sample()) after capturing a
# real DUT snapshot and performing the independent comparison at the
# checkpoint; the value passed is the actual DUT observation, never the
# expected value.
# ---------------------------------------------------------------------------

FC_ENQ_GATE_GROUP = FC_ENQ_GATE.instantiate("LsqWrapper.FC-ENQ-GATE")
FC_ALLOC_STATUS_GROUP = FC_ALLOC_STATUS.instantiate("LsqWrapper.FC-ALLOC-STATUS")
FC_RAW_QUERY_GROUP = FC_RAW_QUERY.instantiate("LsqWrapper.FC-RAW-QUERY")
FC_RAR_QUERY_GROUP = FC_RAR_QUERY.instantiate("LsqWrapper.FC-RAR-QUERY")
FC_LDIN_GROUP = FC_LDIN.instantiate("LsqWrapper.FC-LDIN")
FC_REPLAY_OUT_GROUP = FC_REPLAY_OUT.instantiate("LsqWrapper.FC-REPLAY-OUT")
FC_FORWARD_GROUP = FC_FORWARD.instantiate("LsqWrapper.FC-FORWARD")
FC_BYPASS_GROUP = FC_BYPASS.instantiate("LsqWrapper.FC-BYPASS")
FC_LRQ_ALLOC_GROUP = FC_LRQ_ALLOC.instantiate("LsqWrapper.FC-LRQ-ALLOC")
FC_STA_GROUP = FC_STA.instantiate("LsqWrapper.FC-STA")
FC_STD_GROUP = FC_STD.instantiate("LsqWrapper.FC-STD")
FC_SBUF_GROUP = FC_SBUF.instantiate("LsqWrapper.FC-SBUF")
FC_MDP_GROUP = FC_MDP.instantiate("LsqWrapper.FC-MDP")
FC_UC_REQ_GROUP = FC_UC_REQ.instantiate("LsqWrapper.FC-UC-REQ")
FC_UC_MMIO_GROUP = FC_UC_MMIO.instantiate("LsqWrapper.FC-UC-MMIO")
FC_REDIR_GROUP = FC_REDIR.instantiate("LsqWrapper.FC-REDIR")
FC_RESET_GROUP = FC_RESET.instantiate("LsqWrapper.FC-RESET")
FC_EXC_GROUP = FC_EXC.instantiate("LsqWrapper.FC-EXC")
FC_HINT_WAKE_GROUP = FC_HINT_WAKE.instantiate("LsqWrapper.FC-HINT-WAKE")
FC_PERF_GROUP = FC_PERF.instantiate("LsqWrapper.FC-PERF")

FORMAL_GROUP_INSTANCES: dict[str, Any] = {
    "FC-ENQ-GATE": FC_ENQ_GATE_GROUP,
    "FC-ALLOC-STATUS": FC_ALLOC_STATUS_GROUP,
    "FC-RAW-QUERY": FC_RAW_QUERY_GROUP,
    "FC-RAR-QUERY": FC_RAR_QUERY_GROUP,
    "FC-LDIN": FC_LDIN_GROUP,
    "FC-REPLAY-OUT": FC_REPLAY_OUT_GROUP,
    "FC-FORWARD": FC_FORWARD_GROUP,
    "FC-BYPASS": FC_BYPASS_GROUP,
    "FC-LRQ-ALLOC": FC_LRQ_ALLOC_GROUP,
    "FC-STA": FC_STA_GROUP,
    "FC-STD": FC_STD_GROUP,
    "FC-SBUF": FC_SBUF_GROUP,
    "FC-MDP": FC_MDP_GROUP,
    "FC-UC-REQ": FC_UC_REQ_GROUP,
    "FC-UC-MMIO": FC_UC_MMIO_GROUP,
    "FC-REDIR": FC_REDIR_GROUP,
    "FC-RESET": FC_RESET_GROUP,
    "FC-EXC": FC_EXC_GROUP,
    "FC-HINT-WAKE": FC_HINT_WAKE_GROUP,
    "FC-PERF": FC_PERF_GROUP,
}


def _sample_payload(
    checkpoint: str,
    value: Any,
    fields: Mapping[str, Any],
) -> dict[str, Any]:
    """Build the point-source mapping for one checkpoint sample."""
    group_name = CK_TO_GROUP[checkpoint]
    expected = SAMPLE_FIELDS[group_name]
    if value is not None:
        if isinstance(value, Mapping):
            return {field: value[field] for field in expected}
        if len(expected) == 1 and not fields:
            return {expected[0]: value}
        raise ValueError(
            f"checkpoint {checkpoint} requires fields {expected}; "
            "pass a mapping or keyword fields"
        )
    return {field: fields[field] for field in expected}


def sample_checkpoint(
    checkpoint: str,
    value: Any = None,
    *,
    metadata: Mapping[str, Any] | None = None,
    **fields: Any,
):
    """Sampling entry for the formal coverage groups.

    Call this from the environment monitor/checker after capturing the real
    DUT snapshot and performing the independent comparison at `checkpoint`.
    `value` must describe the actual DUT observation, not the expected value.

    For single-point groups pass one categorical value positionally or via a
    keyword named after the point. For FC-HINT-WAKE pass both hint_kind and
    hint_match as keywords (or a mapping as value).
    """
    payload = _sample_payload(checkpoint, value, fields)
    group_name = CK_TO_GROUP[checkpoint]
    if group_name == "FC-ENQ-GATE":
        return FC_ENQ_GATE_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-ALLOC-STATUS":
        return FC_ALLOC_STATUS_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-RAW-QUERY":
        return FC_RAW_QUERY_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-RAR-QUERY":
        return FC_RAR_QUERY_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-LDIN":
        return FC_LDIN_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-REPLAY-OUT":
        return FC_REPLAY_OUT_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-FORWARD":
        return FC_FORWARD_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-BYPASS":
        return FC_BYPASS_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-LRQ-ALLOC":
        return FC_LRQ_ALLOC_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-STA":
        return FC_STA_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-STD":
        return FC_STD_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-SBUF":
        return FC_SBUF_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-MDP":
        return FC_MDP_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-UC-REQ":
        return FC_UC_REQ_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-UC-MMIO":
        return FC_UC_MMIO_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-REDIR":
        return FC_REDIR_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-RESET":
        return FC_RESET_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-EXC":
        return FC_EXC_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-HINT-WAKE":
        return FC_HINT_WAKE_GROUP.sample(payload, metadata=metadata)
    if group_name == "FC-PERF":
        return FC_PERF_GROUP.sample(payload, metadata=metadata)
    raise KeyError(f"no formal coverage group for checkpoint {checkpoint}")


class LsqWrapperCoverage:
    """Facade over the canonical formal coverage groups and sampling entry.

    The environment monitor/checker calls sample() after it has captured the
    real DUT snapshot and performed the independent comparison for the
    checkpoint. The categorical value passed here describes the actual DUT
    observation (not the expected value).
    """

    def __init__(self) -> None:
        self.groups = dict(FORMAL_GROUP_INSTANCES)

    def sample(
        self,
        checkpoint: str,
        value: Any = None,
        *,
        metadata: Mapping[str, Any] | None = None,
        **fields: Any,
    ):
        """Sample the formal coverage point(s) associated with a checkpoint."""
        return sample_checkpoint(checkpoint, value, metadata=metadata, **fields)

    def report(self) -> dict[str, dict[str, Any]]:
        """Return per-group coverage reports for local inspection/assertions."""
        return {name: group.report() for name, group in self.groups.items()}
