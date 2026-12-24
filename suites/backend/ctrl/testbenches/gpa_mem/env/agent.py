#coding=utf8
"""Stable transaction API layered over the one real GPAMem environment.

This module is a thin facade, not a second environment.  It reuses the single
GPAMemEnv instance, its one toffee.Execution, its two request drivers, its
all-pin monitor, its independent reference model and its checker.  No test
creates a driver, a monitor or an Execution of its own.

The facade keeps the four contract layers explicit rather than collapsing them
into one ambiguous "transaction done" call:

* issue_write / issue_read
    The request is offered to the environment but has not yet been captured by
    a rising edge.  The returned record is still in the offered layer.
* accept_write / accept_read
    The request is captured at rising edge T.  The returned record carries the
    acceptance cycle and is in the accepted layer.
* write_completion / read_response
    The terminal consequence is observed.  A write commits or is cancelled at
    T+1; a read returns at T+1; a read of a never-written entry stays OPEN
    under O-RESET-01.
* finish
    Settles already-created obligations by advancing idle edges only.  It
    never offers a request, never produces a response and never asserts reset.

Every expected value used here or by a test is built from the fixed request
payload, the recorded write history or independent Python arithmetic.  The
facade never reads a DUT output to construct an expected value.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Tuple

from .environment import DEFAULT_TIMEOUT_CYCLES
from .transactions import (
    EnvironmentProtocolError,
    READ,
    ReadRequest,
    STATUS_ACCEPTED,
    STATUS_CANCELLED,
    STATUS_COMMITTED,
    STATUS_COMPLETED,
    STATUS_FAILED,
    STATUS_OFFERED,
    STATUS_OPEN,
    TransactionRecord,
    WRITE,
    WriteRequest,
)

#: The exact allowed request fields.  Missing and unknown names are rejected
#: before a request object or driver submission exists.
WRITE_FIELDS = ("uid", "addr", "data", "flag")
READ_FIELDS = ("uid", "ptr", "offset", "is_rvc")

#: Terminal record states for each kind.
TERMINAL_WRITE = (STATUS_COMMITTED, STATUS_CANCELLED)
TERMINAL_READ = (STATUS_COMPLETED, STATUS_OPEN, STATUS_FAILED)


@dataclass(frozen=True)
class FinishReport:
    """Result of settling already-created obligations."""

    counts: Mapping[str, int]
    open_uids: Tuple[str, ...]
    failure_uids: Tuple[str, ...]
    monitor_captures: int
    processed_cycle: int
    coverage_groups: Tuple[str, ...]
    raw: Mapping[str, Any]

    @property
    def outstanding(self) -> int:
        return int(self.counts.get("outstanding", 0))

    def describe(self) -> str:
        return (
            "finish counts=" + repr(dict(self.counts))
            + " open=" + repr(self.open_uids)
            + " failures=" + repr(self.failure_uids)
        )


class GPAMemAgent:
    """Validated transaction API over exactly one GPAMemEnv."""

    def __init__(self, env: Any) -> None:
        self.env = env
        self._issued: Dict[str, TransactionRecord] = {}
        self._handles: Dict[str, Any] = {}

    # ------------------------------------------------------------------
    # lifecycle and validation
    # ------------------------------------------------------------------
    @property
    def entered(self) -> bool:
        return bool(getattr(self.env, "entered", False))

    @property
    def records(self) -> Tuple[TransactionRecord, ...]:
        return tuple(self.env.ledger.records)

    def _output_pin(self, name: str) -> bool:
        bundle = getattr(self.env, "bundle", None)
        return name in tuple(getattr(bundle, "output_names", ()))

    def _check_fields(self, kind: str, fields: Mapping[str, Any],
                      allowed: Tuple[str, ...]) -> None:
        unknown = [key for key in fields if key not in allowed]
        if unknown:
            for name in unknown:
                if self._output_pin(name):
                    raise EnvironmentProtocolError(
                        kind + ": " + repr(name) + " is a read-only output "
                        "pin; the transaction API never assigns response pins"
                    )
            raise EnvironmentProtocolError(
                kind + ": unknown field(s) " + repr(sorted(unknown))
            )
        missing = [key for key in allowed if key not in fields]
        if missing:
            raise EnvironmentProtocolError(
                kind + ": missing required field(s) " + repr(sorted(missing))
            )

    def _require_entered(self, what: str) -> None:
        if not self.entered:
            raise EnvironmentProtocolError(
                "cannot " + what + " before the environment is entered"
            )

    def _register(self, uid: str) -> None:
        if uid in self._issued:
            raise EnvironmentProtocolError(
                "duplicate transaction uid " + repr(uid)
            )

    def _require_owned(self, record: Any) -> TransactionRecord:
        if not isinstance(record, TransactionRecord):
            raise TypeError("expected a TransactionRecord")
        if self._issued.get(record.uid) is not record:
            raise EnvironmentProtocolError(
                record.uid + ": record was not issued by this agent"
            )
        return record

    def _require_kind(self, record: TransactionRecord, kind: str) -> None:
        if record.kind != kind:
            raise EnvironmentProtocolError(
                record.uid + ": expected a " + kind + " record, got "
                + repr(record.kind)
            )

    @staticmethod
    def _cycles(timeout_cycles: Any) -> int:
        if timeout_cycles is None:
            return DEFAULT_TIMEOUT_CYCLES
        if isinstance(timeout_cycles, bool) or not isinstance(
            timeout_cycles, int
        ):
            raise TypeError("timeout_cycles must be an integer")
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be positive")
        return timeout_cycles

    # ------------------------------------------------------------------
    # offered layer
    # ------------------------------------------------------------------
    async def issue_write(self, **fields: Any) -> TransactionRecord:
        """Offer a write; the returned record is still at the offered layer."""
        self._require_entered("offer a write")
        self._check_fields(WRITE, fields, WRITE_FIELDS)
        request = WriteRequest(
            uid=fields["uid"],
            addr=fields["addr"],
            data=fields["data"],
            flag=fields["flag"],
        )
        self._register(request.uid)
        record = self.env.ledger.offer_write(
            request, self.env.monitor.capture_count
        )
        self._issued[request.uid] = record
        # send() queues the one-cycle drive immediately but the event loop does
        # not run it until this coroutine yields, so the record is still
        # OFFERED when it is returned.
        self._handles[request.uid] = self.env.write_driver.send(request)
        return record

    async def issue_read(self, **fields: Any) -> TransactionRecord:
        """Offer a read; the returned record is still at the offered layer."""
        self._require_entered("offer a read")
        self._check_fields(READ, fields, READ_FIELDS)
        request = ReadRequest(
            uid=fields["uid"],
            ptr=fields["ptr"],
            offset=fields["offset"],
            is_rvc=fields["is_rvc"],
        )
        self._register(request.uid)
        record = self.env.ledger.offer_read(
            request, self.env.monitor.capture_count
        )
        self._issued[request.uid] = record
        self._handles[request.uid] = self.env.read_driver.send(request)
        return record

    # ------------------------------------------------------------------
    # accepted layer
    # ------------------------------------------------------------------
    async def _accept(self, record: TransactionRecord, kind: str,
                      timeout_cycles: Any) -> TransactionRecord:
        self._require_entered("accept a transaction")
        self._require_owned(record)
        self._require_kind(record, kind)
        cycles = self._cycles(timeout_cycles)
        if record.status == STATUS_OFFERED:
            handle = self._handles.get(record.uid)
            if handle is None:
                raise EnvironmentProtocolError(
                    record.uid + ": no driver handle was issued"
                )
            await handle
            await self.env.wait_until(
                lambda: record.status != STATUS_OFFERED,
                timeout_cycles=cycles,
                what=kind + " acceptance for " + record.uid,
            )
        elif record.status == STATUS_ACCEPTED:
            return record
        elif record.status in TERMINAL_WRITE + TERMINAL_READ:
            return record
        else:
            raise EnvironmentProtocolError(
                record.uid + ": cannot accept a " + kind + " in status "
                + repr(record.status)
            )
        if record.status == STATUS_OFFERED:
            raise EnvironmentProtocolError(
                record.uid + ": still offered after its acceptance edge"
            )
        return record

    async def accept_write(self, record: TransactionRecord,
                           *, timeout_cycles: Any = None) -> TransactionRecord:
        """Wait for the write capture at rising edge T."""
        return await self._accept(record, WRITE, timeout_cycles)

    async def accept_read(self, record: TransactionRecord,
                          *, timeout_cycles: Any = None) -> TransactionRecord:
        """Wait for the read capture at rising edge T."""
        return await self._accept(record, READ, timeout_cycles)

    # ------------------------------------------------------------------
    # terminal layer
    # ------------------------------------------------------------------
    async def write_completion(self, record: TransactionRecord,
                               *, timeout_cycles: Any = None) -> TransactionRecord:
        """Settle the T+1 commit or reset cancellation of an accepted write."""
        self._require_entered("complete a write")
        self._require_owned(record)
        self._require_kind(record, WRITE)
        cycles = self._cycles(timeout_cycles)
        if record.status in TERMINAL_WRITE:
            return record
        if record.status != STATUS_ACCEPTED:
            raise EnvironmentProtocolError(
                record.uid + ": write_completion requires an accepted write, "
                "got " + repr(record.status)
            )
        await self.env.idle(1)
        await self.env.wait_until(
            lambda: record.status != STATUS_ACCEPTED,
            timeout_cycles=cycles,
            what="write completion for " + record.uid,
        )
        if record.status not in TERMINAL_WRITE:
            raise EnvironmentProtocolError(
                record.uid + ": write ended in non-terminal status "
                + repr(record.status)
            )
        return record

    async def read_response(self, record: TransactionRecord,
                            *, timeout_cycles: Any = None) -> TransactionRecord:
        """Settle the T+1 read response (returned, OPEN or failed)."""
        self._require_entered("settle a read response")
        self._require_owned(record)
        self._require_kind(record, READ)
        cycles = self._cycles(timeout_cycles)
        if record.status in TERMINAL_READ:
            return record
        if record.status != STATUS_ACCEPTED:
            raise EnvironmentProtocolError(
                record.uid + ": read_response requires an accepted read, "
                "got " + repr(record.status)
            )
        await self.env.idle(1)
        await self.env.wait_until(
            lambda: record.status != STATUS_ACCEPTED,
            timeout_cycles=cycles,
            what="read response for " + record.uid,
        )
        if record.status not in TERMINAL_READ:
            raise EnvironmentProtocolError(
                record.uid + ": read ended in non-terminal status "
                + repr(record.status)
            )
        return record

    # ------------------------------------------------------------------
    # bounded environment controls, without new traffic
    # ------------------------------------------------------------------
    async def idle(self, cycles: int = 1) -> int:
        """Advance idle edges through the environment (no request driven)."""
        self._require_entered("advance idle edges")
        return await self.env.idle(cycles)

    async def reset(self, *, cycles: int = 2) -> Dict[str, object]:
        """Drive the real reset through the environment reset controller."""
        self._require_entered("reset the environment")
        return await self.env.reset(cycles=cycles)

    # ------------------------------------------------------------------
    # same-edge and held-level entries used by the remaining active scenarios
    # ------------------------------------------------------------------
    async def write_read(
        self,
        write: Mapping[str, Any],
        read: Mapping[str, Any],
        *,
        settle: bool = True,
        timeout_cycles: Any = None,
    ) -> Tuple[TransactionRecord, TransactionRecord]:
        """Offer one write and one read on the same sampled edge.

        Validate both field sets before either record exists.  With
        settle=False the pair is returned at the acceptance edge T so the
        caller can raise reset before T+1; with settle=True the pair is also
        settled through T+1.
        """
        self._require_entered("offer a same-edge write/read pair")
        self._check_fields(WRITE, write, WRITE_FIELDS)
        self._check_fields(READ, read, READ_FIELDS)
        write_request = WriteRequest(
            uid=write["uid"],
            addr=write["addr"],
            data=write["data"],
            flag=write["flag"],
        )
        read_request = ReadRequest(
            uid=read["uid"],
            ptr=read["ptr"],
            offset=read["offset"],
            is_rvc=read["is_rvc"],
        )
        self._register(write_request.uid)
        self._register(read_request.uid)
        cycles = self._cycles(timeout_cycles)
        write_record, read_record = await self.env.write_read(
            write_request,
            read_request,
            settle=settle,
            timeout_cycles=cycles,
        )
        self._issued[write_request.uid] = write_record
        self._issued[read_request.uid] = read_record
        return write_record, read_record

    async def hold_write_through_reset(
        self,
        *,
        uid: str,
        addr: int,
        data: int,
        flag: int,
        reset_edges: int = 2,
        revoke: bool = False,
        timeout_cycles: Any = None,
    ) -> Dict[str, object]:
        """Keep one stable payload through reset and its release edge.

        Each sampled reset edge consumes its own offered write and is
        cancelled because reset clears the commit enable.  When revoke=False
        the same level is held on the release edge, so exactly one later edge
        commits it; when revoke=True wen is dropped before release and no
        commit occurs.
        """
        self._require_entered("hold a write through reset")
        request = WriteRequest(uid=uid, addr=addr, data=data, flag=flag)
        cycles = self._cycles(timeout_cycles)
        result = await self.env.hold_write_through_reset(
            request,
            reset_edges=reset_edges,
            revoke=revoke,
            timeout_cycles=cycles,
        )
        for record in result["records"]:
            self._issued[record.uid] = record
        return result

    def set_reset_level(self, value: int) -> None:
        """Drive the real reset level without advancing a clock edge."""
        self._require_entered("drive the reset level")
        self.env.drive_reset_level(value)

    @property
    def samples(self) -> Tuple[Any, ...]:
        """Bounded immutable raw-pin history already consumed by the ledger."""
        return self.env.samples

    def sample_at(self, cycle: int) -> Any:
        """Return the retained same-edge snapshot for one monitor cycle."""
        return self.env.sample_at(cycle)

    def interface_contract(self) -> Dict[str, Any]:
        """Return the static 10-input/2-output interface facts."""
        return self.env.interface_contract()

    async def finish(self, *, timeout_cycles: int = DEFAULT_TIMEOUT_CYCLES,
                     observe_cycles: int = 2) -> FinishReport:
        """Settle obligations with idle edges only; never new traffic."""
        self._require_entered("finish the environment")
        summary = await self.env.finish(
            timeout_cycles=timeout_cycles,
            observe_cycles=observe_cycles,
        )
        return FinishReport(
            counts=dict(summary["counts"]),
            open_uids=tuple(
                record.uid for record in self.env.ledger.open_records()
            ),
            failure_uids=tuple(
                record.uid for record in self.env.ledger.failure_records()
            ),
            monitor_captures=int(summary["monitor_captures"]),
            processed_cycle=int(summary["processed_cycle"]),
            coverage_groups=tuple(summary["coverage_groups"]),
            raw=summary,
        )


__all__ = [
    "FinishReport",
    "GPAMemAgent",
    "READ_FIELDS",
    "WRITE_FIELDS",
]
