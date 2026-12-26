"""Independent-EV comparison and completion checker for BitMapFreeList_2.

The checker consumes an immutable pre-edge snapshot of all real DUT pins,
computes expected valid-prefix offers from the independent FreeListModel using
only the real input history, compares them through a Toffee Scoreboard
(rank-labelled dict records), and only then commits the rising-edge model
update. Invalid ranks (rank >= model windowCount) are don't-care and are not
compared. No DUT internal state is read.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toffee import Scoreboard

from model import FreeListModel, ModelInvariantError, StepResult
from transactions import CycleRequest, CycleSnapshot


class CheckerStateError(RuntimeError):
    """Cycle check/commit ordering or completion obligation was violated."""


@dataclass(frozen=True, slots=True)
class PendingCycle:
    snapshot: CycleSnapshot
    expected_prefix: tuple[int, ...]
    is_reset: bool


class FreeListChecker:
    """Pre-edge compare then edge-commit checker with an independent ledger."""

    def __init__(
        self,
        name: str = "BitMapFreeList_2.expected_vs_actual",
        *,
        model: FreeListModel | None = None,
    ) -> None:
        self.model = model if model is not None else FreeListModel()
        self.scoreboard = Scoreboard(name, max_differences=10)
        self.pending: PendingCycle | None = None
        self.cycles_checked = 0
        self.reset_cycles = 0
        self.comparisons = 0
        self.comparison_cycles = 0

    def pre_edge(self, snapshot: CycleSnapshot) -> PendingCycle:
        """Validate legal inputs and compare every valid-prefix slot output."""
        if not isinstance(snapshot, CycleSnapshot):
            raise TypeError(
                f"pre_edge expects CycleSnapshot, got {type(snapshot).__name__}"
            )
        if self.pending is not None:
            raise CheckerStateError(
                "previous pre-edge snapshot was not committed at the rising edge"
            )
        request = CycleRequest(
            reset=snapshot.reset,
            free_bitmap=snapshot.io_freeBitmap,
            allocate_count=snapshot.io_allocateCount,
        )
        if snapshot.reset:
            self.model.validate_request(request)
            expected_prefix = self.model.reset_offer_prefix()
            is_reset = True
        else:
            self.model.validate_request(request)
            expected_prefix = self.model.expected_offer_prefix()
            is_reset = False

        actual_slots = snapshot.slots
        for rank, expected_slot in enumerate(expected_prefix):
            expected = {"rank": rank, "slot": expected_slot}
            actual = {"rank": rank, "slot": actual_slots[rank]}
            self.scoreboard.check(expected=expected, actual=actual)
        self.comparisons += len(expected_prefix)
        self.comparison_cycles += 1
        pending = PendingCycle(
            snapshot=snapshot,
            expected_prefix=tuple(expected_prefix),
            is_reset=is_reset,
        )
        self.pending = pending
        return pending

    def post_edge(self) -> StepResult:
        """Commit the rising-edge transition for the pending pre-edge cycle."""
        if self.pending is None:
            raise CheckerStateError(
                "post_edge called without a pending pre-edge snapshot"
            )
        pending = self.pending
        snapshot = pending.snapshot
        request = CycleRequest(
            reset=snapshot.reset,
            free_bitmap=snapshot.io_freeBitmap,
            allocate_count=snapshot.io_allocateCount,
        )
        try:
            step = self.model.apply_request(request)
        finally:
            self.pending = None
        self.cycles_checked += 1
        if pending.is_reset:
            self.reset_cycles += 1
        return step

    def assert_settled(self) -> dict[str, Any]:
        """Verify no pending cycle, ledger invariants and bounded comparisons."""
        if self.pending is not None:
            raise CheckerStateError(
                "pending pre-edge cycle was not committed before finish"
            )
        try:
            self.model.check_invariants()
        except ModelInvariantError:
            self.pending = None
            raise
        if self.cycles_checked != self.comparison_cycles:
            raise CheckerStateError(
                f"checked cycles {self.cycles_checked} != compared cycles {self.comparison_cycles}"
            )
        return {
            "cycles_checked": self.cycles_checked,
            "reset_cycles": self.reset_cycles,
            "comparisons": self.comparisons,
            "window_count": self.model.window_count,
            "head": self.model.head,
            "tail": self.model.tail,
            "reserved_mask": self.model.reserved_mask,
            "held_mask": self.model.held_mask,
        }
