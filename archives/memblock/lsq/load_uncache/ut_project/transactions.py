"""Transaction identity and payload shapes for LoadQueueUncache.

The environment driver/monitor consume these immutable transactions.  This
module only carries explicit field data and the legal idle/active shape; it
does not invent expected DUT answers or silently pad an active payload.  The
Bundle map in env/__init__.py validates every field name and width on drive.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Mapping

__all__ = [
    "ReqLanePayload",
    "RedirectPayload",
    "RobPendingPayload",
    "UncacheIdRespPayload",
    "UncacheRespPayload",
    "BypassS0ReqPayload",
    "InputCycle",
    "CycleSnapshot",
    "INPUT_DRIVER_CHANNELS",
    "OUTPUT_MONITOR_CHANNELS",
    "TransactionValidationError",
    "REQ_EXCEPTION_FIELDS",
    "REQ_LANE_FIELD_WIDTHS",
    "parse_req_lane",
    "parse_redirect",
    "parse_rob_pending",
    "parse_uncache_id_resp",
    "parse_uncache_resp",
    "parse_bypass_s0req",
    "validate_legal_request",
    "make_minimal_request",
    "make_minimal_redirect",
    "make_rob_pending",
    "OfferedRequest",
    "AcceptedRequest",
    "WakeupEvent",
    "BypassOutcome",
    "CompletionRecord",
]


@dataclass(frozen=True)
class ReqLanePayload:
    """Payload for one io_req_k lane; all fields are explicit."""

    valid: int = 0
    bits_uop_exceptionVec_23: int = 0
    bits_uop_exceptionVec_21: int = 0
    bits_uop_exceptionVec_19: int = 0
    bits_uop_exceptionVec_15: int = 0
    bits_uop_exceptionVec_13: int = 0
    bits_uop_exceptionVec_7: int = 0
    bits_uop_exceptionVec_6: int = 0
    bits_uop_exceptionVec_5: int = 0
    bits_uop_exceptionVec_4: int = 0
    bits_uop_exceptionVec_3: int = 0
    bits_uop_isRVC: int = 0
    bits_uop_ftqPtr_flag: int = 0
    bits_uop_ftqPtr_value: int = 0
    bits_uop_ftqOffset: int = 0
    bits_uop_robIdx_flag: int = 0
    bits_uop_robIdx_value: int = 0
    bits_uop_robIdx_isFormer: int = 0
    bits_uop_lqIdx_flag: int = 0
    bits_uop_lqIdx_value: int = 0
    bits_vaddr: int = 0
    bits_fullva: int = 0
    bits_paddr: int = 0
    bits_gpaddr: int = 0
    bits_mask: int = 0
    bits_nc: int = 0
    bits_mmio: int = 0
    bits_memBackTypeMM: int = 0
    bits_isHyper: int = 0
    bits_isForVSnonLeafPTE: int = 0
    bits_rep_info_need_rep: int = 0
    bits_rep_info_cause_0: int = 0

    def as_channel(self) -> dict[str, int]:
        return asdict(self)

@dataclass(frozen=True)
class RedirectPayload:
    """Payload for io_redirect_* input channel."""

    valid: int = 0
    bits_level: int = 0
    bits_robIdx_flag: int = 0
    bits_robIdx_value: int = 0
    bits_robIdx_isFormer: int = 0

    def as_channel(self) -> dict[str, int]:
        return asdict(self)

@dataclass(frozen=True)
class RobPendingPayload:
    """Payload for io_rob_pendingPtr_* input channel."""

    flag: int = 0
    value: int = 0
    isFormer: int = 0

    def as_channel(self) -> dict[str, int]:
        return asdict(self)

@dataclass(frozen=True)
class UncacheIdRespPayload:
    """Payload for io_uncache_idResp_* input channel."""

    valid: int = 0
    bits_mid: int = 0
    bits_sid: int = 0

    def as_channel(self) -> dict[str, int]:
        return asdict(self)

@dataclass(frozen=True)
class UncacheRespPayload:
    """Payload for io_uncache_resp_* input channel."""

    valid: int = 0
    bits_data: int = 0
    bits_id: int = 0
    bits_error: int = 0
    bits_nderr: int = 0

    def as_channel(self) -> dict[str, int]:
        return asdict(self)

@dataclass(frozen=True)
class BypassS0ReqPayload:
    """Payload for one io_bypass_k_s0Req_* input channel."""

    valid: int = 0
    bits_lqIdx_flag: int = 0
    bits_lqIdx_value: int = 0
    bits_isNCReplay: int = 0
    bits_isMMIOReplay: int = 0

    def as_channel(self) -> dict[str, int]:
        return asdict(self)

# Input channels owned by the environment driver (clock/reset stay with the
# harness/backend and are intentionally not part of this list).
INPUT_DRIVER_CHANNELS = (
    "redirect",
    "rob_pending",
    "req_0",
    "req_1",
    "req_2",
    "uncache_req_ready",
    "uncache_id_resp",
    "uncache_resp",
    "bypass_0_s0req",
    "bypass_1_s0req",
    "bypass_2_s0req",
)

# Output channels owned by the environment monitor/checker consumer.
OUTPUT_MONITOR_CHANNELS = (
    "mmio_busy",
    "mmio_wakeup",
    "nc_wakeup",
    "uncache_req",
    "bypass_0_s1resp",
    "bypass_0_s2resp",
    "bypass_1_s1resp",
    "bypass_1_s2resp",
    "bypass_2_s1resp",
    "bypass_2_s2resp",
    "rollback",
    "exception_info",
)


@dataclass(frozen=True)
class InputCycle:
    """One (or N held) clock-cycle input transaction for the DUT.

    A channel value of None means the explicit idle payload (valid=0, other
    fields 0) is driven for that cycle.  A supplied mapping must contain
    exactly the channel fields; missing or extra keys raise before any pin is
    written.  ``cycles`` holds the same payload for multiple rising edges.
    """

    req_0: Any = None
    req_1: Any = None
    req_2: Any = None
    redirect: Any = None
    rob_pending: Any = None
    uncache_req_ready: int = 0
    uncache_id_resp: Any = None
    uncache_resp: Any = None
    bypass_0_s0req: Any = None
    bypass_1_s0req: Any = None
    bypass_2_s0req: Any = None
    cycles: int = 1

    def __post_init__(self) -> None:
        if not isinstance(self.cycles, int) or isinstance(self.cycles, bool) or self.cycles < 1:
            raise ValueError("InputCycle.cycles must be a positive integer")

    def payload_for(self, channel: str) -> Any:
        if channel not in INPUT_DRIVER_CHANNELS:
            raise KeyError(f"not an input driver channel: {channel!r}")
        return getattr(self, channel)


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable same-edge snapshot of all DUT channels.

    ``values`` is the toffee BundleValue produced by Bundle.sample() in the
    monitor capture path; as_dict() returns plain integer observations.
    """

    tick: int
    event: Any
    values: Any

    def as_dict(self) -> dict[str, Any]:
        return self.values.as_dict()


