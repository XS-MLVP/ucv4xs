"""Functional coverage model for the BitMapFreeList DUT (Toffee CoverGroupDef).

Traceability (design/verification specs: docs/spec/design/BitMapFreeList.md and
docs/spec/verification/BitMapFreeList.md):

| behavior group | requirement | checkpoint | formal cover group | active scenarios |
|---|---|---|---|---|
| G-RESET | BMF-RESET | C-RESET | bitmapfreelist.reset | S-RESET-INIT, S-RESET-MIDOP |
| G-ALLOC | BMF-ALLOC | C-ALLOC | bitmapfreelist.alloc | S-ALLOC-COUNT0/1/2/3 |
| G-CAPACITY | BMF-CAPACITY | C-CAPACITY | bitmapfreelist.capacity | S-CAPACITY-ZERO/ONE/TWO/THREE/FULL |
| G-REFILL | BMF-REFILL | C-REFILL | bitmapfreelist.refill | S-REFILL-SINGLE-LOW/MULTI-ASC/HIGH-BOUNDARY/DEDUP-RESERVED/FULL-SUPPRESS/NEXT-CYCLE |
| G-OVERLAP | BMF-OVERLAP | C-OVERLAP | bitmapfreelist.overlap | S-OVERLAP-ROOM/FULL/SUSTAIN |
| G-WRAP | BMF-WRAP | C-WRAP | bitmapfreelist.wrap_ring, bitmapfreelist.wrap_slots, bitmapfreelist.wrap_rounds | S-WRAP-MULTI-ROUND/RING-ROTATE/EDGE-SLOTS |
| G-CONTRACT | BMF-CONTRACT | C-CONTRACT | none (open gap, no formal bins) | S-CONTRACT-SOURCE-GAP (deferred) |

Observation contract:
- Formal groups are sampled by the real monitor/checker consumption path after the
  independent model comparison for a legal, observed transaction snapshot succeeds.
  A bin hit never substitutes for that comparison.
- The checker/monitor passes the actual sampled outputs (can_bits,
  delivered slot identities) together with independent-ledger classifications
  (window count, candidate/refill counts, ring head). Internal DUT registers are
  not read by coverage.
- BitmapCoverage.sample_cycle samples per-edge capacity/allocation/refill/overlap
  behavior; sample_delivered_slot samples each compared delivered slot identity;
  sample_completed_round samples completed full-pool rounds; sample_reset
  samples the first steady cycle after reset release.
- The auxiliary selftest group uses capture=False so it never contributes to the
  formal functional coverage report; tests may assert on its report() locally.
"""

from __future__ import annotations

from typing import Any

from toffee import Bin, CoverGroup, CoverGroupDef, CoverPointDef, CrossDef

POOL_SIZE = 96
WINDOW_SIZE = 6
ALLOC_WIDTH = 3

CAN_PATTERN_000 = 0  # canAllocate_0..2 = 0,0,0 -> windowCount == 0
CAN_PATTERN_100 = 1  # canAllocate_0 only (canAllocate_0=1) -> windowCount == 1
CAN_PATTERN_110 = 3  # canAllocate_0..1 -> windowCount == 2
CAN_PATTERN_111 = 7  # canAllocate_0..2 -> windowCount >= 3


# ---------------------------------------------------------------------------
# Formal cover groups (capture=True at instantiation; goal=100 per task default)
# ---------------------------------------------------------------------------

RESET_GROUP = CoverGroupDef(
    "bitmapfreelist.reset",
    (
        CoverPointDef(
            "reset_origin",
            {
                "power_on_initial": Bin.values("init"),
                "mid_activity_reset": Bin.values("midop"),
            },
            description=(
                "C-RESET / BMF-RESET / G-RESET: S-RESET-INIT (first reset with untouched "
                "initial window) vs S-RESET-MIDOP (reset after allocations/refills)"
            ),
        ),
        CoverPointDef(
            "post_release_can_pattern",
            {"full_111": Bin.values(CAN_PATTERN_111)},
            description=(
                "C-RESET / BMF-RESET: actual io_canAllocate_0..2 sampled on the first "
                "steady cycle after reset release; must be 111"
            ),
        ),
        CoverPointDef(
            "post_release_head_slots",
            {"initial_0_1_2": Bin.values("0,1,2")},
            description=(
                "C-RESET / BMF-RESET: actual io_allocateSlot_0..2 sampled after reset "
                "release; reinitialized window must offer 0,1,2"
            ),
        ),
    ),
    description=(
        "G-RESET / BMF-RESET / C-RESET; active scenarios S-RESET-INIT, S-RESET-MIDOP; "
        "observation object: post-release steady io_canAllocate_0..2 and "
        "io_allocateSlot_0..2 compared with independent [0..5] window"
    ),
)

