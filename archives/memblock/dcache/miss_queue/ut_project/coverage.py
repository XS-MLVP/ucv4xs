"""MissQueue functional coverage model (behavior-group level groups).

Derived from the structured contracts in:
  * ut_project/docs/spec/design/MissQueue.md (15 behavior_groups, 24 requirements,
    30 checkpoints C-*)
  * ut_project/docs/spec/verification/MissQueue.md (behavior_matrix, S-* scenarios)

Every formal CoverGroupDef maps one behavior group to its requirements, exact
checkpoint IDs, scenarios and observation object.  Cover point descriptions carry the
checkpoint ID(s) and scenario ID(s) so a functional-coverage hit can be traced back
to the contract entry it was designed for.

Sampling contract (wired in the coverage-point implementation stage):
  * Pin-observed groups bind directly with bind(trigger=RisingEdge(clock),
    fields={...}, strategy="auto") and are attached to Execution(coverage=[group]).
  * Transaction-observed groups receive monitor snapshots through sample() in the
    single consumer path that also performs the independent comparison.
Each group uses exactly one sampling style.
"""

from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Execution, RisingEdge

__all__ = [
    "REQ_HANDSHAKE_COVERAGE",
    "ALLOC_COVERAGE",
    "ACQUIRE_COVERAGE",
    "MERGE_COVERAGE",
    "STORE_AMO_COVERAGE",
    "REFILL_INSTALL_COVERAGE",
    "REFILL_ERROR_FINISH_COVERAGE",
    "RELEASE_REUSE_COVERAGE",
    "PROBE_REPLACE_COVERAGE",
    "CMO_COVERAGE",
    "STORE_FLAG_COVERAGE",
    "RESET_CANCEL_COVERAGE",
    "STORE_BLOCK_COVERAGE",
    "CAPACITY_OCCUPY_COVERAGE",
    "OOS_BYPASS_COVERAGE",
    "COVERAGE_GROUPS",
    "BEHAVIOR_GROUP_TRACE",
    "CHECKPOINT_GROUPS",
]


