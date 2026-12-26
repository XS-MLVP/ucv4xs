"""Functional coverage model for the ProbeQueue DUT.

This module defines Toffee coverage groups for every declared ProbeQueue behavior
family.  The definitions are traceable to the design specification
(`ut_project/docs/spec/design/ProbeQueue.md`) and the verification specification
(`ut_project/docs/spec/verification/ProbeQueue.md`):

* G-PROBE-ACCEPT  -> `probe_queue.accept_alloc` (CP-ACCEPT-ALLOC)
                  -> `probe_queue.probe_vaddr`  (CP-VADDR)
* G-PROBE-REQ     -> `probe_queue.probe_fields`  (CP-FIELDS)
* G-LRSC-BLOCK    -> `probe_queue.lrsc_block`    (CP-LRSC)
                  -> `probe_queue.resvset_block` (CP-RESVSET)
* G-ENTRY-LIFE    -> `probe_queue.entry_life`    (CP-RESP-REPLAY)
* G-EVICT         -> `probe_queue.evict`         (CP-EVICT)
* G-ARB           -> `probe_queue.arb_hold`      (CP-ARB-HOLD)
* G-PERF          -> `probe_queue.perf`          (CP-PERF)
* G-RESET         -> `probe_queue.reset`         (CP-RESET)
* G-LEGAL-DOMAIN  -> `probe_queue.legal_domain`  (CP-LEGAL)

Observation boundary
--------------------
All formal groups are sampled from immutable monitor snapshots in the single
comparison/consumption path (transaction-level sampling).  A snapshot is a
mapping from coverage-point name to a small integer classification computed
from public DUT ports and the independent reference model; no internal DUT
register is read to build a snapshot.

The bins describe *legal* stimulus only.  Unconfirmed or out-of-domain behavior
(OPEN-001..005, OP-01..20) is documented in the corresponding point
descriptions but never encoded as a bin that would require illegal stimulus or
an unproven expected value.

An auxiliary self-check group (`probe_queue.selftest.consistency`) is defined
with `capture=False` so spec/coverage traceability can be sampled and asserted
locally without contributing to formal functional coverage.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef


# ---------------------------------------------------------------------------
# Traceability metadata
# ---------------------------------------------------------------------------

BEHAVIOR_GROUPS = {
    "G-PROBE-ACCEPT": ("PQ-REQ-001", "PQ-REQ-002"),
    "G-PROBE-REQ": ("PQ-REQ-003",),
    "G-LRSC-BLOCK": ("PQ-REQ-004", "PQ-REQ-005"),
    "G-ENTRY-LIFE": ("PQ-REQ-006",),
    "G-EVICT": ("PQ-REQ-007",),
    "G-ARB": ("PQ-REQ-008",),
    "G-PERF": ("PQ-REQ-009",),
    "G-RESET": ("PQ-REQ-010",),
    "G-LEGAL-DOMAIN": ("PQ-REQ-011",),
}

CHECKPOINT_TO_GROUP = {
    "CP-ACCEPT-ALLOC": ("probe_queue.accept_alloc", "G-PROBE-ACCEPT", "PQ-REQ-001"),
    "CP-VADDR": ("probe_queue.probe_vaddr", "G-PROBE-ACCEPT", "PQ-REQ-002"),
    "CP-FIELDS": ("probe_queue.probe_fields", "G-PROBE-REQ", "PQ-REQ-003"),
    "CP-LRSC": ("probe_queue.lrsc_block", "G-LRSC-BLOCK", "PQ-REQ-004"),
    "CP-RESVSET": ("probe_queue.resvset_block", "G-LRSC-BLOCK", "PQ-REQ-005"),
    "CP-RESP-REPLAY": ("probe_queue.entry_life", "G-ENTRY-LIFE", "PQ-REQ-006"),
    "CP-EVICT": ("probe_queue.evict", "G-EVICT", "PQ-REQ-007"),
    "CP-ARB-HOLD": ("probe_queue.arb_hold", "G-ARB", "PQ-REQ-008"),
    "CP-PERF": ("probe_queue.perf", "G-PERF", "PQ-REQ-009"),
    "CP-RESET": ("probe_queue.reset", "G-RESET", "PQ-REQ-010"),
    "CP-LEGAL": ("probe_queue.legal_domain", "G-LEGAL-DOMAIN", "PQ-REQ-011"),
}

# Coverage plan: legal stimulus, sampling phase, valid condition and comparison
# location for each checkpoint.  These are plans tied to the design/verification
# specification; actual comparison and completion are implemented by the later
# model/checker/env/test stages.  Every formal group uses the default goal 100%
# (design spec "覆盖目标与口径"); no bin is ignored or down-weighted.
COVERAGE_PLAN = {
    "CP-ACCEPT-ALLOC": {
        "requirement": "PQ-REQ-001",
        "behavior_group": "G-PROBE-ACCEPT",
        "group": "probe_queue.accept_alloc",
        "legal_stimulus": "legal ProbeBlock B-channel valid&&ready accepts filling slots 0..7, full-8 stall, response release and realloc",
        "sampling_phase": "rising-edge pre-value of io_mem_probe_ready/valid and independent 8-slot occupancy model",
        "valid_condition": "only accepted (valid&&ready) requests contribute slot ids; occupancy updated from public accept/response history",
        "comparison_location": "model.py/checker.py independent 8-slot free table and lowest-index allocator",
        "observation": "io_mem_probe_ready, accept edge, io_pipe_req_bits_id[2:0]",
        "goal": 100,
        "open_items": "OPEN-001/002 (inferred requirement)",
    },
    "CP-VADDR": {
        "requirement": "PQ-REQ-002",
        "behavior_group": "G-PROBE-ACCEPT",
        "group": "probe_queue.probe_vaddr",
        "legal_stimulus": "legal ProbeBlock with data[2:1] 0..3, address[11:0] boundaries and address[47:12] zero/nonzero",
        "sampling_phase": "real io_pipe_req_valid&&io_pipe_req_ready rising edge for the accepted entry",
        "valid_condition": "only real handshake payload; never sample bits while valid=0",
        "comparison_location": "model.py independent vaddr concatenation and zero-extension formula",
        "observation": "io_pipe_req_bits_addr/vaddr/id/probe_param/probe_need_data",
        "goal": 100,
        "open_items": "OPEN-005/OP-03 alias-bit and high-36-bit constant",
    },
    "CP-FIELDS": {
        "requirement": "PQ-REQ-003",
        "behavior_group": "G-PROBE-REQ",
        "group": "probe_queue.probe_fields",
        "legal_stimulus": "legal probes covering param 0/1/2 x need_data 0/1 and all 8 entry ids",
        "sampling_phase": "real io_pipe_req_valid&&io_pipe_req_ready rising edge",
        "valid_condition": "full field snapshot compared before coverage sampling; valid=0 payload excluded",
        "comparison_location": "model.py/checker.py probe field passthrough and fixed-zero constants",
        "observation": "all io_pipe_req_bits_* fields",
        "goal": 100,
        "open_items": "OPEN-005/OP-06 param encoding and fixed fields",
    },
    "CP-LRSC": {
        "requirement": "PQ-REQ-004",
        "behavior_group": "G-LRSC-BLOCK",
        "group": "probe_queue.lrsc_block",
        "legal_stimulus": "legal probe/evict with io_lrsc_locked_block valid driving same-block (same/diff low 6 bits) and adjacent/other block",
        "sampling_phase": "each rising edge pre-value of io_pipe_req_valid/bits and locked block inputs",
        "valid_condition": "blocking/recovery events classified from public valid handshake and input history",
        "comparison_location": "model.py independent [47:6] block compare and registered-delay model",
        "observation": "io_pipe_req_valid/bits stability, io_lrsc_locked_block_valid/bits",
        "goal": 100,
        "open_items": "OPEN-005/OP-09/OP-20 effective cycle and evict output-level block",
    },
    "CP-RESVSET": {
        "requirement": "PQ-REQ-005",
        "behavior_group": "G-LRSC-BLOCK",
        "group": "probe_queue.resvset_block",
        "legal_stimulus": "single-cycle and sustained io_update_resv_set with pending and empty selected buffer and ready backpressure",
        "sampling_phase": "rising edges after io_update_resv_set sampling and during block/recovery",
        "valid_condition": "valid=0 payload never sampled; blocked/recovered classified from public handshake history",
        "comparison_location": "model.py/checker.py selected-buffer and next-cycle resvsetProbeBlock model",
        "observation": "io_pipe_req_valid/bits and io_pipe_req_ready",
        "goal": 100,
        "open_items": "OPEN-005/OP-17 resvsetProbeBlock no-reset boundary",
    },
    "CP-RESP-REPLAY": {
        "requirement": "PQ-REQ-006",
        "behavior_group": "G-ENTRY-LIFE",
        "group": "probe_queue.entry_life",
        "legal_stimulus": "waiting probe receives matching id replay=0/1, mismatched id, valid=0, non-waiting response; retry_ready controlled by evict occupancy",
        "sampling_phase": "response sampling rising edge and following real io_pipe_req handshake",
        "valid_condition": "only public response inputs and public request/ready results; no internal state/replaying read",
        "comparison_location": "model.py independent entry state/replaying/retry_ready model",
        "observation": "io_pipe_resp_valid/bits_id/bits_replay, io_mem_probe_ready, io_pipe_req handshake",
        "goal": 100,
        "open_items": "OPEN-003 response responsibility and retry contract",
    },
    "CP-EVICT": {
        "requirement": "PQ-REQ-007",
        "behavior_group": "G-EVICT",
        "group": "probe_queue.evict",
        "legal_stimulus": "legal tag/data EccEvictReq with probe 0/1, way_en/clean_only, probe_id 0..7, low-6-bit nonzero, done bits tag/data and priority competition",
        "sampling_phase": "evict accept edge, real io_pipe_req handshake, and completion/priority observation edges",
        "valid_condition": "only valid&&ready accepts and real handshakes; done_resp inferred via public replay/retry results",
        "comparison_location": "model.py/checker.py evict field constants, block alignment and merge priority model",
        "observation": "io_tag/data_evict_ready/valid, io_pipe_req local_evict fields, io_evict_done, public replay effect",
        "goal": 100,
        "open_items": "OPEN-005/OP-05/06/07/19 evict field and priority contracts",
    },
    "CP-ARB-HOLD": {
        "requirement": "PQ-REQ-008",
        "behavior_group": "G-ARB",
        "group": "probe_queue.arb_hold",
        "legal_stimulus": "concurrent probe/evict requests with io_pipe_req_ready backpressure, LRSC/update_resv_set block, same-cycle switch, post-reset start",
        "sampling_phase": "every real io_pipe_req handshake edge plus backpressure/block hold edges",
        "valid_condition": "handshake sequence and payload stability from public ports; lastGrant start calibrated from first observed grant",
        "comparison_location": "model.py/checker.py independent 10-way RR + selected-buffer model",
        "observation": "io_pipe_req_valid/bits/id sequence, io_pipe_req_ready, block inputs",
        "goal": 100,
        "open_items": "OPEN-005/OP-16 fairness and post-reset lastGrant",
    },
    "CP-PERF": {
        "requirement": "PQ-REQ-009",
        "behavior_group": "G-PERF",
        "group": "probe_queue.perf",
        "legal_stimulus": "occupy/release 0..8 probe entries through public history, fire/suppress io_pipe_req, include evict occupancy",
        "sampling_phase": "rising-edge pre-value of io_perf_0..4_value aligned to public history by 2/3-cycle latency",
        "valid_condition": "independent probe-only occupancy and fire model; no internal perfValidCount read",
        "comparison_location": "model.py/checker.py probe-only threshold and latency model",
        "observation": "io_perf_0..4_value[5:0]",
        "goal": 100,
        "open_items": "OPEN-004/OP-11/OP-12 statistics range and latency",
    },
    "CP-RESET": {
        "requirement": "PQ-REQ-010",
        "behavior_group": "G-RESET",
        "group": "probe_queue.reset",
        "legal_stimulus": "asynchronous reset with no inflight, with inflight entries and with selected request; new legal requests after release",
        "sampling_phase": "reset edge and release/post-release rising-edge pre-values",
        "valid_condition": "never sample io_pipe_req_bits_* while valid=0 (OP-18); no assumption on unreset registers",
        "comparison_location": "model.py/checker.py candidate clear/ready recovery checker",
        "observation": "io_mem_probe_ready, tag/data_evict_ready, io_pipe_req_valid",
        "goal": 100,
        "open_items": "OPEN-003/005 in-flight cancel and unreset register boundaries",
    },
    "CP-LEGAL": {
        "requirement": "PQ-REQ-011",
        "behavior_group": "G-LEGAL-DOMAIN",
        "group": "probe_queue.legal_domain",
        "legal_stimulus": "only legal ProbeBlock without duplicate same-block inflight probe; legal tag/data evict requests",
        "sampling_phase": "every accepted request edge and periodic input legality monitor",
        "valid_condition": "illegal probe never offered; static assert/port gap recorded in design review",
        "comparison_location": "static review docs/reviews/ProbeQueue-static-review.md and model.py legal-domain assertion",
        "observation": "B/evict accept legality, no source/opcode reject port",
        "goal": 100,
        "open_items": "OPEN-001/OP-01/OP-15 assertion clipping and illegal-input responsibility",
    },
}


# ---------------------------------------------------------------------------
# Small helpers for Bin construction and sampling
# ---------------------------------------------------------------------------

def _values(*values: Any):
    """Create a Toffee Bin matching any of the supplied discrete values."""
    try:
        return Bin.values(*values)
    except TypeError:
        return Bin.values(list(values))


def _bins(mapping: Mapping[str, Any]):
    return {name: _values(value) for name, value in mapping.items()}


def _sample(group, fields: Mapping[str, Any]):
    """Sample one instantiated group from a mapping of point name -> value."""
    sampler = getattr(group, "sample", None)
    if sampler is None:
        raise AttributeError(f"coverage group {group!r} has no sample() method")
    try:
        return sampler(dict(fields))
    except TypeError:
        return sampler(**dict(fields))


def _instantiate(definition, name: str, *, capture: bool = True):
    if capture:
        return definition.instantiate(name)
    try:
        return definition.instantiate(name, capture=False)
    except TypeError:
        group = definition.instantiate(name)
        try:
            group.capture = False
        except Exception:
            pass
        return group


# ---------------------------------------------------------------------------
# Formal coverage group definitions (one per checkpoint / behavior family)
# ---------------------------------------------------------------------------

ACCEPT_ALLOC = CoverGroupDef(
    "accept_alloc",
    (
        CoverPointDef(
            "ready_state",
            {"available": Bin.values(1), "full": Bin.values(0)},
            description="CP-ACCEPT-ALLOC",
        ),
        CoverPointDef(
            "accept_slot",
            {"none": Bin.values(-1), "slot_0": Bin.values(0), "slot_1": Bin.values(1),
             "slot_2": Bin.values(2), "slot_3": Bin.values(3), "slot_4": Bin.values(4),
             "slot_5": Bin.values(5), "slot_6": Bin.values(6), "slot_7": Bin.values(7)},
            description="CP-ACCEPT-ALLOC",
        ),
        CoverPointDef(
            "occupancy",
            {"occ_0": Bin.values(0), "occ_1": Bin.values(1), "occ_2": Bin.values(2),
             "occ_3": Bin.values(3), "occ_4": Bin.values(4), "occ_5": Bin.values(5),
             "occ_6": Bin.values(6), "occ_7": Bin.values(7), "occ_8": Bin.values(8)},
            description="CP-ACCEPT-ALLOC",
        ),
        CoverPointDef(
            "alloc_after_release",
            {"no": Bin.values(0), "fresh": Bin.values(1), "reused": Bin.values(2)},
            description="CP-ACCEPT-ALLOC",
        ),
        CoverPointDef(
            "stalled_full",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="CP-ACCEPT-ALLOC",
        ),
    ),
    description="G-PROBE-ACCEPT / PQ-REQ-001 / CP-ACCEPT-ALLOC: io_mem_probe_ready before edge, lowest free slot, 0..8 occupancy",
)


PROBE_VADDR = CoverGroupDef(
    "probe_vaddr",
    (
        CoverPointDef(
            "alias_bits",
            _bins({"d0": 0, "d1": 1, "d2": 2, "d3": 3}),
            description="CP-VADDR: B.data[2:1] alias field mapped to vaddr[13:12]",
        ),
        CoverPointDef(
            "addr_low12_class",
            _bins({"zero": 0, "other": 1, "max": 2}),
            description="CP-VADDR: B.address[11:0] boundary classes",
        ),
        CoverPointDef(
            "addr_high_class",
            _bins({"zero": 0, "nonzero": 1}),
            description="CP-VADDR: B.address[47:12] zero/nonzero full-width forwarding",
        ),
        CoverPointDef(
            "need_data",
            _bins({"zero": 0, "one": 1}),
            description="CP-VADDR: B.data[0] needData forwarding",
        ),
        CoverPointDef(
            "param",
            _bins({"p0": 0, "p1": 1, "p2": 2}),
            description="CP-VADDR: registered legal param encodings (OPEN-005/OP-06)",
        ),
        CoverPointDef(
            "vaddr_high36_zero",
            _bins({"zero": 1}),
            description="CP-VADDR: vaddr[49:36] constant zero observed on real handshake (OPEN-005/OP-03)",
        ),
    ),
    description="G-PROBE-ACCEPT / PQ-REQ-002 / CP-VADDR",
)


PROBE_FIELDS = CoverGroupDef(
    "probe_fields",
    (
        CoverPointDef(
            "param_need_data",
            _bins({"p0_n0": 0, "p0_n1": 1, "p1_n0": 2, "p1_n1": 3,
                   "p2_n0": 4, "p2_n1": 5}),
            description="CP-FIELDS: param x need_data cross on real io_pipe_req handshake",
        ),
        CoverPointDef(
            "fixed_fields_zero",
            _bins({"zero": 1}),
            description="CP-FIELDS: probe local_evict/tag/clean_only/way_en/cmd all zero",
        ),
        CoverPointDef(
            "id_slot",
            _bins({"slot_0": 0, "slot_1": 1, "slot_2": 2, "slot_3": 3,
                   "slot_4": 4, "slot_5": 5, "slot_6": 6, "slot_7": 7}),
            description="CP-FIELDS: io_pipe_req_bits_id[2:0] source entry slot",
        ),
        CoverPointDef(
            "id_high3_zero",
            _bins({"zero": 1}),
            description="CP-FIELDS: io_pipe_req_bits_id[5:3] constant zero extension (OP-07)",
        ),
        CoverPointDef(
            "request_kind",
            _bins({"probe": 1}),
            description="CP-FIELDS: local_evict=0 probe request observed at handshake",
        ),
    ),
    description="G-PROBE-REQ / PQ-REQ-003 / CP-FIELDS",
)


LRSC_BLOCK = CoverGroupDef(
    "lrsc_block",
    (
        CoverPointDef(
            "block_relation",
            _bins({"no_block": 4, "same_block_same_low6": 0, "same_block_diff_low6": 1,
                   "adjacent_block": 2, "other_block": 3}),
            description="CP-LRSC: [47:6] block comparison relation and low-6-bit insensitivity",
        ),
        CoverPointDef(
            "request_kind",
            _bins({"none": 2, "probe": 0, "evict": 1}),
            description="CP-LRSC: probe and evict both participate in output-level block",
        ),
        CoverPointDef(
            "outcome",
            _bins({"idle": 3, "blocked": 0, "allowed": 1, "recovered": 2}),
            description="CP-LRSC: blocked suppression, allowed handshake, release recovery",
        ),
        CoverPointDef(
            "blocked_kind",
            _bins({"none": 2, "probe_blocked": 0, "evict_blocked": 1}),
            description="CP-LRSC: entry/output-level blocking of probe and evict (OPEN-005/OP-20)",
        ),
        CoverPointDef(
            "recovered_once",
            _bins({"no": 0, "yes": 1}),
            description="CP-LRSC: released blocked request later handshakes exactly once",
        ),
    ),
    description="G-LRSC-BLOCK / PQ-REQ-004 / CP-LRSC",
)


RESVSET_BLOCK = CoverGroupDef(
    "resvset_block",
    (
        CoverPointDef(
            "update_pattern",
            _bins({"none": 2, "single_cycle": 0, "sustained": 1}),
            description="CP-RESVSET: single-cycle and sustained io_update_resv_set",
        ),
        CoverPointDef(
            "pending_request",
            _bins({"no_pending": 0, "pending": 1}),
            description="CP-RESVSET: selected buffer pending vs empty at assertion",
        ),
        CoverPointDef(
            "outcome",
            _bins({"none": 3, "blocked_valid0": 0, "preload_valid0": 1,
                   "recovered_handshake": 2}),
            description="CP-RESVSET: next-cycle suppression and release recovery",
        ),
        CoverPointDef(
            "backpressure",
            _bins({"not_blocked": 2, "ready_high": 0, "ready_low": 1}),
            description="CP-RESVSET: update_resv_set during downstream backpressure",
        ),
        CoverPointDef(
            "recovered_once",
            _bins({"no": 0, "yes": 1}),
            description="CP-RESVSET: released request handshakes exactly once",
        ),
    ),
    description="G-LRSC-BLOCK / PQ-REQ-005 / CP-RESVSET",
)


ENTRY_LIFE = CoverGroupDef(
    "entry_life",
    (
        CoverPointDef(
            "resp_event",
            _bins({"none": 5, "match_replay0": 0, "match_replay1": 1,
                   "mismatched_id": 2, "valid_zero": 3, "not_waiting": 4}),
            description="CP-RESP-REPLAY: matching/non-matching/invalid/non-waiting response domains",
        ),
        CoverPointDef(
            "retry_ready",
            _bins({"not_applicable": 2, "low": 0, "high": 1}),
            description="CP-RESP-REPLAY: retry_ready from public tag/data evict ready",
        ),
        CoverPointDef(
            "outcome",
            _bins({"none": 4, "released_ready": 0, "retried_once": 1,
                   "retry_suppressed": 2, "no_effect": 3}),
            description="CP-RESP-REPLAY: completion release, replay retry, retry suppression",
        ),
        CoverPointDef(
            "fields_preserved",
            _bins({"no": 0, "yes": 1}),
            description="CP-RESP-REPLAY: replayed request fields equal original snapshot",
        ),
    ),
    description="G-ENTRY-LIFE / PQ-REQ-006 / CP-RESP-REPLAY (OPEN-003)",
)


EVICT = CoverGroupDef(
    "evict",
    (
        CoverPointDef(
            "evict_kind",
            _bins({"none": 2, "tag": 0, "data": 1}),
            description="CP-EVICT: tag/data local evict request channels",
        ),
        CoverPointDef(
            "probe_bit",
            _bins({"none": 2, "probe0": 0, "probe1": 1}),
            description="CP-EVICT: req.probe 0/1 accepted at evict channel",
        ),
        CoverPointDef(
            "clean_only",
            _bins({"none": 2, "zero": 0, "one": 1}),
            description="CP-EVICT: clean_only forwarded to local_evict_clean_only",
        ),
        CoverPointDef(
            "way_en_class",
            _bins({"none": 3, "zero": 0, "full": 1, "other": 2}),
            description="CP-EVICT: way_en combinations forwarded",
        ),
        CoverPointDef(
            "addr_low6_nonzero",
            _bins({"none": 2, "zero": 0, "nonzero": 1}),
            description="CP-EVICT: input addr/vaddr low 6 bits cleared on output (OP-05)",
        ),
        CoverPointDef(
            "probe_id",
            _bins({"none": 8, "id_0": 0, "id_1": 1, "id_2": 2, "id_3": 3,
                   "id_4": 4, "id_5": 5, "id_6": 6, "id_7": 7}),
            description="CP-EVICT: probe_id zero-extended into io_pipe_req_bits_id",
        ),
        CoverPointDef(
            "done_bits",
            _bins({"none": 2, "data_done": 0, "tag_done": 1}),
            description="CP-EVICT: io_evict_done_bits selects tag(1)/data(0)",
        ),
        CoverPointDef(
            "done_outcome",
            _bins({"none": 4, "probe0_release": 0, "probe1_replay": 1,
                   "probe_resp_wins": 2, "tag_wins_over_data": 3}),
            description="CP-EVICT: completion recycle and response merge priority",
        ),
        CoverPointDef(
            "forced_replay",
            _bins({"no": 0, "yes": 1}),
            description="CP-EVICT: done_resp injected replay=1 (OP-19)",
        ),
    ),
    description="G-EVICT / PQ-REQ-007 / CP-EVICT (OPEN-005)",
)


ARB_HOLD = CoverGroupDef(
    "arb_hold",
    (
        CoverPointDef(
            "source_index",
            _bins({"none": 10, "in_0": 0, "in_1": 1, "in_2": 2, "in_3": 3,
                   "in_4": 4, "in_5": 5, "in_6": 6, "in_7": 7, "tag": 8, "data": 9}),
            description="CP-ARB-HOLD: 10-way RR source index (8 probe + tag/data evict)",
        ),
        CoverPointDef(
            "concurrency",
            _bins({"none": 0, "single": 1, "two_four": 2, "five_eight": 3,
                   "nine_ten": 4}),
            description="CP-ARB-HOLD: concurrent requesting sources before grant",
        ),
        CoverPointDef(
            "backpressure",
            _bins({"idle": 3, "none": 0, "single_cycle": 1, "multi_cycle": 2}),
            description="CP-ARB-HOLD: io_pipe_req_ready backpressure length",
        ),
        CoverPointDef(
            "block_during",
            _bins({"none": 0, "lrsc": 1, "resvset": 2, "both": 3}),
            description="CP-ARB-HOLD: LRSC/update_resv_set blocking during arbitration",
        ),
        CoverPointDef(
            "same_cycle_switch",
            _bins({"no": 0, "yes": 1}),
            description="CP-ARB-HOLD: back-to-back handshake with new selected request",
        ),
        CoverPointDef(
            "hold_stable",
            _bins({"no": 0, "yes": 1}),
            description="CP-ARB-HOLD: valid/payload held stable under backpressure/block",
        ),
        CoverPointDef(
            "post_reset_start",
            _bins({"no": 0, "yes": 1}),
            description="CP-ARB-HOLD: post-reset first grant calibrated from observation",
        ),
    ),
    description="G-ARB / PQ-REQ-008 / CP-ARB-HOLD (OPEN-005/OP-16)",
)


PERF = CoverGroupDef(
    "perf",
    (
        CoverPointDef(
            "probe_count_region",
            _bins({"0_1": 0, "count_2": 1, "3_4": 2, "5_6": 3, "7_8": 4}),
            description="CP-PERF: probe-only occupancy threshold regions incl. count=2",
        ),
        CoverPointDef(
            "perf_event",
            _bins({"none": 0, "perf0": 1, "perf1": 2, "perf2": 3,
                   "perf3": 4, "perf4": 5}),
            description="CP-PERF: observed io_perf_0..4_value events after latency alignment",
        ),
        CoverPointDef(
            "evict_excluded",
            _bins({"no": 0, "yes": 1}),
            description="CP-PERF: evict occupancy excluded from perfValidCount classification",
        ),
        CoverPointDef(
            "latency_class",
            _bins({"none": 0, "perf0_two_cycle": 1, "perf1_4_three_cycle": 2}),
            description="CP-PERF: perf_0 2-cycle and perf_1..4 3-cycle registered latency",
        ),
        CoverPointDef(
            "high5_zero",
            _bins({"yes": 1}),
            description="CP-PERF: io_perf_*_value[5:1] constant zero (OP-11); nonzero is a checker failure, not a legal functional bin",
        ),
    ),
    description="G-PERF / PQ-REQ-009 / CP-PERF (OPEN-004)",
)


RESET = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset_context",
            _bins({"none": 3, "no_inflight": 0, "with_inflight": 1,
                   "with_selected": 2}),
            description="CP-RESET: reset applied with no/with inflight/selected requests",
        ),
        CoverPointDef(
            "probe_ready_after_reset",
            _bins({"yes": 1}),
            description="CP-RESET: io_mem_probe_ready recovers after reset release; unready is a checker failure, not a legal functional bin",
        ),
        CoverPointDef(
            "tag_ready_after_reset",
            _bins({"yes": 1}),
            description="CP-RESET: io_tag_evict_ready recovers after reset release; unready is a checker failure, not a legal functional bin",
        ),
        CoverPointDef(
            "data_ready_after_reset",
            _bins({"yes": 1}),
            description="CP-RESET: io_data_evict_ready recovers after reset release; unready is a checker failure, not a legal functional bin",
        ),
        CoverPointDef(
            "post_reset_valid",
            _bins({"zero": 0}),
            description="CP-RESET: io_pipe_req_valid candidate clear on reset; high is a checker failure, not a legal functional bin",
        ),
        CoverPointDef(
            "bits_sampled_when_invalid",
            _bins({"no": 0}),
            description="CP-RESET: OP-18 observation rule - never sample invalid bits payload",
        ),
    ),
    description="G-RESET / PQ-REQ-010 / CP-RESET (OPEN-003/005)",
)


LEGAL_DOMAIN = CoverGroupDef(
    "legal_domain",
    (
        CoverPointDef(
            "request_domain",
            _bins({"none": 3, "probe_block": 0, "tag_evict": 1, "data_evict": 2}),
            description="CP-LEGAL: dynamic legal request domains only",
        ),
        CoverPointDef(
            "illegal_offered",
            _bins({"none": 0}),
            description="CP-LEGAL: no illegal B probe offered; out-of-domain per OPEN-001/OP-15",
        ),
        CoverPointDef(
            "same_block_inflight",
            _bins({"none": 0}),
            description="CP-LEGAL: legal domain forbids duplicate same-block inflight probe",
        ),
    ),
    description="G-LEGAL-DOMAIN / PQ-REQ-011 / CP-LEGAL (OPEN-001)",
)


# Auxiliary self-check group: capture=False so selftest sampling stays local and
# is not merged into formal functional coverage.
CONSISTENCY_SELFTEST = CoverGroupDef(
    "consistency",
    (
        CoverPointDef(
            "spec_links",
            _bins({"broken": 0, "ok": 1}),
            description="CP-SELFTEST: design/verification spec and coverage IDs cross-check",
        ),
        CoverPointDef(
            "coverage_ids",
            _bins({"missing": 0, "complete": 1}),
            description="CP-SELFTEST: every checkpoint ID appears in coverage descriptions",
        ),
    ),
    description="Auxiliary selftest group (capture=False)",
)


FORMAL_GROUP_DEFS = {
    "probe_queue.accept_alloc": ACCEPT_ALLOC,
    "probe_queue.probe_vaddr": PROBE_VADDR,
    "probe_queue.probe_fields": PROBE_FIELDS,
    "probe_queue.lrsc_block": LRSC_BLOCK,
    "probe_queue.resvset_block": RESVSET_BLOCK,
    "probe_queue.entry_life": ENTRY_LIFE,
    "probe_queue.evict": EVICT,
    "probe_queue.arb_hold": ARB_HOLD,
    "probe_queue.perf": PERF,
    "probe_queue.reset": RESET,
    "probe_queue.legal_domain": LEGAL_DOMAIN,
}

SELFTEST_GROUP_DEF = {
    "probe_queue.selftest.consistency": CONSISTENCY_SELFTEST,
}


def instantiate_groups() -> dict[str, Any]:
    """Instantiate all formal coverage groups keyed by their dotted names."""
    return {
        name: _instantiate(definition, name, capture=True)
        for name, definition in FORMAL_GROUP_DEFS.items()
    }


def instantiate_selftest_group():
    """Instantiate the auxiliary capture=False consistency selftest group."""
    name = "probe_queue.selftest.consistency"
    return _instantiate(CONSISTENCY_SELFTEST, name, capture=False)


# ---------------------------------------------------------------------------
# Sampling interfaces
# ---------------------------------------------------------------------------
# Each function takes an instantiated formal group and the snapshot fields for
# that group.  The caller (monitor/comparator path) computes the classification
# from public ports and the independent model, then calls the function after the
# actual comparison for that observation has been performed.

def sample_accept_alloc(group, *, ready, accepted, alloc_slot, occupancy,
                        alloc_after_release, stalled_full):
    group.sample({
        "ready_state": 1 if ready else 0,
        "accept_slot": alloc_slot if accepted else -1,
        "occupancy": occupancy,
        "alloc_after_release": alloc_after_release,
        "stalled_full": 1 if stalled_full else 0,
    })


def sample_probe_vaddr(group, *, alias_bits, addr_low12_class, addr_high_class,
                       need_data, param, vaddr_high36_zero):
    group.sample({
        "alias_bits": alias_bits,
        "addr_low12_class": addr_low12_class,
        "addr_high_class": addr_high_class,
        "need_data": need_data,
        "param": param,
        "vaddr_high36_zero": 1 if vaddr_high36_zero else 0,
    })


def sample_probe_fields(group, *, param_need_data, fixed_fields_zero, id_slot,
                        id_high3_zero, request_kind):
    group.sample({
        "param_need_data": param_need_data,
        "fixed_fields_zero": 1 if fixed_fields_zero else 0,
        "id_slot": id_slot,
        "id_high3_zero": 1 if id_high3_zero else 0,
        "request_kind": request_kind,
    })


def sample_lrsc_block(group, *, block_relation, request_kind, outcome,
                      blocked_kind, recovered_once):
    group.sample({
        "block_relation": block_relation,
        "request_kind": request_kind,
        "outcome": outcome,
        "blocked_kind": blocked_kind,
        "recovered_once": 1 if recovered_once else 0,
    })


def sample_resvset_block(group, *, update_pattern, pending_request, outcome,
                         backpressure, recovered_once):
    group.sample({
        "update_pattern": update_pattern,
        "pending_request": pending_request,
        "outcome": outcome,
        "backpressure": backpressure,
        "recovered_once": 1 if recovered_once else 0,
    })


def sample_entry_life(group, *, resp_event, retry_ready, outcome, fields_preserved):
    group.sample({
        "resp_event": resp_event,
        "retry_ready": retry_ready,
        "outcome": outcome,
        "fields_preserved": 1 if fields_preserved else 0,
    })


def sample_evict(group, *, evict_kind, probe_bit, clean_only, way_en_class,
                 addr_low6_nonzero, probe_id, done_bits, done_outcome,
                 forced_replay):
    group.sample({
        "evict_kind": evict_kind,
        "probe_bit": probe_bit,
        "clean_only": clean_only,
        "way_en_class": way_en_class,
        "addr_low6_nonzero": addr_low6_nonzero,
        "probe_id": probe_id,
        "done_bits": done_bits,
        "done_outcome": done_outcome,
        "forced_replay": 1 if forced_replay else 0,
    })


def sample_arb_hold(group, *, source_index, concurrency, backpressure,
                    block_during, same_cycle_switch, hold_stable,
                    post_reset_start):
    group.sample({
        "source_index": source_index,
        "concurrency": concurrency,
        "backpressure": backpressure,
        "block_during": block_during,
        "same_cycle_switch": 1 if same_cycle_switch else 0,
        "hold_stable": 1 if hold_stable else 0,
        "post_reset_start": 1 if post_reset_start else 0,
    })


def sample_perf(group, *, probe_count_region, perf_event, evict_excluded,
                latency_class, high5_zero):
    group.sample({
        "probe_count_region": probe_count_region,
        "perf_event": perf_event,
        "evict_excluded": 1 if evict_excluded else 0,
        "latency_class": latency_class,
        "high5_zero": 1 if high5_zero else 0,
    })


def sample_reset(group, *, reset_context, probe_ready_after_reset,
                 tag_ready_after_reset, data_ready_after_reset,
                 post_reset_valid, bits_sampled_when_invalid):
    group.sample({
        "reset_context": reset_context,
        "probe_ready_after_reset": 1 if probe_ready_after_reset else 0,
        "tag_ready_after_reset": 1 if tag_ready_after_reset else 0,
        "data_ready_after_reset": 1 if data_ready_after_reset else 0,
        "post_reset_valid": post_reset_valid,
        "bits_sampled_when_invalid": 1 if bits_sampled_when_invalid else 0,
    })


def sample_legal_domain(group, *, request_domain, illegal_offered,
                        same_block_inflight):
    group.sample({
        "request_domain": request_domain,
        "illegal_offered": 1 if illegal_offered else 0,
        "same_block_inflight": 1 if same_block_inflight else 0,
    })


# ---------------------------------------------------------------------------
# Specification / coverage consistency self-check (auxiliary group)
# ---------------------------------------------------------------------------

def _extract_yaml_blocks(markdown: str, kind: str) -> list[dict[str, Any]]:
    import yaml  # imported lazily so importing coverage does not require yaml

    blocks: list[dict[str, Any]] = []
    for match in re.finditer(r"```yaml\s*\n(.*?)\n```", markdown, re.S):
        try:
            data = yaml.safe_load(match.group(1))
        except Exception:
            continue
        if isinstance(data, dict) and data.get("kind") == kind:
            blocks.append(data)
    return blocks


def check_spec_consistency() -> dict[str, Any]:
    """Cross-check design/verification specs against the coverage model.

    Returns a summary dict.  Raises AssertionError on an inconsistency.
    This is a mechanical accounting check only; it does not prove semantics.
    """
    project_root = Path(__file__).resolve().parent
    design_path = project_root / "docs" / "spec" / "design" / "ProbeQueue.md"
    verification_path = project_root / "docs" / "spec" / "verification" / "ProbeQueue.md"
    design_blocks = _extract_yaml_blocks(design_path.read_text(encoding="utf-8"), "design")
    verification_blocks = _extract_yaml_blocks(
        verification_path.read_text(encoding="utf-8"), "verification"
    )
    assert len(design_blocks) == 1, "expected exactly one kind: design block"
    assert len(verification_blocks) == 1, "expected exactly one kind: verification block"
    design = design_blocks[0]
    verification = verification_blocks[0]

    behavior_groups = {item["id"]: item for item in design.get("behavior_groups", [])}
    requirements = {item["id"]: item for item in design.get("requirements", [])}
    checkpoints = {item["id"]: item for item in design.get("checkpoints", [])}
    scenarios = {item["id"]: item for item in verification.get("scenarios", [])}
    matrix = verification.get("behavior_matrix", [])

    assert behavior_groups, "design spec has no behavior_groups"
    assert requirements, "design spec has no requirements"
    assert checkpoints, "design spec has no checkpoints"

    # Every requirement belongs to a behavior group and has a checkpoint.
    group_requirements = set()
    for gid, group in behavior_groups.items():
        reqs = group.get("requirements") or []
        assert reqs, f"behavior group {gid} has no requirements"
        for req in reqs:
            assert req in requirements, f"behavior group {gid} references unknown requirement {req}"
            group_requirements.add(req)
    for rid in requirements:
        assert rid in group_requirements, f"requirement {rid} not assigned to any behavior group"
        assert any(cp.get("requirement") == rid for cp in checkpoints.values()), (
            f"requirement {rid} has no checkpoint"
        )

    # Every checkpoint requirement exists and appears in coverage descriptions.
    coverage_source = Path(__file__).read_text(encoding="utf-8")
    for cid, cp in checkpoints.items():
        assert cp.get("requirement") in requirements, (
            f"checkpoint {cid} references unknown requirement {cp.get('requirement')}"
        )
        assert cid in coverage_source, f"checkpoint {cid} missing from coverage.py"
    for cid in CHECKPOINT_TO_GROUP:
        assert cid in checkpoints, f"coverage checkpoint {cid} missing from design spec"

    # Scenario/requirement accounting.
    for sid, scenario in scenarios.items():
        assert scenario.get("requirement") in requirements, (
            f"scenario {sid} references unknown requirement {scenario.get('requirement')}"
        )
        status = scenario.get("status")
        assert status in {"active", "deferred", "out-of-domain"}, (
            f"scenario {sid} has invalid status {status!r}"
        )
        if status != "active":
            assert scenario.get("reason"), f"non-active scenario {sid} needs a reason"
    for rid in requirements:
        linked = [s for s in scenarios.values() if s.get("requirement") == rid]
        assert linked, f"requirement {rid} has no scenario"
        assert any(s.get("status") == "active" for s in linked), (
            f"requirement {rid} has no active scenario"
        )

    # Behavior matrix accounting.
    for entry in matrix:
        sid = entry.get("scenario")
        assert sid in scenarios, f"behavior_matrix references unknown scenario {sid}"
        status = entry.get("status")
        assert status in {"planned", "gap", "na", "out-of-domain"}, (
            f"behavior_matrix {sid} has invalid status {status!r}"
        )
        if status != "planned":
            assert entry.get("reason"), f"behavior_matrix {sid} {status} needs a reason"

    # Coverage definitions must expose every checkpoint mapping.
    for cid, (group_name, group_id, req_id) in CHECKPOINT_TO_GROUP.items():
        assert group_name in FORMAL_GROUP_DEFS, f"missing coverage group {group_name}"
        assert group_id in behavior_groups, f"coverage group {group_name} has unknown behavior group {group_id}"
        assert req_id in behavior_groups[group_id].get("requirements", []), (
            f"coverage group {group_name} requirement {req_id} not in {group_id}"
        )
        plan = COVERAGE_PLAN.get(cid)
        assert plan is not None, f"checkpoint {cid} missing from COVERAGE_PLAN"
        assert plan["group"] == group_name, f"COVERAGE_PLAN {cid} group mismatch"
        assert plan["requirement"] == req_id, f"COVERAGE_PLAN {cid} requirement mismatch"
        assert plan["behavior_group"] == group_id, f"COVERAGE_PLAN {cid} behavior group mismatch"
        assert plan["goal"] == 100, f"COVERAGE_PLAN {cid} goal must stay 100"
        for field in ("legal_stimulus", "sampling_phase", "valid_condition",
                      "comparison_location", "observation"):
            assert plan.get(field), f"COVERAGE_PLAN {cid} missing {field}"

    return {
        "behavior_groups": len(behavior_groups),
        "requirements": len(requirements),
        "checkpoints": len(checkpoints),
        "scenarios": len(scenarios),
        "matrix_entries": len(matrix),
        "coverage_groups": len(FORMAL_GROUP_DEFS),
    }


def run_consistency_selftest() -> dict[str, Any]:
    """Run the spec/coverage consistency check and sample the aux group."""
    group = instantiate_selftest_group()
    try:
        summary = check_spec_consistency()
    except Exception:
        _sample(group, {"spec_links": 0, "coverage_ids": 0})
        raise
    _sample(group, {"spec_links": 1, "coverage_ids": 1})
    report = getattr(group, "report", None)
    if report is not None:
        report()
    return summary