ALLOC_GROUP = CoverGroupDef(
    "bitmapfreelist.alloc",
    (
        CoverPointDef(
            "allocate_count",
            {
                "count_0": Bin.values(0),
                "count_1": Bin.values(1),
                "count_2": Bin.values(2),
                "count_3": Bin.values(3),
            },
            description=(
                "C-ALLOC / BMF-ALLOC: legal confirmed prefix count io_allocateCount=0..3; "
                "S-ALLOC-COUNT0/1/2/3"
            ),
        ),
        CoverPointDef(
            "checked_prefix_len",
            {
                "prefix_0": Bin.values(0),
                "prefix_1": Bin.values(1),
                "prefix_2": Bin.values(2),
                "prefix_3": Bin.values(3),
            },
            description=(
                "C-ALLOC / C-CAPACITY: actual count of contiguous valid io_canAllocate "
                "offers compared on this edge (canAllocate_r=0 offers are don't-care)"
            ),
        ),
    ),
    crosses=(
        CrossDef(
            "allocate_count_x_prefix",
            ("allocate_count", "checked_prefix_len"),
            include=(
                ("count_0", "prefix_0"),
                ("count_0", "prefix_1"),
                ("count_0", "prefix_2"),
                ("count_0", "prefix_3"),
                ("count_1", "prefix_1"),
                ("count_1", "prefix_2"),
                ("count_1", "prefix_3"),
                ("count_2", "prefix_2"),
                ("count_2", "prefix_3"),
                ("count_3", "prefix_3"),
            ),
            description=(
                "C-ALLOC / BMF-ALLOC / BMF-CAPACITY: legal prefix-consumption combinations "
                "(allocateCount <= contiguous valid prefix; over-allocation out-of-domain)"
            ),
        ),
    ),
    description=(
        "G-ALLOC / BMF-ALLOC / C-ALLOC; active scenarios S-ALLOC-COUNT0, S-ALLOC-COUNT1, "
        "S-ALLOC-COUNT2, S-ALLOC-COUNT3; observation object: driven legal allocateCount and "
        "compared valid-prefix allocateSlot offers"
    ),
)

CAPACITY_GROUP = CoverGroupDef(
    "bitmapfreelist.capacity",
    (
        CoverPointDef(
            "can_pattern",
            {
                "pattern_000": Bin.values(CAN_PATTERN_000),
                "pattern_100": Bin.values(CAN_PATTERN_100),
                "pattern_110": Bin.values(CAN_PATTERN_110),
                "pattern_111": Bin.values(CAN_PATTERN_111),
            },
            description=(
                "C-CAPACITY / BMF-CAPACITY: actual contiguous io_canAllocate_0..2 pattern "
                "distinguishing windowCount 0 / 1 / 2 / >=3"
            ),
        ),
        CoverPointDef(
            "window_count_exact",
            {
                "wc_0": Bin.values(0),
                "wc_1": Bin.values(1),
                "wc_2": Bin.values(2),
                "wc_3": Bin.values(3),
                "wc_4": Bin.values(4),
                "wc_5": Bin.values(5),
                "wc_6": Bin.values(6),
            },
            description=(
                "C-CAPACITY / BMF-CAPACITY: exact independent windowCount 0..6 reconciled "
                "with observed canAllocate threshold and later allocation sequence"
            ),
        ),
    ),
    description=(
        "G-CAPACITY / BMF-CAPACITY / C-CAPACITY; active scenarios S-CAPACITY-ZERO, "
        "S-CAPACITY-ONE, S-CAPACITY-TWO, S-CAPACITY-THREE, S-CAPACITY-FULL; observation "
        "object: io_canAllocate_0..2 compared with independent windowCount 0..6"
    ),
)

