"""Functional coverage model for the BitMapFreeList_3 Toffee UT project.

This module models the ten behavior families in
`ut_project/docs/spec/design/BitMapFreeList_3.md` and maps every declared
checkpoint to a Toffee functional coverage group.  The coverage groups below
describe legal input boundaries and observable result domains only; they never
read DUT internal registers (`allocateWindow_*`, `headPtr`, `tailPtr`,
`windowCount`, `reservedMask`) and never become an oracle.

Traceability summary
--------------------

* C-RESET / FL-RESET / G-RESET / S-RESET-INIT -> `reset_rebuild`
* C-ALLOC / FL-ALLOC / G-ALLOC / S-ALLOC-SINGLE, S-ALLOC-BATCH -> `alloc_delivery`
* C-IDLE / FL-IDLE / G-IDLE / S-IDLE-HOLD -> `idle_hold`
* C-CAPACITY / FL-CAPACITY / G-CAPACITY / S-CAP-DRAIN, S-CAP-RECOVER -> `capacity_prefix`
* C-RETURN / FL-RETURN / G-RETURN / S-RETURN-ONE -> `return_reclaim`
* C-CONGESTION / FL-CONGESTION / G-CONGESTION / S-CONGEST-MULTI -> `congestion_backlog`
* C-OVERLAP / FL-OVERLAP / G-OVERLAP / S-OVERLAP-ALLOC-FREE,
  S-OVERLAP-RESERVED-GUARD -> `overlap_same_cycle`
* C-WRAP / FL-WRAP / G-WRAP / S-WRAP-WINDOW, S-WRAP-POOL -> `wrap_boundaries`
* C-PREFETCH / FL-PREFETCH / G-PREFETCH / S-PREFETCH-VISIBLE -> `prefetch_visibility`
* C-ORDER / FL-ORDER / G-ORDER / S-ORDER-RECLAIM -> `order_reclaim_observation`
  (open/deferred; auxiliary capture=False observation only, never formal credit)

S-RESET-ACTIVE and S-ORDER-RECLAIM remain open/deferred in the verification
specification.  No bin below fabricates an expected answer for those gaps.

Sampling model
--------------

All formal groups use the single `sample()` transaction path implemented by
`BitMapFreeListCoverage`.  The environment/monitor calls these methods from
its one consumption path after comparing the real port snapshot with the
independent ledger, supplying observed fields and derived classifications.
No group uses both `bind()` and `sample()`.
"""

from __future__ import annotations

import inspect
from typing import Any, Iterable, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


# ---------------------------------------------------------------------------
# Traceability tables (same source contract as docs/spec/*.md)
# ---------------------------------------------------------------------------

CHECKPOINT_TO_REQUIREMENT = {
    "C-RESET": "FL-RESET",
    "C-ALLOC": "FL-ALLOC",
    "C-IDLE": "FL-IDLE",
    "C-CAPACITY": "FL-CAPACITY",
    "C-RETURN": "FL-RETURN",
    "C-CONGESTION": "FL-CONGESTION",
    "C-OVERLAP": "FL-OVERLAP",
    "C-WRAP": "FL-WRAP",
    "C-PREFETCH": "FL-PREFETCH",
    "C-ORDER": "FL-ORDER",
}

CHECKPOINT_TO_SCENARIOS = {
    "C-RESET": ("S-RESET-INIT", "S-RESET-ACTIVE"),
    "C-ALLOC": ("S-ALLOC-SINGLE", "S-ALLOC-BATCH"),
    "C-IDLE": ("S-IDLE-HOLD",),
    "C-CAPACITY": ("S-CAP-DRAIN", "S-CAP-RECOVER"),
    "C-RETURN": ("S-RETURN-ONE",),
    "C-CONGESTION": ("S-CONGEST-MULTI",),
    "C-OVERLAP": ("S-OVERLAP-ALLOC-FREE", "S-OVERLAP-RESERVED-GUARD"),
    "C-WRAP": ("S-WRAP-WINDOW", "S-WRAP-POOL"),
    "C-PREFETCH": ("S-PREFETCH-VISIBLE",),
    "C-ORDER": ("S-ORDER-RECLAIM",),
}

CHECKPOINT_TO_GROUP = {
    "C-RESET": "reset_rebuild",
    "C-ALLOC": "alloc_delivery",
    "C-IDLE": "idle_hold",
    "C-CAPACITY": "capacity_prefix",
    "C-RETURN": "return_reclaim",
    "C-CONGESTION": "congestion_backlog",
    "C-OVERLAP": "overlap_same_cycle",
    "C-WRAP": "wrap_boundaries",
    "C-PREFETCH": "prefetch_visibility",
    "C-ORDER": "order_reclaim_observation",
}

# Direct signal bind group supplements the transaction groups for the listed
# checkpoints without replacing their derived transaction bins.
ADDITIONAL_GROUP_TO_CHECKPOINTS = {
    "port_observation": ("C-ALLOC", "C-CAPACITY", "C-IDLE"),
}

OPEN_GAPS = {
    "C-RESET": (
        "S-RESET-ACTIVE is deferred/open (FL-RESET): active-reset cancel and "
        "minimum reset duration are not independently confirmed.  Only the "
        "initial reset branch S-RESET-INIT is sampled formally."
    ),
    "C-PREFETCH": (
        "Reset warm-up/preallocation initialization remains open (FL-PREFETCH); "
        "no warm-up cycle count bin is fabricated."
    ),
    "C-ORDER": (
        "S-ORDER-RECLAIM is deferred/open (FL-ORDER): the documented slot-modulo-4 "
        "channel model conflicts with the RTL global ascending-prefix behaviour. "
        "No expected order is defined; order_reclaim_observation is an auxiliary "
        "capture=False observation group and must not be registered as formal "
        "functional coverage credit."
    ),
}


def _bins(values: Mapping[str, int]) -> dict[str, Any]:
    """Build a Toffee Bin mapping with one legal value per bin."""
    return {name: Bin.values(value) for name, value in values.items()}