# ---------------------------------------------------------------------------
# Strict payload parsing, legal-domain checks and minimal legal templates.
# ---------------------------------------------------------------------------

class TransactionValidationError(ValueError):
    """An input transaction is malformed or outside the active legal domain."""


REQ_EXCEPTION_FIELDS = (
    "bits_uop_exceptionVec_23",
    "bits_uop_exceptionVec_21",
    "bits_uop_exceptionVec_19",
    "bits_uop_exceptionVec_15",
    "bits_uop_exceptionVec_13",
    "bits_uop_exceptionVec_7",
    "bits_uop_exceptionVec_6",
    "bits_uop_exceptionVec_5",
    "bits_uop_exceptionVec_4",
    "bits_uop_exceptionVec_3",
)

# Field widths mirror the real exported DUT ports (validated in env.Bundle).
REQ_LANE_FIELD_WIDTHS: dict[str, int] = {
    "valid": 1,
    "bits_uop_exceptionVec_23": 1,
    "bits_uop_exceptionVec_21": 1,
    "bits_uop_exceptionVec_19": 1,
    "bits_uop_exceptionVec_15": 1,
    "bits_uop_exceptionVec_13": 1,
    "bits_uop_exceptionVec_7": 1,
    "bits_uop_exceptionVec_6": 1,
    "bits_uop_exceptionVec_5": 1,
    "bits_uop_exceptionVec_4": 1,
    "bits_uop_exceptionVec_3": 1,
    "bits_uop_isRVC": 1,
    "bits_uop_ftqPtr_flag": 1,
    "bits_uop_ftqPtr_value": 6,
    "bits_uop_ftqOffset": 5,
    "bits_uop_robIdx_flag": 1,
    "bits_uop_robIdx_value": 8,
    "bits_uop_robIdx_isFormer": 1,
    "bits_uop_lqIdx_flag": 1,
    "bits_uop_lqIdx_value": 7,
    "bits_vaddr": 50,
    "bits_fullva": 64,
    "bits_paddr": 48,
    "bits_gpaddr": 64,
    "bits_mask": 16,
    "bits_nc": 1,
    "bits_mmio": 1,
    "bits_memBackTypeMM": 1,
    "bits_isHyper": 1,
    "bits_isForVSnonLeafPTE": 1,
    "bits_rep_info_need_rep": 1,
    "bits_rep_info_cause_0": 1,
}

