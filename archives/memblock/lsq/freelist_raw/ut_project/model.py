"""Independent behavioural window model for BitMapFreeList_1.

The model is written from the verification contract in
docs/spec/design/BitMapFreeList_1.md (all dynamic requirements remain
inferred/open until an approved specification is supplied). It maintains a
logical FIFO window, a reserved set, and an ownership ledger using high-level
list/set semantics instead of the RTL ring pointers; it never reads live DUT
outputs or internal registers to construct expected values.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from transactions import (
    ALLOC_WIDTH,
    COUNT_MAX,
    RESERVED_ONLY_BITMAP,
    SLOT_COUNT,
    WINDOW_SIZE,
    BitMapCycleRequest,
    LegalDomainError,
    TransactionError,
)


def _bit(mask: int, slot: int) -> int:
    return (mask >> slot) & 1


def _mask_of(slots: Iterable[int]) -> int:
    mask = 0
    for slot in slots:
        mask |= 1 << slot
    return mask


@dataclass(frozen=True)
class ExpectedOutputs:
    can_allocate: tuple[int, int, int]
    allocate_slots: tuple[int | None, int | None, int | None]
    window_count: int

    @property
    def valid_ranks(self) -> tuple[int, ...]:
        return tuple(rank for rank, bit in enumerate(self.can_allocate) if bit == 1)

    @property
    def valid_slots(self) -> tuple[int, ...]:
        return tuple(
            int(self.allocate_slots[rank])
            for rank in self.valid_ranks
            if self.allocate_slots[rank] is not None
        )


def _outputs_for(window: tuple[int, ...]) -> ExpectedOutputs:
    count = len(window)
    can = (
        1 if count > 0 else 0,
        1 if count > 1 else 0,
        1 if count > 2 else 0,
    )
    padded: list[int | None] = list(window[:3])
    while len(padded) < 3:
        padded.append(None)
    return ExpectedOutputs(
        can_allocate=can,
        allocate_slots=(padded[0], padded[1], padded[2]),
        window_count=count,
    )


@dataclass(frozen=True)
class ModelTransition:
    request: BitMapCycleRequest
    is_reset: bool
    pre_outputs: ExpectedOutputs
    post_outputs: ExpectedOutputs
    pre_window_count: int
    post_window_count: int
    pre_reserved_mask: int
    post_reserved_mask: int
    refill_candidates: tuple[int, ...]
    refill_selected: tuple[int, ...]
    delivered_slots: tuple[int, ...]
    released_slots: tuple[int, ...]
    refill_eligible: bool
    new_release_visible_same_cycle: int
    wrap_slot55_to_0: bool
    wrap_headptr_mod6: bool
    round_index: int
    next_window: tuple[int, ...]
    next_reserved_mask: int
    next_held: frozenset[int]
    next_pending_alloc: frozenset[int]
    next_prev_free_bitmap: int
    next_round_index: int
    next_last_delivered: int | None
    next_head_ring: int
    next_initialized: bool


class BitMapWindowModel:
    """Conceptual FIFO window, reserved set and ownership history model."""

    def __init__(self) -> None:
        self.initialized = False
        self.window: tuple[int, ...] = ()
        self.reserved_mask = 0
        self.held: frozenset[int] = frozenset()
        self.pending_alloc: frozenset[int] = frozenset()
        self.prev_free_bitmap = 0
        self.round_index = 1
        self.last_delivered: int | None = None
        self.head_ring = 0

    # -- planning ---------------------------------------------------------
    def preview(self, request: BitMapCycleRequest) -> ModelTransition:
        if request.reset == 1:
            return self._preview_reset(request)
        return self._preview_cycle(request)

    def apply(self, transition: ModelTransition) -> None:
        self.initialized = transition.next_initialized
        self.window = transition.next_window
        self.reserved_mask = transition.next_reserved_mask
        self.held = transition.next_held
        self.pending_alloc = transition.next_pending_alloc
        self.prev_free_bitmap = transition.next_prev_free_bitmap
        self.round_index = transition.next_round_index
        self.last_delivered = transition.next_last_delivered
        self.head_ring = transition.next_head_ring

    def _preview_reset(self, request: BitMapCycleRequest) -> ModelTransition:
        if request.allocate_count != 0:
            raise LegalDomainError(
                "reset cycle requires allocate_count=0, "
                f"got {request.allocate_count}"
            )
        if (request.free_bitmap & RESERVED_ONLY_BITMAP) != RESERVED_ONLY_BITMAP:
            raise LegalDomainError(
                "reset release requires freeBitmap[5:0]=6'h3F, got "
                f"0x{request.free_bitmap:014x}"
            )
        pre_outputs = _outputs_for(self.window) if self.initialized else _outputs_for(())
        pre_window_count = len(self.window) if self.initialized else 0
        pre_reserved_mask = self.reserved_mask if self.initialized else 0
        window = tuple(range(WINDOW_SIZE))
        held = frozenset(
            slot for slot in range(SLOT_COUNT)
            if _bit(request.free_bitmap, slot) == 0
        )
        post_outputs = _outputs_for(window)
        return ModelTransition(
            request=request,
            is_reset=True,
            pre_outputs=pre_outputs,
            post_outputs=post_outputs,
            pre_window_count=pre_window_count,
            post_window_count=len(window),
            pre_reserved_mask=pre_reserved_mask,
            post_reserved_mask=_mask_of(window),
            refill_candidates=(),
            refill_selected=(),
            delivered_slots=(),
            released_slots=(),
            refill_eligible=False,
            new_release_visible_same_cycle=0,
            wrap_slot55_to_0=False,
            wrap_headptr_mod6=False,
            round_index=1,
            next_window=window,
            next_reserved_mask=_mask_of(window),
            next_held=held,
            next_pending_alloc=frozenset(),
            next_prev_free_bitmap=request.free_bitmap,
            next_round_index=1,
            next_last_delivered=None,
            next_head_ring=0,
            next_initialized=True,
        )

    def _preview_cycle(self, request: BitMapCycleRequest) -> ModelTransition:
        if not self.initialized:
            raise TransactionError(
                "BitMapFreeList_1 model requires a reset cycle before non-reset cycles"
            )
        window = self.window
        old_count = len(window)
        if old_count > WINDOW_SIZE:
            raise TransactionError(f"model window overflow: {old_count}")
        reserved_mask = self.reserved_mask
        reserved = set(window)

        # Legal domain: reserved slots stay free (bit 1) in freeBitmap.
        missing_reserved = reserved_mask & ~request.free_bitmap
        if missing_reserved:
            slots = [
                slot for slot in sorted(reserved)
                if _bit(missing_reserved, slot)
            ]
            raise LegalDomainError(
                "reserved window slot(s) must remain free in freeBitmap: "
                + ", ".join(str(slot) for slot in slots)
            )

        # Legal domain: slots delivered last cycle must now be allocated (0).
        still_free = [
            slot for slot in sorted(self.pending_alloc)
            if _bit(request.free_bitmap, slot) == 1
        ]
        if still_free:
            raise LegalDomainError(
                "delivered slot(s) must be allocated (freeBitmap bit 0): "
                + ", ".join(str(slot) for slot in still_free)
            )

        visible_capacity = min(old_count, ALLOC_WIDTH)
        if request.allocate_count > visible_capacity:
            raise LegalDomainError(
                f"allocate_count={request.allocate_count} exceeds valid prefix "
                f"{visible_capacity} (window_count={old_count})"
            )
        if request.allocate_count > COUNT_MAX:
            raise LegalDomainError(
                f"allocate_count={request.allocate_count} exceeds {COUNT_MAX}"
            )

        pre_outputs = _outputs_for(window)

        # Ownership ledger updates based on current freeBitmap.
        current_held = frozenset(
            slot for slot in range(SLOT_COUNT)
            if _bit(request.free_bitmap, slot) == 0
        )
        released = tuple(
            slot for slot in sorted(self.held)
            if slot not in current_held
        )

        # Independent refill selection: lowest-numbered unreserved free slots.
        candidates = tuple(
            slot for slot in range(SLOT_COUNT)
            if _bit(request.free_bitmap, slot) == 1 and slot not in reserved
        )
        max_refill_by_window = max(0, min(ALLOC_WIDTH, WINDOW_SIZE - old_count))
        refill_count = min(len(candidates), max_refill_by_window)
        selected = candidates[:refill_count]
        delivered = window[:request.allocate_count]
        new_window = window[request.allocate_count:] + selected
        if len(new_window) != old_count - request.allocate_count + refill_count:
            raise TransactionError("window accounting mismatch")
        if len(set(new_window)) != len(new_window):
            raise TransactionError("model produced duplicate reserved slots")

        post_outputs = _outputs_for(new_window)

        # Wrap/ownership coverage metadata (not part of expected payload).
        visible_pre = set(window[:min(old_count, ALLOC_WIDTH)])
        new_release_visible = int(
            any(slot in visible_pre for slot in released)
        )
        seq = list(delivered)
        prev_last = self.last_delivered
        wrap_55_to_0 = False
        for slot in seq:
            if prev_last == 55 and slot == 0:
                wrap_55_to_0 = True
            prev_last = slot
        next_last = prev_last
        next_round = self.round_index + (1 if wrap_55_to_0 else 0)
        new_head_ring = (self.head_ring + request.allocate_count) % WINDOW_SIZE
        wrap_headptr = (
            self.head_ring + request.allocate_count >= WINDOW_SIZE
        )

        return ModelTransition(
            request=request,
            is_reset=False,
            pre_outputs=pre_outputs,
            post_outputs=post_outputs,
            pre_window_count=old_count,
            post_window_count=len(new_window),
            pre_reserved_mask=reserved_mask,
            post_reserved_mask=_mask_of(new_window),
            refill_candidates=candidates,
            refill_selected=selected,
            delivered_slots=delivered,
            released_slots=released,
            refill_eligible=refill_count > 0,
            new_release_visible_same_cycle=new_release_visible,
            wrap_slot55_to_0=wrap_55_to_0,
            wrap_headptr_mod6=wrap_headptr,
            round_index=self.round_index,
            next_window=new_window,
            next_reserved_mask=_mask_of(new_window),
            next_held=current_held,
            next_pending_alloc=frozenset(delivered),
            next_prev_free_bitmap=request.free_bitmap,
            next_round_index=next_round,
            next_last_delivered=next_last,
            next_head_ring=new_head_ring,
            next_initialized=True,
        )