# ---------------------------------------------------------------------------
# Coverage groups (one per declared behavior family / checkpoint)
# ---------------------------------------------------------------------------

RESET_REBUILD = CoverGroupDef(
    "reset_rebuild",
    (
        CoverPointDef(
            "reset_phase",
            _bins({"asserted_initial": 0, "released_first_beat": 1, "post_release_alloc": 2}),
            description=(
                "C-RESET | FL-RESET | G-RESET | S-RESET-INIT: sample the real "
                "reset pin and stable-beat/post-edge port snapshots. "
                "S-RESET-ACTIVE is open/deferred and not sampled as a formal bin."
            ),
        ),
        CoverPointDef(
            "initial_can_allocate",
            _bins({"prefix_111": 7}),
            description=(
                "C-RESET | G-RESET: observed io_canAllocate[2:0] after initial "
                "reset release; compare with independent initial-window ledger (111)."
            ),
        ),
        CoverPointDef(
            "initial_slot0",
            _bins({"slot_0": 0}),
            description="C-RESET | S-RESET-INIT: valid offer rank 0 equals ledger head slot 0.",
        ),
        CoverPointDef(
            "initial_slot1",
            _bins({"slot_1": 1}),
            description="C-RESET | S-RESET-INIT: valid offer rank 1 equals ledger slot 1.",
        ),
        CoverPointDef(
            "initial_slot2",
            _bins({"slot_2": 2}),
            description="C-RESET | S-RESET-INIT: valid offer rank 2 equals ledger slot 2.",
        ),
        CoverPointDef(
            "old_owner_leak",
            _bins({"no_old_owner_reappeared": 0}),
            description=(
                "C-RESET | S-RESET-INIT: independent ownership ledger confirms no "
                "pre-reset holder is offered after reset."
            ),
        ),
    ),
    description=(
        "C-RESET | FL-RESET | G-RESET | S-RESET-INIT; sampling entry: "
        "BitMapFreeListCoverage.sample_reset from the real stable-beat/post-edge port snapshot."
    ),
)


ALLOC_DELIVERY = CoverGroupDef(
    "alloc_delivery",
    (
        CoverPointDef(
            "allocate_count",
            _bins({"count_0": 0, "count_1": 1, "count_2": 2, "count_3": 3}),
            description=(
                "C-ALLOC | FL-ALLOC | G-ALLOC | S-ALLOC-SINGLE, S-ALLOC-BATCH: "
                "real io_allocateCount snapshot for a legal allocation beat."
            ),
        ),
        CoverPointDef(
            "valid_prefix_count",
            _bins({"prefix_0": 0, "prefix_1": 1, "prefix_2": 2, "prefix_3": 3}),
            description=(
                "C-ALLOC | G-ALLOC: popcount of the observed contiguous "
                "io_canAllocate prefix; precondition allocateCount <= prefix count."
            ),
        ),
        CoverPointDef(
            "allocate_legal_cross",
            _bins(
                {
                    "count0_prefix0": 0,
                    "count0_prefix1": 1,
                    "count0_prefix2": 2,
                    "count0_prefix3": 3,
                    "count1_prefix1": 5,
                    "count1_prefix2": 6,
                    "count1_prefix3": 7,
                    "count2_prefix2": 10,
                    "count2_prefix3": 11,
                    "count3_prefix3": 15,
                }
            ),
            description=(
                "C-ALLOC | S-ALLOC-SINGLE, S-ALLOC-BATCH: legal cross of "
                "allocateCount (0..3) x contiguous valid prefix count (0..3), "
                "encoded as count*4+prefix."
            ),
        ),
        CoverPointDef(
            "offer_identity_result",
            _bins({"unique_in_range": 1}),
            description=(
                "C-ALLOC | S-ALLOC-SINGLE, S-ALLOC-BATCH: observed consumed offers "
                "are unique and within 0..15 per independent ownership ledger. "
                "rank=0 offers are excluded from comparison and not sampled as slots."
            ),
        ),
    ),
    description=(
        "C-ALLOC | FL-ALLOC | G-ALLOC | S-ALLOC-SINGLE, S-ALLOC-BATCH; sampling entry: "
        "BitMapFreeListCoverage.sample_alloc from the real allocateCount/canAllocate/offer snapshot."
    ),
)


IDLE_HOLD = CoverGroupDef(
    "idle_hold",
    (
        CoverPointDef(
            "idle_prestate",
            _bins({"full_window": 0, "partial_no_refill": 1, "exhausted": 2}),
            description=(
                "C-IDLE | FL-IDLE | G-IDLE | S-IDLE-HOLD: independent ledger "
                "precondition class for an allocateCount=0, no-new-refill beat."
            ),
        ),
        CoverPointDef(
            "idle_hold_span",
            _bins({"single_cycle": 0, "multi_cycle": 1}),
            description="C-IDLE | S-IDLE-HOLD: number of consecutive held beats.",
        ),
        CoverPointDef(
            "idle_prestate_multi_cross",
            _bins({"full_window_multi": 1, "partial_no_refill_multi": 3, "exhausted_multi": 5}),
            description=(
                "C-IDLE | S-IDLE-HOLD: required cross of each idle prestate x "
                "multi-cycle hold, encoded as prestate*2+1."
            ),
        ),
        CoverPointDef(
            "idle_offer_count",
            _bins({"offers_0": 0, "offers_1": 1, "offers_2": 2, "offers_3": 3}),
            description=(
                "C-IDLE | G-IDLE: effective valid offer count observed on the "
                "stable beat (exhausted=0; full/partial preserve their ledger prefix)."
            ),
        ),
        CoverPointDef(
            "idle_output_preserved",
            _bins({"stable_and_order_preserved": 1}),
            description=(
                "C-IDLE | S-IDLE-HOLD: comparison confirms output equal to ledger "
                "and unchanged across the held beats; later allocation keeps order."
            ),
        ),
    ),
    description=(
        "C-IDLE | FL-IDLE | G-IDLE | S-IDLE-HOLD; sampling entry: "
        "BitMapFreeListCoverage.sample_idle from the real multi-cycle idle port snapshot."
    ),
)


