"""Independent candidate ledger model for BitMapFreeList_2.

Basis: inferred characterization from ut_project/docs/spec/design/
BitMapFreeList_2.md (do not treat as a confirmed independent specification).
The model maintains its own window FIFO, head/tail pointers, reserved mask and
caller-held mask from the real pre-edge input history only. It never reads DUT
internal registers or source assertions.

Behavior implemented (candidate, inferred):
- window FIFO of 6 slots, head/tail pointers modulo 6;
- refill candidates = io_freeBitmap & ~reservedMask, lowest slot index first,
  at most 3 per cycle and limited by free window capacity;
- confirmed allocation consumes the first io_allocateCount slots from head;
- outputs offer window[(head + rank) % 6] for rank < min(3, windowCount);
- reset reconstructs window [0..5], head=tail=0, windowCount=6,
  reservedMask=0x3F and clears caller ownership.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from transactions import (
    ALLOC_WIDTH,
    CycleRequest,
    FULL_MASK,
    INITIAL_RESERVED_MASK,
    POOL_SIZE,
    WINDOW_SIZE,
)


class IllegalStimulusError(ValueError):
    """Input is outside the candidate legal domain; not a DUT failure."""


class ModelInvariantError(AssertionError):
    """The independent ledger's own invariant was violated."""


@dataclass(frozen=True, slots=True)
class StepResult:
    kind: str
    allocated_slots: tuple[int, ...]
    released_slots: tuple[int, ...]
    refilled_slots: tuple[int, ...]
    window_count_before: int
    window_count_after: int
    head_before: int
    head_after: int
    tail_before: int
    tail_after: int
    reserved_mask_before: int
    reserved_mask_after: int
    held_mask_before: int
    held_mask_after: int
    refill_count: int
    cycle_kind: str
    window_phase_before: int
    tail_write_wrap: bool
    valid_prefix_before: tuple[int, ...]


