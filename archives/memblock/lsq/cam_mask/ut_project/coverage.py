"""Functional coverage model for LqMaskModule.

This module defines the Toffee declarative coverage groups for the DUT behavior
families in `ut_project/docs/spec/design/LqMaskModule.md` and the sampling
helpers used by the transaction monitor.  The model is intentionally independent
of the RTL implementation: bins describe legal write/query histories, boundary
classes and response result domains, and sampling only records what was observed
on the real DUT ports.

Traceability
------------

* G-WRITE / M-WRITE / C-WRITE -> `lqmask.write_route`
* G-TIMING / M-TIMING / C-TIMING -> `lqmask.timing_edges`, `lqmask.timing_pipeline`
* G-HOLD / M-HOLD / C-HOLD -> `lqmask.hold_gating`
* G-MATCH / M-MATCH / C-MATCH -> `lqmask.match_set`, `lqmask.match_slots`
* G-PORTS / M-PORTS / C-PORTS -> `lqmask.port_independence` and the
  per-write-port x per-slot cross in `lqmask.write_route`
* G-BYTES / M-BYTES / C-BYTES -> `lqmask.byte_bits`, `lqmask.byte_classes`
* G-REUSE / M-REUSE / C-REUSE -> `lqmask.slot_reuse`
* G-INIT / M-INIT / C-INIT -> deferred/open; see `DEFERRED_CHECKPOINTS`.
  The DUT has no reset and no owner-approved initial-value contract, so this
  behavior is masked with None in the independent model and is NOT part of the
  active functional coverage goal.

Sampling conventions
--------------------

The LqMaskModule writes are sampled at a rising edge N and become visible in
the combinational query outputs after rising edge N+1.  The monitor captures
real port snapshots (write enables/addresses/data, query masks and the two
56-bit `io_violationMmask_*` output vectors) and calls the sampling helpers
below in the same consumption path that performs the independent comparison.
Every sample dictionary carries the real observed fields; expected values are
never read from the DUT or copied from its RTL.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, Mapping, Optional, Sequence, Tuple

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


# ---------------------------------------------------------------------------
# DUT geometry and legal-domain constants (design spec: M-WRITE/M-PORTS)
# ---------------------------------------------------------------------------

NUM_SLOTS = 56
NUM_BANKS = 8
SLOTS_PER_BANK = 7
NUM_WRITE_PORTS = 3
NUM_QUERY_PORTS = 2
MASK_WIDTH = 16
FULL_MASK = (1 << MASK_WIDTH) - 1
SLOT_MASK = (1 << NUM_SLOTS) - 1

#: Bank boundary slots named by the design and verification specifications.
BANK_BOUNDARY_SLOTS: Tuple[int, ...] = (
    0, 6, 7, 13, 14, 20, 21, 27, 28, 34, 35, 41, 42, 48, 49, 55,
)

#: Checkpoint IDs carried in coverage descriptions for traceability.
CHECKPOINT_IDS: Tuple[str, ...] = (
    "C-WRITE",
    "C-TIMING",
    "C-HOLD",
    "C-MATCH",
    "C-PORTS",
    "C-BYTES",
    "C-REUSE",
    "C-INIT",
)

#: M-INIT / C-INIT is open/deferred in the current derive-mode task.
DEFERRED_CHECKPOINTS: Mapping[str, str] = {
    "C-INIT": (
        "M-INIT is open: LqMaskModule has no reset and no owner-approved "
        "initial-value or masking contract; unwritten slots are masked with None "
        "in the independent model and are excluded from active coverage goals "
        "until an independent owner input is available."
    ),
}

#: Checkpoint -> active coverage group names (C-INIT intentionally has none).
CHECKPOINT_TO_GROUPS: Mapping[str, Tuple[str, ...]] = {
    "C-WRITE": ("lqmask.write_route",),
    "C-TIMING": ("lqmask.timing_edges", "lqmask.timing_pipeline"),
    "C-HOLD": ("lqmask.hold_gating",),
    "C-MATCH": ("lqmask.match_set", "lqmask.match_slots"),
    "C-PORTS": ("lqmask.port_independence", "lqmask.write_route"),
    "C-BYTES": ("lqmask.byte_bits", "lqmask.byte_classes"),
    "C-REUSE": ("lqmask.slot_reuse",),
    "C-INIT": (),
}

#: Checkpoint -> planned sampling entry points in `LqMaskCoverage`.
CHECKPOINT_TO_SAMPLING: Mapping[str, Tuple[str, ...]] = {
    "C-WRITE": ("LqMaskCoverage.sample_write_cycle",),
    "C-TIMING": (
        "LqMaskCoverage.sample_timing_edges",
        "LqMaskCoverage.sample_timing_pipeline",
    ),
    "C-HOLD": ("LqMaskCoverage.sample_hold_cycle",),
    "C-MATCH": (
        "LqMaskCoverage.sample_query_observation",
        "LqMaskCoverage.sample_match_set",
        "LqMaskCoverage.sample_match_slots",
    ),
    "C-PORTS": (
        "LqMaskCoverage.sample_query_pair",
        "LqMaskCoverage.sample_write_cycle",
        "LqMaskCoverage.sample_match_slots",
    ),
    "C-BYTES": (
        "LqMaskCoverage.sample_byte_bits",
        "LqMaskCoverage.sample_byte_classes",
        "LqMaskCoverage.sample_query_observation",
    ),
    "C-REUSE": ("LqMaskCoverage.sample_write_cycle",),
    "C-INIT": (),
}

#: Checkpoint -> verification-spec scenario IDs (C-INIT remains deferred).
CHECKPOINT_TO_SCENARIOS: Mapping[str, Tuple[str, ...]] = {
    "C-WRITE": ("W-SINGLE-ALL", "W-BANK-MULTI", "W-BOUNDARY-ALIAS", "P-WRITE-ALL"),
    "C-TIMING": ("T-EDGE-PAIR", "T-QUERY-COMBO", "T-PIPE-DRAIN"),
    "C-HOLD": ("H-IDLE-POISON", "H-MIXED-POISON"),
    "C-MATCH": ("M-EMPTY-SINGLE-MULTI", "M-FULL-POOL", "M-NO-FILTER"),
    "C-PORTS": ("P-QUERY-INDEP", "P-QUERY-CROSS", "P-WRITE-ALL"),
    "C-BYTES": ("B-ZERO-DISJOINT", "B-SINGLE-BIT-SWEEP", "B-MULTI-SLOT"),
    "C-REUSE": ("R-SAME-SLOT-CONSEC", "R-CROSS-BANK", "R-CONCURRENT-PORTS", "R-RANDOM"),
    "C-INIT": ("I-UNWRITTEN-QUERY",),
}

#: Detailed traceability record for each checkpoint: legal stimulus, sampling
#: phase, validity condition and independent comparison location.  The
#: comparison location names the verification-spec oracle and the planned
#: monitor/scoreboard comparison point; actual execution evidence is checked
#: in later environment/test stages and is not claimed here.
CHECKPOINT_TRACEABILITY: Mapping[str, Mapping[str, object]] = {
    "C-WRITE": {
        "behavior_group": "G-WRITE",
        "requirement": "M-WRITE",
        "groups": ("lqmask.write_route",),
        "sampling": ("LqMaskCoverage.sample_write_cycle",),
        "legal_stimulus": (
            "Legal enabled writes at rising edge N: 1..3 distinct ports, "
            "addresses in 0..55 with no same-cycle duplicate; single, same-bank "
            "multi, cross-bank multi; all 3 ports x 56 slots and bank boundaries."
        ),
        "sampling_phase": "rising-edge N write sampling; query comparison after N+1 stable window",
        "valid_condition": "wen=1 for sampled ports; legal address domain; prior slot state known or None-masked",
        "comparison": (
            "verification spec OR-SLOT-MODEL; monitor compares both query ports' "
            "112-bit output against independent 56x16 slot model after N+1"
        ),
    },
    "C-TIMING": {
        "behavior_group": "G-TIMING",
        "requirement": "M-TIMING",
        "groups": ("lqmask.timing_edges", "lqmask.timing_pipeline"),
        "sampling": (
            "LqMaskCoverage.sample_timing_edges",
            "LqMaskCoverage.sample_timing_pipeline",
        ),
        "legal_stimulus": (
            "Known state; unique distinguishable key written at N; observe N_pre, "
            "N_post, N1_pre, N1_post for both key transition directions; change "
            "query masks without a clock and drain consecutive writes."
        ),
        "sampling_phase": "pre-edge and post-edge stable windows around N and N+1; combinational query windows",
        "valid_condition": "legal write history; inputs driven after falling edge and held stable; no extra query pipeline",
        "comparison": (
            "verification spec OR-SLOT-MODEL and OR-MATCH-FN; monitor compares all "
            "four windows and pipeline-drain snapshots against the independent model"
        ),
    },
    "C-HOLD": {
        "behavior_group": "G-HOLD",
        "requirement": "M-HOLD",
        "groups": ("lqmask.hold_gating",),
        "sampling": ("LqMaskCoverage.sample_hold_cycle",),
        "legal_stimulus": (
            "wen=0 with poisoned waddr/wdata on disabled ports (boundary and "
            "written-slot addresses, all-ones or distinguishable data); idle and "
            "partial-enable cycles with or without an in-flight write."
        ),
        "sampling_phase": "rising edge N and following edge N+1 stable query windows",
        "valid_condition": "disabled ports must not update storage; in-flight writes keep their original N+1 visibility",
        "comparison": (
            "verification spec OR-HOLD-MODEL and OR-SLOT-MODEL; monitor compares "
            "full 112-bit query outputs against the independent hold model"
        ),
    },
    "C-MATCH": {
        "behavior_group": "G-MATCH",
        "requirement": "M-MATCH",
        "groups": ("lqmask.match_set", "lqmask.match_slots"),
        "sampling": (
            "LqMaskCoverage.sample_match_set",
            "LqMaskCoverage.sample_match_slots",
            "LqMaskCoverage.sample_query_observation",
        ),
        "legal_stimulus": (
            "Full-pool known state; drive query masks giving zero, single, multi, "
            "same-bank, cross-bank and full-pool candidate sets; both query ports; "
            "all 56 slots hit and miss."
        ),
        "sampling_phase": "pre-edge stable window after falling-edge mask drive",
        "valid_condition": "slots legally written or None-masked; query masks arbitrary 16-bit",
        "comparison": (
            "verification spec OR-MATCH-FN; monitor compares complete 56-bit "
            "candidate vector for each query port with independent OR_b(mask&data)"
        ),
    },
    "C-PORTS": {
        "behavior_group": "G-PORTS",
        "requirement": "M-PORTS",
        "groups": ("lqmask.port_independence", "lqmask.write_route", "lqmask.match_slots"),
        "sampling": (
            "LqMaskCoverage.sample_query_pair",
            "LqMaskCoverage.sample_write_cycle",
            "LqMaskCoverage.sample_match_slots",
        ),
        "legal_stimulus": (
            "Same-cycle different query masks including zero/full controls and "
            "adjacent-cycle swap; each write port alone traverses all 56 slots."
        ),
        "sampling_phase": "pre-edge stable window for dual query; rising-edge N write sampling for write-port sweep",
        "valid_condition": "both query ports compared in the same cycle; deleted ports never driven",
        "comparison": (
            "verification spec OR-MATCH-FN and OR-SLOT-MODEL; monitor compares both "
            "ports' 112-bit outputs independently and per-write-port slot updates"
        ),
    },
    "C-BYTES": {
        "behavior_group": "G-BYTES",
        "requirement": "M-BYTES",
        "groups": ("lqmask.byte_bits", "lqmask.byte_classes"),
        "sampling": (
            "LqMaskCoverage.sample_byte_bits",
            "LqMaskCoverage.sample_byte_classes",
            "LqMaskCoverage.sample_query_observation",
        ),
        "legal_stimulus": (
            "Stored values zero/single-bit/multi-bit/all-ones; query masks zero, "
            "disjoint, partial, containment and equal; single-bit sweep over all "
            "16 byte bits and multi-slot parallel patterns."
        ),
        "sampling_phase": "pre-edge stable window; single-bit query reconstruction of 16-bit slot values",
        "valid_condition": "slot values known from legal writes; bit b maps to byte b of the 16-bit mask",
        "comparison": (
            "verification spec OR-MATCH-FN; monitor compares every slot's hit bit "
            "and the full 112-bit vector against independent bitwise AND-OR"
        ),
    },
    "C-REUSE": {
        "behavior_group": "G-REUSE",
        "requirement": "M-REUSE",
        "groups": ("lqmask.slot_reuse",),
        "sampling": ("LqMaskCoverage.sample_write_cycle",),
        "legal_stimulus": (
            "Consecutive-cycle overwrite of the same slot (same and cross port), "
            "cross-bank interleave, concurrent-port writes to distinct slots, and "
            "fixed-seed legal random write/query sequences."
        ),
        "sampling_phase": "rising-edge N write history with query comparisons after each N+1",
        "valid_condition": "legal write domain; each pending write visible at its own N+1; no old write overwrites newer",
        "comparison": (
            "verification spec OR-SLOT-MODEL queued by visible edge; monitor compares "
            "per-cycle full-pool query outputs against independent queued model"
        ),
    },
    "C-INIT": {
        "behavior_group": "G-INIT",
        "requirement": "M-INIT",
        "groups": (),
        "sampling": (),
        "legal_stimulus": "Deferred: querying never-written slots is not defined without owner initial-value contract.",
        "sampling_phase": "not applicable (deferred)",
        "valid_condition": "unwritten slots are masked with None in the independent model",
        "comparison": "verification spec OR-INIT has no independent expected; remains open/deferred",
    },
}


# ---------------------------------------------------------------------------
# Independent classification helpers (pure functions, no DUT access)
# ---------------------------------------------------------------------------


def bank_of(slot: int) -> int:
    """Return bank b for slot j, where bank b covers slots 7b..7b+6."""
    if not isinstance(slot, int) or not 0 <= slot < NUM_SLOTS:
        raise ValueError(f"slot must be an int in 0..{NUM_SLOTS - 1}, got {slot!r}")
    return slot // SLOTS_PER_BANK


def slot_role(slot: int) -> str:
    """Classify a slot as a bank first/last boundary or an interior slot."""
    bank_of(slot)
    offset = slot % SLOTS_PER_BANK
    if offset == 0:
        return "bank_first"
    if offset == SLOTS_PER_BANK - 1:
        return "bank_last"
    return "bank_interior"


def classify_write_shape(slots: Sequence[int]) -> str:
    """Classify one cycle's legal enabled write set as single/same-bank/cross-bank."""
    values = list(slots)
    if not values:
        raise ValueError("write shape requires at least one enabled write")
    if len(values) == 1:
        return "single"
    banks = {bank_of(slot) for slot in values}
    return "same_bank_multi" if len(banks) == 1 else "cross_bank_multi"