CAPACITY_PREFIX = CoverGroupDef(
    "capacity_prefix",
    (
        CoverPointDef(
            "can_allocate_value",
            _bins({"prefix_000": 0, "prefix_001": 1, "prefix_011": 3, "prefix_111": 7}),
            description=(
                "C-CAPACITY | FL-CAPACITY | G-CAPACITY | S-CAP-DRAIN: observed "
                "io_canAllocate[2:0] legal contiguous prefix value."
            ),
        ),
        CoverPointDef(
            "remaining_capacity_bucket",
            _bins({"remaining_0": 0, "remaining_1": 1, "remaining_2": 2, "remaining_3_plus": 3}),
            description=(
                "C-CAPACITY | S-CAP-DRAIN: independent window-occupancy ledger "
                "remaining count clamped to 3; never read from DUT internals and "
                "not claimed as direct validCount observation."
            ),
        ),
        CoverPointDef(
            "capacity_phase",
            _bins({"drain": 0, "recover_after_exhausted": 1, "recover_when_lt3": 2}),
            description=(
                "C-CAPACITY | S-CAP-DRAIN, S-CAP-RECOVER: drain or recovery phase "
                "from the independent ledger/input history."
            ),
        ),
        CoverPointDef(
            "capacity_drain_cross",
            _bins({"drain_rem0": 0, "drain_rem1": 1, "drain_rem2": 2, "drain_rem3": 3}),
            description=(
                "C-CAPACITY | S-CAP-DRAIN: cross of drain phase x remaining boundary "
                "0/1/2/3+ after the drain edge (independent ledger post-edge window "
                "occupancy); non-drain samples use out-of-bin sentinel 255."
            ),
        ),
        CoverPointDef(
            "capacity_recovery_visibility",
            _bins({"next_cycle_visible": 0, "delayed_until_space": 1}),
            description=(
                "C-CAPACITY | S-CAP-RECOVER: released capacity becomes promised only "
                "after the ledger applies the allowed rising-edge refill."
            ),
        ),
        CoverPointDef(
            "rank0_dontcare_observed",
            _bins({"rank0_not_compared": 0}),
            description=(
                "C-CAPACITY | S-CAP-DRAIN: a beat with canAllocate_rank=0 was "
                "observed and its allocateSlot_rank was excluded from comparison."
            ),
        ),
    ),
    description=(
        "C-CAPACITY | FL-CAPACITY | G-CAPACITY | S-CAP-DRAIN, S-CAP-RECOVER; sampling entry: "
        "BitMapFreeListCoverage.sample_capacity from the real canAllocate and independent ledger snapshot."
    ),
)


RETURN_RECLAIM = CoverGroupDef(
    "return_reclaim",
    (
        CoverPointDef(
            "return_window_state",
            _bins({"has_space": 0, "window_full_wait": 1}),
            description=(
                "C-RETURN | FL-RETURN | G-RETURN | S-RETURN-ONE: independent ledger "
                "window space state at the release beat."
            ),
        ),
        CoverPointDef(
            "return_visibility",
            _bins(
                {
                    "not_offered_same_cycle": 0,
                    "first_offered_next_cycle": 1,
                    "offered_after_wait": 2,
                }
            ),
            description=(
                "C-RETURN | S-RETURN-ONE: release-beat and following-beat offer "
                "observation; new return cannot be consumed in the release cycle."
            ),
        ),
        CoverPointDef(
            "return_release_size",
            _bins({"single_slot": 1, "multiple_slots": 2}),
            description=(
                "C-RETURN | G-RETURN: one slot released (S-RETURN-ONE) or multiple "
                "slots (order left to open FL-ORDER)."
            ),
        ),
        CoverPointDef(
            "return_reuse_count",
            _bins({"reallocated_once": 1}),
            description=(
                "C-RETURN | S-RETURN-ONE: released slot is reallocated exactly once "
                "as tracked by the independent delayed-reclaim ledger."
            ),
        ),
        CoverPointDef(
            "return_visibility_cross",
            _bins({"space_next_cycle_visible": 0, "full_wait_then_visible": 1}),
            description=(
                "C-RETURN | S-RETURN-ONE: cross of window-space state x observed "
                "visibility delay for the released slot."
            ),
        ),
    ),
    description=(
        "C-RETURN | FL-RETURN | G-RETURN | S-RETURN-ONE; sampling entry: "
        "BitMapFreeListCoverage.sample_return from the real release/offer snapshot and delayed ledger."
    ),
)


CONGESTION_BACKLOG = CoverGroupDef(
    "congestion_backlog",
    (
        CoverPointDef(
            "congestion_bound",
            _bins({"exceeds_refill_width": 0, "limited_by_window_space": 1}),
            description=(
                "C-CONGESTION | FL-CONGESTION | G-CONGESTION | S-CONGEST-MULTI: "
                "backlog cause from real freeBitmap/ledger: more than 3 releasable "
                "slots or insufficient pre-edge window space."
            ),
        ),
        CoverPointDef(
            "backlog_released_count",
            _bins({"four_or_more": 1}),
            description="C-CONGESTION | S-CONGEST-MULTI: at least four slots released into backlog.",
        ),
        CoverPointDef(
            "backlog_drain_cycles",
            _bins({"multi_cycle": 1}),
            description=(
                "C-CONGESTION | S-CONGEST-MULTI: backlog requires more than one "
                "rising-edge refill opportunity to drain."
            ),
        ),
        CoverPointDef(
            "backlog_conservation",
            _bins({"all_released_returned_once": 1}),
            description=(
                "C-CONGESTION | S-CONGEST-MULTI: independent set ledger confirms "
                "every released slot returns exactly once with no lost, duplicate, "
                "or never-released slot.  Multi-slot return order is not judged (FL-ORDER)."
            ),
        ),
        CoverPointDef(
            "congestion_drain_cross",
            _bins({"width_bound_multi_cycle": 0, "space_bound_multi_cycle": 1}),
            description=(
                "C-CONGESTION | S-CONGEST-MULTI: cross of backlog cause x multi-cycle "
                "drain; single-cycle samples use out-of-bin sentinel 255."
            ),
        ),
    ),
    description=(
        "C-CONGESTION | FL-CONGESTION | G-CONGESTION | S-CONGEST-MULTI; sampling entry: "
        "BitMapFreeListCoverage.sample_congestion from real freeBitmap/offer history; order not judged."
    ),
)