REFILL_GROUP = CoverGroupDef(
    "bitmapfreelist.refill",
    (
        CoverPointDef(
            "newly_released_count",
            {
                "none": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "burst_ge4": Bin.range(4, POOL_SIZE),
            },
            description=(
                "C-REFILL / BMF-REFILL: count of slots newly released (freeBitmap 0->1) "
                "before the sampling edge; single/multi/burst classes"
            ),
        ),
        CoverPointDef(
            "candidate_count",
            {
                "none": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "many_ge4": Bin.range(4, POOL_SIZE),
            },
            description=(
                "C-REFILL / BMF-REFILL: independent count of unreserved free candidates "
                "(freeBitmap & ~reservedMask) at the sampling edge"
            ),
        ),
        CoverPointDef(
            "refill_count",
            {
                "count_0": Bin.values(0),
                "count_1": Bin.values(1),
                "count_2": Bin.values(2),
                "count_3": Bin.values(3),
            },
            description=(
                "C-REFILL / BMF-REFILL: number of slots admitted into the window this "
                "edge, capped at 3 and ordered by ascending slot id"
            ),
        ),
        CoverPointDef(
            "refill_event_class",
            {
                "idle_no_candidates": Bin.values("idle_no_candidates"),
                "suppressed_full": Bin.values("suppressed_full"),
                "admitted": Bin.values("admitted"),
            },
            description=(
                "C-REFILL / BMF-REFILL: C-REFILL-FULL-SUPPRESS boundary: full window "
                "suppresses candidates vs room admits them vs no free candidates"
            ),
        ),
        CoverPointDef(
            "space_before_class",
            {
                "full_0": Bin.values(0),
                "one_1": Bin.values(1),
                "two_2": Bin.values(2),
                "three_to_five_3_5": Bin.range(3, 5),
                "empty_6": Bin.values(6),
            },
            description=(
                "C-REFILL / C-OVERLAP: free space in the 6-entry window before the edge "
                "(windowSize - windowCount); refill eligibility uses this pre-edge space"
            ),
        ),
    ),
    description=(
        "G-REFILL / BMF-REFILL / C-REFILL; active scenarios S-REFILL-SINGLE-LOW, "
        "S-REFILL-MULTI-ASC, S-REFILL-HIGH-BOUNDARY, S-REFILL-DEDUP-RESERVED, "
        "S-REFILL-FULL-SUPPRESS, S-REFILL-NEXT-CYCLE; observation object: actual released/"
        "reserved freeBitmap history, compared later offer identities and next-cycle timing"
    ),
)

OVERLAP_GROUP = CoverGroupDef(
    "bitmapfreelist.overlap",
    (
        CoverPointDef(
            "overlap_event_class",
            {
                "alloc_no_refill": Bin.values("alloc_no_refill"),
                "simultaneous_refill_of_pending": Bin.values("simultaneous_refill_of_pending"),
                "simultaneous_release_refilled": Bin.values("simultaneous_release_refilled"),
                "simultaneous_release_suppressed": Bin.values("simultaneous_release_suppressed"),
                "refill_without_alloc": Bin.values("refill_without_alloc"),
                "release_without_alloc_no_refill": Bin.values("release_without_alloc_no_refill"),
            },
            description=(
                "C-OVERLAP / BMF-OVERLAP: net behavior class of simultaneous allocation "
                "and freeBitmap release/refill (S-OVERLAP-ROOM, S-OVERLAP-FULL, "
                "S-OVERLAP-SUSTAIN, S-REFILL-*)"
            ),
        ),
        CoverPointDef(
            "net_window_delta_class",
            {
                "decrease": Bin.values("decrease"),
                "zero": Bin.values("zero"),
                "increase": Bin.values("increase"),
            },
            description=(
                "C-OVERLAP / BMF-OVERLAP: sign of net windowCount delta "
                "(refillCount - allocateCount) on the checked edge"
            ),
        ),
        CoverPointDef(
            "pre_window_space_class",
            {
                "full_0": Bin.values(0),
                "partial_1_5": Bin.range(1, 5),
                "empty_6": Bin.values(6),
            },
            description=(
                "C-OVERLAP / BMF-OVERLAP: pre-edge window space used for refill eligibility "
                "(full vs partial vs empty); same-edge allocateCount must not create space"
            ),
        ),
    ),
    description=(
        "G-OVERLAP / BMF-OVERLAP / C-OVERLAP; active scenarios S-OVERLAP-ROOM, "
        "S-OVERLAP-FULL, S-OVERLAP-SUSTAIN; observation object: same-edge allocation plus "
        "release/refill net update compared with independent pre-edge window model"
    ),
)

