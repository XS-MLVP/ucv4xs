"""Formal functional coverage for the native slice1 verification environment.

The definitions in this module are driven from ``docs/spec/design/slice1.md``
and ``docs/spec/verification/slice1.md``.  Every positive-weight point and
cross belongs to one checkpoint and records an outcome that a compliant DUT can
reach with legal stimulus.  Deferred contract gaps are intentionally not
turned into positive bins.

Sampling is transaction-level.  The future monitor/checker path must call the
matching ``Slice1Coverage.sample_*`` method only after capturing a real DUT
snapshot; declarations here are not evidence that the bins were hit.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


# ---------------------------------------------------------------------------
# Formal cover groups
# ---------------------------------------------------------------------------

A_ADMIT = CoverGroupDef(
    "slice1_a_admit",
    (
        CoverPointDef(
            "admit_class",
            {
                "single_a": Bin.values("single_a"),
                "multi_a": Bin.values("multi_a"),
                "prefetch": Bin.values("prefetch"),
            },
            goal=100.0,
            description=(
                "[CK-A-ADMIT] M-A-SINGLE-ONCE, M-A-MULTI-IDENTITY, "
                "M-PF-ACCEPT-ONCE: accepted request class after a real "
                "valid-and-ready edge"
            ),
        ),
        CoverPointDef(
            "handshake_path",
            {
                "first_cycle": Bin.values("first_cycle"),
                "after_backpressure": Bin.values("after_backpressure"),
            },
            goal=100.0,
            description=(
                "[CK-A-ADMIT] M-A-BP-STABLE: A-channel handshake either "
                "completes immediately or remains stable through backpressure"
            ),
        ),
        CoverPointDef(
            "completion_kind",
            {
                "d_response": Bin.values("d_response"),
                "b_request": Bin.values("b_request"),
                "tx_request": Bin.values("tx_request"),
                "prefetch_completion": Bin.values("prefetch_completion"),
            },
            goal=100.0,
            description=(
                "[CK-A-ADMIT] M-A-SINGLE-ONCE, M-A-MULTI-IDENTITY, "
                "M-PF-ACCEPT-ONCE: the first matched completion observed for "
                "the accepted request"
            ),
        ),
    ),
    (
        CrossDef(
            "admit_class_x_handshake",
            ("admit_class", "handshake_path"),
            include=(
                ("single_a", "first_cycle"),
                ("single_a", "after_backpressure"),
                ("multi_a", "first_cycle"),
                ("prefetch", "first_cycle"),
            ),
            description=(
                "[CK-A-ADMIT] M-A-SINGLE-ONCE, M-A-MULTI-IDENTITY, "
                "M-A-BP-STABLE, M-PF-ACCEPT-ONCE: required admission and "
                "backpressure combinations"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-INGRESS / FC-A-ADMIT / CK-A-ADMIT. Counts actual accepted "
        "requests, backpressure history, and the first matched completion."
    ),
)


HIT = CoverGroupDef(
    "slice1_hit_d",
    (
        CoverPointDef(
            "hit_operation",
            {
                "read": Bin.values("read"),
                "write": Bin.values("write"),
            },
            goal=100.0,
            description=(
                "[CK-HIT-D] M-HIT-READ-DATA, M-HIT-WRITE-ONCE: read or write "
                "operation that reached the D-channel comparison point"
            ),
        ),
        CoverPointDef(
            "hit_outcome",
            {
                "read_data": Bin.values("read_data"),
                "write_once": Bin.values("write_once"),
                "readback": Bin.values("readback"),
            },
            goal=100.0,
            description=(
                "[CK-HIT-D] M-HIT-READ-DATA, M-HIT-WRITE-ONCE, "
                "M-HIT-WRITE-READBACK: observed and compared hit outcome"
            ),
        ),
        CoverPointDef(
            "hit_quiet",
            {
                "no_tx": Bin.values("no_tx"),
            },
            goal=100.0,
            description=(
                "[CK-HIT-D] M-HIT-READ-NOTX: pure-hit completion window "
                "contains no corresponding TXREQ"
            ),
        ),
    ),
    (
        CrossDef(
            "hit_operation_x_outcome",
            ("hit_operation", "hit_outcome"),
            include=(
                ("read", "read_data"),
                ("write", "write_once"),
                ("read", "readback"),
            ),
            description=(
                "[CK-HIT-D] M-HIT-READ-DATA, M-HIT-WRITE-ONCE, "
                "M-HIT-WRITE-READBACK: required operation/outcome pairs"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-HIT / FC-HIT-D / CK-HIT-D. Counts compared read, write, and "
        "write-then-readback outcomes plus the no-TX side-effect guard."
    ),
)


MISS_LIFE = CoverGroupDef(
    "slice1_miss_life",
    (
        CoverPointDef(
            "miss_stage",
            {
                "txreq_emitted": Bin.values("txreq_emitted"),
                "refill_delivered": Bin.values("refill_delivered"),
                "installed_hit": Bin.values("installed_hit"),
                "merged_completed": Bin.values("merged_completed"),
                "concurrent_drained": Bin.values("concurrent_drained"),
            },
            goal=100.0,
            description=(
                "[CK-MISS-LIFE] M-MISS-TXREQ-EMIT, M-MISS-REFILL-DATA, "
                "M-MISS-INSTALL-HIT, M-MISS-MERGE-ONCE, "
                "M-MISS-CONC-DRAIN: externally observed lifecycle stage"
            ),
        ),
        CoverPointDef(
            "request_group",
            {
                "single": Bin.values("single"),
                "merged_two": Bin.values("merged_two"),
                "concurrent_many": Bin.values("concurrent_many"),
            },
            goal=100.0,
            description=(
                "[CK-MISS-LIFE] M-MISS-TXREQ-EMIT, M-MISS-REFILL-DATA, "
                "M-MISS-INSTALL-HIT, M-MISS-MERGE-ONCE, "
                "M-MISS-CONC-DRAIN: request population represented by the sample"
            ),
        ),
        CoverPointDef(
            "completion_guard",
            {
                "exactly_once": Bin.values("exactly_once"),
            },
            goal=100.0,
            description=(
                "[CK-MISS-LIFE] M-MISS-REFILL-DATA, M-MISS-MERGE-ONCE, "
                "M-MISS-CONC-DRAIN: every accepted request has exactly one "
                "identity-matched completion"
            ),
        ),
    ),
    (
        CrossDef(
            "miss_stage_x_request_group",
            ("miss_stage", "request_group"),
            include=(
                ("txreq_emitted", "single"),
                ("refill_delivered", "single"),
                ("installed_hit", "single"),
                ("merged_completed", "merged_two"),
                ("concurrent_drained", "concurrent_many"),
            ),
            description=(
                "[CK-MISS-LIFE] M-MISS-TXREQ-EMIT, M-MISS-REFILL-DATA, "
                "M-MISS-INSTALL-HIT, M-MISS-MERGE-ONCE, "
                "M-MISS-CONC-DRAIN: required lifecycle/request-population pairs"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-MISS / FC-MISS-LIFE / CK-MISS-LIFE. Samples external lifecycle "
        "stages and completion conservation without requiring open TX-merge "
        "or retry-count behavior."
    ),
)


TX = CoverGroupDef(
    "slice1_tx_protocol",
    (
        CoverPointDef(
            "tx_channel",
            {
                "req": Bin.values("req"),
                "rsp": Bin.values("rsp"),
                "dat": Bin.values("dat"),
            },
            goal=100.0,
            description=(
                "[CK-TX] M-TX-STABLE, M-TX-ID-LINK: observed outbound TX "
                "channel"
            ),
        ),
        CoverPointDef(
            "tx_obligation",
            {
                "stable": Bin.values("stable"),
                "identity_linked": Bin.values("identity_linked"),
                "response_matched": Bin.values("response_matched"),
            },
            goal=100.0,
            description=(
                "[CK-TX] M-TX-STABLE, M-TX-ID-LINK, M-TX-RESP-MATCH: checked "
                "protocol obligation"
            ),
        ),
        CoverPointDef(
            "response_order",
            {
                "ordered": Bin.values("ordered"),
                "out_of_order": Bin.values("out_of_order"),
            },
            goal=100.0,
            description=(
                "[CK-TX] M-TX-STABLE, M-TX-ID-LINK, M-TX-RESP-MATCH: response "
                "order used to validate identity matching"
            ),
        ),
    ),
    (
        CrossDef(
            "tx_obligation_x_response_order",
            ("tx_obligation", "response_order"),
            include=(
                ("stable", "ordered"),
                ("identity_linked", "ordered"),
                ("response_matched", "ordered"),
                ("response_matched", "out_of_order"),
            ),
            description=(
                "[CK-TX] M-TX-STABLE, M-TX-ID-LINK, M-TX-RESP-MATCH: "
                "stability, identity, and ordered/out-of-order response checks"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-MISS / FC-TX-PROTO / CK-TX. Counts TX channels and the three "
        "active protocol obligations; retry/error encodings remain deferred."
    ),
)


PROBE = CoverGroupDef(
    "slice1_probe",
    (
        CoverPointDef(
            "probe_path",
            {
                "hit_b_c_tx": Bin.values("hit_b_c_tx"),
                "miss_no_b_tx": Bin.values("miss_no_b_tx"),
            },
            goal=100.0,
            description=(
                "[CK-PROBE] M-PROBE-B-C-TX, M-PROBE-MISS: hit or miss snoop "
                "path comparison executed after a real RXSNP acceptance"
            ),
        ),
        CoverPointDef(
            "probe_effect",
            {
                "data_matches": Bin.values("data_matches"),
                "isolation_preserved": Bin.values("isolation_preserved"),
            },
            goal=100.0,
            description=(
                "[CK-PROBE] M-PROBE-DATA, M-PROBE-ISOLATION: data identity or "
                "unrelated-line isolation checked after snoop"
            ),
        ),
        CoverPointDef(
            "probe_completion",
            {
                "once_each": Bin.values("once_each"),
                "no_b_tx_once": Bin.values("no_b_tx_once"),
            },
            goal=100.0,
            description=(
                "[CK-PROBE] M-PROBE-B-C-TX, M-PROBE-MISS: bounded per-snoop "
                "handshake ledger comparison executed; pass/fail stays in "
                "the matrix assertion"
            ),
        ),
    ),
    (
        CrossDef(
            "probe_path_x_effect",
            ("probe_path", "probe_effect"),
            include=(
                ("hit_b_c_tx", "data_matches"),
                ("hit_b_c_tx", "isolation_preserved"),
                ("miss_no_b_tx", "isolation_preserved"),
            ),
            description=(
                "[CK-PROBE] M-PROBE-B-C-TX, M-PROBE-DATA, M-PROBE-ISOLATION, "
                "M-PROBE-MISS: required snoop path/effect pairs"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-PROBE / FC-PROBE / CK-PROBE. Samples hit/miss snoop comparisons, "
        "data identity, and isolation; outcomes remain in the matrix; "
        "state-transition encodings stay deferred."
    ),
)


RELEASE = CoverGroupDef(
    "slice1_release",
    (
        CoverPointDef(
            "c_operation",
            {
                "release_once": Bin.values("release_once"),
                "release_data": Bin.values("release_data"),
            },
            goal=100.0,
            description=(
                "[CK-RELEASE] M-C-RELEASE-ONCE, M-C-RELEASE-DATA: release or "
                "data-bearing writeback completed once"
            ),
        ),
        CoverPointDef(
            "c_handshake",
            {
                "first_cycle": Bin.values("first_cycle"),
                "after_backpressure": Bin.values("after_backpressure"),
            },
            goal=100.0,
            description=(
                "[CK-RELEASE] M-C-BP-STABLE: C request accepted immediately or "
                "after stable backpressure"
            ),
        ),
        CoverPointDef(
            "c_outcome",
            {
                "completion_once": Bin.values("completion_once"),
                "data_readback": Bin.values("data_readback"),
                "stable_then_accepted": Bin.values("stable_then_accepted"),
            },
            goal=100.0,
            description=(
                "[CK-RELEASE] M-C-RELEASE-ONCE, M-C-RELEASE-DATA, "
                "M-C-BP-STABLE: externally checked C outcome"
            ),
        ),
    ),
    (
        CrossDef(
            "release_operation_handshake_outcome",
            ("c_operation", "c_handshake", "c_outcome"),
            include=(
                ("release_once", "first_cycle", "completion_once"),
                ("release_once", "first_cycle", "data_readback"),
                ("release_once", "after_backpressure", "stable_then_accepted"),
            ),
            description=(
                "[CK-RELEASE] M-C-RELEASE-ONCE, M-C-RELEASE-DATA, "
                "M-C-BP-STABLE: required release handshake/outcome pairs"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RELEASE / FC-RELEASE / CK-RELEASE. Counts active release, "
        "writeback readback, and backpressure behavior; opcode/error mapping "
        "remains deferred."
    ),
)


PCRD = CoverGroupDef(
    "slice1_credit",
    (
        CoverPointDef(
            "credit_event",
            {
                "query_bits": Bin.values("query_bits"),
                "no_grant_blocked": Bin.values("no_grant_blocked"),
                "grant_then_tx": Bin.values("grant_then_tx"),
                "port_sweep": Bin.values("port_sweep"),
            },
            goal=100.0,
            description=(
                "[CK-PCRD] M-PCRD-QUERY-BITS, M-PCRD-NOGRANT-NOTX, "
                "M-PCRD-GRANT-RELEASE, M-PCRD-PORT-SWEEP: checked credit event"
            ),
        ),
        CoverPointDef(
            "port_half",
            {
                "low_ports": Bin.values("low_ports"),
                "high_ports": Bin.values("high_ports"),
            },
            goal=100.0,
            description=(
                "[CK-PCRD] M-PCRD-PORT-SWEEP: sampled credit port belongs to "
                "the low or high half of the 16-port bank"
            ),
        ),
        CoverPointDef(
            "tx_guard",
            {
                "exactly_once": Bin.values("exactly_once"),
            },
            goal=100.0,
            description=(
                "[CK-PCRD] M-PCRD-NOGRANT-NOTX, M-PCRD-GRANT-RELEASE: "
                "corresponding TX is emitted zero times before grant and once "
                "after grant"
            ),
        ),
    ),
    (
        CrossDef(
            "credit_event_x_port_half",
            ("credit_event", "port_half"),
            include=(
                ("query_bits", "low_ports"),
                ("query_bits", "high_ports"),
                ("no_grant_blocked", "low_ports"),
                ("no_grant_blocked", "high_ports"),
                ("grant_then_tx", "low_ports"),
                ("grant_then_tx", "high_ports"),
                ("port_sweep", "low_ports"),
                ("port_sweep", "high_ports"),
            ),
            description=(
                "[CK-PCRD] M-PCRD-QUERY-BITS, M-PCRD-NOGRANT-NOTX, "
                "M-PCRD-GRANT-RELEASE, M-PCRD-PORT-SWEEP: required events on "
                "both halves of the credit port bank"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-CREDIT / FC-PCRD / CK-PCRD. Counts observed credit events and "
        "port-bank coverage; exact quota/recycle timing remains deferred."
    ),
)


PREFETCH = CoverGroupDef(
    "slice1_prefetch",
    (
        CoverPointDef(
            "prefetch_event",
            {
                "miss_response": Bin.values("miss_response"),
                "miss_refill_readable": Bin.values("miss_refill_readable"),
                "hit_response": Bin.values("hit_response"),
                "train_fields_match": Bin.values("train_fields_match"),
            },
            goal=100.0,
            description=(
                "[CK-PFT] M-PF-MISS-RESP, M-PF-MISS-REFILL, M-PF-HIT-RESP, "
                "M-PF-TRAIN-FIELDS: prefetch response/train comparison executed; "
                "pass/fail remains in the matrix assertion"
            ),
        ),
        CoverPointDef(
            "target_state",
            {
                "miss": Bin.values("miss"),
                "hit": Bin.values("hit"),
            },
            goal=100.0,
            description=(
                "[CK-PFT] M-PF-MISS-RESP, M-PF-MISS-REFILL, M-PF-HIT-RESP, "
                "M-PF-TRAIN-FIELDS: legal pre-state of the prefetched line"
            ),
        ),
        CoverPointDef(
            "prefetch_guard",
            {
                "once": Bin.values("once"),
                "data_preserved": Bin.values("data_preserved"),
                "quiet_unrelated": Bin.values("quiet_unrelated"),
            },
            goal=100.0,
            description=(
                "[CK-PFT] M-PF-MISS-RESP, M-PF-MISS-REFILL, M-PF-HIT-RESP, "
                "M-PF-TRAIN-FIELDS: completion, data-preservation, or quiet "
                "side-effect check"
            ),
        ),
    ),
    (
        CrossDef(
            "prefetch_event_state_guard",
            ("prefetch_event", "target_state", "prefetch_guard"),
            include=(
                ("miss_response", "miss", "once"),
                ("miss_refill_readable", "miss", "data_preserved"),
                ("hit_response", "hit", "data_preserved"),
                ("train_fields_match", "hit", "quiet_unrelated"),
            ),
            description=(
                "[CK-PFT] M-PF-MISS-RESP, M-PF-MISS-REFILL, M-PF-HIT-RESP, "
                "M-PF-TRAIN-FIELDS: required prefetch event/state/guard pairs"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-PREFETCH / FC-PFT / CK-PFT. Samples active miss/hit prefetch "
        "outcomes; CDP and eviction policy encodings remain deferred."
    ),
)


HINT = CoverGroupDef(
    "slice1_hint",
    (
        CoverPointDef(
            "hint_event",
            {
                "event_handshake": Bin.values("event_handshake"),
                "backpressure_stable": Bin.values("backpressure_stable"),
                "quiet_no_hint": Bin.values("quiet_no_hint"),
            },
            goal=100.0,
            description=(
                "[CK-HINT] M-HINT-EVENT, M-HINT-BP, M-HINT-QUIET: observed "
                "hint handshake, backpressure, or quiet-window outcome"
            ),
        ),
        CoverPointDef(
            "hint_identity",
            {
                "source_matched": Bin.values("source_matched"),
                "field_stable": Bin.values("field_stable"),
                "no_false_hint": Bin.values("no_false_hint"),
            },
            goal=100.0,
            description=(
                "[CK-HINT] M-HINT-EVENT, M-HINT-BP, M-HINT-QUIET: identity, "
                "stability, or no-false-hint obligation checked"
            ),
        ),
        CoverPointDef(
            "ready_mode",
            {
                "ready": Bin.values("ready"),
                "backpressured": Bin.values("backpressured"),
                "idle": Bin.values("idle"),
            },
            goal=100.0,
            description=(
                "[CK-HINT] M-HINT-EVENT, M-HINT-BP, M-HINT-QUIET: receiver "
                "ready mode during the checked hint outcome"
            ),
        ),
    ),
    (
        CrossDef(
            "hint_event_identity_ready",
            ("hint_event", "hint_identity", "ready_mode"),
            include=(
                ("event_handshake", "source_matched", "ready"),
                ("backpressure_stable", "field_stable", "backpressured"),
                ("quiet_no_hint", "no_false_hint", "idle"),
            ),
            description=(
                "[CK-HINT] M-HINT-EVENT, M-HINT-BP, M-HINT-QUIET: required "
                "hint event/identity/ready combinations"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-PREFETCH / FC-HINT / CK-HINT. Counts active hint handshake, "
        "backpressure, and quiet behavior; field-map semantics remain deferred."
    ),
)


DIAG = CoverGroupDef(
    "slice1_diag",
    (
        CoverPointDef(
            "diag_event",
            {
                "refill_once": Bin.values("refill_once"),
                "l2miss_observed": Bin.values("l2miss_observed"),
                "idle_quiet": Bin.values("idle_quiet"),
                "perf_delta": Bin.values("perf_delta"),
            },
            goal=100.0,
            description=(
                "[CK-DIAG] M-DIAG-REFILL-ONCE, M-DIAG-L2MISS, M-DIAG-IDLE, "
                "M-DIAG-PERF-DELTA: observed active diagnostic event or control"
            ),
        ),
        CoverPointDef(
            "window_kind",
            {
                "event_window": Bin.values("event_window"),
                "idle_window": Bin.values("idle_window"),
            },
            goal=100.0,
            description=(
                "[CK-DIAG] M-DIAG-REFILL-ONCE, M-DIAG-L2MISS, M-DIAG-IDLE, "
                "M-DIAG-PERF-DELTA: whether the window contained a real event"
            ),
        ),
        CoverPointDef(
            "diag_guard",
            {
                "exactly_once": Bin.values("exactly_once"),
                "no_false_event": Bin.values("no_false_event"),
                "perf_changed": Bin.values("perf_changed"),
                "perf_unchanged": Bin.values("perf_unchanged"),
            },
            goal=100.0,
            description=(
                "[CK-DIAG] M-DIAG-REFILL-ONCE, M-DIAG-L2MISS, M-DIAG-IDLE, "
                "M-DIAG-PERF-DELTA: diagnostic count or counter-change check"
            ),
        ),
    ),
    (
        CrossDef(
            "diag_event_window_guard",
            ("diag_event", "window_kind", "diag_guard"),
            include=(
                ("refill_once", "event_window", "exactly_once"),
                ("l2miss_observed", "event_window", "exactly_once"),
                ("idle_quiet", "idle_window", "no_false_event"),
                ("perf_delta", "event_window", "perf_changed"),
                ("perf_delta", "idle_window", "perf_unchanged"),
            ),
            description=(
                "[CK-DIAG] M-DIAG-REFILL-ONCE, M-DIAG-L2MISS, M-DIAG-IDLE, "
                "M-DIAG-PERF-DELTA: required event/window/guard pairs"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-DIAG / FC-DIAG / CK-DIAG. Samples active refill, miss, idle, and "
        "perf-change behavior; error injection and counter mapping remain deferred."
    ),
)


RESET = CoverGroupDef(
    "slice1_reset",
    (
        CoverPointDef(
            "reset_event",
            {
                "terminate_outputs": Bin.values("terminate_outputs"),
                "post_reset_first": Bin.values("post_reset_first"),
            },
            goal=100.0,
            description=(
                "[CK-RESET] M-RESET-TERMINATE, M-RESET-POST-FIRST: active "
                "reset-observation outcome"
            ),
        ),
        CoverPointDef(
            "reset_phase",
            {
                "asserted": Bin.values("asserted"),
                "released": Bin.values("released"),
            },
            goal=100.0,
            description=(
                "[CK-RESET] M-RESET-TERMINATE, M-RESET-POST-FIRST: reset phase "
                "of the sampled outcome"
            ),
        ),
        CoverPointDef(
            "reset_guard",
            {
                "no_false_valid": Bin.values("no_false_valid"),
                "no_residual_completion": Bin.values("no_residual_completion"),
            },
            goal=100.0,
            description=(
                "[CK-RESET] M-RESET-TERMINATE, M-RESET-POST-FIRST: prohibited "
                "false-valid or residual-completion check"
            ),
        ),
    ),
    (
        CrossDef(
            "reset_event_phase_guard",
            ("reset_event", "reset_phase", "reset_guard"),
            include=(
                ("terminate_outputs", "asserted", "no_false_valid"),
                ("post_reset_first", "released", "no_residual_completion"),
            ),
            description=(
                "[CK-RESET] M-RESET-TERMINATE, M-RESET-POST-FIRST: required "
                "reset assertion and post-reset completion pairs"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-RESET / FC-RESET / CK-RESET. Samples idle-reset observable "
        "termination and the first post-reset transaction; in-flight and "
        "unreset-register behavior remain deferred."
    ),
)


DFT = CoverGroupDef(
    "slice1_dft",
    (
        CoverPointDef(
            "dft_event",
            {
                "idle_ack_suppressed": Bin.values("idle_ack_suppressed"),
                "idle_data_roundtrip": Bin.values("idle_data_roundtrip"),
            },
            goal=100.0,
            description=(
                "[CK-DFT] M-DFT-IDLE-ACK, M-DFT-IDLE-DATA: active functional-"
                "mode DFT control observation"
            ),
        ),
        CoverPointDef(
            "dft_mode",
            {
                "functional_idle": Bin.values("functional_idle"),
            },
            goal=100.0,
            description=(
                "[CK-DFT] M-DFT-IDLE-ACK, M-DFT-IDLE-DATA: DFT controls were "
                "held at the specified idle-zero functional assumption"
            ),
        ),
        CoverPointDef(
            "dft_guard",
            {
                "ack_inactive": Bin.values("ack_inactive"),
                "data_preserved": Bin.values("data_preserved"),
            },
            goal=100.0,
            description=(
                "[CK-DFT] M-DFT-IDLE-ACK, M-DFT-IDLE-DATA: no-ack or "
                "functional-data-preservation obligation checked"
            ),
        ),
    ),
    (
        CrossDef(
            "dft_event_mode_guard",
            ("dft_event", "dft_mode", "dft_guard"),
            include=(
                ("idle_ack_suppressed", "functional_idle", "ack_inactive"),
                ("idle_data_roundtrip", "functional_idle", "data_preserved"),
            ),
            description=(
                "[CK-DFT] M-DFT-IDLE-ACK, M-DFT-IDLE-DATA: required idle-"
                "functional DFT checks"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-DFT / FC-DFT / CK-DFT. Samples only the active idle-functional "
        "checks; MBIST command/readback and full bore safety values remain deferred."
    ),
)


FORMAL_COVER_GROUP_DEFS = {
    "a_admit": A_ADMIT,
    "hit": HIT,
    "miss_life": MISS_LIFE,
    "tx": TX,
    "probe": PROBE,
    "release": RELEASE,
    "credit": PCRD,
    "prefetch": PREFETCH,
    "hint": HINT,
    "diag": DIAG,
    "reset": RESET,
    "dft": DFT,
}


# This table is the implementation-side trace from the verification contract to
# the definitions and sampling entry points.  It is intentionally data rather
# than comments so later consistency checks can inspect it.
COVERAGE_TRACEABILITY = {
    "a_admit": {
        "requirement": "FC-A-ADMIT",
        "checkpoint": "CK-A-ADMIT",
        "scenarios": ("S-A-ACCEPT", "S-A-BACKPRESSURE", "S-PF-ACCEPT"),
        "planned_matrix": (
            "M-A-SINGLE-ONCE",
            "M-A-MULTI-IDENTITY",
            "M-A-BP-STABLE",
            "M-PF-ACCEPT-ONCE",
        ),
        "sampling_method": "sample_a_admit",
        "observation": (
            "io_in_a_valid/io_in_a_ready",
            "io_prefetch_req_valid/io_prefetch_req_ready",
            "first identity-matched D/B/TX/prefetch completion",
        ),
    },
    "hit": {
        "requirement": "FC-HIT-D",
        "checkpoint": "CK-HIT-D",
        "scenarios": ("S-HIT-READ", "S-HIT-WRITE-READBACK"),
        "planned_matrix": (
            "M-HIT-READ-DATA",
            "M-HIT-READ-NOTX",
            "M-HIT-WRITE-ONCE",
            "M-HIT-WRITE-READBACK",
        ),
        "sampling_method": "sample_hit",
        "observation": (
            "io_in_d identity and payload snapshot",
            "known refill/write data history",
            "bounded corresponding TXREQ window",
        ),
    },
    "miss_life": {
        "requirement": "FC-MISS-LIFE",
        "checkpoint": "CK-MISS-LIFE",
        "scenarios": ("S-MISS-FILL", "S-MISS-MERGE", "S-MISS-CONCURRENT"),
        "planned_matrix": (
            "M-MISS-TXREQ-EMIT",
            "M-MISS-REFILL-DATA",
            "M-MISS-INSTALL-HIT",
            "M-MISS-MERGE-ONCE",
            "M-MISS-CONC-DRAIN",
        ),
        "sampling_method": "sample_miss_life",
        "observation": (
            "accepted A request ledger",
            "io_out_tx_req and RX/D handshake identity history",
            "follow-up hit and bounded drain snapshots",
        ),
    },
    "tx": {
        "requirement": "FC-TX-PROTO",
        "checkpoint": "CK-TX",
        "scenarios": ("S-TX-STABLE", "S-TX-RESP-MATCH"),
        "planned_matrix": ("M-TX-STABLE", "M-TX-ID-LINK", "M-TX-RESP-MATCH"),
        "sampling_method": "sample_tx",
        "observation": (
            "io_out_tx_req/rsp/dat valid and ready history",
            "all TX payload fields while stalled",
            "txnID/dbID ledger and RX response match",
        ),
    },
    "probe": {
        "requirement": "FC-PROBE",
        "checkpoint": "CK-PROBE",
        "scenarios": ("S-PROBE-HIT", "S-PROBE-MISS"),
        "planned_matrix": (
            "M-PROBE-B-C-TX",
            "M-PROBE-DATA",
            "M-PROBE-ISOLATION",
            "M-PROBE-MISS",
        ),
        "sampling_method": "sample_probe",
        "observation": (
            "RXSNP/B/C/TX handshake snapshots",
            "TX payload compared with C data",
            "unrelated cached-line readback",
        ),
    },
    "release": {
        "requirement": "FC-RELEASE",
        "checkpoint": "CK-RELEASE",
        "scenarios": ("S-C-RELEASE", "S-C-BP"),
        "planned_matrix": (
            "M-C-RELEASE-ONCE",
            "M-C-RELEASE-DATA",
            "M-C-BP-STABLE",
        ),
        "sampling_method": "sample_release",
        "observation": (
            "io_in_c_valid/io_in_c_ready and payload history",
            "matched completion/TX ledger",
            "subsequent readback snapshot",
        ),
    },
    "credit": {
        "requirement": "FC-PCRD",
        "checkpoint": "CK-PCRD",
        "scenarios": (
            "S-PCRD-QUERY-GRANT",
            "S-PCRD-NOGRANT",
            "S-PCRD-PORT-SWEEP",
        ),
        "planned_matrix": (
            "M-PCRD-QUERY-BITS",
            "M-PCRD-NOGRANT-NOTX",
            "M-PCRD-GRANT-RELEASE",
            "M-PCRD-PORT-SWEEP",
        ),
        "sampling_method": "sample_credit",
        "observation": (
            "io_pCrd_0..15 query/grant history",
            "port index, pCrdType, and srcID",
            "matched TX emission ledger",
        ),
    },
    "prefetch": {
        "requirement": "FC-PFT",
        "checkpoint": "CK-PFT",
        "scenarios": ("S-PF-MISS", "S-PF-HIT"),
        "planned_matrix": (
            "M-PF-MISS-RESP",
            "M-PF-MISS-REFILL",
            "M-PF-HIT-RESP",
            "M-PF-TRAIN-FIELDS",
        ),
        "sampling_method": "sample_prefetch",
        "observation": (
            "io_prefetch_req/resp/train snapshots",
            "accepted request and precondition line state",
            "follow-up readback and unrelated-window outputs",
        ),
    },
    "hint": {
        "requirement": "FC-HINT",
        "checkpoint": "CK-HINT",
        "scenarios": ("S-HINT-EVENT", "S-HINT-BP", "S-HINT-QUIET"),
        "planned_matrix": ("M-HINT-EVENT", "M-HINT-BP", "M-HINT-QUIET"),
        "sampling_method": "sample_hint",
        "observation": (
            "io_l1Hint_valid/io_l1Hint_ready and payload history",
            "trigger request source identity",
            "unrelated-traffic hint window",
        ),
    },
    "diag": {
        "requirement": "FC-DIAG",
        "checkpoint": "CK-DIAG",
        "scenarios": ("S-DIAG-REFILL", "S-DIAG-IDLE", "S-DIAG-PERF"),
        "planned_matrix": (
            "M-DIAG-REFILL-ONCE",
            "M-DIAG-L2MISS",
            "M-DIAG-IDLE",
            "M-DIAG-PERF-DELTA",
        ),
        "sampling_method": "sample_diag",
        "observation": (
            "io_dataRefill/io_l2Miss/io_error snapshots",
            "real-event versus idle-window history",
            "io_perf before/after counter snapshots",
        ),
    },
    "reset": {
        "requirement": "FC-RESET",
        "checkpoint": "CK-RESET",
        "scenarios": ("S-RESET-IDLE",),
        "planned_matrix": ("M-RESET-TERMINATE", "M-RESET-POST-FIRST"),
        "sampling_method": "sample_reset",
        "observation": (
            "registered valid/diagnostic outputs while reset is asserted",
            "first post-reset request and completion",
            "pre-reset transaction ledger",
        ),
    },
    "dft": {
        "requirement": "FC-DFT",
        "checkpoint": "CK-DFT",
        "scenarios": ("S-DFT-IDLE",),
        "planned_matrix": ("M-DFT-IDLE-ACK", "M-DFT-IDLE-DATA"),
        "sampling_method": "sample_dft",
        "observation": (
            "boreChildrenBd_bore_ack with idle controls",
            "functional write/readback under idle bore inputs",
            "bore req and SRAM control input snapshots",
        ),
    },
}


# Explicit accepted values keep sampling call sites honest.  Unknown categories
# are programming errors rather than silently ignored coverage hits.
_ALLOWED = {
    "a_admit": {
        "admit_class": {"single_a", "multi_a", "prefetch"},
        "handshake_path": {"first_cycle", "after_backpressure"},
        "completion_kind": {
            "d_response",
            "b_request",
            "tx_request",
            "prefetch_completion",
        },
    },
    "hit": {
        "hit_operation": {"read", "write"},
        "hit_outcome": {"read_data", "write_once", "readback"},
        "hit_quiet": {"no_tx"},
    },
    "miss_life": {
        "miss_stage": {
            "txreq_emitted",
            "refill_delivered",
            "installed_hit",
            "merged_completed",
            "concurrent_drained",
        },
        "request_group": {"single", "merged_two", "concurrent_many"},
        "completion_guard": {"exactly_once"},
    },
    "tx": {
        "tx_channel": {"req", "rsp", "dat"},
        "tx_obligation": {"stable", "identity_linked", "response_matched"},
        "response_order": {"ordered", "out_of_order"},
    },
    "probe": {
        "probe_path": {"hit_b_c_tx", "miss_no_b_tx"},
        "probe_effect": {"data_matches", "isolation_preserved"},
        "probe_completion": {"once_each", "no_b_tx_once"},
    },
    "release": {
        "c_operation": {"release_once", "release_data"},
        "c_handshake": {"first_cycle", "after_backpressure"},
        "c_outcome": {
            "completion_once",
            "data_readback",
            "stable_then_accepted",
        },
    },
    "credit": {
        "credit_event": {
            "query_bits",
            "no_grant_blocked",
            "grant_then_tx",
            "port_sweep",
        },
        "port_half": {"low_ports", "high_ports"},
        "tx_guard": {"exactly_once"},
    },
    "prefetch": {
        "prefetch_event": {
            "miss_response",
            "miss_refill_readable",
            "hit_response",
            "train_fields_match",
        },
        "target_state": {"miss", "hit"},
        "prefetch_guard": {"once", "data_preserved", "quiet_unrelated"},
    },
    "hint": {
        "hint_event": {
            "event_handshake",
            "backpressure_stable",
            "quiet_no_hint",
        },
        "hint_identity": {
            "source_matched",
            "field_stable",
            "no_false_hint",
        },
        "ready_mode": {"ready", "backpressured", "idle"},
    },
    "diag": {
        "diag_event": {
            "refill_once",
            "l2miss_observed",
            "idle_quiet",
            "perf_delta",
        },
        "window_kind": {"event_window", "idle_window"},
        "diag_guard": {
            "exactly_once",
            "no_false_event",
            "perf_changed",
            "perf_unchanged",
        },
    },
    "reset": {
        "reset_event": {"terminate_outputs", "post_reset_first"},
        "reset_phase": {"asserted", "released"},
        "reset_guard": {"no_false_valid", "no_residual_completion"},
    },
    "dft": {
        "dft_event": {"idle_ack_suppressed", "idle_data_roundtrip"},
        "dft_mode": {"functional_idle"},
        "dft_guard": {"ack_inactive", "data_preserved"},
    },
}


class Slice1Coverage:
    """Own one formal coverage instance per checkpoint for a simulation run."""

    def __init__(self, instance_prefix: str = "slice1") -> None:
        if not instance_prefix:
            raise ValueError("instance_prefix must be non-empty")
        self.instance_prefix = instance_prefix
        contract_for = {
            key: f"slice1/{COVERAGE_TRACEABILITY[key]['checkpoint']}/v1"
            for key in FORMAL_COVER_GROUP_DEFS
        }
        self.a_admit = A_ADMIT.instantiate(
            f"{instance_prefix}.{A_ADMIT.name}",
            contract=contract_for["a_admit"],
        )
        self.hit = HIT.instantiate(
            f"{instance_prefix}.{HIT.name}",
            contract=contract_for["hit"],
        )
        self.miss_life = MISS_LIFE.instantiate(
            f"{instance_prefix}.{MISS_LIFE.name}",
            contract=contract_for["miss_life"],
        )
        self.tx = TX.instantiate(
            f"{instance_prefix}.{TX.name}",
            contract=contract_for["tx"],
        )
        self.probe = PROBE.instantiate(
            f"{instance_prefix}.{PROBE.name}",
            contract=contract_for["probe"],
        )
        self.release = RELEASE.instantiate(
            f"{instance_prefix}.{RELEASE.name}",
            contract=contract_for["release"],
        )
        self.credit = PCRD.instantiate(
            f"{instance_prefix}.{PCRD.name}",
            contract=contract_for["credit"],
        )
        self.prefetch = PREFETCH.instantiate(
            f"{instance_prefix}.{PREFETCH.name}",
            contract=contract_for["prefetch"],
        )
        self.hint = HINT.instantiate(
            f"{instance_prefix}.{HINT.name}",
            contract=contract_for["hint"],
        )
        self.diag = DIAG.instantiate(
            f"{instance_prefix}.{DIAG.name}",
            contract=contract_for["diag"],
        )
        self.reset = RESET.instantiate(
            f"{instance_prefix}.{RESET.name}",
            contract=contract_for["reset"],
        )
        self.dft = DFT.instantiate(
            f"{instance_prefix}.{DFT.name}",
            contract=contract_for["dft"],
        )
        self.groups = {
            "a_admit": self.a_admit,
            "hit": self.hit,
            "miss_life": self.miss_life,
            "tx": self.tx,
            "probe": self.probe,
            "release": self.release,
            "credit": self.credit,
            "prefetch": self.prefetch,
            "hint": self.hint,
            "diag": self.diag,
            "reset": self.reset,
            "dft": self.dft,
        }

    @property
    def execution_groups(self) -> tuple[Any, ...]:
        """Return all formal groups for registration on one Execution."""
        return tuple(self.groups.values())

    def _validate_sample(
        self,
        key: str,
        payload: Mapping[str, Any],
    ) -> None:
        allowed = _ALLOWED[key]
        if set(payload) != set(allowed):
            raise ValueError(
                f"{key} sample fields must be {tuple(allowed)}, got {tuple(payload)}"
            )
        for field, allowed_values in allowed.items():
            value = payload[field]
            if value not in allowed_values:
                raise ValueError(
                    f"{key}.{field}={value!r} is not one of {sorted(allowed_values)}"
                )

    def _sample(
        self,
        key: str,
        payload: Mapping[str, Any],
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        self._validate_sample(key, payload)
        return self.groups[key].sample(payload, metadata=metadata)

    def sample_a_admit(
        self,
        *,
        admit_class: str,
        handshake_path: str,
        completion_kind: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        payload = {
            "admit_class": admit_class,
            "handshake_path": handshake_path,
            "completion_kind": completion_kind,
        }
        self._validate_sample("a_admit", payload)
        return self.a_admit.sample(payload, metadata=metadata)

    def sample_hit(
        self,
        *,
        hit_operation: str,
        hit_outcome: str,
        hit_quiet: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        payload = {
            "hit_operation": hit_operation,
            "hit_outcome": hit_outcome,
            "hit_quiet": hit_quiet,
        }
        self._validate_sample("hit", payload)
        return self.hit.sample(payload, metadata=metadata)

    def sample_miss_life(
        self,
        *,
        miss_stage: str,
        request_group: str,
        completion_guard: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        payload = {
            "miss_stage": miss_stage,
            "request_group": request_group,
            "completion_guard": completion_guard,
        }
        self._validate_sample("miss_life", payload)
        return self.miss_life.sample(payload, metadata=metadata)

    def sample_tx(
        self,
        *,
        tx_channel: str,
        tx_obligation: str,
        response_order: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        payload = {
            "tx_channel": tx_channel,
            "tx_obligation": tx_obligation,
            "response_order": response_order,
        }
        self._validate_sample("tx", payload)
        return self.tx.sample(payload, metadata=metadata)

    def sample_probe(
        self,
        *,
        probe_path: str,
        probe_effect: str,
        probe_completion: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        payload = {
            "probe_path": probe_path,
            "probe_effect": probe_effect,
            "probe_completion": probe_completion,
        }
        self._validate_sample("probe", payload)
        return self.probe.sample(payload, metadata=metadata)

    def sample_release(
        self,
        *,
        c_operation: str,
        c_handshake: str,
        c_outcome: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        payload = {
            "c_operation": c_operation,
            "c_handshake": c_handshake,
            "c_outcome": c_outcome,
        }
        self._validate_sample("release", payload)
        return self.release.sample(payload, metadata=metadata)

    def sample_credit(
        self,
        *,
        credit_event: str,
        port: int,
        tx_guard: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        if not 0 <= port <= 15:
            raise ValueError(f"credit port must be in 0..15, got {port}")
        payload = {
            "credit_event": credit_event,
            "port_half": "low_ports" if port < 8 else "high_ports",
            "tx_guard": tx_guard,
        }
        self._validate_sample("credit", payload)
        return self.credit.sample(payload, metadata=metadata)

    def sample_prefetch(
        self,
        *,
        prefetch_event: str,
        target_state: str,
        prefetch_guard: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        payload = {
            "prefetch_event": prefetch_event,
            "target_state": target_state,
            "prefetch_guard": prefetch_guard,
        }
        self._validate_sample("prefetch", payload)
        return self.prefetch.sample(payload, metadata=metadata)

    def sample_hint(
        self,
        *,
        hint_event: str,
        hint_identity: str,
        ready_mode: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        payload = {
            "hint_event": hint_event,
            "hint_identity": hint_identity,
            "ready_mode": ready_mode,
        }
        self._validate_sample("hint", payload)
        return self.hint.sample(payload, metadata=metadata)

    def sample_diag(
        self,
        *,
        diag_event: str,
        window_kind: str,
        diag_guard: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        payload = {
            "diag_event": diag_event,
            "window_kind": window_kind,
            "diag_guard": diag_guard,
        }
        self._validate_sample("diag", payload)
        return self.diag.sample(payload, metadata=metadata)

    def sample_reset(
        self,
        *,
        reset_event: str,
        reset_phase: str,
        reset_guard: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        payload = {
            "reset_event": reset_event,
            "reset_phase": reset_phase,
            "reset_guard": reset_guard,
        }
        self._validate_sample("reset", payload)
        return self.reset.sample(payload, metadata=metadata)

    def sample_dft(
        self,
        *,
        dft_event: str,
        dft_mode: str,
        dft_guard: str,
        metadata: Mapping[str, Any] | None = None,
    ) -> Any:
        payload = {
            "dft_event": dft_event,
            "dft_mode": dft_mode,
            "dft_guard": dft_guard,
        }
        self._validate_sample("dft", payload)
        return self.dft.sample(payload, metadata=metadata)

    def sample(self, key: str, payload: Mapping[str, Any], metadata=None) -> Any:
        """Generic dispatcher for monitor callbacks that already use point names."""
        if key not in FORMAL_COVER_GROUP_DEFS:
            raise KeyError(f"unknown formal coverage group {key!r}")
        return self._sample(key, payload, metadata)
