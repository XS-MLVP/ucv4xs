"""Cycle checker for BitMapFreeList.

The checker owns one Toffee ``Scoreboard`` for direct field comparison and
never reads live DUT signals.  Expected snapshots are supplied by an
independent model or by explicit fixed contract values from the verification
specification; actual snapshots are the immutable monitor observations.

Comparison rules (design/verification spec):
- ``io_canAllocate_0..2`` must form a contiguous prefix and match expected.
- ``io_allocateSlot_r`` is compared only when ``io_canAllocate_r=1``; when
  ``canAllocate_r=0`` the slot value is don't-care and is masked out of the
  comparison key.
- The request ``allocateCount`` must not exceed the expected contiguous valid
  prefix length (legal input domain).
- The checker records accepted/checked counts; ``finish()`` rejects an
  unbalanced run instead of inventing completions or clearing obligations.
"""

from __future__ import annotations

from typing import Any

from toffee import Scoreboard

from transactions import CandidateSnapshot, CycleObservation


class CheckerError(AssertionError):
    """Raised when a snapshot violates the legal domain or comparison contract."""


class BitMapFreeListChecker:
    """Direct comparison and legal-domain obligations for cycle snapshots."""

    def __init__(self, name: str = "bitmapfreelist") -> None:
        self.scoreboard = Scoreboard(name)
        self.cycles_checked = 0
        self.requests_accepted = 0
        self.snapshots_compared = 0
        self.last_tick: int | None = None
        self.last_phase: str | None = None

    @staticmethod
    def _validate_snapshot(snapshot: CandidateSnapshot, role: str) -> None:
        if not isinstance(snapshot, CandidateSnapshot):
            raise TypeError(f"{role} must be a CandidateSnapshot")
        if not snapshot.is_contiguous_prefix:
            raise CheckerError(
                f"{role} io_canAllocate must be a contiguous prefix, "
                f"got {snapshot.can_allocate}"
            )

    def check_outputs(
        self,
        expected: CandidateSnapshot,
        actual: CandidateSnapshot,
    ) -> None:
        """Compare one expected/actual output pair using the Scoreboard."""

        self._validate_snapshot(expected, "expected")
        self._validate_snapshot(actual, "actual")
        self.scoreboard.check(
            expected=expected.comparison_key(),
            actual=actual.comparison_key(),
        )
        self.snapshots_compared += 1

    def note_accepted(self, observation: CycleObservation) -> None:
        """Record one accepted rising-edge observation before comparison."""

        if not isinstance(observation, CycleObservation):
            raise TypeError("observation must be a CycleObservation")
        self.requests_accepted += 1
        self.last_tick = observation.tick
        self.last_phase = observation.phase

    def check_cycle(
        self,
        expected: CandidateSnapshot,
        observation: CycleObservation,
    ) -> None:
        """Check one full same-edge observation against expected outputs."""

        if not isinstance(observation, CycleObservation):
            raise TypeError("observation must be a CycleObservation")
        self._validate_snapshot(expected, "expected")
        self._validate_snapshot(observation.outputs, "actual")
        allocate_count = observation.request.allocate_count
        if allocate_count > expected.valid_prefix_len:
            raise CheckerError(
                f"illegal allocate_count={allocate_count} at tick={observation.tick}: "
                f"exceeds expected contiguous valid prefix length "
                f"{expected.valid_prefix_len} (can_allocate={expected.can_allocate})"
            )
        self.check_outputs(expected, observation.outputs)
        self.cycles_checked += 1

    def finish(self) -> dict[str, Any]:
        """Return settled obligations; reject unchecked cycles or failed checks."""

        failed = int(getattr(self.scoreboard.status, "failed", 0))
        if failed:
            raise CheckerError(
                f"scoreboard recorded {failed} failed comparison(s); first failure: "
                f"{getattr(self.scoreboard.status, 'first_failure', None)}"
            )
        if self.cycles_checked != self.requests_accepted:
            raise CheckerError(
                f"unchecked accepted cycles: accepted={self.requests_accepted} "
                f"checked={self.cycles_checked}"
            )
        if self.snapshots_compared == 0:
            raise CheckerError(
                "no snapshot was compared; a passing exit without comparison is invalid"
            )
        return self.status()

    def status(self) -> dict[str, Any]:
        return {
            "name": self.scoreboard.name,
            "cycles_checked": self.cycles_checked,
            "requests_accepted": self.requests_accepted,
            "snapshots_compared": self.snapshots_compared,
            "last_tick": self.last_tick,
            "last_phase": self.last_phase,
            "scoreboard_status": str(self.scoreboard.status),
        }
