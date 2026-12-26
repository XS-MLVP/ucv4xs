"""Functional coverage model for the real BitMapFreeList_1 DUT.

This module defines declarative Toffee coverage groups, cover points, semantic
bins, and the sampling interfaces used by the environment and tests.

Traceability to the design specification
(ut_project/docs/spec/design/BitMapFreeList_1.md) and verification
specification (ut_project/docs/spec/verification/BitMapFreeList_1.md):

- G-RESET / R-RESET / C-RESET:
  reset_state (direct pin sampling) observes reset, io_freeBitmap,
  io_allocateCount, io_canAllocate_0..2 and io_allocateSlot_0..2.
- G-ALLOC / R-ALLOC-ORDER, R-ALLOC-PREFIX, R-ALLOC-IDLE /
  C-ALLOC-ORDER, C-ALLOC-PREFIX, C-ALLOC-IDLE:
  alloc_delivery (direct pin sampling) observes consumption count, the
  contiguous canAllocate prefix, and ordered slot identities; idle_hold
  (monitor snapshot sampling) classifies legal idle-hold causes and duration.
- G-REFILL / R-REFILL, R-REFILL-LATENCY / C-REFILL, C-REFILL-LATENCY:
  refill_selection and refill_latency (monitor snapshot sampling) observe
  candidate counts, slot regions, appended counts, and the four timing cases.
- G-CAPACITY / R-CAPACITY / C-CAPACITY:
  capacity_window (monitor snapshot sampling) observes window_count and the
  effective candidate prefix length min(window_count, 3).
- G-OWNERSHIP / R-OWNERSHIP, R-LEGAL-DOMAIN / C-OWNERSHIP, C-LEGAL-DOMAIN:
  ownership_invariants and legal_domain_guard (monitor snapshot sampling)
  observe delivery round/boundary/wrap invariants and input legality.
- G-SPEC-BASIS / R-SPEC-CONFLICT / C-SPEC-CONFLICT:
  spec_basis_aux is an auxiliary capture=False group used only for local
  document-vs-RTL basis reporting; it is not a functional pass bin.

The old-baseline behaviours (delayed reclaim channels, validCount, empty)
are not modeled here because the current BitMapFreeList_1 port list does not
contain them and the verification specification marks them out-of-domain.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Mapping

from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    CrossDef,
    Execution,
    RisingEdge,
)

SLOT_COUNT = 56
ALLOC_WIDTH = 3
WINDOW_SIZE = 6
ALL_FREE_BITMAP = (1 << SLOT_COUNT) - 1
RESERVED_ONLY_BITMAP = (1 << WINDOW_SIZE) - 1
ALL_ALLOCATED_BITMAP = 0

# Snapshot field value conventions (produced by the monitor / independent model
# in the same consumption path that performs the functional comparison):
#   idle_cause: 1 = full_window, 2 = no_refill_source
#   slot_region: 1 = low_only, 2 = high_only, 3 = noncontiguous_mixed
#   capacity_event: 1 = drain_to_zero, 2 = only_one_left, 3 = only_two_left,
#                   4 = release_one_recover, 5 = release_two_recover,
#                   6 = release_all_recover
#   latency_case: 1 = new_release_not_same_cycle, 2 = full_window_alloc3,
#                 3 = wc5_alloc1, 4 = wc4_two_slots
#   wrap_event: 1 = slot55_to_0, 2 = headptr_mod6_wrap
#   spec_basis_state: 0 = open_awaiting_owner
#   all legal_domain / ownership *_ok flags use 1 for true, 0 for false.

RESET_GROUP = CoverGroupDef(
    "reset_state",
    (
        CoverPointDef(
            "reset",
            {"asserted": Bin.values(1), "released": Bin.values(0)},
            description="C-RESET",
        ),
        CoverPointDef(
            "freeBitmap",
            {
                "reserved_only": Bin.values(RESERVED_ONLY_BITMAP),
                "all_free": Bin.values(ALL_FREE_BITMAP),
                "all_allocated": Bin.values(ALL_ALLOCATED_BITMAP),
            },
            description="C-RESET",
        ),
        CoverPointDef(
            "allocateCount",
            {
                "idle": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
            },
            description="C-RESET",
        ),
        CoverPointDef(
            "canAllocate_0",
            {"invalid": Bin.values(0), "valid": Bin.values(1)},
            description="C-RESET",
        ),
        CoverPointDef(
            "canAllocate_1",
            {"invalid": Bin.values(0), "valid": Bin.values(1)},
            description="C-RESET",
        ),
        CoverPointDef(
            "canAllocate_2",
            {"invalid": Bin.values(0), "valid": Bin.values(1)},
            description="C-RESET",
        ),
        CoverPointDef(
            "allocateSlot_0",
            {
                "initial_zero": Bin.values(0),
                "wrap_five": Bin.values(5),
                "wrap_six": Bin.values(6),
                "last_55": Bin.values(55),
            },
            description="C-RESET",
        ),
        CoverPointDef(
            "allocateSlot_1",
            {
                "initial_one": Bin.values(1),
                "wrap_six": Bin.values(6),
                "last_55": Bin.values(55),
            },
            description="C-RESET",
        ),
        CoverPointDef(
            "allocateSlot_2",
            {
                "initial_two": Bin.values(2),
                "wrap_seven": Bin.values(7),
                "last_55": Bin.values(55),
            },
            description="C-RESET",
        ),
    ),
    description="G-RESET R-RESET C-RESET reset rebuilds window/pointers/count/reservedMask and outputs initial prefix",
)

ALLOC_GROUP = CoverGroupDef(
    "alloc_delivery",
    (
        CoverPointDef(
            "allocateCount",
            {
                "idle": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
            },
            description="C-ALLOC-PREFIX C-ALLOC-ORDER C-ALLOC-IDLE",
        ),
        CoverPointDef(
            "canAllocate_0",
            {"invalid": Bin.values(0), "valid": Bin.values(1)},
            description="C-ALLOC-PREFIX",
        ),
        CoverPointDef(
            "canAllocate_1",
            {"invalid": Bin.values(0), "valid": Bin.values(1)},
            description="C-ALLOC-PREFIX",
        ),
        CoverPointDef(
            "canAllocate_2",
            {"invalid": Bin.values(0), "valid": Bin.values(1)},
            description="C-ALLOC-PREFIX",
        ),
        CoverPointDef(
            "allocateSlot_0",
            {
                "head_zero": Bin.values(0),
                "head_five": Bin.values(5),
                "head_six": Bin.values(6),
                "head_last": Bin.values(55),
            },
            description="C-ALLOC-ORDER",
        ),
        CoverPointDef(
            "allocateSlot_1",
            {
                "next_one": Bin.values(1),
                "next_six": Bin.values(6),
                "next_last": Bin.values(55),
            },
            description="C-ALLOC-ORDER",
        ),
        CoverPointDef(
            "allocateSlot_2",
            {
                "third_two": Bin.values(2),
                "third_seven": Bin.values(7),
                "third_last": Bin.values(55),
            },
            description="C-ALLOC-ORDER",
        ),
    ),
    crosses=(
        CrossDef(
            "can_prefix_pattern",
            ("canAllocate_0", "canAllocate_1", "canAllocate_2"),
            include=(
                ("invalid", "invalid", "invalid"),
                ("valid", "invalid", "invalid"),
                ("valid", "valid", "invalid"),
                ("valid", "valid", "valid"),
            ),
            description="C-ALLOC-PREFIX",
        ),
    ),
    description="G-ALLOC R-ALLOC-ORDER R-ALLOC-PREFIX R-ALLOC-IDLE C-ALLOC-ORDER C-ALLOC-PREFIX C-ALLOC-IDLE ordered prefix delivery and consumption",
)

IDLE_HOLD_GROUP = CoverGroupDef(
    "idle_hold",
    (
        CoverPointDef(
            "idle_cause",
            {
                "full_window": Bin.values(1),
                "no_refill_source": Bin.values(2),
            },
            description="C-ALLOC-IDLE",
        ),
        CoverPointDef(
            "hold_cycles",
            {
                "first_hold": Bin.values(1),
                "repeated_hold": Bin.range(2, 1000),
            },
            description="C-ALLOC-IDLE",
        ),
        CoverPointDef(
            "allocate_count",
            {"zero": Bin.values(0)},
            description="C-ALLOC-IDLE",
        ),
    ),
    crosses=(
        CrossDef(
            "idle_persistence",
            ("idle_cause", "hold_cycles"),
            description="C-ALLOC-IDLE",
        ),
    ),
    description="G-ALLOC R-ALLOC-IDLE C-ALLOC-IDLE no-consumption no-refill hold classification",
)

REFILL_GROUP = CoverGroupDef(
    "refill_selection",
    (
        CoverPointDef(
            "candidate_count",
            {
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "ge_four": Bin.values(4),
            },
            description="C-REFILL",
        ),
        CoverPointDef(
            "slot_region",
            {
                "low_only": Bin.values(1),
                "high_only": Bin.values(2),
                "noncontiguous_mixed": Bin.values(3),
            },
            description="C-REFILL",
        ),
        CoverPointDef(
            "appended_count",
            {
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
            },
            description="C-REFILL",
        ),
    ),
    description="G-REFILL R-REFILL C-REFILL ascending lowest-numbered unreserved free slots appended to window tail",
)

REFILL_LATENCY_GROUP = CoverGroupDef(
    "refill_latency",
    (
        CoverPointDef(
            "latency_case",
            {
                "new_release_not_same_cycle": Bin.values(1),
                "full_window_alloc3": Bin.values(2),
                "wc5_alloc1": Bin.values(3),
                "wc4_two_slots": Bin.values(4),
            },
            description="C-REFILL-LATENCY",
        ),
        CoverPointDef(
            "initial_window_count",
            {
                "zero": Bin.values(0),
                "four": Bin.values(4),
                "five": Bin.values(5),
                "six": Bin.values(6),
            },
            description="C-REFILL-LATENCY",
        ),
        CoverPointDef(
            "new_release_visible_same_cycle",
            {"no": Bin.values(0)},
            description="C-REFILL-LATENCY",
        ),
        CoverPointDef(
            "refill_eligible",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-REFILL-LATENCY",
        ),
    ),
    description="G-REFILL R-REFILL-LATENCY C-REFILL-LATENCY start-of-cycle qualification and one-cycle registered visibility",
)

CAPACITY_GROUP = CoverGroupDef(
    "capacity_window",
    (
        CoverPointDef(
            "window_count",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "four": Bin.values(4),
                "five": Bin.values(5),
                "six": Bin.values(6),
            },
            description="C-CAPACITY",
        ),
        CoverPointDef(
            "effective_candidates",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
            },
            description="C-CAPACITY",
        ),
        CoverPointDef(
            "capacity_event",
            {
                "drain_to_zero": Bin.values(1),
                "only_one_left": Bin.values(2),
                "only_two_left": Bin.values(3),
                "release_one_recover": Bin.values(4),
                "release_two_recover": Bin.values(5),
                "release_all_recover": Bin.values(6),
            },
            description="C-CAPACITY",
        ),
    ),
    crosses=(
        CrossDef(
            "window_effective_candidates",
            ("window_count", "effective_candidates"),
            include=(
                ("zero", "zero"),
                ("one", "one"),
                ("two", "two"),
                ("three", "three"),
                ("four", "three"),
                ("five", "three"),
                ("six", "three"),
            ),
            description="C-CAPACITY",
        ),
    ),
    description="G-CAPACITY R-CAPACITY C-CAPACITY 2W window capacity, saturation and drain/recovery boundaries",
)

OWNERSHIP_GROUP = CoverGroupDef(
    "ownership_invariants",
    (
        CoverPointDef(
            "round_index",
            {
                "round1": Bin.values(1),
                "round2": Bin.values(2),
            },
            description="C-OWNERSHIP",
        ),
        CoverPointDef(
            "slot_boundary",
            {
                "slot0": Bin.values(0),
                "slot5": Bin.values(5),
                "slot6": Bin.values(6),
                "slot55": Bin.values(55),
            },
            description="C-OWNERSHIP",
        ),
        CoverPointDef(
            "wrap_event",
            {
                "slot55_to_0": Bin.values(1),
                "headptr_mod6_wrap": Bin.values(2),
            },
            description="C-OWNERSHIP",
        ),
        CoverPointDef(
            "delivery_unique",
            {"unique_in_prefix": Bin.values(1)},
            description="C-OWNERSHIP",
        ),
        CoverPointDef(
            "in_flight_duplicate",
            {"none": Bin.values(0)},
            description="C-OWNERSHIP",
        ),
    ),
    crosses=(
        CrossDef(
            "ownership_round_boundary",
            ("round_index", "slot_boundary"),
            description="C-OWNERSHIP",
        ),
    ),
    description="G-OWNERSHIP R-OWNERSHIP C-OWNERSHIP unique delivery, reserved-set consistency and multi-round slot reuse",
)

LEGAL_DOMAIN_GROUP = CoverGroupDef(
    "legal_domain_guard",
    (
        CoverPointDef(
            "legal_domain_ok",
            {"legal": Bin.values(1)},
            description="C-LEGAL-DOMAIN",
        ),
        CoverPointDef(
            "allocate_count_legal",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
            },
            description="C-LEGAL-DOMAIN",
        ),
        CoverPointDef(
            "freebitmap_state",
            {
                "all_free": Bin.values(ALL_FREE_BITMAP),
                "reserved_only": Bin.values(RESERVED_ONLY_BITMAP),
                "all_allocated": Bin.values(ALL_ALLOCATED_BITMAP),
            },
            description="C-LEGAL-DOMAIN",
        ),
        CoverPointDef(
            "reserved_bits_retained",
            {"ok": Bin.values(1)},
            description="C-LEGAL-DOMAIN",
        ),
    ),
    description="G-OWNERSHIP R-LEGAL-DOMAIN C-LEGAL-DOMAIN producer-domain legality for freeBitmap and allocateCount",
)

SPEC_BASIS_AUX_GROUP = CoverGroupDef(
    "spec_basis_aux",
    (
        CoverPointDef(
            "spec_basis_state",
            {"open_awaiting_owner": Bin.values(0)},
            description="C-SPEC-CONFLICT",
        ),
    ),
    description="G-SPEC-BASIS R-SPEC-CONFLICT C-SPEC-CONFLICT auxiliary local basis report, not a functional pass bin",
)

FORMAL_GROUP_DEFS = (
    RESET_GROUP,
    ALLOC_GROUP,
    IDLE_HOLD_GROUP,
    REFILL_GROUP,
    REFILL_LATENCY_GROUP,
    CAPACITY_GROUP,
    OWNERSHIP_GROUP,
    LEGAL_DOMAIN_GROUP,
)

AUX_GROUP_DEFS = (SPEC_BASIS_AUX_GROUP,)

ALL_GROUP_DEFS = FORMAL_GROUP_DEFS + AUX_GROUP_DEFS

DIRECT_PIN_GROUPS = (RESET_GROUP, ALLOC_GROUP)
SNAPSHOT_GROUPS = (
    IDLE_HOLD_GROUP,
    REFILL_GROUP,
    REFILL_LATENCY_GROUP,
    CAPACITY_GROUP,
    OWNERSHIP_GROUP,
    LEGAL_DOMAIN_GROUP,
)

DIRECT_FIELD_MAP = {
    "reset_state": (
        "reset",
        "freeBitmap",
        "allocateCount",
        "canAllocate_0",
        "canAllocate_1",
        "canAllocate_2",
        "allocateSlot_0",
        "allocateSlot_1",
        "allocateSlot_2",
    ),
    "alloc_delivery": (
        "allocateCount",
        "canAllocate_0",
        "canAllocate_1",
        "canAllocate_2",
        "allocateSlot_0",
        "allocateSlot_1",
        "allocateSlot_2",
    ),
}

SNAPSHOT_FIELD_MAP = {
    "idle_hold": ("idle_cause", "hold_cycles", "allocate_count"),
    "refill_selection": ("candidate_count", "slot_region", "appended_count"),
    "refill_latency": (
        "latency_case",
        "initial_window_count",
        "new_release_visible_same_cycle",
        "refill_eligible",
    ),
    "capacity_window": ("window_count", "effective_candidates", "capacity_event"),
    "ownership_invariants": (
        "round_index",
        "slot_boundary",
        "wrap_event",
        "delivery_unique",
        "in_flight_duplicate",
    ),
    "legal_domain_guard": (
        "legal_domain_ok",
        "allocate_count_legal",
        "freebitmap_state",
        "reserved_bits_retained",
    ),
    "spec_basis_aux": ("spec_basis_state",),
}

# Scenario -> checkpoint mapping from the verification specification.
# Active scenarios must resolve to a formal coverage group; deferred and
# out-of-domain scenarios remain traceable to the auxiliary spec-basis group.
SCENARIO_CHECKPOINT_MAP = {
    "S-RESET-BASIC": "C-RESET",
    "S-RESET-MID": "C-RESET",
    "S-ALLOC-ORDER-SEQ": "C-ALLOC-ORDER",
    "S-ALLOC-ORDER-TIMING": "C-ALLOC-ORDER",
    "S-PREFIX-EDGE": "C-ALLOC-PREFIX",
    "S-IDLE-HOLD": "C-ALLOC-IDLE",
    "S-REFILL-ORDER": "C-REFILL",
    "S-REFILL-LATENCY": "C-REFILL-LATENCY",
    "S-CAPACITY-DRAIN": "C-CAPACITY",
    "S-OWNERSHIP-ROUNDS": "C-OWNERSHIP",
    "S-LEGAL-DOMAIN-GUARD": "C-LEGAL-DOMAIN",
    "S-ILLEGAL-PROBE-EXCLUDED": "C-LEGAL-DOMAIN",
    "S-SPEC-CONFLICT-DEFERRED": "C-SPEC-CONFLICT",
    "S-OLD-BASELINE-OOD": "C-SPEC-CONFLICT",
}

CHECKPOINT_GROUP_MAP = {
    "C-RESET": ("reset_state",),
    "C-ALLOC-ORDER": ("alloc_delivery",),
    "C-ALLOC-PREFIX": ("alloc_delivery",),
    "C-ALLOC-IDLE": ("alloc_delivery", "idle_hold"),
    "C-REFILL": ("refill_selection",),
    "C-REFILL-LATENCY": ("refill_latency",),
    "C-CAPACITY": ("capacity_window",),
    "C-OWNERSHIP": ("ownership_invariants",),
    "C-LEGAL-DOMAIN": ("legal_domain_guard",),
    "C-SPEC-CONFLICT": ("spec_basis_aux",),
}

# Per-group traceability: legal stimulus entry, sampling phase, valid
# condition and comparison location.  These entries document the intended
# environment/test wiring; they do not claim that a comparison has executed.
GROUP_TRACEABILITY = {
    "reset_state": {
        "behavior_group": "G-RESET",
        "requirements": ("R-RESET",),
        "checkpoints": ("C-RESET",),
        "scenarios": ("S-RESET-BASIC", "S-RESET-MID"),
        "legal_stimulus": "env reset API; legal reset freeBitmap 0x3F or all-free, allocateCount=0",
        "sampling_phase": "RisingEdge(clock) direct pin bind",
        "valid_condition": "reset asserted/released; compare valid canAllocate prefix and valid allocateSlot ranks",
        "comparison_location": "env/checker.py independent reset/window model (later stage)",
        "goal_weight": "goal=100 default, weight=1, no ignore bins",
    },
    "alloc_delivery": {
        "behavior_group": "G-ALLOC",
        "requirements": ("R-ALLOC-ORDER", "R-ALLOC-PREFIX", "R-ALLOC-IDLE"),
        "checkpoints": ("C-ALLOC-ORDER", "C-ALLOC-PREFIX", "C-ALLOC-IDLE"),
        "scenarios": (
            "S-ALLOC-ORDER-SEQ",
            "S-ALLOC-ORDER-TIMING",
            "S-PREFIX-EDGE",
            "S-IDLE-HOLD",
        ),
        "legal_stimulus": "env allocate API; allocateCount 0..min(windowCount,3) from producer legal domain",
        "sampling_phase": "RisingEdge(clock) direct pin bind",
        "valid_condition": "only canAllocate=1 ranks compare slot identity; canAllocate=0 slots are don't-care",
        "comparison_location": "env/checker.py independent window/FIFO model (later stage)",
        "goal_weight": "goal=100 default, weight=1, cross restricted by include to legal prefixes",
    },
    "idle_hold": {
        "behavior_group": "G-ALLOC",
        "requirements": ("R-ALLOC-IDLE",),
        "checkpoints": ("C-ALLOC-IDLE",),
        "scenarios": ("S-IDLE-HOLD",),
        "legal_stimulus": "allocateCount=0 with full window or no unreserved free source",
        "sampling_phase": "monitor snapshot captured on the same rising-edge consumption path",
        "valid_condition": "start-of-cycle windowCount/refillBitmap prove no consumption and no refill",
        "comparison_location": "env/checker.py independent window model (later stage)",
        "goal_weight": "goal=100 default, weight=1, no ignore bins",
    },
    "refill_selection": {
        "behavior_group": "G-REFILL",
        "requirements": ("R-REFILL",),
        "checkpoints": ("C-REFILL",),
        "scenarios": ("S-REFILL-ORDER",),
        "legal_stimulus": "env release API with 1/2/3/>=4 low/high/noncontiguous free slots and window space",
        "sampling_phase": "monitor snapshot captured after input stable and before/after rising edge",
        "valid_condition": "freeBitmap consistent with ownership history; reserved slots remain 1",
        "comparison_location": "env/checker.py independent set/FIFO window model (later stage)",
        "goal_weight": "goal=100 default, weight=1, no ignore bins",
    },
    "refill_latency": {
        "behavior_group": "G-REFILL",
        "requirements": ("R-REFILL-LATENCY",),
        "checkpoints": ("C-REFILL-LATENCY",),
        "scenarios": ("S-REFILL-LATENCY",),
        "legal_stimulus": "four targeted timing cases (a new release, b full window, c wc=5, d wc=4)",
        "sampling_phase": "input-stable snapshot plus post-edge and next-cycle monitor snapshots",
        "valid_condition": "start-of-cycle windowCount qualifies refill; new release not visible same cycle",
        "comparison_location": "env/checker.py independent timing/window model (later stage)",
        "goal_weight": "goal=100 default, weight=1, no ignore bins",
    },
    "capacity_window": {
        "behavior_group": "G-CAPACITY",
        "requirements": ("R-CAPACITY",),
        "checkpoints": ("C-CAPACITY",),
        "scenarios": ("S-CAPACITY-DRAIN", "S-PREFIX-EDGE"),
        "legal_stimulus": "drain all 56 slots, keep 1/2, release 1/2/all and reallocate",
        "sampling_phase": "monitor snapshot on the same rising-edge consumption path",
        "valid_condition": "effective candidates = min(windowCount,3); canAllocate=000 at true exhaustion",
        "comparison_location": "env/checker.py independent occupancy/window model (later stage)",
        "goal_weight": "goal=100 default, weight=1, cross restricted by include to legal pairs",
    },
    "ownership_invariants": {
        "behavior_group": "G-OWNERSHIP",
        "requirements": ("R-OWNERSHIP",),
        "checkpoints": ("C-OWNERSHIP",),
        "scenarios": ("S-OWNERSHIP-ROUNDS",),
        "legal_stimulus": "at least two full 56-slot interleaved allocate/release rounds with wrap boundaries",
        "sampling_phase": "monitor snapshot on the same rising-edge consumption path",
        "valid_condition": "delivered slot is free, unreserved, in 0..55 and unique in the in-flight set",
        "comparison_location": "env/checker.py independent ownership ledger (later stage)",
        "goal_weight": "goal=100 default, weight=1, no ignore bins",
    },
    "legal_domain_guard": {
        "behavior_group": "G-OWNERSHIP",
        "requirements": ("R-LEGAL-DOMAIN",),
        "checkpoints": ("C-LEGAL-DOMAIN",),
        "scenarios": ("S-LEGAL-DOMAIN-GUARD",),
        "legal_stimulus": "producer-domain generated freeBitmap and allocateCount for every active scenario",
        "sampling_phase": "input-stable monitor snapshot before the rising edge",
        "valid_condition": "reserved bits retained, allocated bits zero, allocateCount <= PopCount(canAllocate)",
        "comparison_location": "env/checker.py legal-domain assertion and model input audit (later stage)",
        "goal_weight": "goal=100 default, weight=1, no ignore bins",
    },
    "spec_basis_aux": {
        "behavior_group": "G-SPEC-BASIS",
        "requirements": ("R-SPEC-CONFLICT",),
        "checkpoints": ("C-SPEC-CONFLICT",),
        "scenarios": ("S-SPEC-CONFLICT-DEFERRED", "S-OLD-BASELINE-OOD"),
        "legal_stimulus": "no functional pass sample; local document-vs-RTL basis report only",
        "sampling_phase": "local auxiliary report() only; capture=False",
        "valid_condition": "open until design owner provides an approved matching specification",
        "comparison_location": "local auxiliary report and consistency check only",
        "goal_weight": "auxiliary capture=False; excluded from formal functional coverage JSON",
    },
}

CHECKPOINT_RE = re.compile(r"C-[A-Z0-9_-]+")
SCENARIO_RE = re.compile(r"S-[A-Z0-9_-]+")
BEHAVIOR_RE = re.compile(r"G-[A-Z0-9_-]+")
REQUIREMENT_RE = re.compile(r"R-[A-Z0-9_-]+")


def _get_pin(source: Any, name: str) -> Any:
    if isinstance(source, Mapping):
        return source[name]
    return getattr(source, name)


def _definition_checkpoint_ids(definition: CoverGroupDef) -> set[str]:
    data = definition.to_dict()
    found: set[str] = set()
    for point in data.get("points", ()):
        found.update(CHECKPOINT_RE.findall(point.get("description", "")))
    for cross in data.get("crosses", ()):
        found.update(CHECKPOINT_RE.findall(cross.get("description", "")))
    return found


def _definition_group_ids(definition: CoverGroupDef) -> set[str]:
    return set(BEHAVIOR_RE.findall(definition.description or ""))


def _definition_requirement_ids(definition: CoverGroupDef) -> set[str]:
    return set(REQUIREMENT_RE.findall(definition.description or ""))


def all_group_names() -> set[str]:
    return {definition.name for definition in ALL_GROUP_DEFS}


def formal_group_names() -> set[str]:
    return {definition.name for definition in FORMAL_GROUP_DEFS}


class CoverageSet:
    """Instantiated formal and auxiliary coverage groups plus sampling helpers."""

    def __init__(self, run_id: str | None = None):
        self.run_id = run_id
        self.formal: dict[str, Any] = {}
        for definition in FORMAL_GROUP_DEFS:
            instance = definition.instantiate(
                f"bitmapfreelist_1.{definition.name}",
                run_id=run_id,
                capture=True,
            )
            self.formal[definition.name] = instance
        self.aux: dict[str, Any] = {}
        for definition in AUX_GROUP_DEFS:
            instance = definition.instantiate(
                f"bitmapfreelist_1.{definition.name}",
                run_id=run_id,
                capture=False,
            )
            self.aux[definition.name] = instance

    def bind_direct(self, source: Any) -> "CoverageSet":
        """Bind direct-pin groups on the rising edge of the real DUT clock."""
        trigger = RisingEdge(_get_pin(source, "clock"))
        for definition in DIRECT_PIN_GROUPS:
            fields = {
                name: _get_pin(source, name)
                for name in DIRECT_FIELD_MAP[definition.name]
            }
            self.formal[definition.name].bind(
                trigger=trigger,
                fields=fields,
                strategy="auto",
            )
        return self

    def execution(self, backend: Any) -> Execution:
        """Register all formal groups with the single Execution instance."""
        return Execution(backend, coverage=list(self.formal.values()))

    def sample(self, group_name: str, snapshot: Mapping[str, Any]) -> Any:
        """Sample one formal snapshot-derived group from a real monitor snapshot."""
        if group_name not in SNAPSHOT_FIELD_MAP:
            raise KeyError(f"unknown snapshot coverage group: {group_name}")
        required = SNAPSHOT_FIELD_MAP[group_name]
        missing = [name for name in required if name not in snapshot]
        if missing:
            raise KeyError(
                f"snapshot for {group_name} missing fields: {', '.join(missing)}"
            )
        return self.formal[group_name].sample(dict(snapshot))

    def sample_aux(self, group_name: str, snapshot: Mapping[str, Any]) -> Any:
        """Sample an auxiliary capture=False group for local assertions only."""
        if group_name not in self.aux:
            raise KeyError(f"unknown auxiliary coverage group: {group_name}")
        required = SNAPSHOT_FIELD_MAP[group_name]
        missing = [name for name in required if name not in snapshot]
        if missing:
            raise KeyError(
                f"snapshot for {group_name} missing fields: {', '.join(missing)}"
            )
        return self.aux[group_name].sample(dict(snapshot))

    def report(self) -> dict[str, Any]:
        return {
            "formal": {
                name: group.report() for name, group in self.formal.items()
            },
            "aux": {name: group.report() for name, group in self.aux.items()},
        }


def create_coverage_set(run_id: str | None = None) -> CoverageSet:
    return CoverageSet(run_id=run_id)


def build_coverage_execution(
    backend: Any,
    dut_or_pins: Any,
    *,
    run_id: str | None = None,
) -> tuple[Execution, CoverageSet]:
    """Build the single Execution owning direct-pin and snapshot coverage groups."""
    coverage = create_coverage_set(run_id=run_id)
    coverage.bind_direct(dut_or_pins)
    return coverage.execution(backend), coverage


def _extract_spec_contracts(
    design_spec: Path,
    verification_spec: Path,
) -> dict[str, Any]:
    design_text = design_spec.read_text(encoding="utf-8")
    verification_text = verification_spec.read_text(encoding="utf-8")

    checkpoint_ids = set(
        re.findall(r"^\s*-\s*id:\s*(C-[A-Za-z0-9_-]+)\s*$", design_text, re.M)
    )
    requirement_ids = set(
        re.findall(r"^\s*-\s*id:\s*(R-[A-Za-z0-9_-]+)\s*$", design_text, re.M)
    )
    behavior_ids = set(
        re.findall(r"^\s*-\s*id:\s*(G-[A-Za-z0-9_-]+)\s*$", design_text, re.M)
    )
    checkpoint_requirement = dict(
        re.findall(
            r"-\s*id:\s*(C-[A-Za-z0-9_-]+)\s*\n\s*requirement:\s*(R-[A-Za-z0-9_-]+)",
            design_text,
        )
    )
    scenario_requirement = dict(
        re.findall(
            r"-\s*id:\s*(S-[A-Za-z0-9_-]+)\s*\n\s*requirement:\s*(R-[A-Za-z0-9_-]+)",
            verification_text,
        )
    )
    active_scenarios = set(
        re.findall(
            r"-\s*id:\s*(S-[A-Za-z0-9_-]+)\s*\n\s*requirement:\s*R-[A-Za-z0-9_-]+"
            r"\s*\n\s*stimulus:.*?\n\s*expected:.*?\n\s*oracle:.*?\n\s*completion:.*?"
            r"\n\s*status:\s*active\b",
            verification_text,
            re.S,
        )
    )
    all_scenarios = set(
        re.findall(r"^\s*-\s*id:\s*(S-[A-Za-z0-9_-]+)\s*$", verification_text, re.M)
    )
    all_scenarios.update(
        re.findall(
            r"^\s*-\s*scenario:\s*(S-[A-Za-z0-9_-]+)\s*$", verification_text, re.M
        )
    )
    return {
        "checkpoint_ids": checkpoint_ids,
        "requirement_ids": requirement_ids,
        "behavior_ids": behavior_ids,
        "checkpoint_requirement": checkpoint_requirement,
        "scenario_requirement": scenario_requirement,
        "active_scenarios": active_scenarios,
        "all_scenarios": all_scenarios,
    }


def consistency_errors(
    design_spec: Path | None = None,
    verification_spec: Path | None = None,
) -> list[str]:
    """Executable traceability check for checkpoint/scenario/coverage links.

    This proves only that the declared IDs, definitions and sampling field maps
    agree. It does not prove that a stimulus ran, a bin was hit, or a comparison
    was checked.
    """
    root = Path(__file__).resolve().parent
    design_spec = design_spec or root / "docs/spec/design/BitMapFreeList_1.md"
    verification_spec = (
        verification_spec or root / "docs/spec/verification/BitMapFreeList_1.md"
    )
    errors: list[str] = []
    contracts = _extract_spec_contracts(design_spec, verification_spec)

    covered_checkpoints: set[str] = set()
    covered_requirements: set[str] = set()
    covered_behaviors: set[str] = set()
    formal_checkpoints: set[str] = set()
    formal_names = formal_group_names()

    for definition in ALL_GROUP_DEFS:
        data = definition.to_dict()
        if not definition.description:
            errors.append(f"group {definition.name} has no description")
        if not data.get("points"):
            errors.append(f"group {definition.name} has no cover points")
        for point in data.get("points", ()):
            if not point.get("bins"):
                errors.append(
                    f"group {definition.name} point {point.get('name')} has no bins"
                )
            point_ids = CHECKPOINT_RE.findall(point.get("description", ""))
            if not point_ids:
                errors.append(
                    f"group {definition.name} point {point.get('name')} "
                    "has no checkpoint ID in description"
                )
            covered_checkpoints.update(point_ids)
            if definition.name in formal_names:
                formal_checkpoints.update(point_ids)
        for cross in data.get("crosses", ()):
            cross_ids = CHECKPOINT_RE.findall(cross.get("description", ""))
            if not cross_ids:
                errors.append(
                    f"group {definition.name} cross {cross.get('name')} "
                    "has no checkpoint ID in description"
                )
            covered_checkpoints.update(cross_ids)
            if definition.name in formal_names:
                formal_checkpoints.update(cross_ids)
        covered_requirements.update(_definition_requirement_ids(definition))
        covered_behaviors.update(_definition_group_ids(definition))

    if covered_checkpoints != contracts["checkpoint_ids"]:
        errors.append(
            "coverage checkpoint IDs do not match design checkpoints: "
            f"missing={sorted(contracts['checkpoint_ids'] - covered_checkpoints)}, "
            f"extra={sorted(covered_checkpoints - contracts['checkpoint_ids'])}"
        )
    if covered_behaviors != contracts["behavior_ids"]:
        errors.append(
            "coverage behavior group IDs do not match design behavior_groups: "
            f"missing={sorted(contracts['behavior_ids'] - covered_behaviors)}, "
            f"extra={sorted(covered_behaviors - contracts['behavior_ids'])}"
        )
    if covered_requirements != contracts["requirement_ids"]:
        errors.append(
            "coverage requirement IDs do not match design requirements: "
            f"missing={sorted(contracts['requirement_ids'] - covered_requirements)}, "
            f"extra={sorted(covered_requirements - contracts['requirement_ids'])}"
        )

    if set(CHECKPOINT_GROUP_MAP) != contracts["checkpoint_ids"]:
        errors.append(
            "CHECKPOINT_GROUP_MAP does not cover exactly the design checkpoints: "
            f"missing={sorted(contracts['checkpoint_ids'] - set(CHECKPOINT_GROUP_MAP))}, "
            f"extra={sorted(set(CHECKPOINT_GROUP_MAP) - contracts['checkpoint_ids'])}"
        )
    for checkpoint, groups in CHECKPOINT_GROUP_MAP.items():
        unknown = [group for group in groups if group not in all_group_names()]
        if unknown:
            errors.append(
                f"checkpoint {checkpoint} maps to unknown coverage groups {unknown}"
            )

    if set(SCENARIO_CHECKPOINT_MAP) != contracts["all_scenarios"]:
        errors.append(
            "SCENARIO_CHECKPOINT_MAP does not cover exactly the verification scenarios: "
            f"missing={sorted(contracts['all_scenarios'] - set(SCENARIO_CHECKPOINT_MAP))}, "
            f"extra={sorted(set(SCENARIO_CHECKPOINT_MAP) - contracts['all_scenarios'])}"
        )
    for scenario in contracts["all_scenarios"]:
        checkpoint = SCENARIO_CHECKPOINT_MAP.get(scenario)
        if checkpoint is None:
            continue
        if checkpoint not in contracts["checkpoint_ids"]:
            errors.append(
                f"scenario {scenario} maps to unknown checkpoint {checkpoint}"
            )
    for scenario in contracts["active_scenarios"]:
        checkpoint = SCENARIO_CHECKPOINT_MAP.get(scenario)
        if checkpoint is None:
            errors.append(f"active scenario {scenario} has no coverage mapping")
            continue
        if checkpoint not in formal_checkpoints:
            errors.append(
                f"active scenario {scenario} checkpoint {checkpoint} "
                "is not covered by a formal group"
            )
        requirement = contracts["scenario_requirement"].get(scenario)
        if requirement is None:
            errors.append(f"active scenario {scenario} has no requirement in spec")
            continue
        if requirement not in contracts["checkpoint_requirement"].values():
            errors.append(
                f"active scenario {scenario} requirement {requirement} "
                "has no checkpoint in design spec"
            )

    point_map = {
        definition.name: {point.get("name") for point in definition.to_dict()["points"]}
        for definition in ALL_GROUP_DEFS
    }
    for group_name, fields in DIRECT_FIELD_MAP.items():
        if group_name not in point_map:
            errors.append(f"direct group {group_name} is not defined")
        elif set(fields) != point_map[group_name]:
            errors.append(
                f"direct field map for {group_name} does not match point names: "
                f"fields={sorted(fields)}, points={sorted(point_map[group_name])}"
            )
    for group_name, fields in SNAPSHOT_FIELD_MAP.items():
        if group_name not in point_map:
            errors.append(f"snapshot group {group_name} is not defined")
        elif set(fields) != point_map[group_name]:
            errors.append(
                f"snapshot field map for {group_name} does not match point names: "
                f"fields={sorted(fields)}, points={sorted(point_map[group_name])}"
            )

    if set(GROUP_TRACEABILITY) != all_group_names():
        errors.append(
            "GROUP_TRACEABILITY does not cover exactly the coverage groups: "
            f"missing={sorted(all_group_names() - set(GROUP_TRACEABILITY))}, "
            f"extra={sorted(set(GROUP_TRACEABILITY) - all_group_names())}"
        )
    for group_name, trace in GROUP_TRACEABILITY.items():
        for field in (
            "behavior_group",
            "requirements",
            "checkpoints",
            "scenarios",
            "legal_stimulus",
            "sampling_phase",
            "valid_condition",
            "comparison_location",
            "goal_weight",
        ):
            value = trace.get(field)
            if not value:
                errors.append(
                    f"GROUP_TRACEABILITY[{group_name}] missing non-empty {field}"
                )
        for checkpoint in trace.get("checkpoints", ()):
            if checkpoint not in contracts["checkpoint_ids"]:
                errors.append(
                    f"GROUP_TRACEABILITY[{group_name}] references unknown checkpoint {checkpoint}"
                )
        for scenario in trace.get("scenarios", ()):
            if scenario not in contracts["all_scenarios"]:
                errors.append(
                    f"GROUP_TRACEABILITY[{group_name}] references unknown scenario {scenario}"
                )
        for requirement in trace.get("requirements", ()):
            if requirement not in contracts["requirement_ids"]:
                errors.append(
                    f"GROUP_TRACEABILITY[{group_name}] references unknown requirement {requirement}"
                )
        behavior_group = trace.get("behavior_group")
        if behavior_group and behavior_group not in contracts["behavior_ids"]:
            errors.append(
                f"GROUP_TRACEABILITY[{group_name}] references unknown behavior group {behavior_group}"
            )

    return errors


def assert_consistency() -> None:
    errors = consistency_errors()
    if errors:
        raise AssertionError("; ".join(errors))
