"""Per-identity completion ledger for LoadQueue environment self-checks.

Records offered, accepted, completed and cancelled obligations separately so a
bounded finish can distinguish an absent response, a duplicate response and an
unexpected completion without relying on output values.
"""

from __future__ import annotations

from dataclasses import dataclass


class CompletionError(RuntimeError):
    """Raised when transaction obligations are not conserved at finish."""


@dataclass
class LedgerSummary:
    offered: int
    accepted: int
    completed: int
    cancelled: int
    outstanding: tuple


class TransactionLedger:
    """Track per-identity lifecycle states and reject illegal transitions."""

    def __init__(self) -> None:
        self._states: dict[object, str] = {}
        self._offered = 0
        self._accepted = 0
        self._completed = 0
        self._cancelled = 0

    def offer(self, uid) -> None:
        if uid in self._states:
            raise CompletionError(f"uid {uid!r} was already offered")
        self._states[uid] = "offered"
        self._offered += 1

    def accept(self, uid) -> None:
        state = self._states.get(uid)
        if state != "offered":
            raise CompletionError(
                f"uid {uid!r} cannot be accepted from state {state!r}"
            )
        self._states[uid] = "accepted"
        self._accepted += 1

    def complete(self, uid) -> None:
        state = self._states.get(uid)
        if state != "accepted":
            raise CompletionError(
                f"uid {uid!r} cannot complete from state {state!r}"
            )
        self._states[uid] = "completed"
        self._completed += 1

    def cancel(self, uid) -> None:
        state = self._states.get(uid)
        if state not in ("offered", "accepted"):
            raise CompletionError(
                f"uid {uid!r} cannot be cancelled from state {state!r}"
            )
        self._states[uid] = "cancelled"
        self._cancelled += 1

    def outstanding(self) -> tuple:
        return tuple(
            uid
            for uid, state in self._states.items()
            if state in ("offered", "accepted")
        )

    def summary(self) -> LedgerSummary:
        return LedgerSummary(
            offered=self._offered,
            accepted=self._accepted,
            completed=self._completed,
            cancelled=self._cancelled,
            outstanding=self.outstanding(),
        )

    def assert_settled(self) -> LedgerSummary:
        summary = self.summary()
        if summary.outstanding:
            raise CompletionError(
                f"outstanding transactions at finish: {summary.outstanding}"
            )
        return summary
