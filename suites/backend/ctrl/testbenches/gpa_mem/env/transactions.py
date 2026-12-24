#coding=utf8
"""Transaction types and the per-identity ledger for the GPAMem environment.

The environment has no ready/valid handshake and no completion channel.  A
transaction therefore exists at three distinct times:

* offered  -- the test asked the environment to drive it;
* accepted -- the input pins were captured at one sampled rising edge T;
* completed or cancelled -- the contract's T+1 consequence was observed.

The ledger is deliberately independent of the RTL: it records what the
environment *offered* and what the *monitor saw*, and it never invents a
completion.  A read whose stored entry is undefined after reset stays OPEN
instead of being reported as a pass.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional

MASK56 = (1 << 56) - 1
MAX_ADDR = 63
MAX_OFFSET = 31

WRITE = "write"
READ = "read"

STATUS_OFFERED = "offered"
STATUS_ACCEPTED = "accepted"
STATUS_COMMITTED = "committed"
STATUS_CANCELLED = "cancelled"
STATUS_COMPLETED = "completed"
STATUS_OPEN = "open"
STATUS_FAILED = "failed"


class EnvironmentProtocolError(RuntimeError):
    """The real DUT did not follow the environment's declared drive protocol."""


class EnvironmentTimeoutError(EnvironmentProtocolError):
    """A bounded observation window expired before an obligation completed."""


class IncompleteTransactionError(EnvironmentProtocolError):
    """finish() found an accepted transaction with an unresolved obligation."""