OVERLAP_SAME_CYCLE = CoverGroupDef(
    "overlap_same_cycle",
    (
        CoverPointDef(
            "overlap_kind",
            _bins({"alloc_plus_new_release": 0, "reserved_guard_same_cycle": 1}),
            description=(
                "C-OVERLAP | FL-OVERLAP | G-OVERLAP | S-OVERLAP-ALLOC-FREE, "
                "S-OVERLAP-RESERVED-GUARD: same-edge allocation plus release or "
                "reserved-slot guard overlap."
            ),
        ),
        CoverPointDef(
            "overlap_allocate_count",
            _bins({"count_1": 1, "count_2": 2, "count_3": 3}),
            description="C-OVERLAP | S-OVERLAP-ALLOC-FREE: legal allocateCount 1..3 in the overlap beat.",
        ),
        CoverPointDef(
            "overlap_window_state",
            _bins({"empty_or_low": 0, "near_full": 1}),
            description=(
                "C-OVERLAP | S-OVERLAP-ALLOC-FREE: independent ledger window occupancy "
                "class (near_full when pre-edge window count >= 5, empty_or_low otherwise)."
            ),
        ),
        CoverPointDef(
            "overlap_alloc_window_cross",
            _bins(
                {
                    "k1_empty_or_low": 0,
                    "k1_near_full": 1,
                    "k2_empty_or_low": 2,
                    "k2_near_full": 3,
                    "k3_empty_or_low": 4,
                    "k3_near_full": 5,
                }
            ),
            description=(
                "C-OVERLAP | S-OVERLAP-ALLOC-FREE: required cross of allocateCount "
                "1..3 x window state empty/near-full, encoded (k-1)*2+state."
            ),
        ),
        CoverPointDef(
            "reserved_guard_with_other_release",
            _bins({"guard_with_other_new_release": 1}),
            description=(
                "C-OVERLAP | S-OVERLAP-RESERVED-GUARD: the reserved slot being "
                "allocated keeps bitmap=1 while another non-reserved slot is released."
            ),
        ),
        CoverPointDef(
            "overlap_conservation",
            _bins({"disjoint_and_conserved": 1}),
            description=(
                "C-OVERLAP | FL-OVERLAP: independent ledger confirms allocation and "
                "refill sets are disjoint and ownership totals are conserved."
            ),
        ),
        CoverPointDef(
            "overlap_capacity_basis",
            _bins({"pre_edge_window_count": 1}),
            description=(
                "C-OVERLAP | FL-OVERLAP: refill capacity obeyed pre-edge windowCount "
                "and was not enlarged by same-beat allocateCount."
            ),
        ),
    ),
    description=(
        "C-OVERLAP | FL-OVERLAP | G-OVERLAP | S-OVERLAP-ALLOC-FREE, S-OVERLAP-RESERVED-GUARD; "
        "sampling entry: BitMapFreeListCoverage.sample_overlap from the same-edge real snapshot."
    ),
)


WRAP_BOUNDARIES = CoverGroupDef(
    "wrap_boundaries",
    (
        CoverPointDef(
            "window_ptr_event",
            _bins(
                {
                    "no_wrap": 0,
                    "head_wrap_5_to_0": 1,
                    "tail_wrap_5_to_0": 2,
                    "batch_cross_boundary": 3,
                }
            ),
            description=(
                "C-WRAP | FL-WRAP | G-WRAP | S-WRAP-WINDOW: independent modulo-6 "
                "window ledger pointer transition observed near head/tail or a "
                "2/3-slot boundary crossing."
            ),
        ),
        CoverPointDef(
            "batch_advance_size",
            _bins({"advance_1": 1, "advance_2": 2, "advance_3": 3}),
            description="C-WRAP | S-WRAP-WINDOW: observed legal allocation/refill advance size 1..3.",
        ),
        CoverPointDef(
            "window_wrap_cross_boundary",
            _bins({"wrap_with_2_or_3_advance": 1}),
            description=(
                "C-WRAP | S-WRAP-WINDOW: required cross of a window pointer wrap "
                "(5->0) with a 2 or 3 slot advance."
            ),
        ),
        CoverPointDef(
            "pool_slot_index",
            {f"slot_{i}": Bin.values(i) for i in range(16)},
            description=(
                "C-WRAP | S-WRAP-POOL: every allocated slot identity 0..15 is "
                "observed within the 16-slot pool; each slot is sampled once per "
                "observed allocation event."
            ),
        ),
        CoverPointDef(
            "pool_wrap_transition",
            _bins({"slot_15_to_0_transition": 1}),
            description="C-WRAP | S-WRAP-POOL: allocation history crosses the 15->0 slot-number boundary.",
        ),
        CoverPointDef(
            "pool_round",
            _bins({"first_round": 0, "second_or_later_round": 1}),
            description="C-WRAP | S-WRAP-POOL: independent per-slot ledger tracks first vs second+ full pool round.",
        ),
    ),
    description=(
        "C-WRAP | FL-WRAP | G-WRAP | S-WRAP-WINDOW, S-WRAP-POOL; sampling entry: "
        "BitMapFreeListCoverage.sample_wrap from real allocated slots and independent modulo ledgers."
    ),
)