WRAP_RING_GROUP = CoverGroupDef(
    "bitmapfreelist.wrap_ring",
    (
        CoverPointDef(
            "head_index_before_alloc",
            {
                "head_0": Bin.values(0),
                "head_1": Bin.values(1),
                "head_2": Bin.values(2),
                "head_3": Bin.values(3),
                "head_4": Bin.values(4),
                "head_5": Bin.values(5),
            },
            description=(
                "C-WRAP / BMF-WRAP: independent 6-entry ring head position before an "
                "allocation edge; covers all ring positions S-WRAP-RING-ROTATE"
            ),
        ),
        CoverPointDef(
            "head_wrap_on_alloc",
            {
                "within_ring": Bin.values("within_ring"),
                "wrap_crossed": Bin.values("wrap_crossed"),
            },
            description=(
                "C-WRAP / BMF-WRAP: head advance crossing the 5->0 ring boundary on an "
                "allocation edge"
            ),
        ),
    ),
    description=(
        "G-WRAP / BMF-WRAP / C-WRAP; active scenarios S-WRAP-MULTI-ROUND, "
        "S-WRAP-RING-ROTATE, S-WRAP-EDGE-SLOTS; observation object: independent ring head "
        "index and wrap crossing reconciled with compared io_allocateSlot offers"
    ),
)

WRAP_SLOT_GROUP = CoverGroupDef(
    "bitmapfreelist.wrap_slots",
    (
        CoverPointDef(
            "delivered_slot_region",
            {
                "slot_0": Bin.values(0),
                "low_1_62": Bin.range(1, 62),
                "slot_63": Bin.values(63),
                "slot_64": Bin.values(64),
                "high_65_94": Bin.range(65, 94),
                "slot_95": Bin.values(95),
            },
            description=(
                "C-WRAP / BMF-WRAP: actual compared delivered slot identity across the "
                "96-slot non-power-of-two pool, including 0/63/64/95 boundaries; "
                "S-WRAP-MULTI-ROUND, S-WRAP-EDGE-SLOTS"
            ),
        ),
    ),
    description=(
        "G-WRAP / BMF-WRAP / C-WRAP; active scenarios S-WRAP-MULTI-ROUND, "
        "S-WRAP-RING-ROTATE, S-WRAP-EDGE-SLOTS; observation object: every compared "
        "io_allocateSlot_r identity on valid canAllocate_r=1 lanes"
    ),
)

WRAP_ROUND_GROUP = CoverGroupDef(
    "bitmapfreelist.wrap_rounds",
    (
        CoverPointDef(
            "completed_pool_round",
            {
                "round_1": Bin.values(1),
                "round_2_plus": Bin.range(2, 1000),
            },
            description=(
                "C-WRAP / BMF-WRAP: completed full-pool lifecycle round where all 96 slot "
                "identities 0..95 were delivered exactly once and settled"
            ),
        ),
    ),
    description=(
        "G-WRAP / BMF-WRAP / C-WRAP; active scenario S-WRAP-MULTI-ROUND; observation "
        "object: independent lifecycle ledger round completion after multi-round wrap"
    ),
)

# ---------------------------------------------------------------------------
# Auxiliary selftest group (capture=False; never part of formal coverage JSON)
# ---------------------------------------------------------------------------