def classify_query_mask(mask: int) -> str:
    """Classify a 16-bit query mask into zero/single-bit/multi-bit/full."""
    value = int(mask) & FULL_MASK
    if value == 0:
        return "zero"
    if value == FULL_MASK:
        return "full_mask"
    if value & (value - 1) == 0:
        return "single_bit"
    return "multi_bit"


def classify_query_pair(mask0: int, mask1: int, prev_pair: Optional[Tuple[int, int]] = None) -> str:
    """Classify the relationship between the two query ports in one cycle."""
    m0 = int(mask0) & FULL_MASK
    m1 = int(mask1) & FULL_MASK
    if m0 == m1:
        return "same_mask"
    if (m0 == 0 and m1 == FULL_MASK) or (m0 == FULL_MASK and m1 == 0):
        return "one_zero_other_full"
    if m0 == 0 or m1 == 0:
        return "zero_other_nonzero"
    if prev_pair is not None:
        p0 = int(prev_pair[0]) & FULL_MASK
        p1 = int(prev_pair[1]) & FULL_MASK
        if (m0, m1) == (p1, p0):
            return "swapped_from_previous"
    return "different_nonzero"


def classify_hit_count(count: int) -> str:
    """Classify the number of hit slots in a 56-bit candidate vector."""
    if count < 0 or count > NUM_SLOTS:
        raise ValueError(f"hit count must be in 0..{NUM_SLOTS}, got {count!r}")
    if count == 0:
        return "zero"
    if count == 1:
        return "single"
    if count == NUM_SLOTS:
        return "full_pool"
    return "multi"


