"""Functional coverage model for the WritebackQueue Toffee UT project.

This module is the single coverage definition and sampling interface for the
DUT `WritebackQueue`.  It is derived from:

* `docs/spec/design/WritebackQueue.md`: behavior groups G-REQUEST,
  G-RESPONSE, G-LIFECYCLE, G-MISS-BLOCK, G-RESET, G-PERF; requirements
  WQ-REQ-ACCEPT, WQ-ADDR-CONFLICT, WQ-RESP-TYPE, WQ-CHANNEL, WQ-LIFECYCLE,
  WQ-MULTIBEAT, WQ-ARB, WQ-MISS-BLOCK, WQ-RESET-RECOVER,
  WQ-RESET-INFLIGHT, WQ-PERF; checkpoints C-REQ-ACCEPT, C-ADDR-CONFLICT,
  C-RESP-TYPE, C-CHANNEL, C-LIFECYCLE, C-MULTIBEAT, C-ARB, C-MISS-BLOCK,
  C-RESET-RECOVER, C-RESET-INFLIGHT, C-PERF.
* `docs/spec/verification/WritebackQueue.md`: the behavior/outcome matrix and
  scenario IDs WQ-SC-REQ-HANDSHAKE, WQ-SC-REQ-CAPACITY,
  WQ-SC-ADDR-GRANULARITY, WQ-SC-RESP-OPCODE, WQ-SC-RESP-PARAM-BOUNDARY,
  WQ-SC-CHANNEL-SELECT, WQ-SC-LIFECYCLE-ACK, WQ-SC-LIFECYCLE-PROBE,
  WQ-SC-LIFECYCLE-HOLD, WQ-SC-LIFECYCLE-DACK-CHANNEL,
  WQ-SC-MULTIBEAT-ORDER, WQ-SC-MULTIBEAT-STALL, WQ-SC-ARB-LOCK,
  WQ-SC-ARB-PRIORITY, WQ-SC-MISS-BLOCK-GRANULARITY,
  WQ-SC-RESET-RECOVER, WQ-SC-RESET-INFLIGHT, WQ-SC-PERF-EVENTS.
  The contract coverage groups are `writeback_queue.release`,
  `writeback_queue.ack` and `writeback_queue.block`.

Sampling contract
-----------------
Formal groups are sampled from immutable monitor snapshots *after* the
independent comparison for that transaction/event succeeds (the snapshot
carries `compared=True`).  Bins are never sampled from test titles, expected
values, or raw idle cycles.  This implements the guide's transaction-snapshot
sampling path: one Monitor owns the response stream and passes the same
snapshot to both the checker and `sample()`.

`writeback_queue.block`, `writeback_queue.addr_conflict`,
`writeback_queue.perf` and `writeback_queue.reset_inflight` are
`capture=False` observation groups while their contracts are open/deferred:
their samples are local observation/report data only and are not confirmed
functional coverage or pass/fail evidence.  They keep checkpoint IDs
C-MISS-BLOCK, C-ADDR-CONFLICT, C-PERF and C-RESET-INFLIGHT traceable to
coverage code without asserting a confirmed expected.  Deferred/open
behaviors (WQ-SC-ADDR-GRANULARITY, WQ-SC-LIFECYCLE-DACK-CHANNEL,
WQ-SC-ARB-PRIORITY, WQ-SC-RESET-INFLIGHT, WQ-SC-PERF-EVENTS) are not modeled
as formal bins until their independent contract is available.

This module only defines the coverage model and sampling entry points.  It
does not run the DUT or claim that any scenario has executed.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Sequence

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


# Traceability metadata kept next to the declarative groups.  The same
# checkpoint/scenario IDs are also embedded in each CoverPointDef description
# so batch coverage checks can match them without parsing this dictionary.
GROUP_TRACEABILITY: Dict[str, Dict[str, Any]] = {
    "writeback_queue.request": {
        "definition": "request",
        "behavior_group": "G-REQUEST",
        "requirements": ["WQ-REQ-ACCEPT"],
        "checkpoints": ["C-REQ-ACCEPT"],
        "scenarios": [
            "WQ-SC-REQ-HANDSHAKE",
            "WQ-SC-REQ-CAPACITY",
        ],
        "observer": "upstream io_req handshake/accept snapshot and C response source mapping",
        "sampling": "monitor snapshot after independent request/response comparison",
    },
    "writeback_queue.release": {
        "definition": "release",
        "behavior_group": "G-RESPONSE",
        "requirements": ["WQ-RESP-TYPE", "WQ-CHANNEL"],
        "checkpoints": ["C-RESP-TYPE", "C-CHANNEL"],
        "scenarios": [
            "WQ-SC-RESP-OPCODE",
            "WQ-SC-RESP-PARAM-BOUNDARY",
            "WQ-SC-CHANNEL-SELECT",
            "WQ-SC-LIFECYCLE-PROBE",
        ],
        "observer": "C channel io_mem_release_{0,1} valid/handshake payload snapshot",
        "sampling": "monitor snapshot after independent C payload comparison",
    },
    "writeback_queue.ack": {
        "definition": "ack",
        "behavior_group": "G-LIFECYCLE",
        "requirements": ["WQ-LIFECYCLE"],
        "checkpoints": ["C-LIFECYCLE"],
        "scenarios": [
            "WQ-SC-LIFECYCLE-ACK",
            "WQ-SC-LIFECYCLE-PROBE",
            "WQ-SC-LIFECYCLE-HOLD",
        ],
        "observer": "D io_mem_grant_{0,1} valid/source/ready and release/completion outcome",
        "sampling": "monitor snapshot after independent lifecycle/ack comparison",
    },
    "writeback_queue.multibeat": {
        "definition": "multibeat",
        "behavior_group": "G-LIFECYCLE",
        "requirements": ["WQ-MULTIBEAT"],
        "checkpoints": ["C-MULTIBEAT"],
        "scenarios": [
            "WQ-SC-MULTIBEAT-ORDER",
            "WQ-SC-MULTIBEAT-STALL",
        ],
        "observer": "C handshake beat index/count, data half/order and stall snapshots",
        "sampling": "monitor snapshot after independent beat/data comparison",
    },
    "writeback_queue.arb": {
        "definition": "arb",
        "behavior_group": "G-LIFECYCLE",
        "requirements": ["WQ-ARB"],
        "checkpoints": ["C-ARB"],
        "scenarios": ["WQ-SC-ARB-LOCK"],
        "observer": "per-channel C response source lock/no-interleave snapshots",
        "sampling": "monitor snapshot after independent lock/data-integrity comparison",
    },
    "writeback_queue.reset": {
        "definition": "reset",
        "behavior_group": "G-RESET",
        "requirements": ["WQ-RESET-RECOVER"],
        "checkpoints": ["C-RESET-RECOVER"],
        "scenarios": ["WQ-SC-RESET-RECOVER"],
        "observer": "reset active/released port levels and post-reset request/response snapshot",
        "sampling": "monitor snapshot after independent reset-recovery comparison",
    },
    "writeback_queue.block": {
        "definition": "block",
        "behavior_group": "G-MISS-BLOCK",
        "requirements": ["WQ-MISS-BLOCK"],
        "checkpoints": ["C-MISS-BLOCK"],
        "scenarios": ["WQ-SC-MISS-BLOCK-GRANULARITY"],
        "observer": "4-lane io_miss_req_conflict_check -> io_block_miss_req observation",
        "sampling": "capture=False auxiliary observation only; WQ-MISS-BLOCK granularity is open",
    },
    "writeback_queue.addr_conflict": {
        "definition": "addr_conflict",
        "behavior_group": "G-REQUEST",
        "requirements": ["WQ-ADDR-CONFLICT"],
        "checkpoints": ["C-ADDR-CONFLICT"],
        "scenarios": ["WQ-SC-ADDR-GRANULARITY"],
        "observer": "io_req_ready under exact/same-block/different-block/valid=0 address drive",
        "sampling": "capture=False auxiliary observation only; WQ-ADDR-CONFLICT granularity is open",
    },
    "writeback_queue.perf": {
        "definition": "perf",
        "behavior_group": "G-PERF",
        "requirements": ["WQ-PERF"],
        "checkpoints": ["C-PERF"],
        "scenarios": ["WQ-SC-PERF-EVENTS"],
        "observer": "io_perf_0..4_value observed bit0 and occupancy-threshold band",
        "sampling": "capture=False auxiliary observation only; WQ-PERF contract is open/inferred",
    },
    "writeback_queue.reset_inflight": {
        "definition": "reset_inflight",
        "behavior_group": "G-RESET",
        "requirements": ["WQ-RESET-INFLIGHT"],
        "checkpoints": ["C-RESET-INFLIGHT"],
        "scenarios": ["WQ-SC-RESET-INFLIGHT"],
        "observer": "async reset while C incomplete or waiting D ack; pre/post port levels",
        "sampling": "capture=False auxiliary observation only; WQ-RESET-INFLIGHT cancel semantics is open",
    },
}


# Coverage policy: formal groups use the default 100% goal and default weight
# with no ignore exclusions; no bin or cross is removed or lowered to obtain a
# green result.  Auxiliary observation groups are capture=False and therefore
# stay outside formal functional-coverage targets; their reports are local
# observation evidence only.  Cross points are explicit encoded CoverPointDef
# entries because the simple CoverGroupDef model samples flat fields; the
# encoded values are derived from real DUT fields in the sampler below.
COVERAGE_POLICY: Dict[str, Any] = {
    "formal_goal_percent": 100,
    "formal_weight": "default",
    "ignore": [],
    "auxiliary_capture": False,
    "cross_points": {
        "release.opcode_channel": "(opcode << 1) | channel, values 8..15",
        "release.channel_voluntary": "(channel << 1) | voluntary, values 0..3",
        "multibeat.has_data_beat": "0=no-data single, 1=hasData first/low, 2=hasData second/high",
    },
}


# Legal stimulus, sampling phase, validity condition and comparison location
# for each coverage group.  The sampler methods in WritebackQueueCoverage are
# the concrete implementation of these contracts.
POINT_CONTRACTS: Dict[str, Dict[str, str]] = {
    "writeback_queue.request": {
        "legal_stimulus": (
            "reset released; legal io_req payload held stable while valid=1; "
            "ready=0 hold cycles; capacity 18 entries with distinct addresses"
        ),
        "sample_phase": (
            "monitor snapshot at each rising edge covering io_req_valid && io_req_ready "
            "acceptance, valid=0 idle, and ready=0 blocked/hold cycles"
        ),
        "valid_condition": (
            "compared=True after independent acceptance/source-mapping/field comparison; "
            "no sampling on uncompared cycles"
        ),
        "comparison_location": "env monitor/checker for C-REQ-ACCEPT -> sample_request()",
    },
    "writeback_queue.release": {
        "legal_stimulus": (
            "accepted request with legal param 0..7, corrupt 0/1, addr bit47/bit6/low bits, "
            "all four (hasData,voluntary) combinations; addr[6] selects channel"
        ),
        "sample_phase": (
            "monitor snapshot at io_mem_release_{0,1}_valid && ready rising-edge handshake; "
            "valid-beat fields only"
        ),
        "valid_condition": (
            "compared=True after independent opcode/param/size/source/address/corrupt "
            "comparison; idle fields are not sampled"
        ),
        "comparison_location": "env monitor/checker for C-RESP-TYPE/C-CHANNEL -> sample_release()",
    },
    "writeback_queue.ack": {
        "legal_stimulus": (
            "voluntary=1 with matched D ReleaseAck; voluntary=0 probe with no ack; "
            "negative ack controls: wrong source, valid=0, premature ack, and hold periods"
        ),
        "sample_phase": (
            "monitor snapshot at C final beat / D grant valid&&ready / hold observation; "
            "outcome classified in the same consumer path"
        ),
        "valid_condition": (
            "compared=True after independent lifecycle state-machine comparison; "
            "negative ack results are observed and compared as ignored/held"
        ),
        "comparison_location": "env monitor/checker for C-LIFECYCLE -> sample_ack()",
    },
    "writeback_queue.multibeat": {
        "legal_stimulus": (
            "hasData=1 with distinguishable low/high 256-bit halves and hasData=0; "
            "C ready=0 stalls before/between beats and ready=1 resume"
        ),
        "sample_phase": (
            "monitor snapshot at each C valid&&ready beat plus valid&&!ready stall cycles"
        ),
        "valid_condition": (
            "compared=True after independent beat-count/order/data and withdrawal comparison"
        ),
        "comparison_location": "env monitor/checker for C-MULTIBEAT -> sample_multibeat()",
    },
    "writeback_queue.arb": {
        "legal_stimulus": (
            "multiple entries on one addr[6] channel including hasData=1 entries; "
            "optional concurrent entry on the other channel; no priority expectation"
        ),
        "sample_phase": (
            "monitor snapshot at C beat handshakes for lock/no-interleave and data integrity"
        ),
        "valid_condition": (
            "compared=True after independent per-source beat continuity/completeness comparison; "
            "priority/fairness stays deferred"
        ),
        "comparison_location": "env monitor/checker for C-ARB -> sample_arb()",
    },
    "writeback_queue.reset": {
        "legal_stimulus": (
            "async reset asserted/released while idle and after completed transactions, "
            "then submit new request"
        ),
        "sample_phase": (
            "monitor snapshot during reset and after release at ready/C-valid/grant-ready/"
            "block-miss-req observation points"
        ),
        "valid_condition": (
            "compared=True after independent reset-recovery comparison; perf values are not "
            "used as reset-clear criteria"
        ),
        "comparison_location": "env monitor/checker for C-RESET-RECOVER -> sample_reset()",
    },
    "writeback_queue.block": {
        "legal_stimulus": "4-lane conflict_check same/exact/same-block/different-block/valid=0 while entry occupied",
        "sample_phase": "auxiliary observation at conflict_check input / block_miss_req output",
        "valid_condition": "capture=False; no confirmed expected while WQ-MISS-BLOCK granularity is open",
        "comparison_location": "local report() only; pending design-owner granularity decision",
    },
    "writeback_queue.addr_conflict": {
        "legal_stimulus": "io_req_bits_addr driven to exact A, same-block offset A', different block B, and valid=0",
        "sample_phase": "auxiliary observation of combinational io_req_ready",
        "valid_condition": "capture=False; no confirmed expected while WQ-ADDR-CONFLICT granularity is open",
        "comparison_location": "local report() only; pending design-owner granularity decision",
    },
    "writeback_queue.perf": {
        "legal_stimulus": "request accepts and occupancy 0..18 including threshold boundaries and count==4 gap",
        "sample_phase": "auxiliary observation of io_perf_0..4_value after the two-stage register latency",
        "valid_condition": "capture=False; WQ-PERF contract is open/inferred, not a pass/fail oracle",
        "comparison_location": "local report() only; pending design-owner perf contract",
    },
    "writeback_queue.reset_inflight": {
        "legal_stimulus": "async reset while C incomplete or waiting D ack",
        "sample_phase": "auxiliary observation of reset level and pre/post C valid/D ready/source",
        "valid_condition": "capture=False; WQ-RESET-INFLIGHT cancel semantics is open",
        "comparison_location": "local report() only; pending user/design-owner reset contract",
    },
}


# ---------------------------------------------------------------------------
# Declarative coverage groups
# ---------------------------------------------------------------------------

REQUEST_GROUP = CoverGroupDef(
    "request",
    (
        CoverPointDef(
            "req_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-REQ-ACCEPT WQ-SC-REQ-HANDSHAKE valid input",
        ),
        CoverPointDef(
            "req_ready",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-REQ-ACCEPT WQ-SC-REQ-HANDSHAKE ready/backpressure observation",
        ),
        CoverPointDef(
            "accept",
            {"not_accepted": Bin.values(0), "accepted": Bin.values(1)},
            description="C-REQ-ACCEPT WQ-SC-REQ-HANDSHAKE rising-edge valid&&ready acceptance",
        ),
        CoverPointDef(
            "req_outcome",
            {
                "idle": Bin.values(0),
                "accepted": Bin.values(1),
                "blocked_ready_low": Bin.values(2),
                "valid_ready_hold": Bin.values(3),
            },
            description=(
                "C-REQ-ACCEPT WQ-SC-REQ-HANDSHAKE WQ-SC-REQ-CAPACITY "
                "accepted/blocked/idle outcome domains"
            ),
        ),
        CoverPointDef(
            "addr_bit6",
            {"channel0": Bin.values(0), "channel1": Bin.values(1)},
            description="C-CHANNEL WQ-SC-CHANNEL-SELECT addr[6] channel selection input",
        ),
        CoverPointDef(
            "param",
            {f"param_{value}": Bin.values(value) for value in range(8)},
            description="C-RESP-TYPE WQ-SC-RESP-PARAM-BOUNDARY param 0..7 boundary coverage",
        ),
        CoverPointDef(
            "voluntary",
            {"probe": Bin.values(0), "release": Bin.values(1)},
            description="C-LIFECYCLE WQ-SC-LIFECYCLE-PROBE WQ-SC-LIFECYCLE-ACK voluntary input",
        ),
        CoverPointDef(
            "has_data",
            {"no_data": Bin.values(0), "with_data": Bin.values(1)},
            description="C-MULTIBEAT WQ-SC-MULTIBEAT-ORDER hasData input",
        ),
        CoverPointDef(
            "corrupt",
            {"clean": Bin.values(0), "corrupt": Bin.values(1)},
            description="C-RESP-TYPE WQ-SC-RESP-PARAM-BOUNDARY corrupt input",
        ),
        CoverPointDef(
            "occupancy",
            {f"occupancy_{value}": Bin.values(value) for value in range(19)},
            description="C-REQ-ACCEPT WQ-SC-REQ-CAPACITY 0..18 entry occupancy boundary",
        ),
        CoverPointDef(
            "source",
            {
                f"source_0x{source:02x}": Bin.values(source)
                for source in range(0x11, 0x23)
            },
            description=(
                "C-REQ-ACCEPT WQ-SC-REQ-CAPACITY source identity 0x11..0x22 "
                "including index 14/15 boundary"
            ),
        ),
    ),
)


RELEASE_GROUP = CoverGroupDef(
    "release",
    (
        CoverPointDef(
            "opcode",
            {
                "ProbeAck": Bin.values(4),
                "ProbeAckData": Bin.values(5),
                "Release": Bin.values(6),
                "ReleaseData": Bin.values(7),
            },
            description="C-RESP-TYPE WQ-SC-RESP-OPCODE opcode mapping 4/5/6/7",
        ),
        CoverPointDef(
            "channel",
            {"channel0": Bin.values(0), "channel1": Bin.values(1)},
            description="C-CHANNEL WQ-SC-CHANNEL-SELECT addr[6] selected C channel",
        ),
        CoverPointDef(
            "voluntary",
            {"probe": Bin.values(0), "release": Bin.values(1)},
            description="C-RESP-TYPE WQ-SC-LIFECYCLE-PROBE voluntary response domain",
        ),
        CoverPointDef(
            "has_data",
            {"no_data": Bin.values(0), "with_data": Bin.values(1)},
            description="C-MULTIBEAT WQ-SC-MULTIBEAT-ORDER response data domain",
        ),
        CoverPointDef(
            "param",
            {f"param_{value}": Bin.values(value) for value in range(8)},
            description=(
                "C-RESP-TYPE WQ-SC-RESP-PARAM-BOUNDARY param passthrough "
                "independent of opcode, values 0..7"
            ),
        ),
        CoverPointDef(
            "corrupt",
            {"clean": Bin.values(0), "corrupt": Bin.values(1)},
            description="C-RESP-TYPE WQ-SC-RESP-PARAM-BOUNDARY corrupt passthrough",
        ),
        CoverPointDef(
            "size",
            {"size_64B": Bin.values(6)},
            description="C-RESP-TYPE WQ-SC-RESP-PARAM-BOUNDARY valid-beat size=6 (64B)",
        ),
        CoverPointDef(
            "addr_bit6",
            {"channel0": Bin.values(0), "channel1": Bin.values(1)},
            description="C-CHANNEL WQ-SC-CHANNEL-SELECT saved address bit6",
        ),
        CoverPointDef(
            "addr_high_bit",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-RESP-TYPE WQ-SC-RESP-PARAM-BOUNDARY address bit47 full-width passthrough",
        ),
        CoverPointDef(
            "source",
            {
                f"source_0x{source:02x}": Bin.values(source)
                for source in range(0x11, 0x23)
            },
            description=(
                "C-REQ-ACCEPT WQ-SC-REQ-CAPACITY C response source identity "
                "0x11..0x22 including 5-bit/6-bit boundary"
            ),
        ),
        CoverPointDef(
            "opcode_channel",
            {
                "ProbeAck_ch0": Bin.values(8),
                "ProbeAck_ch1": Bin.values(9),
                "ProbeAckData_ch0": Bin.values(10),
                "ProbeAckData_ch1": Bin.values(11),
                "Release_ch0": Bin.values(12),
                "Release_ch1": Bin.values(13),
                "ReleaseData_ch0": Bin.values(14),
                "ReleaseData_ch1": Bin.values(15),
            },
            description=(
                "C-RESP-TYPE C-CHANNEL WQ-SC-RESP-OPCODE WQ-SC-CHANNEL-SELECT "
                "key cross: opcode x channel encoded as (opcode<<1)|channel"
            ),
        ),
        CoverPointDef(
            "channel_voluntary",
            {
                "ch0_probe": Bin.values(0),
                "ch0_release": Bin.values(1),
                "ch1_probe": Bin.values(2),
                "ch1_release": Bin.values(3),
            },
            description=(
                "C-CHANNEL C-LIFECYCLE WQ-SC-CHANNEL-SELECT WQ-SC-LIFECYCLE-PROBE "
                "key cross: channel x voluntary encoded as (channel<<1)|voluntary"
            ),
        ),
    ),
)


ACK_GROUP = CoverGroupDef(
    "ack",
    (
        CoverPointDef(
            "release_complete",
            {"incomplete": Bin.values(0), "complete": Bin.values(1)},
            description=(
                "C-LIFECYCLE WQ-SC-LIFECYCLE-ACK WQ-SC-LIFECYCLE-HOLD "
                "release completed vs held/incomplete result domain"
            ),
        ),
        CoverPointDef(
            "ack_kind",
            {
                "matched_source": Bin.values(0),
                "wrong_source": Bin.values(1),
                "valid_low": Bin.values(2),
                "premature_ack": Bin.values(3),
                "probe_no_ack": Bin.values(4),
            },
            description=(
                "C-LIFECYCLE WQ-SC-LIFECYCLE-ACK WQ-SC-LIFECYCLE-PROBE "
                "matched/wrong-source/valid=0/premature/probe-no-ack result domains"
            ),
        ),
        CoverPointDef(
            "voluntary",
            {"probe": Bin.values(0), "release": Bin.values(1)},
            description="C-LIFECYCLE WQ-SC-LIFECYCLE-PROBE ack obligation by voluntary",
        ),
        CoverPointDef(
            "has_data",
            {"no_data": Bin.values(0), "with_data": Bin.values(1)},
            description="C-LIFECYCLE WQ-SC-LIFECYCLE-ACK hasData 0/1 ack paths",
        ),
        CoverPointDef(
            "channel",
            {"channel0": Bin.values(0), "channel1": Bin.values(1)},
            description="C-LIFECYCLE WQ-SC-LIFECYCLE-ACK C/D channel observation",
        ),
    ),
)


MULTIBEAT_GROUP = CoverGroupDef(
    "multibeat",
    (
        CoverPointDef(
            "has_data",
            {"no_data": Bin.values(0), "with_data": Bin.values(1)},
            description="C-MULTIBEAT WQ-SC-MULTIBEAT-ORDER hasData 1/0 beat count domain",
        ),
        CoverPointDef(
            "beat_index",
            {"first": Bin.values(0), "second": Bin.values(1)},
            description="C-MULTIBEAT WQ-SC-MULTIBEAT-ORDER beat index 0/1",
        ),
        CoverPointDef(
            "beat_count",
            {"single": Bin.values(1), "double": Bin.values(2)},
            description="C-MULTIBEAT WQ-SC-MULTIBEAT-ORDER 1 beat vs 2 beat response",
        ),
        CoverPointDef(
            "stall",
            {"not_stalled": Bin.values(0), "stalled": Bin.values(1)},
            description="C-MULTIBEAT WQ-SC-MULTIBEAT-STALL valid&&!ready backpressure cycles",
        ),
        CoverPointDef(
            "last_beat",
            {"not_last": Bin.values(0), "last": Bin.values(1)},
            description="C-MULTIBEAT WQ-SC-MULTIBEAT-ORDER final beat handshake and withdrawal",
        ),
        CoverPointDef(
            "data_zero",
            {"nonzero": Bin.values(0), "zero": Bin.values(1)},
            description="C-MULTIBEAT WQ-SC-MULTIBEAT-ORDER hasData=0 data=0 / hasData=1 data halves",
        ),
        CoverPointDef(
            "has_data_beat",
            {
                "no_data_single": Bin.values(0),
                "with_data_low": Bin.values(1),
                "with_data_high": Bin.values(2),
            },
            description=(
                "C-MULTIBEAT WQ-SC-MULTIBEAT-ORDER key cross: hasData x beat "
                "(single/no-data, first/low half, second/high half)"
            ),
        ),
    ),
)


ARB_GROUP = CoverGroupDef(
    "arb",
    (
        CoverPointDef(
            "lock_active",
            {"not_locked": Bin.values(0), "locked": Bin.values(1)},
            description="C-ARB WQ-SC-ARB-LOCK hasData=1 first-beat lock state",
        ),
        CoverPointDef(
            "channel",
            {"channel0": Bin.values(0), "channel1": Bin.values(1)},
            description="C-ARB WQ-SC-ARB-LOCK independent per-channel arbitration",
        ),
        CoverPointDef(
            "multi_entry",
            {"single": Bin.values(0), "multiple": Bin.values(1)},
            description="C-ARB WQ-SC-ARB-LOCK multiple entries competing on one channel",
        ),
        CoverPointDef(
            "has_data",
            {"no_data": Bin.values(0), "with_data": Bin.values(1)},
            description="C-ARB WQ-SC-ARB-LOCK multi-beat vs single-beat arbitration",
        ),
    ),
)


RESET_GROUP = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset_active",
            {"released": Bin.values(0), "asserted": Bin.values(1)},
            description="C-RESET-RECOVER WQ-SC-RESET-RECOVER async reset asserted/released",
        ),
        CoverPointDef(
            "post_reset_ready",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-RESET-RECOVER WQ-SC-RESET-RECOVER post-reset io_req_ready",
        ),
        CoverPointDef(
            "post_reset_release_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-RESET-RECOVER WQ-SC-RESET-RECOVER post-reset C valid=0 observation",
        ),
        CoverPointDef(
            "post_reset_grant_ready",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-RESET-RECOVER WQ-SC-RESET-RECOVER post-reset grant ready=0 observation",
        ),
        CoverPointDef(
            "post_reset_block",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-RESET-RECOVER WQ-SC-RESET-RECOVER post-reset block_miss_req=0 observation",
        ),
        CoverPointDef(
            "phase",
            {"idle_reset": Bin.values(0), "post_complete_reset": Bin.values(1)},
            description="C-RESET-RECOVER WQ-SC-RESET-RECOVER idle vs post-completion reset phases",
        ),
        CoverPointDef(
            "first_source",
            {"source_0x11": Bin.values(0x11)},
            description="C-RESET-RECOVER WQ-SC-RESET-RECOVER first source after reset is 0x11",
        ),
    ),
)


# Pending-observation auxiliary group: WQ-MISS-BLOCK granularity is open, so
# these bins are never treated as confirmed expected or formal functional
# coverage.  Instantiate with capture=False and use report() locally only.
BLOCK_OBSERVATION_GROUP = CoverGroupDef(
    "block",
    (
        CoverPointDef(
            "conflict_relation",
            {
                "exact_addr": Bin.values(0),
                "same_block_diff_offset": Bin.values(1),
                "different_block": Bin.values(2),
                "valid_low": Bin.values(3),
            },
            description=(
                "C-MISS-BLOCK WQ-SC-MISS-BLOCK-GRANULARITY pending observation "
                "(granularity open; not confirmed expected)"
            ),
        ),
        CoverPointDef(
            "block_result",
            {"allowed": Bin.values(0), "blocked": Bin.values(1)},
            description=(
                "C-MISS-BLOCK WQ-SC-MISS-BLOCK-GRANULARITY observed "
                "io_block_miss_req level only, pending independent granularity"
            ),
        ),
        CoverPointDef(
            "lane",
            {f"lane_{lane}": Bin.values(lane) for lane in range(4)},
            description="C-MISS-BLOCK WQ-SC-MISS-BLOCK-GRANULARITY 4-lane independence observation",
        ),
    ),
)


# Pending-observation auxiliary groups for open/deferred checkpoints.  These
# satisfy checkpoint-to-coverage traceability without asserting confirmed
# expectations; instantiate with capture=False and inspect via report() only.
ADDR_CONFLICT_OBSERVATION_GROUP = CoverGroupDef(
    "addr_conflict",
    (
        CoverPointDef(
            "req_addr_relation",
            {
                "exact_addr": Bin.values(0),
                "same_block_diff_offset": Bin.values(1),
                "different_block": Bin.values(2),
                "valid_low": Bin.values(3),
            },
            description=(
                "C-ADDR-CONFLICT WQ-SC-ADDR-GRANULARITY pending observation "
                "(WQ-ADDR-CONFLICT granularity open; RTL behavior is not expected)"
            ),
        ),
        CoverPointDef(
            "req_ready_observed",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description=(
                "C-ADDR-CONFLICT WQ-SC-ADDR-GRANULARITY observed io_req_ready "
                "level only, pending independent granularity decision"
            ),
        ),
    ),
)


PERF_OBSERVATION_GROUP = CoverGroupDef(
    "perf",
    (
        CoverPointDef(
            "perf_index",
            {f"perf_{index}": Bin.values(index) for index in range(5)},
            description=(
                "C-PERF WQ-SC-PERF-EVENTS pending observation of io_perf_0..4_value "
                "(WQ-PERF contract open/inferred)"
            ),
        ),
        CoverPointDef(
            "perf_bit0",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description=(
                "C-PERF WQ-SC-PERF-EVENTS observed perf bit0 level only, "
                "not a confirmed perf oracle"
            ),
        ),
        CoverPointDef(
            "occupancy_band",
            {
                "lt4": Bin.values(0),
                "count4_gap": Bin.values(1),
                "5to9": Bin.values(2),
                "10to13": Bin.values(3),
                "14to18": Bin.values(4),
            },
            description=(
                "C-PERF WQ-SC-PERF-EVENTS observed occupancy threshold band "
                "including count==4 gap, pending independent perf contract"
            ),
        ),
    ),
)


RESET_INFLIGHT_OBSERVATION_GROUP = CoverGroupDef(
    "reset_inflight",
    (
        CoverPointDef(
            "inflight_state",
            {"c_incomplete": Bin.values(0), "waiting_ack": Bin.values(1)},
            description=(
                "C-RESET-INFLIGHT WQ-SC-RESET-INFLIGHT pending observation of "
                "reset while C incomplete or waiting D ack (cancel semantics open)"
            ),
        ),
        CoverPointDef(
            "reset_active",
            {"released": Bin.values(0), "asserted": Bin.values(1)},
            description=(
                "C-RESET-INFLIGHT WQ-SC-RESET-INFLIGHT observed async reset "
                "asserted/released level only"
            ),
        ),
        CoverPointDef(
            "post_reset_c_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description=(
                "C-RESET-INFLIGHT WQ-SC-RESET-INFLIGHT observed C valid after reset; "
                "RTL clearing is not a correctness proof"
            ),
        ),
    ),
)


# Direct raw-pin auxiliary observation group used by create_signal_execution().
# It is capture=False and its bins match the raw DUT port values exactly.
SIGNAL_OBSERVATION_GROUP = CoverGroupDef(
    "signal_observation",
    (
        CoverPointDef(
            "req_ready",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="auxiliary raw-pin observation of io_req_ready (capture=False)",
        ),
        CoverPointDef(
            "release0_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="auxiliary raw-pin observation of io_mem_release_0_valid (capture=False)",
        ),
        CoverPointDef(
            "release1_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="auxiliary raw-pin observation of io_mem_release_1_valid (capture=False)",
        ),
        CoverPointDef(
            "grant0_ready",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="auxiliary raw-pin observation of io_mem_grant_0_ready (capture=False)",
        ),
        CoverPointDef(
            "grant1_ready",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="auxiliary raw-pin observation of io_mem_grant_1_ready (capture=False)",
        ),
        CoverPointDef(
            "block0",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="auxiliary raw-pin observation of io_block_miss_req_0 (capture=False)",
        ),
    ),
)


GROUP_DEFINITIONS: Dict[str, CoverGroupDef] = {
    "request": REQUEST_GROUP,
    "release": RELEASE_GROUP,
    "ack": ACK_GROUP,
    "multibeat": MULTIBEAT_GROUP,
    "arb": ARB_GROUP,
    "reset": RESET_GROUP,
    "block": BLOCK_OBSERVATION_GROUP,
    "addr_conflict": ADDR_CONFLICT_OBSERVATION_GROUP,
    "perf": PERF_OBSERVATION_GROUP,
    "reset_inflight": RESET_INFLIGHT_OBSERVATION_GROUP,
    "signal_observation": SIGNAL_OBSERVATION_GROUP,
}


FORMAL_GROUP_NAMES: Sequence[str] = (
    "request",
    "release",
    "ack",
    "multibeat",
    "arb",
    "reset",
)


AUXILIARY_GROUP_NAMES: Sequence[str] = (
    "block",
    "addr_conflict",
    "perf",
    "reset_inflight",
)


def _sample(group: Any, fields: Mapping[str, Any]) -> None:
    """Sample one instantiated group using the current Toffee sample API.

    Toffee's declarative group sample method accepts either keyword fields or
    one field mapping; support both without changing the snapshot contents.
    """
    try:
        group.sample(**dict(fields))
    except TypeError:
        group.sample(dict(fields))


def _require_compared(snapshot: Mapping[str, Any], kind: str) -> None:
    if not snapshot.get("compared", False):
        raise ValueError(
            f"{kind} coverage sampling requires a monitor snapshot with compared=True "
            "(bins are sampled only after the independent comparison succeeds)"
        )


def _int(value: Any) -> int:
    return int(bool(value)) if isinstance(value, bool) else int(value)


class WritebackQueueCoverage:
    """Instantiated coverage groups and post-comparison sampling methods.

    The environment should pass :attr:`groups` to its single
    `Execution(backend, coverage=...)` and call the matching `sample_*`
    method from the monitor/consumer path with an immutable snapshot captured
    from real DUT ports.  Formal methods require `compared=True`; the block
    observation method is auxiliary and `capture=False`.
    """

    def __init__(self) -> None:
        self.groups: List[Any] = []
        self.by_name: Dict[str, Any] = {}
        for short_name in FORMAL_GROUP_NAMES:
            instance_name = f"writeback_queue.{short_name}"
            group = GROUP_DEFINITIONS[short_name].instantiate(instance_name)
            self.groups.append(group)
            self.by_name[instance_name] = group
        self.auxiliary: Dict[str, Any] = {}
        for short_name in AUXILIARY_GROUP_NAMES:
            instance_name = f"writeback_queue.{short_name}"
            group = self._instantiate_auxiliary(
                GROUP_DEFINITIONS[short_name], instance_name
            )
            self.auxiliary[instance_name] = group
            self.by_name[instance_name] = group
        self.block_observation = self.by_name["writeback_queue.block"]

    @staticmethod
    def _instantiate_auxiliary(group_def: CoverGroupDef, instance_name: str) -> Any:
        try:
            return group_def.instantiate(instance_name, capture=False)
        except TypeError:
            group = group_def.instantiate(instance_name)
            try:
                group.capture = False
            except Exception:
                pass
            return group

    # ------------------------------------------------------------------
    # Post-comparison transaction snapshot samplers
    # ------------------------------------------------------------------

    def sample_request(self, snapshot: Mapping[str, Any]) -> None:
        """Sample accepted/blocked request history after independent comparison.

        Required real-observation fields: req_valid, req_ready, addr_bit6,
        param, voluntary, has_data, corrupt, occupancy and source (source may
        be omitted when the event is not an accepted request).
        """
        _require_compared(snapshot, "request")
        accept = int(bool(snapshot["req_valid"]) and bool(snapshot["req_ready"]))
        if accept:
            outcome = 1
        elif not snapshot["req_valid"]:
            outcome = 0
        elif not snapshot["req_ready"] and snapshot.get("valid_ready_hold"):
            outcome = 3
        else:
            outcome = 2
        fields: Dict[str, Any] = {
            "req_valid": _int(snapshot["req_valid"]),
            "req_ready": _int(snapshot["req_ready"]),
            "accept": accept,
            "req_outcome": outcome,
            "addr_bit6": _int(snapshot["addr_bit6"]),
            "param": _int(snapshot["param"]),
            "voluntary": _int(snapshot["voluntary"]),
            "has_data": _int(snapshot["has_data"]),
            "corrupt": _int(snapshot["corrupt"]),
            "occupancy": _int(snapshot["occupancy"]),
            "source": (
                _int(snapshot["source"])
                if snapshot.get("source") is not None
                else -1
            ),
        }
        _sample(self.by_name["writeback_queue.request"], fields)

    def sample_release(self, snapshot: Mapping[str, Any]) -> None:
        """Sample one compared C response handshake snapshot."""
        _require_compared(snapshot, "release")
        opcode = _int(snapshot["opcode"])
        channel = _int(snapshot["channel"])
        voluntary = _int(snapshot["voluntary"])
        fields = {
            "opcode": opcode,
            "channel": channel,
            "voluntary": voluntary,
            "has_data": _int(snapshot["has_data"]),
            "param": _int(snapshot["param"]),
            "corrupt": _int(snapshot["corrupt"]),
            "size": _int(snapshot["size"]),
            "addr_bit6": _int(snapshot["addr_bit6"]),
            "addr_high_bit": _int(snapshot["addr_high_bit"]),
            "source": _int(snapshot["source"]),
            "opcode_channel": (opcode << 1) | channel,
            "channel_voluntary": (channel << 1) | voluntary,
        }
        _sample(self.by_name["writeback_queue.release"], fields)

    def sample_ack(self, snapshot: Mapping[str, Any]) -> None:
        """Sample one compared lifecycle/D-ack result snapshot."""
        _require_compared(snapshot, "ack")
        fields = {
            "release_complete": _int(snapshot["release_complete"]),
            "ack_kind": _int(snapshot["ack_kind"]),
            "voluntary": _int(snapshot["voluntary"]),
            "has_data": _int(snapshot["has_data"]),
            "channel": _int(snapshot["channel"]),
        }
        _sample(self.by_name["writeback_queue.ack"], fields)

    def sample_multibeat(self, snapshot: Mapping[str, Any]) -> None:
        """Sample one compared C beat/order/stall snapshot."""
        _require_compared(snapshot, "multibeat")
        has_data = _int(snapshot["has_data"])
        beat_index = _int(snapshot["beat_index"])
        if not has_data:
            cross = 0
        elif beat_index == 0:
            cross = 1
        else:
            cross = 2
        fields = {
            "has_data": has_data,
            "beat_index": beat_index,
            "beat_count": _int(snapshot["beat_count"]),
            "stall": _int(snapshot["stall"]),
            "last_beat": _int(snapshot["last_beat"]),
            "data_zero": _int(snapshot["data_zero"]),
            "has_data_beat": cross,
        }
        _sample(self.by_name["writeback_queue.multibeat"], fields)

    def sample_arb(self, snapshot: Mapping[str, Any]) -> None:
        """Sample one compared arbitration/lock snapshot."""
        _require_compared(snapshot, "arb")
        fields = {
            "lock_active": _int(snapshot["lock_active"]),
            "channel": _int(snapshot["channel"]),
            "multi_entry": _int(snapshot["multi_entry"]),
            "has_data": _int(snapshot["has_data"]),
        }
        _sample(self.by_name["writeback_queue.arb"], fields)

    def sample_reset(self, snapshot: Mapping[str, Any]) -> None:
        """Sample one compared reset-recovery observation snapshot."""
        _require_compared(snapshot, "reset")
        fields = {
            "reset_active": _int(snapshot["reset_active"]),
            "post_reset_ready": _int(snapshot["post_reset_ready"]),
            "post_reset_release_valid": _int(snapshot["post_reset_release_valid"]),
            "post_reset_grant_ready": _int(snapshot["post_reset_grant_ready"]),
            "post_reset_block": _int(snapshot["post_reset_block"]),
            "phase": _int(snapshot["phase"]),
            "first_source": _int(snapshot["first_source"]),
        }
        _sample(self.by_name["writeback_queue.reset"], fields)

    def sample_block_observation(self, snapshot: Mapping[str, Any]) -> None:
        """Record a pending-observation block snapshot (auxiliary only).

        WQ-MISS-BLOCK granularity is open.  This method records real port
        observations for local `report()` inspection; it does not require or
        imply a confirmed expected and never counts as formal functional
        coverage.
        """
        fields = {
            "conflict_relation": _int(snapshot["conflict_relation"]),
            "block_result": _int(snapshot["block_result"]),
            "lane": _int(snapshot["lane"]),
        }
        _sample(self.block_observation, fields)

    def sample_addr_conflict_observation(self, snapshot: Mapping[str, Any]) -> None:
        """Record a pending observation for open WQ-ADDR-CONFLICT granularity.

        Observation only; no confirmed expected exists until the design owner
        decides full-48-bit vs addr[47:6] granularity.
        """
        fields = {
            "req_addr_relation": _int(snapshot["req_addr_relation"]),
            "req_ready_observed": _int(snapshot["req_ready_observed"]),
        }
        _sample(self.by_name["writeback_queue.addr_conflict"], fields)

    def sample_perf_observation(self, snapshot: Mapping[str, Any]) -> None:
        """Record a pending observation for open/inferred WQ-PERF behavior."""
        fields = {
            "perf_index": _int(snapshot["perf_index"]),
            "perf_bit0": _int(snapshot["perf_bit0"]),
            "occupancy_band": _int(snapshot["occupancy_band"]),
        }
        _sample(self.by_name["writeback_queue.perf"], fields)

    def sample_reset_inflight_observation(self, snapshot: Mapping[str, Any]) -> None:
        """Record a pending observation for open WQ-RESET-INFLIGHT semantics."""
        fields = {
            "inflight_state": _int(snapshot["inflight_state"]),
            "reset_active": _int(snapshot["reset_active"]),
            "post_reset_c_valid": _int(snapshot["post_reset_c_valid"]),
        }
        _sample(self.by_name["writeback_queue.reset_inflight"], fields)

    def report(self, name: str = "writeback_queue.block") -> Any:
        """Return local report data for an auxiliary observation group."""
        group = self.by_name[name]
        report = getattr(group, "report", None)
        if report is None:
            raise RuntimeError(f"coverage group {name} does not expose report()")
        return report()


def create_signal_execution(
    backend: Any,
    clock: Any,
    dut: Any,
    *,
    strategy: str = "auto",
) -> Execution:
    """Bind a direct raw-pin auxiliary observation group to an Execution.

    This helper demonstrates the direct-signal binding path on real DUT pins
    with a capture=False auxiliary group.  Formal groups use the
    post-comparison monitor snapshot path above because their bins require
    handshake identity and comparison success.  The caller owns the single
    Execution and must not create a second one for the same backend.
    """
    group = SIGNAL_OBSERVATION_GROUP.instantiate(
        "writeback_queue.signal_observation", capture=False
    )
    group.bind(
        trigger=RisingEdge(clock),
        fields={
            "req_ready": dut.io_req_ready,
            "release0_valid": dut.io_mem_release_0_valid,
            "release1_valid": dut.io_mem_release_1_valid,
            "grant0_ready": dut.io_mem_grant_0_ready,
            "grant1_ready": dut.io_mem_grant_1_ready,
            "block0": dut.io_block_miss_req_0,
        },
        strategy=strategy,
    )
    return Execution(backend, coverage=[group])


__all__ = [
    "ACK_GROUP",
    "ADDR_CONFLICT_OBSERVATION_GROUP",
    "ARB_GROUP",
    "AUXILIARY_GROUP_NAMES",
    "BLOCK_OBSERVATION_GROUP",
    "FORMAL_GROUP_NAMES",
    "GROUP_DEFINITIONS",
    "GROUP_TRACEABILITY",
    "MULTIBEAT_GROUP",
    "PERF_OBSERVATION_GROUP",
    "RELEASE_GROUP",
    "REQUEST_GROUP",
    "RESET_GROUP",
    "RESET_INFLIGHT_OBSERVATION_GROUP",
    "SIGNAL_OBSERVATION_GROUP",
    "WritebackQueueCoverage",
    "COVERAGE_POLICY",
    "POINT_CONTRACTS",
    "create_signal_execution",
]