PREFETCH_VISIBILITY = CoverGroupDef(
    "prefetch_visibility",
    (
        CoverPointDef(
            "prefetch_phase",
            _bins(
                {
                    "window_empty_recovery": 0,
                    "continuous_full_width": 1,
                    "partial_then_full_batch": 2,
                    "release_next_cycle_visible": 3,
                    "release_multi_cycle_wait": 4,
                }
            ),
            description=(
                "C-PREFETCH | FL-PREFETCH | G-PREFETCH | S-PREFETCH-VISIBLE: "
                "observed visibility phase; reset warm-up remains open and has "
                "no fabricated bin."
            ),
        ),
        CoverPointDef(
            "prefetch_visible_offer_count",
            _bins({"offers_0": 0, "offers_1": 1, "offers_2": 2, "offers_3": 3}),
            description="C-PREFETCH | S-PREFETCH-VISIBLE: count of valid offers visible on the beat.",
        ),
        CoverPointDef(
            "prefetch_visibility_result",
            _bins(
                {
                    "new_return_not_same_cycle": 0,
                    "new_return_earliest_next_cycle": 1,
                    "empty_recovery_no_stale": 2,
                }
            ),
            description=(
                "C-PREFETCH | S-PREFETCH-VISIBLE: independent visibility ledger "
                "confirms no same-cycle consumption, earliest next-cycle visibility, "
                "and no stale/already-allocated delivery."
            ),
        ),
        CoverPointDef(
            "rank0_dontcare_observed",
            _bins({"rank0_not_compared": 0}),
            description=(
                "C-PREFETCH | S-PREFETCH-VISIBLE: canAllocate_rank=0 output was "
                "observed and excluded from slot comparison / allocation use."
            ),
        ),
    ),
    description=(
        "C-PREFETCH | FL-PREFETCH | G-PREFETCH | S-PREFETCH-VISIBLE; sampling entry: "
        "BitMapFreeListCoverage.sample_prefetch from the real valid-offer/visibility snapshot."
    ),
)


# Open/deferred group: kept as an auxiliary observation definition only.  It is
# intentionally NOT part of FUNCTIONAL_GROUP_DEFS and must never be registered
# in an Execution coverage list until the authoritative FL-ORDER contract exists.
ORDER_RECLAIM_OBSERVATION = CoverGroupDef(
    "order_reclaim_observation",
    (
        CoverPointDef(
            "order_contract_status",
            _bins({"pending_authoritative_contract": 0}),
            description=(
                "C-ORDER | FL-ORDER | G-ORDER | S-ORDER-RECLAIM: OPEN/DEFERRED. "
                "Records only that a multi-slot reclaim ordering observation was "
                "made; it defines no expected order and grants no acceptance credit."
            ),
        ),
        CoverPointDef(
            "observed_return_request_size",
            _bins({"multiple_slots": 1}),
            description=(
                "C-ORDER | S-ORDER-RECLAIM: observation-only count class for "
                "multi-slot return events; order is not judged."
            ),
        ),
    ),
    description=(
        "C-ORDER | FL-ORDER | G-ORDER | S-ORDER-RECLAIM; OPEN/DEFERRED observation only; "
        "sampling entry: BitMapFreeListCoverage.build_order_observation_group with capture=False; "
        "never registered as formal functional coverage credit."
    ),
)


# Direct-signal observation group using Toffee's bind() sampling mode.  The
# formal transaction groups above use only sample(); this group uses only
# bind(trigger=..., fields=...) and is registered with its own Execution.
PORT_OBSERVATION = CoverGroupDef(
    "port_observation",
    (
        CoverPointDef(
            "allocate_count",
            _bins({"count_0": 0, "count_1": 1, "count_2": 2, "count_3": 3}),
            description=(
                "C-ALLOC | S-ALLOC-SINGLE, S-ALLOC-BATCH: direct real io_allocateCount "
                "field sampled with bind(trigger=RisingEdge(clock), fields=...)."
            ),
        ),
        CoverPointDef(
            "can_allocate_prefix",
            _bins({"prefix_000": 0, "prefix_001": 1, "prefix_011": 3, "prefix_111": 7}),
            description=(
                "C-CAPACITY, C-IDLE | S-CAP-DRAIN, S-IDLE-HOLD: direct real "
                "io_canAllocate[2:0] field sampled with bind(trigger=RisingEdge(clock), fields=...)."
            ),
        ),
    ),
    description=(
        "C-ALLOC, C-CAPACITY, C-IDLE | direct port observation bound at the real "
        "clock rising edge and registered via Execution(backend, coverage=[group])."
    ),
)


FUNCTIONAL_GROUP_DEFS: dict[str, Any] = {
    "reset_rebuild": RESET_REBUILD,
    "alloc_delivery": ALLOC_DELIVERY,
    "idle_hold": IDLE_HOLD,
    "capacity_prefix": CAPACITY_PREFIX,
    "return_reclaim": RETURN_RECLAIM,
    "congestion_backlog": CONGESTION_BACKLOG,
    "overlap_same_cycle": OVERLAP_SAME_CYCLE,
    "wrap_boundaries": WRAP_BOUNDARIES,
    "prefetch_visibility": PREFETCH_VISIBILITY,
    "port_observation": PORT_OBSERVATION,
}

# Groups sampled through sample() by BitMapFreeListCoverage.  The bound
# direct-signal group port_observation is instantiated by bind_port_observation.
TRANSACTION_GROUP_DEFS: dict[str, Any] = {
    name: definition
    for name, definition in FUNCTIONAL_GROUP_DEFS.items()
    if name != "port_observation"
}

AUXILIARY_GROUP_DEFS: dict[str, Any] = {
    "order_reclaim_observation": ORDER_RECLAIM_OBSERVATION,
}


# ---------------------------------------------------------------------------
# Small pure helpers used by the sampling interface and consistency check
# ---------------------------------------------------------------------------