def classify_hit_span(hit_mask: int) -> str:
    """Classify whether a hit vector is empty, within one bank, or spans banks."""
    value = int(hit_mask) & SLOT_MASK
    if value == 0:
        return "none"
    banks = {bank_of(slot) for slot in range(NUM_SLOTS) if (value >> slot) & 1}
    return "same_bank" if len(banks) == 1 else "cross_bank"


def classify_multi_slot(hit_mask: int) -> str:
    """Classify hit cardinality and bank span for multi-slot byte coverage."""
    value = int(hit_mask) & SLOT_MASK
    if value == 0:
        return "none"
    count = value.bit_count()
    if count == 1:
        return "single_slot"
    banks = {bank_of(slot) for slot in range(NUM_SLOTS) if (value >> slot) & 1}
    return "same_bank_multi" if len(banks) == 1 else "cross_bank_multi"


def classify_intersect(query_mask: int, stored_mask: int) -> str:
    """Classify the 16-bit byte-mask intersection result domain."""
    query = int(query_mask) & FULL_MASK
    stored = int(stored_mask) & FULL_MASK
    if query == 0:
        return "zero_query"
    if stored == 0:
        return "zero_stored"
    inter = query & stored
    if inter == 0:
        return "disjoint"
    if query == stored:
        return "equal_nonzero"
    if inter == stored:
        return "query_contains_stored"
    if inter == query:
        return "stored_contains_query"
    return "partial_overlap"


def classify_byte_region(mask: int) -> str:
    """Classify which of the low/high byte halves carry query bits."""
    value = int(mask) & FULL_MASK
    low = value & 0x00FF
    high = value & 0xFF00
    if low and high:
        return "both_bytes"
    if low:
        return "low_byte_only"
    if high:
        return "high_byte_only"
    return "none"


def classify_poison_addr(addr: int, written_slots: Optional[Iterable[int]] = None) -> str:
    """Classify a disabled-port poison address for hold coverage."""
    if addr in BANK_BOUNDARY_SLOTS:
        return "boundary"
    if written_slots is not None and addr in set(written_slots):
        return "written_slot"
    return "other_legal"


