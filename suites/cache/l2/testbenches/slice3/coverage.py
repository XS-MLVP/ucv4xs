"""Functional coverage model for the staged Slice_3 DUT.

The definitions in this module are derived from
``docs/spec/design/slice3.md`` and
``docs/spec/verification/slice3.md``.  They describe what the monitor and
checker must observe in real DUT transactions; importing or instantiating this
module does not count as a functional hit.

Sampling convention
-------------------
All samples are built by the verification environment from real rising-edge
handshakes, checked transaction records, or pre/post-reset DUT snapshots.
Categorical fields are normalized by the sampler before they reach Toffee.
No sample is derived from the expected-only model, and a test passing does not
by itself count as a hit.

Each formal point/cross keeps the task default goal of 100 percent.  The open
performance requirement ``FC-E-PERF`` and spurious-error diagnostics have
weight zero: they remain visible in reports without requiring a compliant DUT
to violate the contract.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


L1TL_GROUP = CoverGroupDef(
    "slice3.l1tl",
    (
        CoverPointDef(
            "a_accept",
            {
                "not_accepted": Bin.values(0),
                "accepted": Bin.values(1),
            },
            description=(
                "[CK-A-ACCEPT] One sample for every rising edge with "
                "io_in_a_valid=1: accepted is valid&&ready, not_accepted is "
                "valid&&!ready."
            ),
        ),
        CoverPointDef(
            "a_slice_bits",
            {
                "b00": Bin.values(0),
                "b01": Bin.values(1),
                "b10": Bin.values(2),
                "b11": Bin.values(3),
            },
            description=(
                "[CK-A-ACCEPT] Input io_in_a_bits_address[7:6] value recorded "
                "for an accepted miss whose TXREQ address is checked against "
                "the required bits[7:6]=2'h3 rewrite."
            ),
        ),
        CoverPointDef(
            "a_outcome",
            {
                "d_response": Bin.values("d_response"),
                "b_response": Bin.values("b_response"),
                "txreq_miss": Bin.values("txreq_miss"),
            },
            description=(
                "[CK-A-ACCEPT, CK-A-HIT-RESP] Outcome of an accepted A "
                "transaction, classified only after the observed D/B handshake "
                "or observed miss TXREQ."
            ),
        ),
        CoverPointDef(
            "d_valid",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description=(
                "[CK-A-HIT-RESP] io_in_d_valid observed on every active DUT "
                "rising edge."
            ),
        ),
        CoverPointDef(
            "d_ready",
            {"stalled": Bin.values(0), "ready": Bin.values(1)},
            description=(
                "[CK-A-HIT-RESP] io_in_d_ready observed on every active DUT "
                "rising edge to distinguish response backpressure."
            ),
        ),
        CoverPointDef(
            "b_valid",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description=(
                "[CK-A-HIT-RESP] io_in_b_valid observed on every active DUT "
                "rising edge."
            ),
        ),
        CoverPointDef(
            "b_ready",
            {"stalled": Bin.values(0), "ready": Bin.values(1)},
            description=(
                "[CK-A-HIT-RESP] io_in_b_ready observed on every active DUT "
                "rising edge to distinguish B-channel backpressure."
            ),
        ),
        CoverPointDef(
            "c_accept",
            {"not_accepted": Bin.values(0), "accepted": Bin.values(1)},
            description=(
                "[CK-A-C-CHANNEL] One sample for every rising edge with "
                "io_in_c_valid=1: accepted is valid&&ready."
            ),
        ),
        CoverPointDef(
            "c_operation",
            {
                "release_data": Bin.values("release_data"),
                "invalidate": Bin.values("invalidate"),
            },
            description=(
                "[CK-A-C-CHANNEL] Class of a legal accepted C request derived "
                "from the test-constructed TileLink operation."
            ),
        ),
        CoverPointDef(
            "e_sink",
            {
                "matched": Bin.values("matched"),
                "unmatched_or_duplicate": Bin.values("unmatched_or_duplicate"),
            },
            description=(
                "[CK-A-C-CHANNEL] E-channel sink class checked against the "
                "independently tracked outstanding B grant/grant-data sinks."
            ),
        ),
    ),
    (
        CrossDef(
            "d_valid_x_ready",
            ("d_valid", "d_ready"),
            description=(
                "[CK-A-HIT-RESP] D-channel valid/ready combinations, including "
                "idle and held-response states."
            ),
        ),
        CrossDef(
            "b_valid_x_ready",
            ("b_valid", "b_ready"),
            description=(
                "[CK-A-HIT-RESP] B-channel valid/ready combinations, including "
                "idle and held-response states."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "[FG-L1TL] TileLink A/C acceptance and B/D/E response behavior sampled "
        "at real DUT handshakes and compared transaction records."
    ),
)


MISS_GROUP = CoverGroupDef(
    "slice3.miss",
    (
        CoverPointDef(
            "mshr_slot",
            {
                "slot_0_7": Bin.range(0, 7),
                "slot_8_15": Bin.range(8, 15),
            },
            description=(
                "[CK-M-ALLOC] txnID[3:0] observed on a checked miss TXREQ and "
                "used to distinguish both halves of the MSHR slot space."
            ),
        ),
        CoverPointDef(
            "mshr_occupancy",
            {
                "one": Bin.values(1),
                "partial": Bin.range(2, 15),
                "full_16": Bin.values(16),
            },
            description=(
                "[CK-M-ALLOC] Number of independently tracked in-flight misses "
                "when a request, refill, or capacity-block event is observed."
            ),
        ),
        CoverPointDef(
            "allocation_outcome",
            {
                "completed_once": Bin.values("completed_once"),
                "blocked_full": Bin.values("blocked_full"),
                "accepted_after_slot_release": Bin.values(
                    "accepted_after_slot_release"
                ),
                "no_completion_without_refill": Bin.values(
                    "no_completion_without_refill"
                ),
            },
            description=(
                "[CK-M-ALLOC] Class of a checked MSHR lifecycle event: exact "
                "completion, capacity block, recovery after release, or "
                "negative completion obligation."
            ),
        ),
        CoverPointDef(
            "merge_class",
            {
                "same_line": Bin.values("same_line"),
                "different_line": Bin.values("different_line"),
            },
            description=(
                "[CK-M-ALLOC] Relationship between concurrent miss requests "
                "from the independent request history."
            ),
        ),
        CoverPointDef(
            "refill_dataid",
            {
                "first_0": Bin.values(0),
                "middle_1": Bin.values(1),
                "last_2": Bin.values(2),
                "middle_3": Bin.values(3),
            },
            description=(
                "[CK-M-REFILL, CK-R-RSP-DAT] dataID of a real RXDAT beat "
                "accepted on the active DUT clock."
            ),
        ),
        CoverPointDef(
            "refill_outcome",
            {
                "first_only": Bin.values("first_only"),
                "middle_only": Bin.values("middle_only"),
                "last_complete": Bin.values("last_complete"),
                "unmatched_ignored": Bin.values("unmatched_ignored"),
            },
            description=(
                "[CK-M-REFILL, CK-R-RSP-DAT] Completion state observed after "
                "the valid refill beat sequence and checked for no duplicate "
                "or premature response."
            ),
        ),
        CoverPointDef(
            "eviction_kind",
            {
                "dirty_writeback": Bin.values("dirty_writeback"),
                "clean_no_writeback": Bin.values("clean_no_writeback"),
                "way_reuse": Bin.values("way_reuse"),
            },
            description=(
                "[CK-M-EVICT] Class of a checked replacement event inferred "
                "from the independently modeled victim state and observed "
                "TXDAT/TXREQ behavior."
            ),
        ),
        CoverPointDef(
            "eviction_writebacks",
            {
                "zero": Bin.values(0),
                "exactly_one": Bin.values(1),
            },
            description=(
                "[CK-M-EVICT] Count of complete writeback transactions for one "
                "checked replacement, excluding expected data beats from the "
                "transaction count."
            ),
        ),
        CoverPointDef(
            "eviction_reaccess",
            {
                "victim_misses": Bin.values("victim_misses"),
                "new_way_hits": Bin.values("new_way_hits"),
            },
            description=(
                "[CK-M-EVICT] Post-replacement access outcome compared with "
                "the independent 8-way directory/data model."
            ),
        ),
    ),
    (
        CrossDef(
            "occupancy_x_allocation",
            ("mshr_occupancy", "allocation_outcome"),
            include=(
                ("one", "completed_once"),
                ("one", "no_completion_without_refill"),
                ("partial", "accepted_after_slot_release"),
                ("full_16", "blocked_full"),
            ),
            description=(
                "[CK-M-ALLOC] Required capacity/merge lifecycle combinations "
                "from one outstanding miss through the 16-entry boundary."
            ),
        ),
        CrossDef(
            "dataid_x_refill_outcome",
            ("refill_dataid", "refill_outcome"),
            include=(
                ("first_0", "first_only"),
                ("middle_1", "middle_only"),
                ("middle_3", "middle_only"),
                ("last_2", "last_complete"),
            ),
            description=(
                "[CK-M-REFILL, CK-R-RSP-DAT] Required first/middle/last beat "
                "and premature-completion negative-control combinations."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "[FG-MISS] Miss allocation, refill/release, and replacement behavior "
        "sampled from independently tracked MSHR and cache-line histories."
    ),
)


CHI_TX_GROUP = CoverGroupDef(
    "slice3.chi_tx",
    (
        CoverPointDef(
            "tx_req_ready",
            {"stalled": Bin.values(0), "ready": Bin.values(1)},
            description=(
                "[CK-T-REQ] io_out_tx_req_ready observed on every active DUT "
                "rising edge."
            ),
        ),
        CoverPointDef(
            "tx_req_origin",
            {
                "pipe": Bin.values("pipe"),
                "mshr": Bin.values("mshr"),
            },
            description=(
                "[CK-T-REQ] Origin of a checked TXREQ transaction taken from "
                "the independent request history."
            ),
        ),
        CoverPointDef(
            "tx_req_slot",
            {
                "slot_0_7": Bin.range(0, 7),
                "slot_8_15": Bin.range(8, 15),
            },
            description=(
                "[CK-T-REQ] Low MSHR slot observed in TXREQ txnID after the "
                "transaction is checked for the required high nibble zero."
            ),
        ),
        CoverPointDef(
            "tx_req_queue_state",
            {
                "below_full": Bin.values("below_full"),
                "full_blocked": Bin.values("full_blocked"),
                "drained": Bin.values("drained"),
            },
            description=(
                "[CK-T-REQ] TXREQ capacity state at a verified request, block, "
                "or recovery event."
            ),
        ),
        CoverPointDef(
            "tx_rsp_valid",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description=(
                "[CK-T-DAT-RSP] io_out_tx_rsp_valid observed on every active "
                "DUT rising edge."
            ),
        ),
        CoverPointDef(
            "tx_rsp_ready",
            {"stalled": Bin.values(0), "ready": Bin.values(1)},
            description=(
                "[CK-T-DAT-RSP] io_out_tx_rsp_ready observed on every active "
                "DUT rising edge."
            ),
        ),
        CoverPointDef(
            "tx_dat_valid",
            {"idle": Bin.values(0), "valid": Bin.values(1)},
            description=(
                "[CK-T-DAT-RSP] io_out_tx_dat_valid observed on every active "
                "DUT rising edge."
            ),
        ),
        CoverPointDef(
            "tx_dat_ready",
            {"stalled": Bin.values(0), "ready": Bin.values(1)},
            description=(
                "[CK-T-DAT-RSP] io_out_tx_dat_ready observed on every active "
                "DUT rising edge."
            ),
        ),
        CoverPointDef(
            "tx_dat_beat",
            {
                "beat_0": Bin.values(0),
                "beat_2": Bin.values(2),
            },
            description=(
                "[CK-T-DAT-RSP] Legal dataID of each checked TXDAT handshake. "
                "TXDAT.sv:491 drives dataID as {~beatValids_0, 1'b0}, so the "
                "256-bit interface emits only half-line beats 0 and 2."
            ),
        ),
        CoverPointDef(
            "tx_dat_odd_dataid_diag",
            {
                "beat_1": Bin.values(1),
                "beat_3": Bin.values(3),
            },
            weight=0,
            description=(
                "[CK-T-DAT-RSP] Diagnostic observation for an odd TXDAT dataID. "
                "The inferred 512-bit half-line contract excludes 1 and 3; "
                "these bins preserve any contrary observation without requiring "
                "a compliant DUT to violate the contract."
            ),
        ),
        CoverPointDef(
            "tx_dat_parity",
            {
                "clean": Bin.values("clean"),
                "mismatch": Bin.values("mismatch"),
            },
            weight=0,
            description=(
                "[CK-T-DAT-RSP] Diagnostic class of the per-byte TXDAT parity "
                "assertion; a mismatch is a design failure, not a required hit."
            ),
        ),
    ),
    (
        CrossDef(
            "req_origin_x_ready",
            ("tx_req_origin", "tx_req_ready"),
            description=(
                "[CK-T-REQ] Both request origins observed with TXREQ ready and "
                "backpressured."
            ),
        ),
        CrossDef(
            "tx_rsp_valid_x_ready",
            ("tx_rsp_valid", "tx_rsp_ready"),
            description=(
                "[CK-T-DAT-RSP] TXRSP idle, handshake, and valid&&!ready hold "
                "states."
            ),
        ),
        CrossDef(
            "tx_dat_beat_x_ready",
            ("tx_dat_beat", "tx_dat_ready"),
            include=(
                ("beat_0", "ready"),
                ("beat_0", "stalled"),
                ("beat_2", "ready"),
                ("beat_2", "stalled"),
            ),
            description=(
                "[CK-T-DAT-RSP] Both legal TXDAT half-line beats observed with "
                "ready and backpressure so ready/valid holds are exercised."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "[FG-CHI-TX] CHI request/response/data transmit behavior sampled from "
        "real output handshakes and checked payload snapshots."
    ),
)


CHI_RX_GROUP = CoverGroupDef(
    "slice3.chi_rx",
    (
        CoverPointDef(
            "rxdat_dataid",
            {
                "first_0": Bin.values(0),
                "middle_1": Bin.values(1),
                "last_2": Bin.values(2),
                "middle_3": Bin.values(3),
            },
            description=(
                "[CK-R-RSP-DAT] dataID of every real RXDAT beat sampled on the "
                "active DUT rising edge."
            ),
        ),
        CoverPointDef(
            "rxdat_completion",
            {
                "first_only": Bin.values("first_only"),
                "middle_only": Bin.values("middle_only"),
                "last_complete": Bin.values("last_complete"),
                "unmatched_no_complete": Bin.values("unmatched_no_complete"),
            },
            description=(
                "[CK-R-RSP-DAT] MSHR completion obligation observed after the "
                "checked RXDAT sequence; unmatched requests must remain unset."
            ),
        ),
        CoverPointDef(
            "rxdat_corrupt_source",
            {
                "clean": Bin.values("clean"),
                "resp_err_1_clean": Bin.values("resp_err_1_clean"),
                "resp_err_2": Bin.values("resp_err_2"),
                "resp_err_3": Bin.values("resp_err_3"),
                "poison": Bin.values("poison"),
                "byte_parity_mismatch": Bin.values("byte_parity_mismatch"),
            },
            description=(
                "[CK-R-RSP-DAT] Independent single-factor corruption class "
                "injected on RXDAT and checked after refill."
            ),
        ),
        CoverPointDef(
            "rxrsp_match",
            {
                "matched": Bin.values("matched"),
                "unmatched": Bin.values("unmatched"),
            },
            description=(
                "[CK-R-RSP-DAT] Whether an accepted RXRSP txnID[7:0] matches "
                "an independently tracked active MSHR."
            ),
        ),
        CoverPointDef(
            "snoop_mode",
            {
                "hit_ret_to_src": Bin.values("hit_ret_to_src"),
                "hit_no_ret_to_src": Bin.values("hit_no_ret_to_src"),
                "miss": Bin.values("miss"),
                "concurrent_a": Bin.values("concurrent_a"),
            },
            description=(
                "[CK-R-SNP] Legal snoop stimulus class built from independent "
                "cache-state and request-history setup."
            ),
        ),
        CoverPointDef(
            "snoop_outcome",
            {
                "rsp_only": Bin.values("rsp_only"),
                "rsp_and_data": Bin.values("rsp_and_data"),
                "unrelated_state_preserved": Bin.values(
                    "unrelated_state_preserved"
                ),
            },
            description=(
                "[CK-R-SNP] Independent response class expected for an accepted "
                "legal snoop. Actual TXRSP/TXDAT counts are verified by the "
                "scoreboard; prohibited omissions remain weight-0 diagnostics."
            ),
        ),
        CoverPointDef(
            "snoop_protocol_diag",
            {
                "data_without_rsp": Bin.values("data_without_rsp"),
                "hit_without_rsp_or_data": Bin.values(
                    "hit_without_rsp_or_data"
                ),
            },
            weight=0,
            description=(
                "[CK-R-SNP] Diagnostic observation of a prohibited hit-snoop "
                "outcome. These bins preserve missing-response failures without "
                "turning a DUT violation into a positive coverage goal."
            ),
        ),
        CoverPointDef(
            "credit_slot",
            {
                "slot_0_7": Bin.range(0, 7),
                "slot_8_15": Bin.range(8, 15),
            },
            description=(
                "[CK-R-CRED] pCrd slot index observed on a checked RetryAck / "
                "query / grant lifecycle."
            ),
        ),
        CoverPointDef(
            "credit_phase",
            {
                "query": Bin.values("query"),
                "held": Bin.values("held"),
                "grant_consumed": Bin.values("grant_consumed"),
                "multi_slot": Bin.values("multi_slot"),
            },
            description=(
                "[CK-R-CRED] Checked phase in the independently tracked "
                "credit query/grant lifecycle."
            ),
        ),
    ),
    (
        CrossDef(
            "rxdat_dataid_x_completion",
            ("rxdat_dataid", "rxdat_completion"),
            include=(
                ("first_0", "first_only"),
                ("middle_1", "middle_only"),
                ("middle_3", "middle_only"),
                ("last_2", "last_complete"),
            ),
            description=(
                "[CK-R-RSP-DAT] First/middle/last RXDAT combinations that "
                "distinguish partial sequences from final completion."
            ),
        ),
        CrossDef(
            "snoop_mode_x_outcome",
            ("snoop_mode", "snoop_outcome"),
            include=(
                ("hit_ret_to_src", "rsp_and_data"),
                ("hit_no_ret_to_src", "rsp_only"),
                ("miss", "rsp_only"),
                ("concurrent_a", "unrelated_state_preserved"),
            ),
            description=(
                "[CK-R-SNP] Required hit/miss transfer and concurrent "
                "non-interference combinations."
            ),
        ),
        CrossDef(
            "credit_slot_x_phase",
            ("credit_slot", "credit_phase"),
            description=(
                "[CK-R-CRED] Query, hold, and grant lifecycle in both halves "
                "of the 16-slot credit space."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "[FG-CHI-RX] CHI response/data/snoop and credit behavior sampled from "
        "accepted input beats, independently matched identities, and checked "
        "downstream outcomes."
    ),
)


PREFETCH_HINT_GROUP = CoverGroupDef(
    "slice3.prefetch_hint",
    (
        CoverPointDef(
            "prefetch_arbitration",
            {
                "a_idle_accept": Bin.values("a_idle_accept"),
                "a_valid_blocked": Bin.values("a_valid_blocked"),
                "accepted_after_a": Bin.values("accepted_after_a"),
            },
            description=(
                "[CK-P-REQ] Arbitration outcome observed at the real A and "
                "prefetch ready/valid handshakes."
            ),
        ),
        CoverPointDef(
            "prefetch_l2pft",
            {
                "other_source": Bin.values(0),
                "l2pft_source": Bin.values(1),
            },
            description=(
                "[CK-P-REQ] Normalized pfSource class for an accepted "
                "prefetch: l2pft_source means pfSource is 8 or 9."
            ),
        ),
        CoverPointDef(
            "prefetch_set_low",
            {
                "b00": Bin.values(0),
                "b01": Bin.values(1),
                "b10": Bin.values(2),
                "b11": Bin.values(3),
            },
            description=(
                "[CK-P-REQ] Input set[1:0] on an accepted prefetch whose "
                "remapped tag/set and discarded bits are checked."
            ),
        ),
        CoverPointDef(
            "train_event",
            {
                "hit": Bin.values("hit"),
                "miss": Bin.values("miss"),
            },
            description=(
                "[CK-P-TRAIN] Independent event class supplied to a checked "
                "io_prefetch_train transaction."
            ),
        ),
        CoverPointDef(
            "train_cdp_event",
            {
                "train": Bin.values("train"),
                "cdp": Bin.values("cdp"),
                "idle": Bin.values("idle"),
            },
            description=(
                "[CK-P-TRAIN] Observed train/CDP event class on a checked "
                "window, including an idle window with no event."
            ),
        ),
        CoverPointDef(
            "hint_source",
            {
                "mainpipe": Bin.values("mainpipe"),
                "s1_queue": Bin.values("s1_queue"),
                "sinkc": Bin.values("sinkc"),
            },
            description=(
                "[CK-P-HINT] Source class of a hint transaction derived from "
                "the independently tracked producer event."
            ),
        ),
        CoverPointDef(
            "hint_source_id_class",
            {
                "dcache_0_23": Bin.range(0x00, 0x23),
                "boundary_24": Bin.values(0x24),
                "non_dcache_25_3f": Bin.range(0x25, 0x3F),
                "high_40_c0": Bin.values(0x40, 0xC0),
            },
            description=(
                "[CK-P-HINT] sourceId classes observed at an io_l1Hint "
                "handshake and checked against the inferred isDcache rule."
            ),
        ),
        CoverPointDef(
            "hint_has_data",
            {"no_data": Bin.values(0), "has_data": Bin.values(1)},
            description=(
                "[CK-P-HINT] Checked hasData classification of an observed "
                "L1 hint."
            ),
        ),
        CoverPointDef(
            "hint_sinkc_has_data_diag",
            {"sinkc_has_data": Bin.values("sinkc_has_data")},
            weight=0,
            description=(
                "[CK-P-HINT] Diagnostic cross-event observation. A pure SinkC "
                "hint drives source only in CustomL1Hint_1.sv:104-115, so its "
                "hasData remains zero unless an independent MSHR data hint is "
                "simultaneous. This diagnostic preserves that contrary result "
                "without making it a required positive bin."
            ),
        ),
        CoverPointDef(
            "hint_ready",
            {"stalled": Bin.values(0), "ready": Bin.values(1)},
            description=(
                "[CK-P-HINT] io_l1Hint_ready observed on every active DUT "
                "rising edge while a checked hint is pending."
            ),
        ),
        CoverPointDef(
            "hint_pressure",
            {
                "normal": Bin.values("normal"),
                "full_or_near_full": Bin.values("full_or_near_full"),
                "drained": Bin.values("drained"),
            },
            description=(
                "[CK-P-HINT] Queue-pressure state established from the "
                "independent hint producer and consumer history."
            ),
        ),
    ),
    (
        CrossDef(
            "arbitration_x_l2pft",
            ("prefetch_arbitration", "prefetch_l2pft"),
            description=(
                "[CK-P-REQ] A-priority and both source classes exercised "
                "together at accepted prefetch boundary conditions."
            ),
        ),
        CrossDef(
            "hint_source_x_data",
            ("hint_source", "hint_has_data"),
            include=(
                ("mainpipe", "no_data"),
                ("mainpipe", "has_data"),
                ("s1_queue", "has_data"),
                ("sinkc", "no_data"),
            ),
            description=(
                "[CK-P-HINT] Required hint producer/hasData combinations from "
                "the verified no-data Grant, response-with-data, queued-data, "
                "and SinkC source-only paths."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "[FG-PREFETCH-HINT] Prefetch arbitration/training and L1 hint behavior "
        "sampled from real request/response handshakes and checked queue state."
    ),
)


ERROR_PERF_GROUP = CoverGroupDef(
    "slice3.error_perf",
    (
        CoverPointDef(
            "l2miss_level",
            {
                "inactive": Bin.values("inactive"),
                "active": Bin.values("active"),
                "cleared": Bin.values("cleared"),
            },
            description=(
                "[CK-E-ERROR] io_l2Miss level observed before, during, and "
                "after the independently tracked qualifying miss set."
            ),
        ),
        CoverPointDef(
            "l2miss_source",
            {
                "target_2": Bin.values("target_2"),
                "target_3": Bin.values("target_3"),
                "other": Bin.values("other"),
            },
            description=(
                "[CK-E-ERROR] reqSource class of an observed miss compared "
                "with the io_l2Miss source filter."
            ),
        ),
        CoverPointDef(
            "l2miss_cardinality",
            {
                "idle": Bin.values("idle"),
                "single": Bin.values("single"),
                "multiple": Bin.values("multiple"),
            },
            description=(
                "[CK-E-ERROR] Number class of qualifying outstanding misses "
                "when io_l2Miss is checked as an OR level."
            ),
        ),
        CoverPointDef(
            "refill_notify",
            {
                "idle": Bin.values("idle"),
                "observed_once": Bin.values("observed_once"),
            },
            description=(
                "[CK-E-ERROR] io_dataRefill_valid observed in an idle window "
                "or within the bounded completion window for one refill."
            ),
        ),
        CoverPointDef(
            "error_diag",
            {
                "quiet": Bin.values("quiet"),
                "asserted": Bin.values("asserted"),
            },
            weight=0,
            description=(
                "[CK-E-ERROR] Diagnostic io_error_valid observation for the "
                "open error-trigger contract; not a positive target."
            ),
        ),
        CoverPointDef(
            "perf_diag",
            {
                "unchanged": Bin.values("unchanged"),
                "changed": Bin.values("changed"),
            },
            weight=0,
            description=(
                "[CK-E-PERF] Diagnostic observation of io_perf_* activity; "
                "FC-E-PERF remains open and has no positive goal."
            ),
        ),
    ),
    (
        CrossDef(
            "l2miss_source_x_level",
            ("l2miss_source", "l2miss_level"),
            include=(
                ("target_2", "active"),
                ("target_2", "cleared"),
                ("target_3", "active"),
                ("other", "inactive"),
            ),
            description=(
                "[CK-E-ERROR] Required qualifying-source, nonqualifying-source, "
                "and post-completion io_l2Miss level combinations."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "[FG-ERROR-PERF] Error/miss/refill observation with open performance "
        "and unconfirmed error semantics isolated as weight-zero diagnostics."
    ),
)


MBIST_RESET_GROUP = CoverGroupDef(
    "slice3.mbist_reset",
    (
        CoverPointDef(
            "mbist_pipeline",
            {
                "pipe0": Bin.values("pipe0"),
                "pipe1": Bin.values("pipe1"),
                "both": Bin.values("both"),
                "none": Bin.values("none"),
            },
            description=(
                "[CK-S-MBIST] Pipeline activation class observed from checked "
                "target-array and non-target MBIST requests."
            ),
        ),
        CoverPointDef(
            "mbist_array",
            {
                "p0_first_47": Bin.values("p0_first_47"),
                "p0_other": Bin.values("p0_other"),
                "p0_last_50": Bin.values("p0_last_50"),
                "p1_first_51": Bin.values("p1_first_51"),
                "p1_other": Bin.values("p1_other"),
                "p1_last_58": Bin.values("p1_last_58"),
                "non_target": Bin.values("non_target"),
            },
            description=(
                "[CK-S-MBIST] Target-array class observed on a legal MBIST "
                "request, including both pipeline boundaries and non-target."
            ),
        ),
        CoverPointDef(
            "mbist_operation",
            {
                "write": Bin.values("write"),
                "read": Bin.values("read"),
                "idle": Bin.values("idle"),
            },
            description=(
                "[CK-S-MBIST] MBIST operation class at a checked ack/outdata "
                "or idle observation."
            ),
        ),
        CoverPointDef(
            "mbist_ack",
            {
                "not_asserted": Bin.values(0),
                "asserted": Bin.values(1),
            },
            description=(
                "[CK-S-MBIST] mbist_ack observed after checked target and "
                "non-target MBIST requests."
            ),
        ),
        CoverPointDef(
            "reset_window",
            {
                "during_reset": Bin.values("during_reset"),
                "after_reset": Bin.values("after_reset"),
                "first_transaction": Bin.values("first_transaction"),
            },
            description=(
                "[CK-S-RESET] Checked reset/observation window from real DUT "
                "snapshots."
            ),
        ),
        CoverPointDef(
            "reset_scope",
            {
                "cleared_control": Bin.values("cleared_control"),
                "preserved_unreset": Bin.values("preserved_unreset"),
            },
            description=(
                "[CK-S-RESET] Observable reset-scope class: resettable control "
                "cleared, or an unreset output preserved across reset."
            ),
        ),
        CoverPointDef(
            "reset_activity",
            {
                "quiet": Bin.values("quiet"),
                "spurious": Bin.values("spurious"),
            },
            weight=0,
            description=(
                "[CK-S-RESET] Diagnostic observation of idle reset windows; "
                "spurious activity is a failure rather than a required hit."
            ),
        ),
    ),
    (
        CrossDef(
            "pipeline_x_operation",
            ("mbist_pipeline", "mbist_operation"),
            include=(
                ("pipe0", "write"),
                ("pipe0", "read"),
                ("pipe1", "write"),
                ("pipe1", "read"),
                ("both", "write"),
                ("both", "read"),
            ),
            description=(
                "[CK-S-MBIST] Required write/read coverage for pipeline0, "
                "pipeline1, and the mbist_all broadcast."
            ),
        ),
    ),
    goal=100.0,
    description=(
        "[FG-MBIST-RESET] MBIST forwarding/readback and reset-scope behavior "
        "sampled from real DUT requests, acknowledgements, and reset snapshots."
    ),
)


COVERAGE_DEFINITIONS: dict[str, CoverGroupDef] = {
    "l1tl": L1TL_GROUP,
    "miss": MISS_GROUP,
    "chi_tx": CHI_TX_GROUP,
    "chi_rx": CHI_RX_GROUP,
    "prefetch_hint": PREFETCH_HINT_GROUP,
    "error_perf": ERROR_PERF_GROUP,
    "mbist_reset": MBIST_RESET_GROUP,
}


CHECKPOINT_TRACEABILITY: dict[str, tuple[str, ...]] = {
    "CK-A-ACCEPT": ("slice3.l1tl/a_accept", "slice3.l1tl/a_slice_bits"),
    "CK-A-HIT-RESP": (
        "slice3.l1tl/a_outcome",
        "slice3.l1tl/d_valid_x_ready",
        "slice3.l1tl/b_valid_x_ready",
    ),
    "CK-A-C-CHANNEL": (
        "slice3.l1tl/c_accept",
        "slice3.l1tl/c_operation",
        "slice3.l1tl/e_sink",
    ),
    "CK-M-ALLOC": (
        "slice3.miss/mshr_slot",
        "slice3.miss/mshr_occupancy",
        "slice3.miss/allocation_outcome",
        "slice3.miss/merge_class",
        "slice3.miss/occupancy_x_allocation",
    ),
    "CK-M-REFILL": (
        "slice3.miss/refill_dataid",
        "slice3.miss/refill_outcome",
        "slice3.miss/dataid_x_refill_outcome",
    ),
    "CK-M-EVICT": (
        "slice3.miss/eviction_kind",
        "slice3.miss/eviction_writebacks",
        "slice3.miss/eviction_reaccess",
    ),
    "CK-T-REQ": (
        "slice3.chi_tx/tx_req_ready",
        "slice3.chi_tx/tx_req_origin",
        "slice3.chi_tx/tx_req_slot",
        "slice3.chi_tx/tx_req_queue_state",
        "slice3.chi_tx/req_origin_x_ready",
    ),
    "CK-T-DAT-RSP": (
        "slice3.chi_tx/tx_rsp_valid",
        "slice3.chi_tx/tx_rsp_ready",
        "slice3.chi_tx/tx_dat_valid",
        "slice3.chi_tx/tx_dat_ready",
        "slice3.chi_tx/tx_dat_beat",
        "slice3.chi_tx/tx_dat_parity",
        "slice3.chi_tx/tx_rsp_valid_x_ready",
        "slice3.chi_tx/tx_dat_beat_x_ready",
    ),
    "CK-R-RSP-DAT": (
        "slice3.chi_rx/rxdat_dataid",
        "slice3.chi_rx/rxdat_completion",
        "slice3.chi_rx/rxdat_corrupt_source",
        "slice3.chi_rx/rxrsp_match",
        "slice3.chi_rx/rxdat_dataid_x_completion",
    ),
    "CK-R-SNP": (
        "slice3.chi_rx/snoop_mode",
        "slice3.chi_rx/snoop_outcome",
        "slice3.chi_rx/snoop_mode_x_outcome",
    ),
    "CK-R-CRED": (
        "slice3.chi_rx/credit_slot",
        "slice3.chi_rx/credit_phase",
        "slice3.chi_rx/credit_slot_x_phase",
    ),
    "CK-P-REQ": (
        "slice3.prefetch_hint/prefetch_arbitration",
        "slice3.prefetch_hint/prefetch_l2pft",
        "slice3.prefetch_hint/prefetch_set_low",
        "slice3.prefetch_hint/arbitration_x_l2pft",
    ),
    "CK-P-TRAIN": (
        "slice3.prefetch_hint/train_event",
        "slice3.prefetch_hint/train_cdp_event",
    ),
    "CK-P-HINT": (
        "slice3.prefetch_hint/hint_source",
        "slice3.prefetch_hint/hint_source_id_class",
        "slice3.prefetch_hint/hint_has_data",
        "slice3.prefetch_hint/hint_ready",
        "slice3.prefetch_hint/hint_pressure",
        "slice3.prefetch_hint/hint_source_x_data",
    ),
    "CK-E-ERROR": (
        "slice3.error_perf/l2miss_level",
        "slice3.error_perf/l2miss_source",
        "slice3.error_perf/l2miss_cardinality",
        "slice3.error_perf/refill_notify",
        "slice3.error_perf/error_diag",
        "slice3.error_perf/l2miss_source_x_level",
    ),
    "CK-E-PERF": ("slice3.error_perf/perf_diag",),
    "CK-S-MBIST": (
        "slice3.mbist_reset/mbist_pipeline",
        "slice3.mbist_reset/mbist_array",
        "slice3.mbist_reset/mbist_operation",
        "slice3.mbist_reset/mbist_ack",
        "slice3.mbist_reset/pipeline_x_operation",
    ),
    "CK-S-RESET": (
        "slice3.mbist_reset/reset_window",
        "slice3.mbist_reset/reset_scope",
        "slice3.mbist_reset/reset_activity",
    ),
}


_UNOBSERVED = "__unobserved__"

_SAMPLING_DEFAULTS: dict[str, dict[str, Any]] = {
    "l1tl": {
        "a_accept": -1,
        "a_slice_bits": -1,
        "a_outcome": _UNOBSERVED,
        "d_valid": -1,
        "d_ready": -1,
        "b_valid": -1,
        "b_ready": -1,
        "c_accept": -1,
        "c_operation": _UNOBSERVED,
        "e_sink": _UNOBSERVED,
    },
    "miss": {
        "mshr_slot": -1,
        "mshr_occupancy": -1,
        "allocation_outcome": _UNOBSERVED,
        "merge_class": _UNOBSERVED,
        "refill_dataid": -1,
        "refill_outcome": _UNOBSERVED,
        "eviction_kind": _UNOBSERVED,
        "eviction_writebacks": -1,
        "eviction_reaccess": _UNOBSERVED,
    },
    "chi_tx": {
        "tx_req_ready": -1,
        "tx_req_origin": _UNOBSERVED,
        "tx_req_slot": -1,
        "tx_req_queue_state": _UNOBSERVED,
        "tx_rsp_valid": -1,
        "tx_rsp_ready": -1,
        "tx_dat_valid": -1,
        "tx_dat_ready": -1,
        "tx_dat_beat": -1,
        "tx_dat_odd_dataid_diag": -1,
        "tx_dat_parity": _UNOBSERVED,
    },
    "chi_rx": {
        "rxdat_dataid": -1,
        "rxdat_completion": _UNOBSERVED,
        "rxdat_corrupt_source": _UNOBSERVED,
        "rxrsp_match": _UNOBSERVED,
        "snoop_mode": _UNOBSERVED,
        "snoop_outcome": _UNOBSERVED,
        "snoop_protocol_diag": _UNOBSERVED,
        "credit_slot": -1,
        "credit_phase": _UNOBSERVED,
    },
    "prefetch_hint": {
        "prefetch_arbitration": _UNOBSERVED,
        "prefetch_l2pft": -1,
        "prefetch_set_low": -1,
        "train_event": _UNOBSERVED,
        "train_cdp_event": _UNOBSERVED,
        "hint_source": _UNOBSERVED,
        "hint_source_id_class": -1,
        "hint_has_data": -1,
        "hint_sinkc_has_data_diag": _UNOBSERVED,
        "hint_ready": -1,
        "hint_pressure": _UNOBSERVED,
    },
    "error_perf": {
        "l2miss_level": _UNOBSERVED,
        "l2miss_source": _UNOBSERVED,
        "l2miss_cardinality": _UNOBSERVED,
        "refill_notify": _UNOBSERVED,
        "error_diag": _UNOBSERVED,
        "perf_diag": _UNOBSERVED,
    },
    "mbist_reset": {
        "mbist_pipeline": _UNOBSERVED,
        "mbist_array": _UNOBSERVED,
        "mbist_operation": _UNOBSERVED,
        "mbist_ack": -1,
        "reset_window": _UNOBSERVED,
        "reset_scope": _UNOBSERVED,
        "reset_activity": _UNOBSERVED,
    },
}


class Slice3Coverage:
    """Per-DUT-run set of covergroup instances.

    The environment owns one instance for a full run and registers
    ``all_groups`` with the active Execution where supported.  Monitors call
    the matching ``sample_*`` method only after taking a real DUT snapshot.
    The methods merge a complete mapping so a partial semantic observation does
    not erase fields sampled by another path; unobserved fields deliberately
    use values outside every declared bin and therefore create no hit.
    """

    def __init__(
        self,
        instance_prefix: str = "slice3",
        *,
        run_id: str | None = None,
        run_metadata: Mapping[str, Any] | None = None,
        capture: bool = True,
    ) -> None:
        self.l1tl = L1TL_GROUP.instantiate(
            f"{instance_prefix}.l1tl",
            run_id=run_id,
            run_metadata=run_metadata,
            contract="slice3-coverage-contract/v1",
            capture=capture,
        )
        self.miss = MISS_GROUP.instantiate(
            f"{instance_prefix}.miss",
            run_id=run_id,
            run_metadata=run_metadata,
            contract="slice3-coverage-contract/v1",
            capture=capture,
        )
        self.chi_tx = CHI_TX_GROUP.instantiate(
            f"{instance_prefix}.chi_tx",
            run_id=run_id,
            run_metadata=run_metadata,
            contract="slice3-coverage-contract/v1",
            capture=capture,
        )
        self.chi_rx = CHI_RX_GROUP.instantiate(
            f"{instance_prefix}.chi_rx",
            run_id=run_id,
            run_metadata=run_metadata,
            contract="slice3-coverage-contract/v1",
            capture=capture,
        )
        self.prefetch_hint = PREFETCH_HINT_GROUP.instantiate(
            f"{instance_prefix}.prefetch_hint",
            run_id=run_id,
            run_metadata=run_metadata,
            contract="slice3-coverage-contract/v1",
            capture=capture,
        )
        self.error_perf = ERROR_PERF_GROUP.instantiate(
            f"{instance_prefix}.error_perf",
            run_id=run_id,
            run_metadata=run_metadata,
            contract="slice3-coverage-contract/v1",
            capture=capture,
        )
        self.mbist_reset = MBIST_RESET_GROUP.instantiate(
            f"{instance_prefix}.mbist_reset",
            run_id=run_id,
            run_metadata=run_metadata,
            contract="slice3-coverage-contract/v1",
            capture=capture,
        )
        self.instances = {
            "l1tl": self.l1tl,
            "miss": self.miss,
            "chi_tx": self.chi_tx,
            "chi_rx": self.chi_rx,
            "prefetch_hint": self.prefetch_hint,
            "error_perf": self.error_perf,
            "mbist_reset": self.mbist_reset,
        }

    @property
    def all_groups(self) -> tuple[Any, ...]:
        """Return all instances for registration with one real Execution."""
        return tuple(self.instances.values())

    @staticmethod
    def _sample(group: Any, defaults: Mapping[str, Any], sample: Mapping[str, Any]) -> Any:
        unknown = sorted(set(sample) - set(defaults))
        if unknown:
            raise KeyError(f"unknown coverage sample fields: {unknown}")
        complete = dict(defaults)
        complete.update(sample)
        return group.sample(complete, details=False)

    def sample_l1tl(self, sample: Mapping[str, Any]) -> Any:
        return self._sample(self.l1tl, _SAMPLING_DEFAULTS["l1tl"], sample)

    def sample_miss(self, sample: Mapping[str, Any]) -> Any:
        return self._sample(self.miss, _SAMPLING_DEFAULTS["miss"], sample)

    def sample_chi_tx(self, sample: Mapping[str, Any]) -> Any:
        normalized = dict(sample)
        beat = normalized.get("tx_dat_beat")
        if beat in (1, 3):
            normalized["tx_dat_odd_dataid_diag"] = beat
            normalized["tx_dat_beat"] = -1
        return self._sample(
            self.chi_tx,
            _SAMPLING_DEFAULTS["chi_tx"],
            normalized,
        )

    def sample_chi_rx(self, sample: Mapping[str, Any]) -> Any:
        return self._sample(self.chi_rx, _SAMPLING_DEFAULTS["chi_rx"], sample)

    def sample_prefetch_hint(self, sample: Mapping[str, Any]) -> Any:
        normalized = dict(sample)
        if (
            normalized.get("hint_source") == "sinkc"
            and normalized.get("hint_has_data") == 1
        ):
            normalized["hint_sinkc_has_data_diag"] = "sinkc_has_data"
        return self._sample(
            self.prefetch_hint,
            _SAMPLING_DEFAULTS["prefetch_hint"],
            normalized,
        )

    def sample_error_perf(self, sample: Mapping[str, Any]) -> Any:
        return self._sample(
            self.error_perf,
            _SAMPLING_DEFAULTS["error_perf"],
            sample,
        )

    def sample_mbist_reset(self, sample: Mapping[str, Any]) -> Any:
        return self._sample(
            self.mbist_reset,
            _SAMPLING_DEFAULTS["mbist_reset"],
            sample,
        )

    def reports(self) -> dict[str, dict[str, Any]]:
        return {
            key: instance.report()
            for key, instance in self.instances.items()
        }


def instantiate_coverage(
    instance_prefix: str = "slice3",
    *,
    run_id: str | None = None,
    run_metadata: Mapping[str, Any] | None = None,
    capture: bool = True,
) -> Slice3Coverage:
    """Create one isolated coverage set for a native-DUT execution."""
    return Slice3Coverage(
        instance_prefix,
        run_id=run_id,
        run_metadata=run_metadata,
        capture=capture,
    )


__all__ = [
    "CHECKPOINT_TRACEABILITY",
    "COVERAGE_DEFINITIONS",
    "L1TL_GROUP",
    "MISS_GROUP",
    "CHI_TX_GROUP",
    "CHI_RX_GROUP",
    "PREFETCH_HINT_GROUP",
    "ERROR_PERF_GROUP",
    "MBIST_RESET_GROUP",
    "Slice3Coverage",
    "instantiate_coverage",
]
