"""Transaction-level API records, validation, ledger and minimal oracle.

The real LoadQueueReplay DUT exposes only scalar pins.  Tests must describe
transactions (allocation, enqueue/feedback, replay response, completion) instead
of writing pins or stepping an Execution directly.  This module owns the strict
transaction records, their legal-domain checks, the independent offered /
accepted / responded / completed / cancelled / outstanding ledger and the
minimal independent expected payload used by basic API tests.

All transaction records reject unknown or missing fields; values are checked
against the exported port widths and the legal domain from the design and
verification specifications.  No missing field is silently zero-filled.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from types import MappingProxyType
from typing import Any, ClassVar, Mapping, Sequence

# ---------------------------------------------------------------------------
# Constants and legal domains
# ---------------------------------------------------------------------------

LOAD_QUEUE_REPLAY_SIZE = 36
LOAD_PIPELINE_WIDTH = 3
LQ_ENTRIES = 120
SQ_ENTRIES = 64

CAUSE_UNCACHE = 0
CAUSE_SMF = 1
CAUSE_MA = 2
CAUSE_TM = 3
CAUSE_FF = 4
CAUSE_DR = 5
CAUSE_DM = 6
CAUSE_WF = 7
CAUSE_BC = 8
CAUSE_RAR = 9
CAUSE_RAW = 10
CAUSE_NK = 11
CAUSE_MF = 12

CAUSE_NAMES: Mapping[str, int] = MappingProxyType({
    "C_UNCACHE": CAUSE_UNCACHE,
    "C_SMF": CAUSE_SMF,
    "C_MA": CAUSE_MA,
    "C_TM": CAUSE_TM,
    "C_FF": CAUSE_FF,
    "C_DR": CAUSE_DR,
    "C_DM": CAUSE_DM,
    "C_WF": CAUSE_WF,
    "C_BC": CAUSE_BC,
    "C_RAR": CAUSE_RAR,
    "C_RAW": CAUSE_RAW,
    "C_NK": CAUSE_NK,
    "C_MF": CAUSE_MF,
})
CAUSE_NAME_BY_CODE: Mapping[int, str] = MappingProxyType(
    {code: name for name, code in CAUSE_NAMES.items()}
)
LEGAL_CAUSE_CODES = tuple(range(0, 12))

REPLAY_PAYLOAD_FIELDS: tuple[str, ...] = (
    "entrance",
    "accessType_instrType",
    "uop_exceptionVec_23",
    "uop_exceptionVec_19",
    "uop_exceptionVec_15",
    "uop_exceptionVec_7",
    "uop_exceptionVec_6",
    "uop_isRVC",
    "uop_ftqPtr_flag",
    "uop_ftqPtr_value",
    "uop_ftqOffset",
    "uop_fuOpType",
    "uop_rfWen",
    "uop_fpWen",
    "uop_vecWen",
    "uop_v0Wen",
    "uop_pdest",
    "uop_robIdx_flag",
    "uop_robIdx_value",
    "uop_robIdx_isFormer",
    "uop_storeSetHit",
    "uop_waitSqIdx_first_flag",
    "uop_waitSqIdx_second_flag",
    "uop_waitSqIdx_value",
    "uop_loadWaitBit",
    "uop_loadWaitStrict",
    "uop_lqIdx_flag",
    "uop_lqIdx_value",
    "uop_sqIdx_first_flag",
    "uop_sqIdx_second_flag",
    "uop_sqIdx_value",
    "vaddr",
    "fullva",
    "size",
    "mask",
    "mshrId",
    "replayQueueIdx",
    "forwardDChannel",
    "uncacheReplay",
    "ncReplay",
)


class TransactionError(ValueError):
    """Base error for transaction API field/domain/sequence misuse."""


class TransactionFieldError(TransactionError):
    """Unknown, missing, wrong-type or out-of-width transaction field."""


class TransactionDomainError(TransactionError):
    """A value that is outside the declared legal producer domain."""


class TransactionSequenceError(RuntimeError):
    """A transaction request violates the legal lifecycle order."""


class TransactionTimeoutError(AssertionError):
    """No replay response arrived inside the bounded observation window."""


class TransactionProtocolError(AssertionError):
    """Observed pin behavior disagrees with the transaction contract/ledger."""


# ---------------------------------------------------------------------------
# Strict field validation
# ---------------------------------------------------------------------------

def _as_int(name: str, value: Any, width: int, *, minimum: int = 0,
            maximum: int | None = None) -> int:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int):
        raise TransactionFieldError(
            f"{name} must be int, got {type(value).__name__}"
        )
    upper = (1 << width) - 1 if maximum is None else maximum
    if value < minimum or value > upper:
        raise TransactionDomainError(
            f"{name} out of legal range: value={value}, allowed=[{minimum}, {upper}]"
        )
    return int(value)


def _bit(name: str, value: Any) -> int:
    return _as_int(name, value, 1)


def _plain(value: Any) -> Any:
    if isinstance(value, StrictTxn):
        return value.as_dict()
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    return value


def strict_from_mapping(cls, mapping: Mapping[str, Any]):
    if not isinstance(mapping, Mapping):
        raise TransactionFieldError(
            f"{cls.__name__} expects a mapping, got {type(mapping).__name__}"
        )
    names = {item.name for item in fields(cls)}
    missing = sorted(names - set(mapping))
    unknown = sorted(set(mapping) - names)
    if missing or unknown:
        raise TransactionFieldError(
            f"{cls.__name__} field mismatch: missing={missing}, unknown={unknown}"
        )
    return cls(**{name: mapping[name] for name in names})


def coerce_record(value: Any, cls):
    if isinstance(value, cls):
        return value
    if isinstance(value, Mapping):
        return strict_from_mapping(cls, value)
    raise TransactionFieldError(
        f"expected {cls.__name__} or mapping, got {type(value).__name__}"
    )


def _coerce_nested(value: Any, cls, field_name: str):
    if isinstance(value, cls):
        return value
    if isinstance(value, Mapping):
        return strict_from_mapping(cls, value)
    raise TransactionFieldError(
        f"{field_name} must be {cls.__name__} or mapping, got {type(value).__name__}"
    )


class StrictTxn:
    """Mixin for strict mapping construction and plain serialization."""

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any]):
        return strict_from_mapping(cls, mapping)

    def as_dict(self) -> dict[str, Any]:
        return {item.name: _plain(getattr(self, item.name)) for item in fields(self)}


# ---------------------------------------------------------------------------
# Pointer and payload records
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RobPtr(StrictTxn):
    flag: int
    value: int
    is_former: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "flag", _bit("RobPtr.flag", self.flag))
        object.__setattr__(self, "value", _as_int("RobPtr.value", self.value, 8))
        object.__setattr__(self, "is_former", _bit("RobPtr.is_former", self.is_former))

    @property
    def slot_key(self) -> tuple[int, int]:
        return (self.flag, self.value)


@dataclass(frozen=True)
class LqPtr(StrictTxn):
    flag: int
    value: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "flag", _bit("LqPtr.flag", self.flag))
        object.__setattr__(
            self,
            "value",
            _as_int(
                "LqPtr.value",
                self.value,
                7,
                maximum=LQ_ENTRIES - 1,
            ),
        )


@dataclass(frozen=True)
class SqPtr(StrictTxn):
    first_flag: int
    second_flag: int
    value: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "first_flag", _bit("SqPtr.first_flag", self.first_flag))
        object.__setattr__(
            self, "second_flag", _bit("SqPtr.second_flag", self.second_flag)
        )
        object.__setattr__(
            self,
            "value",
            _as_int("SqPtr.value", self.value, 6, maximum=SQ_ENTRIES - 1),
        )


def _normalize_cause(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, str):
        key = value.strip().upper()
        if key not in CAUSE_NAMES:
            raise TransactionFieldError(
                f"unknown cause name {value!r}; expected one of {sorted(CAUSE_NAMES)}"
            )
        value = CAUSE_NAMES[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionFieldError(
            f"cause must be int, cause name or None, got {type(value).__name__}"
        )
    if value == CAUSE_MF:
        raise TransactionDomainError(
            "cause C_MF(12) is out of the legal producer domain"
        )
    if value < 0 or value > CAUSE_NK:
        raise TransactionDomainError(
            f"cause out of legal range: value={value}, allowed=[0, 11] single-hot"
        )
    return int(value)


@dataclass(frozen=True)
class UopPayload(StrictTxn):
    exception_vec_23: int
    exception_vec_19: int
    exception_vec_15: int
    exception_vec_7: int
    exception_vec_6: int
    is_rvc: int
    ftq_ptr_flag: int
    ftq_ptr_value: int
    ftq_offset: int
    fu_op_type: int
    rf_wen: int
    fp_wen: int
    vec_wen: int
    v0_wen: int
    pdest: int
    store_set_hit: int
    wait_sq_idx: SqPtr
    load_wait_bit: int
    load_wait_strict: int
    sq_idx: SqPtr

    def __post_init__(self) -> None:
        for name in (
            "exception_vec_23",
            "exception_vec_19",
            "exception_vec_15",
            "exception_vec_7",
            "exception_vec_6",
            "is_rvc",
            "ftq_ptr_flag",
            "rf_wen",
            "fp_wen",
            "vec_wen",
            "v0_wen",
            "store_set_hit",
            "load_wait_bit",
            "load_wait_strict",
        ):
            object.__setattr__(self, name, _bit(f"UopPayload.{name}", getattr(self, name)))
        object.__setattr__(
            self,
            "ftq_ptr_value",
            _as_int("UopPayload.ftq_ptr_value", self.ftq_ptr_value, 6),
        )
        object.__setattr__(
            self, "ftq_offset", _as_int("UopPayload.ftq_offset", self.ftq_offset, 5)
        )
        object.__setattr__(
            self, "fu_op_type", _as_int("UopPayload.fu_op_type", self.fu_op_type, 12)
        )
        object.__setattr__(
            self, "pdest", _as_int("UopPayload.pdest", self.pdest, 8)
        )
        object.__setattr__(
            self,
            "wait_sq_idx",
            _coerce_nested(self.wait_sq_idx, SqPtr, "UopPayload.wait_sq_idx"),
        )
        object.__setattr__(
            self,
            "sq_idx",
            _coerce_nested(self.sq_idx, SqPtr, "UopPayload.sq_idx"),
        )


@dataclass(frozen=True)
class RepInfo(StrictTxn):
    mshr_id: int
    data_inv_sq_idx: SqPtr
    addr_inv_sq_idx: SqPtr
    last_beat: int
    need_rep: int
    cause: int | None
    tlb_id: int
    tlb_full: int
    rep_from_unalign_head: int

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "mshr_id", _as_int("RepInfo.mshr_id", self.mshr_id, 4)
        )
        object.__setattr__(
            self,
            "data_inv_sq_idx",
            _coerce_nested(
                self.data_inv_sq_idx, SqPtr, "RepInfo.data_inv_sq_idx"
            ),
        )
        object.__setattr__(
            self,
            "addr_inv_sq_idx",
            _coerce_nested(
                self.addr_inv_sq_idx, SqPtr, "RepInfo.addr_inv_sq_idx"
            ),
        )
        object.__setattr__(
            self, "last_beat", _bit("RepInfo.last_beat", self.last_beat)
        )
        need_rep = _bit("RepInfo.need_rep", self.need_rep)
        cause = _normalize_cause(self.cause)
        if need_rep == 1 and cause is None:
            raise TransactionDomainError(
                "need_rep=1 requires a single-hot legal cause 0..11 "
                "(acceptResult requires need_rep == cause.orR)"
            )
        if need_rep == 0 and cause is not None:
            raise TransactionDomainError(
                "need_rep=0 completion feedback requires all-zero cause bits "
                "(cause=None; acceptResult requires need_rep == cause.orR)"
            )
        object.__setattr__(self, "need_rep", need_rep)
        object.__setattr__(self, "cause", cause)
        object.__setattr__(self, "tlb_id", _as_int("RepInfo.tlb_id", self.tlb_id, 4))
        object.__setattr__(self, "tlb_full", _bit("RepInfo.tlb_full", self.tlb_full))
        object.__setattr__(
            self,
            "rep_from_unalign_head",
            _bit("RepInfo.rep_from_unalign_head", self.rep_from_unalign_head),
        )


@dataclass(frozen=True)
class AllocRequest(StrictTxn):
    lane: int
    valid: int
    rob_idx: RobPtr
    lq_idx: LqPtr

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "lane",
            _as_int("AllocRequest.lane", self.lane, 2, maximum=LOAD_PIPELINE_WIDTH - 1),
        )
        object.__setattr__(self, "valid", _bit("AllocRequest.valid", self.valid))
        object.__setattr__(
            self,
            "rob_idx",
            _coerce_nested(self.rob_idx, RobPtr, "AllocRequest.rob_idx"),
        )
        object.__setattr__(
            self,
            "lq_idx",
            _coerce_nested(self.lq_idx, LqPtr, "AllocRequest.lq_idx"),
        )


@dataclass(frozen=True)
class EnqRequest(StrictTxn):
    lane: int
    valid: int
    sched_index: int
    rob_idx: RobPtr
    lq_idx: LqPtr
    is_load_replay: int
    uop: UopPayload
    vaddr: int
    mask: int
    nc: int
    special_mode_request: int
    isvec: int
    aligned_type: int
    handled_by_mshr: int
    rep_info: RepInfo

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "lane",
            _as_int("EnqRequest.lane", self.lane, 2, maximum=LOAD_PIPELINE_WIDTH - 1),
        )
        object.__setattr__(self, "valid", _bit("EnqRequest.valid", self.valid))
        object.__setattr__(
            self,
            "sched_index",
            _as_int(
                "EnqRequest.sched_index",
                self.sched_index,
                6,
                maximum=LOAD_QUEUE_REPLAY_SIZE - 1,
            ),
        )
        object.__setattr__(
            self,
            "rob_idx",
            _coerce_nested(self.rob_idx, RobPtr, "EnqRequest.rob_idx"),
        )
        object.__setattr__(
            self,
            "lq_idx",
            _coerce_nested(self.lq_idx, LqPtr, "EnqRequest.lq_idx"),
        )
        object.__setattr__(
            self,
            "is_load_replay",
            _bit("EnqRequest.is_load_replay", self.is_load_replay),
        )
        object.__setattr__(
            self, "uop", _coerce_nested(self.uop, UopPayload, "EnqRequest.uop")
        )
        object.__setattr__(
            self, "vaddr", _as_int("EnqRequest.vaddr", self.vaddr, 50)
        )
        object.__setattr__(self, "mask", _as_int("EnqRequest.mask", self.mask, 16))
        object.__setattr__(self, "nc", _bit("EnqRequest.nc", self.nc))
        object.__setattr__(
            self,
            "special_mode_request",
            _bit("EnqRequest.special_mode_request", self.special_mode_request),
        )
        object.__setattr__(self, "isvec", _bit("EnqRequest.isvec", self.isvec))
        object.__setattr__(
            self,
            "aligned_type",
            _as_int("EnqRequest.aligned_type", self.aligned_type, 3),
        )
        object.__setattr__(
            self,
            "handled_by_mshr",
            _bit("EnqRequest.handled_by_mshr", self.handled_by_mshr),
        )
        object.__setattr__(
            self,
            "rep_info",
            _coerce_nested(self.rep_info, RepInfo, "EnqRequest.rep_info"),
        )
        if self.valid and not self.is_load_replay and self.rep_info.need_rep != 1:
            raise TransactionDomainError(
                "first enqueue (is_load_replay=0) requires need_rep=1; "
                "need_rep=0 is only legal as a completion feedback "
                "(is_load_replay=1)"
            )


# ---------------------------------------------------------------------------
# Identity and response records
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Uid:
    rob_flag: int
    rob_value: int
    lq_flag: int
    lq_value: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "rob_flag", _bit("Uid.rob_flag", self.rob_flag))
        object.__setattr__(
            self, "rob_value", _as_int("Uid.rob_value", self.rob_value, 8)
        )
        object.__setattr__(self, "lq_flag", _bit("Uid.lq_flag", self.lq_flag))
        object.__setattr__(
            self,
            "lq_value",
            _as_int("Uid.lq_value", self.lq_value, 7, maximum=LQ_ENTRIES - 1),
        )

    @classmethod
    def from_ptrs(cls, rob_idx: RobPtr, lq_idx: LqPtr) -> "Uid":
        return cls(
            rob_flag=rob_idx.flag,
            rob_value=rob_idx.value,
            lq_flag=lq_idx.flag,
            lq_value=lq_idx.value,
        )


@dataclass(frozen=True)
class ReplayResponse:
    cycle: int
    lane: int
    replay_queue_idx: int
    uid: Uid | None
    payload: Mapping[str, int]

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "payload", MappingProxyType({str(k): int(v) for k, v in self.payload.items()})
        )

    def field(self, name: str) -> int:
        return self.payload[name]

    def as_dict(self) -> dict[str, Any]:
        return {
            "cycle": self.cycle,
            "lane": self.lane,
            "replay_queue_idx": self.replay_queue_idx,
            "uid": None if self.uid is None else {
                "rob_flag": self.uid.rob_flag,
                "rob_value": self.uid.rob_value,
                "lq_flag": self.uid.lq_flag,
                "lq_value": self.uid.lq_value,
            },
            "payload": dict(self.payload),
        }


@dataclass(frozen=True)
class AllocEvent:
    cycle: int
    lane: int
    offered: bool
    accepted: bool
    slot: int | None
    uid: Uid | None
    request: AllocRequest | None = None


@dataclass(frozen=True)
class EnqEvent:
    cycle: int
    lane: int
    offered: bool
    accepted: bool
    slot: int
    uid: Uid
    kind: str
    request: EnqRequest | None = None
    reason: str = ""


@dataclass(frozen=True)
class CycleOutcome:
    cycle: int
    sample: Any
    alloc_events: tuple[AllocEvent, ...] = ()
    enq_events: tuple[EnqEvent, ...] = ()
    responses: tuple[ReplayResponse, ...] = ()


@dataclass(frozen=True)
class AllocOutcome:
    cycle: int
    sample: Any
    events: tuple[AllocEvent, ...]
    responses: tuple[ReplayResponse, ...] = ()

    def event(self, lane: int) -> AllocEvent:
        for item in self.events:
            if item.lane == lane:
                return item
        raise KeyError(f"no alloc event for lane {lane}")

    def slot(self, lane: int) -> int:
        slot = self.event(lane).slot
        if slot is None:
            raise TransactionSequenceError(f"alloc lane {lane} was not accepted")
        return slot

    def accepted(self, lane: int) -> bool:
        return self.event(lane).accepted


@dataclass(frozen=True)
class EnqOutcome:
    cycle: int
    sample: Any
    events: tuple[EnqEvent, ...]
    responses: tuple[ReplayResponse, ...] = ()

    def event(self, lane: int) -> EnqEvent:
        for item in self.events:
            if item.lane == lane:
                return item
        raise KeyError(f"no enq event for lane {lane}")

    def accepted(self, lane: int) -> bool:
        return self.event(lane).accepted

    @property
    def single_event(self) -> EnqEvent:
        if len(self.events) != 1:
            raise TransactionSequenceError(
                f"expected one enq event, got {len(self.events)}"
            )
        return self.events[0]


# ---------------------------------------------------------------------------
# Independent minimal expected payload
# ---------------------------------------------------------------------------

def scalar_mask(vaddr: int, size: int) -> int:
    """Independent scalar mask rule: low 16-byte window from vaddr/size."""
    size_class = int(size) & 0x3
    base = (1 << (1 << size_class)) - 1
    return ((base << (int(vaddr) & 0xF)) & 0xFFFF)


def expected_replay_payload(
    enq: EnqRequest,
    slot: int,
    *,
    stored_mshr_id: int = 0,
) -> dict[str, int]:
    """Derive expected exported replay payload from an accepted enqueue record.

    The record is the independent input history; this function never reads DUT
    outputs or DUT internal state.  The scalar size/mask and entrance/flags rules
    follow the verification contract (inferred from the exported interface).
    """
    if enq.rep_info.need_rep != 1 or enq.rep_info.cause is None:
        raise TransactionDomainError(
            "expected replay payload requires a need_rep=1 enqueue record"
        )
    if slot != enq.sched_index:
        raise TransactionDomainError(
            f"slot {slot} does not match enqueue sched_index {enq.sched_index}"
        )
    cause = enq.rep_info.cause
    uop = enq.uop
    if enq.isvec:
        instr_type = 2
        size = enq.aligned_type
        mask = enq.mask
    else:
        instr_type = 1
        size = (uop.fu_op_type >> 1) & 0x7
        mask = scalar_mask(enq.vaddr, size)
    mshr = enq.rep_info.mshr_id if enq.handled_by_mshr else stored_mshr_id
    return {
        "entrance": 0x02 if cause in (CAUSE_DM, CAUSE_UNCACHE) else 0x08,
        "accessType_instrType": instr_type,
        "uop_exceptionVec_23": 0,
        "uop_exceptionVec_19": 0,
        "uop_exceptionVec_15": 0,
        "uop_exceptionVec_7": 0,
        "uop_exceptionVec_6": 0,
        "uop_isRVC": uop.is_rvc,
        "uop_ftqPtr_flag": uop.ftq_ptr_flag,
        "uop_ftqPtr_value": uop.ftq_ptr_value,
        "uop_ftqOffset": uop.ftq_offset,
        "uop_fuOpType": uop.fu_op_type,
        "uop_rfWen": uop.rf_wen,
        "uop_fpWen": uop.fp_wen,
        "uop_vecWen": uop.vec_wen,
        "uop_v0Wen": uop.v0_wen,
        "uop_pdest": uop.pdest,
        "uop_robIdx_flag": enq.rob_idx.flag,
        "uop_robIdx_value": enq.rob_idx.value,
        "uop_robIdx_isFormer": enq.rob_idx.is_former,
        "uop_storeSetHit": uop.store_set_hit,
        "uop_waitSqIdx_first_flag": uop.wait_sq_idx.first_flag,
        "uop_waitSqIdx_second_flag": uop.wait_sq_idx.second_flag,
        "uop_waitSqIdx_value": uop.wait_sq_idx.value,
        "uop_loadWaitBit": uop.load_wait_bit,
        "uop_loadWaitStrict": uop.load_wait_strict,
        "uop_lqIdx_flag": enq.lq_idx.flag,
        "uop_lqIdx_value": enq.lq_idx.value,
        "uop_sqIdx_first_flag": uop.sq_idx.first_flag,
        "uop_sqIdx_second_flag": uop.sq_idx.second_flag,
        "uop_sqIdx_value": uop.sq_idx.value,
        "vaddr": enq.vaddr,
        "fullva": enq.vaddr,
        "size": size,
        "mask": mask,
        "mshrId": mshr,
        "replayQueueIdx": slot,
        "forwardDChannel": 1 if cause == CAUSE_DM else 0,
        "uncacheReplay": 1 if cause == CAUSE_UNCACHE else 0,
        "ncReplay": 1 if cause == CAUSE_UNCACHE and enq.nc else 0,
    }


def assert_replay_payload(
    response: ReplayResponse,
    expected: Mapping[str, int],
    *,
    slot: int | None = None,
    lane: int | None = None,
) -> None:
    """Compare every exported payload field; report all mismatches at once."""
    mismatches: list[str] = []
    if lane is not None and response.lane != lane:
        mismatches.append(f"lane expected={lane} actual={response.lane}")
    if slot is not None and response.replay_queue_idx != slot:
        mismatches.append(
            f"replayQueueIdx expected={slot} actual={response.replay_queue_idx}"
        )
    for name in REPLAY_PAYLOAD_FIELDS:
        if name not in expected:
            raise TransactionFieldError(
                f"expected payload missing field {name!r}"
            )
        actual = response.payload.get(name)
        if actual != expected[name]:
            mismatches.append(
                f"{name} expected={expected[name]} actual={actual}"
            )
    if mismatches:
        raise AssertionError(
            f"replay payload mismatch at cycle {response.cycle}: "
            + "; ".join(mismatches)
        )


# ---------------------------------------------------------------------------
# Minimal legal transaction preset
# ---------------------------------------------------------------------------

MINIMAL_ROB_IDX = RobPtr(flag=0, value=0x10, is_former=0)
MINIMAL_LQ_IDX = LqPtr(flag=0, value=0x20)
MINIMAL_VADDR = 0x40
MINIMAL_FU_OP_TYPE = 0x6  # bits[3:1] = 3 -> size 3 (8 bytes)


def minimal_alloc(
    *,
    lane: int = 0,
    rob_idx: RobPtr | None = None,
    lq_idx: LqPtr | None = None,
) -> AllocRequest:
    """One legal alloc offer with the documented minimal owner identity."""
    return AllocRequest(
        lane=lane,
        valid=1,
        rob_idx=MINIMAL_ROB_IDX if rob_idx is None else rob_idx,
        lq_idx=MINIMAL_LQ_IDX if lq_idx is None else lq_idx,
    )


def minimal_direct_enq(
    *,
    slot: int,
    lane: int = 0,
    rob_idx: RobPtr | None = None,
    lq_idx: LqPtr | None = None,
    vaddr: int = MINIMAL_VADDR,
    fu_op_type: int = MINIMAL_FU_OP_TYPE,
) -> EnqRequest:
    """Minimal legal first enqueue with direct cause C_DR(5).

    Every exported enq field is set explicitly; the fixed values are part of the
    documented minimal legal transaction, not a fallback for missing fields.
    """
    zero_sq = SqPtr(first_flag=0, second_flag=0, value=0)
    return EnqRequest(
        lane=lane,
        valid=1,
        sched_index=slot,
        rob_idx=MINIMAL_ROB_IDX if rob_idx is None else rob_idx,
        lq_idx=MINIMAL_LQ_IDX if lq_idx is None else lq_idx,
        is_load_replay=0,
        uop=UopPayload(
            exception_vec_23=1,
            exception_vec_19=1,
            exception_vec_15=1,
            exception_vec_7=1,
            exception_vec_6=1,
            is_rvc=0,
            ftq_ptr_flag=0,
            ftq_ptr_value=0,
            ftq_offset=0,
            fu_op_type=fu_op_type,
            rf_wen=1,
            fp_wen=0,
            vec_wen=0,
            v0_wen=0,
            pdest=0x11,
            store_set_hit=0,
            wait_sq_idx=zero_sq,
            load_wait_bit=0,
            load_wait_strict=0,
            sq_idx=zero_sq,
        ),
        vaddr=vaddr,
        mask=0x0000,
        nc=0,
        special_mode_request=0,
        isvec=0,
        aligned_type=0,
        handled_by_mshr=0,
        rep_info=RepInfo(
            mshr_id=0,
            data_inv_sq_idx=zero_sq,
            addr_inv_sq_idx=zero_sq,
            last_beat=0,
            need_rep=1,
            cause=CAUSE_DR,
            tlb_id=0,
            tlb_full=0,
            rep_from_unalign_head=0,
        ),
    )


# ---------------------------------------------------------------------------
# Independent transaction ledger
# ---------------------------------------------------------------------------

@dataclass
class SlotRecord:
    slot: int
    uid: Uid
    alloc_cycle: int
    rob_former: int = 0
    pending: bool = True
    scheduled: bool = False
    fired: bool = False
    enq_accepts: int = 0
    last_enq: EnqRequest | None = None
    responses: list[ReplayResponse] = field(default_factory=list)
    completed_cycle: int | None = None
    mshr_id: int = 0


class LqrTransactionLedger:
    """Independent offered/accepted/responded/completed/cancelled ledger.

    It derives state from the sampled input history and public outputs only; it
    never reads DUT internal allocated/pending/scheduled/cause registers.  A
    per-cycle snapshot is processed in the synchronous order: pre-edge fires,
    pre-edge enqueue acceptance, same-cycle allocations, then releases.
    """

    def __init__(self) -> None:
        self.slots: dict[int, SlotRecord] = {}
        self.offers: list[Any] = []
        self.accepts: list[Any] = []
        self.responses: list[ReplayResponse] = []
        self.completions: list[EnqEvent] = []
        self.cancellations: list[dict[str, Any]] = []
        self.aborts: list[dict[str, Any]] = []
        self.redirect_events: list[dict[str, Any]] = []
        self._last_redirect: dict[str, Any] | None = None
        self._last_events: dict[str, Any] = {
            "alloc": {},
            "enq": {},
            "fires": [],
            "reset": False,
        }

    # -- queries -----------------------------------------------------------

    @property
    def last_events(self) -> dict[str, Any]:
        return self._last_events

    def slot_record(self, slot: int) -> SlotRecord:
        try:
            return self.slots[slot]
        except KeyError as error:
            raise TransactionSequenceError(
                f"slot {slot} is not allocated in the independent ledger"
            ) from error

    def owner_of(self, slot: int) -> Uid:
        return self.slot_record(slot).uid

    def outstanding_slots(self) -> tuple[int, ...]:
        return tuple(sorted(self.slots))

    def pending_slots(self) -> tuple[int, ...]:
        return tuple(sorted(s for s, rec in self.slots.items() if rec.pending))

    def scheduled_slots(self) -> tuple[int, ...]:
        return tuple(sorted(s for s, rec in self.slots.items() if rec.scheduled))

    def summary(self) -> dict[str, Any]:
        return {
            "offered": len(self.offers),
            "accepted": len(self.accepts),
            "responses": len(self.responses),
            "completed": len(self.completions),
            "cancelled": len(self.cancellations),
            "aborted": len(self.aborts),
            "outstanding": len(self.slots),
            "outstanding_slots": list(self.outstanding_slots()),
            "pending_slots": list(self.pending_slots()),
            "scheduled_slots": list(self.scheduled_slots()),
        }

    # -- observation -------------------------------------------------------

    @staticmethod
    def _current_redirect(sample: Any) -> dict[str, Any] | None:
        if not sample.input("io_redirect_valid"):
            return None
        return {
            "valid": 1,
            "level": sample.input("io_redirect_bits_level"),
            "flag": sample.input("io_redirect_bits_robIdx_flag"),
            "value": sample.input("io_redirect_bits_robIdx_value"),
            "is_former": sample.input("io_redirect_bits_robIdx_isFormer"),
        }

    @staticmethod
    def _rob_need_flush(
        rob_flag: int,
        rob_value: int,
        rob_former: int,
        redirect: dict[str, Any] | None,
    ) -> bool:
        """Independent RobPtr.needFlush model (ring suffix + level/former)."""
        if not redirect:
            return False
        same = rob_flag == redirect["flag"] and rob_value == redirect["value"]
        after = bool(
            rob_flag ^ redirect["flag"] ^ (1 if rob_value > redirect["value"] else 0)
        )
        former_term = bool(same and not rob_former and redirect["is_former"])
        exact = bool(same and rob_former == redirect["is_former"])
        if redirect["level"]:
            return exact or after or former_term
        return after or former_term

    def _redirect_cancels_current(
        self,
        sample: Any,
        rob_flag: int,
        rob_value: int,
        rob_former: int,
    ) -> bool:
        current = self._current_redirect(sample)
        if current is not None and self._rob_need_flush(
            rob_flag, rob_value, rob_former, current
        ):
            return True
        return bool(
            self._last_redirect is not None
            and self._rob_need_flush(
                rob_flag, rob_value, rob_former, self._last_redirect
            )
        )

    def _extract_payload(self, sample: Any, lane: int) -> dict[str, int]:
        return {
            name: sample.output(f"io_replay_{lane}_bits_{name}")
            for name in REPLAY_PAYLOAD_FIELDS
        }

    def observe(
        self,
        sample: Any,
        *,
        enq_requests: Mapping[int, EnqRequest] | None = None,
    ) -> None:
        cycle = sample.cycle
        events: dict[str, Any] = {
            "alloc": {},
            "enq": {},
            "fires": [],
            "reset": bool(sample.input("reset")),
        }
        self._last_events = events
        enq_requests = enq_requests or {}

        if sample.input("reset"):
            for rec in sorted(self.slots.values(), key=lambda item: item.slot):
                self.aborts.append({
                    "cycle": cycle,
                    "slot": rec.slot,
                    "uid": rec.uid,
                    "reason": "reset",
                })
            self.slots.clear()
            self._last_redirect = None
            return

        pre_allocated = set(self.slots)

        # 1. Pre-edge replay outputs (valid/ready sampled on this rising edge).
        for lane in range(LOAD_PIPELINE_WIDTH):
            valid = sample.output(f"io_replay_{lane}_valid")
            if not valid:
                continue
            payload = self._extract_payload(sample, lane)
            slot = payload["replayQueueIdx"]
            if slot < 0 or slot >= LOAD_QUEUE_REPLAY_SIZE:
                raise TransactionProtocolError(
                    f"cycle {cycle}: lane {lane} replayQueueIdx {slot} out of range"
                )
            if slot not in pre_allocated:
                raise TransactionProtocolError(
                    f"cycle {cycle}: lane {lane} valid output for unallocated slot {slot}"
                )
            if lane != slot % LOAD_PIPELINE_WIDTH:
                raise TransactionProtocolError(
                    f"cycle {cycle}: lane {lane} carries slot {slot} but bank mapping "
                    f"requires lane {slot % LOAD_PIPELINE_WIDTH}"
                )
            rec = self.slots[slot]
            rec.scheduled = True
            if sample.input(f"io_replay_{lane}_ready"):
                response = ReplayResponse(
                    cycle=cycle,
                    lane=lane,
                    replay_queue_idx=slot,
                    uid=rec.uid,
                    payload=payload,
                )
                rec.responses.append(response)
                rec.fired = True
                self.responses.append(response)
                events["fires"].append(response)

        # 2. Pre-edge enqueue/feedback acceptance from driven input pins.
        release_slots: set[int] = set()
        seen_enq_slots: set[int] = set()
        for lane in range(LOAD_PIPELINE_WIDTH):
            if not sample.input(f"io_enq_{lane}_valid"):
                continue
            sched = sample.input(f"io_enq_{lane}_bits_schedIndex")
            need_rep = sample.input(f"io_enq_{lane}_bits_rep_info_need_rep")
            is_load_replay = sample.input(f"io_enq_{lane}_bits_isLoadReplay")
            cause_bits = [
                sample.input(f"io_enq_{lane}_bits_rep_info_cause_{idx}")
                for idx in range(13)
            ]
            ones = [idx for idx, bit in enumerate(cause_bits) if bit]
            cause = ones[0] if len(ones) == 1 else None
            rob_flag = sample.input(f"io_enq_{lane}_bits_uop_robIdx_flag")
            rob_value = sample.input(f"io_enq_{lane}_bits_uop_robIdx_value")
            rob_former = sample.input(f"io_enq_{lane}_bits_uop_robIdx_isFormer")
            lq_flag = sample.input(f"io_enq_{lane}_bits_uop_lqIdx_flag")
            lq_value = sample.input(f"io_enq_{lane}_bits_uop_lqIdx_value")
            handled = sample.input(f"io_enq_{lane}_bits_handledByMSHR")
            mshr = sample.input(f"io_enq_{lane}_bits_rep_info_mshr_id")
            uid = Uid(rob_flag, rob_value, lq_flag, lq_value)
            request = enq_requests.get(lane)
            if request is not None:
                self._verify_enq_pins(sample, lane, request)
            cancel = self._redirect_cancels_current(
                sample, rob_flag, rob_value, rob_former
            )
            accepted = bool(sched in pre_allocated and not cancel)
            event = EnqEvent(
                cycle=cycle,
                lane=lane,
                offered=True,
                accepted=accepted,
                slot=sched,
                uid=uid,
                kind="rejected",
                request=request,
                reason="cancelled" if cancel else ("" if accepted else "unallocated"),
            )
            if accepted:
                if sched in seen_enq_slots:
                    raise TransactionProtocolError(
                        f"cycle {cycle}: multiple accepted enq lanes target slot {sched}"
                    )
                seen_enq_slots.add(sched)
                if need_rep != (1 if cause is not None else 0):
                    raise TransactionProtocolError(
                        f"cycle {cycle}: lane {lane} need_rep={need_rep} disagrees with "
                        f"cause bits (acceptResult requires need_rep == cause.orR)"
                    )
                if cause == CAUSE_MF:
                    raise TransactionProtocolError(
                        f"cycle {cycle}: lane {lane} drove out-of-domain C_MF cause"
                    )
                rec = self.slots[sched]
                if uid != rec.uid:
                    raise TransactionProtocolError(
                        f"cycle {cycle}: lane {lane} enq owner mismatch for slot {sched}: "
                        f"expected {rec.uid}, got {uid}"
                    )
                if is_load_replay == 0:
                    if not rec.pending:
                        raise TransactionSequenceError(
                            f"cycle {cycle}: first enqueue targets non-pending slot {sched}"
                        )
                else:
                    if rec.pending:
                        raise TransactionSequenceError(
                            f"cycle {cycle}: feedback targets pending slot {sched} "
                            "before first enqueue"
                        )
                    if not rec.scheduled:
                        raise TransactionSequenceError(
                            f"cycle {cycle}: feedback targets unscheduled slot {sched}"
                        )
                if need_rep == 1:
                    if is_load_replay == 0:
                        rec.pending = False
                        event = EnqEvent(
                            cycle=cycle,
                            lane=lane,
                            offered=True,
                            accepted=True,
                            slot=sched,
                            uid=uid,
                            kind="first_enqueue",
                            request=request,
                        )
                    else:
                        event = EnqEvent(
                            cycle=cycle,
                            lane=lane,
                            offered=True,
                            accepted=True,
                            slot=sched,
                            uid=uid,
                            kind="refeed",
                            request=request,
                        )
                    rec.scheduled = False
                    rec.enq_accepts += 1
                    if request is not None:
                        rec.last_enq = request
                    if handled:
                        rec.mshr_id = mshr
                    self.accepts.append(event)
                else:
                    event = EnqEvent(
                        cycle=cycle,
                        lane=lane,
                        offered=True,
                        accepted=True,
                        slot=sched,
                        uid=uid,
                        kind="completion",
                        request=request,
                    )
                    rec.completed_cycle = cycle
                    self.completions.append(event)
                    self.accepts.append(event)
                    release_slots.add(sched)
            else:
                self.offers.append(event)
            events["enq"][lane] = event

        # 2b. Redirect cancellation releases pre-edge owned slots once on this
        #     edge (current and previous-cycle redirect needFlush semantics).
        current_redirect = self._current_redirect(sample)
        cancelled_slots: list[int] = []
        for slot in sorted(pre_allocated):
            rec = self.slots.get(slot)
            if rec is None:
                continue
            hit = self._rob_need_flush(
                rec.uid.rob_flag, rec.uid.rob_value, rec.rob_former, current_redirect
            ) or self._rob_need_flush(
                rec.uid.rob_flag, rec.uid.rob_value, rec.rob_former, self._last_redirect
            )
            if hit:
                cancelled_slots.append(slot)
        for slot in cancelled_slots:
            rec = self.slots.pop(slot)
            self.cancellations.append({
                "cycle": cycle,
                "slot": slot,
                "uid": rec.uid,
                "reason": "redirect",
            })
        events["cancelled"] = cancelled_slots

        # 3. Same-cycle allocations use the pre-edge allocated set and observed
        #    combinational allocIndex outputs.
        alloc_seen: set[int] = set()
        for lane in range(LOAD_PIPELINE_WIDTH):
            if not sample.input(f"io_alloc_{lane}_valid"):
                continue
            rob_flag = sample.input(f"io_alloc_{lane}_bits_robIdx_flag")
            rob_value = sample.input(f"io_alloc_{lane}_bits_robIdx_value")
            lq_flag = sample.input(f"io_alloc_{lane}_bits_lqIdx_flag")
            lq_value = sample.input(f"io_alloc_{lane}_bits_lqIdx_value")
            uid = Uid(rob_flag, rob_value, lq_flag, lq_value)
            slot = sample.output(f"io_allocIndex_{lane}")
            if slot < 0 or slot >= LOAD_QUEUE_REPLAY_SIZE:
                raise TransactionProtocolError(
                    f"cycle {cycle}: alloc lane {lane} returned out-of-range slot {slot}"
                )
            if slot in pre_allocated:
                raise TransactionProtocolError(
                    f"cycle {cycle}: alloc lane {lane} returned already-owned slot {slot}"
                )
            if slot in alloc_seen:
                raise TransactionProtocolError(
                    f"cycle {cycle}: multiple alloc lanes returned duplicate slot {slot}"
                )
            alloc_seen.add(slot)
            if any(rec.uid == uid for rec in self.slots.values()):
                raise TransactionProtocolError(
                    f"cycle {cycle}: alloc lane {lane} duplicated live UID {uid}"
                )
            rob_former = sample.input(f"io_alloc_{lane}_bits_robIdx_isFormer")
            rec = SlotRecord(
                slot=slot, uid=uid, alloc_cycle=cycle, rob_former=rob_former
            )
            self.slots[slot] = rec
            event = AllocEvent(
                cycle=cycle,
                lane=lane,
                offered=True,
                accepted=True,
                slot=slot,
                uid=uid,
                request=None,
            )
            self.accepts.append(event)
            events["alloc"][lane] = event

        # 4. Completion releases take effect on this edge.
        for slot in release_slots:
            self.slots.pop(slot, None)

        # 5. Redirect event is recorded; full cancellation semantics are deferred.
        if current_redirect is not None:
            self.redirect_events.append({
                "cycle": cycle,
                "rob_flag": current_redirect["flag"],
                "rob_value": current_redirect["value"],
                "is_former": current_redirect["is_former"],
                "level": current_redirect["level"],
            })
        self._last_redirect = current_redirect

    def _verify_enq_pins(
        self, sample: Any, lane: int, request: EnqRequest
    ) -> None:
        if request.lane != lane:
            raise TransactionProtocolError(
                f"cycle {sample.cycle}: enq request lane {request.lane} driven on lane {lane}"
            )
        actual_valid = sample.input(f"io_enq_{lane}_valid")
        if actual_valid != request.valid:
            raise TransactionProtocolError(
                f"cycle {sample.cycle}: enq lane {lane} pin valid "
                f"expected={request.valid} actual={actual_valid}"
            )
        checks = {
            "schedIndex": request.sched_index,
            "isLoadReplay": request.is_load_replay,
            "handledByMSHR": request.handled_by_mshr,
        }
        for suffix, expected in checks.items():
            actual = sample.input(f"io_enq_{lane}_bits_{suffix}")
            if actual != expected:
                raise TransactionProtocolError(
                    f"cycle {sample.cycle}: enq lane {lane} pin {suffix} "
                    f"expected={expected} actual={actual}"
                )
        for idx in range(13):
            expected = 1 if request.rep_info.cause == idx else 0
            actual = sample.input(f"io_enq_{lane}_bits_rep_info_cause_{idx}")
            if actual != expected:
                raise TransactionProtocolError(
                    f"cycle {sample.cycle}: enq lane {lane} cause_{idx} "
                    f"expected={expected} actual={actual}"
                )