def valid_prefix_count(can_allocate: int) -> int:
    """Return the contiguous valid-prefix length of a 3-bit canAllocate value."""
    count = 0
    for rank in range(3):
        if (int(can_allocate) >> rank) & 1:
            count += 1
        else:
            break
    return count


def valid_offer_slots(can_allocate: int, slots: Iterable[int]) -> list[int]:
    """Select only offers whose canAllocate rank bit is 1 (rank=0 is don't-care)."""
    raw = [int(slot) for slot in slots]
    return [raw[rank] for rank in range(min(3, len(raw))) if (int(can_allocate) >> rank) & 1]


def _sample_group(group: Any, values: Mapping[str, Any]) -> Any:
    """Record one observed snapshot through the group's single sample() entry.

    Toffee releases expose group.sample() with either a mapping argument or
    keyword point values; inspect the callable signature once per call so the
    transaction path stays compatible with both forms without a second
    sampling backend.
    """
    sample = getattr(group, "sample", None)
    if not callable(sample):
        raise AttributeError(
            f"coverage group {group!r} has no callable sample(); cannot record functional coverage"
        )
    payload = dict(values)
    try:
        signature = inspect.signature(sample)
    except (TypeError, ValueError):
        signature = None
    if signature is not None:
        params = list(signature.parameters.values())
        positional = [
            p
            for p in params
            if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        names = {p.name for p in params}
        has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params)
        has_var_pos = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in params)
        if has_var_kw or has_var_pos:
            try:
                return sample(**payload)
            except TypeError:
                return sample(payload)
        if names & set(payload):
            return sample(**payload)
        if len(positional) == 1:
            return sample(payload)
        return sample(**payload)
    try:
        return sample(**payload)
    except TypeError:
        return sample(payload)


def build_order_observation_group() -> Any:
    """Build the auxiliary C-ORDER group with capture disabled.

    This group is for local observation/self-checks only.  It is never added
    to a formal execution coverage list because FL-ORDER has no authoritative
    expected ordering rule.
    """
    name = "auxiliary.order_reclaim_observation"
    try:
        return ORDER_RECLAIM_OBSERVATION.instantiate(name, capture=False)
    except TypeError:
        group = ORDER_RECLAIM_OBSERVATION.instantiate(name)
        try:
            setattr(group, "capture", False)
        except Exception:
            pass
        return group


# ---------------------------------------------------------------------------
# Transaction coverage recorder (single consumption path for all groups)
# ---------------------------------------------------------------------------

