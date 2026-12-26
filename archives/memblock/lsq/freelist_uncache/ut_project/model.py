"""Independent ledger/model for BitMapFreeList_3 window and ownership rules.

Sources are the `inferred` candidate requirements in
`ut_project/docs/spec/design/BitMapFreeList_3.md` (FL-RESET, FL-ALLOC,
FL-IDLE, FL-CAPACITY, FL-RETURN, FL-CONGESTION, FL-OVERLAP, FL-WRAP,
FL-PREFETCH).  The model is an abstract FIFO window plus ownership sets; it
never reads DUT internal registers and does not copy RTL boundary expressions.

FL-ORDER (multi-slot reclaim ordering) is `open`: the documented channel
model and the RTL ascending-prefix behaviour disagree.  The model therefore
keeps an exact known head prefix plus a count of unknown tail entries.  When
a beat presents more than one possible reclaim candidate with window space,
the refilled tail entries are recorded as unknown (identity/order not
asserted) instead of inventing an order.  `canAllocate` prefix length and all
known head offers remain independently comparable; `ConservationLedger`
keeps checking legal ownership, valid-prefix use, identity uniqueness and
forbidden side effects for the unknown ranks.  As unknown entries are
consumed, the known prefix/unknown count evolves and exact comparison resumes
once the window tail is fully known again.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from transactions import (
    ALLOCATE_RANKS,
    ALL_SLOT_MASK,
    SLOT_COUNT,
    WINDOW_SIZE,
    BeatSnapshot,
)

INITIAL_WINDOW = tuple(range(WINDOW_SIZE))


class ModelError(ValueError):
    """Base error for an independent ledger/model violation."""


class IllegalInputError(ModelError):
    """The observed input beat violates the legal domain (not functional credit)."""


class ModelStateError(ModelError):
    """Model cannot apply an operation in its current state."""


def prefix_bits_from_count(count: int) -> int:
    """Return the contiguous canAllocate bit pattern for `count` <= 3."""
    clamped = max(0, min(ALLOCATE_RANKS, int(count)))
    return (1 << clamped) - 1


def bits_of(slots: Any) -> int:
    mask = 0
    for slot in slots:
        mask |= 1 << int(slot)
    return mask


def slots_of(mask: int) -> tuple[int, ...]:
    return tuple(slot for slot in range(SLOT_COUNT) if (int(mask) >> slot) & 1)


@dataclass(frozen=True)
class ModelExpectation:
    """Expected observable offers for the model's current abstract state.

    `can_allocate` and the exact `known_offers` (ranks 0..known_offer_count-1)
    are independent assertions.  Ranks at/after the known prefix are governed
    by the open FL-ORDER contract and are not compared for slot identity.
    """

    can_allocate: int
    known_offers: tuple[int, ...]
    known_offer_count: int
    window_count: int
    unknown_count: int

    @property
    def order_known(self) -> bool:
        return self.unknown_count == 0

    def expected_view(self) -> dict[str, Any]:
        return {
            "can_allocate": self.can_allocate,
            "known_offers": list(self.known_offers),
        }

    def actual_view(self, snapshot: BeatSnapshot) -> dict[str, Any]:
        return {
            "can_allocate": snapshot.can_allocate,
            "known_offers": list(snapshot.allocate_slots[: self.known_offer_count]),
        }


@dataclass(frozen=True)
class BeatEffect:
    """Result of applying one independent model transition."""

    allocated_known: tuple[int, ...]
    allocate_count: int
    refilled_known: tuple[int, ...]
    refill_count: int
    candidate_count: int
    order_ambiguous: bool
    pre_window_count: int
    post_window_count: int
    pre_unknown_count: int
    post_unknown_count: int
    capacity: int
    allocated_mask: int
    refill_mask: int
    pre_head_ptr: int
    pre_tail_ptr: int
    post_head_ptr: int
    post_tail_ptr: int


class FreeListWindowModel:
    """Abstract FIFO window ledger with exact head prefix and unknown tail."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.known_prefix: list[int] = list(INITIAL_WINDOW)
        self.unknown_count: int = 0
        self.order_unknown_reason: str | None = None
        self.head_ptr: int = 0
        self.tail_ptr: int = 0
        self.beats_applied: int = 0
        self.ambiguity_events: int = 0

    @property
    def window_count(self) -> int:
        return len(self.known_prefix) + self.unknown_count

    @property
    def order_known(self) -> bool:
        return self.unknown_count == 0

    def expected(self) -> ModelExpectation:
        total = self.window_count
        known_offers = tuple(
            self.known_prefix[: min(ALLOCATE_RANKS, len(self.known_prefix))]
        )
        return ModelExpectation(
            can_allocate=prefix_bits_from_count(total),
            known_offers=known_offers,
            known_offer_count=len(known_offers),
            window_count=total,
            unknown_count=self.unknown_count,
        )

    def apply_beat(self, free_bitmap: int, allocate_count: int) -> BeatEffect:
        """Apply one edge from observed inputs and independent window state."""
        pre_known = list(self.known_prefix)
        pre_unknown = self.unknown_count
        pre_count = len(pre_known) + pre_unknown
        if allocate_count < 0 or allocate_count > min(ALLOCATE_RANKS, pre_count):
            raise ModelStateError(
                f"allocateCount={allocate_count} exceeds model window prefix "
                f"{min(ALLOCATE_RANKS, pre_count)}"
            )
        allocated_known = tuple(pre_known[:allocate_count])
        if allocate_count <= len(pre_known):
            new_known = pre_known[allocate_count:]
            new_unknown = pre_unknown
        else:
            new_known = []
            new_unknown = max(0, pre_unknown - (allocate_count - len(pre_known)))

        free_mask = int(free_bitmap) & ALL_SLOT_MASK
        free_count = int(free_mask).bit_count()
        candidate_count = free_count - pre_count
        if candidate_count < 0:
            raise IllegalInputError(
                f"freeBitmap popcount {free_count} is smaller than window count "
                f"{pre_count}; legal freeBitmap must keep all reserved/unheld bits at 1"
            )
        capacity = max(0, WINDOW_SIZE - pre_count)
        refill_count = min(candidate_count, ALLOCATE_RANKS, capacity)

        pre_head = self.head_ptr
        pre_tail = self.tail_ptr
        order_ambiguous = False
        refilled_known: tuple[int, ...] = ()
        if refill_count > 0:
            if pre_unknown == 0 and candidate_count == 1:
                pre_reserved = set(pre_known)
                candidate_slots = tuple(
                    slot
                    for slot in range(SLOT_COUNT)
                    if ((free_mask >> slot) & 1) == 1 and slot not in pre_reserved
                )
                if len(candidate_slots) == 1:
                    slot = candidate_slots[0]
                    new_known = new_known + [slot]
                    refilled_known = (slot,)
                else:
                    order_ambiguous = True
                    new_unknown += refill_count
            else:
                order_ambiguous = True
                new_unknown += refill_count
        if order_ambiguous:
            self.ambiguity_events += 1
            self.order_unknown_reason = (
                f"beat {self.beats_applied}: {candidate_count} refill candidate(s) "
                f"with window space {capacity}; FL-ORDER open (unknown tail count "
                f"{new_unknown})"
            )
        if new_unknown == 0 and not order_ambiguous:
            self.order_unknown_reason = None

        self.known_prefix = new_known
        self.unknown_count = new_unknown
        self.head_ptr = (pre_head + allocate_count) % WINDOW_SIZE
        self.tail_ptr = (pre_tail + refill_count) % WINDOW_SIZE
        self.beats_applied += 1
        return BeatEffect(
            allocated_known=allocated_known,
            allocate_count=allocate_count,
            refilled_known=refilled_known,
            refill_count=refill_count,
            candidate_count=candidate_count,
            order_ambiguous=order_ambiguous,
            pre_window_count=pre_count,
            post_window_count=len(new_known) + new_unknown,
            pre_unknown_count=pre_unknown,
            post_unknown_count=new_unknown,
            capacity=capacity,
            allocated_mask=bits_of(allocated_known),
            refill_mask=bits_of(refilled_known),
            pre_head_ptr=pre_head,
            pre_tail_ptr=pre_tail,
            post_head_ptr=self.head_ptr,
            post_tail_ptr=self.tail_ptr,
        )

    def debug_state(self) -> dict[str, Any]:
        return {
            "known_prefix": list(self.known_prefix),
            "unknown_count": self.unknown_count,
            "window_count": self.window_count,
            "order_known": self.order_known,
            "order_unknown_reason": self.order_unknown_reason,
            "head_ptr": self.head_ptr,
            "tail_ptr": self.tail_ptr,
            "beats_applied": self.beats_applied,
            "ambiguity_events": self.ambiguity_events,
        }