# ---------------------------------------------------------------------------
# G-REQ-HANDSHAKE -> miss_queue.req_handshake
# Observations: io_queryMQ_<0..3>_ready, req_valid, io_resp_<1..3>_handled/id.
# ---------------------------------------------------------------------------
REQ_HANDSHAKE_COVERAGE = CoverGroupDef(
    "req_handshake",
    (
        CoverPointDef(
            "req_ready_outcome",
            {"not_ready": Bin.values(0), "ready": Bin.values(1)},
            description=(
                "C-IF-READY | S-IF-READY-BASIC, S-IF-READY-PORT0-INDIRECT | "
                "query port ready sampled on the same rising edge as req_valid"
            ),
        ),
        CoverPointDef(
            "req_port",
            {
                "port0_mainpipe": Bin.values(0),
                "port1_loadpipe": Bin.values(1),
                "port2_loadpipe": Bin.values(2),
                "port3_loadpipe": Bin.values(3),
            },
            description="C-IF-READY | S-IF-READY-BASIC | per-port acceptance boundary",
        ),
        CoverPointDef(
            "resp_handled",
            {"not_handled": Bin.values(0), "handled": Bin.values(1)},
            description=(
                "C-IF-READY | S-IF-READY-BASIC | io_resp_<1..3>_handled on accept; "
                "port0 handled is an unexported observation gap"
            ),
        ),
        CoverPointDef(
            "wbq_block_boundary",
            {"unblocked": Bin.values(0), "blocked": Bin.values(1)},
            description=(
                "C-WBQ-BLOCK | S-WBQ-BLOCK-CONTRACT | wbq_block_miss_req control pair; "
                "legal producer domain open"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "port_x_ready",
            ("req_port", "req_ready_outcome"),
            description=(
                "C-IF-READY | S-IF-READY-BASIC | per-port valid=0/1 ready boundary cross"
            ),
        ),
    ),
    description=(
        "G-REQ-HANDSHAKE (MQ-IF-READY, MQ-WBQ-BLOCK) | "
        "C-IF-READY, C-WBQ-BLOCK | observe io_queryMQ_*_ready and io_resp_<1..3>"
    ),
)


# ---------------------------------------------------------------------------
# G-ALLOC -> miss_queue.alloc
# Observations: io_mem_acquire_bits_source, io_resp_<1..3>_id, io_full (auxiliary).
# ---------------------------------------------------------------------------
ALLOC_COVERAGE = CoverGroupDef(
    "alloc",
    (
        CoverPointDef(
            "alloc_mode",
            {
                "single": Bin.values(0),
                "consecutive": Bin.values(1),
                "same_cycle": Bin.values(2),
                "after_free": Bin.values(3),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-ALLOC, C-ALLOC-SLOT | S-ALLOC-SINGLE, S-ALLOC-CONSEC-MULTI, "
                "S-ALLOC-SAME-CYCLE, S-ALLOC-LOWEST-AFTER-FREE"
            ),
        ),
        CoverPointDef(
            "alloc_slot",
            {
                "slot0": Bin.values(0),
                "slot1": Bin.values(1),
                "slot_mid": Bin.values(2),
                "slot_high": Bin.values(3),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-ALLOC, C-ALLOC-SLOT | S-ALLOC-SINGLE, S-ALLOC-CONSEC-MULTI, "
                "S-ALLOC-SAME-CYCLE | lowest-free bitmap model evidence"
            ),
        ),
        CoverPointDef(
            "alloc_accept",
            {"rejected": Bin.values(0), "accepted": Bin.values(1)},
            description=(
                "C-ALLOC | S-ALLOC-SINGLE | accepted leader allocates one entry; "
                "rejected/cancelled request must not allocate"
            ),
        ),
    ),
    description=(
        "G-ALLOC (MQ-ALLOC) | C-ALLOC, C-ALLOC-SLOT | "
        "observe Acquire source / resp id and independent bitmap model"
    ),
)


# ---------------------------------------------------------------------------
# G-ACQUIRE -> miss_queue.acquire
# Observations: io_mem_acquire_<ch>_valid/bits_*, io_mem_finish channel pairing.
# ---------------------------------------------------------------------------
ACQUIRE_COVERAGE = CoverGroupDef(
    "acquire",
    (
        CoverPointDef(
            "acquire_req_kind",
            {
                "load": Bin.values(0),
                "store_partial": Bin.values(1),
                "store_full": Bin.values(2),
                "amo": Bin.values(3),
            },
            description=(
                "C-ACQUIRE-FIELDS | S-ACQ-FIELDS-LOAD, S-ACQ-FIELDS-STORE-AMO | "
                "opcode/param/size/source/user fields"
            ),
        ),
        CoverPointDef(
            "acquire_handshake",
            {"backpressured_hold": Bin.values(0), "completed": Bin.values(1)},
            description=(
                "C-ACQUIRE-FIELDS | S-ACQ-BACKPRESSURE | valid held while ready=0, "
                "one handshake on rising edge"
            ),
        ),
        CoverPointDef(
            "acquire_dup_window",
            {"first_acquire": Bin.values(0), "post_acquire_hold": Bin.values(1)},
            description=(
                "C-ACQUIRE-NO-DUP | S-ACQ-NO-DUP | one Acquire per MSHR id "
                "before release, no replay"
            ),
        ),
        CoverPointDef(
            "acquire_channel",
            {"channel0": Bin.values(0), "channel1": Bin.values(1)},
            description=(
                "C-CHANNEL | S-CHANNEL-PAIR | addr[6] channel selection pair"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "req_kind_x_channel",
            ("acquire_req_kind", "acquire_channel"),
            description=(
                "C-ACQUIRE-FIELDS, C-CHANNEL | S-ACQ-FIELDS-LOAD, "
                "S-ACQ-FIELDS-STORE-AMO, S-CHANNEL-PAIR | request kind x addr[6] channel"
            ),
        ),
    ),
    description=(
        "G-ACQUIRE (MQ-ACQUIRE, MQ-CHANNEL) | C-ACQUIRE-FIELDS, C-ACQUIRE-NO-DUP, "
        "C-CHANNEL | observe io_mem_acquire_<0/1>_valid/bits_*"
    ),
)


# ---------------------------------------------------------------------------
# G-MERGE -> miss_queue.merge
# Observations: io_resp_<1..3>_handled/id, no second Acquire/entry.
# ---------------------------------------------------------------------------
MERGE_COVERAGE = CoverGroupDef(
    "merge",
    (
        CoverPointDef(
            "merge_hit_kind",
            {"load_hit": Bin.values(0), "store_hit": Bin.values(1),
             "not_applicable": Bin.ignore(Bin.values(99))},
            description=(
                "C-MERGE-HIT | S-MERGE-LOAD-HIT, S-MERGE-STORE-HIT, "
                "S-MERGE-PORT0-INDIRECT | same block+alias inside window"
            ),
        ),
        CoverPointDef(
            "merge_miss_kind",
            {
                "alias_miss": Bin.values(0),
                "block_miss": Bin.values(1),
                "amo_nomerge": Bin.values(2),
                "window_closed": Bin.values(3),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-MERGE-MISS | S-MERGE-ALIAS-MISS, S-MERGE-BLOCK-MISS, "
                "S-MERGE-AMO-NOMERGE, S-MERGE-WINDOW-CLOSED"
            ),
        ),
        CoverPointDef(
            "merge_multi_kind",
            {
                "leader_follower": Bin.values(0),
                "incompatible_nomerge": Bin.values(1),
                "port0_accounting": Bin.values(2),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-MERGE-MULTI | S-MULTI-LEADER-FOLLOWER, "
                "S-MULTI-INCOMPATIBLE-NOMERGE, S-MULTI-PORT0-ACCT"
            ),
        ),
    ),
    description=(
        "G-MERGE (MQ-MERGE, MQ-MERGE-MULTI) | C-MERGE-HIT, C-MERGE-MISS, "
        "C-MERGE-MULTI | observe handled/id and absence of extra entry/Acquire"
    ),
)


# ---------------------------------------------------------------------------
# G-STORE-AMO -> miss_queue.store_amo
# Observations: io_mem_acquire bits, io_refill_info store data/mask,
# io_main_pipe_req bits_*.
# ---------------------------------------------------------------------------
STORE_AMO_COVERAGE = CoverGroupDef(
    "store_amo",
    (
        CoverPointDef(
            "store_perm_kind",
            {
                "full_overwrite_perm": Bin.values(0),
                "partial_block": Bin.values(1),
                "coh_pair_change": Bin.values(2),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-STORE-PERM | S-STORE-PERM-FULL, S-STORE-PERM-PARTIAL, "
                "S-STORE-PERM-COH-PAIR"
            ),
        ),
        CoverPointDef(
            "store_data_kind",
            {
                "single_partial": Bin.values(0),
                "full_mask": Bin.values(1),
                "cross_beat": Bin.values(2),
                "second_merge": Bin.values(3),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-STORE-DATA-MERGE, C-STORE-DATA-SECOND | S-STORE-DATA-SINGLE, "
                "S-STORE-DATA-FULL-MASK, S-STORE-DATA-CROSS-BEAT, "
                "S-STORE-DATA-SECOND-MERGE | 64B independent line model"
            ),
        ),
        CoverPointDef(
            "amo_btot_kind",
            {"amo_fields": Bin.values(0), "btot_way": Bin.values(1),
             "not_applicable": Bin.ignore(Bin.values(99))},
            description=(
                "C-AMO-FIELDS, C-BTOT-WAY | S-AMO-FIELDS, S-BTOT-WAY | "
                "fields passed to io_main_pipe_req; occupy_fail out of domain"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "perm_x_data",
            ("store_perm_kind", "store_data_kind"),
            include=(
                ("full_overwrite_perm", "full_mask"),
                ("partial_block", "single_partial"),
                ("partial_block", "cross_beat"),
                ("partial_block", "second_merge"),
            ),
            description=(
                "C-STORE-PERM, C-STORE-DATA-MERGE, C-STORE-DATA-SECOND | "
                "S-STORE-PERM-FULL, S-STORE-PERM-PARTIAL, S-STORE-DATA-SINGLE, "
                "S-STORE-DATA-FULL-MASK, S-STORE-DATA-CROSS-BEAT, "
                "S-STORE-DATA-SECOND-MERGE | store permission x data merge mode"
            ),
        ),
    ),
    description=(
        "G-STORE-AMO (MQ-STORE-PERM, MQ-STORE-DATA, MQ-AMO-BTOT) | "
        "C-STORE-PERM, C-STORE-DATA-MERGE, C-STORE-DATA-SECOND, C-AMO-FIELDS, "
        "C-BTOT-WAY | observe Acquire/refill_info/MainPipe install fields"
    ),
)


# ---------------------------------------------------------------------------
# G-REFILL-INSTALL -> miss_queue.refill_install
# Observations: two 32B GrantData beats, io_main_pipe_req, io_refill_info.
# ---------------------------------------------------------------------------
REFILL_INSTALL_COVERAGE = CoverGroupDef(
    "refill_install",
    (
        CoverPointDef(
            "refill_behaviour",
            {
                "two_beat_assembly": Bin.values(0),
                "backpressure": Bin.values(1),
                "incomplete_hold": Bin.values(2),
                "replay": Bin.values(3),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-REFILL-ASSEMBLY, C-REFILL-REPLAY | S-REFILL-ASSEMBLY, "
                "S-REFILL-BACKPRESSURE, S-REFILL-INCOMPLETE-HOLD, S-REFILL-REPLAY"
            ),
        ),
        CoverPointDef(
            "refill_info_outcome",
            {
                "hit": Bin.values(0),
                "s2_miss": Bin.values(1),
                "not_last_beat": Bin.values(2),
                "invalid_entry": Bin.values(3),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-REFILL-INFO | S-REFILL-INFO-HIT, S-REFILL-INFO-NEGATIVE | "
                "positive s2 hit and three negative controls"
            ),
        ),
        CoverPointDef(
            "refill_info_field",
            {
                "store_data": Bin.values(0),
                "store_mask_all_ones": Bin.values(1),
                "miss_param": Bin.values(2),
                "error_bits": Bin.values(3),
                "refill_latency_zero": Bin.values(4),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-REFILL-INFO, C-REFILL-ASSEMBLY | S-REFILL-ASSEMBLY, "
                "S-REFILL-INFO-HIT | non-prefetch refill_latency=0"
            ),
        ),
    ),
    description=(
        "G-REFILL-INSTALL (MQ-REFILL, MQ-REFILL-INFO) | C-REFILL-ASSEMBLY, "
        "C-REFILL-REPLAY, C-REFILL-INFO | observe grant beats, main_pipe_req "
        "and refill_info"
    ),
)


# ---------------------------------------------------------------------------
# G-REFILL-ERROR-FINISH -> miss_queue.refill_error_finish
# Observations: io_refill_info error bits, io_mem_finish valid/bits_sink.
# ---------------------------------------------------------------------------
REFILL_ERROR_FINISH_COVERAGE = CoverGroupDef(
    "refill_error_finish",
    (
        CoverPointDef(
            "refill_error_kind",
            {
                "denied": Bin.values(0),
                "corrupt": Bin.values(1),
                "or_combo": Bin.values(2),
                "nodata_grant": Bin.values(3),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-REFILL-ERROR | S-REFILL-ERR-DENIED, S-REFILL-ERR-CORRUPT, "
                "S-REFILL-ERR-OR-COMBO, S-REFILL-ERR-NODATA-GRANT"
            ),
        ),
        CoverPointDef(
            "finish_outcome",
            {
                "sink_same_channel": Bin.values(0),
                "backpressure": Bin.values(1),
                "single_finish": Bin.values(2),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-FINISH | S-FINISH-SINK-SAME-CHANNEL, S-FINISH-BACKPRESSURE, "
                "S-FINISH-ONCE"
            ),
        ),
        CoverPointDef(
            "finish_channel",
            {"channel0": Bin.values(0), "channel1": Bin.values(1),
             "not_applicable": Bin.ignore(Bin.values(99))},
            description="C-CHANNEL, C-FINISH | S-FINISH-SINK-SAME-CHANNEL | same channel as Acquire",
        ),
    ),
    crosses=(
        CrossDef(
            "error_x_finish_channel",
            ("refill_error_kind", "finish_channel"),
            description=(
                "C-REFILL-ERROR, C-FINISH | S-REFILL-ERR-*, S-FINISH-SINK-SAME-CHANNEL, "
                "S-FINISH-BACKPRESSURE, S-FINISH-ONCE | error kind x Finish channel"
            ),
        ),
    ),
    description=(
        "G-REFILL-ERROR-FINISH (MQ-REFILL-ERROR, MQ-FINISH) | C-REFILL-ERROR, "
        "C-FINISH | observe error accumulation and Finish sink/channel"
    ),
)


# ---------------------------------------------------------------------------
# G-RELEASE-REUSE -> miss_queue.release_reuse
# Observations: later id allocation, Acquire source, io_main_pipe_req miss_id,
# absence of stale outputs, io_full (auxiliary).
# ---------------------------------------------------------------------------
RELEASE_REUSE_COVERAGE = CoverGroupDef(
    "release_reuse",
    (
        CoverPointDef(
            "release_control",
            {
                "finish_only": Bin.values(0),
                "ack_miss_queue_only": Bin.values(1),
                "s3_refill_resp_only": Bin.values(2),
                "subset_combo": Bin.values(3),
                "amo_vs_non_amo": Bin.values(4),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-RELEASE | S-RELEASE-SUBSET-COMBOS, S-RELEASE-AMO-VS-NONAMO | "
                "release conditions open: preserve paired observations"
            ),
        ),
        CoverPointDef(
            "reuse_outcome",
            {
                "consensus_release": Bin.values(0),
                "all_free_id0": Bin.values(1),
                "middle_slot_reuse": Bin.values(2),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-REUSE, C-ALLOC-SLOT | S-REUSE-CONSENSUS-RELEASE, "
                "S-REUSE-ALL-FREE-ID0, S-ALLOC-LOWEST-AFTER-FREE"
            ),
        ),
        CoverPointDef(
            "release_state",
            {"in_flight": Bin.values(0), "released": Bin.values(1),
             "not_applicable": Bin.ignore(Bin.values(99))},
            description="C-REUSE | S-REUSE-CONSENSUS-RELEASE | no stale output after release",
        ),
    ),
    description=(
        "G-RELEASE-REUSE (MQ-RELEASE, MQ-REUSE) | C-RELEASE, C-REUSE | "
        "observe later allocation identity and absence of stale transaction output"
    ),
)


# ---------------------------------------------------------------------------
# G-PROBE-REPLACE -> miss_queue.probe_replace
# Observations: io_probe_block, io_replace_block.
# ---------------------------------------------------------------------------
PROBE_REPLACE_COVERAGE = CoverGroupDef(
    "probe_replace",
    (
        CoverPointDef(
            "probe_replace_case",
            {
                "before_first_beat": Bin.values(0),
                "after_first_beat": Bin.values(1),
                "in_pipe_reg": Bin.values(2),
                "alias_mismatch": Bin.values(3),
                "block_mismatch": Bin.values(4),
            },
            description=(
                "C-PROBE-REPLACE | S-PROBE-REPLACE-CONFLICT | contract conflict open; "
                "record paired observations, not an RTL-derived oracle"
            ),
        ),
        CoverPointDef(
            "probe_block_out",
            {"deasserted": Bin.values(0), "asserted": Bin.values(1)},
            description="C-PROBE-REPLACE | S-PROBE-REPLACE-CONFLICT | io_probe_block snapshot",
        ),
        CoverPointDef(
            "replace_block_out",
            {"deasserted": Bin.values(0), "asserted": Bin.values(1)},
            description="C-PROBE-REPLACE | S-PROBE-REPLACE-CONFLICT | io_replace_block snapshot",
        ),
    ),
    description=(
        "G-PROBE-REPLACE (MQ-PROBE-REPLACE) | C-PROBE-REPLACE | "
        "observe io_probe_block and io_replace_block across entry/pipe_reg phases"
    ),
)


# ---------------------------------------------------------------------------
# G-CMO -> miss_queue.cmo
# Observations: io_cmo_req_ready/valid, io_mem_acquire_<ch> fields, CBOAck on
# io_mem_grant, io_cmo_resp_valid/denied/corrupt.
# ---------------------------------------------------------------------------
CMO_COVERAGE = CoverGroupDef(
    "cmo",
    (
        CoverPointDef(
            "cmo_opcode",
            {"clean": Bin.values(0), "flush": Bin.values(1), "inval": Bin.values(2)},
            description=(
                "C-CMO | S-CMO-OPCODES | cbo.clean/flush/inval maps to A-channel "
                "opcode 12/13/14"
            ),
        ),
        CoverPointDef(
            "cmo_channel",
            {"channel0": Bin.values(0), "channel1": Bin.values(1)},
            description="C-CMO | S-CMO-CHANNEL-PAIR | address[6] selects L2 channel",
        ),
        CoverPointDef(
            "cmo_ack_error",
            {
                "none": Bin.values(0),
                "denied": Bin.values(1),
                "corrupt": Bin.values(2),
                "both": Bin.values(3),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-CMO | S-CMO-ACK-ERROR | CBOAck denied/corrupt propagated to "
                "io_cmo_resp"
            ),
        ),
        CoverPointDef(
            "cmo_backpressure_kind",
            {"a_channel_bp": Bin.values(0), "resp_bp": Bin.values(1), "serial_reject": Bin.values(2),
             "not_applicable": Bin.ignore(Bin.values(99))},
            description=(
                "C-CMO | S-CMO-BACKPRESSURE | single-transaction serial FSM and "
                "valid hold under backpressure"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "opcode_x_channel",
            ("cmo_opcode", "cmo_channel"),
            description=(
                "C-CMO | S-CMO-OPCODES, S-CMO-CHANNEL-PAIR | opcode 0/1/2 x "
                "address[6] channel"
            ),
        ),
    ),
    description=(
        "G-CMO (MQ-CMO) | C-CMO | observe CMO request/A-channel/CBOAck/response "
        "serial flow"
    ),
)


# ---------------------------------------------------------------------------
# G-STORE-FLAG -> miss_queue.store_flag
# Observations: io_mshr_store_empty per cycle and independent store-inflight count.
# ---------------------------------------------------------------------------
STORE_FLAG_COVERAGE = CoverGroupDef(
    "store_flag",
    (
        CoverPointDef(
            "store_flag_value",
            {"empty": Bin.values(0), "busy": Bin.values(1),
             "not_applicable": Bin.ignore(Bin.values(99))},
            description=(
                "C-STORE-FLAG | S-STORE-FLAG-BASIC | io_mshr_store_empty sampled "
                "on every rising edge"
            ),
        ),
        CoverPointDef(
            "store_flag_transition",
            {
                "empty_to_busy": Bin.values(0),
                "busy_to_empty": Bin.values(1),
                "load_no_change": Bin.values(2),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-STORE-FLAG | S-STORE-FLAG-BASIC, S-STORE-FLAG-MULTI-RELEASE | "
                "1->0->1 transition paired with independent in-flight count"
            ),
        ),
        CoverPointDef(
            "store_flag_edge",
            {
                "pipe_reg_accept": Bin.values(0),
                "entry_after_pipe": Bin.values(1),
                "multi_release_first": Bin.values(2),
                "multi_release_last": Bin.values(3),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-STORE-FLAG | S-STORE-FLAG-PIPE-REG, S-STORE-FLAG-MULTI-RELEASE | "
                "pipe_reg inclusion is inferred/open"
            ),
        ),
    ),
    description=(
        "G-STORE-FLAG (MQ-STORE-FLAG) | C-STORE-FLAG | observe io_mshr_store_empty "
        "against accepted/released store history"
    ),
)


# ---------------------------------------------------------------------------
# G-RESET-CANCEL -> miss_queue.reset_cancel
# Observations: reset/在途 outputs, cancel request boundary; contract open.
# ---------------------------------------------------------------------------
RESET_CANCEL_COVERAGE = CoverGroupDef(
    "reset_cancel",
    (
        CoverPointDef(
            "reset_cancel_case",
            {
                "reset_inflight_entry": Bin.values(0),
                "reset_pipe_reg": Bin.values(1),
                "reset_cmo": Bin.values(2),
                "cancel_idle": Bin.values(3),
                "cancel_with_owner": Bin.values(4),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-RESET | S-RESET-INFLIGHT, S-CANCEL-REQUEST | MQ-RESET open; "
                "record before/after snapshots without a single-sided oracle"
            ),
        ),
        CoverPointDef(
            "reset_contract_state",
            {"observed_open": Bin.values(0),
             # derive mode has no confirmed reset/cancel contract; this state
             # cannot be reached honestly and stays excluded from the goal.
             "contract_confirmed": Bin.ignore(Bin.values(1))},
            description="C-RESET | S-RESET-INFLIGHT | keep open residual until contract is confirmed",
        ),
    ),
    description=(
        "G-RESET-CANCEL (MQ-RESET) | C-RESET | observe reset/cancel boundary and "
        "in-flight terminal state; basis open"
    ),
)


# ---------------------------------------------------------------------------
# G-STORE-BLOCK -> miss_queue.store_block
# Observations: io_store_block_block for matching/mismatching block requests.
# ---------------------------------------------------------------------------
STORE_BLOCK_COVERAGE = CoverGroupDef(
    "store_block",
    (
        CoverPointDef(
            "store_block_case",
            {
                "block_match": Bin.values(0),
                "block_match_diff_alias": Bin.values(1),
                "block_mismatch": Bin.values(2),
                "pipe_reg_match": Bin.values(3),
            },
            description=(
                "C-STORE-BLOCK | S-STORE-BLOCK-CONTRACT | contract open; record "
                "block-address match observations"
            ),
        ),
        CoverPointDef(
            "store_block_out",
            {"deasserted": Bin.values(0), "asserted": Bin.values(1)},
            description="C-STORE-BLOCK | S-STORE-BLOCK-CONTRACT | io_store_block_block snapshot",
        ),
    ),
    description=(
        "G-STORE-BLOCK (MQ-STORE-BLOCK) | C-STORE-BLOCK | observe io_store_block_block "
        "with entry/pipe_reg block occupancy; contract open"
    ),
)


# ---------------------------------------------------------------------------
# G-CAPACITY-OCCUPY -> miss_queue.capacity_occupy
# Observations: io_full, io_btot_ways_for_set, io_occupy_fail, occupy sets.
# ---------------------------------------------------------------------------
CAPACITY_OCCUPY_COVERAGE = CoverGroupDef(
    "capacity_occupy",
    (
        CoverPointDef(
            "full_boundary",
            {
                "not_full": Bin.values(0),
                "alloc_boundary": Bin.values(1),
                "full_16": Bin.values(2),
                "after_release": Bin.values(3),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-FULL | S-FULL-16-CONTRACT | MQ-FULL open; observe 16-entry "
                "occupancy boundary without independent oracle"
            ),
        ),
        CoverPointDef(
            "occupy_case",
            {
                "btot_entry": Bin.values(0),
                "btot_pipe_reg": Bin.values(1),
                "occupy_set_present": Bin.values(2),
                "not_applicable": Bin.ignore(Bin.values(99)),
            },
            description=(
                "C-OCCUPY | S-OCCUPY-OUT-OF-DOMAIN | out of domain, record "
                "io_evict_set/io_occupy_set relationship only"
            ),
        ),
        CoverPointDef(
            "occupy_fail_out",
            {"not_failed": Bin.values(0), "failed": Bin.values(1),
             "not_applicable": Bin.ignore(Bin.values(99))},
            description="C-OCCUPY | S-OCCUPY-OUT-OF-DOMAIN | io_occupy_fail recorded only",
        ),
    ),
    description=(
        "G-CAPACITY-OCCUPY (MQ-FULL, MQ-OCCUPY) | C-FULL, C-OCCUPY | "
        "observe io_full and BtoT occupy outputs; occupy_fail delegated to DCache top"
    ),
)


# ---------------------------------------------------------------------------
# G-OOS-BYPASS -> miss_queue.oos_bypass
# Observations: out-of-scope bypass outputs monitored only, never a PASS oracle.
# ---------------------------------------------------------------------------
OOS_BYPASS_COVERAGE = CoverGroupDef(
    "oos_bypass",
    (
        CoverPointDef(
            "oos_bypass_group",
            {
                "spec_query": Bin.values(0),
                "spec_fabric": Bin.values(1),
                "forward": Bin.values(2),
                "forward_stdata": Bin.values(3),
                "l2_hint": Bin.values(4),
                "wfi": Bin.values(5),
                "l2_pf_store_only": Bin.values(6),
                "prefetch_stat": Bin.values(7),
                "perf": Bin.values(8),
            },
            description=(
                "C-OOS-IDLE | S-OOS-IDLE-MONITOR | out-of-domain bypass ports held "
                "at neutral/idle values during main-path scenarios"
            ),
        ),
        CoverPointDef(
            "oos_monitor_scope",
            {"monitored_only": Bin.values(0), "main_path_observed": Bin.values(1)},
            description=(
                "C-OOS-IDLE | S-OOS-IDLE-MONITOR | monitor bypass outputs only; "
                "no functional PASS claim from these ports"
            ),
        ),
    ),
    description=(
        "G-OOS-BYPASS (MQ-OOS-IDLE) | C-OOS-IDLE | observe only neutral bypass "
        "values and main-path side effects; out-of-domain"
    ),
)


# Canonical instance name -> CoverGroupDef (each formal group sampled one way).
COVERAGE_GROUPS = {
    "miss_queue.req_handshake": REQ_HANDSHAKE_COVERAGE,
    "miss_queue.alloc": ALLOC_COVERAGE,
    "miss_queue.acquire": ACQUIRE_COVERAGE,
    "miss_queue.merge": MERGE_COVERAGE,
    "miss_queue.store_amo": STORE_AMO_COVERAGE,
    "miss_queue.refill_install": REFILL_INSTALL_COVERAGE,
    "miss_queue.refill_error_finish": REFILL_ERROR_FINISH_COVERAGE,
    "miss_queue.release_reuse": RELEASE_REUSE_COVERAGE,
    "miss_queue.probe_replace": PROBE_REPLACE_COVERAGE,
    "miss_queue.cmo": CMO_COVERAGE,
    "miss_queue.store_flag": STORE_FLAG_COVERAGE,
    "miss_queue.reset_cancel": RESET_CANCEL_COVERAGE,
    "miss_queue.store_block": STORE_BLOCK_COVERAGE,
    "miss_queue.capacity_occupy": CAPACITY_OCCUPY_COVERAGE,
    "miss_queue.oos_bypass": OOS_BYPASS_COVERAGE,
}


# Traceability table: behavior group -> requirements / checkpoints / observation.
BEHAVIOR_GROUP_TRACE = {
    "G-REQ-HANDSHAKE": {
        "requirements": ("MQ-IF-READY", "MQ-WBQ-BLOCK"),
        "checkpoints": ("C-IF-READY", "C-WBQ-BLOCK"),
        "group": "miss_queue.req_handshake",
        "observation": "io_queryMQ_<0..3>_ready, io_resp_<1..3>_handled/id",
    },
    "G-ALLOC": {
        "requirements": ("MQ-ALLOC",),
        "checkpoints": ("C-ALLOC", "C-ALLOC-SLOT"),
        "group": "miss_queue.alloc",
        "observation": "io_mem_acquire bits_source, io_resp_<1..3>_id, io_full (aux)",
    },
    "G-ACQUIRE": {
        "requirements": ("MQ-ACQUIRE", "MQ-CHANNEL"),
        "checkpoints": ("C-ACQUIRE-FIELDS", "C-ACQUIRE-NO-DUP", "C-CHANNEL"),
        "group": "miss_queue.acquire",
        "observation": "io_mem_acquire_<0/1>_valid/bits_*, io_mem_finish channel",
    },
    "G-MERGE": {
        "requirements": ("MQ-MERGE", "MQ-MERGE-MULTI"),
        "checkpoints": ("C-MERGE-HIT", "C-MERGE-MISS", "C-MERGE-MULTI"),
        "group": "miss_queue.merge",
        "observation": "io_resp_<1..3>_handled/id, no extra entry/Acquire",
    },
    "G-STORE-AMO": {
        "requirements": ("MQ-STORE-PERM", "MQ-STORE-DATA", "MQ-AMO-BTOT"),
        "checkpoints": (
            "C-STORE-PERM",
            "C-STORE-DATA-MERGE",
            "C-STORE-DATA-SECOND",
            "C-AMO-FIELDS",
            "C-BTOT-WAY",
        ),
        "group": "miss_queue.store_amo",
        "observation": "io_mem_acquire, io_refill_info store_data/mask, io_main_pipe_req",
    },
    "G-REFILL-INSTALL": {
        "requirements": ("MQ-REFILL", "MQ-REFILL-INFO"),
        "checkpoints": ("C-REFILL-ASSEMBLY", "C-REFILL-REPLAY", "C-REFILL-INFO"),
        "group": "miss_queue.refill_install",
        "observation": "io_mem_grant beats, io_main_pipe_req, io_refill_info",
    },
    "G-REFILL-ERROR-FINISH": {
        "requirements": ("MQ-REFILL-ERROR", "MQ-FINISH"),
        "checkpoints": ("C-REFILL-ERROR", "C-FINISH"),
        "group": "miss_queue.refill_error_finish",
        "observation": "io_refill_info error bits, io_mem_finish valid/bits_sink",
    },
    "G-RELEASE-REUSE": {
        "requirements": ("MQ-RELEASE", "MQ-REUSE"),
        "checkpoints": ("C-RELEASE", "C-REUSE"),
        "group": "miss_queue.release_reuse",
        "observation": "later id allocation, Acquire source, main_pipe_req miss_id",
    },
    "G-PROBE-REPLACE": {
        "requirements": ("MQ-PROBE-REPLACE",),
        "checkpoints": ("C-PROBE-REPLACE",),
        "group": "miss_queue.probe_replace",
        "observation": "io_probe_block, io_replace_block",
    },
    "G-CMO": {
        "requirements": ("MQ-CMO",),
        "checkpoints": ("C-CMO",),
        "group": "miss_queue.cmo",
        "observation": "io_cmo_req_ready, io_mem_acquire, CBOAck grant, io_cmo_resp",
    },
    "G-STORE-FLAG": {
        "requirements": ("MQ-STORE-FLAG",),
        "checkpoints": ("C-STORE-FLAG",),
        "group": "miss_queue.store_flag",
        "observation": "io_mshr_store_empty, independent store-inflight count",
    },
    "G-RESET-CANCEL": {
        "requirements": ("MQ-RESET",),
        "checkpoints": ("C-RESET",),
        "group": "miss_queue.reset_cancel",
        "observation": "reset/cancel outputs snapshots; basis open",
    },
    "G-STORE-BLOCK": {
        "requirements": ("MQ-STORE-BLOCK",),
        "checkpoints": ("C-STORE-BLOCK",),
        "group": "miss_queue.store_block",
        "observation": "io_store_block_block; basis open",
    },
    "G-CAPACITY-OCCUPY": {
        "requirements": ("MQ-FULL", "MQ-OCCUPY"),
        "checkpoints": ("C-FULL", "C-OCCUPY"),
        "group": "miss_queue.capacity_occupy",
        "observation": "io_full, io_btot_ways_for_set, io_occupy_fail; occupy out of domain",
    },
    "G-OOS-BYPASS": {
        "requirements": ("MQ-OOS-IDLE",),
        "checkpoints": ("C-OOS-IDLE",),
        "group": "miss_queue.oos_bypass",
        "observation": "bypass outputs monitored only; out of domain",
    },
}


# Checkpoint -> canonical group index for batch checkpoint checks and traceability.
CHECKPOINT_GROUPS = {
    "C-IF-READY": "miss_queue.req_handshake",
    "C-WBQ-BLOCK": "miss_queue.req_handshake",
    "C-ALLOC": "miss_queue.alloc",
    "C-ALLOC-SLOT": "miss_queue.alloc",
    "C-ACQUIRE-FIELDS": "miss_queue.acquire",
    "C-ACQUIRE-NO-DUP": "miss_queue.acquire",
    "C-CHANNEL": "miss_queue.acquire",
    "C-MERGE-HIT": "miss_queue.merge",
    "C-MERGE-MISS": "miss_queue.merge",
    "C-MERGE-MULTI": "miss_queue.merge",
    "C-STORE-PERM": "miss_queue.store_amo",
    "C-STORE-DATA-MERGE": "miss_queue.store_amo",
    "C-STORE-DATA-SECOND": "miss_queue.store_amo",
    "C-AMO-FIELDS": "miss_queue.store_amo",
    "C-BTOT-WAY": "miss_queue.store_amo",
    "C-REFILL-ASSEMBLY": "miss_queue.refill_install",
    "C-REFILL-REPLAY": "miss_queue.refill_install",
    "C-REFILL-INFO": "miss_queue.refill_install",
    "C-REFILL-ERROR": "miss_queue.refill_error_finish",
    "C-FINISH": "miss_queue.refill_error_finish",
    "C-RELEASE": "miss_queue.release_reuse",
    "C-REUSE": "miss_queue.release_reuse",
    "C-PROBE-REPLACE": "miss_queue.probe_replace",
    "C-CMO": "miss_queue.cmo",
    "C-STORE-FLAG": "miss_queue.store_flag",
    "C-RESET": "miss_queue.reset_cancel",
    "C-STORE-BLOCK": "miss_queue.store_block",
    "C-FULL": "miss_queue.capacity_occupy",
    "C-OCCUPY": "miss_queue.capacity_occupy",
    "C-OOS-IDLE": "miss_queue.oos_bypass",
}


# ---------------------------------------------------------------------------
# Sampling entry points (wiring shape; actual sampling is exercised by env
# self-checks and real DUT tests in later stages).
# ---------------------------------------------------------------------------

def instantiate_group(definition: CoverGroupDef, instance: str, *, capture: bool = True):
    """Instantiate one formal cover group under its canonical instance name."""
    return definition.instantiate(instance, capture=capture)


def manual_sample(group, values, *, metadata=None):
    """Sample a transaction snapshot in the single compare-and-sample path."""
    return group.sample(dict(values), metadata=metadata)


def bind_signal_group(definition: CoverGroupDef, instance: str, *, clock, fields, capture: bool = True):
    """Bind a pin-observed group to the real sampling edge and field values.

    Pin-observed groups must be attached to Execution(coverage=[group]) and use
    this bind(trigger=..., fields=...) path only; they do not also call sample().
    """
    group = definition.instantiate(instance, capture=capture)
    group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
    return group


def signal_execution(backend, clock, group_specs):
    """Create an Execution owning the bound signal-observed cover groups.

    group_specs is an iterable of (definition, instance, fields) tuples.
    """
    groups = [
        bind_signal_group(definition, instance, clock=clock, fields=fields)
        for definition, instance, fields in group_specs
    ]
    return Execution(backend, coverage=groups)


# ---------------------------------------------------------------------------
# Checkpoint -> legal stimulus / sampling phase / valid condition / comparison
# location.  Comparison modules are named by responsibility and wired in the
# environment/model/test stages; this stage records the intended linkage.
# ---------------------------------------------------------------------------
# Coverage model semantics:
#   * every point/cross uses default weight=1 and goal=100.0;
#   * no normal bin is ignored or marked illegal (open/out-of-domain behavior is
#     recorded under its own named bins so it cannot be mistaken for PASS);
#   * value bins use integer outcome codes assigned above; cross include
#     enumerates only contract-legal combinations, never shrinking active scope.
CHECKPOINT_METADATA = {
    "C-IF-READY": {
        "requirements": ("MQ-IF-READY",),
        "scenarios": ("S-IF-READY-BASIC", "S-IF-READY-PORT0-INDIRECT"),
        "legal_stimulus": "reset-released idle; each port req_valid=0/1 pair, cancel=0, wbq=0, source in {0,1,2}",
        "sampling_phase": "same-cycle rising edge of clock; ready with req_valid; resp handled/id on accept",
        "valid_condition": "query_port != prefetch; req_bits legal block-aligned address",
        "comparison_location": "env monitor/scoreboard + O-BITMAP and O-ACQ request history (inferred)",
    },
    "C-WBQ-BLOCK": {
        "requirements": ("MQ-WBQ-BLOCK",),
        "scenarios": ("S-WBQ-BLOCK-CONTRACT",),
        "legal_stimulus": "paired wbq_block_miss_req=1 then 0 with otherwise acceptable request",
        "sampling_phase": "same-cycle rising edge ready sample and later Acquire/entry accounting",
        "valid_condition": "basis open; paired observation only",
        "comparison_location": "env monitor paired snapshot; contract pending (open residual)",
    },
    "C-ALLOC": {
        "requirements": ("MQ-ALLOC",),
        "scenarios": ("S-ALLOC-SINGLE", "S-ALLOC-CONSEC-MULTI", "S-ALLOC-SAME-CYCLE"),
        "legal_stimulus": "reset idle; single/consecutive/same-cycle non-conflicting legal misses",
        "sampling_phase": "accept rising edge; Acquire handshake source/address; resp id",
        "valid_condition": "cancel=0, wbq=0, free entry exists, block not occupied",
        "comparison_location": "env scoreboard O-BITMAP lowest-free model",
    },
    "C-ALLOC-SLOT": {
        "requirements": ("MQ-ALLOC",),
        "scenarios": ("S-ALLOC-LOWEST-AFTER-FREE",),
        "legal_stimulus": "allocate several entries, release a middle slot (contract-gated), submit new miss",
        "sampling_phase": "Acquire handshake source and resp id after new accept",
        "valid_condition": "release premise open; paired with C-RELEASE",
        "comparison_location": "env scoreboard O-BITMAP slot model (premise open residual)",
    },
    "C-ACQUIRE-FIELDS": {
        "requirements": ("MQ-ACQUIRE",),
        "scenarios": ("S-ACQ-FIELDS-LOAD", "S-ACQ-FIELDS-STORE-AMO", "S-ACQ-BACKPRESSURE"),
        "legal_stimulus": "load, partial store, full store, AMO on port0/1..3 with distinct addr/vaddr/alias/user_reqSource",
        "sampling_phase": "io_mem_acquire valid held while ready=0; fields sampled at valid&&ready rising edge",
        "valid_condition": "request accepted and not WFI-blocked; one Acquire per entry",
        "comparison_location": "env scoreboard O-ACQ field map and handshake counter",
    },
    "C-ACQUIRE-NO-DUP": {
        "requirements": ("MQ-ACQUIRE",),
        "scenarios": ("S-ACQ-NO-DUP",),
        "legal_stimulus": "entry completes one Acquire then stays unreleased without replay; parallel multi-entry control",
        "sampling_phase": "every rising edge from allocation to release; count valid&&ready per source",
        "valid_condition": "no MainPipe replay in window",
        "comparison_location": "env scoreboard per-source Acquire counter",
    },
    "C-CHANNEL": {
        "requirements": ("MQ-CHANNEL",),
        "scenarios": ("S-CHANNEL-PAIR",),
        "legal_stimulus": "paired addr[6]=0/1 misses with matching grant and sink; paired CMO address[6]",
        "sampling_phase": "Acquire/Finish/CMO A-channel handshake edges",
        "valid_condition": "2-channel DefaultConfig",
        "comparison_location": "env scoreboard O-ACQ channel(addr[6]) rule",
    },
    "C-MERGE-HIT": {
        "requirements": ("MQ-MERGE",),
        "scenarios": ("S-MERGE-LOAD-HIT", "S-MERGE-STORE-HIT", "S-MERGE-PORT0-INDIRECT"),
        "legal_stimulus": "owner entry/pipe_reg in open merge window; second same-block same-alias miss on port 1..3 and port0 indirect",
        "sampling_phase": "second request accept edge ready/handled/id; continuous no-extra-Acquire monitor",
        "valid_condition": "load before first grant beat; store before mainpipe refill response",
        "comparison_location": "env scoreboard O-MERGE owner id + Acquire count (port0/merged gap noted)",
    },
    "C-MERGE-MISS": {
        "requirements": ("MQ-MERGE",),
        "scenarios": ("S-MERGE-ALIAS-MISS", "S-MERGE-BLOCK-MISS", "S-MERGE-AMO-NOMERGE", "S-MERGE-WINDOW-CLOSED"),
        "legal_stimulus": "different alias, different block, AMO, and post-first-beat load candidates with pre-beat control",
        "sampling_phase": "candidate accept edge ready/handled/id; later entry/Acquire accounting",
        "valid_condition": "window closed after first grant beat for load",
        "comparison_location": "env scoreboard O-MERGE independent match/window rules",
    },
    "C-MERGE-MULTI": {
        "requirements": ("MQ-MERGE-MULTI",),
        "scenarios": ("S-MULTI-LEADER-FOLLOWER", "S-MULTI-INCOMPATIBLE-NOMERGE", "S-MULTI-PORT0-ACCT"),
        "legal_stimulus": "same-cycle multi-port same-block legal and incompatible combinations (no prefetch)",
        "sampling_phase": "same-cycle ready and resp handled/id; later unique owner/Acquire count",
        "valid_condition": "cancel=0, wbq=0, source in {0,1,2}",
        "comparison_location": "env scoreboard O-MERGE leader/follower compatibility table",
    },
    "C-STORE-PERM": {
        "requirements": ("MQ-STORE-PERM",),
        "scenarios": ("S-STORE-PERM-FULL", "S-STORE-PERM-PARTIAL", "S-STORE-PERM-COH-PAIR"),
        "legal_stimulus": "full_overwrite=1/0 store with legal req_coh_state pair; port0 store_data/mask",
        "sampling_phase": "Acquire handshake opcode/param/size; refill_info/main_pipe_req saved fields",
        "valid_condition": "store accepted, legal req_coh_state domain",
        "comparison_location": "env scoreboard permission table (inferred)",
    },
    "C-STORE-DATA-MERGE": {
        "requirements": ("MQ-STORE-DATA",),
        "scenarios": ("S-STORE-DATA-SINGLE", "S-STORE-DATA-FULL-MASK", "S-STORE-DATA-CROSS-BEAT"),
        "legal_stimulus": "partial/full-mask/cross-beat store masks with distinct store_data and two 32B GrantData beats",
        "sampling_phase": "refill_info hit sample bits_store_data/mask; later main_pipe_req handshake",
        "valid_condition": "two beats accepted; s2 hit at final beat",
        "comparison_location": "env model O-LINE64 independent 64B byte array",
    },
    "C-STORE-DATA-SECOND": {
        "requirements": ("MQ-STORE-DATA",),
        "scenarios": ("S-STORE-DATA-SECOND-MERGE",),
        "legal_stimulus": "first partial store owner in open window; second same-line partial store accepted with distinct mask",
        "sampling_phase": "second accept edge; refill_info hit sample all 64 bytes",
        "valid_condition": "second store merge accepted before mainpipe refill response",
        "comparison_location": "env model O-LINE64 strict second-write expectation (real FAIL retained)",
    },
    "C-AMO-FIELDS": {
        "requirements": ("MQ-AMO-BTOT",),
        "scenarios": ("S-AMO-FIELDS",),
        "legal_stimulus": "AMO miss source=2 with distinct amo_data/amo_mask/amo_cmp/word_idx/cmd; two-beat refill",
        "sampling_phase": "refill before main_pipe_req sample; main_pipe_req handshake bits_amo_*",
        "valid_condition": "AMO accepted and refill completes",
        "comparison_location": "env scoreboard independent field pass-through rule",
    },
    "C-BTOT-WAY": {
        "requirements": ("MQ-AMO-BTOT",),
        "scenarios": ("S-BTOT-WAY",),
        "legal_stimulus": "isBtoT=1 with distinct occupy_way and legal s2 evict/replay info combination",
        "sampling_phase": "main_pipe_req handshake and reissue after replay",
        "valid_condition": "io_occupy_fail out of domain (recorded only)",
        "comparison_location": "env scoreboard independent BtoT way update model",
    },
    "C-REFILL-ASSEMBLY": {
        "requirements": ("MQ-REFILL",),
        "scenarios": ("S-REFILL-ASSEMBLY", "S-REFILL-BACKPRESSURE", "S-REFILL-INCOMPLETE-HOLD"),
        "legal_stimulus": "matched-source two 32B GrantData beats with distinct data; grant and main_pipe_req backpressure; first-beat-only hold",
        "sampling_phase": "grant valid/ready edges; main_pipe_req handshake after beat2; s2 hit refill_info",
        "valid_condition": "l2_hint neutral/out of domain; no early install after beat1",
        "comparison_location": "env model O-LINE64 + handshake/complete counter",
    },
    "C-REFILL-REPLAY": {
        "requirements": ("MQ-REFILL",),
        "scenarios": ("S-REFILL-REPLAY",),
        "legal_stimulus": "after install handshake drive legal s2/s3 replay_to_mq timing",
        "sampling_phase": "reissued main_pipe_req valid/handshake and later s2 hit refill_info",
        "valid_condition": "one reissue per replay, fields unchanged",
        "comparison_location": "env scoreboard replay ledger model",
    },
    "C-REFILL-INFO": {
        "requirements": ("MQ-REFILL-INFO",),
        "scenarios": ("S-REFILL-INFO-HIT", "S-REFILL-INFO-NEGATIVE"),
        "legal_stimulus": "s2 hit on entry id while last beat; negative controls: s2 miss, non-last beat, invalid entry",
        "sampling_phase": "s2 hit rising edge; refill_info valid and all bits_* sampled same edge",
        "valid_condition": "non-prefetch source; refill_latency=0",
        "comparison_location": "env scoreboard O-LINE64 + O-ERR + grant history",
    },
    "C-REFILL-ERROR": {
        "requirements": ("MQ-REFILL-ERROR",),
        "scenarios": ("S-REFILL-ERR-DENIED", "S-REFILL-ERR-CORRUPT", "S-REFILL-ERR-OR-COMBO", "S-REFILL-ERR-NODATA-GRANT"),
        "legal_stimulus": "denied/corrupt on single or both beats; no-data Grant control",
        "sampling_phase": "each grant handshake record; refill_info hit error bits; finish edges",
        "valid_condition": "legal TileLink Grant/GrantData opcode with entry source",
        "comparison_location": "env scoreboard O-ERR OR accumulator + protocol FSM",
    },
    "C-FINISH": {
        "requirements": ("MQ-FINISH",),
        "scenarios": ("S-FINISH-SINK-SAME-CHANNEL", "S-FINISH-BACKPRESSURE", "S-FINISH-ONCE"),
        "legal_stimulus": "matched-channel Grant with distinct sink; finish_ready backpressure; post-finish hold",
        "sampling_phase": "io_mem_finish valid&&ready rising edge, sink and channel; continuous no-repeat monitor",
        "valid_condition": "grant accepted and s_grantack=0",
        "comparison_location": "env scoreboard per-entry Finish sink/channel/count",
    },
    "C-RELEASE": {
        "requirements": ("MQ-RELEASE",),
        "scenarios": ("S-RELEASE-SUBSET-COMBOS", "S-RELEASE-AMO-VS-NONAMO"),
        "legal_stimulus": "paired Finish/ack_miss_queue/s3_refill_resp subset combinations for load/store and AMO",
        "sampling_phase": "each confirmation edge and following cycles of id reuse/outputs",
        "valid_condition": "basis open; preserve paired observations without single-sided oracle",
        "comparison_location": "env monitor/reviewer paired evidence (open residual)",
    },
    "C-REUSE": {
        "requirements": ("MQ-REUSE",),
        "scenarios": ("S-REUSE-CONSENSUS-RELEASE", "S-REUSE-ALL-FREE-ID0"),
        "legal_stimulus": "consensus release followed immediately by new non-conflicting miss; all-free then one miss",
        "sampling_phase": "new Acquire source, main_pipe_req miss_id, resp id; io_full recorded auxiliary",
        "valid_condition": "release premise uses three-way consensus sequence; MQ-RELEASE difference remains open",
        "comparison_location": "env scoreboard O-BITMAP + stale-output check",
    },
    "C-PROBE-REPLACE": {
        "requirements": ("MQ-PROBE-REPLACE",),
        "scenarios": ("S-PROBE-REPLACE-CONFLICT",),
        "legal_stimulus": "matching block+alias, matching block different alias, different block probe/replace across entry phases and pipe_reg",
        "sampling_phase": "address-stable edge same-cycle probe_block/replace_block outputs",
        "valid_condition": "basis open (w_grantfirst vs last-beat conflict)",
        "comparison_location": "env monitor paired phase snapshots (open residual)",
    },
    "C-STORE-BLOCK": {
        "requirements": ("MQ-STORE-BLOCK",),
        "scenarios": ("S-STORE-BLOCK-CONTRACT",),
        "legal_stimulus": "store_block_req_valid=1 with matching block, different alias, mismatching block while entry/pipe_reg occupied",
        "sampling_phase": "address-stable edge store_block_block output",
        "valid_condition": "basis open; block-address-only inferred",
        "comparison_location": "env monitor contract-gap snapshot (open residual)",
    },
    "C-CMO": {
        "requirements": ("MQ-CMO",),
        "scenarios": ("S-CMO-OPCODES", "S-CMO-CHANNEL-PAIR", "S-CMO-ACK-ERROR", "S-CMO-BACKPRESSURE"),
        "legal_stimulus": "idle CMO opcode 0/1/2 with address[6]=0/1; CBOAck denied/corrupt; A/response backpressure",
        "sampling_phase": "cmo accept edge; A-channel handshake opcode/size/source/address; resp handshake bits",
        "valid_condition": "wfiReq=0; single CMO in flight; non-idle ready=0",
        "comparison_location": "env scoreboard O-CMO serial FSM + encoding/channel table",
    },
    "C-STORE-FLAG": {
        "requirements": ("MQ-STORE-FLAG",),
        "scenarios": ("S-STORE-FLAG-BASIC", "S-STORE-FLAG-PIPE-REG", "S-STORE-FLAG-MULTI-RELEASE"),
        "legal_stimulus": "load control, store accept through release, pipe_reg boundary, two stores released one-by-one",
        "sampling_phase": "every rising edge mshr_store_empty paired with independent store in-flight count",
        "valid_condition": "pipe_reg inclusion inferred/open; record difference",
        "comparison_location": "env scoreboard O-FLAG independent in-flight count",
    },
    "C-RESET": {
        "requirements": ("MQ-RESET",),
        "scenarios": ("S-RESET-INFLIGHT", "S-CANCEL-REQUEST"),
        "legal_stimulus": "in-flight entry/pipe_reg/CMO then async reset; cancel=1 request paired with cancel=0",
        "sampling_phase": "reset assertion/release and following rising edges; same-cycle ready",
        "valid_condition": "basis open; no RTL initial value as oracle",
        "comparison_location": "env monitor before/after snapshots (open residual)",
    },
    "C-FULL": {
        "requirements": ("MQ-FULL",),
        "scenarios": ("S-FULL-16-CONTRACT",),
        "legal_stimulus": "stepwise fill 16 non-conflicting entries then release",
        "sampling_phase": "each rising edge io_full with independent occupancy count",
        "valid_condition": "basis open; io_full semantic pending",
        "comparison_location": "env monitor occupancy boundary snapshot (open residual)",
    },
    "C-OCCUPY": {
        "requirements": ("MQ-OCCUPY",),
        "scenarios": ("S-OCCUPY-OUT-OF-DOMAIN",),
        "legal_stimulus": "isBtoT=1 entry/pipe_reg with evict_set/occupy_set inputs",
        "sampling_phase": "stable input/state edge btot_ways_for_set/occupy_fail/occupy_set",
        "valid_condition": "out of domain; record only, no PASS oracle",
        "comparison_location": "env monitor port relationship snapshot (out-of-domain)",
    },
    "C-OOS-IDLE": {
        "requirements": ("MQ-OOS-IDLE",),
        "scenarios": ("S-OOS-IDLE-MONITOR",),
        "legal_stimulus": "out-of-domain bypass inputs neutral/idle during main-path legal scenarios",
        "sampling_phase": "each sample edge bypass outputs monitored only; main path at normal phases",
        "valid_condition": "out of domain; producer contract open",
        "comparison_location": "env monitor bypass snapshot only (not a PASS oracle)",
    },
}
