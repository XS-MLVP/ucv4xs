"""Independent writeback checker and per-UID obligation ledger for NewLoadUnit.

The ledger separates offered, accepted, completed and cancelled obligations.
The writeback checker compares only fields whose oracle is independent of the
DUT implementation (currently input-history identity fields); payload/data
expectations are supplied later by the independent reference model.  It never
reads actual outputs to build expected values.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping

from toffee import Scoreboard, ScoreboardMismatch

from transactions import ExpectedWriteback, LdinRequest, WritebackEvent


IDENTITY_ORACLE = (
    "input-history identity fields (inferred; independent of DUT output)"
)


class CheckerError(AssertionError):
    """Base error for environment/checker obligations."""


class UnexpectedResponseError(CheckerError):
    """A writeback/cancel response has no matching accepted transaction."""


class DuplicateResponseError(CheckerError):
    """A transaction produced a second completion response."""


class IncompleteTransactionError(CheckerError):
    """Accepted transaction remained outstanding at finish."""


class ZeroAcceptanceError(CheckerError):
    """An offered transaction was never accepted."""


class UnknownTransactionError(CheckerError):
    """Checker operation referenced an unknown or invalid UID."""


@dataclass
class LedgerEntry:
    uid: int
    request: LdinRequest
    offered_tick: int | None = None
    accepted_tick: int | None = None
    completed_tick: int | None = None
    cancelled_tick: int | None = None
    response_count: int = 0

    @property
    def accepted(self) -> bool:
        return self.accepted_tick is not None

    @property
    def completed(self) -> bool:
        return self.completed_tick is not None

    @property
    def cancelled(self) -> bool:
        return self.cancelled_tick is not None

    @property
    def outstanding(self) -> bool:
        return self.accepted and not self.completed and not self.cancelled


class TransactionLedger:
    """Per-UID conservation ledger for offered/accepted/completed obligations."""

    def __init__(self) -> None:
        self._entries: dict[int, LedgerEntry] = {}
        self._order: list[int] = []

    def record_offered(self, request: LdinRequest) -> LedgerEntry:
        if request.uid in self._entries:
            raise UnknownTransactionError(f"duplicate offered uid: {request.uid}")
        entry = LedgerEntry(uid=request.uid, request=request)
        self._entries[request.uid] = entry
        self._order.append(request.uid)
        return entry

    def record_accepted(self, uid: int, tick: int) -> LedgerEntry:
        entry = self._entry(uid)
        if entry.accepted:
            raise UnknownTransactionError(f"uid {uid} accepted more than once")
        entry.accepted_tick = int(tick)
        return entry

    def record_completed(self, uid: int, tick: int) -> LedgerEntry:
        entry = self._entry(uid)
        if not entry.accepted:
            raise UnknownTransactionError(f"uid {uid} completed before acceptance")
        if entry.completed:
            entry.response_count += 1
            raise DuplicateResponseError(
                f"uid {uid} completed more than once at ticks "
                f"{entry.completed_tick} and {tick}"
            )
        if entry.cancelled:
            raise UnknownTransactionError(
                f"uid {uid} completed after cancellation at tick {entry.cancelled_tick}"
            )
        entry.completed_tick = int(tick)
        entry.response_count += 1
        return entry

    def mark_cancelled(self, uid: int, tick: int) -> LedgerEntry:
        entry = self._entry(uid)
        if not entry.accepted:
            raise UnknownTransactionError(f"uid {uid} cancelled before acceptance")
        if entry.completed:
            raise UnknownTransactionError(f"uid {uid} cancelled after completion")
        if entry.cancelled:
            raise UnknownTransactionError(f"uid {uid} cancelled more than once")
        entry.cancelled_tick = int(tick)
        return entry

    def _entry(self, uid: int) -> LedgerEntry:
        try:
            return self._entries[uid]
        except KeyError as error:
            raise UnknownTransactionError(f"unknown uid: {uid}") from error

    def entry(self, uid: int) -> LedgerEntry:
        return self._entry(uid)

    @property
    def entries(self) -> Mapping[int, LedgerEntry]:
        return {uid: self._entries[uid] for uid in self._order}

    def accepted_entries(self) -> list[LedgerEntry]:
        return [self._entries[uid] for uid in self._order if self._entries[uid].accepted]

    def outstanding_entries(self) -> list[LedgerEntry]:
        return [entry for entry in self.accepted_entries() if entry.outstanding]

    def unaccepted_entries(self) -> list[LedgerEntry]:
        return [self._entries[uid] for uid in self._order if not self._entries[uid].accepted]

    def offered_uids(self) -> list[int]:
        return list(self._order)

    def accepted_uids(self) -> list[int]:
        return [uid for uid in self._order if self._entries[uid].accepted]

    def completed_uids(self) -> list[int]:
        return [uid for uid in self._order if self._entries[uid].completed]

    def cancelled_uids(self) -> list[int]:
        return [uid for uid in self._order if self._entries[uid].cancelled]

    def outstanding_uids(self) -> list[int]:
        return [entry.uid for entry in self.outstanding_entries()]

    def find_by_identity(
        self, identity: tuple[int, int, int]
    ) -> list[LedgerEntry]:
        flag, value, is_former = identity
        return [
            entry
            for entry in self.accepted_entries()
            if (
                entry.request.robIdx_flag,
                entry.request.robIdx_value,
                entry.request.robIdx_isFormer,
            )
            == (flag, value, is_former)
            and not entry.completed
            and not entry.cancelled
        ]

    def assert_conservation(self) -> dict[str, int]:
        unaccepted = self.unaccepted_entries()
        if unaccepted:
            raise ZeroAcceptanceError(
                "offered transactions were never accepted: "
                + ", ".join(f"uid={entry.uid}" for entry in unaccepted)
            )
        outstanding = self.outstanding_entries()
        if outstanding:
            details = ", ".join(
                f"uid={entry.uid} accepted_tick={entry.accepted_tick}"
                for entry in outstanding
            )
            raise IncompleteTransactionError(
                f"{len(outstanding)} accepted transaction(s) not completed: {details}"
            )
        return self.summary()

    def summary(self) -> dict[str, int]:
        return {
            "offered": len(self._entries),
            "accepted": sum(1 for e in self._entries.values() if e.accepted),
            "completed": sum(1 for e in self._entries.values() if e.completed),
            "cancelled": sum(1 for e in self._entries.values() if e.cancelled),
            "outstanding": sum(1 for e in self._entries.values() if e.outstanding),
        }


def _channel_active(event: WritebackEvent, field_name: str) -> bool:
    if field_name.startswith("io_ldout_toRob_"):
        return bool(event.ldout_toRob_valid)
    if field_name.startswith("io_ldout_toIntRf_"):
        return bool(event.intRf_valid)
    if field_name.startswith("io_ldout_toFpRf_"):
        return bool(event.fpRf_valid)
    if field_name.startswith("io_vldout_toRob_"):
        return bool(event.vldout_toRob_valid)
    if field_name.startswith("io_vldout_"):
        return bool(
            event.vldout_toRob_valid
            or event.vldout_toVecRf_valid
            or event.vldout_toV0Rf_valid
        )
    if field_name.startswith("io_lqWrite_"):
        return bool(event.lqWrite_valid)
    if field_name.startswith("io_exceptionInfo_"):
        return bool(event.exceptionInfo_valid)
    return True


class WritebackChecker:
    """Direct Toffee Scoreboard comparison and UID obligation tracking."""

    def __init__(
        self,
        ledger: TransactionLedger,
        *,
        name: str = "newloadunit.writeback",
        max_differences: int = 20,
    ) -> None:
        self.ledger = ledger
        self.name = name
        self.scoreboard = Scoreboard(name, max_differences=max_differences)
        self._expected: dict[int, ExpectedWriteback] = {}
        self.checked_events: list[tuple[int, int]] = []
        self.unexpected_events: list[WritebackEvent] = []

    def expected_from_request(
        self, request: LdinRequest, *, extra_fields: Mapping[str, int] | None = None
    ) -> dict[str, int]:
        """Build independent identity expectations from the input history."""
        ridx = {
            "robIdx_flag": request.robIdx_flag,
            "robIdx_value": request.robIdx_value,
            "robIdx_isFormer": request.robIdx_isFormer,
        }
        expected: dict[str, int] = {}
        for prefix in (
            "io_ldout_toRob_bits_",
            "io_vldout_toRob_bits_",
            "io_lqWrite_bits_uop_",
            "io_exceptionInfo_bits_",
        ):
            for key, value in ridx.items():
                expected[f"{prefix}{key}"] = value
        expected.update(
            {
                "io_lqWrite_bits_uop_lqIdx_flag": request.lqIdx_flag,
                "io_lqWrite_bits_uop_lqIdx_value": request.lqIdx_value,
                "io_lqWrite_bits_uop_pdest": request.pdest,
                "io_ldout_toIntRf_bits_pdest": request.pdest,
                "io_ldout_toFpRf_bits_pdest": request.pdest,
                "io_vldout_pdest": request.pdest,
            }
        )
        if extra_fields:
            expected.update({str(k): int(v) for k, v in extra_fields.items()})
        return expected

    def register_request(
        self,
        request: LdinRequest,
        *,
        expected_fields: Mapping[str, int] | None = None,
        oracle: str = IDENTITY_ORACLE,
    ) -> ExpectedWriteback:
        if request.uid in self._expected:
            raise UnknownTransactionError(
                f"expected response already registered for uid {request.uid}"
            )
        fields = self.expected_from_request(request, extra_fields=expected_fields)
        record = ExpectedWriteback(uid=request.uid, fields=fields, oracle=oracle)
        self._expected[request.uid] = record
        return record

    def expected_for(self, uid: int) -> ExpectedWriteback:
        try:
            return self._expected[uid]
        except KeyError as error:
            raise UnknownTransactionError(
                f"no expected response registered for uid {uid}"
            ) from error

    def check_expected_fields(
        self,
        expected: Mapping[str, int],
        actual: Mapping[str, int],
    ) -> None:
        """Compare one explicit expected/actual field pair through Scoreboard."""
        actual_projection = {name: int(actual[name]) for name in expected}
        self.scoreboard.check(
            expected={name: int(value) for name, value in expected.items()},
            actual=actual_projection,
        )

    def on_event(self, event: WritebackEvent) -> int | None:
        """Process one snapshot event; return matched UID or None for idle."""
        if not event.has_any_event:
            return None
        if not event.has_completion:
            # cancel/wakeup-only edges do not complete a UID; the specific
            # cancellation obligation is handled by its scenario checker.
            return None
        identity = event.identity
        if identity is None:
            self.unexpected_events.append(event)
            raise UnexpectedResponseError(
                f"writeback valid at tick {event.tick} has no exported robIdx identity"
            )
        matches = self.ledger.find_by_identity(identity)
        if not matches:
            # Distinguish duplicate completion from an unrelated response.
            duplicate = [
                entry
                for entry in self.ledger.accepted_entries()
                if (
                    entry.request.robIdx_flag,
                    entry.request.robIdx_value,
                    entry.request.robIdx_isFormer,
                )
                == identity
                and entry.completed
            ]
            if duplicate:
                raise DuplicateResponseError(
                    f"duplicate writeback for uid {duplicate[0].uid} at tick {event.tick}"
                )
            self.unexpected_events.append(event)
            raise UnexpectedResponseError(
                f"unexpected writeback at tick {event.tick} for robIdx={identity}"
            )
        entry = matches[0]
        expected = self.expected_for(entry.uid)
        active_expected = {
            name: value
            for name, value in expected.fields.items()
            if _channel_active(event, name)
        }
        if active_expected:
            actual_projection = {
                name: int(event.fields[name]) for name in active_expected
            }
            self.scoreboard.check(
                expected=dict(active_expected),
                actual=actual_projection,
            )
        self.ledger.record_completed(entry.uid, event.tick)
        self.checked_events.append((entry.uid, event.tick))
        return entry.uid

    def validate_conservation(self) -> dict[str, int]:
        return self.ledger.assert_conservation()

    @property
    def checked_count(self) -> int:
        return self.scoreboard.status.checked

    @property
    def passed_count(self) -> int:
        return self.scoreboard.status.passed


__all__ = [
    "CheckerError",
    "DuplicateResponseError",
    "IDENTITY_ORACLE",
    "IncompleteTransactionError",
    "LedgerEntry",
    "TransactionLedger",
    "UnexpectedResponseError",
    "UnknownTransactionError",
    "WritebackChecker",
    "ZeroAcceptanceError",
]
