"""Transaction API for the PhysicalStoreQueue Toffee UT environment.

This module is the transaction boundary between tests and the real DUT.  It
provides typed requests with strict unknown/missing field validation and legal
input-domain checks, an explicit lifecycle ledger (offered, accepted,
responded, completed, cancelled, outstanding), and independent minimal
transaction factories/criteria derived from the public input history and the
design/verification specification properties (not from DUT internals).

It never touches DUT pins and never advances the Execution clock.  The
environment owns the single Execution/driver/monitor/checker path and applies
these transaction objects at rising edges.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field, fields
from typing import Any, Iterable, Mapping


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------
class TransactionError(ValueError):
    """Base error for transaction construction, validation and sequencing."""


class TransactionFieldError(TransactionError):
    """Unknown or missing field in a mapping supplied to a transaction."""

    def __init__(self, kind: str, missing: Iterable[str], unknown: Iterable[str]):
        self.kind = kind
        self.missing = tuple(missing)
        self.unknown = tuple(unknown)
        parts = []
        if self.missing:
            parts.append(f"missing={list(self.missing)}")
        if self.unknown:
            parts.append(f"unknown={list(self.unknown)}")
        super().__init__(
            f"transaction {kind} field mismatch: " + ", ".join(parts)
        )


class IllegalValueError(TransactionError):
    """Field value is not an integer or does not fit its declared width."""


class LegalDomainError(TransactionError):
    """Field encoding/combination is outside the declared legal input domain."""


class TransactionSequenceError(TransactionError):
    """Producer-order or same-cycle mutual-exclusion contract was violated."""


class TransactionTimeoutError(TransactionError):
    """A decoupled input request was not accepted within its bounded wait."""


class OracleDomainError(TransactionError):
    """An independent criterion was asked outside its documented scope."""


class OutstandingTransactionError(AssertionError):
    """Transaction ledger still contains non-terminal obligations."""

    def __init__(self, outstanding: Iterable[Any]):
        self.outstanding = tuple(outstanding)
        summary = [
            f"uid={t.uid} kind={t.kind} status={t.status} channel={t.channel}"
            for t in self.outstanding
        ]
        super().__init__(
            "transaction ledger has outstanding obligations: "
            + "; ".join(summary)
        )


# ---------------------------------------------------------------------------
# Strict field/width helpers
# ---------------------------------------------------------------------------
def _int_field(
    value: Any,
    *,
    owner: str,
    name: str,
    width: int,
    legal: Iterable[int] | None = None,
) -> int:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int):
        raise IllegalValueError(
            f"{owner}.{name} requires int, got {type(value).__name__}"
        )
    if value < 0 or value >= (1 << width):
        raise IllegalValueError(
            f"{owner}.{name}={value} does not fit width {width}"
        )
    if legal is not None and value not in legal:
        raise LegalDomainError(
            f"{owner}.{name}={value} is outside legal encoding set {sorted(legal)}"
        )
    return value


def _bit(value: Any, *, owner: str, name: str) -> int:
    return _int_field(value, owner=owner, name=name, width=1)


def _require_width(
    value: Any, *, owner: str, name: str, width: int
) -> int:
    return _int_field(value, owner=owner, name=name, width=width)


class _StrictMapping:
    """Strict mapping-based constructor: unknown/missing keys are errors."""

    @classmethod
    def field_names(cls) -> tuple[str, ...]:
        return tuple(item.name for item in fields(cls))

    @classmethod
    def from_mapping(cls, payload: Mapping[str, Any]) -> Any:
        if not isinstance(payload, Mapping):
            raise TransactionFieldError(
                cls.__name__, missing=cls.field_names(), unknown=()
            )
        expected = set(cls.field_names())
        supplied = set(payload)
        missing = sorted(expected - supplied)
        unknown = sorted(supplied - expected)
        if missing or unknown:
            raise TransactionFieldError(cls.__name__, missing, unknown)
        return cls(**payload)


# ---------------------------------------------------------------------------
# Transaction objects (inferred candidate legal domain)
# ---------------------------------------------------------------------------
# Size encoding 0..4 -> 1/2/4/8/16 bytes (PSQ-STAGE-003 / PSQ-BYTE-001).
SIZE_TO_BYTES: Mapping[int, int] = {0: 1, 1: 2, 2: 4, 3: 8, 4: 16}
LEGAL_SIZES = frozenset(SIZE_TO_BYTES)


@dataclass(frozen=True)
class SqPtr(_StrictMapping):
    """PhysicalStoreQueue circular pointer (first_flag, second_flag, value[5:0])."""

    first_flag: int
    second_flag: int
    value: int

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "first_flag", _bit(self.first_flag, owner="SqPtr", name="first_flag")
        )
        object.__setattr__(
            self, "second_flag", _bit(self.second_flag, owner="SqPtr", name="second_flag")
        )
        object.__setattr__(
            self, "value", _require_width(self.value, owner="SqPtr", name="value", width=6)
        )

    def to_fields(self, prefix: str) -> dict[str, int]:
        return {
            f"{prefix}_first_flag": self.first_flag,
            f"{prefix}_second_flag": self.second_flag,
            f"{prefix}_value": self.value,
        }


@dataclass(frozen=True)
class StoreAddressTxn(_StrictMapping):
    """STA S1 address/attribute transaction (Valid-only, io_fromStoreUnit)."""

    lane: int
    sq_idx: int
    fu_op_type: int
    tlb_miss: int
    vaddr: int
    paddr: int
    size: int
    is_hyper: int
    is_unalign: int
    cross16_byte: int
    is_last_request: int

    @property
    def channel(self) -> str:
        return f"store_addr_{self.lane}"

    @property
    def size_bytes(self) -> int:
        return SIZE_TO_BYTES[self.size]

    @property
    def cross16_effective(self) -> bool:
        """PSQ-STAGE-003: cross16Byte takes effect only with isUnalign."""
        return bool(self.is_unalign and self.cross16_byte)

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "lane", _int_field(self.lane, owner="StoreAddressTxn", name="lane", width=1)
        )
        object.__setattr__(
            self, "sq_idx", _require_width(self.sq_idx, owner="StoreAddressTxn", name="sq_idx", width=6)
        )
        object.__setattr__(
            self, "fu_op_type", _require_width(self.fu_op_type, owner="StoreAddressTxn", name="fu_op_type", width=12)
        )
        for name in ("tlb_miss", "is_hyper", "is_unalign", "cross16_byte", "is_last_request"):
            object.__setattr__(
                self, name, _bit(getattr(self, name), owner="StoreAddressTxn", name=name)
            )
        object.__setattr__(
            self, "vaddr", _require_width(self.vaddr, owner="StoreAddressTxn", name="vaddr", width=50)
        )
        object.__setattr__(
            self, "paddr", _require_width(self.paddr, owner="StoreAddressTxn", name="paddr", width=48)
        )
        object.__setattr__(
            self,
            "size",
            _int_field(
                self.size,
                owner="StoreAddressTxn",
                name="size",
                width=3,
                legal=LEGAL_SIZES,
            ),
        )

    def to_payload(self) -> dict[str, int]:
        return {
            "valid": 1,
            "sqIdx_value": self.sq_idx,
            "fuOpType": self.fu_op_type,
            "tlbMiss": self.tlb_miss,
            "vaddr": self.vaddr,
            "paddr": self.paddr,
            "size": self.size,
            "isHyper": self.is_hyper,
            "isUnalign": self.is_unalign,
            "cross16Byte": self.cross16_byte,
            "isLastRequest": self.is_last_request,
        }


@dataclass(frozen=True)
class StoreAddressAttrTxn(_StrictMapping):
    """STA S2 attribute transaction (io_fromStoreUnit_storeAddrInRe_{lane}).

    It has no valid pin: the DUT applies it only when the previous rising edge
    had the same-lane STA valid with !tlbMiss (PSQ-STAGE-001).  The
    environment validates that pairing before offering it.
    """

    lane: int
    nc: int
    mmio: int
    mem_back_type_mm: int
    has_exception: int
    is_last_request: int

    @property
    def channel(self) -> str:
        return f"store_addr_re_{self.lane}"

    @property
    def memory_type_candidate(self) -> int:
        """PSQ-STAGE-002 candidate encoding Cat(!memBackTypeMM, mmio, nc || !memBackTypeMM)."""
        mem_back = self.mem_back_type_mm
        third = self.nc or (1 - mem_back)
        return ((1 - mem_back) << 2) | (self.mmio << 1) | int(bool(third))

    @property
    def memory_type_name(self) -> str:
        return {
            0: "Cacheable",
            1: "MemoryPbmtNc",
            2: "MemoryPbmtIo",
            5: "DevicePbmtNc(open)",
            7: "DevicePbmtIO",
        }[self.memory_type_candidate]

    @property
    def memory_type_open(self) -> bool:
        """DevicePbmtNc encoding 5 is an open contract tension (PSQ-STAGE-002)."""
        return self.memory_type_candidate == 5

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "lane", _int_field(self.lane, owner="StoreAddressAttrTxn", name="lane", width=1)
        )
        for name in (
            "nc",
            "mmio",
            "mem_back_type_mm",
            "has_exception",
            "is_last_request",
        ):
            object.__setattr__(
                self, name, _bit(getattr(self, name), owner="StoreAddressAttrTxn", name=name)
            )
        if self.memory_type_candidate not in (0, 1, 2, 5, 7):
            raise LegalDomainError(
                "StoreAddressAttrTxn memoryType candidate "
                f"{self.memory_type_candidate} is outside PSQ-STAGE-002 candidate table "
                "(000/001/010/101/111)"
            )

    def to_payload(self) -> dict[str, int]:
        return {
            "nc": self.nc,
            "mmio": self.mmio,
            "memBackTypeMM": self.mem_back_type_mm,
            "hasException": self.has_exception,
            "isLastRequest": self.is_last_request,
        }


@dataclass(frozen=True)
class StoreDataTxn(_StrictMapping):
    """STD data transaction (Valid-only, io_storeDataIn_{lane})."""

    lane: int
    sq_idx: int
    fu_op_type: int
    data: int

    @property
    def channel(self) -> str:
        return f"store_data_{self.lane}"

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "lane", _int_field(self.lane, owner="StoreDataTxn", name="lane", width=1)
        )
        object.__setattr__(
            self, "sq_idx", _require_width(self.sq_idx, owner="StoreDataTxn", name="sq_idx", width=6)
        )
        object.__setattr__(
            self, "fu_op_type", _require_width(self.fu_op_type, owner="StoreDataTxn", name="fu_op_type", width=12)
        )
        object.__setattr__(
            self, "data", _require_width(self.data, owner="StoreDataTxn", name="data", width=128)
        )

    def to_payload(self) -> dict[str, int]:
        return {
            "valid": 1,
            "fuOpType": self.fu_op_type,
            "data": self.data,
            "sqIdx_value": self.sq_idx,
        }

    def data_bytes(self) -> tuple[int, ...]:
        """Raw 128-bit input bytes from low to high (independent of RTL)."""
        return tuple((self.data >> (8 * index)) & 0xFF for index in range(16))


@dataclass(frozen=True)
class UnalignQueueRequestTxn(_StrictMapping):
    """UnalignQueue request (Decoupled input io_fromStoreUnit_unalignQueueReq)."""

    lane: int
    sq_idx: SqPtr
    paddr: int

    @property
    def channel(self) -> str:
        return f"unalign_queue_req_{self.lane}"

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "lane", _int_field(self.lane, owner="UnalignQueueRequestTxn", name="lane", width=1)
        )
        if not isinstance(self.sq_idx, SqPtr):
            raise IllegalValueError(
                "UnalignQueueRequestTxn.sq_idx requires SqPtr, "
                f"got {type(self.sq_idx).__name__}"
            )
        object.__setattr__(
            self, "paddr", _require_width(self.paddr, owner="UnalignQueueRequestTxn", name="paddr", width=48)
        )

    def to_payload(self) -> dict[str, int]:
        payload = {"valid": 1, "paddr": self.paddr}
        payload.update(self.sq_idx.to_fields("sqIdx"))
        return payload


@dataclass(frozen=True)
class ForwardQueryTxn(_StrictMapping):
    """Forward S0 query (Valid-only, io_forward_{lane}_s0Req)."""

    lane: int
    vaddr: int
    sq_idx: SqPtr
    size: int
    load_wait_bit: int
    load_wait_strict: int
    wait_sq_idx: SqPtr

    @property
    def channel(self) -> str:
        return f"forward_{self.lane}"

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "lane", _int_field(self.lane, owner="ForwardQueryTxn", name="lane", width=2)
        )
        if self.lane not in (0, 1, 2):
            raise LegalDomainError(
                f"ForwardQueryTxn.lane={self.lane} is outside legal lanes 0..2"
            )
        object.__setattr__(
            self, "vaddr", _require_width(self.vaddr, owner="ForwardQueryTxn", name="vaddr", width=50)
        )
        for name in ("sq_idx", "wait_sq_idx"):
            if not isinstance(getattr(self, name), SqPtr):
                raise IllegalValueError(
                    f"ForwardQueryTxn.{name} requires SqPtr, "
                    f"got {type(getattr(self, name)).__name__}"
                )
        object.__setattr__(
            self,
            "size",
            _int_field(
                self.size,
                owner="ForwardQueryTxn",
                name="size",
                width=3,
                legal=LEGAL_SIZES,
            ),
        )
        for name in ("load_wait_bit", "load_wait_strict"):
            object.__setattr__(
                self, name, _bit(getattr(self, name), owner="ForwardQueryTxn", name=name)
            )

    def to_payload(self) -> dict[str, int]:
        payload = {
            "s0Req_valid": 1,
            "s0Req_vaddr": self.vaddr,
            "s0Req_size": self.size,
            "s0Req_loadWaitBit": self.load_wait_bit,
            "s0Req_loadWaitStrict": self.load_wait_strict,
        }
        payload.update(self.sq_idx.to_fields("s0Req_sqIdx"))
        payload.update(self.wait_sq_idx.to_fields("s0Req_waitSqIdx"))
        return payload


@dataclass(frozen=True)
class ForwardStage1Txn(_StrictMapping):
    """Forward S1 continuation (io_forward_{lane}_s1Req_paddr / s1Kill)."""

    lane: int
    paddr: int
    kill: int

    @property
    def channel(self) -> str:
        return f"forward_{self.lane}"

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "lane", _int_field(self.lane, owner="ForwardStage1Txn", name="lane", width=2)
        )
        if self.lane not in (0, 1, 2):
            raise LegalDomainError(
                f"ForwardStage1Txn.lane={self.lane} is outside legal lanes 0..2"
            )
        object.__setattr__(
            self, "paddr", _require_width(self.paddr, owner="ForwardStage1Txn", name="paddr", width=48)
        )
        object.__setattr__(
            self, "kill", _bit(self.kill, owner="ForwardStage1Txn", name="kill")
        )

    def to_payload(self) -> dict[str, int]:
        return {"s1Req_paddr": self.paddr, "s1Kill": self.kill}


@dataclass(frozen=True)
class VsqPointerState(_StrictMapping):
    """Persistent VSQ -> PSQ pointer bundle (Valid-only inputs)."""

    redirect_ptr: SqPtr
    redirect_valid: int
    pre_commit_ptr: SqPtr
    pre_commit_valid: int
    retired_ptr: SqPtr
    physical_queue_enq_ptr: SqPtr
    head_rob_idx_flag: int
    head_rob_idx_value: int
    head_rob_idx_is_former: int

    def __post_init__(self) -> None:
        for name in (
            "redirect_ptr",
            "pre_commit_ptr",
            "retired_ptr",
            "physical_queue_enq_ptr",
        ):
            value = getattr(self, name)
            if not isinstance(value, SqPtr):
                raise IllegalValueError(
                    f"VsqPointerState.{name} requires SqPtr, "
                    f"got {type(value).__name__}"
                )
        for name in ("redirect_valid", "pre_commit_valid", "head_rob_idx_flag", "head_rob_idx_is_former"):
            object.__setattr__(
                self, name, _bit(getattr(self, name), owner="VsqPointerState", name=name)
            )
        object.__setattr__(
            self,
            "head_rob_idx_value",
            _require_width(
                self.head_rob_idx_value,
                owner="VsqPointerState",
                name="head_rob_idx_value",
                width=8,
            ),
        )

    def to_payload(self) -> dict[str, int]:
        payload = {
            "redirectPtr_valid": self.redirect_valid,
            "preCommitPtr_valid": self.pre_commit_valid,
            "headRobIdx_flag": self.head_rob_idx_flag,
            "headRobIdx_value": self.head_rob_idx_value,
            "headRobIdx_isFormer": self.head_rob_idx_is_former,
        }
        payload.update(self.redirect_ptr.to_fields("redirectPtr"))
        payload.update(self.pre_commit_ptr.to_fields("preCommitPtr"))
        payload.update(self.retired_ptr.to_fields("retiredPtr"))
        payload.update(
            self.physical_queue_enq_ptr.to_fields("physicalQueueEnqPtr")
        )
        return payload


@dataclass(frozen=True)
class DownstreamControl(_StrictMapping):
    """Downstream ready/response inputs (persistent until changed)."""

    sbuffer_ready_0: int
    sbuffer_ready_1: int
    dcache_req_ready: int
    dcache_resp_valid: int
    dcache_resp_denied: int
    dcache_resp_corrupt: int
    uncache_req_ready: int
    uncache_id_resp_valid: int
    uncache_id_resp_is2lq: int
    uncache_resp_valid: int
    writeback_ready: int
    sbuffer_ctrl_resp_empty: int

    def __post_init__(self) -> None:
        for name in (
            "sbuffer_ready_0",
            "sbuffer_ready_1",
            "dcache_req_ready",
            "dcache_resp_valid",
            "dcache_resp_denied",
            "dcache_resp_corrupt",
            "uncache_req_ready",
            "uncache_id_resp_valid",
            "uncache_id_resp_is2lq",
            "uncache_resp_valid",
            "writeback_ready",
            "sbuffer_ctrl_resp_empty",
        ):
            object.__setattr__(
                self, name, _bit(getattr(self, name), owner="DownstreamControl", name=name)
            )

    @classmethod
    def all_idle(cls, **overrides: Any) -> "DownstreamControl":
        values = dict(
            sbuffer_ready_0=0,
            sbuffer_ready_1=0,
            dcache_req_ready=0,
            dcache_resp_valid=0,
            dcache_resp_denied=0,
            dcache_resp_corrupt=0,
            uncache_req_ready=0,
            uncache_id_resp_valid=0,
            uncache_id_resp_is2lq=0,
            uncache_resp_valid=0,
            writeback_ready=0,
            sbuffer_ctrl_resp_empty=0,
        )
        unknown = sorted(set(overrides) - set(values))
        if unknown:
            raise TransactionFieldError(cls.__name__, missing=(), unknown=unknown)
        values.update(overrides)
        return cls(**values)

    @classmethod
    def accepting(cls, **overrides: Any) -> "DownstreamControl":
        """Common sink-ready baseline: Sbuffer/WB/DCache/Uncache ready."""
        values = dict(
            sbuffer_ready_0=1,
            sbuffer_ready_1=1,
            dcache_req_ready=1,
            uncache_req_ready=1,
            writeback_ready=1,
            sbuffer_ctrl_resp_empty=1,
        )
        values.update(overrides)
        return cls.all_idle(**values)

    def channel_payloads(self) -> dict[str, dict[str, int]]:
        return {
            "sbuffer_req_0": {"ready": self.sbuffer_ready_0},
            "sbuffer_req_1": {"ready": self.sbuffer_ready_1},
            "dcache": {
                "req_ready": self.dcache_req_ready,
                "resp_valid": self.dcache_resp_valid,
                "resp_denied": self.dcache_resp_denied,
                "resp_corrupt": self.dcache_resp_corrupt,
            },
            "uncache": {
                "req_ready": self.uncache_req_ready,
                "idResp_valid": self.uncache_id_resp_valid,
                "idResp_is2lq": self.uncache_id_resp_is2lq,
                "resp_valid": self.uncache_resp_valid,
            },
            "writeback": {"ready": self.writeback_ready},
            "sbuffer_ctrl": {"resp_empty": self.sbuffer_ctrl_resp_empty},
        }


# ---------------------------------------------------------------------------
# Transaction lifecycle ledger
# ---------------------------------------------------------------------------
OUTPUT_FIRE_CONTRACTS: tuple[tuple[str, str, str], ...] = (
    ("sbuffer_req_0", "valid", "ready"),
    ("sbuffer_req_1", "valid", "ready"),
    ("dcache", "req_valid", "req_ready"),
    ("uncache", "req_valid", "req_ready"),
    ("writeback", "valid", "ready"),
)
FORWARD_LANES = (0, 1, 2)


@dataclass
class TransactionTicket:
    """Mutable lifecycle record for one offered transaction identity."""

    uid: int
    kind: str
    channel: str
    lane: int | None = None
    status: str = "created"
    offered_cycle: int | None = None
    accepted_cycle: int | None = None
    responded_cycle: int | None = None
    completed_cycle: int | None = None
    cancelled_cycle: int | None = None
    cancel_reason: str | None = None
    responses: list[dict[str, Any]] = field(default_factory=list)
    attributes: dict[str, Any] = field(default_factory=dict)

    @property
    def outstanding(self) -> bool:
        return self.status in ("offered", "accepted", "responded")

    def public_view(self) -> dict[str, Any]:
        return {
            "uid": self.uid,
            "kind": self.kind,
            "channel": self.channel,
            "lane": self.lane,
            "status": self.status,
            "offered_cycle": self.offered_cycle,
            "accepted_cycle": self.accepted_cycle,
            "responded_cycle": self.responded_cycle,
            "completed_cycle": self.completed_cycle,
            "cancelled_cycle": self.cancelled_cycle,
            "cancel_reason": self.cancel_reason,
            "responses": [dict(item) for item in self.responses],
            "attributes": dict(self.attributes),
        }


@dataclass(frozen=True)
class TransactionReceipt:
    """Result of offering one transaction at a rising edge."""

    ticket: TransactionTicket
    cycle: int | None
    accepted: bool
    snapshot: Any = None
    reason: str | None = None


@dataclass(frozen=True)
class TransactionBatchReceipt:
    """Result of offering one or more same-cycle transactions."""

    receipts: tuple[TransactionReceipt, ...]
    snapshot: Any = None

    @property
    def tickets(self) -> tuple[TransactionTicket, ...]:
        return tuple(item.ticket for item in self.receipts)

    @property
    def ticket(self) -> TransactionTicket:
        if len(self.receipts) != 1:
            raise TransactionError(
                f"batch has {len(self.receipts)} receipts; use .tickets"
            )
        return self.receipts[0].ticket

    @property
    def accepted(self) -> bool:
        return len(self.receipts) > 0 and all(item.accepted for item in self.receipts)

    def __iter__(self):
        return iter(self.receipts)

    def __len__(self) -> int:
        return len(self.receipts)

    def __getitem__(self, index: int) -> TransactionReceipt:
        return self.receipts[index]


def _snapshot_input_int(snapshot: Any, channel: str, field: str) -> int | None:
    value = snapshot.input(channel, field)
    if not getattr(value, "is_known", True):
        return None
    return int(value.value)


def _snapshot_output_int(snapshot: Any, channel: str, field: str) -> int | None:
    value = snapshot.output(channel, field)
    if not getattr(value, "is_known", True):
        return None
    return int(value.value)


def _snapshot_outputs_payload(snapshot: Any, channel: str) -> dict[str, int | None]:
    result: dict[str, int | None] = {}
    for field_name, value in snapshot.channel(channel).outputs.items():
        result[field_name] = int(value.value) if getattr(value, "is_known", True) else None
    return result


class TransactionLedger:
    """Per-uid offered/accepted/responded/completed/cancelled/outstanding ledger."""

    def __init__(self) -> None:
        self._next_uid = 1
        self._tickets: "OrderedDict[int, TransactionTicket]" = OrderedDict()
        self._events: list[dict[str, Any]] = []
        self._output_fires: list[dict[str, Any]] = []
        self._prev_reset_high = False

    def create(
        self,
        kind: str,
        channel: str,
        *,
        lane: int | None = None,
        attributes: Mapping[str, Any] | None = None,
    ) -> TransactionTicket:
        ticket = TransactionTicket(
            uid=self._next_uid,
            kind=kind,
            channel=channel,
            lane=lane,
            attributes=dict(attributes or {}),
        )
        self._next_uid += 1
        self._tickets[ticket.uid] = ticket
        self._event("transaction_created", uid=ticket.uid, kind=kind, channel=channel, lane=lane)
        return ticket

    def resolve(self, ticket: int | TransactionTicket) -> TransactionTicket:
        uid = ticket.uid if isinstance(ticket, TransactionTicket) else int(ticket)
        try:
            return self._tickets[uid]
        except KeyError as exc:
            raise TransactionError(f"unknown transaction uid {uid}") from exc

    def _event(self, event_kind: str, **fields: Any) -> dict[str, Any]:
        event = {"kind": event_kind}
        event.update(fields)
        self._events.append(event)
        return event

    def mark_offered(self, ticket: int | TransactionTicket, cycle: int) -> None:
        record = self.resolve(ticket)
        record.offered_cycle = int(cycle)
        record.status = "offered"
        self._event("transaction_offered", uid=record.uid, kind=record.kind, cycle=cycle)

    def mark_accepted(
        self,
        ticket: int | TransactionTicket,
        cycle: int,
        *,
        detail: str | None = None,
    ) -> None:
        record = self.resolve(ticket)
        if record.status == "cancelled" or record.status == "completed":
            raise TransactionSequenceError(
                f"cannot accept terminal transaction uid={record.uid} status={record.status}"
            )
        record.accepted_cycle = int(cycle)
        record.status = "accepted"
        if detail is not None:
            record.attributes["accept_detail"] = detail
        self._event(
            "transaction_accepted",
            uid=record.uid,
            kind=record.kind,
            cycle=cycle,
            detail=detail,
        )

    def mark_response(
        self,
        ticket: int | TransactionTicket,
        cycle: int,
        response_kind: str,
        payload: Mapping[str, Any] | None = None,
    ) -> None:
        record = self.resolve(ticket)
        if record.status in ("cancelled", "completed"):
            return
        record.responded_cycle = int(cycle)
        if record.status in ("accepted",):
            record.status = "responded"
        record.responses.append(
            {"cycle": int(cycle), "kind": response_kind, "payload": dict(payload or {})}
        )
        self._event(
            "transaction_response",
            uid=record.uid,
            kind=record.kind,
            cycle=cycle,
            response_kind=response_kind,
        )

    def mark_completed(
        self,
        ticket: int | TransactionTicket,
        cycle: int,
        *,
        reason: str | None = None,
        payload: Mapping[str, Any] | None = None,
    ) -> None:
        record = self.resolve(ticket)
        if record.status in ("cancelled", "completed"):
            return
        if record.accepted_cycle is None:
            raise TransactionSequenceError(
                f"cannot complete uid={record.uid} before acceptance (status={record.status})"
            )
        record.completed_cycle = int(cycle)
        record.status = "completed"
        if reason is not None:
            record.attributes["complete_reason"] = reason
        if payload is not None:
            record.attributes["complete_payload"] = dict(payload)
        self._event(
            "transaction_completed",
            uid=record.uid,
            kind=record.kind,
            cycle=cycle,
            reason=reason,
        )

    def mark_cancelled(
        self,
        ticket: int | TransactionTicket,
        cycle: int,
        reason: str,
    ) -> None:
        record = self.resolve(ticket)
        if record.status in ("cancelled", "completed"):
            return
        record.cancelled_cycle = int(cycle)
        record.cancel_reason = reason
        record.status = "cancelled"
        self._event(
            "transaction_cancelled",
            uid=record.uid,
            kind=record.kind,
            cycle=cycle,
            reason=reason,
        )

    def cancel_all_outstanding(self, cycle: int, reason: str) -> None:
        for record in tuple(self._tickets.values()):
            if record.outstanding:
                self.mark_cancelled(record, cycle, reason)

    def outstanding(self) -> tuple[TransactionTicket, ...]:
        return tuple(ticket for ticket in self._tickets.values() if ticket.outstanding)

    def tickets(self) -> tuple[TransactionTicket, ...]:
        return tuple(self._tickets.values())

    def events(self) -> tuple[dict[str, Any], ...]:
        return tuple(self._events)

    @property
    def output_fires(self) -> tuple[dict[str, Any], ...]:
        return tuple(self._output_fires)

    def observe_snapshot(self, cycle: int, snapshot: Any) -> None:
        """Update lifecycle facts from one immutable rising-edge snapshot."""
        reset = _snapshot_input_int(snapshot, "reset", "reset")
        if reset == 1:
            if not self._prev_reset_high:
                self.cancel_all_outstanding(cycle, "reset")
                self._event("reset_observed", cycle=cycle)
            self._prev_reset_high = True
        elif reset == 0:
            self._prev_reset_high = False

        for channel, valid_field, ready_field in OUTPUT_FIRE_CONTRACTS:
            valid = _snapshot_output_int(snapshot, channel, valid_field)
            ready = None
            if valid == 1:
                # ready is an input field of the same channel for all contracts.
                try:
                    ready = _snapshot_input_int(snapshot, channel, ready_field)
                except KeyError:
                    ready = None
            if valid == 1 and ready == 1:
                fire = {
                    "cycle": cycle,
                    "channel": channel,
                    "payload": _snapshot_outputs_payload(snapshot, channel),
                }
                self._output_fires.append(fire)
                self._event("output_fire", cycle=cycle, channel=channel)

        for lane in FORWARD_LANES:
            channel = f"forward_{lane}"
            response_valid = _snapshot_output_int(snapshot, channel, "s2Resp_valid")
            if response_valid != 1:
                continue
            summary = {
                "valid": response_valid,
                "forwardInvalid": _snapshot_output_int(snapshot, channel, "s2Resp_forwardInvalid"),
                "matchInvalid": _snapshot_output_int(snapshot, channel, "s2Resp_matchInvalid"),
                "addrInvalid_valid": _snapshot_output_int(
                    snapshot, channel, "s2Resp_addrInvalid_valid"
                ),
                "dataInvalid_valid": _snapshot_output_int(
                    snapshot, channel, "s2Resp_dataInvalid_valid"
                ),
            }
            matched = None
            for record in self._tickets.values():
                if (
                    record.kind == "forward_query"
                    and record.lane == lane
                    and record.accepted_cycle is not None
                    and record.accepted_cycle + 2 == cycle
                    and record.outstanding
                ):
                    matched = record
                    break
            if matched is not None:
                self.mark_response(matched, cycle, "forward_s2resp", summary)
                self.mark_completed(matched, cycle, reason="forward_s2resp")
            self._event(
                "forward_response",
                cycle=cycle,
                lane=lane,
                uid=matched.uid if matched is not None else None,
            )

    def summary(self) -> dict[str, Any]:
        tickets = tuple(self._tickets.values())
        counts = {
            "created": len(tickets),
            "offered": sum(1 for item in tickets if item.offered_cycle is not None),
            "accepted": sum(1 for item in tickets if item.accepted_cycle is not None),
            "responded": sum(1 for item in tickets if item.responded_cycle is not None),
            "completed": sum(1 for item in tickets if item.status == "completed"),
            "cancelled": sum(1 for item in tickets if item.status == "cancelled"),
            "outstanding": sum(1 for item in tickets if item.outstanding),
        }
        return {
            "counts": counts,
            "tickets": [item.public_view() for item in tickets],
            "outstanding": [item.public_view() for item in tickets if item.outstanding],
            "output_fires": [dict(item) for item in self._output_fires],
            "events": len(self._events),
        }


# ---------------------------------------------------------------------------
# Minimal legal transactions and independent criteria
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class MinimalStoreCase:
    """Canonical minimal legal cacheable store at one physical slot."""

    address: StoreAddressTxn
    attributes: StoreAddressAttrTxn
    data: StoreDataTxn
    vsq: VsqPointerState
    downstream: DownstreamControl


@dataclass(frozen=True)
class MinimalForwardCase:
    """Canonical minimal legal forward query and next-cycle S1 continuation."""

    query: ForwardQueryTxn
    stage1: ForwardStage1Txn


def minimal_legal_store(
    *,
    lane: int = 0,
    slot: int = 0,
    vaddr: int = 0x1000,
    paddr: int = 0x81000,
    size: int = 3,
    data: int = 0x0123456789ABCDEF_FEDCBA9876543210,
    fu_op_type: int = 0,
    rob_idx_flag: int = 0,
    rob_idx_value: int = 0,
) -> MinimalStoreCase:
    """Return the minimal legal store transaction set for basic API tests.

    Defaults: lane 0, slot 0, VA 0x1000, PA 0x81000, 8-byte aligned normal
    store, cacheable S2 attributes, no exception/unalign/TLB miss, one
    allocated/retired virtual entry permitting commit of slot 0, and sink-ready
    downstream controls.  All values are candidate legal-domain inputs from
    PSQ-WRITE/STAGE/PERMIT/BYTE specs; no DUT output is read.
    """
    if slot < 0 or slot > 62:
        raise OracleDomainError(
            "minimal_legal_store supports slots 0..62 so the one-entry next "
            "pointer keeps zero flags; supply explicit VsqPointerState otherwise"
        )
    if (paddr & 0xFFF) != (vaddr & 0xFFF):
        raise LegalDomainError(
            "minimal store requires paddr[11:0] == vaddr[11:0] "
            "(PSQ data entry stores paddrHigh with vaddr page offset)"
        )
    offset = vaddr & 0xF
    nbytes = SIZE_TO_BYTES.get(int(size)) if isinstance(size, int) else None
    if nbytes is None:
        raise LegalDomainError(f"minimal store size={size!r} is outside 0..4")
    if offset + nbytes > 16:
        raise OracleDomainError(
            "minimal_legal_store is aligned/non-cross16B; use explicit "
            "cross16Byte transactions and split oracle for this request"
        )
    address = StoreAddressTxn(
        lane=lane,
        sq_idx=slot,
        fu_op_type=fu_op_type,
        tlb_miss=0,
        vaddr=vaddr,
        paddr=paddr,
        size=size,
        is_hyper=0,
        is_unalign=0,
        cross16_byte=0,
        is_last_request=1,
    )
    attributes = StoreAddressAttrTxn(
        lane=lane,
        nc=0,
        mmio=0,
        mem_back_type_mm=1,
        has_exception=0,
        is_last_request=1,
    )
    data_txn = StoreDataTxn(
        lane=lane,
        sq_idx=slot,
        fu_op_type=fu_op_type,
        data=data,
    )
    next_value = (slot + 1) & 0x3F
    next_ptr = SqPtr(first_flag=0, second_flag=0, value=next_value)
    vsq = VsqPointerState(
        redirect_ptr=SqPtr(0, 0, 0),
        redirect_valid=0,
        pre_commit_ptr=next_ptr,
        pre_commit_valid=1,
        retired_ptr=next_ptr,
        physical_queue_enq_ptr=next_ptr,
        head_rob_idx_flag=rob_idx_flag,
        head_rob_idx_value=rob_idx_value,
        head_rob_idx_is_former=0,
    )
    return MinimalStoreCase(
        address=address,
        attributes=attributes,
        data=data_txn,
        vsq=vsq,
        downstream=DownstreamControl.accepting(),
    )


def minimal_forward_query(
    *,
    lane: int = 0,
    slot: int = 0,
    vaddr: int = 0x1000,
    size: int = 3,
    paddr: int = 0x81000,
    load_wait_bit: int = 0,
    load_wait_strict: int = 0,
    wait_slot: int | None = None,
    kill: int = 0,
) -> MinimalForwardCase:
    """Return a minimal legal forward query + S1 continuation pair."""
    sq_ptr = SqPtr(0, 0, slot)
    wait_ptr = SqPtr(0, 0, slot if wait_slot is None else wait_slot)
    query = ForwardQueryTxn(
        lane=lane,
        vaddr=vaddr,
        sq_idx=sq_ptr,
        size=size,
        load_wait_bit=load_wait_bit,
        load_wait_strict=load_wait_strict,
        wait_sq_idx=wait_ptr,
    )
    stage1 = ForwardStage1Txn(lane=lane, paddr=paddr, kill=kill)
    return MinimalForwardCase(query=query, stage1=stage1)


def expected_addr_valid_bit(
    sta: StoreAddressTxn, *, cancelled: bool = False
) -> int:
    """Independent PSQ-WRITE-001 property for the addrValid state update.

    A legal reset/current-generation slot sets addrValid only when the STA is
    the last request, has no TLB miss, and is not cancelled.
    """
    if cancelled:
        return 0
    return int(sta.is_last_request == 1 and sta.tlb_miss == 0)


def expected_data_valid_bit(std: StoreDataTxn) -> int:
    """Independent PSQ-WRITE-002 property: a legal STD valid edge sets dataValid.

    cbo.zero still writes valid data (forced zero); fuOpType classification is
    outside this minimal predicate because its encoding table is not confirmed.
    """
    return 1


def expected_reset_idle_fields() -> dict[str, dict[str, int]]:
    """Public output fields expected at a legal active reset (PSQ-RESET-001)."""
    return {
        "queue_status": {"empty": 1},
        "sq_deq": {"valid": 0},
        "sbuffer_req_0": {"valid": 0},
        "sbuffer_req_1": {"valid": 0},
        "dcache": {"req_valid": 0},
        "uncache": {"req_valid": 0},
        "writeback": {"valid": 0},
    }


def expected_forward_no_match_fields() -> dict[str, int]:
    """Fixed-answer response fields for a legal in-range forward query with no match.

    Preconditions: loadWaitBit=0, loadWaitStrict=0, legal in-range sqIdx, and
    no stored matching entry in the queried age window (PSQ-FORWARD-001/003).
    s2Resp_valid appears at the contract two-cycle latency; all byte/invalid
    fields are zero when no match exists and no wait is requested.
    """
    # Invalid-pointer *payload* bits are only meaningful when their valid bit is
    # 1 (PSQ-IFACE-001); on a no-match response the valid bits are 0 and the
    # payload bits are deliberately not constrained here.
    fields = {
        "s2Resp_valid": 1,
        "s2Resp_forwardInvalid": 0,
        "s2Resp_matchInvalid": 0,
        "s2Resp_addrInvalid_valid": 0,
        "s2Resp_dataInvalid_valid": 0,
    }
    for index in range(16):
        fields[f"s2Resp_forwardMask_{index}"] = 0
        fields[f"s2Resp_forwardData_{index}"] = 0
    return fields


def expected_raw_input_bytes(
    std: StoreDataTxn, *, count: int | None = None
) -> dict[int, int]:
    """Independent raw-byte map from the driven 128-bit STD input (low to high)."""
    number = 16 if count is None else int(count)
    if number < 1 or number > 16:
        raise IllegalValueError(f"byte count {number} is outside 1..16")
    raw = std.data_bytes()
    return {index: raw[index] for index in range(number)}


def expected_aligned_store_sbuffer_fields(
    sta: StoreAddressTxn, std: StoreDataTxn
) -> dict[str, Any]:
    """Independent PSQ-BYTE-001 / PSQ-DEQ-001 minimal aligned store expectation.

    Scope: a single 16-byte-aligned (vaddr[3:0] == 0), non-cross16B cacheable
    store to the same slot for STA and STD.  Returns the expected low-byte mask,
    addr (paddrHigh concatenated with vaddr[11:0]), wline=0, raw input data, and
    the active byte values at aligned offsets 0..size_bytes-1.
    """
    if sta.sq_idx != std.sq_idx:
        raise LegalDomainError(
            f"STA slot {sta.sq_idx} and STD slot {std.sq_idx} must match"
        )
    if (sta.vaddr & 0xF) != 0:
        raise OracleDomainError(
            "expected_aligned_store_sbuffer_fields requires vaddr[3:0] == 0; "
            "non-zero offset needs the rotated byte oracle of a later stage"
        )
    if sta.cross16_effective:
        raise OracleDomainError(
            "cross16B store requires the split-request oracle, not the aligned criterion"
        )
    nbytes = sta.size_bytes
    mask = (1 << nbytes) - 1
    addr = (sta.paddr & ~0xFFF) | (sta.vaddr & 0xFFF)
    raw = std.data_bytes()
    return {
        "mask": mask,
        "data": std.data,
        "active_byte_values": {index: raw[index] for index in range(nbytes)},
        "addr": addr,
        "wline": 0,
    }


def expected_single_slot_release_fields(slot: int = 0) -> dict[str, int]:
    """Independent PSQ-DEQ-001 completion fields for one accepted aligned store.

    One Sbuffer accept produces one sq release credit; on the release cycle
    io_sqDeq valid=1 and bits=1, and io_sqDeqPtr advances by one slot.
    Timing is the contract registered phase from PSQ-DEQ-001.
    """
    if slot < 0 or slot > 62:
        raise IllegalValueError(
            f"slot {slot} is outside 0..62 (one-slot advance keeps zero flags)"
        )
    return {
        "valid": 1,
        "bits": 1,
        "ptr_first_flag": 0,
        "ptr_second_flag": 0,
        "ptr_value": (slot + 1) & 0x3F,
    }