def _check_int(name: str, value: object, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    if value < low or value > high:
        raise ValueError(f"{name}={value} outside [{low}, {high}]")
    return value


@dataclass(frozen=True)
class WriteRequest:
    """One write offered to the GPAMem write port."""

    uid: str
    addr: int
    data: int
    flag: int

    def __post_init__(self) -> None:
        if not isinstance(self.uid, str) or not self.uid:
            raise ValueError("write uid must be a non-empty string")
        _check_int("write addr", self.addr, 0, MAX_ADDR)
        _check_int("write data", self.data, 0, MASK56)
        _check_int("write flag", self.flag, 0, 1)


@dataclass(frozen=True)
class ReadRequest:
    """One read offered to the GPAMem exception-read port."""

    uid: str
    ptr: int
    offset: int
    is_rvc: int

    def __post_init__(self) -> None:
        if not isinstance(self.uid, str) or not self.uid:
            raise ValueError("read uid must be a non-empty string")
        _check_int("read ptr", self.ptr, 0, MAX_ADDR)
        _check_int("read offset", self.offset, 0, MAX_OFFSET)
        _check_int("read is_rvc", self.is_rvc, 0, 1)


@dataclass(frozen=True)
class ReadObservation:
    """The two real read-response fields captured at one rising edge."""

    gpaddr: int
    flag: int


@dataclass
class TransactionRecord:
    """One offered transaction and every obligation observed for it."""

    uid: str
    kind: str
    request: object
    offered_cycle: int
    status: str = STATUS_OFFERED
    accepted_cycle: Optional[int] = None
    completed_cycle: Optional[int] = None
    cancelled_cycle: Optional[int] = None
    expected: Optional[ReadObservation] = None
    observed: Optional[ReadObservation] = None
    note: str = ""

    def __post_init__(self) -> None:
        if self.kind not in (WRITE, READ):
            raise ValueError(f"unknown transaction kind {self.kind!r}")

    @property
    def is_resolved(self) -> bool:
        return self.status in (
            STATUS_COMMITTED,
            STATUS_CANCELLED,
            STATUS_COMPLETED,
            STATUS_OPEN,
            STATUS_FAILED,
        )

    @property
    def is_failure(self) -> bool:
        return self.status == STATUS_FAILED

    @property
    def observed_gpaddr(self) -> Optional[int]:
        return None if self.observed is None else self.observed.gpaddr

    @property
    def observed_flag(self) -> Optional[int]:
        return None if self.observed is None else self.observed.flag

    def describe(self) -> str:
        return (
            f"{self.kind}:{self.uid} status={self.status} "
            f"offered={self.offered_cycle} accepted={self.accepted_cycle} "
            f"completed={self.completed_cycle} cancelled={self.cancelled_cycle}"
            + (f" note={self.note}" if self.note else "")
        )


class TransactionLedger:
    """Per-identity offered/accepted/completed/cancelled obligations.

    The ledger owns no simulation state.  It only records cycle indices that
    the single monitor consumer observed, so an identity can never be silently
    completed by a test-side shortcut.
    """

    def __init__(self) -> None:
        self._records: Dict[str, TransactionRecord] = {}
        self._order: List[TransactionRecord] = []
        self._write_offers: Deque[TransactionRecord] = deque()
        self._read_offers: Deque[TransactionRecord] = deque()
        self._cycle = 0

    # -- offer -------------------------------------------------------------
    def offer_write(
        self, request: WriteRequest, offered_cycle: int
    ) -> TransactionRecord:
        record = TransactionRecord(
            uid=request.uid,
            kind=WRITE,
            request=request,
            offered_cycle=offered_cycle,
        )
        self._add(record)
        self._write_offers.append(record)
        return record

    def offer_read(
        self, request: ReadRequest, offered_cycle: int
    ) -> TransactionRecord:
        record = TransactionRecord(
            uid=request.uid,
            kind=READ,
            request=request,
            offered_cycle=offered_cycle,
        )
        self._add(record)
        self._read_offers.append(record)
        return record

    def _add(self, record: TransactionRecord) -> None:
        if record.uid in self._records:
            raise ValueError(f"duplicate transaction uid {record.uid!r}")
        self._records[record.uid] = record
        self._order.append(record)

    # -- acceptance --------------------------------------------------------
    def pop_offer(self, kind: str) -> Optional[TransactionRecord]:
        queue = self._write_offers if kind == WRITE else self._read_offers
        while queue:
            record = queue.popleft()
            if record.status == STATUS_OFFERED:
                return record
        return None

    def mark_accepted(self, record: TransactionRecord, cycle: int) -> None:
        if record.status != STATUS_OFFERED:
            raise EnvironmentProtocolError(
                f"{record.uid}: cannot accept a record in {record.status!r}"
            )
        record.accepted_cycle = int(cycle)
        record.status = STATUS_ACCEPTED

    def commit(self, record: TransactionRecord, cycle: int) -> None:
        record.status = STATUS_COMMITTED
        record.completed_cycle = int(cycle)

    def cancel(self, record: TransactionRecord, cycle: int, note: str = "") -> None:
        record.status = STATUS_CANCELLED
        record.cancelled_cycle = int(cycle)
        if note:
            record.note = note

    def complete_read(
        self,
        record: TransactionRecord,
        expected: ReadObservation,
        observed: ReadObservation,
        cycle: int,
        passed: bool,
    ) -> None:
        record.expected = expected
        record.observed = observed
        record.completed_cycle = int(cycle)
        record.status = STATUS_COMPLETED if passed else STATUS_FAILED
        if not passed:
            record.note = "read response differs from independent model"

    def observe_without_expected(
        self,
        record: TransactionRecord,
        observed: ReadObservation,
        cycle: int,
        note: str,
    ) -> None:
        record.observed = observed
        record.completed_cycle = int(cycle)
        record.status = STATUS_OPEN
        record.note = note

    # -- queries -----------------------------------------------------------
    @property
    def records(self) -> List[TransactionRecord]:
        return list(self._order)

    def get(self, uid: str) -> TransactionRecord:
        return self._records[uid]

    def has_pending_offers(self) -> bool:
        return any(record.status == STATUS_OFFERED for record in self._order)

    def pending_offers(self) -> List[TransactionRecord]:
        return [record for record in self._order if record.status == STATUS_OFFERED]

    def accepted_unresolved(self, kind: Optional[str] = None) -> List[TransactionRecord]:
        return [
            record
            for record in self._order
            if record.status == STATUS_ACCEPTED
            and (kind is None or record.kind == kind)
        ]

    def open_records(self) -> List[TransactionRecord]:
        return [record for record in self._order if record.status == STATUS_OPEN]

    def failure_records(self) -> List[TransactionRecord]:
        return [record for record in self._order if record.status == STATUS_FAILED]

    def counts(self) -> Dict[str, int]:
        counts = {
            "offered": 0,
            "accepted": 0,
            "completed": 0,
            "committed": 0,
            "cancelled": 0,
            "open": 0,
            "failed": 0,
            "outstanding": 0,
        }
        for record in self._order:
            if record.status in counts:
                counts[record.status] += 1
            if record.status in (STATUS_OFFERED, STATUS_ACCEPTED):
                counts["outstanding"] += 1
        return counts

    def require_no_outstanding(self) -> None:
        outstanding = [
            record
            for record in self._order
            if record.status in (STATUS_OFFERED, STATUS_ACCEPTED)
        ]
        if outstanding:
            detail = "; ".join(record.describe() for record in outstanding)
            raise IncompleteTransactionError(
                "environment finished with unresolved transactions: " + detail
            )

    def summary(self) -> Dict[str, object]:
        counts = self.counts()
        return {
            "counts": counts,
            "failures": [record.describe() for record in self.failure_records()],
            "open": [record.describe() for record in self.open_records()],
            "records": [record.describe() for record in self._order],
        }


__all__ = [
    "MASK56",
    "MAX_ADDR",
    "MAX_OFFSET",
    "WRITE",
    "READ",
    "STATUS_OFFERED",
    "STATUS_ACCEPTED",
    "STATUS_COMMITTED",
    "STATUS_CANCELLED",
    "STATUS_COMPLETED",
    "STATUS_OPEN",
    "STATUS_FAILED",
    "EnvironmentProtocolError",
    "EnvironmentTimeoutError",
    "IncompleteTransactionError",
    "WriteRequest",
    "ReadRequest",
    "ReadObservation",
    "TransactionRecord",
    "TransactionLedger",
]