class BitMapFreeListCoverage:
    """Instantiate and sample the formal BitMapFreeList_3 coverage groups.

    The environment monitor creates one recorder and calls the matching
    `sample_*` method from its single consumption path after preserving the
    real stable-beat/post-edge port snapshot and updating/comparing the
    independent ledger.  The arguments are observations, never expected
    values copied from DUT internal registers.
    """

    def __init__(self) -> None:
        self.groups: dict[str, Any] = {
            name: definition.instantiate(name)
            for name, definition in TRANSACTION_GROUP_DEFS.items()
        }

    def _sample(self, group_name: str, **values: Any) -> Any:
        return _sample_group(self.groups[group_name], values)

    # -- G-RESET / C-RESET -------------------------------------------------
    def sample_reset(
        self,
        *,
        reset_phase: str,
        can_allocate: int,
        slots: Iterable[int],
        old_owner_reappeared: bool,
    ) -> Any:
        phase = {"asserted_initial": 0, "released_first_beat": 1, "post_release_alloc": 2}[reset_phase]
        raw = [int(slot) for slot in slots]
        while len(raw) < 3:
            raw.append(255)
        return self._sample(
            "reset_rebuild",
            reset_phase=phase,
            initial_can_allocate=int(can_allocate),
            initial_slot0=raw[0],
            initial_slot1=raw[1],
            initial_slot2=raw[2],
            old_owner_leak=1 if old_owner_reappeared else 0,
        )

    # -- G-ALLOC / C-ALLOC -------------------------------------------------
    def sample_alloc(
        self,
        *,
        allocate_count: int,
        can_allocate: int,
        offered_slots: Iterable[int],
    ) -> Any:
        count = int(allocate_count)
        prefix = valid_prefix_count(can_allocate)
        offers = [int(slot) for slot in offered_slots]
        consumed = offers[:count] if count else []
        identity_ok = (
            len(consumed) == count
            and len(set(consumed)) == count
            and all(0 <= slot <= 15 for slot in consumed)
        )
        return self._sample(
            "alloc_delivery",
            allocate_count=count,
            valid_prefix_count=prefix,
            allocate_legal_cross=count * 4 + prefix,
            offer_identity_result=1 if identity_ok else 0,
        )

    # -- G-IDLE / C-IDLE ---------------------------------------------------
    def sample_idle(
        self,
        *,
        prestate: str,
        hold_cycles: int,
        can_allocate: int,
        offers: Iterable[int],
        output_preserved: bool,
    ) -> Any:
        pre = {"full_window": 0, "partial_no_refill": 1, "exhausted": 2}[prestate]
        multi = 1 if int(hold_cycles) > 1 else 0
        effective_offers = valid_offer_slots(can_allocate, offers)
        return self._sample(
            "idle_hold",
            idle_prestate=pre,
            idle_hold_span=multi,
            idle_prestate_multi_cross=pre * 2 + multi,
            idle_offer_count=len(effective_offers),
            idle_output_preserved=1 if output_preserved else 0,
        )

    # -- G-CAPACITY / C-CAPACITY -------------------------------------------
    def sample_capacity(
        self,
        *,
        can_allocate: int,
        remaining_window_count: int,
        phase: str | None,
        recovery_visibility: str | None,
        rank0_dontcare_observed: bool,
        drain_remaining_window_count: int | None = None,
    ) -> Any:
        remaining = max(0, min(3, int(remaining_window_count)))
        phase_code = (
            {
                "drain": 0,
                "recover_after_exhausted": 1,
                "recover_when_lt3": 2,
            }[phase]
            if phase is not None
            else 255
        )
        visibility = (
            {"next_cycle_visible": 0, "delayed_until_space": 1}[recovery_visibility]
            if recovery_visibility is not None
            else 255
        )
        if phase == "drain":
            drain_remaining = (
                remaining
                if drain_remaining_window_count is None
                else max(0, min(3, int(drain_remaining_window_count)))
            )
        else:
            drain_remaining = 255
        return self._sample(
            "capacity_prefix",
            can_allocate_value=int(can_allocate),
            remaining_capacity_bucket=remaining,
            capacity_phase=phase_code,
            capacity_drain_cross=drain_remaining,
            capacity_recovery_visibility=visibility,
            rank0_dontcare_observed=0 if rank0_dontcare_observed else 255,
        )

    # -- G-RETURN / C-RETURN -----------------------------------------------
    def sample_return(
        self,
        *,
        window_state: str,
        visibility: str,
        released_count: int,
        reuse_count: int,
    ) -> Any:
        state = {"has_space": 0, "window_full_wait": 1}[window_state]
        vis = {
            "not_offered_same_cycle": 0,
            "first_offered_next_cycle": 1,
            "offered_after_wait": 2,
        }[visibility]
        size = 1 if int(released_count) == 1 else 2
        cross = 255
        if state == 0 and vis == 1:
            cross = 0
        elif state == 1 and vis == 2:
            cross = 1
        return self._sample(
            "return_reclaim",
            return_window_state=state,
            return_visibility=vis,
            return_release_size=size,
            return_reuse_count=int(reuse_count),
            return_visibility_cross=cross,
        )

    # -- G-CONGESTION / C-CONGESTION ---------------------------------------
    def sample_congestion(
        self,
        *,
        bound_class: str,
        released_count: int,
        drained_cycles: int,
        all_released_returned_once: bool,
    ) -> Any:
        bound = {
            "exceeds_refill_width": 0,
            "limited_by_window_space": 1,
        }[bound_class]
        multi = 1 if int(drained_cycles) > 1 else 0
        return self._sample(
            "congestion_backlog",
            congestion_bound=bound,
            backlog_released_count=1 if int(released_count) >= 4 else 0,
            backlog_drain_cycles=multi,
            backlog_conservation=1 if all_released_returned_once else 0,
            congestion_drain_cross=bound if multi else 255,
        )

    # -- G-OVERLAP / C-OVERLAP ---------------------------------------------
    def sample_overlap(
        self,
        *,
        kind: str,
        allocate_count: int,
        window_state: str,
        disjoint_and_conserved: bool,
        capacity_used_pre_edge_window_count: bool,
        other_new_release_present: bool,
    ) -> Any:
        kind_code = {
            "alloc_plus_new_release": 0,
            "reserved_guard_same_cycle": 1,
        }[kind]
        state = {"empty_or_low": 0, "near_full": 1}[window_state]
        count = int(allocate_count)
        alloc_window_cross = (
            (count - 1) * 2 + state
            if kind_code == 0 and 1 <= count <= 3
            else 255
        )
        guard_cross = (
            1
            if kind_code == 1 and other_new_release_present
            else 255
        )
        return self._sample(
            "overlap_same_cycle",
            overlap_kind=kind_code,
            overlap_allocate_count=count,
            overlap_window_state=state,
            overlap_alloc_window_cross=alloc_window_cross,
            reserved_guard_with_other_release=guard_cross,
            overlap_conservation=1 if disjoint_and_conserved else 0,
            overlap_capacity_basis=1 if capacity_used_pre_edge_window_count else 0,
        )

    # -- G-WRAP / C-WRAP ---------------------------------------------------
    def sample_wrap(
        self,
        *,
        window_ptr_event: str,
        advance_size: int,
        allocated_slots: Iterable[int],
        pool_round: int | None = None,
        pool_wrap_transition: bool,
        wrap_with_2_or_3_advance: bool,
        slot_allocation_counts: Mapping[int, int] | None = None,
    ) -> list[Any]:
        event = {
            "no_wrap": 0,
            "head_wrap_5_to_0": 1,
            "tail_wrap_5_to_0": 2,
            "batch_cross_boundary": 3,
        }[window_ptr_event]
        advance = int(advance_size)
        slots = [int(slot) for slot in allocated_slots]
        per_slot: list[tuple[int, int | None]] = []
        if slots:
            for slot in slots:
                if slot_allocation_counts is not None:
                    count = slot_allocation_counts.get(slot, pool_round or 1)
                    per_slot.append((slot, int(count)))
                else:
                    per_slot.append((slot, pool_round))
        else:
            # No allocation event on this beat: sample the beat-level pointer
            # points but keep per-slot pool points out of every bin so they
            # cannot be credited without a real allocation.
            per_slot.append((255, None))
        results = []
        for slot, round_value in per_slot:
            if round_value is None:
                round_code = 255
            else:
                round_code = 0 if int(round_value) <= 1 else 1
            results.append(
                self._sample(
                    "wrap_boundaries",
                    window_ptr_event=event,
                    batch_advance_size=advance,
                    window_wrap_cross_boundary=1 if wrap_with_2_or_3_advance else 255,
                    pool_slot_index=slot,
                    pool_wrap_transition=1 if pool_wrap_transition else 255,
                    pool_round=round_code,
                )
            )
        return results

    # -- G-PREFETCH / C-PREFETCH -------------------------------------------
    def sample_prefetch(
        self,
        *,
        phase: str | None,
        can_allocate: int,
        offers: Iterable[int],
        visibility_result: str | None,
        rank0_dontcare_observed: bool,
    ) -> Any:
        phase_code = (
            {
                "window_empty_recovery": 0,
                "continuous_full_width": 1,
                "partial_then_full_batch": 2,
                "release_next_cycle_visible": 3,
                "release_multi_cycle_wait": 4,
            }[phase]
            if phase is not None
            else 255
        )
        result_code = (
            {
                "new_return_not_same_cycle": 0,
                "new_return_earliest_next_cycle": 1,
                "empty_recovery_no_stale": 2,
            }[visibility_result]
            if visibility_result is not None
            else 255
        )
        effective_offers = valid_offer_slots(can_allocate, offers)
        return self._sample(
            "prefetch_visibility",
            prefetch_phase=phase_code,
            prefetch_visible_offer_count=len(effective_offers),
            prefetch_visibility_result=result_code,
            rank0_dontcare_observed=0 if rank0_dontcare_observed else 255,
        )

    # -- G-ORDER / C-ORDER (open, observation only) ------------------------
    def register_execution(self, backend: Any, extra_groups: Iterable[Any] = ()) -> Execution:
        """Return an Execution registering every formal functional group.

        The environment owns this Execution and drives real transactions through
        its single consumption path; each monitor snapshot is compared with the
        independent ledger and sampled through the matching sample_* method.
        Directly bound signal groups (port_observation) may be passed through
        extra_groups so one Execution owns all formal coverage groups.
        """
        formal_groups = list(self.groups.values()) + [group for group in extra_groups]
        return Execution(backend, coverage=formal_groups)

    def build_order_observation_group(self) -> Any:
        return build_order_observation_group()


