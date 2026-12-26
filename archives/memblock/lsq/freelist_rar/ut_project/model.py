"""Independent window-FIFO and slot-ownership model for BitMapFreeList.

Derived from the verification specification (docs/spec/verification/BitMapFreeList.md
sections 2 and 5, inferred from FreeList.scala).  It never reads DUT outputs or
internal signals: expected snapshots, refill eligibility and per-slot lifecycle
settlement come from this independent ledger only.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any

from transactions import (
    ALLOC_WIDTH,
    CandidateSnapshot,
    CycleRequest,
    LegalDomainError,
    POOL_SIZE,
)

WINDOW_SIZE = 6
ALL_BITS = (1 << POOL_SIZE) - 1
INITIAL_WINDOW = tuple(range(WINDOW_SIZE))


def _bitmap_of(slots: set[int] | tuple[int, ...] | list[int]) -> int:
    value = 0
    for slot in slots:
        value |= 1 << slot
    return value


def _popcount(value: int) -> int:
    return bin(value & ALL_BITS).count("1")


@dataclass(frozen=True)
class CyclePlan:
    """Independent prediction for one rising-edge transaction."""

    request: CycleRequest
    expected: CandidateSnapshot
    delivered_slots: tuple[int, ...]
    refill_slots: tuple[int, ...]
    window_count_before: int
    space_before: int
    candidate_count: int
    newly_released_count: int
    head_index_before: int
    reserved_mask: int
    allocated_mask: int
    completed_round: int | None

    @property
    def context(self) -> dict[str, Any]:
        return {
            "window_count_before": self.window_count_before,
            "space_before": self.space_before,
            "candidate_count": self.candidate_count,
            "newly_released_count": self.newly_released_count,
            "refill_count": len(self.refill_slots),
            "head_index_before": self.head_index_before,
            "completed_round": self.completed_round,
        }


class FreeListModel:
    """Independent 6-entry window FIFO plus reserved/allocated slot ledgers."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._window: deque[int] = deque(INITIAL_WINDOW)
        self._reserved: set[int] = set(INITIAL_WINDOW)
        self._allocated: set[int] = set()
        self._last_free_bitmap = 0x3F
        self._head_index = 0
        self._tail_index = 0
        self.delivered_history: list[int] = []
        self._round_delivered: set[int] = set()
        self.completed_rounds = 0

    @property
    def window(self) -> tuple[int, ...]:
        return tuple(self._window)

    @property
    def window_count(self) -> int:
        return len(self._window)

    @property
    def reserved(self) -> frozenset[int]:
        return frozenset(self._reserved)

    @property
    def allocated(self) -> frozenset[int]:
        return frozenset(self._allocated)

    @property
    def reserved_mask(self) -> int:
        return _bitmap_of(self._reserved)

    @property
    def allocated_mask(self) -> int:
        return _bitmap_of(self._allocated)

    @property
    def head_index(self) -> int:
        return self._head_index

    def snapshot(self) -> CandidateSnapshot:
        slots = list(self._window)[:ALLOC_WIDTH]
        while len(slots) < ALLOC_WIDTH:
            slots.append(0)
        can = tuple(rank < len(self._window) for rank in range(ALLOC_WIDTH))
        return CandidateSnapshot(allocate_slots=tuple(slots), can_allocate=can)

    def prepare(self, free_bitmap: int, allocate_count: int) -> CyclePlan:
        """Validate one legal request and predict its pre-edge outputs/state."""

        request = CycleRequest(free_bitmap, allocate_count)
        # Slots the caller held and now marks free (0->1) are released before
        # the edge; they are no longer in the allocated obligation ledger.
        self._allocated = {
            slot
            for slot in self._allocated
            if not ((free_bitmap >> slot) & 1)
        }
        reserved_mask = self.reserved_mask
        allocated_mask = self.allocated_mask
        cleared_reserved = reserved_mask & ~free_bitmap
        if cleared_reserved:
            raise LegalDomainError(
                "reserved cached slots must keep free_bitmap=1; "
                f"cleared reserved bits=0x{cleared_reserved:x}"
            )
        still_free_allocated = allocated_mask & free_bitmap
        if still_free_allocated:
            raise LegalDomainError(
                "allocated slots must keep free_bitmap=0; "
                f"allocated bits still 1=0x{still_free_allocated:x}"
            )
        if reserved_mask & allocated_mask:
            raise LegalDomainError("reserved and allocated ledgers overlap")

        expected = self.snapshot()
        if allocate_count > expected.valid_prefix_len:
            raise LegalDomainError(
                f"allocate_count={allocate_count} exceeds contiguous valid "
                f"prefix length {expected.valid_prefix_len}"
            )

        candidates = [
            slot
            for slot in range(POOL_SIZE)
            if ((free_bitmap >> slot) & 1) and slot not in self._reserved
        ]
        space_before = WINDOW_SIZE - len(self._window)
        refill_limit = min(ALLOC_WIDTH, len(candidates), space_before)
        refill_slots = tuple(candidates[:refill_limit])
        delivered = tuple(list(self._window)[:allocate_count])
        newly_released = _popcount(free_bitmap & ~self._last_free_bitmap)
        round_after = self._round_delivered | set(delivered)
        completed_round = None
        if len(round_after) == POOL_SIZE:
            completed_round = self.completed_rounds + 1

        return CyclePlan(
            request=request,
            expected=expected,
            delivered_slots=delivered,
            refill_slots=refill_slots,
            window_count_before=len(self._window),
            space_before=space_before,
            candidate_count=len(candidates),
            newly_released_count=newly_released,
            head_index_before=self._head_index,
            reserved_mask=reserved_mask,
            allocated_mask=allocated_mask,
            completed_round=completed_round,
        )

    def commit(self, plan: CyclePlan) -> None:
        """Advance the independent ledger after the DUT snapshot was compared."""

        allocate_count = plan.request.allocate_count
        for _ in range(allocate_count):
            self._window.popleft()
        self._window.extend(plan.refill_slots)
        self._reserved = (self._reserved - set(plan.delivered_slots)) | set(
            plan.refill_slots
        )
        self._allocated |= set(plan.delivered_slots)
        self._head_index = (self._head_index + allocate_count) % WINDOW_SIZE
        self._tail_index = (self._tail_index + len(plan.refill_slots)) % WINDOW_SIZE
        self._last_free_bitmap = plan.request.free_bitmap
        self.delivered_history.extend(plan.delivered_slots)
        self._round_delivered |= set(plan.delivered_slots)
        if len(self._round_delivered) == POOL_SIZE:
            self.completed_rounds += 1
            self._round_delivered.clear()
        if len(self._window) > WINDOW_SIZE:
            raise AssertionError("independent window exceeded capacity 6")
        if len(set(self._window)) != len(self._window):
            raise AssertionError(
                f"independent window contains duplicate slots: {list(self._window)}"
            )


class ScenarioRunner:
    """Drive one real-DUT env through the independent model transaction path."""

    def __init__(self, env: Any) -> None:
        self.env = env
        self.model = FreeListModel()
        self.cycles = 0

    async def reset(self):
        self.model.reset()
        assert_obs, release_obs = await self.env.reset(expected=self.model.snapshot())
        return assert_obs, release_obs

    async def cycle(self, free_bitmap: int, allocate_count: int):
        plan = self.model.prepare(free_bitmap, allocate_count)
        observation = await self.env.step(
            plan.request,
            expected=plan.expected,
            valid_prefix_len=plan.expected.valid_prefix_len,
            reserved_mask=plan.reserved_mask,
            allocated_mask=plan.allocated_mask,
            coverage_context=plan.context,
        )
        self.model.commit(plan)
        self.cycles += 1
        return observation, plan

    def finish(self) -> dict[str, Any]:
        return self.env.finish()