def classify_poison_data(data: int) -> str:
    """Classify a disabled-port poison data value."""
    return "full_ones" if (int(data) & FULL_MASK) == FULL_MASK else "other"


def classify_overwrite_depth(consecutive_writes: int) -> str:
    """Classify how many consecutive cycles the same slot has been written."""
    if consecutive_writes <= 1:
        return "first_write"
    if consecutive_writes == 2:
        return "second_consecutive"
    return "third_plus"


# ---------------------------------------------------------------------------
# Cover group definitions (one or more groups per behavior family)
# ---------------------------------------------------------------------------


def _slot_bins() -> Dict[str, object]:
    return {f"slot_{slot:02d}": Bin.values(slot) for slot in range(NUM_SLOTS)}


def _bit_bins() -> Dict[str, object]:
    return {f"bit_{bit:02d}": Bin.values(bit) for bit in range(MASK_WIDTH)}


WRITE_ROUTE = CoverGroupDef(
    "lqmask.write_route",
    points=(
        CoverPointDef(
            "write_port",
            {"port0": Bin.values(0), "port1": Bin.values(1), "port2": Bin.values(2)},
            description="C-WRITE/M-WRITE/P-WRITE-ALL: enabled write port id 0..2 (G-WRITE)",
        ),
        CoverPointDef(
            "slot",
            _slot_bins(),
            description=(
                "C-WRITE/M-WRITE: every legal slot 0..55 including bank boundaries "
                "0/6/7/13/14/20/21/27/28/34/35/41/42/48/49/55"
            ),
        ),
        CoverPointDef(
            "bank",
            {f"bank_{bank}": Bin.values(bank) for bank in range(NUM_BANKS)},
            description="C-WRITE/M-WRITE: bank b covers slots 7b..7b+6 (G-WRITE)",
        ),
        CoverPointDef(
            "slot_role",
            {
                "bank_first": Bin.values("bank_first"),
                "bank_last": Bin.values("bank_last"),
                "bank_interior": Bin.values("bank_interior"),
            },
            description="C-WRITE: bank boundary slots and interior slots (W-BOUNDARY-ALIAS)",
        ),
        CoverPointDef(
            "write_shape",
            {
                "single": Bin.values("single"),
                "same_bank_multi": Bin.values("same_bank_multi"),
                "cross_bank_multi": Bin.values("cross_bank_multi"),
            },
            description="C-WRITE/M-WRITE: single write, same-bank parallel writes, cross-bank parallel writes",
        ),
    ),
    crosses=(
        CrossDef(
            "port_x_slot",
            ("write_port", "slot"),
            description="C-WRITE/P-WRITE-ALL: 3 write ports x 56 slots = 168 legal write routes",
        ),
        CrossDef(
            "shape_x_bank",
            ("write_shape", "bank"),
            description="C-WRITE/W-BANK-MULTI: single, same-bank multi and cross-bank multi per bank",
        ),
        CrossDef(
            "port_x_slot_role",
            ("write_port", "slot_role"),
            description="C-WRITE: each write port reaches bank boundary and interior slots",
        ),
    ),
    description=(
        "G-WRITE / M-WRITE / C-WRITE: legal write routing across 3 write ports, "
        "8 banks and 56 slots. Sampled per enabled write port from real rising-edge "
        "write-port observations; data correctness is checked separately through both query ports."
    ),
)


TIMING_EDGES = CoverGroupDef(
    "lqmask.timing_edges",
    points=(
        CoverPointDef(
            "timing_phase",
            {
                "N_pre": Bin.values("N_pre"),
                "N_post": Bin.values("N_post"),
                "N1_pre": Bin.values("N1_pre"),
                "N1_post": Bin.values("N1_post"),
            },
            description="C-TIMING/M-TIMING: stable observation windows before/after rising edges N and N+1",
        ),
        CoverPointDef(
            "key_transition",
            {
                "old_hit_to_new_miss": Bin.values("old_hit_to_new_miss"),
                "old_miss_to_new_hit": Bin.values("old_miss_to_new_hit"),
            },
            description="C-TIMING/T-EDGE-PAIR: both distinguishable key conversion directions",
        ),
    ),
    crosses=(
        CrossDef(
            "phase_x_transition",
            ("timing_phase", "key_transition"),
            description="C-TIMING/T-EDGE-PAIR: both key transitions observed in all four windows",
        ),
    ),
    description=(
        "G-TIMING / M-TIMING / C-TIMING: numWDelay=2 visibility edges. The monitor "
        "samples the four stable windows around write sampling edge N and visibility edge N+1 "
        "for both old-hit-to-new-miss and old-miss-to-new-hit transitions."
    ),
)


TIMING_PIPELINE = CoverGroupDef(
    "lqmask.timing_pipeline",
    points=(
        CoverPointDef(
            "pipeline_state",
            {
                "empty": Bin.values("empty"),
                "one_pending": Bin.values("one_pending"),
                "multi_pending": Bin.values("multi_pending"),
                "drained": Bin.values("drained"),
            },
            description="C-TIMING/T-PIPE-DRAIN: in-flight write count states and drained state",
        ),
        CoverPointDef(
            "query_mask_class",
            {
                "zero": Bin.values("zero"),
                "single_bit": Bin.values("single_bit"),
                "multi_bit": Bin.values("multi_bit"),
                "full_mask": Bin.values("full_mask"),
            },
            description="C-TIMING/T-QUERY-COMBO/M-BYTES: query mask classes changed without a clock",
        ),
        CoverPointDef(
            "query_mask_change",
            {
                "stable": Bin.values("stable"),
                "changed": Bin.values("changed"),
            },
            description="C-TIMING/T-QUERY-COMBO: combinational query propagation with stable or changed mask",
        ),
    ),
    description=(
        "G-TIMING / M-TIMING / C-TIMING: pipeline drain and combinational query propagation. "
        "Sampled each observation window from real pending-write state and query mask ports."
    ),
)