SELFTEST_PROBE_GROUP = CoverGroupDef(
    "bitmapfreelist.selftest_probe",
    (
        CoverPointDef(
            "probe_state",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            description="Auxiliary selftest only; capture=False; not DUT functional credit",
        ),
    ),
    description=(
        "Auxiliary local assertion group for coverage plumbing selftests; instantiate "
        "with capture=False via new_selftest_probe()"
    ),
)

FORMAL_GROUPS: tuple[CoverGroupDef, ...] = (
    RESET_GROUP,
    ALLOC_GROUP,
    CAPACITY_GROUP,
    REFILL_GROUP,
    OVERLAP_GROUP,
    WRAP_RING_GROUP,
    WRAP_SLOT_GROUP,
    WRAP_ROUND_GROUP,
)

TRACEABILITY: dict[str, dict[str, Any]] = {
    "G-RESET": {
        "requirement": "BMF-RESET",
        "checkpoint": "C-RESET",
        "groups": ("bitmapfreelist.reset",),
        "scenarios": ("S-RESET-INIT", "S-RESET-MIDOP"),
        "observation": "post-release steady io_canAllocate_0..2 and io_allocateSlot_0..2",
    },
    "G-ALLOC": {
        "requirement": "BMF-ALLOC",
        "checkpoint": "C-ALLOC",
        "groups": ("bitmapfreelist.alloc",),
        "scenarios": (
            "S-ALLOC-COUNT0",
            "S-ALLOC-COUNT1",
            "S-ALLOC-COUNT2",
            "S-ALLOC-COUNT3",
        ),
        "observation": "legal allocateCount and compared valid-prefix allocateSlot lanes",
    },
    "G-CAPACITY": {
        "requirement": "BMF-CAPACITY",
        "checkpoint": "C-CAPACITY",
        "groups": ("bitmapfreelist.capacity",),
        "scenarios": (
            "S-CAPACITY-ZERO",
            "S-CAPACITY-ONE",
            "S-CAPACITY-TWO",
            "S-CAPACITY-THREE",
            "S-CAPACITY-FULL",
        ),
        "observation": "io_canAllocate_0..2 pattern and independent windowCount 0..6",
    },
    "G-REFILL": {
        "requirement": "BMF-REFILL",
        "checkpoint": "C-REFILL",
        "groups": ("bitmapfreelist.refill",),
        "scenarios": (
            "S-REFILL-SINGLE-LOW",
            "S-REFILL-MULTI-ASC",
            "S-REFILL-HIGH-BOUNDARY",
            "S-REFILL-DEDUP-RESERVED",
            "S-REFILL-FULL-SUPPRESS",
            "S-REFILL-NEXT-CYCLE",
        ),
        "observation": "released/candidate/refill counts, full suppression, next-cycle offers",
    },
    "G-OVERLAP": {
        "requirement": "BMF-OVERLAP",
        "checkpoint": "C-OVERLAP",
        "groups": ("bitmapfreelist.overlap",),
        "scenarios": (
            "S-OVERLAP-ROOM",
            "S-OVERLAP-FULL",
            "S-OVERLAP-SUSTAIN",
        ),
        "observation": "same-edge allocation + release/refill net window update",
    },
    "G-WRAP": {
        "requirement": "BMF-WRAP",
        "checkpoint": "C-WRAP",
        "groups": (
            "bitmapfreelist.wrap_ring",
            "bitmapfreelist.wrap_slots",
            "bitmapfreelist.wrap_rounds",
        ),
        "scenarios": (
            "S-WRAP-MULTI-ROUND",
            "S-WRAP-RING-ROTATE",
            "S-WRAP-EDGE-SLOTS",
        ),
        "observation": "ring head/wrap events, delivered slot identities, completed rounds",
    },
    "G-CONTRACT": {
        "requirement": "BMF-CONTRACT",
        "checkpoint": "C-CONTRACT",
        "groups": (),
        "scenarios": ("S-CONTRACT-SOURCE-GAP",),
        "observation": "open gap; no formal bins until independent requirement source confirmed",
    },
}


def new_selftest_probe() -> CoverGroup:
    """Create the auxiliary capture=False probe for local coverage selftests."""
    return SELFTEST_PROBE_GROUP.instantiate(
        "bitmapfreelist.selftest_probe", capture=False
    )