_REDIRECT_FIELD_WIDTHS: dict[str, int] = {
    "valid": 1,
    "bits_level": 1,
    "bits_robIdx_flag": 1,
    "bits_robIdx_value": 8,
    "bits_robIdx_isFormer": 1,
}

_ROB_PENDING_FIELD_WIDTHS: dict[str, int] = {
    "flag": 1,
    "value": 8,
    "isFormer": 1,
}

_UNCACHE_ID_RESP_FIELD_WIDTHS: dict[str, int] = {
    "valid": 1,
    "bits_mid": 7,
    "bits_sid": 4,
}

_UNCACHE_RESP_FIELD_WIDTHS: dict[str, int] = {
    "valid": 1,
    "bits_data": 64,
    "bits_id": 4,
    "bits_error": 1,
    "bits_nderr": 1,
}

_BYPASS_S0REQ_FIELD_WIDTHS: dict[str, int] = {
    "valid": 1,
    "bits_lqIdx_flag": 1,
    "bits_lqIdx_value": 7,
    "bits_isNCReplay": 1,
    "bits_isMMIOReplay": 1,
}


def _parse_payload(
    name: str,
    raw: Any,
    payload_cls: type,
    widths: Mapping[str, int],
) -> Any:
    """Parse a payload dataclass or exact mapping; reject missing/extra/out-of-range."""
    if isinstance(raw, payload_cls):
        data = {field_name: getattr(raw, field_name) for field_name in widths}
    elif isinstance(raw, Mapping):
        missing = tuple(field_name for field_name in widths if field_name not in raw)
        extra = tuple(key for key in raw if key not in widths)
        if missing or extra:
            raise TransactionValidationError(
                f"{name} payload shape mismatch: missing={missing}, extra={extra}"
            )
        data = dict(raw)
    else:
        raise TransactionValidationError(
            f"{name} expects {payload_cls.__name__} or an exact mapping, "
            f"got {type(raw).__name__}"
        )
    for field_name, width in widths.items():
        value = data[field_name]
        if isinstance(value, bool):
            value = int(value)
        if not isinstance(value, int):
            raise TransactionValidationError(
                f"{name}.{field_name} must be an integer, got {value!r}"
            )
        if value < 0 or value >= (1 << width):
            raise TransactionValidationError(
                f"{name}.{field_name}={value} does not fit width {width}"
            )
        data[field_name] = value
    return payload_cls(**data)


