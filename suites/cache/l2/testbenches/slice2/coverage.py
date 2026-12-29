"""Functional coverage model for the slice2 DUT.

The model samples normalized monitor/checker observations, never raw planned
stimulus.  Each formal point or cross has a 100 percent goal.  Open protocol or
microarchitecture questions are represented only by weight-zero diagnostic
points so they cannot be counted as formal hits.

Sampling entry point:
    coverage = Slice2FunctionalCoverage()
    coverage.sample("a_handshake", record, metadata={...})

``record`` must contain every point name in the selected group.  The record is
produced by the monitor/checker after the relevant real DUT observation or
comparison.  A point description states whether the count source is an
accepted stimulus, a DUT observation, or a completed comparison.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


FORMAL_GOAL = 100.0


def _point(
    name: str,
    values: tuple[str, ...],
    checkpoint: str,
    source_note: str,
    *,
    weight: int = 1,
) -> CoverPointDef:
    return CoverPointDef(
        name,
        {value: Bin.values(value) for value in values},
        weight=weight,
        goal=FORMAL_GOAL if weight > 0 else 0.0,
        description=f"[{checkpoint}] {source_note}",
    )


def _cross(
    name: str,
    points: tuple[str, str],
    include: tuple[tuple[str, str], ...],
    checkpoint: str,
    source_note: str,
) -> CrossDef:
    return CrossDef(
        name,
        points,
        include=include,
        goal=FORMAL_GOAL,
        description=f"[{checkpoint}] {source_note}",
    )


def _group(
    name: str,
    points: tuple[CoverPointDef, ...],
    checkpoint: str,
    source_note: str,
    crosses: tuple[CrossDef, ...] = (),
) -> CoverGroupDef:
    return CoverGroupDef(
        name,
        points,
        crosses,
        goal=FORMAL_GOAL,
        description=f"{checkpoint}: {source_note}",
    )


A_HANDSHAKE = _group(
    "a_handshake",
    (
        _point(
            "a_event",
            ("accepted", "backpressured", "resumed"),
            "CK-A-HANDSHAKE",
            "accepted A handshake or observed valid/ready stall history from the DUT snapshot",
        ),
        _point(
            "request_slot",
            ("first", "following"),
            "CK-A-HANDSHAKE",
            "accepted A transaction ordinal within the bounded two-request observation",
        ),
    ),
    "CK-A-HANDSHAKE",
    "A-channel acceptance, field stability, and recovery",
    (
        _cross(
            "event_x_slot",
            ("a_event", "request_slot"),
            (
                ("accepted", "first"),
                ("accepted", "following"),
                ("backpressured", "following"),
                ("resumed", "following"),
            ),
            "CK-A-HANDSHAKE",
            "two distinct accepted A transactions plus stall and recovery on the following request",
        ),
    ),
)


PREFETCH_REQ = _group(
    "prefetch_req",
    (
        _point(
            "prefetch_result",
            ("blocked_by_a", "accepted_after_a_clears"),
            "CK-PREFETCH-REQ",
            "actual prefetch ready/valid observation while A is asserted or cleared",
        ),
        _point(
            "a_valid",
            ("asserted", "clear"),
            "CK-PREFETCH-REQ",
            "actual A-valid level at the sampled prefetch event",
        ),
        _point(
            "pf_source_class",
            ("source_8", "source_9", "source_other"),
            "CK-PREFETCH-REQ",
            "diagnostic only: candidate pfSource classification; legal enum remains open",
            weight=0,
        ),
    ),
    "CK-PREFETCH-REQ",
    "A-over-prefetch priority and source classification",
    (
        _cross(
            "result_x_a_valid",
            ("prefetch_result", "a_valid"),
            (
                ("blocked_by_a", "asserted"),
                ("accepted_after_a_clears", "clear"),
            ),
            "CK-PREFETCH-REQ",
            "prefetch is blocked during A and accepted after A clears",
        ),
    ),
)


C_HANDSHAKE = _group(
    "c_handshake",
    (
        _point(
            "c_shape",
            ("single", "multi"),
            "CK-C-HANDSHAKE",
            "actual C transaction shape reconstructed from accepted beats",
        ),
        _point(
            "c_backpressure",
            ("none", "mid_transaction", "full_buffer"),
            "CK-C-HANDSHAKE",
            "ready-low history observed while the real C transaction was accepted",
        ),
        _point(
            "full_single_probe",
            ("observed",),
            "CK-C-HANDSHAKE",
            "diagnostic only: single-beat candidate presented while all four buffers are full",
            weight=0,
        ),
    ),
    "CK-C-HANDSHAKE",
    "single and two-beat C acceptance with backpressure recovery",
    (
        _cross(
            "shape_x_backpressure",
            ("c_shape", "c_backpressure"),
            (
                ("single", "none"),
                ("multi", "none"),
                ("multi", "mid_transaction"),
                ("multi", "full_buffer"),
            ),
            "CK-C-HANDSHAKE",
            "required single, multi, mid-transaction stall, and full-buffer recovery cases",
        ),
    ),
)


C_DATA = _group(
    "c_data",
    (
        _point(
            "data_path",
            ("assemble", "release", "refill", "non_release"),
            "CK-C-DATA",
            "actual accepted C transaction classified by the observed downstream data path",
        ),
        _point(
            "buffer_history",
            ("fresh", "reused"),
            "CK-C-DATA",
            "monitor history of whether the accepted C data used a fresh or reused entry",
        ),
    ),
    "CK-C-DATA",
    "four-entry C data assembly, release/refill effects, and entry reuse",
    (
        _cross(
            "path_x_history",
            ("data_path", "buffer_history"),
            (
                ("assemble", "fresh"),
                ("assemble", "reused"),
                ("release", "fresh"),
                ("refill", "fresh"),
                ("non_release", "fresh"),
            ),
            "CK-C-DATA",
            "assembled/reused data plus release, refill, and negative release paths",
        ),
    ),
)


C_CORRUPT = _group(
    "c_corrupt",
    (
        _point(
            "corrupt_input",
            ("clean", "corrupt"),
            "CK-C-CORRUPT",
            "accepted C input corrupt bit from the DUT handshake snapshot",
        ),
        _point(
            "error_effect",
            ("none", "flagged"),
            "CK-C-CORRUPT",
            "observed downstream clean or flagged effect for that accepted transaction",
        ),
        _point(
            "exact_error_marker",
            ("corrupt", "denied"),
            "CK-C-CORRUPT",
            "diagnostic only: exact downstream marker whose opcode mapping is still open",
            weight=0,
        ),
    ),
    "CK-C-CORRUPT",
    "clean/corrupt C propagation without claiming the open opcode mapping",
    (
        _cross(
            "input_x_effect",
            ("corrupt_input", "error_effect"),
            (("clean", "none"), ("corrupt", "flagged")),
            "CK-C-CORRUPT",
            "clean and corrupt accepted transactions with their compared error effect",
        ),
    ),
)


HIT_MISS = _group(
    "hit_miss",
    (
        _point(
            "access_case",
            ("cold_miss", "post_refill_hit", "distinct_address"),
            "CK-HIT-MISS",
            "actual compared directory/data outcome classified from observed D/B/tx behavior",
        ),
        _point(
            "channel_pressure",
            ("none", "tx_req_backpressure", "d_backpressure"),
            "CK-HIT-MISS",
            "ready-low history observed on the real tx_req or D output channel",
        ),
    ),
    "CK-HIT-MISS",
    "cold miss, post-refill hit, distinct address, and response backpressure",
    (
        _cross(
            "case_x_pressure",
            ("access_case", "channel_pressure"),
            (
                ("cold_miss", "none"),
                ("post_refill_hit", "none"),
                ("distinct_address", "none"),
                ("cold_miss", "tx_req_backpressure"),
                ("post_refill_hit", "d_backpressure"),
            ),
            "CK-HIT-MISS",
            "required hit/miss outcomes under normal and backpressured channels",
        ),
    ),
)


MSHR = _group(
    "mshr",
    (
        _point(
            "mshr_case",
            ("merge", "no_merge", "fill16", "full_stall", "recover", "retry_reissue"),
            "CK-MSHR",
            "actual compared MSHR history classified from accepted requests and observed tx/response counts",
        ),
        _point(
            "policy_probe",
            ("merge_condition", "allocation_order", "retry_cap"),
            "CK-MSHR",
            "diagnostic only: policy details that lack an independent microarchitecture contract",
            weight=0,
        ),
    ),
    "CK-MSHR",
    "merge/no-merge, capacity 16, recovery, and retry behavior",
)


REPLACE = _group(
    "replace",
    (
        _point(
            "replace_case",
            ("fill8", "evict9", "install"),
            "CK-REPLACE",
            "actual compared same-set request history and observed eviction/install effect",
        ),
        _point(
            "replace_result",
            ("no_eviction", "eviction_once", "new_tag_accessible"),
            "CK-REPLACE",
            "observed eviction count or post-install accessibility from the real DUT",
        ),
        _point(
            "victim_policy_probe",
            ("victim", "dirty"),
            "CK-REPLACE",
            "diagnostic only: victim choice and dirty writeback rules remain open",
            weight=0,
        ),
    ),
    "CK-REPLACE",
    "eight-way fill, ninth-tag eviction, and install",
    (
        _cross(
            "case_x_result",
            ("replace_case", "replace_result"),
            (
                ("fill8", "no_eviction"),
                ("evict9", "eviction_once"),
                ("install", "new_tag_accessible"),
            ),
            "CK-REPLACE",
            "each required replacement phase paired with its observed result",
        ),
    ),
)


ERROR = _group(
    "error",
    (
        _point(
            "error_pulse",
            ("once",),
            "CK-ERROR",
            "actual clean task completion observed with one error_valid pulse",
        ),
        _point(
            "clean_bits",
            ("clear",),
            "CK-ERROR",
            "actual error_bits_valid level sampled with the clean error event",
        ),
        _point(
            "address_check",
            ("matched",),
            "CK-ERROR",
            "actual error_bits_address compared with the accepted task address history",
        ),
        _point(
            "error_trigger_probe",
            ("tag", "data", "ecc", "poison"),
            "CK-ERROR",
            "diagnostic only: error-injection triggers lack a legal external contract",
            weight=0,
        ),
    ),
    "CK-ERROR",
    "clean error pulse, clean bits, and address comparison",
    (
        _cross(
            "pulse_x_address",
            ("error_pulse", "address_check"),
            (("once", "matched"),),
            "CK-ERROR",
            "one clean pulse whose reported address matched the input history",
        ),
    ),
)


HINT = _group(
    "hint",
    (
        _point(
            "hint_source",
            ("source_40", "source_63", "source_64", "source_7f"),
            "CK-HINT",
            "actual l1Hint sourceId observed at a delivered hint",
        ),
        _point(
            "hint_is_dcache",
            ("dcache", "non_dcache"),
            "CK-HINT",
            "actual isDcache bit sampled with the delivered hint",
        ),
        _point(
            "hint_data",
            ("no_data", "has_data"),
            "CK-HINT",
            "actual hasData bit sampled with the delivered hint",
        ),
        _point(
            "hint_delivery",
            ("once", "backpressured_then_once"),
            "CK-HINT",
            "actual ready-low history followed by one delivered hint",
        ),
        _point(
            "hint_trigger_probe",
            ("source_low", "event_rule"),
            "CK-HINT",
            "diagnostic only: trigger and low-source legality remain open",
            weight=0,
        ),
    ),
    "CK-HINT",
    "hint source boundaries, isDcache/hasData fields, and backpressure",
    (
        _cross(
            "source_x_dcache",
            ("hint_source", "hint_is_dcache"),
            (("source_63", "dcache"), ("source_64", "non_dcache")),
            "CK-HINT",
            "source boundary cases distinguished by isDcache",
        ),
        _cross(
            "delivery_x_data",
            ("hint_delivery", "hint_data"),
            (
                ("once", "no_data"),
                ("once", "has_data"),
                ("backpressured_then_once", "has_data"),
            ),
            "CK-HINT",
            "normal and backpressured hint deliveries across data-bearing hints",
        ),
    ),
)


PREFETCH_RESP = _group(
    "prefetch_resp",
    (
        _point(
            "prefetch_output",
            ("train", "response", "no_output"),
            "CK-PREFETCH-RESP",
            "actual DUT prefetch_train/response observation classified after a real request",
        ),
        _point(
            "prefetch_delivery",
            ("once", "backpressured_then_once"),
            "CK-PREFETCH-RESP",
            "actual prefetch response ready-low history followed by one delivery",
        ),
        _point(
            "qualification_probe",
            ("train_condition", "response_condition", "evict_fields"),
            "CK-PREFETCH-RESP",
            "diagnostic only: trigger and evict metadata contracts remain open",
            weight=0,
        ),
    ),
    "CK-PREFETCH-RESP",
    "prefetch training and response qualification, count, and backpressure",
    (
        _cross(
            "output_x_delivery",
            ("prefetch_output", "prefetch_delivery"),
            (
                ("train", "once"),
                ("response", "once"),
                ("response", "backpressured_then_once"),
            ),
            "CK-PREFETCH-RESP",
            "one training event plus normal and backpressured response delivery",
        ),
    ),
)


CDP = _group(
    "cdp",
    (
        _point(
            "cdp_case",
            ("refill_trigger", "negative_no_trigger"),
            "CK-CDP",
            "actual compared request history classified as refill-qualified or negative",
        ),
        _point(
            "cdp_result",
            ("is_hit_zero", "no_trigger"),
            "CK-CDP",
            "actual cdp trigger output or absence observed for the request",
        ),
        _point(
            "metadata_probe",
            ("hit_trigger", "pf_depth", "pf_source"),
            "CK-CDP",
            "diagnostic only: hit trigger and prefetch metadata rules remain open",
            weight=0,
        ),
    ),
    "CK-CDP",
    "refill CDP trigger, negative control, and metadata diagnostics",
    (
        _cross(
            "case_x_result",
            ("cdp_case", "cdp_result"),
            (
                ("refill_trigger", "is_hit_zero"),
                ("negative_no_trigger", "no_trigger"),
            ),
            "CK-CDP",
            "required positive refill trigger and negative no-trigger control",
        ),
    ),
)


B_RESP = _group(
    "b_resp",
    (
        _point(
            "b_delivery",
            ("unblocked", "backpressured_then_once"),
            "CK-B-RESP",
            "actual B ready-low history followed by one handshake",
        ),
        _point(
            "b_identity_check",
            ("matched",),
            "CK-B-RESP",
            "actual B address/data compared with the accepted request history",
        ),
        _point(
            "b_encoding_probe",
            ("opcode_param", "mshr_conflict"),
            "CK-B-RESP",
            "diagnostic only: B encoding and conflict rules remain open",
            weight=0,
        ),
    ),
    "CK-B-RESP",
    "B address/data comparison, count, and backpressure",
    (
        _cross(
            "delivery_x_identity",
            ("b_delivery", "b_identity_check"),
            (("unblocked", "matched"), ("backpressured_then_once", "matched")),
            "CK-B-RESP",
            "matched B response in normal and backpressured delivery",
        ),
    ),
)


D_RESP = _group(
    "d_resp",
    (
        _point(
            "d_delivery",
            ("unblocked", "backpressured_then_once"),
            "CK-D-RESP",
            "actual D ready-low history followed by one handshake",
        ),
        _point(
            "d_check",
            ("source_match", "data_match", "error_match", "count_once"),
            "CK-D-RESP",
            "actual D source/data/error comparison and bounded response count",
        ),
        _point(
            "d_protocol_probe",
            ("sink", "opcode"),
            "CK-D-RESP",
            "diagnostic only: sink/E and D opcode contracts remain open",
            weight=0,
        ),
    ),
    "CK-D-RESP",
    "D response handshake, payload checks, and backpressure",
    (
        _cross(
            "delivery_x_count",
            ("d_delivery", "d_check"),
            (
                ("unblocked", "count_once"),
                ("backpressured_then_once", "count_once"),
            ),
            "CK-D-RESP",
            "one D response in normal and backpressured delivery",
        ),
    ),
)


E_ACK = _group(
    "e_ack",
    (
        _point(
            "e_check",
            ("no_spurious_response",),
            "CK-E-ACK",
            "actual D/transaction count comparison after an E pulse",
        ),
        _point(
            "e_semantics_probe",
            ("release", "reuse", "nonmatching_sink"),
            "CK-E-ACK",
            "diagnostic only: E release, sink reuse, and mismatch semantics remain open",
            weight=0,
        ),
    ),
    "CK-E-ACK",
    "safe E observation while release and sink semantics stay open",
)


TX_REQ = _group(
    "tx_req",
    (
        _point(
            "tx_req_delivery",
            ("unblocked", "backpressured_then_once"),
            "CK-TX-REQ",
            "actual tx_req ready-low history followed by one handshake",
        ),
        _point(
            "tx_req_identity",
            ("matched",),
            "CK-TX-REQ",
            "actual tx_req address/txnID compared with the accepted request history",
        ),
        _point(
            "tx_req_count",
            ("once",),
            "CK-TX-REQ",
            "bounded tx_req count observed for one accepted request",
        ),
        _point(
            "tx_req_encoding_probe",
            ("opcode_credit_memattr",),
            "CK-TX-REQ",
            "diagnostic only: CHI request encoding contract remains open",
            weight=0,
        ),
    ),
    "CK-TX-REQ",
    "tx request delivery, identity, count, and backpressure",
    (
        _cross(
            "delivery_x_identity",
            ("tx_req_delivery", "tx_req_identity"),
            (("unblocked", "matched"), ("backpressured_then_once", "matched")),
            "CK-TX-REQ",
            "matched tx request in normal and backpressured delivery",
        ),
    ),
)


TX_RSP = _group(
    "tx_rsp",
    (
        _point(
            "tx_rsp_delivery",
            ("unblocked", "backpressured_then_once"),
            "CK-TX-RSP",
            "actual tx_rsp ready-low history followed by one handshake",
        ),
        _point(
            "tx_rsp_identity",
            ("matched",),
            "CK-TX-RSP",
            "actual tx_rsp target/txnID compared with request/response history",
        ),
        _point(
            "tx_rsp_count",
            ("once",),
            "CK-TX-RSP",
            "bounded tx_rsp count observed for one response event",
        ),
        _point(
            "tx_rsp_encoding_probe",
            ("opcode_resp_state",),
            "CK-TX-RSP",
            "diagnostic only: CHI response semantics remain open",
            weight=0,
        ),
    ),
    "CK-TX-RSP",
    "tx response delivery, identity, count, and backpressure",
    (
        _cross(
            "delivery_x_identity",
            ("tx_rsp_delivery", "tx_rsp_identity"),
            (("unblocked", "matched"), ("backpressured_then_once", "matched")),
            "CK-TX-RSP",
            "matched tx response in normal and backpressured delivery",
        ),
    ),
)


TX_DAT = _group(
    "tx_dat",
    (
        _point(
            "tx_dat_delivery",
            ("unblocked", "backpressured_then_once"),
            "CK-TX-DAT",
            "actual tx_dat ready-low history followed by ordered handshakes",
        ),
        _point(
            "tx_dat_order",
            ("ordered", "backpressured_ordered"),
            "CK-TX-DAT",
            "actual beat sequence reconstructed from accepted tx_dat handshakes",
        ),
        _point(
            "tx_dat_data_check",
            ("matched",),
            "CK-TX-DAT",
            "actual tx_dat data/be compared with input or refill history",
        ),
        _point(
            "tx_dat_protocol_probe",
            ("encoding", "data_check_poison"),
            "CK-TX-DAT",
            "diagnostic only: CHI encoding and data-check rules remain open",
            weight=0,
        ),
    ),
    "CK-TX-DAT",
    "multi-beat tx data order, payload, count, and backpressure",
    (
        _cross(
            "delivery_x_order",
            ("tx_dat_delivery", "tx_dat_order"),
            (
                ("unblocked", "ordered"),
                ("backpressured_then_once", "backpressured_ordered"),
            ),
            "CK-TX-DAT",
            "ordered tx data in normal and backpressured multi-beat delivery",
        ),
    ),
)


RX_RSP = _group(
    "rx_rsp",
    (
        _point(
            "rx_rsp_case",
            ("matched", "mismatch_control"),
            "CK-RX-RSP",
            "actual injected rx response txnID classification against active request history",
        ),
        _point(
            "rx_rsp_result",
            ("advanced", "unrelated_preserved", "sampled_once"),
            "CK-RX-RSP",
            "actual MSHR progress or unrelated state preservation observed after rx response",
        ),
        _point(
            "rx_rsp_probe",
            ("high4", "no_match"),
            "CK-RX-RSP",
            "diagnostic only: high txnID bits and unmatched-response semantics remain open",
            weight=0,
        ),
    ),
    "CK-RX-RSP",
    "matched rx response progress and unmatched control",
    (
        _cross(
            "case_x_result",
            ("rx_rsp_case", "rx_rsp_result"),
            (
                ("matched", "advanced"),
                ("matched", "sampled_once"),
                ("mismatch_control", "unrelated_preserved"),
            ),
            "CK-RX-RSP",
            "matched response progress plus preserved unrelated transaction",
        ),
    ),
)


RX_DAT = _group(
    "rx_dat",
    (
        _point(
            "rx_data_id",
            ("first", "middle", "last"),
            "CK-RX-DAT",
            "actual rx dataID observed at the DUT input sampling edge",
        ),
        _point(
            "rx_data_result",
            (
                "first_event",
                "middle_write",
                "last_event",
                "data_match",
                "error_propagated",
                "clean_control",
            ),
            "CK-RX-DAT",
            "actual refill/data/error consequence compared with the input beat history",
        ),
        _point(
            "rx_dat_probe",
            ("data_id_3", "duplicate_256"),
            "CK-RX-DAT",
            "diagnostic only: dataID 3 legality and 256-to-512 duplication remain open",
            weight=0,
        ),
    ),
    "CK-RX-DAT",
    "first/middle/last rx data, payload, clean and error propagation",
    (
        _cross(
            "id_x_result",
            ("rx_data_id", "rx_data_result"),
            (
                ("first", "first_event"),
                ("middle", "middle_write"),
                ("last", "last_event"),
                ("first", "data_match"),
                ("last", "error_propagated"),
                ("last", "clean_control"),
            ),
            "CK-RX-DAT",
            "ordered first/middle/last behavior plus payload and error comparisons",
        ),
    ),
)


RX_SNP = _group(
    "rx_snp",
    (
        _point(
            "rx_snp_delivery",
            ("accepted", "backpressured_then_accepted"),
            "CK-RX-SNP",
            "actual rx snoop ready-low history followed by one handshake",
        ),
        _point(
            "rx_snp_count",
            ("once",),
            "CK-RX-SNP",
            "bounded snoop acceptance count observed for the injected request",
        ),
        _point(
            "rx_snp_probe",
            ("matching", "response_release", "no_match"),
            "CK-RX-SNP",
            "diagnostic only: snoop matching and response semantics remain open",
            weight=0,
        ),
    ),
    "CK-RX-SNP",
    "snoop handshake, count, and queue backpressure",
)


PCRD = _group(
    "pcrd",
    (
        _point(
            "pcredit_phase",
            ("before_grant", "after_grant"),
            "CK-PCRD",
            "actual credit query/grant phase observed on the DUT interface",
        ),
        _point(
            "pcredit_effect",
            ("blocked", "sent_once"),
            "CK-PCRD",
            "actual tx request effect observed before and after the grant",
        ),
        _point(
            "pcredit_port_scope",
            ("expected_port_only",),
            "CK-PCRD",
            "actual query port set compared with the requesting MSHR port history",
        ),
        _point(
            "pcredit_probe",
            ("timing", "encoding"),
            "CK-PCRD",
            "diagnostic only: credit timing and encoding contracts remain open",
            weight=0,
        ),
    ),
    "CK-PCRD",
    "credit query ownership and grant-gated tx progress",
    (
        _cross(
            "phase_x_effect",
            ("pcredit_phase", "pcredit_effect"),
            (("before_grant", "blocked"), ("after_grant", "sent_once")),
            "CK-PCRD",
            "tx request is blocked before grant and sent once after grant",
        ),
    ),
)


STAT_REFILL = _group(
    "stat_refill",
    (
        _point(
            "refill_trigger",
            ("first_last", "middle", "non_grantfirst"),
            "CK-STAT-REFILL",
            "actual rx dataID and MSHR grant phase observed at the refill decision",
        ),
        _point(
            "refill_result",
            ("latency_match", "single_pulse", "no_pulse"),
            "CK-STAT-REFILL",
            "actual dataRefill pulse/latency compared with the input cycle history",
        ),
        _point(
            "refill_high48_probe",
            ("observed",),
            "CK-STAT-REFILL",
            "diagnostic only: timer bits above the exported 16-bit field are unobservable",
            weight=0,
        ),
    ),
    "CK-STAT-REFILL",
    "dataRefill trigger, exclusion, latency, and single-pulse behavior",
    (
        _cross(
            "trigger_x_result",
            ("refill_trigger", "refill_result"),
            (
                ("first_last", "latency_match"),
                ("first_last", "single_pulse"),
                ("middle", "no_pulse"),
                ("non_grantfirst", "no_pulse"),
            ),
            "CK-STAT-REFILL",
            "positive first/last refill plus middle and phase exclusions",
        ),
    ),
)


STAT_MISS = _group(
    "stat_miss",
    (
        _point(
            "miss_case",
            ("source2", "source3", "other_source", "release_clear", "multiple_or"),
            "CK-STAT-MISS",
            "actual active MSHR request-source history classified at the l2Miss output",
        ),
        _point(
            "l2miss_value",
            ("set", "clear"),
            "CK-STAT-MISS",
            "actual io_l2Miss level observed for that MSHR history",
        ),
    ),
    "CK-STAT-MISS",
    "l2Miss source selection, clear, and OR behavior",
    (
        _cross(
            "case_x_value",
            ("miss_case", "l2miss_value"),
            (
                ("source2", "set"),
                ("source3", "set"),
                ("other_source", "clear"),
                ("release_clear", "clear"),
                ("multiple_or", "set"),
            ),
            "CK-STAT-MISS",
            "required l2Miss set/clear and multiple-MSHR OR cases",
        ),
    ),
)


STAT_PERF = _group(
    "stat_perf",
    (
        _point(
            "perf_observation",
            ("six_bit_clock_only",),
            "CK-STAT-PERF",
            "actual perf output width and clock-edge change observation from the real DUT",
        ),
        _point(
            "perf_probe",
            ("event_map", "latency", "wrap", "no_reset"),
            "CK-STAT-PERF",
            "diagnostic only: event map, latency, wrap, and reset behavior remain open",
            weight=0,
        ),
    ),
    "CK-STAT-PERF",
    "observable perf output shape while event semantics remain open",
)


BORE_CTRL = _group(
    "bore_ctrl",
    (
        _point(
            "bore_ctrl_effect",
            ("no_spurious_top_level_transaction",),
            "CK-BORE-CTRL",
            "actual top-level transaction count during driven SRAM control inputs",
        ),
        _point(
            "bore_ctrl_probe",
            ("bank_map", "internal_effect"),
            "CK-BORE-CTRL",
            "diagnostic only: bank-control semantics and internal effects remain open",
            weight=0,
        ),
    ),
    "CK-BORE-CTRL",
    "safe top-level non-interference check for SRAM controls",
)


BORE_MBIST = _group(
    "bore_mbist",
    (
        _point(
            "mbist_array_domain",
            ("directory", "data_storage", "out_of_range"),
            "CK-BORE-MBIST",
            "actual bore array selector observed at the top-level request",
        ),
        _point(
            "mbist_result",
            ("ack", "outdata_high_zero", "quiet"),
            "CK-BORE-MBIST",
            "actual bore ack/outdata response compared with the selected array domain",
        ),
        _point(
            "mbist_ack_model",
            ("registered_combined_once",),
            "CK-BORE-MBIST",
            "actual ack timing and OR behavior compared with the request history",
        ),
        _point(
            "mbist_probe",
            ("all", "internal_spread", "normal_access_mutex"),
            "CK-BORE-MBIST",
            "diagnostic only: broadcast, internal spread, and mutex semantics remain open",
            weight=0,
        ),
    ),
    "CK-BORE-MBIST",
    "Directory/DataStorage MBIST ack, outdata, range exclusion, and timing",
    (
        _cross(
            "domain_x_result",
            ("mbist_array_domain", "mbist_result"),
            (
                ("directory", "ack"),
                ("data_storage", "outdata_high_zero"),
                ("out_of_range", "quiet"),
            ),
            "CK-BORE-MBIST",
            "each required array domain paired with its observed response",
        ),
    ),
)


RESET = _group(
    "reset",
    (
        _point(
            "reset_case",
            ("idle_outputs", "prefilled_sram", "released"),
            "CK-RESET",
            "actual reset or post-reset observation point from the DUT",
        ),
        _point(
            "reset_result",
            ("outputs_reset", "data_preserved", "accepted"),
            "CK-RESET",
            "actual output, SRAM preservation, or new-request result compared with reset history",
        ),
        _point(
            "reset_probe",
            ("no_reset_bits", "timing"),
            "CK-RESET",
            "diagnostic only: unreset values and pulse/release timing remain open",
            weight=0,
        ),
    ),
    "CK-RESET",
    "idle reset outputs, SRAM persistence, and post-reset acceptance",
    (
        _cross(
            "case_x_result",
            ("reset_case", "reset_result"),
            (
                ("idle_outputs", "outputs_reset"),
                ("prefilled_sram", "data_preserved"),
                ("released", "accepted"),
            ),
            "CK-RESET",
            "each required reset phase paired with its observed result",
        ),
    ),
)


RESET_CANCEL = _group(
    "reset_cancel",
    (
        _point(
            "cancel_safety",
            ("old_response_not_attributed_to_new",),
            "CK-RESET-CANCEL",
            "actual old/new transaction identity comparison across a real reset",
        ),
        _point(
            "cancel_probe",
            ("old_state", "stale_response", "new_completion"),
            "CK-RESET-CANCEL",
            "diagnostic only: cancel, stale cleanup, and new completion rules remain open",
            weight=0,
        ),
    ),
    "CK-RESET-CANCEL",
    "identity-isolation safety across reset while cancel semantics remain open",
)


LEGAL_DOMAIN = _group(
    "legal_domain",
    (
        _point(
            "legal_domain_probe",
            ("a", "c", "bde", "txrx", "prefetch", "credit_mbist"),
            "CK-LEGAL-DOMAIN",
            "open requirement: legal domains require an independent contract; "
            "do not sample this point from an unconfirmed assumption",
        ),
    ),
    "CK-LEGAL-DOMAIN",
    "open legal-domain review; no formal coverage goal is claimed",
)


COVERAGE_DEFS: dict[str, CoverGroupDef] = {
    "a_handshake": A_HANDSHAKE,
    "prefetch_req": PREFETCH_REQ,
    "c_handshake": C_HANDSHAKE,
    "c_data": C_DATA,
    "c_corrupt": C_CORRUPT,
    "hit_miss": HIT_MISS,
    "mshr": MSHR,
    "replace": REPLACE,
    "error": ERROR,
    "hint": HINT,
    "prefetch_resp": PREFETCH_RESP,
    "cdp": CDP,
    "b_resp": B_RESP,
    "d_resp": D_RESP,
    "e_ack": E_ACK,
    "tx_req": TX_REQ,
    "tx_rsp": TX_RSP,
    "tx_dat": TX_DAT,
    "rx_rsp": RX_RSP,
    "rx_dat": RX_DAT,
    "rx_snp": RX_SNP,
    "pcrd": PCRD,
    "stat_refill": STAT_REFILL,
    "stat_miss": STAT_MISS,
    "stat_perf": STAT_PERF,
    "bore_ctrl": BORE_CTRL,
    "bore_mbist": BORE_MBIST,
    "reset": RESET,
    "reset_cancel": RESET_CANCEL,
    "legal_domain": LEGAL_DOMAIN,
}


COVERAGE_REQUIREMENTS: dict[str, tuple[str, str]] = {
    "FC-A-HANDSHAKE": ("CK-A-HANDSHAKE", "a_handshake"),
    "FC-PREFETCH-REQ": ("CK-PREFETCH-REQ", "prefetch_req"),
    "FC-C-HANDSHAKE": ("CK-C-HANDSHAKE", "c_handshake"),
    "FC-C-DATA": ("CK-C-DATA", "c_data"),
    "FC-C-CORRUPT": ("CK-C-CORRUPT", "c_corrupt"),
    "FC-HIT-MISS": ("CK-HIT-MISS", "hit_miss"),
    "FC-MSHR": ("CK-MSHR", "mshr"),
    "FC-REPLACE": ("CK-REPLACE", "replace"),
    "FC-ERROR": ("CK-ERROR", "error"),
    "FC-HINT": ("CK-HINT", "hint"),
    "FC-PREFETCH-RESP": ("CK-PREFETCH-RESP", "prefetch_resp"),
    "FC-CDP": ("CK-CDP", "cdp"),
    "FC-B-RESP": ("CK-B-RESP", "b_resp"),
    "FC-D-RESP": ("CK-D-RESP", "d_resp"),
    "FC-E-ACK": ("CK-E-ACK", "e_ack"),
    "FC-TX-REQ": ("CK-TX-REQ", "tx_req"),
    "FC-TX-RSP": ("CK-TX-RSP", "tx_rsp"),
    "FC-TX-DAT": ("CK-TX-DAT", "tx_dat"),
    "FC-RX-RSP": ("CK-RX-RSP", "rx_rsp"),
    "FC-RX-DAT": ("CK-RX-DAT", "rx_dat"),
    "FC-RX-SNP": ("CK-RX-SNP", "rx_snp"),
    "FC-PCRD": ("CK-PCRD", "pcrd"),
    "FC-STAT-REFILL": ("CK-STAT-REFILL", "stat_refill"),
    "FC-STAT-MISS": ("CK-STAT-MISS", "stat_miss"),
    "FC-STAT-PERF": ("CK-STAT-PERF", "stat_perf"),
    "FC-BORE-CTRL": ("CK-BORE-CTRL", "bore_ctrl"),
    "FC-BORE-MBIST": ("CK-BORE-MBIST", "bore_mbist"),
    "FC-RESET": ("CK-RESET", "reset"),
    "FC-RESET-CANCEL": ("CK-RESET-CANCEL", "reset_cancel"),
    "FC-LEGAL-DOMAIN": ("CK-LEGAL-DOMAIN", "legal_domain"),
}

GROUP_TO_REQUIREMENT = {
    group_name: requirement
    for requirement, (_checkpoint, group_name) in COVERAGE_REQUIREMENTS.items()
}

# Weight-zero probes document questions that do not have a formal coverage goal.
# Callers may override these values with an actual observation; omitted probes are
# recorded as unmatched rather than silently counted as a legal-domain hit.
_DIAGNOSTIC_DEFAULTS: dict[str, dict[str, str]] = {
    "prefetch_req": {"pf_source_class": "not_observed"},
    "c_handshake": {"full_single_probe": "not_observed"},
    "c_corrupt": {"exact_error_marker": "not_observed"},
    "mshr": {"policy_probe": "not_observed"},
    "replace": {"victim_policy_probe": "not_observed"},
    "error": {"error_trigger_probe": "not_observed"},
    "hint": {"hint_trigger_probe": "not_observed"},
    "prefetch_resp": {"qualification_probe": "not_observed"},
    "cdp": {"metadata_probe": "not_observed"},
    "b_resp": {"b_encoding_probe": "not_observed"},
    "d_resp": {"d_protocol_probe": "not_observed"},
    "e_ack": {"e_semantics_probe": "not_observed"},
    "tx_req": {"tx_req_encoding_probe": "not_observed"},
    "tx_rsp": {"tx_rsp_encoding_probe": "not_observed"},
    "tx_dat": {"tx_dat_protocol_probe": "not_observed"},
    "rx_rsp": {"rx_rsp_probe": "not_observed"},
    "rx_dat": {"rx_dat_probe": "not_observed"},
    "rx_snp": {"rx_snp_probe": "not_observed"},
    "pcrd": {"pcredit_probe": "not_observed"},
    "stat_refill": {"refill_high48_probe": "not_observed"},
    "stat_perf": {"perf_probe": "not_observed"},
    "bore_ctrl": {"bore_ctrl_probe": "not_observed"},
    "bore_mbist": {"mbist_probe": "not_observed"},
    "reset": {"reset_probe": "not_observed"},
    "reset_cancel": {"cancel_probe": "not_observed"},
}

if set(COVERAGE_DEFS) != set(GROUP_TO_REQUIREMENT):
    raise RuntimeError("coverage group and requirement mappings are inconsistent")
if len(COVERAGE_REQUIREMENTS) != 30:
    raise RuntimeError("slice2 must expose one traceable group for each of 30 FCs")


class Slice2FunctionalCoverage:
    """Fresh per-run instances and explicit sampling entries for every group."""

    def __init__(self) -> None:
        self._a_handshake = A_HANDSHAKE.instantiate(
            "slice2.a_handshake", contract="FC-A-HANDSHAKE/v1"
        )
        self._prefetch_req = PREFETCH_REQ.instantiate(
            "slice2.prefetch_req", contract="FC-PREFETCH-REQ/v1"
        )
        self._c_handshake = C_HANDSHAKE.instantiate(
            "slice2.c_handshake", contract="FC-C-HANDSHAKE/v1"
        )
        self._c_data = C_DATA.instantiate(
            "slice2.c_data", contract="FC-C-DATA/v1"
        )
        self._c_corrupt = C_CORRUPT.instantiate(
            "slice2.c_corrupt", contract="FC-C-CORRUPT/v1"
        )
        self._hit_miss = HIT_MISS.instantiate(
            "slice2.hit_miss", contract="FC-HIT-MISS/v1"
        )
        self._mshr = MSHR.instantiate("slice2.mshr", contract="FC-MSHR/v1")
        self._replace = REPLACE.instantiate(
            "slice2.replace", contract="FC-REPLACE/v1"
        )
        self._error = ERROR.instantiate("slice2.error", contract="FC-ERROR/v1")
        self._hint = HINT.instantiate("slice2.hint", contract="FC-HINT/v1")
        self._prefetch_resp = PREFETCH_RESP.instantiate(
            "slice2.prefetch_resp", contract="FC-PREFETCH-RESP/v1"
        )
        self._cdp = CDP.instantiate("slice2.cdp", contract="FC-CDP/v1")
        self._b_resp = B_RESP.instantiate(
            "slice2.b_resp", contract="FC-B-RESP/v1"
        )
        self._d_resp = D_RESP.instantiate(
            "slice2.d_resp", contract="FC-D-RESP/v1"
        )
        self._e_ack = E_ACK.instantiate("slice2.e_ack", contract="FC-E-ACK/v1")
        self._tx_req = TX_REQ.instantiate("slice2.tx_req", contract="FC-TX-REQ/v1")
        self._tx_rsp = TX_RSP.instantiate("slice2.tx_rsp", contract="FC-TX-RSP/v1")
        self._tx_dat = TX_DAT.instantiate("slice2.tx_dat", contract="FC-TX-DAT/v1")
        self._rx_rsp = RX_RSP.instantiate("slice2.rx_rsp", contract="FC-RX-RSP/v1")
        self._rx_dat = RX_DAT.instantiate("slice2.rx_dat", contract="FC-RX-DAT/v1")
        self._rx_snp = RX_SNP.instantiate("slice2.rx_snp", contract="FC-RX-SNP/v1")
        self._pcrd = PCRD.instantiate("slice2.pcrd", contract="FC-PCRD/v1")
        self._stat_refill = STAT_REFILL.instantiate(
            "slice2.stat_refill", contract="FC-STAT-REFILL/v1"
        )
        self._stat_miss = STAT_MISS.instantiate(
            "slice2.stat_miss", contract="FC-STAT-MISS/v1"
        )
        self._stat_perf = STAT_PERF.instantiate(
            "slice2.stat_perf", contract="FC-STAT-PERF/v1"
        )
        self._bore_ctrl = BORE_CTRL.instantiate(
            "slice2.bore_ctrl", contract="FC-BORE-CTRL/v1"
        )
        self._bore_mbist = BORE_MBIST.instantiate(
            "slice2.bore_mbist", contract="FC-BORE-MBIST/v1"
        )
        self._reset = RESET.instantiate("slice2.reset", contract="FC-RESET/v1")
        self._reset_cancel = RESET_CANCEL.instantiate(
            "slice2.reset_cancel", contract="FC-RESET-CANCEL/v1"
        )
        self._legal_domain = LEGAL_DOMAIN.instantiate(
            "slice2.legal_domain", contract="FC-LEGAL-DOMAIN/v1"
        )
        self.groups = {
            "a_handshake": self._a_handshake,
            "prefetch_req": self._prefetch_req,
            "c_handshake": self._c_handshake,
            "c_data": self._c_data,
            "c_corrupt": self._c_corrupt,
            "hit_miss": self._hit_miss,
            "mshr": self._mshr,
            "replace": self._replace,
            "error": self._error,
            "hint": self._hint,
            "prefetch_resp": self._prefetch_resp,
            "cdp": self._cdp,
            "b_resp": self._b_resp,
            "d_resp": self._d_resp,
            "e_ack": self._e_ack,
            "tx_req": self._tx_req,
            "tx_rsp": self._tx_rsp,
            "tx_dat": self._tx_dat,
            "rx_rsp": self._rx_rsp,
            "rx_dat": self._rx_dat,
            "rx_snp": self._rx_snp,
            "pcrd": self._pcrd,
            "stat_refill": self._stat_refill,
            "stat_miss": self._stat_miss,
            "stat_perf": self._stat_perf,
            "bore_ctrl": self._bore_ctrl,
            "bore_mbist": self._bore_mbist,
            "reset": self._reset,
            "reset_cancel": self._reset_cancel,
            "legal_domain": self._legal_domain,
        }

    def _record_group(
        self,
        group_name: str,
        record: Mapping[str, Any],
        *,
        metadata: Mapping[str, Any] | None,
        details: bool,
    ):
        """Dispatch to a concrete group; monitor/checker code calls this via sample()."""
        if group_name == "a_handshake":
            return self._a_handshake.sample(record, metadata=metadata, details=details)
        if group_name == "prefetch_req":
            return self._prefetch_req.sample(record, metadata=metadata, details=details)
        if group_name == "c_handshake":
            return self._c_handshake.sample(record, metadata=metadata, details=details)
        if group_name == "c_data":
            return self._c_data.sample(record, metadata=metadata, details=details)
        if group_name == "c_corrupt":
            return self._c_corrupt.sample(record, metadata=metadata, details=details)
        if group_name == "hit_miss":
            return self._hit_miss.sample(record, metadata=metadata, details=details)
        if group_name == "mshr":
            return self._mshr.sample(record, metadata=metadata, details=details)
        if group_name == "replace":
            return self._replace.sample(record, metadata=metadata, details=details)
        if group_name == "error":
            return self._error.sample(record, metadata=metadata, details=details)
        if group_name == "hint":
            return self._hint.sample(record, metadata=metadata, details=details)
        if group_name == "prefetch_resp":
            return self._prefetch_resp.sample(record, metadata=metadata, details=details)
        if group_name == "cdp":
            return self._cdp.sample(record, metadata=metadata, details=details)
        if group_name == "b_resp":
            return self._b_resp.sample(record, metadata=metadata, details=details)
        if group_name == "d_resp":
            return self._d_resp.sample(record, metadata=metadata, details=details)
        if group_name == "e_ack":
            return self._e_ack.sample(record, metadata=metadata, details=details)
        if group_name == "tx_req":
            return self._tx_req.sample(record, metadata=metadata, details=details)
        if group_name == "tx_rsp":
            return self._tx_rsp.sample(record, metadata=metadata, details=details)
        if group_name == "tx_dat":
            return self._tx_dat.sample(record, metadata=metadata, details=details)
        if group_name == "rx_rsp":
            return self._rx_rsp.sample(record, metadata=metadata, details=details)
        if group_name == "rx_dat":
            return self._rx_dat.sample(record, metadata=metadata, details=details)
        if group_name == "rx_snp":
            return self._rx_snp.sample(record, metadata=metadata, details=details)
        if group_name == "pcrd":
            return self._pcrd.sample(record, metadata=metadata, details=details)
        if group_name == "stat_refill":
            return self._stat_refill.sample(record, metadata=metadata, details=details)
        if group_name == "stat_miss":
            return self._stat_miss.sample(record, metadata=metadata, details=details)
        if group_name == "stat_perf":
            return self._stat_perf.sample(record, metadata=metadata, details=details)
        if group_name == "bore_ctrl":
            return self._bore_ctrl.sample(record, metadata=metadata, details=details)
        if group_name == "bore_mbist":
            return self._bore_mbist.sample(record, metadata=metadata, details=details)
        if group_name == "reset":
            return self._reset.sample(record, metadata=metadata, details=details)
        if group_name == "reset_cancel":
            return self._reset_cancel.sample(record, metadata=metadata, details=details)
        if group_name == "legal_domain":
            return self._legal_domain.sample(record, metadata=metadata, details=details)
        raise KeyError(f"unknown slice2 coverage group: {group_name}")

    def sample(
        self,
        group_name: str,
        record: Mapping[str, Any],
        *,
        metadata: Mapping[str, Any] | None = None,
        details: bool = False,
    ):
        """Sample one normalized, real-DUT observation in the named group."""
        return self._record_group(
            group_name,
            record,
            metadata=metadata,
            details=details,
        )

    def sample_observed(
        self,
        group_name: str,
        record: Mapping[str, Any],
        *,
        metadata: Mapping[str, Any] | None = None,
        details: bool = False,
    ):
        """Sample a real observation while leaving open diagnostics uncounted.

        Positive-weight points must still be supplied explicitly.  Only the
        declared diagnostic probes may be omitted; they record an unmatched
        value and remain weight-zero.
        """
        complete = dict(_DIAGNOSTIC_DEFAULTS.get(group_name, {}))
        complete.update(record)
        return self.sample(
            group_name,
            complete,
            metadata=metadata,
            details=details,
        )

    def report(self, group_name: str | None = None) -> dict[str, Any]:
        """Return one group report or a mapping of all group reports."""
        if group_name is not None:
            return self.groups[group_name].report()
        return {name: group.report() for name, group in self.groups.items()}

    def uncovered(self, group_name: str | None = None) -> dict[str, Any]:
        """Return uncovered bins for one group or for every group."""
        if group_name is not None:
            return self.groups[group_name].uncovered()
        return {name: group.uncovered() for name, group in self.groups.items()}
