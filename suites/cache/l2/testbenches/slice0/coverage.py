"""Functional coverage model for the Slice native DUT.

The formal groups mirror the eight design-spec function groups.  Their positive
weight points cover every required checkpoint and every active scenario family.
Open or deferred behavior is retained as weight-zero diagnostics so it is
visible in reports without becoming a legal-stimulus completion target.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


FUNCTIONAL_GOAL = 100.0
NOT_APPLICABLE = "not_applicable"
COVERAGE_CONTRACT = "slice0.functional-coverage/v1"


def _bins(*names: str) -> dict[str, Any]:
    values: dict[str, Any] = {name: Bin.values(name) for name in names}
    values[NOT_APPLICABLE] = Bin.ignore(Bin.values(NOT_APPLICABLE))
    return values


def _point(
    name: str,
    bins: tuple[str, ...],
    *,
    source: str,
    description: str,
    weight: int = 1,
) -> CoverPointDef:
    return CoverPointDef(
        name,
        _bins(*bins),
        source=source,
        weight=weight,
        goal=FUNCTIONAL_GOAL,
        description=description,
    )


def _cross(
    name: str,
    points: tuple[str, str],
    *,
    include: tuple[tuple[str, str], ...],
    description: str,
) -> CrossDef:
    return CrossDef(
        name,
        points,
        include=include,
        goal=FUNCTIONAL_GOAL,
        description=description,
    )


# FG-ACCEPT: request admission, A/prefetch arbitration, and C acceptance.
FG_ACCEPT = CoverGroupDef(
    "FG-ACCEPT",
    (
        _point(
            "a_map_event",
            (
                "backpressure_wait",
                "single_accept",
                "variant_accept",
                "response_complete",
            ),
            source="a_map_event",
            description=(
                "[CK-A-MAP] DUT-observed A-channel event from io_in_a_valid/ready "
                "and decoded response monitors; samples cover S-A-MAP-BASIC and "
                "S-A-MAP-VARIANTS. Correctness is checked separately by the A "
                "transaction scoreboard."
            ),
        ),
        _point(
            "prefetch_arb_event",
            (
                "a_only_accept",
                "prefetch_only_accept",
                "both_a_wins",
                "both_stalled",
            ),
            source="prefetch_arb_event",
            description=(
                "[CK-PF-ARB] DUT-observed combination of io_in_a_valid, "
                "io_prefetch_req_valid, io_in_a_ready, and "
                "io_prefetch_req_ready at a rising edge; covers S-PF-ARB-PRIO."
            ),
        ),
        _point(
            "c_accept_event",
            (
                "backpressure_wait",
                "single_beat_accept",
                "multibeat_last_accept",
                "release_nonlast_accept",
                "release_last_accept",
                "response_complete",
            ),
            source="c_accept_event",
            description=(
                "[CK-C-ACCEPT] DUT-observed C-channel handshake and decoded "
                "completion event; samples cover S-C-ACCEPT-MULTIBEAT and "
                "S-C-RELEASE-BUF, while buffer-side correctness remains a "
                "separate scoreboard obligation."
            ),
        ),
        _point(
            "accept_flow",
            ("waiting", "accepted", "completed"),
            source="accept_flow",
            description=(
                "[CK-A-MAP, CK-PF-ARB, CK-C-ACCEPT] DUT-observed channel phase "
                "at the event snapshot; used only with legal event/phase crosses."
            ),
        ),
    ),
    (
        _cross(
            "a_map_x_flow",
            ("a_map_event", "accept_flow"),
            include=(
                ("backpressure_wait", "waiting"),
                ("single_accept", "accepted"),
                ("variant_accept", "accepted"),
                ("response_complete", "completed"),
            ),
            description=(
                "[CK-A-MAP] Accepted A requests after a blocked phase, variant "
                "requests, and response completion are observed at their real "
                "DUT phases."
            ),
        ),
        _cross(
            "prefetch_arb_x_flow",
            ("prefetch_arb_event", "accept_flow"),
            include=(
                ("a_only_accept", "accepted"),
                ("prefetch_only_accept", "accepted"),
                ("both_a_wins", "accepted"),
                ("both_stalled", "waiting"),
            ),
            description=(
                "[CK-PF-ARB] A-only, prefetch-only, simultaneous A-wins, and "
                "both-valid stalled arbitration outcomes are all reachable."
            ),
        ),
        _cross(
            "c_accept_x_flow",
            ("c_accept_event", "accept_flow"),
            include=(
                ("backpressure_wait", "waiting"),
                ("single_beat_accept", "accepted"),
                ("multibeat_last_accept", "accepted"),
                ("release_nonlast_accept", "accepted"),
                ("release_last_accept", "accepted"),
                ("response_complete", "completed"),
            ),
            description=(
                "[CK-C-ACCEPT] C backpressure, single-beat, multi-beat, release "
                "last/non-last, and completion events are sampled at real DUT "
                "handshake phases."
            ),
        ),
    ),
    goal=FUNCTIONAL_GOAL,
    description=(
        "Functional coverage for FG-ACCEPT (FC-A-MAP, FC-PF-ARB, "
        "FC-C-ACCEPT), sampled from DUT channel monitors."
    ),
)


# FG-L1-RESP: B/D response delivery and E GrantAck accounting.
FG_L1_RESP = CoverGroupDef(
    "FG-L1-RESP",
    (
        _point(
            "b_response_event",
            (
                "backpressure_wait",
                "delivered",
                "backpressure_recovered_delivery",
                "completion_observed",
            ),
            source="b_response_event",
            description=(
                "[CK-B-RESP] DUT-observed B-channel valid/ready phase and "
                "completion snapshot covering S-B-PROBE-RESP; duplicate and "
                "wrong-identity detection remains a scoreboard obligation."
            ),
        ),
        _point(
            "d_response_event",
            (
                "backpressure_wait",
                "hit_delivery",
                "refill_delivery",
                "backpressure_recovered",
                "denied",
                "corrupt",
                "completion_observed",
            ),
            source="d_response_event",
            description=(
                "[CK-D-RESP] DUT-observed D-channel valid/ready handshake and "
                "decoded result class covering S-D-HIT-RESP and "
                "S-D-COMPLETION-BOUNDED."
            ),
        ),
        _point(
            "e_ack_event",
            (
                "matched_ack",
                "delayed_ack",
                "no_new_d_observed",
                "slot_reuse_observed",
            ),
            source="e_ack_event",
            description=(
                "[CK-E-ACK] DUT-observed E-channel sink match, timing, absence "
                "of a new D response, and later grant-slot reuse covering "
                "S-E-GRANT-ACK."
            ),
        ),
        _point(
            "response_flow",
            ("waiting", "delivered", "completed", "acknowledged"),
            source="response_flow",
            description=(
                "[CK-B-RESP, CK-D-RESP, CK-E-ACK] DUT-observed response and "
                "acknowledgement phase at the monitor snapshot."
            ),
        ),
        _point(
            "e_unmatched_diagnostic",
            ("high_sink_bits", "unmatched_sink", "duplicate_ack"),
            source="e_unmatched_diagnostic",
            weight=0,
            description=(
                "[CK-E-ACK] OPEN OP-E-SINK diagnostic for sink[7:4], unmatched "
                "sink, and duplicate GrantAck; excluded from functional target "
                "until the TileLink E-channel contract is confirmed."
            ),
        ),
    ),
    (
        _cross(
            "b_response_x_flow",
            ("b_response_event", "response_flow"),
            include=(
                ("backpressure_wait", "waiting"),
                ("delivered", "delivered"),
                ("backpressure_recovered_delivery", "delivered"),
                ("completion_observed", "completed"),
            ),
            description=(
                "[CK-B-RESP] B response wait, delivery, ready recovery, and "
                "completion are crossed with actual channel flow."
            ),
        ),
        _cross(
            "d_response_x_flow",
            ("d_response_event", "response_flow"),
            include=(
                ("backpressure_wait", "waiting"),
                ("hit_delivery", "delivered"),
                ("refill_delivery", "delivered"),
                ("backpressure_recovered", "delivered"),
                ("denied", "delivered"),
                ("corrupt", "delivered"),
                ("completion_observed", "completed"),
            ),
            description=(
                "[CK-D-RESP] Hit/refill/error D responses and backpressure "
                "recovery are crossed with observed delivery completion."
            ),
        ),
        _cross(
            "e_ack_x_flow",
            ("e_ack_event", "response_flow"),
            include=(
                ("matched_ack", "acknowledged"),
                ("delayed_ack", "acknowledged"),
                ("no_new_d_observed", "acknowledged"),
                ("slot_reuse_observed", "completed"),
            ),
            description=(
                "[CK-E-ACK] E acknowledgement outcomes are crossed with the "
                "observed acknowledgement and later-slot-reuse phases."
            ),
        ),
    ),
    goal=FUNCTIONAL_GOAL,
    description=(
        "Functional coverage for FG-L1-RESP (FC-B-RESP, FC-D-RESP, FC-E-ACK), "
        "sampled from B/D/E channel monitors and request ledgers."
    ),
)


# FG-HIT-MISS: hit, merge/capacity, refill, and release behavior.
FG_HIT_MISS = CoverGroupDef(
    "FG-HIT-MISS",
    (
        _point(
            "cache_access_event",
            (
                "hit_completed",
                "same_line_merged",
                "capacity_16_full",
                "capacity_release_progress",
                "adjacent_way_isolated",
            ),
            source="cache_access_event",
            description=(
                "[CK-HIT, CK-MISS-MERGE] DUT-observed hit completion, same-line "
                "merge, 16-entry capacity pressure, capacity recovery, and "
                "adjacent-way isolation covering S-HIT-READ-AFTER-WRITE, "
                "S-MISS-MERGE-SAME-LINE, and S-MISS-CAPACITY-16."
            ),
        ),
        _point(
            "refill_event",
            (
                "first_beat",
                "middle_beat",
                "last_beat",
                "data_refill_observed",
                "request_completed",
            ),
            source="refill_event",
            description=(
                "[CK-REFILL] DUT-observed first/middle/last RXDAT beats, "
                "io_dataRefill_valid, and requester completion covering "
                "S-REFILL-BASIC."
            ),
        ),
        _point(
            "release_event",
            (
                "writeback_started",
                "writeback_completed",
                "next_access_completed",
            ),
            source="release_event",
            description=(
                "[CK-RELEASE] DUT-observed TXDAT writeback start/completion and "
                "subsequent access completion covering S-RELEASE-WRITEBACK."
            ),
        ),
        _point(
            "memory_flow",
            (
                "outstanding",
                "backpressured",
                "in_progress",
                "completed",
                "slot_reused",
            ),
            source="memory_flow",
            description=(
                "[CK-HIT, CK-MISS-MERGE, CK-REFILL, CK-RELEASE] DUT-observed "
                "memory-transaction phase at the monitor snapshot."
            ),
        ),
        _point(
            "refill_error_diagnostic",
            ("resp_err_error", "poison_error", "data_check_error"),
            source="refill_error_diagnostic",
            weight=0,
            description=(
                "[CK-REFILL] OPEN/deferred S-REFILL-POISON diagnostic for "
                "respErr, poison, and dataCheck error domains; excluded until "
                "an independent CHI error-propagation contract exists."
            ),
        ),
        _point(
            "release_reuse_diagnostic",
            (
                "writeback_backpressured_reuse_probe",
                "premature_reuse_observed",
            ),
            source="release_reuse_diagnostic",
            weight=0,
            description=(
                "[CK-RELEASE] OPEN/deferred S-REL-REUSE-RACE diagnostic; "
                "excluded until replacement and writeback-completion contracts "
                "define legal reuse timing."
            ),
        ),
    ),
    (
        _cross(
            "cache_access_x_flow",
            ("cache_access_event", "memory_flow"),
            include=(
                ("hit_completed", "completed"),
                ("same_line_merged", "in_progress"),
                ("same_line_merged", "completed"),
                ("capacity_16_full", "backpressured"),
                ("capacity_release_progress", "outstanding"),
                ("capacity_release_progress", "completed"),
                ("adjacent_way_isolated", "completed"),
            ),
            description=(
                "[CK-HIT, CK-MISS-MERGE] Hit, merge, full-capacity, recovery, "
                "and isolation outcomes are crossed with real transaction flow."
            ),
        ),
        _cross(
            "refill_x_flow",
            ("refill_event", "memory_flow"),
            include=(
                ("first_beat", "in_progress"),
                ("middle_beat", "in_progress"),
                ("last_beat", "in_progress"),
                ("data_refill_observed", "completed"),
                ("request_completed", "completed"),
            ),
            description=(
                "[CK-REFILL] Refill beat boundaries and event/completion are "
                "crossed with observed transaction progress."
            ),
        ),
        _cross(
            "release_x_flow",
            ("release_event", "memory_flow"),
            include=(
                ("writeback_started", "in_progress"),
                ("writeback_completed", "completed"),
                ("next_access_completed", "slot_reused"),
            ),
            description=(
                "[CK-RELEASE] Writeback start/completion and post-writeback "
                "access are crossed with observed memory flow."
            ),
        ),
    ),
    goal=FUNCTIONAL_GOAL,
    description=(
        "Functional coverage for FG-HIT-MISS (FC-HIT, FC-MISS-MERGE, "
        "FC-REFILL, FC-RELEASE), sampled from RX, TXDAT, response, and "
        "transaction-ledger monitors."
    ),
)


# FG-CHI-TX: TXREQ, TXRSP/TXDAT, and 16-way pCrd behavior.
FG_CHI_TX = CoverGroupDef(
    "FG-CHI-TX",
    (
        _point(
            "txreq_event",
            (
                "pipe_request",
                "mshr_request",
                "backpressured_wait",
                "delivered",
                "concurrent_delivery",
            ),
            source="txreq_event",
            description=(
                "[CK-TX-REQ] DUT-observed TXREQ request class, ready "
                "backpressure, handshake delivery, and concurrent delivery "
                "covering S-TXREQ-FIELDS and S-TXREQ-CONCURRENT."
            ),
        ),
        _point(
            "txrsp_event",
            ("dispatch_wait", "delivered", "backpressure_recovered"),
            source="txrsp_event",
            description=(
                "[CK-TX-RSP-DAT] DUT-observed TXRSP ready/valid phases "
                "covering response delivery in S-TXRSP-DELIVER."
            ),
        ),
        _point(
            "txdat_event",
            (
                "dispatch_wait",
                "single_beat_delivered",
                "multibeat_delivered",
                "backpressure_recovered",
            ),
            source="txdat_event",
            description=(
                "[CK-TX-RSP-DAT] DUT-observed TXDAT ready/valid phases and "
                "single/multi-beat delivery covering S-TXDAT-WRITEBACK."
            ),
        ),
        _point(
            "pcrd_event",
            ("query_active", "delayed_grant", "grant_paired", "all16_active"),
            source="pcrd_event",
            description=(
                "[CK-PCRD] DUT-observed io_pCrd_k query/grant activity across "
                "single-channel and all-16-channel traffic covering "
                "S-PCRD-QUERY-GRANT and S-PCRD-ALL16."
            ),
        ),
        _point(
            "tx_flow",
            ("waiting", "delivered", "completed"),
            source="tx_flow",
            description=(
                "[CK-TX-REQ, CK-TX-RSP-DAT, CK-PCRD] DUT-observed transmit "
                "flow phase at the monitor snapshot."
            ),
        ),
    ),
    (
        _cross(
            "txreq_x_flow",
            ("txreq_event", "tx_flow"),
            include=(
                ("pipe_request", "completed"),
                ("mshr_request", "completed"),
                ("backpressured_wait", "waiting"),
                ("delivered", "delivered"),
                ("concurrent_delivery", "delivered"),
            ),
            description=(
                "[CK-TX-REQ] TXREQ source classes, backpressure, and "
                "concurrent delivery are crossed with observed transmit flow."
            ),
        ),
        _cross(
            "txrsp_x_flow",
            ("txrsp_event", "tx_flow"),
            include=(
                ("dispatch_wait", "waiting"),
                ("delivered", "delivered"),
                ("backpressure_recovered", "completed"),
            ),
            description=(
                "[CK-TX-RSP-DAT] TXRSP wait, delivery, and ready recovery are "
                "crossed with observed transmit flow."
            ),
        ),
        _cross(
            "txdat_x_flow",
            ("txdat_event", "tx_flow"),
            include=(
                ("dispatch_wait", "waiting"),
                ("single_beat_delivered", "delivered"),
                ("multibeat_delivered", "completed"),
                ("backpressure_recovered", "completed"),
            ),
            description=(
                "[CK-TX-RSP-DAT] TXDAT wait, single/multi-beat delivery, and "
                "ready recovery are crossed with observed transmit flow."
            ),
        ),
        _cross(
            "pcrd_x_flow",
            ("pcrd_event", "tx_flow"),
            include=(
                ("query_active", "waiting"),
                ("delayed_grant", "waiting"),
                ("grant_paired", "delivered"),
                ("all16_active", "completed"),
            ),
            description=(
                "[CK-PCRD] pCrd query, delayed grant, paired completion, and "
                "all-16-channel activity are crossed with transmit flow."
            ),
        ),
    ),
    goal=FUNCTIONAL_GOAL,
    description=(
        "Functional coverage for FG-CHI-TX (FC-TX-REQ, FC-TX-RSP-DAT, "
        "FC-PCRD), sampled from CHI output and pCrd channel monitors."
    ),
)


# FG-CHI-RX: RXSNP, RXRSP, and RXDAT acceptance/completion.
FG_CHI_RX = CoverGroupDef(
    "FG-CHI-RX",
    (
        _point(
            "rxsnp_event",
            ("backpressure_wait", "accepted", "response_issued"),
            source="rxsnp_event",
            description=(
                "[CK-RX-SNP] DUT-observed RXSNP ready/valid acceptance and "
                "subsequent response covering S-RXSNP-ACCEPT."
            ),
        ),
        _point(
            "rxrsp_event",
            (
                "matching_success",
                "matching_error",
                "completion_propagated",
            ),
            source="rxrsp_event",
            description=(
                "[CK-RX-RSP] DUT-observed matched success/error RXRSP and "
                "completion propagation covering S-RXRSP-MATCH."
            ),
        ),
        _point(
            "rxdat_event",
            ("first_beat", "middle_beat", "last_beat", "refill_completed"),
            source="rxdat_event",
            description=(
                "[CK-RX-DAT] DUT-observed RX data beat boundaries and refill "
                "completion covering S-RXDAT-MULTIBEAT."
            ),
        ),
        _point(
            "rx_flow",
            ("waiting", "accepted", "completed"),
            source="rx_flow",
            description=(
                "[CK-RX-SNP, CK-RX-RSP, CK-RX-DAT] DUT-observed receive phase "
                "at the monitor snapshot."
            ),
        ),
        _point(
            "rxsnp_concurrent_diagnostic",
            ("same_line_inflight", "adjacent_line_inflight", "ret_to_src"),
            source="rxsnp_concurrent_diagnostic",
            weight=0,
            description=(
                "[CK-RX-SNP] OPEN/deferred S-RXSNP-CONCURRENT diagnostic; "
                "excluded until snoop concurrency and coherence contracts are "
                "confirmed."
            ),
        ),
        _point(
            "rxrsp_retry_diagnostic",
            ("retry_response", "late_or_unmatched_response", "duplicate_response"),
            source="rxrsp_retry_diagnostic",
            weight=0,
            description=(
                "[CK-RX-RSP] OPEN/deferred S-RXRSP-RETRY diagnostic; excluded "
                "until retry, late-response, and unmatched-response contracts "
                "are confirmed."
            ),
        ),
    ),
    (
        _cross(
            "rxsnp_x_flow",
            ("rxsnp_event", "rx_flow"),
            include=(
                ("backpressure_wait", "waiting"),
                ("accepted", "accepted"),
                ("response_issued", "completed"),
            ),
            description=(
                "[CK-RX-SNP] RXSNP backpressure, acceptance, and response "
                "completion are crossed with observed receive flow."
            ),
        ),
        _cross(
            "rxrsp_x_flow",
            ("rxrsp_event", "rx_flow"),
            include=(
                ("matching_success", "accepted"),
                ("matching_error", "accepted"),
                ("completion_propagated", "completed"),
            ),
            description=(
                "[CK-RX-RSP] Matched success/error notification and propagated "
                "completion are crossed with receive flow."
            ),
        ),
        _cross(
            "rxdat_x_flow",
            ("rxdat_event", "rx_flow"),
            include=(
                ("first_beat", "accepted"),
                ("middle_beat", "accepted"),
                ("last_beat", "accepted"),
                ("refill_completed", "completed"),
            ),
            description=(
                "[CK-RX-DAT] First/middle/last data beats and refill completion "
                "are crossed with observed receive flow."
            ),
        ),
    ),
    goal=FUNCTIONAL_GOAL,
    description=(
        "Functional coverage for FG-CHI-RX (FC-RX-SNP, FC-RX-RSP, FC-RX-DAT), "
        "sampled from CHI input and requester-completion monitors."
    ),
)


# FG-PF-HINT-STATS: hint, prefetch training/response, and status/performance.
FG_PF_HINT_STATS = CoverGroupDef(
    "FG-PF-HINT-STATS",
    (
        _point(
            "l1hint_event",
            ("backpressure_wait", "delivered", "backpressure_recovered"),
            source="l1hint_event",
            description=(
                "[CK-L1HINT] DUT-observed io_l1Hint valid/ready phases and "
                "delivery covering S-HINT-EVENT."
            ),
        ),
        _point(
            "pftrain_event",
            (
                "hit_training",
                "miss_training",
                "cdp_hit_trigger",
                "cdp_refill_trigger",
            ),
            source="pftrain_event",
            description=(
                "[CK-PF-TRAIN] DUT-observed prefetch_train hit/miss events and "
                "cdp_triggers hit/refill sources covering S-PFTRAIN-EVENTS."
            ),
        ),
        _point(
            "pfresp_event",
            (
                "from_l2pft_delivered",
                "non_l2pft_kept_off_channel",
                "backpressure_wait",
                "queue_pressure",
                "queue_recovered",
            ),
            source="pfresp_event",
            description=(
                "[CK-PF-RESP] DUT-observed prefetch_resp event classes covering "
                "S-PFRESP-FROML2PFT and S-PFRESP-BACKPRESSURE."
            ),
        ),
        _point(
            "status_perf_event",
            (
                "error_event",
                "error_reset_clear",
                "l2miss_asserted",
                "l2miss_cleared",
                "data_refill_event",
                "perf_delayed_event",
            ),
            source="status_perf_event",
            description=(
                "[CK-STATUS-PERF] DUT-observed error, reset-clear, l2Miss, "
                "dataRefill, and delayed perf event classes covering "
                "S-ERR-EVENT and S-REFILL-L2MISS-PERF."
            ),
        ),
        _point(
            "stat_flow",
            ("waiting", "asserted", "delivered", "cleared"),
            source="stat_flow",
            description=(
                "[CK-L1HINT, CK-PF-TRAIN, CK-PF-RESP, CK-STATUS-PERF] "
                "DUT-observed status/event phase at the monitor snapshot."
            ),
        ),
    ),
    (
        _cross(
            "l1hint_x_flow",
            ("l1hint_event", "stat_flow"),
            include=(
                ("backpressure_wait", "waiting"),
                ("delivered", "delivered"),
                ("backpressure_recovered", "delivered"),
            ),
            description=(
                "[CK-L1HINT] Hint backpressure, delivery, and recovery are "
                "crossed with observed status flow."
            ),
        ),
        _cross(
            "pftrain_x_flow",
            ("pftrain_event", "stat_flow"),
            include=(
                ("hit_training", "asserted"),
                ("miss_training", "asserted"),
                ("cdp_hit_trigger", "asserted"),
                ("cdp_refill_trigger", "asserted"),
            ),
            description=(
                "[CK-PF-TRAIN] Hit/miss training and CDP trigger sources are "
                "crossed with observed assertion flow."
            ),
        ),
        _cross(
            "pfresp_x_flow",
            ("pfresp_event", "stat_flow"),
            include=(
                ("from_l2pft_delivered", "delivered"),
                ("non_l2pft_kept_off_channel", "cleared"),
                ("backpressure_wait", "waiting"),
                ("queue_pressure", "asserted"),
                ("queue_recovered", "delivered"),
            ),
            description=(
                "[CK-PF-RESP] Prefetch response routing, backpressure, and "
                "queue recovery are crossed with observed status flow."
            ),
        ),
        _cross(
            "status_perf_x_flow",
            ("status_perf_event", "stat_flow"),
            include=(
                ("error_event", "asserted"),
                ("error_reset_clear", "cleared"),
                ("l2miss_asserted", "asserted"),
                ("l2miss_cleared", "cleared"),
                ("data_refill_event", "delivered"),
                ("perf_delayed_event", "delivered"),
            ),
            description=(
                "[CK-STATUS-PERF] Error, l2Miss, refill, and perf events are "
                "crossed with observed assertion/delivery/clear flow."
            ),
        ),
    ),
    goal=FUNCTIONAL_GOAL,
    description=(
        "Functional coverage for FG-PF-HINT-STATS (FC-L1HINT, FC-PF-TRAIN, "
        "FC-PF-RESP, FC-STATUS-PERF), sampled from dedicated output monitors."
    ),
)


# FG-RESET: idle reset and post-reset recovery; in-flight reset stays open.
FG_RESET = CoverGroupDef(
    "FG-RESET",
    (
        _point(
            "reset_event",
            (
                "idle_reset_asserted",
                "idle_reset_released",
                "post_reset_accepted",
                "post_reset_completed",
            ),
            source="reset_event",
            description=(
                "[CK-RESET] DUT-observed idle reset assertion/release and "
                "post-reset transaction acceptance/completion covering "
                "S-RESET-IDLE-RECOVER."
            ),
        ),
        _point(
            "reset_phase",
            ("asserted", "released", "accepted", "completed"),
            source="reset_phase",
            description=(
                "[CK-RESET] DUT-observed reset and recovery phase at the "
                "monitor snapshot."
            ),
        ),
        _point(
            "inflight_reset_diagnostic",
            (
                "inflight_asserted",
                "late_response_observed",
                "post_reset_id_reuse_probe",
            ),
            source="inflight_reset_diagnostic",
            weight=0,
            description=(
                "[CK-RESET] OPEN/deferred S-RESET-INFLIGHT diagnostic; "
                "excluded until the in-flight cancellation and late-response "
                "contract is confirmed."
            ),
        ),
    ),
    (
        _cross(
            "reset_x_phase",
            ("reset_event", "reset_phase"),
            include=(
                ("idle_reset_asserted", "asserted"),
                ("idle_reset_released", "released"),
                ("post_reset_accepted", "accepted"),
                ("post_reset_completed", "completed"),
            ),
            description=(
                "[CK-RESET] Idle assertion/release and post-reset transaction "
                "acceptance/completion are crossed with their observed phases."
            ),
        ),
    ),
    goal=FUNCTIONAL_GOAL,
    description=(
        "Functional coverage for FG-RESET (FC-RESET), with deferred in-flight "
        "reset behavior isolated as a zero-weight diagnostic."
    ),
)


# FG-BIST: bore selection, two child pipelines, and ack/outdata response.
FG_BIST = CoverGroupDef(
    "FG-BIST",
    (
        _point(
            "bist_select_event",
            ("mbist_all", "pipe0_array", "pipe1_array", "nonselected"),
            source="bist_select_event",
            description=(
                "[CK-BIST] DUT-observed bore selection by mbist_all, pipeline_0 "
                "array, pipeline_1 array, or non-selected value covering "
                "S-BIST-SELECT."
            ),
        ),
        _point(
            "bist_pipeline_event",
            (
                "request_sampled",
                "ack_returned",
                "outdata_updated",
                "idle_unselected",
            ),
            source="bist_pipeline_event",
            description=(
                "[CK-BIST] DUT-observed bore request sampling, ack/outdata "
                "response, and non-selected idle behavior."
            ),
        ),
        _point(
            "bist_phase",
            ("selected", "pending", "acknowledged", "idle"),
            source="bist_phase",
            description=(
                "[CK-BIST] DUT-observed BIST pipeline phase at the monitor "
                "snapshot."
            ),
        ),
        _point(
            "bist_pipe0_truncation_diagnostic",
            ("array_low5", "addr_low10", "full_compare_pending"),
            source="bist_pipe0_truncation_diagnostic",
            weight=0,
            description=(
                "[CK-BIST] OPEN OP-BIST-PIPE0 diagnostic for pipeline_0 width "
                "truncation and full data comparison; excluded until the DFT "
                "contract is confirmed."
            ),
        ),
    ),
    (
        _cross(
            "bist_select_x_phase",
            ("bist_select_event", "bist_phase"),
            include=(
                ("mbist_all", "selected"),
                ("pipe0_array", "pending"),
                ("pipe0_array", "acknowledged"),
                ("pipe1_array", "pending"),
                ("pipe1_array", "acknowledged"),
                ("nonselected", "idle"),
            ),
            description=(
                "[CK-BIST] mbist_all and pipeline_0/1 selections are crossed "
                "with observed pending/ack/idle phases; non-selected has no "
                "active request."
            ),
        ),
        _cross(
            "bist_pipeline_x_phase",
            ("bist_pipeline_event", "bist_phase"),
            include=(
                ("request_sampled", "pending"),
                ("ack_returned", "acknowledged"),
                ("outdata_updated", "acknowledged"),
                ("idle_unselected", "idle"),
            ),
            description=(
                "[CK-BIST] Request, ack, outdata, and idle observations are "
                "crossed with their actual pipeline phases."
            ),
        ),
    ),
    goal=FUNCTIONAL_GOAL,
    description=(
        "Functional coverage for FG-BIST (FC-BIST), sampled from bore pins and "
        "allowed child-pipeline snapshots; full MBIST data checking remains an "
        "OPEN diagnostic until the DFT contract exists."
    ),
)


FORMAL_COVERAGE_GROUPS: dict[str, CoverGroupDef] = {
    "FG-ACCEPT": FG_ACCEPT,
    "FG-L1-RESP": FG_L1_RESP,
    "FG-HIT-MISS": FG_HIT_MISS,
    "FG-CHI-TX": FG_CHI_TX,
    "FG-CHI-RX": FG_CHI_RX,
    "FG-PF-HINT-STATS": FG_PF_HINT_STATS,
    "FG-RESET": FG_RESET,
    "FG-BIST": FG_BIST,
}


CHECKPOINT_TO_GROUP = {
    "CK-A-MAP": "FG-ACCEPT",
    "CK-PF-ARB": "FG-ACCEPT",
    "CK-C-ACCEPT": "FG-ACCEPT",
    "CK-B-RESP": "FG-L1-RESP",
    "CK-D-RESP": "FG-L1-RESP",
    "CK-E-ACK": "FG-L1-RESP",
    "CK-HIT": "FG-HIT-MISS",
    "CK-MISS-MERGE": "FG-HIT-MISS",
    "CK-REFILL": "FG-HIT-MISS",
    "CK-RELEASE": "FG-HIT-MISS",
    "CK-TX-REQ": "FG-CHI-TX",
    "CK-TX-RSP-DAT": "FG-CHI-TX",
    "CK-PCRD": "FG-CHI-TX",
    "CK-RX-SNP": "FG-CHI-RX",
    "CK-RX-RSP": "FG-CHI-RX",
    "CK-RX-DAT": "FG-CHI-RX",
    "CK-L1HINT": "FG-PF-HINT-STATS",
    "CK-PF-TRAIN": "FG-PF-HINT-STATS",
    "CK-PF-RESP": "FG-PF-HINT-STATS",
    "CK-STATUS-PERF": "FG-PF-HINT-STATS",
    "CK-RESET": "FG-RESET",
    "CK-BIST": "FG-BIST",
}


SCENARIO_TO_CHECKPOINT = {
    "S-A-MAP-BASIC": "CK-A-MAP",
    "S-A-MAP-VARIANTS": "CK-A-MAP",
    "S-PF-ARB-PRIO": "CK-PF-ARB",
    "S-C-ACCEPT-MULTIBEAT": "CK-C-ACCEPT",
    "S-C-RELEASE-BUF": "CK-C-ACCEPT",
    "S-B-PROBE-RESP": "CK-B-RESP",
    "S-D-HIT-RESP": "CK-D-RESP",
    "S-D-COMPLETION-BOUNDED": "CK-D-RESP",
    "S-E-GRANT-ACK": "CK-E-ACK",
    "S-HIT-READ-AFTER-WRITE": "CK-HIT",
    "S-MISS-MERGE-SAME-LINE": "CK-MISS-MERGE",
    "S-MISS-CAPACITY-16": "CK-MISS-MERGE",
    "S-REFILL-BASIC": "CK-REFILL",
    "S-REFILL-POISON": "CK-REFILL",
    "S-RELEASE-WRITEBACK": "CK-RELEASE",
    "S-REL-REUSE-RACE": "CK-RELEASE",
    "S-TXREQ-FIELDS": "CK-TX-REQ",
    "S-TXREQ-CONCURRENT": "CK-TX-REQ",
    "S-TXRSP-DELIVER": "CK-TX-RSP-DAT",
    "S-TXDAT-WRITEBACK": "CK-TX-RSP-DAT",
    "S-PCRD-QUERY-GRANT": "CK-PCRD",
    "S-PCRD-ALL16": "CK-PCRD",
    "S-RXSNP-ACCEPT": "CK-RX-SNP",
    "S-RXSNP-CONCURRENT": "CK-RX-SNP",
    "S-RXRSP-MATCH": "CK-RX-RSP",
    "S-RXRSP-RETRY": "CK-RX-RSP",
    "S-RXDAT-MULTIBEAT": "CK-RX-DAT",
    "S-HINT-EVENT": "CK-L1HINT",
    "S-PFTRAIN-EVENTS": "CK-PF-TRAIN",
    "S-PFRESP-FROML2PFT": "CK-PF-RESP",
    "S-PFRESP-BACKPRESSURE": "CK-PF-RESP",
    "S-ERR-EVENT": "CK-STATUS-PERF",
    "S-REFILL-L2MISS-PERF": "CK-STATUS-PERF",
    "S-RESET-IDLE-RECOVER": "CK-RESET",
    "S-RESET-INFLIGHT": "CK-RESET",
    "S-BIST-SELECT": "CK-BIST",
}
ACTIVE_SCENARIOS = frozenset(SCENARIO_TO_CHECKPOINT) - {
    "S-REFILL-POISON",
    "S-REL-REUSE-RACE",
    "S-RXSNP-CONCURRENT",
    "S-RXRSP-RETRY",
    "S-RESET-INFLIGHT",
}
DEFERRED_SCENARIOS = frozenset(SCENARIO_TO_CHECKPOINT) - ACTIVE_SCENARIOS


GROUP_POINT_NAMES = {
    "FG-ACCEPT": (
        "a_map_event",
        "prefetch_arb_event",
        "c_accept_event",
        "accept_flow",
    ),
    "FG-L1-RESP": (
        "b_response_event",
        "d_response_event",
        "e_ack_event",
        "response_flow",
        "e_unmatched_diagnostic",
    ),
    "FG-HIT-MISS": (
        "cache_access_event",
        "refill_event",
        "release_event",
        "memory_flow",
        "refill_error_diagnostic",
        "release_reuse_diagnostic",
    ),
    "FG-CHI-TX": (
        "txreq_event",
        "txrsp_event",
        "txdat_event",
        "pcrd_event",
        "tx_flow",
    ),
    "FG-CHI-RX": (
        "rxsnp_event",
        "rxrsp_event",
        "rxdat_event",
        "rx_flow",
        "rxsnp_concurrent_diagnostic",
        "rxrsp_retry_diagnostic",
    ),
    "FG-PF-HINT-STATS": (
        "l1hint_event",
        "pftrain_event",
        "pfresp_event",
        "status_perf_event",
        "stat_flow",
    ),
    "FG-RESET": (
        "reset_event",
        "reset_phase",
        "inflight_reset_diagnostic",
    ),
    "FG-BIST": (
        "bist_select_event",
        "bist_pipeline_event",
        "bist_phase",
        "bist_pipe0_truncation_diagnostic",
    ),
}


@dataclass(frozen=True)
class SamplingBinding:
    """Declared runtime path from a real DUT monitor into one formal group."""

    group_id: str
    checkpoint_ids: tuple[str, ...]
    sample_at: str
    observed_sources: tuple[str, ...]


SAMPLING_BINDINGS: dict[str, SamplingBinding] = {
    "FG-ACCEPT": SamplingBinding(
        "FG-ACCEPT",
        ("CK-A-MAP", "CK-PF-ARB", "CK-C-ACCEPT"),
        "rising edges of A, prefetch_req, and C valid/ready monitors plus the "
        "matching request-completion callback",
        (
            "io_in_a_valid/ready and io_in_a_bits_*",
            "io_prefetch_req_valid/ready and io_prefetch_req_bits_*",
            "io_in_c_valid/ready and io_in_c_bits_*",
            "D/CHI completion monitor snapshot",
        ),
    ),
    "FG-L1-RESP": SamplingBinding(
        "FG-L1-RESP",
        ("CK-B-RESP", "CK-D-RESP", "CK-E-ACK"),
        "rising edges of B/D/E channel monitors and the request ledger update",
        (
            "io_in_b_valid/ready and io_in_b_bits_*",
            "io_in_d_valid/ready and io_in_d_bits_*",
            "io_in_e_valid and io_in_e_bits_sink",
            "accepted-to-completed request ledger",
        ),
    ),
    "FG-HIT-MISS": SamplingBinding(
        "FG-HIT-MISS",
        ("CK-HIT", "CK-MISS-MERGE", "CK-REFILL", "CK-RELEASE"),
        "request completion, RXDAT beat, io_dataRefill, TXDAT writeback, and "
        "slot-reuse monitor callbacks",
        (
            "request ledger and D/B response snapshots",
            "io_out_rx_dat_valid and dataID/txnID/data",
            "io_dataRefill_valid/latency",
            "TXDAT handshake and post-writeback access snapshot",
        ),
    ),
    "FG-CHI-TX": SamplingBinding(
        "FG-CHI-TX",
        ("CK-TX-REQ", "CK-TX-RSP-DAT", "CK-PCRD"),
        "rising edges of TXREQ/TXRSP/TXDAT ready-valid monitors and pCrd "
        "query/grant monitors",
        (
            "io_out_tx_req_valid/ready and io_out_tx_req_bits_*",
            "io_out_tx_rsp_valid/ready and io_out_tx_rsp_bits_*",
            "io_out_tx_dat_valid/ready and io_out_tx_dat_bits_*",
            "io_pCrd_0..15_query_* and io_pCrd_0..15_grant",
        ),
    ),
    "FG-CHI-RX": SamplingBinding(
        "FG-CHI-RX",
        ("CK-RX-SNP", "CK-RX-RSP", "CK-RX-DAT"),
        "RXSNP ready-valid, valid-only RXRSP, RXDAT beat, and requester "
        "completion monitor callbacks",
        (
            "io_out_rx_snp_valid/ready and io_out_rx_snp_bits_*",
            "io_out_rx_rsp_valid and io_out_rx_rsp_bits_*",
            "io_out_rx_dat_valid and io_out_rx_dat_bits_*",
            "matching requester completion snapshot",
        ),
    ),
    "FG-PF-HINT-STATS": SamplingBinding(
        "FG-PF-HINT-STATS",
        ("CK-L1HINT", "CK-PF-TRAIN", "CK-PF-RESP", "CK-STATUS-PERF"),
        "l1Hint ready-valid, prefetch_train/cdp_triggers, prefetch_resp "
        "ready-valid, and status/perf edge monitors",
        (
            "io_l1Hint_valid/ready and io_l1Hint_bits_*",
            "io_prefetch_train_valid/bits_* and io_cdp_triggers_*",
            "io_prefetch_resp_valid/ready and D-response control snapshot",
            "io_error_*, io_l2Miss, io_dataRefill_*, and io_perf_*",
        ),
    ),
    "FG-RESET": SamplingBinding(
        "FG-RESET",
        ("CK-RESET",),
        "reset assertion/release edges and post-reset request-completion "
        "monitor callback",
        (
            "clock, reset",
            "io_error_valid and explicitly resettable control outputs",
            "post-reset A/B/C/D/CHI transaction ledger",
        ),
    ),
    "FG-BIST": SamplingBinding(
        "FG-BIST",
        ("CK-BIST",),
        "bore request/ack/outdata pin monitor and allowed child-pipeline "
        "snapshot callbacks",
        (
            "boreChildrenBd_bore_*",
            "sigFromSrams_*",
            "childBd_* from the selected mbistPl pipeline",
        ),
    ),
}


def instantiate_formal_coverage(
    *,
    run_id: str | None = None,
    run_metadata: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Create one authoritative group instance per design function group."""
    instances: dict[str, Any] = {}
    for group_id, definition in FORMAL_COVERAGE_GROUPS.items():
        group_run_id = f"{run_id}/{group_id}" if run_id else None
        instances[group_id] = definition.instantiate(
            f"slice0.{group_id.lower()}",
            run_id=group_run_id,
            run_metadata=run_metadata,
            contract=COVERAGE_CONTRACT,
            capture=True,
        )
    return instances