HOLD_GATING = CoverGroupDef(
    "lqmask.hold_gating",
    points=(
        CoverPointDef(
            "hold_pattern",
            {
                "all_disabled": Bin.values("all_disabled"),
                "partially_enabled": Bin.values("partially_enabled"),
            },
            description="C-HOLD/M-HOLD: all write ports disabled vs partial enable with poisoned disabled ports",
        ),
        CoverPointDef(
            "in_flight",
            {
                "none": Bin.values("none"),
                "present": Bin.values("present"),
            },
            description="C-HOLD/M-HOLD: hold observation with or without an in-flight write",
        ),
        CoverPointDef(
            "poison_addr_class",
            {
                "boundary": Bin.values("boundary"),
                "written_slot": Bin.values("written_slot"),
                "other_legal": Bin.values("other_legal"),
            },
            description="C-HOLD/H-IDLE-POISON: poisoned disabled-port address class",
        ),
        CoverPointDef(
            "poison_data_class",
            {
                "full_ones": Bin.values("full_ones"),
                "other": Bin.values("other"),
            },
            description="C-HOLD/H-IDLE-POISON: poisoned disabled-port data class",
        ),
    ),
    crosses=(
        CrossDef(
            "pattern_x_in_flight",
            ("hold_pattern", "in_flight"),
            description="C-HOLD/H-MIXED-POISON: hold gating combined with in-flight writes",
        ),
    ),
    description=(
        "G-HOLD / M-HOLD / C-HOLD: write-enable gating and poison immunity. Sampled from "
        "disabled write ports' observed addresses/data and pending-write state; disabled writes must not alter slots."
    ),
)


MATCH_SET = CoverGroupDef(
    "lqmask.match_set",
    points=(
        CoverPointDef(
            "query_port",
            {"port0": Bin.values(0), "port1": Bin.values(1)},
            description="C-MATCH/M-MATCH/P-QUERY-INDEP: query port 0 or 1",
        ),
        CoverPointDef(
            "hit_count",
            {
                "zero": Bin.values("zero"),
                "single": Bin.values("single"),
                "multi": Bin.values("multi"),
                "full_pool": Bin.values("full_pool"),
            },
            description="C-MATCH/M-EMPTY-SINGLE-MULTI/M-FULL-POOL: candidate-set cardinality classes",
        ),
        CoverPointDef(
            "hit_span",
            {
                "none": Bin.values("none"),
                "same_bank": Bin.values("same_bank"),
                "cross_bank": Bin.values("cross_bank"),
            },
            description="C-MATCH/M-NO-FILTER: empty, single-bank and cross-bank candidate sets",
        ),
    ),
    crosses=(
        CrossDef(
            "port_x_hit_count",
            ("query_port", "hit_count"),
            description="C-MATCH/M-FULL-POOL: both query ports observe zero/single/multi/full candidate sets",
        ),
        CrossDef(
            "port_x_hit_span",
            ("query_port", "hit_span"),
            description="C-MATCH/M-NO-FILTER: both query ports observe empty/same-bank/cross-bank hits",
        ),
    ),
    description=(
        "G-MATCH / M-MATCH / C-MATCH: complete 56-bit candidate-set result domain. "
        "Sampled once per query port from the observed io_violationMmask vector; independent OR-match model compares all 112 bits."
    ),
)


MATCH_SLOTS = CoverGroupDef(
    "lqmask.match_slots",
    points=(
        CoverPointDef(
            "query_port",
            {"port0": Bin.values(0), "port1": Bin.values(1)},
            description="C-MATCH/C-PORTS: query port 0 or 1",
        ),
        CoverPointDef(
            "slot",
            _slot_bins(),
            description="C-MATCH: every slot participates in a hit and a miss comparison",
        ),
        CoverPointDef(
            "slot_hit",
            {"miss": Bin.values("miss"), "hit": Bin.values("hit")},
            description="C-MATCH/M-EMPTY-SINGLE-MULTI: per-slot miss and hit result domains",
        ),
    ),
    crosses=(
        CrossDef(
            "slot_x_hit",
            ("slot", "slot_hit"),
            description="C-MATCH/M-EMPTY-SINGLE-MULTI: all 56 slots each observed hit and miss",
        ),
        CrossDef(
            "port_x_slot",
            ("query_port", "slot"),
            description="C-PORTS/P-QUERY-CROSS: each query port checked across all 56 output bits",
        ),
    ),
    description=(
        "G-MATCH / M-MATCH / C-MATCH / C-PORTS: per-slot 56-bit output coverage for both query ports. "
        "Sampled per slot from the real observed 56-bit output vector after full-pool initialization."
    ),
)


PORTS_INDEPENDENCE = CoverGroupDef(
    "lqmask.port_independence",
    points=(
        CoverPointDef(
            "query_port",
            {"port0": Bin.values(0), "port1": Bin.values(1)},
            description="C-PORTS/M-PORTS: each query port is compared in the same cycle",
        ),
        CoverPointDef(
            "query_pair_pattern",
            {
                "same_mask": Bin.values("same_mask"),
                "different_nonzero": Bin.values("different_nonzero"),
                "one_zero_other_full": Bin.values("one_zero_other_full"),
                "zero_other_nonzero": Bin.values("zero_other_nonzero"),
                "swapped_from_previous": Bin.values("swapped_from_previous"),
            },
            description="C-PORTS/P-QUERY-INDEP/P-QUERY-CROSS: dual-query mask relationships and adjacent-cycle swap",
        ),
    ),
    crosses=(
        CrossDef(
            "port_x_pattern",
            ("query_port", "query_pair_pattern"),
            description="C-PORTS/P-QUERY-INDEP: both query ports observed across all dual-query patterns",
        ),
    ),
    description=(
        "G-PORTS / M-PORTS / C-PORTS: independent dual query ports. Sampled once per cycle "
        "for both query ports from the real io_violationMdata_0/1 masks and previous-cycle pair; write-port full-slot coverage is in lqmask.write_route."
    ),
)


