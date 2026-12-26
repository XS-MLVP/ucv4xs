"""Independent reference model for the CounterFilter public-port contract.

The model is derived from the verification/design specifications (committed
entry set, full 10-bit equality, 4-cycle visibility, 15-slot ring pointer
wrap, duplicate copies as a multi-set, reset clearing) and from the input
history driven by the test.  It never reads DUT internal state and does not
copy RTL boundary expressions; expected query responses are computed only from
the model's own ring state.

Accounting separates offered, accepted, completed, cancelled and outstanding
entries per identity.  Legal-domain violations (occupancy above the candidate
maximum 12 or writing an occupied slot) raise `ModelDomainError` instead of
being silently accepted as functional behavior.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping

from transactions import (
    CacheLine,
    EnqBatch,
    LIFETIME_CYCLES,
    MAX_LEGAL_OCCUPANCY,
    PHYSICAL_SLOTS,
    QueryBatch,
)


class ModelDomainError(ValueError):
    """Raised when stimulus leaves the candidate legal input domain."""


@dataclass(frozen=True, slots=True)
class ModelEntry:
    line: CacheLine
    birth_edge: int
    batch_size: int
    enq_ptr_before: int
    enq_ptr_after: int


@dataclass(frozen=True, slots=True)
class ResetRecord:
    cleared_entries: int
    cleared_lines: tuple[tuple[tuple[int, int], int], ...]


@dataclass(frozen=True, slots=True)
class EdgeResult:
    edge_index: int
    enq_batch: EnqBatch
    dequeue_count: int
    dequeued_lines: tuple[tuple[int, int], ...]
    occupancy_before: int
    occupancy_after: int
    enq_ptr_before: int
    enq_ptr_after: int
    accepted_lines: tuple[tuple[int, int], ...]


@dataclass(frozen=True, slots=True)
class LifetimeSample:
    age: int
    hit: int
    batch_size: int
    duplicate_count: int
    occupancy: int
    scenario: str | None
    cleared_by_reset: bool
    enq_ptr_before: int | None
    enq_ptr_after: int | None


@dataclass
class _LineHistory:
    total_copies: int = 0
    expired_copies: int = 0
    last_batch_size: int = 1
    last_ptr_before: int | None = None
    last_ptr_after: int | None = None
    last_birth_edge: int | None = None


class CounterFilterReferenceModel:
    """Cycle-accurate independent model over the public transaction history."""

    def __init__(
        self,
        *,
        slots: int = PHYSICAL_SLOTS,
        max_legal_occupancy: int = MAX_LEGAL_OCCUPANCY,
        lifetime_cycles: int = LIFETIME_CYCLES,
    ) -> None:
        if slots <= 0 or max_legal_occupancy > slots:
            raise ValueError("invalid ring/occupancy configuration")
        if lifetime_cycles <= 0:
            raise ValueError("lifetime_cycles must be positive")
        self.slots = slots
        self.max_legal_occupancy = max_legal_occupancy
        self.lifetime_cycles = lifetime_cycles
        self._ring: list[ModelEntry | None] = [None] * slots
        self.enq_ptr = 0
        self.deq_ptr = 0
        self.edge_index = 0
        self._dequeue_due: dict[int, int] = {}
        self._line_history: dict[tuple[int, int], _LineHistory] = {}
        self._cleared_info: dict[tuple[int, int], tuple[int, int | None, int | None, int]] = {}
        self.total_enqueued_since_reset = 0
        # Per-identity accounting (offered/accepted/completed/cancelled).
        self.offered_by_line: dict[tuple[int, int], int] = {}
        self.accepted_by_line: dict[tuple[int, int], int] = {}
        self.completed_by_line: dict[tuple[int, int], int] = {}
        self.cancelled_by_line: dict[tuple[int, int], int] = {}
        self.rejected_by_line: dict[tuple[int, int], int] = {}

    # ------------------------------------------------------------------
    # State inspection
    # ------------------------------------------------------------------
    @property
    def occupancy(self) -> int:
        return sum(1 for entry in self._ring if entry is not None)

    def active_lines(self) -> set[tuple[int, int]]:
        return {entry.line.identity for entry in self._ring if entry is not None}

    def active_copies(self, line: tuple[int, int]) -> tuple[ModelEntry, ...]:
        return tuple(
            entry for entry in self._ring
            if entry is not None and entry.line.identity == line
        )

    def is_active(self, line: tuple[int, int]) -> bool:
        return any(
            entry is not None and entry.line.identity == line for entry in self._ring
        )

    def _due_at(self, edge_index: int) -> int:
        return self._dequeue_due.get(edge_index, 0)

    def predict_occupancy_after(self, enq_batch: EnqBatch) -> tuple[int, int, int]:
        before = self.occupancy
        due = self._due_at(self.edge_index)
        after = before - due + enq_batch.count
        return before, due, after

    def check_legal_enq(self, enq_batch: EnqBatch) -> None:
        before, due, after = self.predict_occupancy_after(enq_batch)
        if due > before:
            raise ModelDomainError(
                f"model dequeue count {due} exceeds occupancy {before} at edge {self.edge_index}"
            )
        if after > self.max_legal_occupancy:
            raise ModelDomainError(
                "enqueue exceeds candidate legal occupancy "
                f"{self.max_legal_occupancy}: occupancy_before={before}, "
                f"dequeue_due={due}, offered={enq_batch.count}, after={after}"
            )
        if after > self.slots:
            raise ModelDomainError(
                f"enqueue exceeds physical slot count {self.slots}: after={after}"
            )

    # ------------------------------------------------------------------
    # Expected combinational query responses
    # ------------------------------------------------------------------
    def query_expected(self, query_batch: QueryBatch) -> tuple[int, int, int]:
        active = self.active_lines()
        expected: list[int] = []
        for request in query_batch.ports:
            hit = 1 if request.valid == 1 and request.line in active else 0
            expected.append(hit)
        return tuple(expected)

    # ------------------------------------------------------------------
    # Rising-edge state transition
    # ------------------------------------------------------------------
    def advance(self, enq_batch: EnqBatch) -> EdgeResult:
        edge = self.edge_index
        occupancy_before = self.occupancy
        due = self._due_at(edge)
        if due > occupancy_before:
            raise ModelDomainError(
                f"dequeue count {due} exceeds occupancy {occupancy_before} at edge {edge}"
            )
        occupancy_after_dequeue = occupancy_before - due
        if occupancy_after_dequeue + enq_batch.count > self.max_legal_occupancy:
            raise ModelDomainError(
                "enqueue exceeds candidate legal occupancy "
                f"{self.max_legal_occupancy}: occupancy_before={occupancy_before}, "
                f"dequeue_due={due}, offered={enq_batch.count}, "
                f"after={occupancy_after_dequeue + enq_batch.count}"
            )
        self._dequeue_due.pop(edge, 0)

        dequeued_lines: list[tuple[int, int]] = []
        for offset in range(due):
            slot_index = (self.deq_ptr + offset) % self.slots
            entry = self._ring[slot_index]
            if entry is None:
                raise ModelDomainError(
                    f"dequeue at edge {edge} targets empty slot {slot_index}"
                )
            line = entry.line.identity
            dequeued_lines.append(line)
            self.completed_by_line[line] = self.completed_by_line.get(line, 0) + 1
            history = self._line_history.setdefault(line, _LineHistory())
            history.expired_copies += 1
            self._ring[slot_index] = None
        if due:
            self.deq_ptr = (self.deq_ptr + due) % self.slots

        enq_ptr_before = self.enq_ptr
        batch_size = enq_batch.count
        enq_ptr_after = (enq_ptr_before + batch_size) % self.slots
        accepted_lines: list[tuple[int, int]] = []

        for line in enq_batch.lines:
            slot_index = self.enq_ptr
            if self._ring[slot_index] is not None:
                raise ModelDomainError(
                    f"enqueue would overwrite active slot {slot_index} at edge {edge}"
                )
            entry = ModelEntry(
                line=line,
                birth_edge=edge,
                batch_size=batch_size,
                enq_ptr_before=enq_ptr_before,
                enq_ptr_after=enq_ptr_after,
            )
            self._ring[slot_index] = entry
            self.enq_ptr = (self.enq_ptr + 1) % self.slots
            identity = line.identity
            self.offered_by_line[identity] = self.offered_by_line.get(identity, 0) + 1
            self.accepted_by_line[identity] = self.accepted_by_line.get(identity, 0) + 1
            accepted_lines.append(identity)
            history = self._line_history.setdefault(identity, _LineHistory())
            history.total_copies += 1
            history.last_batch_size = batch_size
            history.last_ptr_before = enq_ptr_before
            history.last_ptr_after = enq_ptr_after
            history.last_birth_edge = edge
            self._cleared_info.pop(identity, None)
            self.total_enqueued_since_reset += 1

        if batch_size:
            self._dequeue_due[edge + self.lifetime_cycles] = batch_size

        self.edge_index = edge + 1
        return EdgeResult(
            edge_index=edge,
            enq_batch=enq_batch,
            dequeue_count=due,
            dequeued_lines=tuple(dequeued_lines),
            occupancy_before=occupancy_before,
            occupancy_after=self.occupancy,
            enq_ptr_before=enq_ptr_before,
            enq_ptr_after=enq_ptr_after,
            accepted_lines=tuple(accepted_lines),
        )

    # ------------------------------------------------------------------
    # Reset
    # ------------------------------------------------------------------
    def reset(self) -> ResetRecord:
        cleared_lines: list[tuple[tuple[int, int], int]] = []
        cleared_info: dict[tuple[int, int], tuple[int, int | None, int | None, int]] = {}
        for entry in self._ring:
            if entry is None:
                continue
            line = entry.line.identity
            self.cancelled_by_line[line] = self.cancelled_by_line.get(line, 0) + 1
            cleared_lines.append((line, 1))
            previous = cleared_info.get(line)
            copies = 1 if previous is None else previous[3] + 1
            cleared_info[line] = (
                entry.batch_size,
                entry.enq_ptr_before,
                entry.enq_ptr_after,
                copies,
            )
        cleared_entries = sum(count for _, count in cleared_lines)
        self._ring = [None] * self.slots
        self.enq_ptr = 0
        self.deq_ptr = 0
        self.edge_index = 0
        self._dequeue_due.clear()
        self._line_history.clear()
        self._cleared_info = cleared_info
        self.total_enqueued_since_reset = 0
        return ResetRecord(cleared_entries, tuple(cleared_lines))

    # ------------------------------------------------------------------
    # Coverage-supporting lifecycle facts (derived from model history)
    # ------------------------------------------------------------------
    def lifetime_samples(
        self, line: tuple[int, int], hit: int
    ) -> tuple[LifetimeSample, ...]:
        active = self.active_copies(line)
        occupancy = self.occupancy
        if active:
            active_count = len(active)
            history = self._line_history.get(line)
            expired_copies = history.expired_copies if history is not None else 0
            samples: list[LifetimeSample] = []
            for entry in active:
                age = (self.edge_index - 1) - entry.birth_edge
                if age < 0:
                    raise ModelDomainError(
                        f"negative age {age} for line {line} at edge_index={self.edge_index}"
                    )
                if active_count > 1:
                    scenario = "duplicate_active_hit"
                elif expired_copies > 0:
                    scenario = "duplicate_masked_hit"
                else:
                    scenario = None
                samples.append(
                    LifetimeSample(
                        age=age,
                        hit=hit,
                        batch_size=entry.batch_size,
                        duplicate_count=active_count,
                        occupancy=occupancy,
                        scenario=scenario,
                        cleared_by_reset=False,
                        enq_ptr_before=entry.enq_ptr_before,
                        enq_ptr_after=entry.enq_ptr_after,
                    )
                )
            return tuple(samples)

        history = self._line_history.get(line)
        if history is not None and history.total_copies > 0:
            duplicate_count = min(15, history.total_copies)
            scenario = (
                "duplicate_final_expire_miss"
                if duplicate_count > 1
                else "unique_expired_miss"
            )
            return (
                LifetimeSample(
                    age=self.lifetime_cycles,
                    hit=hit,
                    batch_size=history.last_batch_size,
                    duplicate_count=duplicate_count,
                    occupancy=occupancy,
                    scenario=scenario,
                    cleared_by_reset=False,
                    enq_ptr_before=history.last_ptr_before,
                    enq_ptr_after=history.last_ptr_after,
                ),
            )

        cleared = self._cleared_info.get(line)
        if cleared is not None:
            batch_size, _ptr_before, _ptr_after, copies = cleared
            return (
                LifetimeSample(
                    age=self.lifetime_cycles,
                    hit=hit,
                    batch_size=batch_size,
                    duplicate_count=min(15, max(1, copies)),
                    occupancy=occupancy,
                    scenario="reset_cleared_miss",
                    cleared_by_reset=True,
                    enq_ptr_before=None,
                    enq_ptr_after=None,
                ),
            )
        return ()

    # ------------------------------------------------------------------
    # Accounting and conservation
    # ------------------------------------------------------------------
    def active_by_line(self) -> dict[tuple[int, int], int]:
        counts: dict[tuple[int, int], int] = {}
        for entry in self._ring:
            if entry is not None:
                line = entry.line.identity
                counts[line] = counts.get(line, 0) + 1
        return counts

    def accounting_issues(self) -> list[str]:
        issues: list[str] = []
        active = self.active_by_line()
        lines: set[tuple[int, int]] = set()
        for table in (
            self.offered_by_line,
            self.accepted_by_line,
            self.completed_by_line,
            self.cancelled_by_line,
            self.rejected_by_line,
            active,
        ):
            lines.update(table)
        for line in sorted(lines):
            offered = self.offered_by_line.get(line, 0)
            accepted = self.accepted_by_line.get(line, 0)
            completed = self.completed_by_line.get(line, 0)
            cancelled = self.cancelled_by_line.get(line, 0)
            rejected = self.rejected_by_line.get(line, 0)
            outstanding = active.get(line, 0)
            if offered != accepted + rejected:
                issues.append(
                    f"line {line}: offered={offered} != accepted={accepted}+rejected={rejected}"
                )
            if accepted != completed + cancelled + outstanding:
                issues.append(
                    f"line {line}: accepted={accepted} != completed={completed}"
                    f"+cancelled={cancelled}+outstanding={outstanding}"
                )
        total_accepted = sum(self.accepted_by_line.values())
        total_completed = sum(self.completed_by_line.values())
        total_cancelled = sum(self.cancelled_by_line.values())
        if total_accepted != total_completed + total_cancelled + self.occupancy:
            issues.append(
                f"total accepted={total_accepted} != completed={total_completed}"
                f"+cancelled={total_cancelled}+outstanding={self.occupancy}"
            )
        if self.occupancy > self.max_legal_occupancy:
            issues.append(
                f"occupancy {self.occupancy} exceeds legal maximum {self.max_legal_occupancy}"
            )
        if self.occupancy > self.slots:
            issues.append(f"occupancy {self.occupancy} exceeds physical slots {self.slots}")
        return issues

    def summary(self) -> dict[str, int]:
        return {
            "offered": sum(self.offered_by_line.values()),
            "accepted": sum(self.accepted_by_line.values()),
            "completed": sum(self.completed_by_line.values()),
            "cancelled": sum(self.cancelled_by_line.values()),
            "rejected": sum(self.rejected_by_line.values()),
            "outstanding": self.occupancy,
            "edge_index": self.edge_index,
            "enq_ptr": self.enq_ptr,
            "deq_ptr": self.deq_ptr,
        }