def _complete_record(group_id: str, record: Mapping[str, Any]) -> dict[str, Any]:
    """Fill points that do not apply to a single event with an ignored value."""
    names = GROUP_POINT_NAMES[group_id]
    unknown = set(record) - set(names)
    if unknown:
        raise KeyError(
            f"{group_id} received undeclared coverage fields: {sorted(unknown)}"
        )
    payload = {name: NOT_APPLICABLE for name in names}
    payload.update(record)
    return payload


def sample_accept(
    group: Any,
    record: Mapping[str, Any],
    *,
    metadata: Mapping[str, Any] | None = None,
) -> Any:
    """Sample FG-ACCEPT from a real A/prefetch/C monitor snapshot."""
    return group.sample(
        _complete_record("FG-ACCEPT", record), metadata=metadata, details=False
    )


def sample_l1_resp(
    group: Any,
    record: Mapping[str, Any],
    *,
    metadata: Mapping[str, Any] | None = None,
) -> Any:
    """Sample FG-L1-RESP from a real B/D/E monitor snapshot."""
    return group.sample(
        _complete_record("FG-L1-RESP", record), metadata=metadata, details=False
    )


def sample_hit_miss(
    group: Any,
    record: Mapping[str, Any],
    *,
    metadata: Mapping[str, Any] | None = None,
) -> Any:
    """Sample FG-HIT-MISS from refill/writeback/ledger snapshots."""
    return group.sample(
        _complete_record("FG-HIT-MISS", record), metadata=metadata, details=False
    )