BYTE_BITS = CoverGroupDef(
    "lqmask.byte_bits",
    points=(
        CoverPointDef(
            "query_port",
            {"port0": Bin.values(0), "port1": Bin.values(1)},
            description="C-BYTES/B-SINGLE-BIT-SWEEP: both query ports exercise every byte bit",
        ),
        CoverPointDef(
            "byte_bit",
            _bit_bins(),
            description="C-BYTES/M-BYTES: 16 byte-mask bit positions b=0..15 (bit b = byte b)",
        ),
        CoverPointDef(
            "bit_result",
            {"miss": Bin.values("miss"), "hit": Bin.values("hit")},
            description="C-BYTES/B-SINGLE-BIT-SWEEP: per-byte-bit hit and miss result domains",
        ),
    ),
    crosses=(
        CrossDef(
            "byte_bit_x_result",
            ("byte_bit", "bit_result"),
            description="C-BYTES/B-SINGLE-BIT-SWEEP: all 16 byte bits each observed hit and miss",
        ),
        CrossDef(
            "port_x_byte_bit",
            ("query_port", "byte_bit"),
            description="C-BYTES/B-SINGLE-BIT-SWEEP: both query ports cover all 16 byte bits",
        ),
    ),
    description=(
        "G-BYTES / M-BYTES / C-BYTES: per-byte-bit hit/miss coverage including high/low byte bits. "
        "Sampled for each known slot and each query mask bit that is set, from real query and stored slot snapshots."
    ),
)


BYTE_CLASSES = CoverGroupDef(
    "lqmask.byte_classes",
    points=(
        CoverPointDef(
            "query_port",
            {"port0": Bin.values(0), "port1": Bin.values(1)},
            description="C-BYTES: query port 0 or 1",
        ),
        CoverPointDef(
            "intersect_class",
            {
                "zero_query": Bin.values("zero_query"),
                "zero_stored": Bin.values("zero_stored"),
                "disjoint": Bin.values("disjoint"),
                "partial_overlap": Bin.values("partial_overlap"),
                "query_contains_stored": Bin.values("query_contains_stored"),
                "stored_contains_query": Bin.values("stored_contains_query"),
                "equal_nonzero": Bin.values("equal_nonzero"),
            },
            description="C-BYTES/B-ZERO-DISJOINT: zero/disjoint/partial/containment/equal intersection classes",
        ),
        CoverPointDef(
            "byte_region",
            {
                "none": Bin.values("none"),
                "low_byte_only": Bin.values("low_byte_only"),
                "high_byte_only": Bin.values("high_byte_only"),
                "both_bytes": Bin.values("both_bytes"),
            },
            description="C-BYTES: query mask covers low byte, high byte, both or none",
        ),
        CoverPointDef(
            "multi_slot_pattern",
            {
                "none": Bin.values("none"),
                "single_slot": Bin.values("single_slot"),
                "same_bank_multi": Bin.values("same_bank_multi"),
                "cross_bank_multi": Bin.values("cross_bank_multi"),
            },
            description="C-BYTES/B-MULTI-SLOT: single/multi-slot parallel hit patterns across banks",
        ),
    ),
    crosses=(
        CrossDef(
            "port_x_intersect",
            ("query_port", "intersect_class"),
            description="C-BYTES/B-ZERO-DISJOINT: both query ports observe every intersection class",
        ),
    ),
    description=(
        "G-BYTES / M-BYTES / C-BYTES: 16-bit byte-mask intersection classes, low/high byte regions "
        "and multi-slot parallelism. Sampled per known slot and per query port from real observed query outputs."
    ),
)


SLOT_REUSE = CoverGroupDef(
    "lqmask.slot_reuse",
    points=(
        CoverPointDef(
            "reuse_pattern",
            {
                "initial_write": Bin.values("initial_write"),
                "consecutive_same_slot_same_port": Bin.values("consecutive_same_slot_same_port"),
                "consecutive_same_slot_cross_port": Bin.values("consecutive_same_slot_cross_port"),
                "multi_port_same_cycle": Bin.values("multi_port_same_cycle"),
                "cross_bank_interleave": Bin.values("cross_bank_interleave"),
                "old_slot_rewrite_after_interleave": Bin.values("old_slot_rewrite_after_interleave"),
            },
            description="C-REUSE/R-SAME-SLOT-CONSEC/R-CROSS-BANK/R-CONCURRENT-PORTS/R-RANDOM: overwrite and interleave histories",
        ),
        CoverPointDef(
            "overwrite_depth",
            {
                "first_write": Bin.values("first_write"),
                "second_consecutive": Bin.values("second_consecutive"),
                "third_plus": Bin.values("third_plus"),
            },
            description="C-REUSE/R-SAME-SLOT-CONSEC: consecutive-cycle overwrite depth on a slot",
        ),
    ),
    description=(
        "G-REUSE / M-REUSE / C-REUSE: slot rewrite and interleave history. Sampled from the "
        "monitor's write-port history at each enabled write; every write must be verified through actual query outputs before counting as complete."
    ),
)


#: Auxiliary capture=False self-check group for local sampling assertions.
#: It is never registered in the official functional coverage JSON.
SAMPLING_SELFTEST = CoverGroupDef(
    "lqmask.sampling_selftest",
    points=(
        CoverPointDef(
            "write_shape",
            {
                "single": Bin.values("single"),
                "same_bank_multi": Bin.values("same_bank_multi"),
                "cross_bank_multi": Bin.values("cross_bank_multi"),
            },
            description="Auxiliary selftest: local capture=False sampling of write shape",
        ),
    ),
    description="Auxiliary capture=False coverage self-check group; not part of official DUT functional coverage.",
)


ALL_GROUP_DEFS: Tuple[CoverGroupDef, ...] = (
    WRITE_ROUTE,
    TIMING_EDGES,
    TIMING_PIPELINE,
    HOLD_GATING,
    MATCH_SET,
    MATCH_SLOTS,
    PORTS_INDEPENDENCE,
    BYTE_BITS,
    BYTE_CLASSES,
    SLOT_REUSE,
)


def instantiate_selftest_group():
    """Create a capture=False auxiliary group for local sampling assertions."""
    return SAMPLING_SELFTEST.instantiate("lqmask.sampling_selftest", capture=False)


# ---------------------------------------------------------------------------
# Stateful sampling facade used by the transaction monitor
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class WritePortObservation:
    """One legal enabled write port observation at a rising edge."""

    port: int
    slot: int
    data: int = 0