@dataclass(frozen=True)
class ConservationPre:
    """Per-beat legality/identity record derived from pre-edge input/output."""

    offers: tuple[int, ...]
    consumed: tuple[int, ...]
    released: tuple[int, ...]
    must_be_zero: tuple[int, ...]
    held_before: frozenset[int]


@dataclass(frozen=True)
class ConservationEffect:
    """Ownership evolution after one beat (independent of reclaim order)."""

    released: tuple[int, ...]
    consumed: tuple[int, ...]
    returned_from_release: tuple[int, ...]
    held_before: frozenset[int]
    held_after: frozenset[int]
    pending_releases_after: tuple[int, ...]
    allocation_counts_after: dict[int, int]


class ConservationLedger:
    """Per-slot ownership/identity ledger independent of FL-ORDER ordering."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.held: set[int] = set()
        self.must_be_zero: set[int] = set()
        self.pending_releases: dict[int, int] = {}
        self.returned_counts: dict[int, int] = {}
        self.allocation_counts: dict[int, int] = {}
        self.beats: int = 0

    @property
    def held_mask(self) -> int:
        return bits_of(self.held)

    def legal_free_bitmap(self, released: Any = ()) -> int:
        """Build the legal freeBitmap for the current held set plus releases."""
        release_set = {int(slot) for slot in released}
        invalid = sorted(slot for slot in release_set if slot not in self.held)
        if invalid:
            raise IllegalInputError(
                f"cannot release slots not currently held: {invalid}; held={sorted(self.held)}"
            )
        mask = ALL_SLOT_MASK & ~self.held_mask
        for slot in release_set:
            mask |= 1 << slot
        return mask

    def check_pre(self, snapshot: BeatSnapshot) -> ConservationPre:
        if not snapshot.is_contiguous_prefix:
            raise ModelError(
                f"canAllocate value {snapshot.can_allocate} is not a contiguous prefix"
            )
        if snapshot.allocate_count > snapshot.prefix_count:
            raise IllegalInputError(
                f"allocateCount={snapshot.allocate_count} exceeds valid prefix "
                f"{snapshot.prefix_count} (canAllocate=0b{snapshot.can_allocate:03b})"
            )
        free_mask = snapshot.free_bitmap & ALL_SLOT_MASK
        held_mask = self.held_mask
        required_free = ALL_SLOT_MASK & ~held_mask
        missing = required_free & ~free_mask
        if missing:
            raise IllegalInputError(
                f"illegal free_bitmap: non-held slots {slots_of(missing)} have bit 0; "
                f"held={sorted(self.held)}, free_bitmap=0x{free_mask:04x}"
            )
        for slot in sorted(self.must_be_zero):
            if slot in self.held and ((free_mask >> slot) & 1):
                raise IllegalInputError(
                    f"slot {slot} allocated on previous beat still has free_bitmap=1; "
                    "caller must drive 0 on the next beat to avoid duplicate reclaim"
                )
        released = tuple(
            sorted(slot for slot in self.held if ((free_mask >> slot) & 1) == 1)
        )
        offers = snapshot.valid_offers
        if len(set(offers)) != len(offers):
            raise ModelError(f"duplicate valid offer slot identities: {offers}")
        released_set = set(released)
        for slot in offers:
            if slot < 0 or slot >= SLOT_COUNT:
                raise ModelError(f"offered slot {slot} outside 0..15")
            if slot in released_set:
                raise ModelError(
                    f"forbidden side effect: slot {slot} released on this beat was "
                    "offered on the same beat"
                )
            if slot in self.held:
                raise ModelError(
                    f"forbidden side effect: offered slot {slot} is still held; "
                    f"held={sorted(self.held)}"
                )
            if ((free_mask >> slot) & 1) == 0:
                raise IllegalInputError(
                    f"offered slot {slot} has free_bitmap=0 (caller claims held) "
                    f"while DUT offers it"
                )
        consumed = snapshot.consumed_offers
        return ConservationPre(
            offers=tuple(offers),
            consumed=tuple(consumed),
            released=released,
            must_be_zero=tuple(sorted(self.must_be_zero)),
            held_before=frozenset(self.held),
        )

    def apply_beat(
        self, snapshot: BeatSnapshot, pre: ConservationPre | None = None
    ) -> ConservationEffect:
        if pre is None:
            pre = self.check_pre(snapshot)
        released_set = set(pre.released)
        consumed_set = set(pre.consumed)
        overlap = released_set & consumed_set
        if overlap:
            raise ModelError(
                f"forbidden side effect: same slot(s) {sorted(overlap)} allocated and released in one beat"
            )
        if not consumed_set.isdisjoint(set(pre.held_before)):
            raise ModelError(
                "forbidden side effect: held slot consumed again: "
                + str(sorted(consumed_set & set(pre.held_before)))
            )
        returned = []
        for slot in pre.consumed:
            if slot in self.pending_releases:
                del self.pending_releases[slot]
                self.returned_counts[slot] = self.returned_counts.get(slot, 0) + 1
                returned.append(slot)
        for slot in pre.released:
            self.pending_releases[slot] = self.beats
            self.returned_counts.setdefault(slot, 0)
        held_after = (self.held - released_set) | consumed_set
        for slot in pre.consumed:
            self.allocation_counts[slot] = self.allocation_counts.get(slot, 0) + 1
        self.held = set(held_after)
        self.must_be_zero = set(pre.consumed)
        self.beats += 1
        return ConservationEffect(
            released=pre.released,
            consumed=pre.consumed,
            returned_from_release=tuple(returned),
            held_before=pre.held_before,
            held_after=frozenset(held_after),
            pending_releases_after=tuple(sorted(self.pending_releases)),
            allocation_counts_after=dict(self.allocation_counts),
        )

    def debug_state(self) -> dict[str, Any]:
        return {
            "held": sorted(self.held),
            "must_be_zero": sorted(self.must_be_zero),
            "pending_releases": dict(self.pending_releases),
            "returned_counts": dict(self.returned_counts),
            "allocation_counts": dict(self.allocation_counts),
            "beats": self.beats,
        }