# ---------------------------------------------------------------------------
# Pure classification helpers shared by the sampling interface
# ---------------------------------------------------------------------------

def can_pattern_from_bits(can_bits: int) -> int:
    """Return the contiguous canAllocate_0..2 pattern encoded with lane0 as bit 0."""
    can_bits &= 0x7
    return can_bits


def classify_refill_event(
    *,
    candidate_count: int,
    space_before: int,
    refill_count: int,
) -> str:
    if candidate_count == 0:
        return "idle_no_candidates"
    if space_before == 0:
        return "suppressed_full"
    if refill_count > 0:
        return "admitted"
    raise ValueError(
        "inconsistent refill snapshot: candidates and pre-edge space exist but refill_count is 0"
    )


def classify_overlap_event(
    *,
    allocate_count: int,
    newly_released_count: int,
    refill_count: int,
) -> str:
    if allocate_count > 0:
        if newly_released_count > 0:
            return (
                "simultaneous_release_refilled"
                if refill_count > 0
                else "simultaneous_release_suppressed"
            )
        if refill_count > 0:
            return "simultaneous_refill_of_pending"
        return "alloc_no_refill"
    if refill_count > 0:
        return "refill_without_alloc"
    if newly_released_count > 0:
        return "release_without_alloc_no_refill"
    return "idle"


def classify_net_delta(net_delta: int) -> str:
    if net_delta < 0:
        return "decrease"
    if net_delta > 0:
        return "increase"
    return "zero"


def classify_space(space_before: int) -> str:
    if space_before == 0:
        return "full_0"
    if space_before == WINDOW_SIZE:
        return "empty_6"
    return "partial_1_5"


def classify_wrap(head_index_before: int, allocate_count: int) -> str:
    if head_index_before + allocate_count >= WINDOW_SIZE:
        return "wrap_crossed"
    return "within_ring"


# ---------------------------------------------------------------------------
# Per-run coverage owner and sampling interface
# ---------------------------------------------------------------------------

