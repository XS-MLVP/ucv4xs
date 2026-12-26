"""Transaction, snapshot and ledger types for the ProbeQueue Toffee environment.

The types here describe the public protocol (B-channel probes, tag/data ECC
evicts, MainPipe request, response, LRSC block, evict-done, reset) and the
per-UID obligation ledger.  No DUT internal signal is read or written by this
module.

Transaction phases
------------------
The environment separates four phases that are easy to conflate:

1. offered / queued intent: a request transaction was constructed, validated
   at the admission boundary and recorded in the ledger as a pending offer;
2. emitted: the producer driver has put the payload on the pins and asserted
   valid (this is a producer-side fact, not yet DUT acceptance);
3. accepted: the DUT observed valid && ready on a real rising edge (recorded
   by the checker from the same-edge public snapshot);
4. completed / cancelled: a matching response (replay=0), evict done recycle
   or reset cancellation finished the obligation; finish() reports settled
   only when pending offers and outstanding accepted transactions are empty.

A replay=1 response retries a probe and does not complete it; an evict with
probe=1 is only complete after its merged response has been consumed
(state 3 -> 0).

Identity rules
--------------
* A probe transaction is identified by the environment UID assigned when it is
  offered.  The DUT-visible slot id is {3'b0, slot}; the independent model
  assigns the lowest free slot and the ledger records the slot for the UID.
* Evict transactions are identified by (uid, kind) with kind in {"tag","data"}.
* The ledger keeps offered / accepted / completed / cancelled / retried and
  outstanding counts separately.  Duplicate UID offers are rejected so one
  identity always maps to one obligation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

MASK48 = (1 << 48) - 1
MASK50 = (1 << 50) - 1
MASK256 = (1 << 256) - 1
PROBE_SLOTS = 8
PARAM_VALUES = (0, 1, 2)
EVICT_KINDS = ("tag", "data")
LEDGER_KINDS = ("probe", "tag", "data")

PHASE_OFFERED = "offered"
PHASE_ACCEPTED = "accepted"
PHASE_COMPLETED = "completed"
PHASE_CANCELLED = "cancelled"


class ProtocolError(AssertionError):
    """Raised when a transaction value is outside the legal input domain."""


def _check_range(name: str, value: int, width: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ProtocolError(f"{name} must be an int, got {value!r}")
    if value < 0 or value >= (1 << width):
        raise ProtocolError(f"{name}={value:#x} does not fit in {width} bits")
    return value


def require_int(name: str, value: Any, width: int) -> int:
    """Validate an unsigned integer field of the given bit width."""

    return _check_range(name, value, width)


def require_bit(name: str, value: Any) -> int:
    """Validate a single-bit field (0 or 1, bool rejected)."""

    return _check_range(name, value, 1)


def require_choice(name: str, value: Any, allowed: tuple[Any, ...]) -> Any:
    """Validate that a field value is one of the declared legal encodings."""

    if value not in allowed:
        raise ProtocolError(f"{name} must be one of {allowed}, got {value!r}")
    return value


def require_positive_int(name: str, value: Any) -> int:
    """Validate a strictly positive integer control field (e.g. cycles)."""

    if not isinstance(value, int) or isinstance(value, bool):
        raise ProtocolError(f"{name} must be an int, got {value!r}")
    if value <= 0:
        raise ProtocolError(f"{name} must be >= 1, got {value!r}")
    return value


def require_non_negative_int(name: str, value: Any) -> int:
    """Validate a non-negative integer control field (e.g. observe_cycles)."""

    if not isinstance(value, int) or isinstance(value, bool):
        raise ProtocolError(f"{name} must be an int, got {value!r}")
    if value < 0:
        raise ProtocolError(f"{name} must be >= 0, got {value!r}")
    return value


@dataclass(frozen=True)
class ProbeRequest:
    """One B-channel ProbeBlock request (legal domain: param in 0..2)."""

    uid: Any
    param: int
    address: int
    data: int

    def __post_init__(self) -> None:
        _check_range("probe param", self.param, 2)
        require_choice("probe param", self.param, PARAM_VALUES)
        _check_range("probe address", self.address, 48)
        _check_range("probe data", self.data, 256)

    @property
    def block(self) -> int:
        return (self.address >> 6) & ((1 << 42) - 1)

    @property
    def vaddr(self) -> int:
        return probe_vaddr(self.address, self.data)

    @property
    def need_data(self) -> int:
        return self.data & 1

    @property
    def alias_bits(self) -> int:
        return (self.data >> 1) & 0x3


def probe_vaddr(address: int, data: int) -> int:
    """Independent formula: {36'b0, data[2:1], address[11:0]}."""

    return (((data >> 1) & 0x3) << 12) | (address & 0xFFF)


def block_of(address: int) -> int:
    return (address >> 6) & ((1 << 42) - 1)


@dataclass(frozen=True)
class EvictRequest:
    """One legal tag or data ECC evict request."""

    uid: Any
    kind: str
    addr: int
    vaddr: int
    way_en: int
    clean_only: int
    probe: int
    probe_id: int

    def __post_init__(self) -> None:
        require_choice("evict kind", self.kind, EVICT_KINDS)
        _check_range("evict addr", self.addr, 48)
        _check_range("evict vaddr", self.vaddr, 50)
        _check_range("evict way_en", self.way_en, 4)
        require_bit("evict clean_only", self.clean_only)
        require_bit("evict probe", self.probe)
        _check_range("evict probe_id", self.probe_id, 3)

    @property
    def aligned_addr(self) -> int:
        return (self.addr >> 6) << 6

    @property
    def aligned_vaddr(self) -> int:
        return (self.vaddr >> 6) << 6


@dataclass(frozen=True)
class PipeRequest:
    """Decoded io_pipe_req_bits_* payload (only compared when valid=1)."""

    local_evict: int
    local_evict_tag: int
    local_evict_clean_only: int
    local_evict_way_en: int
    probe_param: int
    probe_need_data: int
    cmd: int
    vaddr: int
    addr: int
    id: int

    def as_dict(self) -> dict[str, int]:
        return {
            "local_evict": self.local_evict,
            "local_evict_tag": self.local_evict_tag,
            "local_evict_clean_only": self.local_evict_clean_only,
            "local_evict_way_en": self.local_evict_way_en,
            "probe_param": self.probe_param,
            "probe_need_data": self.probe_need_data,
            "cmd": self.cmd,
            "vaddr": self.vaddr,
            "addr": self.addr,
            "id": self.id,
        }

    @property
    def is_evict(self) -> bool:
        return bool(self.local_evict)


PIPE_FIELDS = (
    "local_evict",
    "local_evict_tag",
    "local_evict_clean_only",
    "local_evict_way_en",
    "probe_param",
    "probe_need_data",
    "cmd",
    "vaddr",
    "addr",
    "id",
)


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable same-edge (DriveStable) snapshot of all public ports."""

    tick: int
    values: Mapping[str, int]

    def get(self, name: str) -> int:
        return int(self.values[name])

    def has(self, name: str) -> bool:
        return name in self.values

    @property
    def reset(self) -> int:
        return self.get("reset")

    @property
    def mem_probe_valid(self) -> int:
        return self.get("io_mem_probe_valid")

    @property
    def mem_probe_ready(self) -> int:
        return self.get("io_mem_probe_ready")

    @property
    def tag_valid(self) -> int:
        return self.get("io_tag_evict_valid")

    @property
    def tag_ready(self) -> int:
        return self.get("io_tag_evict_ready")

    @property
    def data_valid(self) -> int:
        return self.get("io_data_evict_valid")

    @property
    def data_ready(self) -> int:
        return self.get("io_data_evict_ready")

    @property
    def pipe_ready(self) -> int:
        return self.get("io_pipe_req_ready")

    @property
    def pipe_valid(self) -> int:
        return self.get("io_pipe_req_valid")

    @property
    def resp_valid(self) -> int:
        return self.get("io_pipe_resp_valid")

    @property
    def lrsc_valid(self) -> int:
        return self.get("io_lrsc_locked_block_valid")

    @property
    def lrsc_bits(self) -> int:
        return self.get("io_lrsc_locked_block_bits")

    @property
    def update_resv_set(self) -> int:
        return self.get("io_update_resv_set")

    @property
    def evict_done_valid(self) -> int:
        return self.get("io_evict_done_valid")

    @property
    def evict_done_bits(self) -> int:
        return self.get("io_evict_done_bits")

    def pipe_bits(self) -> PipeRequest:
        return PipeRequest(
            local_evict=self.get("io_pipe_req_bits_local_evict"),
            local_evict_tag=self.get("io_pipe_req_bits_local_evict_tag"),
            local_evict_clean_only=self.get("io_pipe_req_bits_local_evict_clean_only"),
            local_evict_way_en=self.get("io_pipe_req_bits_local_evict_way_en"),
            probe_param=self.get("io_pipe_req_bits_probe_param"),
            probe_need_data=self.get("io_pipe_req_bits_probe_need_data"),
            cmd=self.get("io_pipe_req_bits_cmd"),
            vaddr=self.get("io_pipe_req_bits_vaddr"),
            addr=self.get("io_pipe_req_bits_addr"),
            id=self.get("io_pipe_req_bits_id"),
        )


@dataclass
class LedgerRecord:
    uid: Any
    kind: str
    offered_index: int
    slot: int | None = None
    accepted: bool = False
    retried: int = 0
    completed: bool = False
    cancelled: bool = False
    completed_slot_use: int = 0

    @property
    def terminal(self) -> bool:
        return self.completed or self.cancelled

    @property
    def outstanding(self) -> bool:
        return self.accepted and not self.terminal

    @property
    def phase(self) -> str:
        if self.completed:
            return PHASE_COMPLETED
        if self.cancelled:
            return PHASE_CANCELLED
        if self.accepted:
            return PHASE_ACCEPTED
        return PHASE_OFFERED

    def status(self) -> "TransactionStatus":
        return TransactionStatus(
            uid=self.uid,
            kind=self.kind,
            accepted=self.accepted,
            slot=self.slot,
            retried=self.retried,
            completed=self.completed,
            cancelled=self.cancelled,
        )


@dataclass(frozen=True)
class TransactionStatus:
    """Immutable per-UID obligation snapshot across the four phases."""

    uid: Any
    kind: str
    accepted: bool
    slot: int | None
    retried: int
    completed: bool
    cancelled: bool

    @property
    def offered(self) -> bool:
        return True

    @property
    def terminal(self) -> bool:
        return self.completed or self.cancelled

    @property
    def outstanding(self) -> bool:
        return self.accepted and not self.terminal

    @property
    def phase(self) -> str:
        if self.completed:
            return PHASE_COMPLETED
        if self.cancelled:
            return PHASE_CANCELLED
        if self.accepted:
            return PHASE_ACCEPTED
        return PHASE_OFFERED

    @property
    def settled(self) -> bool:
        return self.terminal


@dataclass(frozen=True)
class AcceptanceRecord:
    """Public acceptance snapshot for one accepted transaction UID.

    accepted_tick/slot/snapshot are only populated when the ledger recorded a
    real valid && ready acceptance (or the driver edge for a recorded accept).
    The snapshot is the immutable same-edge public port capture.
    """

    uid: Any
    kind: str
    accepted: bool
    accepted_tick: int | None
    slot: int | None
    snapshot: CycleSnapshot | None


@dataclass
class LedgerStatus:
    offered: int
    accepted: int
    completed: int
    cancelled: int
    retried: int
    pending_offer: int
    outstanding: int
    outstanding_uids: tuple[Any, ...]
    pending_uids: tuple[Any, ...]

    @property
    def settled(self) -> bool:
        return self.pending_offer == 0 and self.outstanding == 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "offered": self.offered,
            "accepted": self.accepted,
            "completed": self.completed,
            "cancelled": self.cancelled,
            "retried": self.retried,
            "pending_offer": self.pending_offer,
            "outstanding": self.outstanding,
            "outstanding_uids": list(self.outstanding_uids),
            "pending_uids": list(self.pending_uids),
        }


class TransactionLedger:
    """Per-UID obligation ledger with offered/accepted/completed/cancelled."""

    def __init__(self) -> None:
        self._records: list[LedgerRecord] = []
        self._offer_queues: dict[str, list[LedgerRecord]] = {
            "probe": [],
            "tag": [],
            "data": [],
        }
        self._next_offer_index = 0
        self._retired_slots: set[int] = set()
        self._ever_used_slots: set[int] = set()

    def _record_for(self, uid: Any) -> LedgerRecord | None:
        for record in self._records:
            if record.uid == uid:
                return record
        return None

    def status_of(self, uid: Any) -> TransactionStatus | None:
        """Return the phase snapshot for uid, or None when never offered."""

        record = self._record_for(uid)
        return record.status() if record is not None else None

    def has_uid(self, uid: Any) -> bool:
        return self._record_for(uid) is not None

    def note_offer(self, uid: Any, kind: str) -> None:
        require_choice("ledger kind", kind, LEDGER_KINDS)
        if self.has_uid(uid):
            raise ProtocolError(f"duplicate transaction uid {uid!r}")
        record = LedgerRecord(uid=uid, kind=kind, offered_index=self._next_offer_index)
        self._next_offer_index += 1
        self._records.append(record)
        self._offer_queues[kind].append(record)

    def _next_offer(self, kind: str) -> LedgerRecord | None:
        queue = self._offer_queues[kind]
        while queue and queue[0].accepted:
            queue.pop(0)
        return queue[0] if queue else None

    def accept(self, kind: str, slot: int | None = None) -> None:
        record = self._next_offer(kind)
        if record is None:
            # Observed raw stimulus with no environment offer: keep an audit
            # record so completion/cancellation still balances by identity.
            record = LedgerRecord(
                uid=f"observed-{kind}-{self._next_offer_index}",
                kind=kind,
                offered_index=self._next_offer_index,
            )
            self._next_offer_index += 1
            self._records.append(record)
            self._offer_queues[kind].append(record)
        record.accepted = True
        record.slot = slot
        if slot is not None:
            self._ever_used_slots.add(slot)
        self._offer_queues[kind].remove(record)

    def _accepted_live(self, kind: str, slot: int | None = None) -> list[LedgerRecord]:
        result = []
        for record in self._records:
            if record.kind != kind or not record.outstanding:
                continue
            if slot is not None and record.slot != slot:
                continue
            result.append(record)
        return result

    def retry(self, kind: str, slot: int | None = None) -> None:
        live = self._accepted_live(kind, slot)
        if live:
            live[0].retried += 1

    def complete(self, kind: str, slot: int | None = None) -> None:
        live = self._accepted_live(kind, slot)
        if live:
            live[0].completed = True
            if slot is not None:
                self._retired_slots.add(slot)
            return
        # A response may legally complete an entry whose accept was observed
        # without an environment offer; create and immediately settle it.
        record = LedgerRecord(
            uid=f"observed-{kind}-{self._next_offer_index}",
            kind=kind,
            offered_index=self._next_offer_index,
            slot=slot,
            accepted=True,
            completed=True,
        )
        self._next_offer_index += 1
        self._records.append(record)

    def cancel(self, kind: str, slot: int | None = None) -> None:
        live = self._accepted_live(kind, slot)
        for record in live:
            record.cancelled = True

    def cancel_all_pending_offers(self) -> None:
        for queue in self._offer_queues.values():
            for record in queue:
                record.cancelled = True
            queue.clear()

    def slot_was_used(self, slot: int) -> bool:
        return slot in self._ever_used_slots

    def slot_was_released(self, slot: int) -> bool:
        return slot in self._retired_slots

    def status(self) -> LedgerStatus:
        offered = len(self._records)
        accepted = sum(1 for r in self._records if r.accepted)
        completed = sum(1 for r in self._records if r.completed)
        cancelled = sum(1 for r in self._records if r.cancelled)
        retried = sum(r.retried for r in self._records)
        pending_records = [
            r for r in self._records if not r.accepted and not r.cancelled
        ]
        pending = len(pending_records)
        outstanding = [r for r in self._records if r.outstanding]
        return LedgerStatus(
            offered=offered,
            accepted=accepted,
            completed=completed,
            cancelled=cancelled,
            retried=retried,
            pending_offer=pending,
            outstanding=len(outstanding),
            outstanding_uids=tuple(r.uid for r in outstanding),
            pending_uids=tuple(r.uid for r in pending_records),
        )

    def is_settled(self) -> bool:
        return self.status().settled
