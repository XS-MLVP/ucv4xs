"""Independent comparison and completion-obligation checker for DCacheWrapper.

The checker never reads DUT internals to form expected values.  It provides:
- a Toffee Scoreboard for direct expected/actual comparisons with structured
  mismatch diagnostics;
- per-channel identity ledgers tracking offered, accepted, completed,
  cancelled and outstanding obligations so finish() can reject unpaid work
  instead of silently clearing it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Hashable, Mapping

from toffee import CheckContext, Scoreboard


@dataclass
class LedgerEntry:
    uid: Hashable
    offered: bool = False
    accepted: bool = False
    completed: bool = False
    cancelled: bool = False


class IdentityLedger:
    """Track per-identity lifecycle without merging or double counting."""

    def __init__(self, channel: str) -> None:
        self.channel = channel
        self._entries: dict[Hashable, LedgerEntry] = {}

    def _entry(self, uid: Hashable) -> LedgerEntry:
        entry = self._entries.get(uid)
        if entry is None:
            entry = LedgerEntry(uid)
            self._entries[uid] = entry
        return entry

    def offer(self, uid: Hashable) -> None:
        entry = self._entry(uid)
        if entry.offered:
            raise AssertionError(
                f"{self.channel}: identity {uid!r} offered more than once"
            )
        entry.offered = True

    def accept(self, uid: Hashable) -> None:
        entry = self._entries.get(uid)
        if entry is None or not entry.offered:
            raise AssertionError(
                f"{self.channel}: identity {uid!r} accepted before being offered"
            )
        if entry.cancelled:
            raise AssertionError(
                f"{self.channel}: identity {uid!r} accepted after cancellation"
            )
        if entry.accepted:
            raise AssertionError(
                f"{self.channel}: identity {uid!r} accepted more than once"
            )
        entry.accepted = True

    def complete(self, uid: Hashable) -> None:
        entry = self._entries.get(uid)
        if entry is None or not entry.accepted:
            raise AssertionError(
                f"{self.channel}: identity {uid!r} completed without acceptance"
            )
        if entry.completed:
            raise AssertionError(
                f"{self.channel}: identity {uid!r} completed more than once"
            )
        entry.completed = True

    def cancel(self, uid: Hashable) -> None:
        entry = self._entries.get(uid)
        if entry is None or not (entry.offered or entry.accepted):
            raise AssertionError(
                f"{self.channel}: identity {uid!r} cancelled without being offered"
            )
        if entry.completed:
            raise AssertionError(
                f"{self.channel}: identity {uid!r} cancelled after completion"
            )
        if entry.cancelled:
            raise AssertionError(
                f"{self.channel}: identity {uid!r} cancelled more than once"
            )
        entry.cancelled = True

    def counts(self) -> dict[str, int]:
        return {
            "offered": sum(1 for e in self._entries.values() if e.offered),
            "accepted": sum(1 for e in self._entries.values() if e.accepted),
            "completed": sum(1 for e in self._entries.values() if e.completed),
            "cancelled": sum(1 for e in self._entries.values() if e.cancelled),
            "outstanding": len(self.outstanding()),
        }

    def outstanding(self) -> tuple[Hashable, ...]:
        return tuple(
            uid
            for uid, entry in self._entries.items()
            if entry.offered and not (entry.completed or entry.cancelled)
        )

    def assert_settled(self) -> None:
        outstanding = self.outstanding()
        if outstanding:
            raise AssertionError(
                f"{self.channel}: {len(outstanding)} outstanding identities: "
                f"{outstanding[:8]}"
            )


class DCacheWrapperChecker:
    """Comparison facade with Toffee Scoreboard and per-channel ledgers."""

    def __init__(self, name: str = "dcachewrapper") -> None:
        self.name = name
        self.scoreboard = Scoreboard(name)
        self.ledgers: dict[str, IdentityLedger] = {}

    def ledger(self, channel: str) -> IdentityLedger:
        ledger = self.ledgers.get(channel)
        if ledger is None:
            ledger = IdentityLedger(channel)
            self.ledgers[channel] = ledger
        return ledger

    def check(
        self,
        *,
        expected: Any,
        actual: Any,
        context: CheckContext | None = None,
    ) -> None:
        self.scoreboard.check(expected=expected, actual=actual, context=context)

    @property
    def status(self):
        return self.scoreboard.status

    def assert_settled(self, channel: str | None = None) -> None:
        if channel is not None:
            self.ledger(channel).assert_settled()
            return
        for ledger in self.ledgers.values():
            ledger.assert_settled()