class BitmapCoverage:
    """Own the formal CoverGroup instances for one BitMapFreeList environment.

    Instantiate inside the env/test lifecycle so the Toffee runner captures the
    formal groups into the functional coverage report of that run.  The checker
    or monitor calls the sample_* methods on its single consumption path after
    the independent comparison for the snapshot succeeds.
    """

    def __init__(self) -> None:
        self.reset = RESET_GROUP.instantiate(RESET_GROUP.name)
        self.alloc = ALLOC_GROUP.instantiate(ALLOC_GROUP.name)
        self.capacity = CAPACITY_GROUP.instantiate(CAPACITY_GROUP.name)
        self.refill = REFILL_GROUP.instantiate(REFILL_GROUP.name)
        self.overlap = OVERLAP_GROUP.instantiate(OVERLAP_GROUP.name)
        self.wrap_ring = WRAP_RING_GROUP.instantiate(WRAP_RING_GROUP.name)
        self.wrap_slots = WRAP_SLOT_GROUP.instantiate(WRAP_SLOT_GROUP.name)
        self.wrap_rounds = WRAP_ROUND_GROUP.instantiate(WRAP_ROUND_GROUP.name)
        self.formal_groups: tuple[CoverGroup, ...] = (
            self.reset,
            self.alloc,
            self.capacity,
            self.refill,
            self.overlap,
            self.wrap_ring,
            self.wrap_slots,
            self.wrap_rounds,
        )

    def sample_reset(
        self,
        *,
        origin: str,
        can_bits: int,
        head_slots: tuple[int, int, int],
    ) -> None:
        """Sample the first steady cycle after reset release."""
        if origin not in ("init", "midop"):
            raise ValueError(f"unknown reset origin: {origin!r}")
        if len(head_slots) != ALLOC_WIDTH:
            raise ValueError("head_slots must contain allocateSlot_0..2")
        self.reset.sample(
            {
                "reset_origin": origin,
                "post_release_can_pattern": can_pattern_from_bits(can_bits),
                "post_release_head_slots": ",".join(str(slot) for slot in head_slots),
            }
        )

    def sample_cycle(
        self,
        *,
        allocate_count: int,
        checked_prefix_len: int,
        can_bits: int,
        window_count_before: int,
        newly_released_count: int,
        candidate_count: int,
        refill_count: int,
        space_before: int,
        head_index_before: int | None = None,
    ) -> None:
        """Sample one compared legal edge snapshot.

        All counts come from the independent ledger snapshot for that edge; the
        actual DUT outputs (can_bits / delivered slots) must already have been
        compared on the same consumption path by the checker.
        """
        if not 0 <= allocate_count <= ALLOC_WIDTH:
            raise ValueError(f"illegal allocate_count: {allocate_count}")
        if not 0 <= checked_prefix_len <= ALLOC_WIDTH:
            raise ValueError(f"illegal checked_prefix_len: {checked_prefix_len}")
        if allocate_count > checked_prefix_len:
            raise ValueError("allocate_count exceeds checked legal prefix")
        if not 0 <= window_count_before <= WINDOW_SIZE:
            raise ValueError(f"illegal window_count_before: {window_count_before}")
        if not 0 <= space_before <= WINDOW_SIZE:
            raise ValueError(f"illegal space_before: {space_before}")
        if space_before != WINDOW_SIZE - window_count_before:
            raise ValueError("space_before must equal WINDOW_SIZE - window_count_before")
        if not 0 <= refill_count <= ALLOC_WIDTH:
            raise ValueError(f"illegal refill_count: {refill_count}")

        can_pattern = can_pattern_from_bits(can_bits)
        self.alloc.sample(
            {
                "allocate_count": allocate_count,
                "checked_prefix_len": checked_prefix_len,
            }
        )
        self.capacity.sample(
            {
                "can_pattern": can_pattern,
                "window_count_exact": window_count_before,
            }
        )
        refill_event = classify_refill_event(
            candidate_count=candidate_count,
            space_before=space_before,
            refill_count=refill_count,
        )
        self.refill.sample(
            {
                "newly_released_count": newly_released_count,
                "candidate_count": candidate_count,
                "refill_count": refill_count,
                "refill_event_class": refill_event,
                "space_before_class": space_before,
            }
        )
        overlap_event = classify_overlap_event(
            allocate_count=allocate_count,
            newly_released_count=newly_released_count,
            refill_count=refill_count,
        )
        if overlap_event != "idle":
            self.overlap.sample(
                {
                    "overlap_event_class": overlap_event,
                    "net_window_delta_class": classify_net_delta(
                        refill_count - allocate_count
                    ),
                    "pre_window_space_class": space_before,
                }
            )
        if allocate_count > 0:
            if head_index_before is None or not 0 <= head_index_before < WINDOW_SIZE:
                raise ValueError(
                    "head_index_before in [0, 6) is required when allocate_count > 0"
                )
            self.wrap_ring.sample(
                {
                    "head_index_before_alloc": head_index_before,
                    "head_wrap_on_alloc": classify_wrap(
                        head_index_before, allocate_count
                    ),
                }
            )

    def sample_delivered_slot(self, slot: int) -> None:
        """Sample one actually compared delivered slot identity."""
        if not 0 <= slot < POOL_SIZE:
            raise ValueError(f"illegal delivered slot identity: {slot}")
        self.wrap_slots.sample({"delivered_slot_region": slot})

    def sample_completed_round(self, round_index: int) -> None:
        """Sample a completed full-pool lifecycle round (1-based)."""
        if round_index < 1:
            raise ValueError("round_index must be positive")
        self.wrap_rounds.sample({"completed_pool_round": round_index})

    def reports(self) -> dict[str, dict[str, Any]]:
        """Return the per-group Toffee report for local inspection/tests."""
        return {group.instance: group.report() for group in self.formal_groups}


