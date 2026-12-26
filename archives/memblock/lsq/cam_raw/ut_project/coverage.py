"""Functional coverage model for the LqPAddrModule_1 CAM DUT.

Requirements, behavior groups, checkpoints and scenarios are taken from
`ut_project/docs/spec/design/LqPAddrModule_1.md` and
`ut_project/docs/spec/verification/LqPAddrModule_1.md` (all candidate behavior is
`inferred`/`open` because this derive-mode task has no independent authoritative
specification yet).

Traceability of the seven active CoverGroupDef declarations:

+---------------------+--------------+-----------+---------------------------+---------------------------------------------------------------+
| group               | requirement  | behavior  | checkpoints               | scenarios / observation object                                |
+=====================+==============+===========+===========================+===============================================================+
| LqPAddrModule_1.write  | CAM-WRITE | G-WRITE   | C-WRITE                   | S-WRITE-SLOTS, S-WRITE-MULTIPORT; legal write ports accepted |
|                     |              |           |                           | at the rising edge and full 56-bit masks of both query ports  |
|                     |              |           |                           | after numWDelay=2 visibility                                  |
+---------------------+--------------+-----------+---------------------------+---------------------------------------------------------------+
| LqPAddrModule_1.timing | CAM-TIMING | G-TIMING | C-TIMING                  | S-TIMING-PHASE; full 56-bit masks at N before, N after /     |
|                     |              |           |                           | N+1 before, and N+1 after stable combinational windows       |
+---------------------+--------------+-----------+---------------------------+---------------------------------------------------------------+
| LqPAddrModule_1.hold   | CAM-HOLD   | G-HOLD   | C-HOLD                    | S-HOLD-DISABLED; poisoned disabled write ports and drained   |
|                     |              |           |                           | in-flight writes compared against the independent model       |
+---------------------+--------------+-----------+---------------------------+---------------------------------------------------------------+
| LqPAddrModule_1.match  | CAM-MATCH  | G-MATCH  | C-MATCH                   | S-MATCH-SET, S-MATCH-BITWALK; complete 56-bit hit sets and    |
|                     |              |           |                           | 24-bit bit-walk with bit 0/23 and all-zero/all-one boundaries |
+---------------------+--------------+-----------+---------------------------+---------------------------------------------------------------+
| LqPAddrModule_1.ports  | CAM-PORTS  | G-PORTS  | C-PORTS                   | S-PORTS-INDEPENDENT; both query ports sampled in one stable  |
|                     |              |           |                           | phase with independent keys and checkLine modes               |
+---------------------+--------------+-----------+---------------------------+---------------------------------------------------------------+
| LqPAddrModule_1.scope  | CAM-SCOPE  | G-SCOPE  | C-SCOPE                   | S-SCOPE-LINE; checkLine=0 (24-bit equality) vs checkLine=1   |
|                     |              |           |                           | ([23:2] equality) across low-word values and key relations    |
+---------------------+--------------+-----------+---------------------------+---------------------------------------------------------------+
| LqPAddrModule_1.reuse  | CAM-REUSE  | G-REUSE  | C-REUSE                   | S-REUSE-ORDER; accepted rewrite history, interleaved banks,   |
|                     |              |           |                           | cross-port overwrite and old/new key checks                   |
+---------------------+--------------+-----------+---------------------------+---------------------------------------------------------------+

CAM-ILLEGAL / G-ILLEGAL (C-ILLEGAL, S-ILLEGAL-OOB, S-ILLEGAL-MULTIWRITE) is
open/deferred by contract: out-of-range write addresses (56..63) and same-cycle
same-address multi-write have no independent expected behavior, so they are
deliberately not modeled as active functional coverage bins and are never
sampled as normal stimulus.

Sampling method for every group: transaction-snapshot sampling.  A monitor or
checker that consumes the real DUT ports captures the accepted transaction and
the stable combinational masks, compares the full 56-bit masks slot-by-slot
against the independent 56x24 storage model, and only then calls the
corresponding `CoverageModel.sample_*` method in that same consumption path.
No bin is credited from stimulus intent, a transaction label or a raw pin write
alone.  `capture=True` (the default) registers formal groups for the runner's
functional coverage JSON; coverage self-checks should instantiate
`CoverageModel(capture=False)` so auxiliary sampling never enters the formal
report.

Goal, threshold and cross semantics:

- Every CoverGroupDef, CoverPointDef and CrossDef uses the task default goal of
  100% and weight 1.  No ignore or illegal bins are declared in the active
  groups; CAM-ILLEGAL stays deferred instead of being hidden in a bin.
- Crosses use `include` only for legal expectation pairs from the design
  contract (for example, the N-after/N+1-before window must still show the old
  key); impossible or wrong expectations are not counted as legal coverage and
  are rejected by the independent comparison instead.
- Native thresholds remain the task default (line/branch/toggle 90%); this
  file only defines functional coverage and never changes native targets.

Checkpoint-to-sampling contract (all entries are sampled in the single
monitor/checker consumption path only after the complete 56-bit masks from the
real query ports match the independent 56x24 storage model):

- C-WRITE / S-WRITE-SLOTS, S-WRITE-MULTIPORT: legal stimulus is io_wen_i=1
  with io_waddr_i in 0..55, distinct same-cycle enabled addresses and 24-bit
  io_wdata_i; sampling phase is the accepting rising edge N followed by the
  stable combinational window after numWDelay=2 visibility; valid condition is
  slot-by-slot equality of both 56-bit masks with the independent model (all
  other slots hold their old model keys); comparison location is the DUT
  monitor/checker; interface is `CoverageModel.sample_write(enabled, edge=...)`.
- C-TIMING / S-TIMING-PHASE: legal stimulus is a legal single- or multi-port
  write with a key distinguishable from the old stored key, with stable query
  inputs; sampling phase is the stable windows before N, after N and before
  N+1, and after N+1; valid condition is full-mask match against the
  numWDelay=2 history model at each phase; interface is
  `CoverageModel.sample_timing(...)`.
- C-HOLD / S-HOLD-DISABLED: legal stimulus is idle writes, poisoned payload on
  disabled ports (io_wen_i=0) and legal writes followed by at least two drain
  edges; sampling phase is each stable window after the corresponding edge;
  valid condition is full-mask equality with the model that ignores disabled
  payload; interface is `CoverageModel.sample_hold(...)`.
- C-MATCH / S-MATCH-SET, S-MATCH-BITWALK: legal stimulus is stored-key set plus
  no-hit/single-hit/multi-slot-same-key/cross-bank-same-key queries and the
  24-bit bit-walk positive/negative keys including all-zero/all-one boundaries;
  sampling phase is the stable combinational output after query input
  propagation; valid condition is full-mask equality for the compared query
  port; interface is `CoverageModel.sample_match(...)`.
- C-PORTS / S-PORTS-INDEPENDENT: legal stimulus is same-phase different query
  keys/modes on io_violationMdata_0/1 and io_violationCheckLine_0/1; sampling
  phase is one shared stable combinational window for both ports; valid
  condition is both 56-bit masks equal their own independent-model masks and
  the cross-port classification reflects the observed sets; interface is
  `CoverageModel.sample_ports(...)`.
- C-SCOPE / S-SCOPE-LINE: legal stimulus is checkLine=0/1 with same-key,
  same-line-different-word and different-line query keys against stored keys
  covering low 2 bits 00/01/10/11; sampling phase is the stable combinational
  output; valid condition is full-mask equality per query port plus the rule
  hit_result consistent with the independent bit-segment model; interface is
  `CoverageModel.sample_scope(...)`.
- C-REUSE / S-REUSE-ORDER: legal stimulus is an accepted rewrite history
  (adjacent-cycle, delayed, cross-port, cross-bank interleaved) with distinct
  same-cycle addresses; sampling phase is each visible window and the drained
  final window; valid condition is full-mask equality showing old-key
  revocation and new-key activation with the last accepted writer; interface is
  `ReuseTracker` + `CoverageModel.sample_reuse_rewrite(...)` and
  `CoverageModel.sample_reuse_query(...)`.
- C-ILLEGAL / S-ILLEGAL-OOB, S-ILLEGAL-MULTIWRITE: open/deferred; no legal
  sampling entry or active bins until the design owner confirms the contract.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    CrossDef,
    Iff,
)

SLOT_COUNT = 56
NUM_WBANKS = 8
ENTRIES_PER_BANK = 7
NUM_WRITE_PORTS = 3
NUM_CAM_PORTS = 2
KEY_WIDTH = 24
KEY_MASK = (1 << KEY_WIDTH) - 1

# Exact checkpoint IDs from `docs/spec/design/LqPAddrModule_1.md` (the
# coverage_checks batch checker collects these literal identifiers from the
# coverage model and reconciles them with the design checkpoints).
CHECKPOINT_C_WRITE = "C-WRITE"
CHECKPOINT_C_TIMING = "C-TIMING"
CHECKPOINT_C_HOLD = "C-HOLD"
CHECKPOINT_C_MATCH = "C-MATCH"
CHECKPOINT_C_PORTS = "C-PORTS"
CHECKPOINT_C_SCOPE = "C-SCOPE"
CHECKPOINT_C_REUSE = "C-REUSE"
CHECKPOINT_C_ILLEGAL = "C-ILLEGAL"
CHECKPOINT_IDS = (
    CHECKPOINT_C_WRITE,
    CHECKPOINT_C_TIMING,
    CHECKPOINT_C_HOLD,
    CHECKPOINT_C_MATCH,
    CHECKPOINT_C_PORTS,
    CHECKPOINT_C_SCOPE,
    CHECKPOINT_C_REUSE,
    CHECKPOINT_C_ILLEGAL,
)
# C-ILLEGAL is associated with the open/deferred CAM-ILLEGAL requirement and has
# no active functional bins or legal sampling entry; see the module docstring.
DEFERRED_CHECKPOINTS = (CHECKPOINT_C_ILLEGAL,)

# Adjacent slot pairs whose banks differ under the real contiguous bank mapping
# bank = slot // ENTRIES_PER_BANK (design/spec: 8 banks x 7 entries; RTL
# LoadQueueData.scala:79-81,111-117).  Note that the prose in the verification
# scenario lists "7/8" and "54/55"; by the actual mapping those pairs are in the
# same bank, so the model classifies bank boundaries from the real mapping.
BANK_BOUNDARY_SLOTS = frozenset(
    boundary
    for bank in range(NUM_WBANKS - 1)
    for boundary in (bank * ENTRIES_PER_BANK + ENTRIES_PER_BANK - 1,
                     (bank + 1) * ENTRIES_PER_BANK)
)


def bank_of(slot: int) -> int:
    """Return the physical write bank containing `slot` (0..55)."""
    if not 0 <= slot < SLOT_COUNT:
        raise ValueError(f"slot out of legal range 0..{SLOT_COUNT - 1}: {slot}")
    return slot // ENTRIES_PER_BANK


def _slot_bins() -> dict:
    return {f"slot_{slot}": Bin.values(slot) for slot in range(SLOT_COUNT)}


def _bit_bins() -> dict:
    return {f"bit_{bit}": Bin.values(bit) for bit in range(KEY_WIDTH)}


# ---------------------------------------------------------------------------
# Field value codes (bin labels are used in coverage reports; sample payloads
# use these stable integer codes)
# ---------------------------------------------------------------------------

WRITE_PORT_SET_VALUES = {
    "p0_only": 0b001,
    "p1_only": 0b010,
    "p2_only": 0b100,
    "p0_p1": 0b011,
    "p0_p2": 0b101,
    "p1_p2": 0b110,
    "p0_p1_p2": 0b111,
}

WRITE_RELATION_VALUES = {
    "single": 0,
    "same_bank_contiguous": 1,
    "same_bank_noncontiguous": 2,
    "boundary_cross_bank": 3,
    "cross_bank_nonadjacent": 4,
    "first_last_0_55": 5,
}

TIMING_PHASE_VALUES = {
    "before_accept_n": 0,
    "after_accept_n_before_n1": 1,
    "after_n1": 2,
}

TIMING_WIDTH_VALUES = {"single_port": 0, "multi_port": 1}
TIMING_VISIBLE_KEY_VALUES = {"old_key": 0, "new_key": 1}

HOLD_WINDOW_VALUES = {
    "idle_no_writes": 0,
    "poisoned_disabled_port": 1,
    "drained_after_writes": 2,
}

POISON_ADDR_CLASS_VALUES = {
    "in_range_other": 0,
    "bank_boundary": 1,
    "out_of_range_56_63": 2,
}

POISON_ACTIVITY_VALUES = {
    "disabled_only": 0,
    "mixed_with_legal_write": 1,
}

MATCH_RESULT_CLASS_VALUES = {
    "no_hit": 0,
    "single_hit": 1,
    "multi_hit_same_bank": 2,
    "multi_hit_cross_bank": 3,
}

KEY_BOUNDARY_VALUES = {
    "other_key": 0,
    "all_zero_key": 1,
    "all_one_key": 2,
}

BIT_WALK_POLARITY_VALUES = {
    "positive_exact_match": 0,
    "negative_single_bit_flip": 1,
}

PORT_HIT_PATTERN_VALUES = {
    "both_miss": 0,
    "query_0_hit": 1,
    "query_1_hit": 2,
    "both_hit": 3,
}

PORT_MODE_PATTERN_VALUES = {
    "both_word_mode": 0,
    "query_0_line_query_1_word": 1,
    "query_0_word_query_1_line": 2,
    "both_line_mode": 3,
}

PORT_KEY_RELATION_VALUES = {
    "same_query_key": 0,
    "different_query_keys": 1,
}

PORT_HIT_SET_RELATION_VALUES = {
    "identical_hit_sets": 0,
    "disjoint_hit_sets": 1,
    "overlapping_nonidentical_sets": 2,
}

SCOPE_KEY_RELATION_VALUES = {
    "same_key": 0,
    "same_line_diff_word": 1,
    "different_line": 2,
}

SCOPE_HIT_RESULT_VALUES = {"miss": 0, "hit": 1}

REUSE_EVENT_VALUES = {"rewrite_event": 0, "query_evidence": 1}

REUSE_RELATION_VALUES = {
    "adjacent_same_port": 0,
    "adjacent_cross_port": 1,
    "delayed_same_port": 2,
    "delayed_cross_port": 3,
}

INTERLEAVE_VALUES = {"no_interleave": 0, "cross_bank_interleave": 1}
REUSE_CHECKED_KEY_VALUES = {
    "old_key_after_rewrite": 0,
    "new_key_after_rewrite": 1,
}
REUSE_PHASE_VALUES = {"during_sequence_visible": 0, "after_drain": 1}
HIT_RESULT_VALUES = {"miss": 0, "hit": 1}


# ---------------------------------------------------------------------------
# Classifiers used by the sampling interface
# ---------------------------------------------------------------------------


def classify_write_relation(slots: Sequence[int]) -> int:
    """Classify the set of legal enabled write addresses on one rising edge."""
    ordered = sorted(slots)
    if not ordered:
        raise ValueError("at least one legal enabled write is required")
    if len(set(ordered)) != len(ordered):
        raise ValueError(f"same-cycle write addresses must be distinct: {ordered}")
    for slot in ordered:
        bank_of(slot)
    if len(ordered) == 1:
        return WRITE_RELATION_VALUES["single"]
    if ordered[0] == 0 and ordered[-1] == SLOT_COUNT - 1:
        return WRITE_RELATION_VALUES["first_last_0_55"]
    banks = {bank_of(slot) for slot in ordered}
    adjacent = set(ordered)
    for left in ordered:
        if left + 1 in adjacent and bank_of(left) != bank_of(left + 1):
            return WRITE_RELATION_VALUES["boundary_cross_bank"]
    if len(banks) == 1:
        if ordered[-1] - ordered[0] == len(ordered) - 1:
            return WRITE_RELATION_VALUES["same_bank_contiguous"]
        return WRITE_RELATION_VALUES["same_bank_noncontiguous"]
    return WRITE_RELATION_VALUES["cross_bank_nonadjacent"]


def classify_hit_mask(mask: int) -> int:
    """Classify an observed 56-bit mask into the CAM-MATCH result domain."""
    if not 0 <= mask < (1 << SLOT_COUNT):
        raise ValueError(f"mask must be 56-bit: {mask!r}")
    bits = [slot for slot in range(SLOT_COUNT) if (mask >> slot) & 1]
    if not bits:
        return MATCH_RESULT_CLASS_VALUES["no_hit"]
    if len(bits) == 1:
        return MATCH_RESULT_CLASS_VALUES["single_hit"]
    if len({bank_of(slot) for slot in bits}) == 1:
        return MATCH_RESULT_CLASS_VALUES["multi_hit_same_bank"]
    return MATCH_RESULT_CLASS_VALUES["multi_hit_cross_bank"]


def classify_key_boundary(key: int) -> int:
    if not 0 <= key <= KEY_MASK:
        raise ValueError(f"query key must be 24-bit: {key!r}")
    if key == 0:
        return KEY_BOUNDARY_VALUES["all_zero_key"]
    if key == KEY_MASK:
        return KEY_BOUNDARY_VALUES["all_one_key"]
    return KEY_BOUNDARY_VALUES["other_key"]


def classify_poison_addr(addr: int) -> int:
    if not 0 <= addr <= 63:
        raise ValueError(f"write address must fit 6 bits: {addr!r}")
    if addr >= SLOT_COUNT:
        return POISON_ADDR_CLASS_VALUES["out_of_range_56_63"]
    if addr in BANK_BOUNDARY_SLOTS:
        return POISON_ADDR_CLASS_VALUES["bank_boundary"]
    return POISON_ADDR_CLASS_VALUES["in_range_other"]


def classify_scope_relation(query_key: int, stored_key: int) -> int:
    if not 0 <= query_key <= KEY_MASK or not 0 <= stored_key <= KEY_MASK:
        raise ValueError("query_key and stored_key must be 24-bit")
    if query_key == stored_key:
        return SCOPE_KEY_RELATION_VALUES["same_key"]
    if (query_key >> 2) == (stored_key >> 2):
        return SCOPE_KEY_RELATION_VALUES["same_line_diff_word"]
    return SCOPE_KEY_RELATION_VALUES["different_line"]


# ---------------------------------------------------------------------------
# Cover group definitions (one group per active behavior group)
# ---------------------------------------------------------------------------

WRITE_GROUP = CoverGroupDef(
    name="write",
    description=(
        CHECKPOINT_C_WRITE + " / G-WRITE / CAM-WRITE / S-WRITE-SLOTS, S-WRITE-MULTIPORT. "
        "Observes legal enabled write ports (io_wen_0..2, io_waddr_0..2, "
        "io_wdata_0..2) at the rising-edge acceptance and the complete 56-bit "
        "masks of both query ports after numWDelay=2 visibility, compared "
        "slot-by-slot against the independent 56x24 storage model."
    ),
    points=(
        CoverPointDef(
            "ports_enabled",
            {name: Bin.values(value) for name, value in WRITE_PORT_SET_VALUES.items()},
            description=(
                "C-WRITE / CAM-WRITE / S-WRITE-MULTIPORT: enabled write-port "
                "subset on the accepted rising edge (single port and multi-port)."
            ),
        ),
        CoverPointDef(
            "addr_relation",
            {name: Bin.values(value) for name, value in WRITE_RELATION_VALUES.items()},
            description=(
                "C-WRITE / S-WRITE-MULTIPORT: single, same-bank contiguous or "
                "noncontiguous, cross-bank boundary, cross-bank and first/last "
                "slot address relations."
            ),
        ),
        CoverPointDef(
            "p0_slot",
            _slot_bins(),
            iff=Iff.equals("p0_enabled", 1),
            description="C-WRITE / S-WRITE-SLOTS: slot 0..55 accepted via write port 0.",
        ),
        CoverPointDef(
            "p1_slot",
            _slot_bins(),
            iff=Iff.equals("p1_enabled", 1),
            description="C-WRITE / S-WRITE-SLOTS: slot 0..55 accepted via write port 1.",
        ),
        CoverPointDef(
            "p2_slot",
            _slot_bins(),
            iff=Iff.equals("p2_enabled", 1),
            description="C-WRITE / S-WRITE-SLOTS: slot 0..55 accepted via write port 2.",
        ),
    ),
)


TIMING_GROUP = CoverGroupDef(
    name="timing",
    description=(
        CHECKPOINT_C_TIMING + " / G-TIMING / CAM-TIMING / S-TIMING-PHASE. Observes the "
        "complete 56-bit masks of both query ports in stable combinational "
        "windows before the accepting edge N, after N and before N+1, and "
        "after N+1; compared with the independent numWDelay=2 write-history "
        "model (old key holds for the first two windows, new key after N+1)."
    ),
    points=(
        CoverPointDef(
            "phase",
            {name: Bin.values(value) for name, value in TIMING_PHASE_VALUES.items()},
            description="C-TIMING / S-TIMING-PHASE: N-before, N-after/N+1-before, N+1-after phases.",
        ),
        CoverPointDef(
            "query_port",
            {"query_0": Bin.values(0), "query_1": Bin.values(1)},
            description="C-TIMING: both query ports are compared at every timing phase.",
        ),
        CoverPointDef(
            "write_width",
            {name: Bin.values(value) for name, value in TIMING_WIDTH_VALUES.items()},
            description="C-TIMING / S-TIMING-PHASE: single-port and multi-port accepted writes.",
        ),
        CoverPointDef(
            "visible_key",
            {name: Bin.values(value) for name, value in TIMING_VISIBLE_KEY_VALUES.items()},
            description=(
                "C-TIMING: which distinguishable stored key the observed full mask "
                "reflects after comparison with the independent model."
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "phase_x_port",
            ("phase", "query_port"),
            description="C-TIMING: all three phases on both query ports.",
        ),
        CrossDef(
            "phase_x_width",
            ("phase", "write_width"),
            description="C-TIMING: all three phases after single-port and multi-port writes.",
        ),
        CrossDef(
            "phase_x_key",
            ("phase", "visible_key"),
            include=(
                ("before_accept_n", "old_key"),
                ("after_accept_n_before_n1", "old_key"),
                ("after_n1", "new_key"),
            ),
            description=(
                "C-TIMING: legal visibility rule (N-before and N-after hold old "
                "key; N+1-after shows new key); impossible pairs excluded as "
                "illegal expectations, not coverage."
            ),
        ),
    ),
)


HOLD_GROUP = CoverGroupDef(
    name="hold",
    description=(
        CHECKPOINT_C_HOLD + " / G-HOLD / CAM-HOLD / S-HOLD-DISABLED. Observes complete "
        "56-bit masks of both query ports during idle cycles, poisoned disabled "
        "write ports (io_wen_i=0 with arbitrary address/data) and after legal "
        "writes drain for at least two rising edges; compared with the "
        "independent storage model that applies only legal enabled writes."
    ),
    points=(
        CoverPointDef(
            "hold_window",
            {name: Bin.values(value) for name, value in HOLD_WINDOW_VALUES.items()},
            description=(
                "C-HOLD / S-HOLD-DISABLED: idle hold, poisoned disabled-port "
                "payload and drained in-flight write windows are all checked."
            ),
        ),
        CoverPointDef(
            "poison_addr_class",
            {name: Bin.values(value) for name, value in POISON_ADDR_CLASS_VALUES.items()},
            iff=Iff.equals("poison_active", 1),
            description=(
                "C-HOLD / S-HOLD-DISABLED: disabled-port poison address class "
                "(in-range other, true bank boundary, out-of-range 56..63)."
            ),
        ),
        CoverPointDef(
            "poison_activity",
            {name: Bin.values(value) for name, value in POISON_ACTIVITY_VALUES.items()},
            iff=Iff.equals("poison_active", 1),
            description=(
                "C-HOLD / S-HOLD-DISABLED: poisoned disabled ports alone and "
                "mixed with legal enabled writes on another port."
            ),
        ),
    ),
)


MATCH_GROUP = CoverGroupDef(
    name="match",
    description=(
        CHECKPOINT_C_MATCH + " / G-MATCH / CAM-MATCH / S-MATCH-SET, S-MATCH-BITWALK. "
        "Observes full 56-bit masks from each real query port for no-hit, "
        "single-hit, multi-slot-same-key and cross-bank-same-key sets, plus "
        "24-bit bit-walk positive/negative samples with all-zero/all-one key "
        "boundaries; compared slot-by-slot with the independent 56x24 model."
    ),
    points=(
        CoverPointDef(
            "result_class",
            {name: Bin.values(value) for name, value in MATCH_RESULT_CLASS_VALUES.items()},
            description="C-MATCH / S-MATCH-SET: complete 56-bit hit-set class observed.",
        ),
        CoverPointDef(
            "query_port",
            {"query_0": Bin.values(0), "query_1": Bin.values(1)},
            description="C-MATCH: both query ports are compared.",
        ),
        CoverPointDef(
            "key_boundary",
            {name: Bin.values(value) for name, value in KEY_BOUNDARY_VALUES.items()},
            description="C-MATCH / S-MATCH-BITWALK: all-zero and all-one 24-bit key boundaries.",
        ),
        CoverPointDef(
            "bit_walk_bit",
            _bit_bins(),
            iff=Iff.equals("bit_walk_active", 1),
            description="C-MATCH / S-MATCH-BITWALK: bit positions 0..23 including MSB 23 and LSB 0.",
        ),
        CoverPointDef(
            "bit_walk_polarity",
            {name: Bin.values(value) for name, value in BIT_WALK_POLARITY_VALUES.items()},
            iff=Iff.equals("bit_walk_active", 1),
            description=(
                "C-MATCH / S-MATCH-BITWALK: positive exact-key sample and "
                "negative single-bit-flip sample for every bit position."
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "port_x_result",
            ("query_port", "result_class"),
            description="C-MATCH / S-MATCH-SET: all four hit-set classes on both query ports.",
        ),
        CrossDef(
            "bit_walk_matrix",
            ("bit_walk_bit", "bit_walk_polarity"),
            iff=Iff.equals("bit_walk_active", 1),
            description="C-MATCH / S-MATCH-BITWALK: 24 bit positions x positive/negative controls.",
        ),
    ),
)


PORTS_GROUP = CoverGroupDef(
    name="ports",
    description=(
        CHECKPOINT_C_PORTS + " / G-PORTS / CAM-PORTS / S-PORTS-INDEPENDENT. Observes both "
        "query ports in the same stable combinational phase with independent "
        "io_violationMdata_0/1 and io_violationCheckLine_0/1; each 56-bit mask "
        "is compared against the independent model using only its own key and "
        "mode, and cross-port independence is classified from the observed sets."
    ),
    points=(
        CoverPointDef(
            "hit_pattern",
            {name: Bin.values(value) for name, value in PORT_HIT_PATTERN_VALUES.items()},
            description="C-PORTS / S-PORTS-INDEPENDENT: same-phase hit/miss combination of both ports.",
        ),
        CoverPointDef(
            "mode_pattern",
            {name: Bin.values(value) for name, value in PORT_MODE_PATTERN_VALUES.items()},
            description="C-PORTS: same-phase checkLine mode combination of both ports.",
        ),
        CoverPointDef(
            "key_relation",
            {name: Bin.values(value) for name, value in PORT_KEY_RELATION_VALUES.items()},
            description="C-PORTS: whether both ports use the same or different query keys.",
        ),
        CoverPointDef(
            "hit_set_relation",
            {name: Bin.values(value) for name, value in PORT_HIT_SET_RELATION_VALUES.items()},
            iff=Iff.equals("both_hit", 1),
            description=(
                "C-PORTS / S-PORTS-INDEPENDENT: when both ports hit, compare "
                "whether their hit-slot sets are identical, disjoint or overlapping."
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "hit_x_mode",
            ("hit_pattern", "mode_pattern"),
            description="C-PORTS / S-PORTS-INDEPENDENT: hit combination x independent checkLine mode pair.",
        ),
        CrossDef(
            "hit_x_key_relation",
            ("hit_pattern", "key_relation"),
            description="C-PORTS: hit combination x same/different query keys.",
        ),
    ),
)


SCOPE_GROUP = CoverGroupDef(
    name="scope",
    description=(
        CHECKPOINT_C_SCOPE + " / G-SCOPE / CAM-SCOPE / S-SCOPE-LINE. Observes complete "
        "56-bit masks from both query ports for checkLine=0 (24-bit equality) "
        "and checkLine=1 ([23:2] equality, low 2 bits ignored) against same "
        "key, same-line different-word and different-line query keys; stored "
        "keys cover all four low-2-bit values."
    ),
    points=(
        CoverPointDef(
            "check_line",
            {"word_mode": Bin.values(0), "line_mode": Bin.values(1)},
            description="C-SCOPE / S-SCOPE-LINE: both checkLine modes.",
        ),
        CoverPointDef(
            "key_relation",
            {name: Bin.values(value) for name, value in SCOPE_KEY_RELATION_VALUES.items()},
            description="C-SCOPE / S-SCOPE-LINE: same-key, same-line-different-word and different-line relations.",
        ),
        CoverPointDef(
            "query_port",
            {"query_0": Bin.values(0), "query_1": Bin.values(1)},
            description="C-SCOPE / S-SCOPE-LINE: both query ports are compared in both modes.",
        ),
        CoverPointDef(
            "stored_low_bits",
            {f"low_bits_{value}": Bin.values(value) for value in range(4)},
            description="C-SCOPE / S-SCOPE-LINE: probed stored key low 2 bits 00,01,10,11.",
        ),
        CoverPointDef(
            "hit_result",
            {name: Bin.values(value) for name, value in SCOPE_HIT_RESULT_VALUES.items()},
            description="C-SCOPE / S-SCOPE-LINE: observed hit/miss of the probed target slot.",
        ),
    ),
    crosses=(
        CrossDef(
            "scope_matrix",
            ("check_line", "key_relation", "query_port"),
            description="C-SCOPE / S-SCOPE-LINE: two modes x three key relations x two query ports.",
        ),
        CrossDef(
            "scope_hit_rule",
            ("check_line", "key_relation", "hit_result"),
            include=(
                ("word_mode", "same_key", "hit"),
                ("word_mode", "same_line_diff_word", "miss"),
                ("word_mode", "different_line", "miss"),
                ("line_mode", "same_key", "hit"),
                ("line_mode", "same_line_diff_word", "hit"),
                ("line_mode", "different_line", "miss"),
            ),
            description=(
                "C-SCOPE: legal expected hit/miss rule for each mode and key "
                "relation; wrong bit-mask algorithms would produce a different "
                "hit_result and are rejected by the independent comparison."
            ),
        ),
    ),
)


REUSE_GROUP = CoverGroupDef(
    name="reuse",
    description=(
        CHECKPOINT_C_REUSE + " / G-REUSE / CAM-REUSE / S-REUSE-ORDER. Observes accepted "
        "legal rewrite history (adjacent-cycle, delayed, cross-port and "
        "cross-bank interleaved sequences) and old/new-key full 56-bit mask "
        "comparisons at visible phases and after write-pipeline drain; "
        "compared with the independent storage model tracking final writers."
    ),
    points=(
        CoverPointDef(
            "rewrite_relation",
            {name: Bin.values(value) for name, value in REUSE_RELATION_VALUES.items()},
            iff=Iff.equals("event", REUSE_EVENT_VALUES["rewrite_event"]),
            description="C-REUSE / S-REUSE-ORDER: adjacent vs delayed, same-port vs cross-port rewrite of a written slot.",
        ),
        CoverPointDef(
            "interleave_kind",
            {name: Bin.values(value) for name, value in INTERLEAVE_VALUES.items()},
            iff=Iff.equals("event", REUSE_EVENT_VALUES["rewrite_event"]),
            description="C-REUSE / S-REUSE-ORDER: rewrite with or without intervening cross-bank writes.",
        ),
        CoverPointDef(
            "checked_key",
            {name: Bin.values(value) for name, value in REUSE_CHECKED_KEY_VALUES.items()},
            iff=Iff.equals("event", REUSE_EVENT_VALUES["query_evidence"]),
            description="C-REUSE: old-key revocation and new-key activation are both compared.",
        ),
        CoverPointDef(
            "reuse_phase",
            {name: Bin.values(value) for name, value in REUSE_PHASE_VALUES.items()},
            iff=Iff.equals("event", REUSE_EVENT_VALUES["query_evidence"]),
            description="C-REUSE / S-REUSE-ORDER: visible phase during the sequence and final drained phase.",
        ),
        CoverPointDef(
            "hit_result",
            {name: Bin.values(value) for name, value in HIT_RESULT_VALUES.items()},
            iff=Iff.equals("event", REUSE_EVENT_VALUES["query_evidence"]),
            description="C-REUSE: observed hit/miss of the probed slot for the old/new key.",
        ),
    ),
    crosses=(
        CrossDef(
            "reuse_evidence",
            ("checked_key", "reuse_phase"),
            iff=Iff.equals("event", REUSE_EVENT_VALUES["query_evidence"]),
            description="C-REUSE / S-REUSE-ORDER: old and new key evidence during sequence and after drain.",
        ),
        CrossDef(
            "reuse_key_rule",
            ("checked_key", "hit_result"),
            iff=Iff.equals("event", REUSE_EVENT_VALUES["query_evidence"]),
            include=(
                ("old_key_after_rewrite", "miss"),
                ("new_key_after_rewrite", "hit"),
            ),
            description=(
                "C-REUSE: after rewrite the old key must miss and the new key "
                "must hit; opposite results are rejected by the independent "
                "comparison, not modeled as legal bins."
            ),
        ),
    ),
)


GROUPS = (
    WRITE_GROUP,
    TIMING_GROUP,
    HOLD_GROUP,
    MATCH_GROUP,
    PORTS_GROUP,
    SCOPE_GROUP,
    REUSE_GROUP,
)


# ---------------------------------------------------------------------------
# Sampling interface (transaction snapshot path)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PortWrite:
    """One legal enabled write port accepted on a rising edge."""

    port: int
    slot: int
    data: int = 0


class ReuseTracker:
    """Track accepted legal writes per slot to classify CAM-REUSE events."""

    def __init__(self) -> None:
        self._last: dict[int, tuple[int, int]] = {}
        self._history: list[tuple[int, tuple[int, ...]]] = []

    def accept(self, edge: int, writes: Sequence[PortWrite]) -> list[tuple[int, str, str]]:
        """Record accepted writes at `edge`; return rewrite classifications.

        Each returned tuple is `(slot, rewrite_relation, interleave_kind)` for
        a slot that already had an earlier accepted writer.  Writes without an
        earlier writer are recorded but not returned as rewrites.
        """
        slots = [write.slot for write in writes]
        if len(set(slots)) != len(slots):
            raise ValueError(f"same-cycle write addresses must be distinct: {slots}")
        for slot in slots:
            bank_of(slot)
        result: list[tuple[int, str, str]] = []
        for write in writes:
            previous = self._last.get(write.slot)
            if previous is None:
                continue
            previous_edge, previous_port = previous
            adjacent = previous_edge == edge - 1
            if adjacent:
                relation = ("adjacent_same_port" if previous_port == write.port
                            else "adjacent_cross_port")
            else:
                relation = ("delayed_same_port" if previous_port == write.port
                            else "delayed_cross_port")
            bank = bank_of(write.slot)
            interleaved = False
            for history_edge, history_slots in self._history:
                if history_edge < previous_edge or history_edge > edge:
                    continue
                if any(bank_of(slot) != bank for slot in history_slots):
                    interleaved = True
                    break
            if any(bank_of(slot) != bank for slot in slots if slot != write.slot):
                interleaved = True
            interleave = "cross_bank_interleave" if interleaved else "no_interleave"
            result.append((write.slot, relation, interleave))
        for write in writes:
            self._last[write.slot] = (edge, write.port)
        self._history.append((edge, tuple(slots)))
        return result


class CoverageModel:
    """Formal functional coverage groups and their transaction sampling API.

    A single instance is created per test (with `capture=True`) or per
    coverage self-check (with `capture=False`).  All `sample_*` methods must be
    invoked from the monitor/checker consumption path after the complete
    56-bit masks on the real query ports were compared with the independent
    model; passing raw stimulus expectations without comparison is not allowed.
    """

    def __init__(self, *, capture: bool = True, prefix: str = "lqpaddrmodule_1") -> None:
        self.write = WRITE_GROUP.instantiate(f"{prefix}.write", capture=capture)
        self.timing = TIMING_GROUP.instantiate(f"{prefix}.timing", capture=capture)
        self.hold = HOLD_GROUP.instantiate(f"{prefix}.hold", capture=capture)
        self.match = MATCH_GROUP.instantiate(f"{prefix}.match", capture=capture)
        self.ports = PORTS_GROUP.instantiate(f"{prefix}.ports", capture=capture)
        self.scope = SCOPE_GROUP.instantiate(f"{prefix}.scope", capture=capture)
        self.reuse = REUSE_GROUP.instantiate(f"{prefix}.reuse", capture=capture)
        self.reuse_tracker = ReuseTracker()

    @property
    def groups(self):
        return (self.write, self.timing, self.hold, self.match,
                self.ports, self.scope, self.reuse)

    # -- CAM-WRITE / S-WRITE-SLOTS / S-WRITE-MULTIPORT --------------------

    def sample_write(self, enabled: Sequence[PortWrite], *, edge: int,
                     metadata: dict | None = None) -> list[tuple[int, str, str]]:
        if not enabled:
            raise ValueError("sample_write requires at least one legal enabled write")
        ports = [write.port for write in enabled]
        if len(set(ports)) != len(ports):
            raise ValueError(f"write ports must be distinct: {ports}")
        for write in enabled:
            if not 0 <= write.port < NUM_WRITE_PORTS:
                raise ValueError(f"write port out of range: {write.port}")
            bank_of(write.slot)
            if not 0 <= write.data <= KEY_MASK:
                raise ValueError(f"write data must be 24-bit: {write.data}")
        slots = [write.slot for write in enabled]
        by_port = {write.port: write.slot for write in enabled}
        payload = {
            "ports_enabled": sum(1 << write.port for write in enabled),
            "addr_relation": classify_write_relation(slots),
            "p0_enabled": int(0 in by_port),
            "p1_enabled": int(1 in by_port),
            "p2_enabled": int(2 in by_port),
            "p0_slot": by_port.get(0, 0),
            "p1_slot": by_port.get(1, 0),
            "p2_slot": by_port.get(2, 0),
        }
        self.write.sample(payload, metadata=metadata)
        return self.reuse_tracker.accept(edge, enabled)

    # -- CAM-TIMING / S-TIMING-PHASE --------------------------------------

    def sample_timing(self, *, phase: str, query_port: int, write_width: str,
                      visible_key: str, metadata: dict | None = None) -> None:
        if phase not in TIMING_PHASE_VALUES:
            raise ValueError(f"unknown timing phase: {phase!r}")
        if query_port not in (0, 1):
            raise ValueError(f"query_port must be 0 or 1: {query_port!r}")
        if write_width not in TIMING_WIDTH_VALUES:
            raise ValueError(f"unknown write_width: {write_width!r}")
        if visible_key not in TIMING_VISIBLE_KEY_VALUES:
            raise ValueError(f"unknown visible_key: {visible_key!r}")
        self.timing.sample({
            "phase": TIMING_PHASE_VALUES[phase],
            "query_port": query_port,
            "write_width": TIMING_WIDTH_VALUES[write_width],
            "visible_key": TIMING_VISIBLE_KEY_VALUES[visible_key],
        }, metadata=metadata)

    # -- CAM-HOLD / S-HOLD-DISABLED ---------------------------------------

    def sample_hold(self, *, window: str, poison_active: bool = False,
                    poison_addr: int | None = None,
                    mixed_with_legal_write: bool = False,
                    metadata: dict | None = None) -> None:
        if window not in HOLD_WINDOW_VALUES:
            raise ValueError(f"unknown hold window: {window!r}")
        if poison_active and poison_addr is None:
            raise ValueError("poison_active requires poison_addr")
        payload = {
            "hold_window": HOLD_WINDOW_VALUES[window],
            "poison_active": int(poison_active),
            "poison_addr_class": (classify_poison_addr(poison_addr)
                                  if poison_active else 0),
            "poison_activity": (POISON_ACTIVITY_VALUES[
                "mixed_with_legal_write" if mixed_with_legal_write else "disabled_only"]
                if poison_active else 0),
        }
        self.hold.sample(payload, metadata=metadata)

    # -- CAM-MATCH / S-MATCH-SET / S-MATCH-BITWALK ------------------------

    def sample_match(self, *, query_port: int, observed_mask: int, query_key: int,
                     bit_walk_active: bool = False,
                     bit_walk_bit: int | None = None,
                     bit_walk_polarity: str | None = None,
                     metadata: dict | None = None) -> None:
        if query_port not in (0, 1):
            raise ValueError(f"query_port must be 0 or 1: {query_port!r}")
        payload = {
            "result_class": classify_hit_mask(observed_mask),
            "query_port": query_port,
            "key_boundary": classify_key_boundary(query_key),
            "bit_walk_active": int(bit_walk_active),
            "bit_walk_bit": 0,
            "bit_walk_polarity": 0,
        }
        if bit_walk_active:
            if bit_walk_bit is None or not 0 <= bit_walk_bit < KEY_WIDTH:
                raise ValueError(f"bit_walk_bit must be 0..{KEY_WIDTH - 1}: {bit_walk_bit!r}")
            if bit_walk_polarity not in BIT_WALK_POLARITY_VALUES:
                raise ValueError(f"unknown bit_walk_polarity: {bit_walk_polarity!r}")
            payload["bit_walk_bit"] = bit_walk_bit
            payload["bit_walk_polarity"] = BIT_WALK_POLARITY_VALUES[bit_walk_polarity]
        self.match.sample(payload, metadata=metadata)

    # -- CAM-PORTS / S-PORTS-INDEPENDENT ----------------------------------

    def sample_ports(self, *, observed_mask_0: int, observed_mask_1: int,
                     query_key_0: int, query_key_1: int,
                     check_line_0: int, check_line_1: int,
                     metadata: dict | None = None) -> None:
        if not 0 <= check_line_0 <= 1 or not 0 <= check_line_1 <= 1:
            raise ValueError("checkLine values must be 0 or 1")
        if not 0 <= query_key_0 <= KEY_MASK or not 0 <= query_key_1 <= KEY_MASK:
            raise ValueError("query keys must be 24-bit")
        if not 0 <= observed_mask_0 < (1 << SLOT_COUNT) or not 0 <= observed_mask_1 < (1 << SLOT_COUNT):
            raise ValueError("observed masks must be 56-bit")
        hit_0 = observed_mask_0 != 0
        hit_1 = observed_mask_1 != 0
        both_hit = hit_0 and hit_1
        if both_hit:
            if observed_mask_0 == observed_mask_1:
                relation = PORT_HIT_SET_RELATION_VALUES["identical_hit_sets"]
            elif observed_mask_0 & observed_mask_1 == 0:
                relation = PORT_HIT_SET_RELATION_VALUES["disjoint_hit_sets"]
            else:
                relation = PORT_HIT_SET_RELATION_VALUES["overlapping_nonidentical_sets"]
        else:
            relation = PORT_HIT_SET_RELATION_VALUES["identical_hit_sets"]
        payload = {
            "hit_pattern": (1 if hit_0 else 0) | (2 if hit_1 else 0),
            "mode_pattern": (check_line_0 & 1) | ((check_line_1 & 1) << 1),
            "key_relation": (PORT_KEY_RELATION_VALUES["same_query_key"]
                             if query_key_0 == query_key_1
                             else PORT_KEY_RELATION_VALUES["different_query_keys"]),
            "both_hit": int(both_hit),
            "hit_set_relation": relation,
        }
        self.ports.sample(payload, metadata=metadata)

    # -- CAM-SCOPE / S-SCOPE-LINE -----------------------------------------

    def sample_scope(self, *, check_line: int, query_port: int,
                     query_key: int, stored_key: int, target_slot: int,
                     observed_mask: int, metadata: dict | None = None) -> None:
        if not 0 <= check_line <= 1:
            raise ValueError("check_line must be 0 or 1")
        if query_port not in (0, 1):
            raise ValueError("query_port must be 0 or 1")
        bank_of(target_slot)
        if not 0 <= observed_mask < (1 << SLOT_COUNT):
            raise ValueError("observed mask must be 56-bit")
        payload = {
            "check_line": check_line,
            "key_relation": classify_scope_relation(query_key, stored_key),
            "query_port": query_port,
            "stored_low_bits": stored_key & 0x3,
            "hit_result": SCOPE_HIT_RESULT_VALUES[
                "hit" if (observed_mask >> target_slot) & 1 else "miss"],
        }
        self.scope.sample(payload, metadata=metadata)

    # -- CAM-REUSE / S-REUSE-ORDER ----------------------------------------

    def sample_reuse_rewrite(self, *, relation: str, interleave: str,
                             metadata: dict | None = None) -> None:
        if relation not in REUSE_RELATION_VALUES:
            raise ValueError(f"unknown reuse relation: {relation!r}")
        if interleave not in INTERLEAVE_VALUES:
            raise ValueError(f"unknown interleave kind: {interleave!r}")
        self.reuse.sample({
            "event": REUSE_EVENT_VALUES["rewrite_event"],
            "rewrite_relation": REUSE_RELATION_VALUES[relation],
            "interleave_kind": INTERLEAVE_VALUES[interleave],
            "checked_key": 0,
            "reuse_phase": 0,
            "hit_result": 0,
        }, metadata=metadata)

    def sample_reuse_query(self, *, checked_key: str, phase: str,
                           observed_hit: bool, metadata: dict | None = None) -> None:
        if checked_key not in REUSE_CHECKED_KEY_VALUES:
            raise ValueError(f"unknown checked_key: {checked_key!r}")
        if phase not in REUSE_PHASE_VALUES:
            raise ValueError(f"unknown reuse phase: {phase!r}")
        self.reuse.sample({
            "event": REUSE_EVENT_VALUES["query_evidence"],
            "rewrite_relation": 0,
            "interleave_kind": 0,
            "checked_key": REUSE_CHECKED_KEY_VALUES[checked_key],
            "reuse_phase": REUSE_PHASE_VALUES[phase],
            "hit_result": HIT_RESULT_VALUES["hit" if observed_hit else "miss"],
        }, metadata=metadata)


__all__ = [
    "CoverageModel",
    "PortWrite",
    "ReuseTracker",
    "GROUPS",
    "WRITE_GROUP",
    "TIMING_GROUP",
    "HOLD_GROUP",
    "MATCH_GROUP",
    "PORTS_GROUP",
    "SCOPE_GROUP",
    "REUSE_GROUP",
    "bank_of",
    "classify_write_relation",
    "classify_hit_mask",
    "classify_key_boundary",
    "classify_poison_addr",
    "classify_scope_relation",
]