class LqMaskCoverage:
    """Instantiate all active functional coverage groups and sample snapshots.

    A new instance is created per test/execution so Toffee registers the
    capture=True groups in the current managed coverage transaction.  Call
    `sample_write_cycle` once per cycle with the enabled write ports (empty
    for idle cycles), and the query/hold/timing helpers with the monitor's
    real port snapshots.
    """

    def __init__(self, *, capture: bool = True):
        if type(capture) is not bool:
            raise TypeError("capture must be a bool")
        self.capture = capture
        self.write_route = WRITE_ROUTE.instantiate("lqmask.write_route", capture=capture)
        self.timing_edges = TIMING_EDGES.instantiate("lqmask.timing_edges", capture=capture)
        self.timing_pipeline = TIMING_PIPELINE.instantiate("lqmask.timing_pipeline", capture=capture)
        self.hold_gating = HOLD_GATING.instantiate("lqmask.hold_gating", capture=capture)
        self.match_set = MATCH_SET.instantiate("lqmask.match_set", capture=capture)
        self.match_slots = MATCH_SLOTS.instantiate("lqmask.match_slots", capture=capture)
        self.port_independence = PORTS_INDEPENDENCE.instantiate("lqmask.port_independence", capture=capture)
        self.byte_bits = BYTE_BITS.instantiate("lqmask.byte_bits", capture=capture)
        self.byte_classes = BYTE_CLASSES.instantiate("lqmask.byte_classes", capture=capture)
        self.slot_reuse = SLOT_REUSE.instantiate("lqmask.slot_reuse", capture=capture)
        self._prev_writes: Tuple[Tuple[int, int], ...] = ()
        self._ever_written: set[int] = set()
        self._consecutive: Dict[int, int] = {}
        self._prev_query_pair: Optional[Tuple[int, int]] = None
        self._prev_query_mask: Optional[int] = None

    @property
    def groups(self) -> Tuple[object, ...]:
        """Return the instantiated official groups in definition order."""
        return (
            self.write_route,
            self.timing_edges,
            self.timing_pipeline,
            self.hold_gating,
            self.match_set,
            self.match_slots,
            self.port_independence,
            self.byte_bits,
            self.byte_classes,
            self.slot_reuse,
        )

    def reset_history(self) -> None:
        """Clear monitor-side history used only for coverage classification."""
        self._prev_writes = ()
        self._ever_written = set()
        self._consecutive = {}
        self._prev_query_pair = None
        self._prev_query_mask = None

    # -- write / reuse -----------------------------------------------------

    def sample_write_cycle(self, enabled_writes: Iterable[WritePortObservation | Tuple[int, int]]) -> None:
        """Sample one rising-edge write cycle from legal enabled write ports.

        Disabled ports must not be included.  Passing an empty iterable marks an
        idle cycle and resets consecutive-overwrite history.
        """
        entries = []
        for item in enabled_writes:
            if isinstance(item, WritePortObservation):
                port, slot = item.port, item.slot
            else:
                port, slot = item
            if not isinstance(port, int) or not 0 <= port < NUM_WRITE_PORTS:
                raise ValueError(f"illegal write port {port!r}")
            bank_of(slot)
            entries.append((port, slot))
        if len(entries) > NUM_WRITE_PORTS:
            raise ValueError("at most 3 write ports may be enabled per cycle")
        if len({port for port, _ in entries}) != len(entries):
            raise ValueError("duplicate enabled write port")
        if len({slot for _, slot in entries}) != len(entries):
            raise ValueError("illegal domain: same-cycle duplicate write address")

        if not entries:
            self._prev_writes = ()
            self._consecutive = {}
            return

        shape = classify_write_shape([slot for _, slot in entries])
        prev_slots = {slot for _, slot in self._prev_writes}
        prev_port_by_slot = {slot: port for port, slot in self._prev_writes}
        prev_banks = {bank_of(slot) for _, slot in self._prev_writes}

        for port, slot in entries:
            # WRITE route coverage (per enabled port)
            self.write_route.sample({
                "write_port": port,
                "slot": slot,
                "bank": bank_of(slot),
                "slot_role": slot_role(slot),
                "write_shape": shape,
            })

            # REUSE history classification before updating state
            consecutive = self._consecutive.get(slot, 0) + 1 if slot in prev_slots else 1
            if slot in prev_slots and prev_port_by_slot[slot] == port:
                pattern = "consecutive_same_slot_same_port"
            elif slot in prev_slots and prev_port_by_slot[slot] != port:
                pattern = "consecutive_same_slot_cross_port"
            elif len(entries) > 1:
                pattern = "multi_port_same_cycle"
            elif slot in self._ever_written:
                pattern = "old_slot_rewrite_after_interleave"
            elif prev_banks and bank_of(slot) not in prev_banks:
                pattern = "cross_bank_interleave"
            else:
                pattern = "initial_write"
            self.slot_reuse.sample({
                "reuse_pattern": pattern,
                "overwrite_depth": classify_overwrite_depth(consecutive),
            })

        new_consecutive: Dict[int, int] = {}
        for port, slot in entries:
            consecutive = self._consecutive.get(slot, 0) + 1 if slot in prev_slots else 1
            new_consecutive[slot] = consecutive
        self._prev_writes = tuple(entries)
        self._ever_written.update(slot for _, slot in entries)
        self._consecutive = new_consecutive

    # -- timing ------------------------------------------------------------

    def sample_timing_edges(self, phase: str, transition: str) -> None:
        """Sample a T-EDGE-PAIR window and key transition classification."""
        if phase not in {"N_pre", "N_post", "N1_pre", "N1_post"}:
            raise ValueError(f"unknown timing phase {phase!r}")
        if transition not in {"old_hit_to_new_miss", "old_miss_to_new_hit"}:
            raise ValueError(f"unknown key transition {transition!r}")
        self.timing_edges.sample({"timing_phase": phase, "key_transition": transition})

    def sample_timing_pipeline(
        self,
        pending_count: int,
        query_mask: int,
        prev_query_mask: Optional[int] = None,
    ) -> None:
        """Sample pipeline state and combinational query propagation."""
        if pending_count < 0:
            raise ValueError("pending_count must be non-negative")
        if pending_count == 0:
            state = "drained" if self._ever_written else "empty"
        elif pending_count == 1:
            state = "one_pending"
        else:
            state = "multi_pending"
        mask = int(query_mask) & FULL_MASK
        previous = self._prev_query_mask if prev_query_mask is None else int(prev_query_mask) & FULL_MASK
        change = "stable" if previous is not None and mask == previous else "changed"
        self.timing_pipeline.sample({
            "pipeline_state": state,
            "query_mask_class": classify_query_mask(mask),
            "query_mask_change": change,
        })
        self._prev_query_mask = mask

    # -- hold --------------------------------------------------------------

    def sample_hold_cycle(
        self,
        enabled_writes: Iterable[Tuple[int, int]],
        disabled_entries: Iterable[Tuple[int, int, int]],
        *,
        in_flight_present: bool,
    ) -> None:
        """Sample hold gating for a cycle with at least one disabled write port.

        `disabled_entries` contains (port, addr, data) for disabled ports only.
        All-enabled cycles are not hold observations and are ignored.
        """
        enabled = list(enabled_writes)
        disabled = list(disabled_entries)
        if not disabled:
            return
        pattern = "all_disabled" if not enabled else "partially_enabled"
        in_flight = "present" if in_flight_present else "none"
        for port, addr, data in disabled:
            if not isinstance(port, int) or not 0 <= port < NUM_WRITE_PORTS:
                raise ValueError(f"illegal write port {port!r}")
            self.hold_gating.sample({
                "hold_pattern": pattern,
                "in_flight": in_flight,
                "poison_addr_class": classify_poison_addr(addr, self._ever_written),
                "poison_data_class": classify_poison_data(data),
            })

    # -- match -------------------------------------------------------------

    def sample_match_set(self, port: int, hit_mask: int) -> None:
        """Sample candidate-set cardinality and bank span for one query port."""
        if port not in (0, 1):
            raise ValueError(f"illegal query port {port!r}")
        value = int(hit_mask) & SLOT_MASK
        count = value.bit_count()
        self.match_set.sample({
            "query_port": port,
            "hit_count": classify_hit_count(count),
            "hit_span": classify_hit_span(value),
        })

    def sample_match_slots(self, port: int, hit_mask: int) -> None:
        """Sample per-slot hit/miss results for one query port (56 bits)."""
        if port not in (0, 1):
            raise ValueError(f"illegal query port {port!r}")
        value = int(hit_mask) & SLOT_MASK
        for slot in range(NUM_SLOTS):
            self.match_slots.sample({
                "query_port": port,
                "slot": slot,
                "slot_hit": "hit" if (value >> slot) & 1 else "miss",
            })

    # -- ports -------------------------------------------------------------

    def sample_query_pair(self, mask0: int, mask1: int, prev_pair: Optional[Tuple[int, int]] = None) -> None:
        """Sample dual-query mask relationship for both query ports."""
        previous = self._prev_query_pair if prev_pair is None else prev_pair
        pattern = classify_query_pair(mask0, mask1, previous)
        for port in (0, 1):
            self.port_independence.sample({
                "query_port": port,
                "query_pair_pattern": pattern,
            })
        self._prev_query_pair = (int(mask0) & FULL_MASK, int(mask1) & FULL_MASK)

    # -- bytes -------------------------------------------------------------

    def sample_byte_bits(self, port: int, query_mask: int, known_slots: Mapping[int, int]) -> None:
        """Sample per-byte-bit hit/miss for query bits set in the real mask."""
        if port not in (0, 1):
            raise ValueError(f"illegal query port {port!r}")
        query = int(query_mask) & FULL_MASK
        if query == 0:
            return
        for slot, stored in known_slots.items():
            bank_of(slot)
            value = int(stored) & FULL_MASK
            for bit in range(MASK_WIDTH):
                if not (query >> bit) & 1:
                    continue
                self.byte_bits.sample({
                    "query_port": port,
                    "byte_bit": bit,
                    "bit_result": "hit" if (value >> bit) & 1 else "miss",
                })

    def sample_byte_classes(
        self,
        port: int,
        query_mask: int,
        known_slots: Mapping[int, int],
        hit_mask: Optional[int] = None,
    ) -> None:
        """Sample byte-intersection classes, byte regions and multi-slot patterns."""
        if port not in (0, 1):
            raise ValueError(f"illegal query port {port!r}")
        query = int(query_mask) & FULL_MASK
        region = classify_byte_region(query)
        if hit_mask is None:
            computed = 0
            for slot, stored in known_slots.items():
                if (int(stored) & query) != 0:
                    computed |= 1 << slot
            hit_value = computed
        else:
            hit_value = int(hit_mask) & SLOT_MASK
        pattern = classify_multi_slot(hit_value)
        if not known_slots:
            return
        for slot, stored in known_slots.items():
            bank_of(slot)
            self.byte_classes.sample({
                "query_port": port,
                "intersect_class": classify_intersect(query, stored),
                "byte_region": region,
                "multi_slot_pattern": pattern,
            })

    # -- convenience combined sampling ------------------------------------

    def sample_query_observation(
        self,
        port: int,
        query_mask: int,
        hit_mask: int,
        known_slots: Mapping[int, int],
    ) -> None:
        """Sample all query-side groups for one port's real snapshot."""
        self.sample_match_set(port, hit_mask)
        self.sample_match_slots(port, hit_mask)
        self.sample_byte_bits(port, query_mask, known_slots)
        self.sample_byte_classes(port, query_mask, known_slots, hit_mask)


__all__ = [
    "BANK_BOUNDARY_SLOTS",
    "CHECKPOINT_IDS",
    "CHECKPOINT_TO_GROUPS",
    "CHECKPOINT_TO_SAMPLING",
    "CHECKPOINT_TO_SCENARIOS",
    "CHECKPOINT_TRACEABILITY",
    "DEFERRED_CHECKPOINTS",
    "ALL_GROUP_DEFS",
    "LqMaskCoverage",
    "SAMPLING_SELFTEST",
    "WritePortObservation",
    "bank_of",
    "classify_byte_region",
    "classify_hit_count",
    "classify_hit_span",
    "classify_intersect",
    "classify_multi_slot",
    "classify_overwrite_depth",
    "classify_poison_addr",
    "classify_poison_data",
    "classify_query_mask",
    "classify_query_pair",
    "classify_write_shape",
    "instantiate_selftest_group",
    "slot_role",
]