def validate_traceability() -> dict[str, Any]:
    """Mechanical consistency check for groups, requirements, checkpoints, scenarios.

    Passing this check only proves the coverage catalog is internally consistent;
    it never proves oracle correctness, actual comparison or executed coverage.
    """
    problems: list[str] = []
    group_names = [group.name for group in FORMAL_GROUPS]
    if len(group_names) != len(set(group_names)):
        problems.append("duplicate formal cover group names")
    for group in FORMAL_GROUPS:
        if not group.description:
            problems.append(f"{group.name}: missing group description")
        if group.goal != 100.0:
            problems.append(f"{group.name}: formal group goal must stay 100")
        for point in group.points:
            if not point.description:
                problems.append(f"{group.name}.{point.name}: missing point description")
            if point.goal != 100.0:
                problems.append(f"{group.name}.{point.name}: point goal must stay 100")
        for cross in group.crosses:
            if not cross.description:
                problems.append(f"{group.name}.{cross.name}: missing cross description")
            if cross.goal != 100.0:
                problems.append(f"{group.name}.{cross.name}: cross goal must stay 100")

    trace_groups: list[str] = []
    trace_scenarios: list[str] = []
    for behavior_id, record in TRACEABILITY.items():
        requirement = record["requirement"]
        checkpoint = record["checkpoint"]
        groups = record["groups"]
        scenarios = record["scenarios"]
        trace_groups.extend(groups)
        trace_scenarios.extend(scenarios)
        for group_name in groups:
            matches = [g for g in FORMAL_GROUPS if g.name == group_name]
            if not matches:
                problems.append(f"{behavior_id}: unknown cover group {group_name}")
                continue
            text = " ".join(
                [matches[0].description]
                + [point.description for point in matches[0].points]
                + [cross.description for cross in matches[0].crosses]
            )
            if requirement not in text:
                problems.append(f"{group_name}: description lacks requirement {requirement}")
            if checkpoint not in text:
                problems.append(f"{group_name}: description lacks checkpoint {checkpoint}")
        if not groups and behavior_id != "G-CONTRACT":
            problems.append(f"{behavior_id}: formal behavior group has no cover group")
        if behavior_id == "G-CONTRACT" and groups:
            problems.append("G-CONTRACT is open and must not define formal bins")

    for group_name in group_names:
        if group_names.count(group_name) != 1:
            continue
        if group_name not in trace_groups:
            problems.append(f"{group_name}: not referenced by TRACEABILITY")
        if group_name == SELFTEST_PROBE_GROUP.name:
            problems.append("selftest group must not be a formal group")

    if len(trace_scenarios) != len(set(trace_scenarios)):
        problems.append("duplicate active scenario mapping in TRACEABILITY")
    expected_active = {
        "S-RESET-INIT",
        "S-RESET-MIDOP",
        "S-ALLOC-COUNT0",
        "S-ALLOC-COUNT1",
        "S-ALLOC-COUNT2",
        "S-ALLOC-COUNT3",
        "S-CAPACITY-ZERO",
        "S-CAPACITY-ONE",
        "S-CAPACITY-TWO",
        "S-CAPACITY-THREE",
        "S-CAPACITY-FULL",
        "S-REFILL-SINGLE-LOW",
        "S-REFILL-MULTI-ASC",
        "S-REFILL-HIGH-BOUNDARY",
        "S-REFILL-DEDUP-RESERVED",
        "S-REFILL-FULL-SUPPRESS",
        "S-REFILL-NEXT-CYCLE",
        "S-OVERLAP-ROOM",
        "S-OVERLAP-FULL",
        "S-OVERLAP-SUSTAIN",
        "S-WRAP-MULTI-ROUND",
        "S-WRAP-RING-ROTATE",
        "S-WRAP-EDGE-SLOTS",
    }
    mapped_active = set(trace_scenarios) - {"S-CONTRACT-SOURCE-GAP"}
    missing = sorted(expected_active - mapped_active)
    extra = sorted(mapped_active - expected_active)
    if missing:
        problems.append(f"active scenarios not mapped to cover groups: {missing}")
    if extra:
        problems.append(f"unknown active scenarios mapped: {extra}")
    if problems:
        raise AssertionError("coverage traceability check failed: " + "; ".join(problems))
    return {
        "formal_groups": group_names,
        "active_scenarios": sorted(mapped_active),
        "open_behavior": ["G-CONTRACT"],
        "check_only": "internal consistency; not simulation or oracle evidence",
    }
