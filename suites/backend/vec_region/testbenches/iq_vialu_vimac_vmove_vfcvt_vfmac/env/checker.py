"""Checker and obligation ledger for the IssueQueue transaction environment.

The checker uses Toffee's direct ``Scoreboard`` for structural expected/actual
comparison and keeps a separate per-UID obligation ledger.  The ledger never
invents a completion: a replay keeps the item outstanding, a success retires
it, a cancel removes it only when the scenario explicitly records the
contract-defined cancellation.
"""

from dataclasses import dataclass
from typing import Any, Dict, Hashable, Mapping, Optional

from toffee import Scoreboard

from .monitor import CycleSnapshot, IssueQueueMonitor


class ObligationError(AssertionError):
    """An identity transition contradicts the recorded obligation history."""


@dataclass
class Obligation:
    """Per-identity bookkeeping for one offered issue-queue operation."""

    offered: int = 0
    accepted: int = 0
    issued: int = 0
    failures: int = 0
    completed: int = 0
    cancelled: int = 0

    @property
    def outstanding(self) -> bool:
        return (
            self.accepted > 0
            and self.completed == 0
            and self.cancelled == 0
        )


class ObligationLedger:
    """Track offered, accepted, issued, failed, completed and cancelled items."""

    def __init__(self) -> None:
        self._items: Dict[Hashable, Obligation] = {}

    def _get(self, uid: Hashable) -> Obligation:
        return self._items.setdefault(uid, Obligation())

    def offer(self, uid: Hashable) -> None:
        item = self._get(uid)
        if item.offered:
            raise ObligationError(f"identity {uid!r} offered more than once")
        item.offered += 1

    def accept(self, uid: Hashable) -> None:
        item = self._get(uid)
        if not item.offered:
            raise ObligationError(f"identity {uid!r} accepted before being offered")
        if item.accepted:
            raise ObligationError(f"identity {uid!r} accepted more than once")
        item.accepted += 1

    def issue(self, uid: Hashable) -> None:
        item = self._get(uid)
        if not item.accepted:
            raise ObligationError(f"identity {uid!r} issued before acceptance")
        if item.completed or item.cancelled:
            raise ObligationError(f"identity {uid!r} issued after completion")
        item.issued += 1

    def fail(self, uid: Hashable) -> None:
        item = self._get(uid)
        if item.issued <= item.failures:
            raise ObligationError(f"identity {uid!r} has no issued attempt to fail")
        if item.completed or item.cancelled:
            raise ObligationError(f"identity {uid!r} failed after completion")
        item.failures += 1

    def success(self, uid: Hashable) -> None:
        item = self._get(uid)
        if item.issued <= item.completed + item.cancelled:
            raise ObligationError(f"identity {uid!r} completed without an issued attempt")
        if item.completed or item.cancelled:
            raise ObligationError(f"identity {uid!r} completed more than once")
        item.completed += 1

    def cancel(self, uid: Hashable) -> None:
        item = self._get(uid)
        if not item.accepted:
            raise ObligationError(f"identity {uid!r} cancelled before acceptance")
        if item.completed or item.cancelled:
            raise ObligationError(f"identity {uid!r} cancelled after completion")
        item.cancelled += 1

    @property
    def outstanding(self) -> Dict[Hashable, Obligation]:
        return {
            uid: item
            for uid, item in self._items.items()
            if item.outstanding
        }

    def finish(self) -> None:
        outstanding = self.outstanding
        if outstanding:
            raise ObligationError(
                "unsettled accepted identities: "
                + ", ".join(repr(uid) for uid in sorted(outstanding, key=repr))
            )


class IssueQueueChecker:
    """Direct comparison and identity-obligation checker for one environment."""

    def __init__(self, monitor: IssueQueueMonitor) -> None:
        self.monitor = monitor
        self.scoreboard = Scoreboard("issue_queue")
        self.ledger = ObligationLedger()

    def check(
        self,
        expected: Any,
        actual: Any,
        *,
        label: Optional[str] = None,
    ) -> None:
        """Compare one expected/actual pair through the shared scoreboard."""

        try:
            self.scoreboard.check(expected=expected, actual=actual)
        except AssertionError as error:
            if label:
                raise AssertionError(f"{label}: {error}") from error
            raise

    def check_snapshot(
        self,
        expected: Mapping[str, Any],
        snapshot: CycleSnapshot,
        *,
        label: Optional[str] = None,
    ) -> None:
        """Compare an expected full-port mapping with one frozen snapshot."""

        self.check(expected, snapshot.values, label=label or f"cycle {snapshot.index}")

    def snapshots_with_issue(self) -> list[CycleSnapshot]:
        return [
            snapshot
            for snapshot in self.monitor.snapshots
            if int(snapshot.group("deq_0")["valid"]) != 0
        ]

    def first_issue(self) -> CycleSnapshot:
        issues = self.snapshots_with_issue()
        if not issues:
            raise AssertionError("no deq_0.valid snapshot has been captured")
        return issues[0]


__all__ = [
    "IssueQueueChecker",
    "Obligation",
    "ObligationError",
    "ObligationLedger",
]