def make_coverage_execution(
    backend: Any,
    recorder: BitMapFreeListCoverage | None = None,
    extra_groups: Iterable[Any] = (),
) -> Execution:
    """Create an Execution with the formal BitMapFreeList_3 coverage groups registered."""
    active = recorder if recorder is not None else BitMapFreeListCoverage()
    return active.register_execution(backend, extra_groups=extra_groups)


def bind_port_observation(clock: Any, allocate_count: Any, can_allocate: Any) -> Any:
    """Bind the direct-signal port group at the real clock rising edge."""
    group = PORT_OBSERVATION.instantiate("port_observation")
    group.bind(
        trigger=RisingEdge(clock),
        fields={
            "allocate_count": allocate_count,
            "can_allocate_prefix": can_allocate,
        },
        strategy="auto",
    )
    return group


def make_port_execution(
    backend: Any, clock: Any, allocate_count: Any, can_allocate: Any
) -> Execution:
    """Register the bound direct-signal port group with Execution."""
    group = bind_port_observation(clock, allocate_count, can_allocate)
    return Execution(backend, coverage=[group])


# ---------------------------------------------------------------------------
# Consistency self-check (document-level traceability, not simulation credit)
# ---------------------------------------------------------------------------

def traceability_issues() -> list[str]:
    """Return static traceability issues across checkpoints, groups, scenarios."""
    issues: list[str] = []
    expected_checkpoints = set(CHECKPOINT_TO_REQUIREMENT)
    for checkpoint in sorted(expected_checkpoints):
        requirement = CHECKPOINT_TO_REQUIREMENT.get(checkpoint)
        if not requirement or not requirement.startswith("FL-"):
            issues.append(f"{checkpoint}: missing FL requirement mapping")
        scenarios = CHECKPOINT_TO_SCENARIOS.get(checkpoint, ())
        if not scenarios:
            issues.append(f"{checkpoint}: missing scenario mapping")
        group_name = CHECKPOINT_TO_GROUP.get(checkpoint)
        if not group_name:
            issues.append(f"{checkpoint}: missing coverage group mapping")
        elif group_name not in FUNCTIONAL_GROUP_DEFS and group_name not in AUXILIARY_GROUP_DEFS:
            issues.append(f"{checkpoint}: mapped group {group_name!r} is not defined")
        if checkpoint in OPEN_GAPS and not OPEN_GAPS[checkpoint]:
            issues.append(f"{checkpoint}: open gap has empty rationale")
    for group_name, checkpoints in ADDITIONAL_GROUP_TO_CHECKPOINTS.items():
        if group_name not in FUNCTIONAL_GROUP_DEFS:
            issues.append(f"{group_name}: additional group mapping has no definition")
        for checkpoint in checkpoints:
            if checkpoint not in CHECKPOINT_TO_REQUIREMENT:
                issues.append(f"{group_name}: mapped unknown checkpoint {checkpoint}")
    for group_name in FUNCTIONAL_GROUP_DEFS:
        mapped = group_name in CHECKPOINT_TO_GROUP.values() or group_name in ADDITIONAL_GROUP_TO_CHECKPOINTS
        if not mapped:
            issues.append(f"{group_name}: formal group has no checkpoint mapping")
    if "order_reclaim_observation" in FUNCTIONAL_GROUP_DEFS:
        issues.append("order_reclaim_observation must remain auxiliary/open")
    return issues


def assert_traceability() -> None:
    """Raise AssertionError when the static coverage traceability is incomplete."""
    issues = traceability_issues()
    if issues:
        raise AssertionError("; ".join(issues))


__all__ = [
    "ADDITIONAL_GROUP_TO_CHECKPOINTS",
    "ALLOC_DELIVERY",
    "AUXILIARY_GROUP_DEFS",
    "BitMapFreeListCoverage",
    "CAPACITY_PREFIX",
    "CHECKPOINT_TO_GROUP",
    "CHECKPOINT_TO_REQUIREMENT",
    "CHECKPOINT_TO_SCENARIOS",
    "CONGESTION_BACKLOG",
    "FUNCTIONAL_GROUP_DEFS",
    "IDLE_HOLD",
    "OPEN_GAPS",
    "ORDER_RECLAIM_OBSERVATION",
    "OVERLAP_SAME_CYCLE",
    "PORT_OBSERVATION",
    "PREFETCH_VISIBILITY",
    "RESET_REBUILD",
    "RETURN_RECLAIM",
    "WRAP_BOUNDARIES",
    "assert_traceability",
    "build_order_observation_group",
    "TRANSACTION_GROUP_DEFS",
    "bind_port_observation",
    "make_coverage_execution",
    "make_port_execution",
    "traceability_issues",
    "valid_offer_slots",
    "valid_prefix_count",
]