def parse_req_lane(raw: Any) -> ReqLanePayload:
    return _parse_payload("req_lane", raw, ReqLanePayload, REQ_LANE_FIELD_WIDTHS)


def parse_redirect(raw: Any) -> RedirectPayload:
    return _parse_payload("redirect", raw, RedirectPayload, _REDIRECT_FIELD_WIDTHS)


def parse_rob_pending(raw: Any) -> RobPendingPayload:
    return _parse_payload("rob_pending", raw, RobPendingPayload, _ROB_PENDING_FIELD_WIDTHS)


def parse_uncache_id_resp(raw: Any) -> UncacheIdRespPayload:
    return _parse_payload(
        "uncache_id_resp", raw, UncacheIdRespPayload, _UNCACHE_ID_RESP_FIELD_WIDTHS
    )


def parse_uncache_resp(raw: Any) -> UncacheRespPayload:
    return _parse_payload(
        "uncache_resp", raw, UncacheRespPayload, _UNCACHE_RESP_FIELD_WIDTHS
    )


def parse_bypass_s0req(raw: Any) -> BypassS0ReqPayload:
    return _parse_payload(
        "bypass_s0req", raw, BypassS0ReqPayload, _BYPASS_S0REQ_FIELD_WIDTHS
    )


def validate_legal_request(request: Any) -> ReqLanePayload:
    """Validate the active minimal legal request domain from verification spec.

    The active admitted domain is an explicit candidate (design/verification
    specs are inferred): valid=1, no exported exception bits, not
    (need_rep=1 and cause_0=0), and exactly one of nc/mmio set.  nc=1&mmio=1 is
    deferred pending the upstream LDU encoding contract and is rejected here
    rather than silently treated as normal traffic.
    """
    req = parse_req_lane(request)
    if req.valid != 1:
        raise TransactionValidationError("minimal legal request requires valid=1")
    if any(getattr(req, field_name) for field_name in REQ_EXCEPTION_FIELDS):
        raise TransactionValidationError(
            "request carries exported exception bits and is filtered, not admitted"
        )
    if req.bits_rep_info_need_rep and not req.bits_rep_info_cause_0:
        raise TransactionValidationError(
            "need_rep=1,cause_0=0 is filtered by the candidate LQU-FILTER predicate"
        )
    if req.bits_nc and req.bits_mmio:
        raise TransactionValidationError(
            "nc=1&mmio=1 legal domain is unconfirmed (FILTER-NC-MMIO-BOTH deferred)"
        )
    if not req.bits_nc and not req.bits_mmio:
        raise TransactionValidationError(
            "nc=0&mmio=0 is filtered by the candidate FILTER-ATTR predicate"
        )
    return req