class FreeListModel:
    """Independent ownership/window ledger for the 36-slot, width-3 FreeList."""

    def __init__(self) -> None:
        self.reset_state()

    def reset_state(self) -> None:
        self.window: list[int] = [0, 1, 2, 3, 4, 5]
        self.head = 0
        self.tail = 0
        self.window_count = WINDOW_SIZE
        self.reserved_mask = INITIAL_RESERVED_MASK
        self.held_mask = 0

    def full_window_slots(self) -> tuple[int, ...]:
        return tuple(
            self.window[(self.head + offset) % WINDOW_SIZE]
            for offset in range(self.window_count)
        )

    def expected_offer_prefix(self) -> tuple[int, ...]:
        return tuple(
            self.window[(self.head + rank) % WINDOW_SIZE]
            for rank in range(min(ALLOC_WIDTH, self.window_count))
        )

    @staticmethod
    def reset_offer_prefix() -> tuple[int, ...]:
        return (0, 1, 2)

    def check_invariants(self) -> None:
        problems: list[str] = []
        if not 0 <= self.window_count <= WINDOW_SIZE:
            problems.append(f"window_count={self.window_count} outside 0..{WINDOW_SIZE}")
        if not 0 <= self.head < WINDOW_SIZE:
            problems.append(f"head={self.head} outside 0..{WINDOW_SIZE - 1}")
        if not 0 <= self.tail < WINDOW_SIZE:
            problems.append(f"tail={self.tail} outside 0..{WINDOW_SIZE - 1}")
        if not 0 <= self.held_mask <= FULL_MASK:
            problems.append(f"held_mask={self.held_mask:#x} outside 36-bit range")
        if not 0 <= self.reserved_mask <= FULL_MASK:
            problems.append(f"reserved_mask={self.reserved_mask:#x} outside 36-bit range")
        if problems:
            raise ModelInvariantError("; ".join(problems))

        full_slots = self.full_window_slots()
        for slot in full_slots:
            if not 0 <= slot < POOL_SIZE:
                problems.append(f"window slot {slot} outside 0..{POOL_SIZE - 1}")
        if len(set(full_slots)) != len(full_slots):
            problems.append(f"duplicate slots in valid window {full_slots}")
        if problems:
            raise ModelInvariantError("; ".join(problems))

        window_mask = 0
        for slot in full_slots:
            window_mask |= 1 << slot
        if window_mask != self.reserved_mask:
            problems.append(
                f"reserved_mask={self.reserved_mask:#x} != valid window mask={window_mask:#x}"
            )
        if self.reserved_mask.bit_count() != self.window_count:
            problems.append(
                f"popcount(reserved_mask)={self.reserved_mask.bit_count()} != window_count={self.window_count}"
            )
        if self.held_mask & self.reserved_mask:
            problems.append(
                f"held slots overlap reserved window: {self.held_mask & self.reserved_mask:#x}"
            )
        if (self.tail - self.head) % WINDOW_SIZE != self.window_count % WINDOW_SIZE:
            problems.append(
                f"(tail-head) mod {WINDOW_SIZE} != window_count mod {WINDOW_SIZE} "
                f"(head={self.head}, tail={self.tail}, count={self.window_count})"
            )
        if problems:
            raise ModelInvariantError("; ".join(problems))

    def validate_request(self, request: CycleRequest) -> None:
        if not isinstance(request, CycleRequest):
            raise TypeError(
                f"expected CycleRequest, got {type(request).__name__}"
            )
        if request.reset:
            if request.allocate_count != 0:
                raise IllegalStimulusError(
                    "reset cycle cannot confirm allocations: "
                    f"allocate_count={request.allocate_count}"
                )
            if INITIAL_RESERVED_MASK & (~request.free_bitmap & FULL_MASK):
                raise IllegalStimulusError(
                    "io_freeBitmap must keep reset reserved slots 0..5 set; "
                    f"free_bitmap={request.free_bitmap:#x}"
                )
            return

        self.check_invariants()
        if request.allocate_count > self.window_count:
            raise IllegalStimulusError(
                f"allocate_count={request.allocate_count} exceeds model "
                f"window_count={self.window_count}"
            )
        if self.reserved_mask & (~request.free_bitmap & FULL_MASK):
            raise IllegalStimulusError(
                "io_freeBitmap cleared reserved window slot(s): "
                f"{self.reserved_mask & (~request.free_bitmap & FULL_MASK):#x}"
            )
        held_zero = (~request.free_bitmap) & FULL_MASK
        unexpected_held = held_zero & (~self.held_mask & FULL_MASK)
        if unexpected_held:
            raise IllegalStimulusError(
                "io_freeBitmap marks slot(s) busy that the caller does not hold: "
                f"{unexpected_held:#x}"
            )
        held_overlap = self.held_mask & self.reserved_mask
        if held_overlap:
            raise ModelInvariantError(
                f"held slots overlap reserved window: {held_overlap:#x}"
            )

    def _normal_transition(self, request: CycleRequest) -> tuple[StepResult, dict[str, Any]]:
        self.validate_request(request)
        free_bitmap = request.free_bitmap
        window_before = list(self.window)
        head_before = self.head
        tail_before = self.tail
        count_before = self.window_count
        reserved_before = self.reserved_mask
        held_before = self.held_mask
        valid_prefix = self.expected_offer_prefix()
        phase_before = (
            0 if count_before == 0 else (2 if count_before == WINDOW_SIZE else 1)
        )

        released_mask = held_before & free_bitmap
        released_slots = tuple(
            slot for slot in range(POOL_SIZE) if (released_mask >> slot) & 1
        )
        refill_bitmap = free_bitmap & ((~reserved_before) & FULL_MASK)
        refill_candidates = [
            slot
            for slot in range(POOL_SIZE)
            if (refill_bitmap >> slot) & 1
        ][:ALLOC_WIDTH]
        capacity = WINDOW_SIZE - count_before
        refill_count = min(len(refill_candidates), capacity)
        refill_slots = tuple(refill_candidates[:refill_count])

        allocated_slots = tuple(
            window_before[(head_before + rank) % WINDOW_SIZE]
            for rank in range(request.allocate_count)
        )

        new_window = list(window_before)
        for offset, slot in enumerate(refill_slots):
            new_window[(tail_before + offset) % WINDOW_SIZE] = slot
        tail_write_wrap = any(
            (tail_before + offset) % WINDOW_SIZE < tail_before
            for offset in range(refill_count)
        )

        alloc_mask = 0
        for slot in allocated_slots:
            alloc_mask |= 1 << slot
        refill_mask = 0
        for slot in refill_slots:
            refill_mask |= 1 << slot

        head_after = (head_before + request.allocate_count) % WINDOW_SIZE
        tail_after = (tail_before + refill_count) % WINDOW_SIZE
        count_after = count_before + refill_count - request.allocate_count
        reserved_after = ((reserved_before & ~alloc_mask) | refill_mask) & FULL_MASK
        held_after = ((held_before & ~free_bitmap) | alloc_mask) & FULL_MASK

        if request.allocate_count and refill_count:
            cycle_kind = "alloc_with_refill"
        elif request.allocate_count:
            cycle_kind = "alloc_no_refill"
        elif refill_count:
            cycle_kind = "idle_with_refill"
        else:
            cycle_kind = "idle_no_refill"

        result = StepResult(
            kind="normal",
            allocated_slots=allocated_slots,
            released_slots=released_slots,
            refilled_slots=refill_slots,
            window_count_before=count_before,
            window_count_after=count_after,
            head_before=head_before,
            head_after=head_after,
            tail_before=tail_before,
            tail_after=tail_after,
            reserved_mask_before=reserved_before,
            reserved_mask_after=reserved_after,
            held_mask_before=held_before,
            held_mask_after=held_after,
            refill_count=refill_count,
            cycle_kind=cycle_kind,
            window_phase_before=phase_before,
            tail_write_wrap=tail_write_wrap,
            valid_prefix_before=valid_prefix,
        )
        next_state = {
            "window": new_window,
            "head": head_after,
            "tail": tail_after,
            "window_count": count_after,
            "reserved_mask": reserved_after,
            "held_mask": held_after,
        }
        return result, next_state

    def preview_request(self, request: CycleRequest) -> StepResult:
        """Compute the transition without mutating the ledger."""
        if request.reset:
            self.validate_request(request)
            prefix = self.expected_offer_prefix()
            return StepResult(
                kind="reset",
                allocated_slots=(),
                released_slots=(),
                refilled_slots=(),
                window_count_before=self.window_count,
                window_count_after=WINDOW_SIZE,
                head_before=self.head,
                head_after=0,
                tail_before=self.tail,
                tail_after=0,
                reserved_mask_before=self.reserved_mask,
                reserved_mask_after=INITIAL_RESERVED_MASK,
                held_mask_before=self.held_mask,
                held_mask_after=0,
                refill_count=0,
                cycle_kind="reset",
                window_phase_before=(
                    0 if self.window_count == 0
                    else (2 if self.window_count == WINDOW_SIZE else 1)
                ),
                tail_write_wrap=False,
                valid_prefix_before=prefix,
            )
        result, _ = self._normal_transition(request)
        return result

    def apply_request(self, request: CycleRequest) -> StepResult:
        """Apply the rising-edge transition for a validated pre-edge request."""
        if request.reset:
            result = self.preview_request(request)
            self.reset_state()
            self.check_invariants()
            return result
        result, next_state = self._normal_transition(request)
        self.window = next_state["window"]
        self.head = next_state["head"]
        self.tail = next_state["tail"]
        self.window_count = next_state["window_count"]
        self.reserved_mask = next_state["reserved_mask"]
        self.held_mask = next_state["held_mask"]
        self.check_invariants()
        return result
