"""Functional coverage model for AgeDetector_36 (actual 12-entry, 3-enq RTL).

Observable interface (AgeDetector_36/AgeDetector_36.sv):
  inputs : clock, reset, io_enq_0/1/2[11:0], io_deq[11:0], io_ready[11:0]
  output : io_out[11:0]

Every functional group is sampled from real observable port values plus the
independent arrival-order model state carried by the monitor/checker. Internal
RTL registers (age_*) are never used as observation points or as an oracle.

Traceability (design checkpoint -> requirement -> verification scenarios -> group):
  G-RESET   C-RESET   AGE-RESET   S-RESET-INIT, S-RESET-ACTIVE
  G-ORDER   C-ORDER   AGE-ORDER   S-ORDER-SINGLE, S-ORDER-MULTI
  G-READY   C-READY   AGE-READY   S-READY-DOMAINS
  G-REMOVE  C-REMOVE  AGE-REMOVE  S-REMOVE-SINGLE-MULTI
  G-OVERLAP C-OVERLAP AGE-OVERLAP S-OVERLAP-DIFF, S-OVERLAP-SAME
  G-REUSE   C-REUSE   AGE-REUSE   S-REUSE-ROUNDS
  G-TIMING  C-TIMING  AGE-TIMING  S-TIMING-PRE-POST
  G-HOLD    C-HOLD    AGE-HOLD    S-HOLD-IDLE-READY
  G-POOL    C-POOL    AGE-POOL    S-POOL-RTL12

Documented out-of-domain / gap scope (deliberately NOT converted into
functional bins, because hitting them would need illegal stimulus or an
unconfirmed 40-entry RTL):
  * S-POOL-40 (AGE-POOL, basis open): AgeDetector_36/design__age.md records
    40 entries, while the exported RTL has 12-bit ports and 78 internal
    age/diagonal registers (12 diagonal + 66 strictly upper-triangular age
    bits). Slots 12..39 cannot be driven through the exported ports. Both
    sides of the evidence are preserved; G-POOL models only the observable
    12-entry RTL domain.
  * S-ILLEGAL-READY: io_ready containing a non-alive ID is outside the legal
    input domain (result undefined); never sampled as a coverage hit.
  * S-STALE-READY-POSTEDGE: post-edge output while io_ready still contains a
    just-deleted ID is outside the legal domain; the monitor/checker must set
    post_compared=False for that phase, so it is never sampled here.

Sampling convention: all groups use one sampling path, manual sample() from the
monitor/checker consumption path after the independent comparison. A beat is
recorded only when legal and actually compared; bin hits record reached/observed
domains and never replace the independent output comparison.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from toffee import Bin, CoverGroupDef, CoverPointDef

NUM_ENTRIES = 12
NUM_ENQ = 3
ALL_SLOTS_MASK = (1 << NUM_ENTRIES) - 1


def onehot_index(mask: int) -> int:
    """Return the single set bit index, or -1 for zero / multi-hot masks."""
    mask = int(mask)
    if mask <= 0 or (mask & (mask - 1)) != 0:
        return -1
    return mask.bit_length() - 1


def popcount(mask: int) -> int:
    return int(mask).bit_count()


def enq_ids(enq_ports: Sequence[int]) -> List[int]:
    ids: List[int] = []
    for mask in enq_ports:
        idx = onehot_index(mask)
        if idx >= 0:
            ids.append(idx)
    return ids


def enq_port_pattern(enq_ports: Sequence[int]) -> int:
    """Port usage pattern: 0 none, 1 p0, 2 p1, 3 p2, 4 p01, 5 p02, 6 p12, 7 p012."""
    used = tuple(i for i, mask in enumerate(enq_ports) if int(mask) != 0)
    mapping = {
        (): 0,
        (0,): 1,
        (1,): 2,
        (2,): 3,
        (0, 1): 4,
        (0, 2): 5,
        (1, 2): 6,
        (0, 1, 2): 7,
    }
    return mapping.get(used, 0)


def enq_port_index(enq_ports: Sequence[int]) -> int:
    for i, mask in enumerate(enq_ports):
        if int(mask) != 0:
            return i
    return -1


def id_order_kind(ids: Sequence[int]) -> int:
    """0 single/none, 1 numeric ascending with ports, 2 descending against ports, 3 mixed."""
    ids = list(ids)
    if len(ids) <= 1:
        return 0
    if all(a < b for a, b in zip(ids, ids[1:])):
        return 1
    if all(a > b for a, b in zip(ids, ids[1:])):
        return 2
    return 3


def order_kind(order: Sequence[int]) -> int:
    """0 single/empty, 1 ascending, 2 descending, 3 disorder."""
    order = list(order)
    if len(order) <= 1:
        return 0
    if all(a < b for a, b in zip(order, order[1:])):
        return 1
    if all(a > b for a, b in zip(order, order[1:])):
        return 2
    return 3


def oldest_in(ready: int, order: Sequence[int]) -> int:
    """Oldest alive ID inside ready according to the independent arrival order."""
    ready = int(ready)
    for entry in order:
        if ready & (1 << entry):
            return entry
    return -1


def selection_domain(io_out: int) -> int:
    """0 zero, 1 one-hot, -1 illegal (not mapped to any functional bin)."""
    io_out = int(io_out)
    if io_out == 0:
        return 0
    if (io_out & (io_out - 1)) == 0:
        return 1
    return -1


def ready_class(ready: int, alive: int, order: Sequence[int]) -> int:
    """0 empty, 1 single, 2 all alive (>=2), 3 mask global oldest, 4 other subset."""
    ready = int(ready)
    alive = int(alive)
    if ready == 0:
        return 0
    if popcount(ready) == 1:
        return 1
    if alive != 0 and ready == alive:
        return 2
    if len(order) >= 2 and order[0] >= 0 and ready == (alive & ~(1 << order[0])) and ready != 0:
        return 3
    return 4


def deq_class(deq: int, alive: int, order: Sequence[int]) -> int:
    """0 single oldest, 1 single non-oldest, 2 multi partial, 3 all alive,
    4 non-alive idempotent, 5 none."""
    deq = int(deq)
    alive = int(alive)
    if deq == 0:
        return 5
    affected = deq & alive
    if affected == 0:
        return 4
    if affected == alive:
        return 3
    if popcount(affected) == 1:
        idx = onehot_index(affected)
        return 0 if (order and idx == order[0]) else 1
    return 2


def overlap_kind_for(enq_ports: Sequence[int], deq: int) -> int:
    """0 none, 1 different ID enq+deq, 2 same ID enq+deq (delete wins)."""
    ids = enq_ids(enq_ports)
    deq = int(deq)
    if not ids or deq == 0:
        return 0
    if any(deq & (1 << entry) for entry in ids):
        return 2
    return 1


def phase_alive_order(obs: "BeatObservation", phase: str) -> Tuple[int, Tuple[int, ...]]:
    if phase == "pre":
        return int(obs.pre_alive), tuple(obs.pre_order)
    return int(obs.post_alive), tuple(obs.post_order)


def phase_output(obs: "BeatObservation", phase: str) -> int:
    return int(obs.pre_io_out) if phase == "pre" else int(obs.post_io_out)


def phase_compared(obs: "BeatObservation", phase: str) -> bool:
    if phase == "pre":
        return bool(obs.pre_legal and obs.pre_compared)
    return bool(obs.post_legal and obs.post_compared)


# ---------------------------------------------------------------------------
# Coverage group definitions (one functional group per behavior family)
# ---------------------------------------------------------------------------

G_RESET = CoverGroupDef("agedetector36_reset", (
    CoverPointDef(
        "reset_context",
        {
            "reset_empty_pool": Bin.values(0),
            "reset_nonempty_pool": Bin.values(1),
            "post_reset_empty_ready_zero": Bin.values(2),
            "post_reset_rebuild_selection": Bin.values(3),
            "post_reset_state_change_activity": Bin.values(4),
        },
        description="C-RESET / AGE-RESET / S-RESET-INIT,S-RESET-ACTIVE: reset epoch and rebuild",
    ),
    CoverPointDef(
        "reset_result_domain",
        {
            "empty_ready_zero": Bin.values(0),
            "nonempty_onehot": Bin.values(1),
            "reset_asserted": Bin.values(2),
            "post_reset_state_change_activity": Bin.values(3),
        },
        description="C-RESET: observed io_out result domain under reset and after release",
    ),
    CoverPointDef(
        "reset_rebuild_order",
        {
            "rebuilt_against_old_order": Bin.values(0),
            "rebuilt_new_order_selected": Bin.values(1),
            "not_applicable": Bin.values(2),
        },
        description="C-RESET / AGE-RESET: post-reset arrival order replaces old lifecycle",
    ),
))

G_ORDER = CoverGroupDef("agedetector36_order", (
    CoverPointDef(
        "enq_pattern",
        {
            "none": Bin.values(0),
            "single_port0": Bin.values(1),
            "single_port1": Bin.values(2),
            "single_port2": Bin.values(3),
            "pair_0_1": Bin.values(4),
            "pair_0_2": Bin.values(5),
            "pair_1_2": Bin.values(6),
            "triple_0_1_2": Bin.values(7),
        },
        description="C-ORDER / AGE-ORDER / S-ORDER-SINGLE,S-ORDER-MULTI: enq port usage pattern",
    ),
    CoverPointDef(
        "id_vs_port_order",
        {
            "single_or_none": Bin.values(0),
            "numeric_ascending_with_port": Bin.values(1),
            "numeric_descending_against_port": Bin.values(2),
            "numeric_mixed": Bin.values(3),
        },
        description="C-ORDER: ID numeric order versus port 0->1->2 age order (discriminative control)",
    ),
    CoverPointDef(
        "order_selection_domain",
        {
            "zero_output": Bin.values(0),
            "onehot_output": Bin.values(1),
        },
        description="C-ORDER: observed io_out[11:0] domain on compared legal beats",
    ),
    CoverPointDef(
        "order_cross",
        {
            "single_port0_selected_oldest": Bin.values(0),
            "single_port1_selected_oldest": Bin.values(1),
            "single_port2_selected_oldest": Bin.values(2),
            "multi_any_selected_oldest": Bin.values(3),
            "descending_against_port_selected_oldest": Bin.values(4),
            "sparse_ports_selected_oldest": Bin.values(5),
            "empty_ready_zero": Bin.values(6),
            "no_enq_selected_oldest": Bin.values(7),
        },
        description="C-ORDER cross: enq port pattern x selection domain",
    ),
))

G_READY = CoverGroupDef("agedetector36_ready", (
    CoverPointDef(
        "ready_domain",
        {
            "empty": Bin.values(0),
            "single": Bin.values(1),
            "all_alive": Bin.values(2),
            "mask_global_oldest": Bin.values(3),
            "subset_other": Bin.values(4),
        },
        description="C-READY / AGE-READY / S-READY-DOMAINS: legal io_ready subset class",
    ),
    CoverPointDef(
        "selection_result",
        {
            "zero_output": Bin.values(0),
            "onehot_output": Bin.values(1),
        },
        description="C-READY: io_out must be zero for empty ready and one-hot otherwise",
    ),
    CoverPointDef(
        "ready_cross",
        {
            "empty_zero": Bin.values(0),
            "single_onehot": Bin.values(1),
            "all_alive_global_oldest": Bin.values(2),
            "mask_global_oldest_next": Bin.values(3),
            "subset_other_oldest": Bin.values(4),
            "subset_excluding_oldest_next": Bin.values(5),
        },
        description="C-READY cross: ready subset domain x observed selection domain",
    ),
    CoverPointDef(
        "ready_rewrite",
        {
            "held_same_ready": Bin.values(0),
            "changed_only": Bin.values(1),
            "restored_all_after_change": Bin.values(2),
            "repeated_same_ready": Bin.values(3),
            "not_applicable": Bin.values(4),
        },
        description="C-READY: repeated ready rewrites and restore must keep age order",
    ),
))

G_REMOVE = CoverGroupDef("agedetector36_remove", (
    CoverPointDef(
        "deq_pattern",
        {
            "single_oldest": Bin.values(0),
            "single_non_oldest": Bin.values(1),
            "multi_partial": Bin.values(2),
            "all_alive": Bin.values(3),
            "non_alive_idempotent": Bin.values(4),
            "none": Bin.values(5),
        },
        description="C-REMOVE / AGE-REMOVE / S-REMOVE-SINGLE-MULTI: io_deq bitmap class",
    ),
    CoverPointDef(
        "remove_phase",
        {
            "pre_edge_old_state": Bin.values(0),
            "post_edge_legal_selection": Bin.values(1),
            "all_removed_zero": Bin.values(2),
            "rebuild_after_remove": Bin.values(3),
            "none": Bin.values(4),
        },
        description="C-REMOVE: pre-edge old state and post-edge legal successor/rebuild",
    ),
    CoverPointDef(
        "remove_cross",
        {
            "pre_delete_oldest_old_state": Bin.values(0),
            "post_delete_oldest_successor": Bin.values(1),
            "post_delete_multi_remaining_order": Bin.values(2),
            "post_delete_all_zero": Bin.values(3),
            "non_alive_deq_no_new_item": Bin.values(4),
            "other": Bin.values(5),
        },
        description="C-REMOVE cross: delete kind x phase outcome",
    ),
    CoverPointDef(
        "removed_absent",
        {
            "removed_absent_from_output": Bin.values(0),
            "removed_rebuild_selected": Bin.values(1),
            "not_applicable": Bin.values(2),
        },
        description="C-REMOVE completion: deleted ID no longer selectable; rebuild selected",
    ),
))

G_OVERLAP = CoverGroupDef("agedetector36_overlap", (
    CoverPointDef(
        "overlap_kind",
        {
            "none": Bin.values(0),
            "different_id_enq_deq": Bin.values(1),
            "same_id_enq_deq": Bin.values(2),
        },
        description="C-OVERLAP / AGE-OVERLAP / S-OVERLAP-DIFF,S-OVERLAP-SAME: same-cycle overlap",
    ),
    CoverPointDef(
        "overlap_ports",
        {
            "port0": Bin.values(0),
            "port1": Bin.values(1),
            "port2": Bin.values(2),
            "no_enq": Bin.values(3),
        },
        description="C-OVERLAP: enq port used by same-cycle overlap",
    ),
    CoverPointDef(
        "overlap_result",
        {
            "diff_pre_old_state": Bin.values(0),
            "diff_post_new_order": Bin.values(1),
            "same_delete_priority_no_new_life": Bin.values(2),
            "same_next_independent_enq_selected": Bin.values(3),
            "no_overlap": Bin.values(4),
        },
        description="C-OVERLAP: atomic boundary, delete priority, later independent enq",
    ),
    CoverPointDef(
        "overlap_cross",
        {
            "diff_single_port_pre_old": Bin.values(0),
            "diff_post_new_item_younger": Bin.values(1),
            "same_port0_delete_wins": Bin.values(2),
            "same_port1_delete_wins": Bin.values(3),
            "same_port2_delete_wins": Bin.values(4),
            "other": Bin.values(5),
        },
        description="C-OVERLAP cross: overlap kind x enq port x phase",
    ),
))


G_REUSE = CoverGroupDef("agedetector36_reuse", (
    CoverPointDef(
        "reuse_kind",
        {
            "none": Bin.values(0),
            "first_reuse_deleted_id": Bin.values(1),
            "second_reuse": Bin.values(2),
            "multi_round_reuse": Bin.values(3),
            "twelve_slot_cycle_reuse": Bin.values(4),
        },
        description="C-REUSE / AGE-REUSE / S-REUSE-ROUNDS: reuse rounds over deleted IDs",
    ),
    CoverPointDef(
        "reuse_result",
        {
            "reused_youngest_not_inherit": Bin.values(0),
            "reused_selected_as_oldest_eligible": Bin.values(1),
            "order_preserved": Bin.values(2),
            "other": Bin.values(3),
        },
        description="C-REUSE: reused ID is a young item and can be selected later",
    ),
    CoverPointDef(
        "reuse_cross",
        {
            "reuse_single": Bin.values(0),
            "reuse_round_ge2": Bin.values(1),
            "reuse_12slot": Bin.values(2),
            "other": Bin.values(3),
        },
        description="C-REUSE cross: single / multi-round / 12-slot cycle reuse",
    ),
))

G_TIMING = CoverGroupDef("agedetector36_timing", (
    CoverPointDef(
        "timing_phase",
        {
            "pre_edge_old_oldest": Bin.values(0),
            "post_edge_new_successor": Bin.values(1),
            "idle_hold": Bin.values(2),
            "other": Bin.values(3),
        },
        description="C-TIMING / AGE-TIMING / S-TIMING-PRE-POST: regOut=true pre/post phase",
    ),
    CoverPointDef(
        "timing_transition",
        {
            "delete_oldest_pre": Bin.values(0),
            "delete_oldest_post": Bin.values(1),
            "enq_pre": Bin.values(2),
            "enq_post": Bin.values(3),
            "no_change": Bin.values(4),
            "other": Bin.values(5),
        },
        description="C-TIMING: current-beat transition kind sampled at pre/post phase",
    ),
    CoverPointDef(
        "timing_cross",
        {
            "delete_oldest_pre_then_post_legal": Bin.values(0),
            "enq_pre_old_selection": Bin.values(1),
            "other": Bin.values(2),
        },
        description="C-TIMING cross: delete-oldest pre/post pair and enq pre-edge selection",
    ),
))

G_HOLD = CoverGroupDef("agedetector36_hold", (
    CoverPointDef(
        "hold_kind",
        {
            "idle_hold_same_ready": Bin.values(0),
            "ready_change_only": Bin.values(1),
            "restore_all_ready": Bin.values(2),
            "repeated_query_same": Bin.values(3),
            "active_or_other": Bin.values(4),
        },
        description="C-HOLD / AGE-HOLD / S-HOLD-IDLE-READY: idle hold and ready-only changes",
    ),
    CoverPointDef(
        "hold_result",
        {
            "repeat_identical": Bin.values(0),
            "age_order_preserved": Bin.values(1),
            "other": Bin.values(2),
        },
        description="C-HOLD: repeated queries identical and age order unchanged",
    ),
    CoverPointDef(
        "hold_cross",
        {
            "idle_repeat": Bin.values(0),
            "ready_rewrite_restore": Bin.values(1),
            "other": Bin.values(2),
        },
        description="C-HOLD cross: idle repeat query and ready rewrite/restore",
    ),
))

G_POOL = CoverGroupDef("agedetector36_pool12", (
    CoverPointDef(
        "selected_slot",
        {
            "none": Bin.values(12),
            "slot_0": Bin.values(0),
            "slot_1": Bin.values(1),
            "slot_2": Bin.values(2),
            "slot_3": Bin.values(3),
            "slot_4": Bin.values(4),
            "slot_5": Bin.values(5),
            "slot_6": Bin.values(6),
            "slot_7": Bin.values(7),
            "slot_8": Bin.values(8),
            "slot_9": Bin.values(9),
            "slot_10": Bin.values(10),
            "slot_11": Bin.values(11),
        },
        description="C-POOL / AGE-POOL / S-POOL-RTL12: every 12-entry RTL slot selected at least once",
    ),
    CoverPointDef(
        "pool_fill",
        {
            "empty": Bin.values(0),
            "partial": Bin.values(1),
            "full12": Bin.values(2),
        },
        description="C-POOL: observable 12-entry RTL pool occupancy class",
    ),
    CoverPointDef(
        "insert_order_kind",
        {
            "single_or_empty": Bin.values(0),
            "ascending_numeric": Bin.values(1),
            "descending_numeric": Bin.values(2),
            "disorder": Bin.values(3),
        },
        description="C-POOL: full-pool reverse/ascending/disorder arrival order",
    ),
    CoverPointDef(
        "pool_endpoint",
        {
            "endpoint_low_0": Bin.values(0),
            "endpoint_high_11": Bin.values(1),
            "interior": Bin.values(2),
            "none": Bin.values(3),
        },
        description="C-POOL: pool endpoints 0/11 distinguished from interior slots",
    ),
    CoverPointDef(
        "pool_cross",
        {
            "no_selection": Bin.values(0),
            "slot0_oldest_selected": Bin.values(1),
            "slot11_oldest_selected": Bin.values(2),
            "full12_selection": Bin.values(3),
            "reverse_order_selection": Bin.values(4),
            "other_selection": Bin.values(5),
        },
        description="C-POOL cross: full pool and endpoints under real arrival order",
    ),
))

# Auxiliary self-check group: capture=False keeps it out of the official
# functional coverage JSON; use report() for local sampling/assertion checks.
G_AUX_SELFCHECK = CoverGroupDef(
    "agedetector36_aux_selfcheck",
    (
        CoverPointDef(
            "selfcheck_kind",
            {
                "sample_legal_beat": Bin.values(0),
                "illegal_ready_rejected": Bin.values(1),
                "stale_ready_excluded": Bin.values(2),
                "injected_model_error": Bin.values(3),
            },
            description="AUX: local coverage sampling and checker control self-check",
        ),
        CoverPointDef(
            "selfcheck_result",
            {
                "expected_matches": Bin.values(0),
                "injected_error_detected": Bin.values(1),
            },
            description="AUX: local assertion outcome, not DUT functional credit",
        ),
    ),
    description="capture=False auxiliary self-check group; excluded from official functional coverage",
)

FUNCTIONAL_GROUPS: Dict[str, CoverGroupDef] = {
    "G-RESET": G_RESET,
    "G-ORDER": G_ORDER,
    "G-READY": G_READY,
    "G-REMOVE": G_REMOVE,
    "G-OVERLAP": G_OVERLAP,
    "G-REUSE": G_REUSE,
    "G-TIMING": G_TIMING,
    "G-HOLD": G_HOLD,
    "G-POOL": G_POOL,
}

AUXILIARY_GROUPS: Dict[str, CoverGroupDef] = {
    "G-AUX-SELFCHECK": G_AUX_SELFCHECK,
}

# Machine-readable traceability of group -> requirement/checkpoint/scenarios/ports.
GROUP_TRACEABILITY: Dict[str, Dict[str, Any]] = {
    "G-RESET": {
        "group_name": "agedetector36_reset",
        "requirement": "AGE-RESET",
        "checkpoint": "C-RESET",
        "scenarios": ("S-RESET-INIT", "S-RESET-ACTIVE"),
        "observed_ports": ("reset", "io_enq_0", "io_enq_1", "io_enq_2", "io_deq", "io_ready", "io_out"),
    },
    "G-ORDER": {
        "group_name": "agedetector36_order",
        "requirement": "AGE-ORDER",
        "checkpoint": "C-ORDER",
        "scenarios": ("S-ORDER-SINGLE", "S-ORDER-MULTI"),
        "observed_ports": ("io_enq_0", "io_enq_1", "io_enq_2", "io_ready", "io_out"),
    },
    "G-READY": {
        "group_name": "agedetector36_ready",
        "requirement": "AGE-READY",
        "checkpoint": "C-READY",
        "scenarios": ("S-READY-DOMAINS",),
        "observed_ports": ("io_ready", "io_out"),
    },
    "G-REMOVE": {
        "group_name": "agedetector36_remove",
        "requirement": "AGE-REMOVE",
        "checkpoint": "C-REMOVE",
        "scenarios": ("S-REMOVE-SINGLE-MULTI",),
        "observed_ports": ("io_deq", "io_enq_0", "io_enq_1", "io_enq_2", "io_ready", "io_out"),
    },
    "G-OVERLAP": {
        "group_name": "agedetector36_overlap",
        "requirement": "AGE-OVERLAP",
        "checkpoint": "C-OVERLAP",
        "scenarios": ("S-OVERLAP-DIFF", "S-OVERLAP-SAME"),
        "observed_ports": ("io_enq_0", "io_enq_1", "io_enq_2", "io_deq", "io_ready", "io_out"),
    },
    "G-REUSE": {
        "group_name": "agedetector36_reuse",
        "requirement": "AGE-REUSE",
        "checkpoint": "C-REUSE",
        "scenarios": ("S-REUSE-ROUNDS",),
        "observed_ports": ("io_enq_0", "io_enq_1", "io_enq_2", "io_deq", "io_ready", "io_out"),
    },
    "G-TIMING": {
        "group_name": "agedetector36_timing",
        "requirement": "AGE-TIMING",
        "checkpoint": "C-TIMING",
        "scenarios": ("S-TIMING-PRE-POST",),
        "observed_ports": ("io_enq_0", "io_enq_1", "io_enq_2", "io_deq", "io_ready", "io_out"),
    },
    "G-HOLD": {
        "group_name": "agedetector36_hold",
        "requirement": "AGE-HOLD",
        "checkpoint": "C-HOLD",
        "scenarios": ("S-HOLD-IDLE-READY",),
        "observed_ports": ("io_enq_0", "io_enq_1", "io_enq_2", "io_deq", "io_ready", "io_out"),
    },
    "G-POOL": {
        "group_name": "agedetector36_pool12",
        "requirement": "AGE-POOL",
        "checkpoint": "C-POOL",
        "scenarios": ("S-POOL-RTL12",),
        "observed_ports": ("io_enq_0", "io_enq_1", "io_enq_2", "io_deq", "io_ready", "io_out"),
    },
}

# Explicitly documented non-coverage scope (no bins for these domains).
OUT_OF_DOMAIN_ITEMS: Tuple[Dict[str, str], ...] = (
    {
        "scenario": "S-POOL-40",
        "requirement": "AGE-POOL",
        "kind": "gap/open",
        "reason": "design__age.md records 40 entries while exported RTL has 12-bit ports "
                  "and 78 internal age/diagonal registers (12 diagonal + 66 strictly upper-triangular); "
                  "slots 12..39 cannot be driven through exported ports; owner confirmation pending.",
    },
    {
        "scenario": "S-ILLEGAL-READY",
        "requirement": "AGE-READY",
        "kind": "out-of-domain",
        "reason": "io_ready not a subset of alive entries is outside the legal input domain; "
                  "result undefined and never sampled as a coverage hit.",
    },
    {
        "scenario": "S-STALE-READY-POSTEDGE",
        "requirement": "AGE-TIMING",
        "kind": "out-of-domain",
        "reason": "post-edge output with io_ready still containing a just-deleted ID is outside the "
                  "legal domain; post_compared must be False and is never sampled.",
    },
)


# ---------------------------------------------------------------------------
# Sampling interface (monitor/checker snapshot -> functional groups)
# ---------------------------------------------------------------------------

@dataclass
class BeatObservation:
    """One real DUT beat observed and independently compared by the monitor/checker.

    pre_*  : DriveStable sample (registered age before the rising edge)
    post_* : sample after the rising edge (new registered age)
    post_legal/post_compared must be False for the documented stale-ready
    post-edge out-of-domain case so it is never sampled.
    """

    reset: int = 0
    enq_0: int = 0
    enq_1: int = 0
    enq_2: int = 0
    deq: int = 0
    ready: int = 0
    pre_io_out: int = 0
    post_io_out: int = 0
    pre_alive: int = 0
    pre_order: Tuple[int, ...] = ()
    post_alive: int = 0
    post_order: Tuple[int, ...] = ()
    pre_legal: bool = True
    pre_compared: bool = False
    pre_matched: bool = True
    post_legal: bool = True
    post_compared: bool = False
    post_matched: bool = True
    prev_phase_valid: bool = False
    prev_ready: int = 0
    prev_io_out: int = 0
    prev_alive: int = 0
    prev_order: Tuple[int, ...] = ()
    prev_pre_alive: int = 0
    prev_pre_order: Tuple[int, ...] = ()
    prev_enq: Tuple[int, int, int] = (0, 0, 0)
    prev_deq: int = 0
    ever_enqueued_before: int = 0
    scenario: str = ""


class AgeCoverage:
    """Instantiated functional coverage groups plus the manual sampling interface."""

    def __init__(self, instance_prefix: str = "agedetector36") -> None:
        self.groups: Dict[str, Any] = {
            gid: defn.instantiate(f"{instance_prefix}.{GROUP_TRACEABILITY[gid]['group_name']}")
            for gid, defn in FUNCTIONAL_GROUPS.items()
        }
        self.aux_group: Any = G_AUX_SELFCHECK.instantiate(
            f"{instance_prefix}.aux_selfcheck", capture=False
        )
        self._reset_seen = False
        self._reset_old_order: Tuple[int, ...] = ()
        self._reuse_count = 0
        self._reuse_slots: set = set()
        self._suppressed_ids: set = set()
        self._pending_reused: set = set()
        self._pending_suppressed: set = set()

    @staticmethod
    def _emit(group: Any, fields: Mapping[str, Any]) -> None:
        payload = dict(fields)
        try:
            group.sample(payload)
        except TypeError:
            group.sample(**payload)

    def sample_beat(self, obs: BeatObservation) -> None:
        """Sample one legal, independently compared beat into the functional groups."""
        pre_ok = phase_compared(obs, "pre")
        post_ok = phase_compared(obs, "post")
        if not (pre_ok or post_ok):
            return

        enq_ports = (int(obs.enq_0), int(obs.enq_1), int(obs.enq_2))
        ids = enq_ids(enq_ports)
        deq = int(obs.deq)
        ready = int(obs.ready)

        # Reuse: enqueueing an ID that was seen before, is not alive, and is not
        # deleted in the same beat (same-ID enq/deq delete priority wins).
        reuse_ids = [
            entry for entry in ids
            if (int(obs.ever_enqueued_before) & (1 << entry))
            and not (int(obs.pre_alive) & (1 << entry))
            and not (deq & (1 << entry))
        ]
        if reuse_ids:
            self._reuse_count += 1
            self._reuse_slots.update(reuse_ids)

        suppressed_before = set(self._suppressed_ids)
        pending_reused_before = set(self._pending_reused)
        pending_suppressed_before = set(self._pending_suppressed)
        was_reset_seen = self._reset_seen
        cur_overlap = overlap_kind_for(enq_ports, deq)
        prev_valid = bool(obs.prev_phase_valid)
        prev_enq_ports = tuple(int(v) for v in obs.prev_enq)
        prev_was_idle = (not any(prev_enq_ports)) and int(obs.prev_deq) == 0

        # Per-phase groups: ORDER, READY, REMOVE, TIMING, OVERLAP, POOL.
        for phase in ("pre", "post"):
            if not phase_compared(obs, phase):
                continue
            alive, order = phase_alive_order(obs, phase)
            io_out = phase_output(obs, phase)
            sel = selection_domain(io_out)
            if sel >= 0:
                self._emit(self.groups["G-ORDER"], self._order_fields(enq_ports, ids, io_out))
                self._emit(
                    self.groups["G-READY"],
                    self._ready_fields(obs, alive, order, io_out, prev_valid, prev_was_idle),
                )
            self._emit(
                self.groups["G-REMOVE"],
                self._remove_fields(
                    obs, phase, alive, order, io_out, reuse_ids, pending_reused_before
                ),
            )
            self._emit(
                self.groups["G-TIMING"],
                self._timing_fields(obs, phase, alive, order, enq_ports),
            )
            self._emit(
                self.groups["G-OVERLAP"],
                self._overlap_fields(
                    obs, phase, alive, order, enq_ports, ids, reuse_ids,
                    suppressed_before, pending_suppressed_before,
                ),
            )
            self._emit(
                self.groups["G-POOL"],
                self._pool_fields(ready, alive, order),
            )

        # Beat-level groups: RESET, REUSE, HOLD (sampled once per beat).
        primary_phase = "post" if post_ok else "pre"
        p_alive, p_order = phase_alive_order(obs, primary_phase)
        p_io_out = phase_output(obs, primary_phase)
        self._emit(
            self.groups["G-RESET"],
            self._reset_fields(obs, p_alive, p_order, p_io_out, was_reset_seen),
        )
        self._emit(
            self.groups["G-REUSE"],
            self._reuse_fields(obs, reuse_ids, p_io_out, p_order, pending_reused_before),
        )
        self._emit(
            self.groups["G-HOLD"],
            self._hold_fields(obs, p_alive, p_order, p_io_out, prev_valid, prev_was_idle),
        )

        # Update local sequence trackers after sampling this beat.
        if int(obs.reset):
            self._reset_seen = True
            self._reset_old_order = tuple(obs.pre_order) if int(obs.pre_alive) != 0 else ()
            self._suppressed_ids.clear()
            self._pending_reused.clear()
            self._pending_suppressed.clear()
        if cur_overlap == 2:
            self._suppressed_ids.update(ids)
        if reuse_ids:
            self._pending_reused.update(reuse_ids)
            suppressed_reuse_ids = [entry for entry in reuse_ids if entry in suppressed_before]
            if suppressed_reuse_ids:
                self._pending_suppressed.update(suppressed_reuse_ids)
        if reuse_ids and int(obs.post_alive):
            for entry in reuse_ids:
                if int(obs.post_alive) & (1 << entry):
                    self._suppressed_ids.discard(entry)
        # A pending reused/rebuilt or previously suppressed id is settled once it
        # is actually selected as oldest eligible on a legal compared phase.
        selected_pending_ids = set()
        for phase in ("pre", "post"):
            if phase_compared(obs, phase):
                _, phase_order = phase_alive_order(obs, phase)
                if int(obs.ready) != 0:
                    selected = oldest_in(int(obs.ready), phase_order)
                    if selected >= 0:
                        selected_pending_ids.add(selected)
        self._pending_reused -= selected_pending_ids
        self._pending_suppressed -= selected_pending_ids

    def sample_selfcheck(self, kind: int, result: int) -> None:
        """Record a local auxiliary self-check sample (capture=False group)."""
        self._emit(
            self.aux_group,
            {"selfcheck_kind": int(kind), "selfcheck_result": int(result)},
        )

    def aux_report(self) -> Any:
        """Return the auxiliary group report for local assertions."""
        return self.aux_group.report()


    @staticmethod
    def _order_fields(enq_ports: Sequence[int], ids: Sequence[int], io_out: int) -> Dict[str, int]:
        pattern = enq_port_pattern(enq_ports)
        idkind = id_order_kind(ids)
        sel = selection_domain(io_out)
        if sel == 0:
            cross = 6
        elif pattern == 0:
            cross = 7
        elif idkind == 2 and pattern >= 4:
            cross = 4
        elif pattern == 1:
            cross = 0
        elif pattern == 2:
            cross = 1
        elif pattern == 3:
            cross = 2
        elif pattern in (5, 6):
            cross = 5
        else:
            cross = 3
        return {
            "enq_pattern": pattern,
            "id_vs_port_order": idkind,
            "order_selection_domain": sel,
            "order_cross": cross,
        }

    @staticmethod
    def _ready_fields(
        obs: BeatObservation,
        alive: int,
        order: Sequence[int],
        io_out: int,
        prev_valid: bool,
        prev_was_idle: bool,
    ) -> Dict[str, int]:
        ready = int(obs.ready)
        domain = ready_class(ready, alive, order)
        sel = selection_domain(io_out)
        if domain == 0 and sel == 0:
            cross = 0
        elif domain == 1 and sel == 1:
            cross = 1
        elif domain == 2 and sel == 1:
            cross = 2
        elif domain == 3 and sel == 1:
            cross = 3
        elif domain == 4 and sel == 1:
            oldest = order[0] if order else -1
            cross = 4 if (oldest >= 0 and (ready & (1 << oldest))) else 5
        else:
            cross = 5
        enq_any = any(int(v) != 0 for v in (obs.enq_0, obs.enq_1, obs.enq_2))
        if not enq_any and int(obs.deq) == 0 and prev_valid:
            if ready == alive and int(obs.prev_ready) != int(obs.prev_alive):
                rewrite = 2
            elif ready != int(obs.prev_ready):
                rewrite = 1
            elif prev_was_idle and io_out == int(obs.prev_io_out):
                rewrite = 3
            else:
                rewrite = 0
        else:
            rewrite = 4
        return {
            "ready_domain": domain,
            "selection_result": sel,
            "ready_cross": cross,
            "ready_rewrite": rewrite,
        }

    @staticmethod
    def _remove_fields(
        obs: BeatObservation,
        phase: str,
        alive: int,
        order: Sequence[int],
        io_out: int,
        reuse_ids: Sequence[int],
        pending_reused_before: set,
    ) -> Dict[str, int]:
        deq = int(obs.deq)
        ready = int(obs.ready)
        pre_alive = int(obs.pre_alive)
        pre_order = tuple(obs.pre_order)
        post_alive = int(obs.post_alive)
        prev_valid = bool(obs.prev_phase_valid)
        prev_deq = int(obs.prev_deq)
        prev_alive = int(obs.prev_pre_alive)
        prev_order = tuple(obs.prev_pre_order)
        reuse_bits = sum(1 << r for r in reuse_ids)

        deq_pat = deq_class(deq, pre_alive, pre_order)

        if phase == "pre":
            remove_phase = 0 if deq != 0 else 4
        else:
            if reuse_ids:
                remove_phase = 3
            elif prev_valid and prev_deq != 0:
                prev_affected = prev_deq & prev_alive
                if prev_affected == prev_alive and prev_alive != 0:
                    remove_phase = 2 if (ready == 0 and io_out == 0) else 4
                elif prev_affected != 0 and post_alive != 0:
                    remove_phase = 1
                else:
                    remove_phase = 4
            else:
                remove_phase = 4

        if phase == "pre":
            if deq != 0:
                affected = deq & pre_alive
                if affected != 0 and popcount(affected) == 1 and onehot_index(affected) == (pre_order[0] if pre_order else -1):
                    rc = 0
                elif affected == 0:
                    rc = 4
                else:
                    rc = 5
            else:
                rc = 5
        else:
            if reuse_ids:
                rc = 5
            elif prev_valid and prev_deq != 0:
                prev_affected = prev_deq & prev_alive
                if prev_affected == prev_alive and prev_alive != 0:
                    rc = 3
                elif prev_affected != 0 and popcount(prev_affected) >= 2 and post_alive != 0:
                    rc = 2
                elif (prev_affected != 0 and popcount(prev_affected) == 1
                      and onehot_index(prev_affected) == (prev_order[0] if prev_order else -1)
                      and post_alive != 0):
                    rc = 1
                elif prev_affected == 0 and post_alive == prev_alive:
                    rc = 4
                else:
                    rc = 5
            elif deq != 0 and (deq & pre_alive) == 0:
                rc = 4
            else:
                rc = 5

        selected = oldest_in(ready, order) if ready != 0 else -1
        if phase == "post" and reuse_ids and (selected in reuse_ids):
            removed = 1
        elif phase == "post" and selected >= 0 and selected in pending_reused_before:
            removed = 1
        elif phase == "post" and prev_valid and prev_deq != 0:
            removed_bits = prev_deq & prev_alive
            if removed_bits != 0 and (io_out & removed_bits) == 0 and (ready & removed_bits) == 0:
                removed = 0
            elif reuse_ids and (ready & reuse_bits) != 0:
                removed = 1
            else:
                removed = 2
        else:
            removed = 2

        return {
            "deq_pattern": deq_pat,
            "remove_phase": remove_phase,
            "remove_cross": rc,
            "removed_absent": removed,
        }

    @staticmethod
    def _timing_fields(
        obs: BeatObservation,
        phase: str,
        alive: int,
        order: Sequence[int],
        enq_ports: Sequence[int],
    ) -> Dict[str, int]:
        enq_any = any(int(v) != 0 for v in enq_ports)
        deq = int(obs.deq)
        ready = int(obs.ready)
        oldest_before = oldest_in(ready, obs.pre_order)
        prev_valid = bool(obs.prev_phase_valid)
        prev_oldest = oldest_in(int(obs.prev_ready), obs.prev_pre_order) if prev_valid else -1
        prev_del_oldest = bool(
            prev_valid and int(obs.prev_deq) != 0 and prev_oldest >= 0
            and (int(obs.prev_deq) & (1 << prev_oldest))
        )

        if phase == "pre":
            if deq != 0 and ready != 0 and oldest_before >= 0:
                tp = 0
            elif not enq_any and deq == 0:
                tp = 2
            else:
                tp = 3
            if deq != 0 and oldest_before >= 0 and (deq & (1 << oldest_before)):
                tt = 0
            elif enq_any:
                tt = 2
            elif deq == 0:
                tt = 4
            else:
                tt = 5
            tc = 1 if (enq_any and ready != 0) else 2
        else:
            if prev_del_oldest and alive != 0 and ready != 0 and (ready & ~alive) == 0:
                tp = 1
            elif not enq_any and deq == 0:
                tp = 2
            else:
                tp = 3
            if prev_del_oldest:
                tt = 1
            elif prev_valid and any(int(v) != 0 for v in obs.prev_enq):
                tt = 3
            elif deq == 0 and not enq_any:
                tt = 4
            else:
                tt = 5
            if prev_del_oldest and alive != 0 and ready != 0 and (ready & ~alive) == 0:
                tc = 0
            else:
                tc = 2
        return {"timing_phase": tp, "timing_transition": tt, "timing_cross": tc}

    @staticmethod
    def _overlap_fields(
        obs: BeatObservation,
        phase: str,
        alive: int,
        order: Sequence[int],
        enq_ports: Sequence[int],
        ids: Sequence[int],
        reuse_ids: Sequence[int],
        suppressed_before: set,
        pending_suppressed_before: set,
    ) -> Dict[str, int]:
        ready = int(obs.ready)
        cur_overlap = overlap_kind_for(enq_ports, int(obs.deq))
        port = enq_port_index(enq_ports)
        suppressed_reuse = bool(reuse_ids and (suppressed_before & set(reuse_ids)))
        selected = oldest_in(ready, order) if ready != 0 else -1

        if phase == "pre":
            if cur_overlap == 1:
                result = 0
            elif selected >= 0 and selected in pending_suppressed_before:
                result = 3
            elif suppressed_reuse and selected in reuse_ids:
                result = 3
            else:
                result = 4
        else:
            if cur_overlap == 1:
                result = 1
            elif cur_overlap == 2:
                result = 2
            elif selected >= 0 and selected in pending_suppressed_before:
                result = 3
            elif suppressed_reuse and selected in reuse_ids:
                result = 3
            else:
                result = 4

        if phase == "pre" and cur_overlap == 1:
            oc = 0
        elif phase == "post" and cur_overlap == 1:
            post_alive = int(obs.post_alive)
            oldest_post = oldest_in(ready, obs.post_order)
            new_bits = sum(1 << i for i in ids)
            if (post_alive != 0 and ready != 0 and (ready & ~post_alive) == 0
                    and oldest_post >= 0 and not (new_bits & (1 << oldest_post))):
                oc = 1
            else:
                oc = 5
        elif phase == "post" and cur_overlap == 2:
            oc = 2 if port == 0 else (3 if port == 1 else (4 if port == 2 else 5))
        else:
            oc = 5

        return {
            "overlap_kind": cur_overlap,
            "overlap_ports": 3 if port < 0 else port,
            "overlap_result": result,
            "overlap_cross": oc,
        }

    @staticmethod
    def _pool_fields(ready: int, alive: int, order: Sequence[int]) -> Dict[str, int]:
        selected = oldest_in(ready, order) if ready != 0 else 12
        fill = 0 if alive == 0 else (2 if popcount(alive) == 12 else 1)
        ik = order_kind(order)
        if selected == 12:
            endpoint = 3
            cross = 0
        else:
            endpoint = 0 if selected == 0 else (1 if selected == 11 else 2)
            if selected == 0 and order and order[0] == 0:
                cross = 1
            elif selected == 11 and order and order[0] == 11:
                cross = 2
            elif len(order) == 12:
                cross = 3
            elif ik == 2:
                cross = 4
            else:
                cross = 5
        return {
            "selected_slot": selected,
            "pool_fill": fill,
            "insert_order_kind": ik,
            "pool_endpoint": endpoint,
            "pool_cross": cross,
        }

    def _reset_fields(
        self,
        obs: BeatObservation,
        alive: int,
        order: Sequence[int],
        io_out: int,
        was_reset_seen: bool,
    ) -> Dict[str, int]:
        ready = int(obs.ready)
        sel = selection_domain(io_out)
        enq_any = any(int(v) != 0 for v in (obs.enq_0, obs.enq_1, obs.enq_2))
        state_change = enq_any or int(obs.deq) != 0
        if int(obs.reset):
            ctx = 0 if int(obs.pre_alive) == 0 else 1
            result = 2
            rebuild = 2
        elif was_reset_seen:
            if state_change:
                ctx = 4
                result = 3
            elif ready == 0 and io_out == 0:
                ctx = 2
                result = 0
            elif ready != 0 and sel == 1:
                ctx = 3
                result = 1
            else:
                ctx = 4
                result = 3
            if ready != 0 and sel == 1:
                if self._reset_old_order and tuple(order) and tuple(order) != tuple(self._reset_old_order):
                    rebuild = 0
                else:
                    rebuild = 1
            else:
                rebuild = 2
        else:
            ctx = 4
            if state_change:
                result = 3
            elif ready == 0 and io_out == 0:
                result = 0
            elif ready != 0 and sel == 1:
                result = 1
            else:
                result = 3
            rebuild = 2
        return {
            "reset_context": ctx,
            "reset_result_domain": result,
            "reset_rebuild_order": rebuild,
        }

    def _reuse_fields(
        self,
        obs: BeatObservation,
        reuse_ids: Sequence[int],
        io_out: int,
        order: Sequence[int],
        pending_reused_before: set,
    ) -> Dict[str, int]:
        ready = int(obs.ready)
        sel = selection_domain(io_out)
        selected = oldest_in(ready, order) if ready != 0 else -1
        if not reuse_ids:
            kind = 0
        elif self._reuse_count == 1:
            kind = 1
        elif self._reuse_count == 2:
            kind = 2
        elif len(self._reuse_slots) >= 12:
            kind = 4
        else:
            kind = 3

        if sel >= 0 and ready != 0 and selected in pending_reused_before:
            result = 1
        elif reuse_ids and sel >= 0 and ready != 0 and (selected in reuse_ids):
            result = 1
        elif (reuse_ids and order
              and all(r in order for r in reuse_ids)
              and any(order.index(r) >= len(obs.pre_order) for r in reuse_ids)):
            result = 0
        elif tuple(order[:len(obs.pre_order)]) == tuple(obs.pre_order):
            result = 2
        else:
            result = 3

        if reuse_ids:
            if self._reuse_count == 1:
                cross = 0
            elif len(self._reuse_slots) >= 12:
                cross = 2
            else:
                cross = 1
        else:
            cross = 3
        return {"reuse_kind": kind, "reuse_result": result, "reuse_cross": cross}

    @staticmethod
    def _hold_fields(
        obs: BeatObservation,
        alive: int,
        order: Sequence[int],
        io_out: int,
        prev_valid: bool,
        prev_was_idle: bool,
    ) -> Dict[str, int]:
        enq_any = any(int(v) != 0 for v in (obs.enq_0, obs.enq_1, obs.enq_2))
        deq = int(obs.deq)
        ready = int(obs.ready)
        prev_ready = int(obs.prev_ready)
        prev_alive = int(obs.prev_alive)
        prev_io_out = int(obs.prev_io_out)
        prev_order = tuple(obs.prev_order)
        idle = (not enq_any) and deq == 0 and prev_valid

        if idle:
            if ready == alive and prev_ready != prev_alive:
                hk = 2
            elif ready != prev_ready:
                hk = 1
            elif prev_was_idle and io_out == prev_io_out:
                hk = 3
            else:
                hk = 0
            if ready == prev_ready and io_out == prev_io_out:
                hr = 0
            elif tuple(order) == prev_order:
                hr = 1
            else:
                hr = 2
        else:
            hk = 4
            hr = 2

        if hk == 3:
            hc = 0
        elif hk == 2:
            hc = 1
        else:
            hc = 2
        return {"hold_kind": hk, "hold_result": hr, "hold_cross": hc}


# ---------------------------------------------------------------------------
# Factory and static traceability self-check (does not replace runtime compare)
# ---------------------------------------------------------------------------

EXPECTED_REQUIREMENTS: Tuple[str, ...] = (
    "AGE-RESET", "AGE-ORDER", "AGE-READY", "AGE-REMOVE", "AGE-OVERLAP",
    "AGE-REUSE", "AGE-TIMING", "AGE-HOLD", "AGE-POOL",
)

EXPECTED_CHECKPOINTS: Tuple[str, ...] = (
    "C-RESET", "C-ORDER", "C-READY", "C-REMOVE", "C-OVERLAP",
    "C-REUSE", "C-TIMING", "C-HOLD", "C-POOL",
)

EXPECTED_ACTIVE_SCENARIOS: Tuple[str, ...] = (
    "S-RESET-INIT", "S-RESET-ACTIVE",
    "S-ORDER-SINGLE", "S-ORDER-MULTI",
    "S-READY-DOMAINS", "S-REMOVE-SINGLE-MULTI",
    "S-OVERLAP-DIFF", "S-OVERLAP-SAME",
    "S-REUSE-ROUNDS", "S-TIMING-PRE-POST",
    "S-HOLD-IDLE-READY", "S-POOL-RTL12",
)

EXPECTED_OUT_OF_DOMAIN: Tuple[str, ...] = (
    "S-POOL-40", "S-ILLEGAL-READY", "S-STALE-READY-POSTEDGE",
)


def create_coverage(instance_prefix: str = "agedetector36") -> AgeCoverage:
    """Create one per-test AgeCoverage with fresh instantiated groups."""
    return AgeCoverage(instance_prefix=instance_prefix)


def coverage_traceability_issues() -> List[str]:
    """Return static traceability problems; empty means coverage ledger is consistent.

    This checks group/requirement/checkpoint/scenario ID association only. It
    never proves functional correctness or that any sample was actually taken.
    """
    issues: List[str] = []
    if set(FUNCTIONAL_GROUPS) != set(GROUP_TRACEABILITY):
        issues.append("FUNCTIONAL_GROUPS keys differ from GROUP_TRACEABILITY keys")
    covered_reqs = {meta["requirement"] for meta in GROUP_TRACEABILITY.values()}
    covered_cps = {meta["checkpoint"] for meta in GROUP_TRACEABILITY.values()}
    covered_scen = {s for meta in GROUP_TRACEABILITY.values() for s in meta["scenarios"]}
    for req in EXPECTED_REQUIREMENTS:
        if req not in covered_reqs:
            issues.append(f"requirement not mapped to a coverage group: {req}")
    for cp in EXPECTED_CHECKPOINTS:
        if cp not in covered_cps:
            issues.append(f"checkpoint not mapped to a coverage group: {cp}")
    for scen in EXPECTED_ACTIVE_SCENARIOS:
        if scen not in covered_scen:
            issues.append(f"active scenario not mapped to a coverage group: {scen}")
    for item in OUT_OF_DOMAIN_ITEMS:
        scen = item.get("scenario", "")
        if scen in covered_scen:
            issues.append(f"out-of-domain/gap scenario must not have functional bins: {scen}")
    ood_scen = {item.get("scenario") for item in OUT_OF_DOMAIN_ITEMS}
    for scen in EXPECTED_OUT_OF_DOMAIN:
        if scen not in ood_scen:
            issues.append(f"out-of-domain/gap scenario not documented: {scen}")
    return issues


# Planned sampling contract: checkpoint -> coverage group -> legal entry/phase/validity.
# The comparison owner is the independent checker/monitor in the environment
# stage; this coverage module only consumes legal, compared BeatObservation
# snapshots and never replaces the comparison.
CHECKPOINT_SAMPLING_CONTRACT: Dict[str, Dict[str, str]] = {
    "C-RESET": {
        "requirement": "AGE-RESET",
        "group_id": "G-RESET",
        "stimulus_entry": "reset=1 with enq/deq/ready=0 (initial or active), release then legal re-enqueue",
        "sampling_phase": "DriveStable pre-edge and post-edge snapshots via BeatObservation",
        "validity": "reset legal inputs all zero; post-reset io_ready is an alive subset",
        "comparison_owner": "independent ordered-ID model vs io_out[11:0] (monitor/checker, later stage)",
    },
    "C-ORDER": {
        "requirement": "AGE-ORDER",
        "group_id": "G-ORDER",
        "stimulus_entry": "legal one-hot enq on port 0/1/2 single, pair, sparse or triple",
        "sampling_phase": "DriveStable pre-edge and post-edge snapshots",
        "validity": "reset=0, distinct non-empty enq IDs, ready subset of alive",
        "comparison_owner": "independent arrival-order list vs io_out[11:0] (monitor/checker, later stage)",
    },
    "C-READY": {
        "requirement": "AGE-READY",
        "group_id": "G-READY",
        "stimulus_entry": "legal ready subsets: empty, single, all, mask global oldest, other subset, restore",
        "sampling_phase": "DriveStable pre-edge and post-edge snapshots",
        "validity": "ready subset of current alive; no illegal non-alive ready",
        "comparison_owner": "oldest eligible in independent order vs io_out[11:0] (monitor/checker, later stage)",
    },
    "C-REMOVE": {
        "requirement": "AGE-REMOVE",
        "group_id": "G-REMOVE",
        "stimulus_entry": "legal io_deq bitmap: oldest, non-oldest, multi, all, non-alive idempotent",
        "sampling_phase": "pre-edge old state and post-edge legal successor only",
        "validity": "post-edge compared only when ready belongs to post-delete alive set; stale-ready post excluded",
        "comparison_owner": "independent list delete + selection vs io_out[11:0] (monitor/checker, later stage)",
    },
    "C-OVERLAP": {
        "requirement": "AGE-OVERLAP",
        "group_id": "G-OVERLAP",
        "stimulus_entry": "same-cycle enq+deq on different IDs and same ID; later independent enq",
        "sampling_phase": "pre-edge old state and post-edge legal selection",
        "validity": "same-ID delete priority; post ready subset of post-delete alive set",
        "comparison_owner": "independent atomic delete-then-append lifecycle model vs io_out[11:0] (later stage)",
    },
    "C-REUSE": {
        "requirement": "AGE-REUSE",
        "group_id": "G-REUSE",
        "stimulus_entry": "delete an ID then independently enqueue the same ID; multi-round and 12-slot cycle",
        "sampling_phase": "pre-edge and post-edge snapshots on legal compared beats",
        "validity": "old lifecycle deleted; reused ID is alive subset; ready subset alive",
        "comparison_owner": "independent arrival-order list with delete+append vs io_out[11:0] (later stage)",
    },
    "C-TIMING": {
        "requirement": "AGE-TIMING",
        "group_id": "G-TIMING",
        "stimulus_entry": "delete current oldest ready item with other ready items, then legal successor query",
        "sampling_phase": "pre-edge (old registered age) and post-edge (new age) separately",
        "validity": "pre uses old state; post compared only when ready belongs to new alive set",
        "comparison_owner": "independent pre/post model vs io_out[11:0] (monitor/checker, later stage)",
    },
    "C-HOLD": {
        "requirement": "AGE-HOLD",
        "group_id": "G-HOLD",
        "stimulus_entry": "idle beats with enq=deq=0; ready-only changes and restore",
        "sampling_phase": "pre-edge and post-edge snapshots",
        "validity": "no enq/deq state update; ready subset alive",
        "comparison_owner": "unchanged independent order vs repeated io_out[11:0] (monitor/checker, later stage)",
    },
    "C-POOL": {
        "requirement": "AGE-POOL",
        "group_id": "G-POOL",
        "stimulus_entry": "all 12 RTL slots 0..11 inserted/selected incl. endpoints 0/11 and full/disorder order",
        "sampling_phase": "pre-edge and post-edge snapshots",
        "validity": "12-entry RTL observable domain only; 40-entry slots 12..39 are out-of-domain/open",
        "comparison_owner": "independent 12-slot order model vs io_out[11:0] (monitor/checker, later stage)",
    },
}


def sampling_contract_issues() -> List[str]:
    """Return checkpoint-to-sampling-contract association problems (static only)."""
    issues: List[str] = []
    if set(CHECKPOINT_SAMPLING_CONTRACT) != set(EXPECTED_CHECKPOINTS):
        issues.append("CHECKPOINT_SAMPLING_CONTRACT keys differ from expected design checkpoints")
    for cp, meta in CHECKPOINT_SAMPLING_CONTRACT.items():
        gid = meta.get("group_id", "")
        if gid not in FUNCTIONAL_GROUPS:
            issues.append(f"checkpoint {cp} references unknown coverage group {gid}")
            continue
        if GROUP_TRACEABILITY[gid]["checkpoint"] != cp:
            issues.append(f"checkpoint {cp} group {gid} mismatch in GROUP_TRACEABILITY")
        if GROUP_TRACEABILITY[gid]["requirement"] != meta.get("requirement"):
            issues.append(f"checkpoint {cp} requirement mismatch for group {gid}")
        for key in ("stimulus_entry", "sampling_phase", "validity", "comparison_owner"):
            if not str(meta.get(key, "")).strip():
                issues.append(f"checkpoint {cp} missing sampling contract field {key}")
    return issues


# Coverage policy: default Toffee goal/threshold semantics are kept unchanged.
# No bin is deleted, no goal is lowered, and no ignore/weight override is used.
# Crosses are explicit flattened cover points (closed category enums) computed
# from observable ports and independent model state, so each cross cell has a
# single deterministic bin and can be audited without implicit CrossDef range
# expansion. Revision of any bin requires a documented basis and impact review.
COVERAGE_POLICY: Dict[str, str] = {
    "goal": "default per-group/per-point goal (100%) unchanged; no explicit lowering",
    "hit_threshold": "every functional bin in the official JSON must be hit by legal compared beats",
    "weight": "default weight; no per-point/group weight override",
    "ignore": "no ignored bins or groups; G-AUX-SELFCHECK uses capture=False and is not in the official functional report",
    "cross_semantics": "crosses are explicit CoverPointDef category enums (order_cross, ready_cross, remove_cross, "
                       "overlap_cross, timing_cross, hold_cross, reuse_cross, pool_cross); each cell is a closed bin",
    "revision_policy": "do not delete bins or relax targets for green results; document basis and impact before revising",
}


def coverage_policy_issues() -> List[str]:
    """Return static coverage-policy sanity issues; empty means policy is recorded."""
    issues: List[str] = []
    required = ("goal", "hit_threshold", "weight", "ignore", "cross_semantics", "revision_policy")
    for key in required:
        if not str(COVERAGE_POLICY.get(key, "")).strip():
            issues.append(f"COVERAGE_POLICY missing {key}")
    if AUXILIARY_GROUPS.get("G-AUX-SELFCHECK") is not G_AUX_SELFCHECK:
        issues.append("auxiliary self-check group is not registered with capture=False definition")
    return issues