def sample_chi_tx(
    group: Any,
    record: Mapping[str, Any],
    *,
    metadata: Mapping[str, Any] | None = None,
) -> Any:
    """Sample FG-CHI-TX from real CHI output and pCrd snapshots."""
    return group.sample(
        _complete_record("FG-CHI-TX", record), metadata=metadata, details=False
    )


def sample_chi_rx(
    group: Any,
    record: Mapping[str, Any],
    *,
    metadata: Mapping[str, Any] | None = None,
) -> Any:
    """Sample FG-CHI-RX from real CHI input snapshots."""
    return group.sample(
        _complete_record("FG-CHI-RX", record), metadata=metadata, details=False
    )


def sample_pf_hint_stats(
    group: Any,
    record: Mapping[str, Any],
    *,
    metadata: Mapping[str, Any] | None = None,
) -> Any:
    """Sample FG-PF-HINT-STATS from real event/status snapshots."""
    return group.sample(
        _complete_record("FG-PF-HINT-STATS", record),
        metadata=metadata,
        details=False,
    )


def sample_reset(
    group: Any,
    record: Mapping[str, Any],
    *,
    metadata: Mapping[str, Any] | None = None,
) -> Any:
    """Sample FG-RESET from real reset and post-reset monitor snapshots."""
    return group.sample(
        _complete_record("FG-RESET", record), metadata=metadata, details=False
    )


def sample_bist(
    group: Any,
    record: Mapping[str, Any],
    *,
    metadata: Mapping[str, Any] | None = None,
) -> Any:
    """Sample FG-BIST from real bore/pipeline snapshots."""
    return group.sample(
        _complete_record("FG-BIST", record), metadata=metadata, details=False
    )


SAMPLE_HELPERS = {
    "FG-ACCEPT": sample_accept,
    "FG-L1-RESP": sample_l1_resp,
    "FG-HIT-MISS": sample_hit_miss,
    "FG-CHI-TX": sample_chi_tx,
    "FG-CHI-RX": sample_chi_rx,
    "FG-PF-HINT-STATS": sample_pf_hint_stats,
    "FG-RESET": sample_reset,
    "FG-BIST": sample_bist,
}


def sample_for_checkpoint(
    group_instances: Mapping[str, Any],
    checkpoint: str,
    record: Mapping[str, Any],
    *,
    metadata: Mapping[str, Any] | None = None,
) -> Any:
    """Dispatch a monitor snapshot to the unique group owning a checkpoint."""
    group_id = CHECKPOINT_TO_GROUP[checkpoint]
    return SAMPLE_HELPERS[group_id](
        group_instances[group_id], record, metadata=metadata
    )