def make_minimal_request(
    *,
    rob_idx_value: int,
    lq_idx_value: int,
    paddr: int,
    nc: bool | None = None,
    mmio: bool = False,
    rob_idx_flag: int = 0,
    rob_idx_is_former: int = 0,
    lq_idx_flag: int = 0,
    vaddr: int | None = None,
    fullva: int | None = None,
    gpaddr: int = 0,
    mask: int = 0x00FF,
    ftq_ptr_flag: int = 0,
    ftq_ptr_value: int = 0,
    ftq_offset: int = 0,
    is_rvc: int = 0,
    is_hyper: int = 0,
    is_for_vsnonleaf_pte: int = 0,
    mem_back_type_mm: int | None = None,
) -> ReqLanePayload:
    """Build one explicit minimal legal request for basic API scenarios.

    Identity (robIdx/lqIdx), paddr and the NC/MMIO choice are explicit.  The
    template sets the remaining metadata to documented clean values (no
    exception bits, need_rep=0, cause_0=0).  vaddr/fullva default to the
    zero-extended paddr so callers can override them for EXC-META scenarios.
    mask is a template value only: the 16->8 mask mapping is an open gap
    (ARB-MASK-MAP) and is never compared as an oracle.
    """
    mmio_bit = int(bool(mmio))
    nc_bit = int(bool(not mmio)) if nc is None else int(bool(nc))
    if nc_bit == mmio_bit:
        raise TransactionValidationError(
            "minimal legal request requires exactly one of nc/mmio set"
        )
    if vaddr is None:
        vaddr = paddr & ((1 << 50) - 1)
    if fullva is None:
        fullva = paddr & ((1 << 64) - 1)
    if mem_back_type_mm is None:
        mem_back_type_mm = mmio_bit
    req = ReqLanePayload(
        valid=1,
        bits_uop_isRVC=is_rvc,
        bits_uop_ftqPtr_flag=ftq_ptr_flag,
        bits_uop_ftqPtr_value=ftq_ptr_value,
        bits_uop_ftqOffset=ftq_offset,
        bits_uop_robIdx_flag=rob_idx_flag,
        bits_uop_robIdx_value=rob_idx_value,
        bits_uop_robIdx_isFormer=rob_idx_is_former,
        bits_uop_lqIdx_flag=lq_idx_flag,
        bits_uop_lqIdx_value=lq_idx_value,
        bits_vaddr=vaddr,
        bits_fullva=fullva,
        bits_paddr=paddr,
        bits_gpaddr=gpaddr,
        bits_mask=mask,
        bits_nc=nc_bit,
        bits_mmio=mmio_bit,
        bits_memBackTypeMM=mem_back_type_mm,
        bits_isHyper=is_hyper,
        bits_isForVSnonLeafPTE=is_for_vsnonleaf_pte,
        bits_rep_info_need_rep=0,
        bits_rep_info_cause_0=0,
    )
    return validate_legal_request(req)


def make_minimal_redirect(
    *,
    rob_idx_value: int,
    rob_idx_flag: int = 0,
    rob_idx_is_former: int = 0,
    level: int = 0,
    valid: int = 1,
) -> RedirectPayload:
    return parse_redirect(
        RedirectPayload(
            valid=valid,
            bits_level=level,
            bits_robIdx_flag=rob_idx_flag,
            bits_robIdx_value=rob_idx_value,
            bits_robIdx_isFormer=rob_idx_is_former,
        )
    )


def make_rob_pending(*, value: int, flag: int = 0, is_former: int = 0) -> RobPendingPayload:
    return parse_rob_pending(RobPendingPayload(flag=flag, value=value, isFormer=is_former))


@dataclass(frozen=True)
class OfferedRequest:
    """Result of driving a request input cycle (launch/offer, not acceptance)."""

    uid: int
    lane: int
    request: ReqLanePayload
    offered_tick: int


@dataclass(frozen=True)
class AcceptedRequest:
    """Result of observing io_uncache_req_valid && io_uncache_req_ready."""

    uid: int
    lane: int
    mid: int
    tick: int
    request: ReqLanePayload
    payload: Mapping[str, int]


@dataclass(frozen=True)
class WakeupEvent:
    """Observed valid-only wakeup event and its matched transaction uid."""

    uid: int | None
    kind: str
    tick: int
    flag: int
    value: int


@dataclass(frozen=True)
class BypassOutcome:
    """Observed s0/s1/s2 bypass response for one lane and transaction uid."""

    uid: int
    lane: int
    s0_tick: int | None
    s1_tick: int | None
    s2_tick: int | None
    paddr: int | None
    data: int | None
    nderr: int | None
    derr: int | None


@dataclass(frozen=True)
class CompletionRecord:
    """Closed transaction obligation after consumption and exceptionInfo event."""

    uid: int
    tick: int
    mid: int | None
    consumed_tick: int | None
    exception_tick: int | None
