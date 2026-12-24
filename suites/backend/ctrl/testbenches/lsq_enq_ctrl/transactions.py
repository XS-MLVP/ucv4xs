"""Transaction and snapshot types for the LsqEnqCtrl environment.

The environment never polls bare pin names in tests.  A CycleDrive names every
driven leaf of one clock cycle and OutputSnapshot is an immutable decode of
every observed output leaf at that same clock edge.  Both are deliberately
explicit about lane index and field identity so a missing or swapped field can
be detected instead of silently defaulting to zero.

This module also defines the stable transaction-level vocabulary used by the
environment API:

* RenameLane / DispatchLane are offered requests;
* RenameExchange reports the same-cycle Rename preview and canAccept indicator
  (a combinational response, not a registered acceptance);
* DispatchExchange reports the offered lanes, the registered dispatch.canAccept
  readiness value and the independently predicted registered acceptance lanes;
* ForwardedBatch reports the enqLsq.req output observed on the following edge
  (the actual forwarded response);
* DispatchSettlement binds one offer to the forwarded response so the two
  phases can never be confused.

Every request object validates the declared legal domain before the environment
drives a pin: field widths, the 120-entry LQ ring, the 6-bit SQ index plus its
two flags, lane indices 0..7, fuType width, deq count ranges and boolean fields.
Unknown or missing fields, duplicate field assignments and out-of-range values
raise a named TransactionContractError subclass.  Nothing is ever zero-filled,
truncated or silently widened.

Field names and directions come from env.bundle, which freezes the 288-leaf
interface.  This module only maps those leaves to typed values; it never reads a
DUT internal and never invents a leaf that the bundle did not declare.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

LANES = 8

LQ_RING = 120
SQ_RING = 64

FU_LOAD_BIT = 16
FU_STORE_BIT = 17


class SnapshotFormatError(RuntimeError):
    """An observed snapshot is incomplete, unknown, or decoded inconsistently."""


class TransactionContractError(ValueError):
    """A transaction request is outside the declared legal input domain."""


class UnknownFieldError(TransactionContractError):
    """A transaction payload contains a field that is not part of the contract."""


class MissingFieldError(TransactionContractError):
    """A transaction payload omits a field that the contract requires."""


class DuplicateDriveError(TransactionContractError):
    """A transaction payload assigns the same field twice."""


class FieldRangeError(TransactionContractError):
    """A field value does not fit its declared width or legal ring domain."""


class LaneCountError(TransactionContractError):
    """A request does not carry exactly lane indices 0..7."""


def _integer(label: str, value: Any) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    raise FieldRangeError("%s must be an integer, got %r" % (label, value))


def _bits(label: str, value: Any, width: int) -> int:
    numeric = _integer(label, value)
    maximum = (1 << width) - 1
    if numeric < 0 or numeric > maximum:
        raise FieldRangeError(
            "%s=%r does not fit the %d-bit legal field 0..%d"
            % (label, numeric, width, maximum))
    return numeric


def _ring_value(label: str, value: Any, width: int, ring: int) -> int:
    numeric = _bits(label, value, width)
    if numeric >= ring:
        raise FieldRangeError(
            "%s=%r is outside the %d-entry ring (legal value 0..%d)"
            % (label, numeric, ring, ring - 1))
    return numeric


def _strict_payload(payload: Any, allowed, label: str) -> dict:
    """Return a complete payload, rejecting unknown, missing or duplicate keys.

    A mapping and an iterable of (field, value) pairs are both accepted so a
    caller can still prove duplicate-drive rejection at this boundary.
    """
    if isinstance(payload, Mapping):
        items = list(payload.items())
    elif isinstance(payload, (str, bytes)):
        raise TransactionContractError(
            "%s must be a mapping or an iterable of (field, value) pairs"
            % label)
    else:
        try:
            items = list(payload)
        except TypeError as error:
            raise TransactionContractError(
                "%s must be a mapping or an iterable of (field, value) pairs"
                % label) from error

    fields = {}
    for item in items:
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            raise TransactionContractError(
                "%s items must be (field, value) pairs, got %r" % (label, item))
        name, value = item
        if not isinstance(name, str):
            raise UnknownFieldError(
                "%s field name must be a string, got %r" % (label, name))
        if name in fields:
            raise DuplicateDriveError(
                "%s repeats field %r" % (label, name))
        fields[name] = value

    unknown = sorted(set(fields) - set(allowed))
    missing = sorted(set(allowed) - set(fields))
    if unknown:
        raise UnknownFieldError(
            "%s has unknown field(s): %s" % (label, ", ".join(unknown)))
    if missing:
        raise MissingFieldError(
            "%s is missing required field(s): %s" % (label, ", ".join(missing)))
    return fields


def _coerce_lanes(values: Any, lane_type, label: str):
    if isinstance(values, (str, bytes)):
        raise LaneCountError("%s must be a sequence of lanes" % label)
    try:
        items = tuple(values)
    except TypeError as error:
        raise LaneCountError("%s must be a sequence of lanes" % label) from error
    if len(items) != LANES:
        raise LaneCountError(
            "%s must contain exactly %d lanes (indices 0..%d), got %d"
            % (label, LANES, LANES - 1, len(items)))
    return tuple(lane_type.coerce(item) for item in items)


def coerce_rename_lanes(values: Any):
    return _coerce_lanes(values, RenameLane, "rename request")


def coerce_dispatch_lanes(values: Any):
    return _coerce_lanes(values, DispatchLane, "dispatch request")


@dataclass(frozen=True)
class LqPtr:
    """LQ index encoded as {flag, value[6:0]} over a 120-entry ring."""

    flag: int
    value: int

    def __post_init__(self) -> None:
        flag = _bits("LQ flag", self.flag, 1)
        value = _ring_value("LQ value", self.value, 7, LQ_RING)
        object.__setattr__(self, "flag", flag)
        object.__setattr__(self, "value", value)

    @property
    def state(self) -> int:
        return (self.flag & 1) * LQ_RING + self.value


@dataclass(frozen=True)
class SqPtr:
    """SQ index encoded as {first_flag, second_flag, value[5:0]}."""

    first_flag: int
    second_flag: int
    value: int

    def __post_init__(self) -> None:
        first = _bits("SQ first_flag", self.first_flag, 1)
        second = _bits("SQ second_flag", self.second_flag, 1)
        value = _ring_value("SQ value", self.value, 6, SQ_RING)
        object.__setattr__(self, "first_flag", first)
        object.__setattr__(self, "second_flag", second)
        object.__setattr__(self, "value", value)

    @property
    def raw(self) -> int:
        return ((self.first_flag & 1) << 7) | ((self.second_flag & 1) << 6) | self.value


@dataclass(frozen=True)
class LanePtrs:
    """The start/end preview pointer pair of one Rename lane."""

    lq: LqPtr
    sq: SqPtr


_RENAME_LANE_FIELDS = ("valid", "fu_type")


@dataclass(frozen=True)
class RenameLane:
    """One rename request lane: validity plus the 32-bit fuType."""

    valid: int = 0
    fu_type: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "valid", _bits("rename.valid", self.valid, 1))
        object.__setattr__(self, "fu_type",
                           _bits("rename.fu_type", self.fu_type, 32))

    @classmethod
    def from_payload(cls, payload: Any) -> "RenameLane":
        fields = _strict_payload(payload, _RENAME_LANE_FIELDS, "rename lane")
        return cls(**fields)

    @classmethod
    def coerce(cls, value: Any) -> "RenameLane":
        if isinstance(value, cls):
            return value
        if isinstance(value, Mapping) or isinstance(value, (list, tuple)):
            return cls.from_payload(value)
        raise TransactionContractError(
            "rename lane must be a RenameLane or a field mapping, got %r"
            % (value,))

    @property
    def allocates_load(self) -> bool:
        return bool(self.valid) and bool(self.fu_type & (1 << FU_LOAD_BIT))

    @property
    def allocates_store(self) -> bool:
        return bool(self.valid) and bool(self.fu_type & (1 << FU_STORE_BIT))


_DISPATCH_LANE_FIELDS = (
    "valid",
    "rob_idx_flag",
    "rob_idx_value",
    "rob_idx_is_former",
    "sq_idx_first_flag",
    "sq_idx_second_flag",
    "sq_idx_value",
    "lq_idx_flag",
    "lq_idx_value",
    "iq_accept",
    "need_alloc",
)


@dataclass(frozen=True)
class DispatchLane:
    """One dispatch request lane and its target-IQ acceptance payload."""

    valid: int = 0
    rob_idx_flag: int = 0
    rob_idx_value: int = 0
    rob_idx_is_former: int = 0
    sq_idx_first_flag: int = 0
    sq_idx_second_flag: int = 0
    sq_idx_value: int = 0
    lq_idx_flag: int = 0
    lq_idx_value: int = 0
    iq_accept: int = 0
    need_alloc: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "valid", _bits("dispatch.valid", self.valid, 1))
        object.__setattr__(self, "rob_idx_flag",
                           _bits("dispatch.rob_idx_flag", self.rob_idx_flag, 1))
        object.__setattr__(self, "rob_idx_value",
                           _bits("dispatch.rob_idx_value", self.rob_idx_value, 8))
        object.__setattr__(self, "rob_idx_is_former",
                           _bits("dispatch.rob_idx_is_former",
                                 self.rob_idx_is_former, 1))
        object.__setattr__(self, "sq_idx_first_flag",
                           _bits("dispatch.sq_idx_first_flag",
                                 self.sq_idx_first_flag, 1))
        object.__setattr__(self, "sq_idx_second_flag",
                           _bits("dispatch.sq_idx_second_flag",
                                 self.sq_idx_second_flag, 1))
        object.__setattr__(self, "sq_idx_value",
                           _ring_value("dispatch.sq_idx_value",
                                       self.sq_idx_value, 6, SQ_RING))
        object.__setattr__(self, "lq_idx_flag",
                           _bits("dispatch.lq_idx_flag", self.lq_idx_flag, 1))
        object.__setattr__(self, "lq_idx_value",
                           _ring_value("dispatch.lq_idx_value",
                                       self.lq_idx_value, 7, LQ_RING))
        object.__setattr__(self, "iq_accept",
                           _bits("dispatch.iq_accept", self.iq_accept, 1))
        object.__setattr__(self, "need_alloc",
                           _bits("dispatch.need_alloc", self.need_alloc, 2))

    @classmethod
    def from_payload(cls, payload: Any) -> "DispatchLane":
        fields = _strict_payload(payload, _DISPATCH_LANE_FIELDS, "dispatch lane")
        return cls(**fields)

    @classmethod
    def coerce(cls, value: Any) -> "DispatchLane":
        if isinstance(value, cls):
            return value
        if isinstance(value, Mapping) or isinstance(value, (list, tuple)):
            return cls.from_payload(value)
        raise TransactionContractError(
            "dispatch lane must be a DispatchLane or a field mapping, got %r"
            % (value,))

    def payload(self) -> dict:
        """Return the exported, identity-bearing payload fields only."""
        return {
            "rob_idx_flag": self.rob_idx_flag,
            "rob_idx_value": self.rob_idx_value,
            "rob_idx_is_former": self.rob_idx_is_former,
            "sq_idx_first_flag": self.sq_idx_first_flag,
            "sq_idx_second_flag": self.sq_idx_second_flag,
            "sq_idx_value": self.sq_idx_value,
            "lq_idx_flag": self.lq_idx_flag,
            "lq_idx_value": self.lq_idx_value,
        }


@dataclass(frozen=True)
class RedirectPtrLq:
    valid: int = 0
    flag: int = 0
    value: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "valid",
                           _bits("lq.redirectPtr.valid", self.valid, 1))
        object.__setattr__(self, "flag",
                           _bits("lq.redirectPtr.flag", self.flag, 1))
        object.__setattr__(self, "value",
                           _ring_value("lq.redirectPtr.value", self.value,
                                       7, LQ_RING))

    @classmethod
    def from_payload(cls, payload: Any) -> "RedirectPtrLq":
        fields = _strict_payload(
            payload, ("valid", "flag", "value"), "lq redirect pointer")
        return cls(**fields)

    @classmethod
    def coerce(cls, value: Any) -> "RedirectPtrLq":
        if value is None:
            return cls()
        if isinstance(value, cls):
            return value
        if isinstance(value, Mapping) or isinstance(value, (list, tuple)):
            return cls.from_payload(value)
        raise TransactionContractError(
            "lq redirect pointer must be a RedirectPtrLq or a field mapping, "
            "got %r" % (value,))


@dataclass(frozen=True)
class RedirectPtrSq:
    valid: int = 0
    first_flag: int = 0
    second_flag: int = 0
    value: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "valid",
                           _bits("sq.redirectPtr.valid", self.valid, 1))
        object.__setattr__(self, "first_flag",
                           _bits("sq.redirectPtr.first_flag",
                                 self.first_flag, 1))
        object.__setattr__(self, "second_flag",
                           _bits("sq.redirectPtr.second_flag",
                                 self.second_flag, 1))
        object.__setattr__(self, "value",
                           _ring_value("sq.redirectPtr.value", self.value,
                                       6, SQ_RING))

    @classmethod
    def from_payload(cls, payload: Any) -> "RedirectPtrSq":
        fields = _strict_payload(
            payload, ("valid", "first_flag", "second_flag", "value"),
            "sq redirect pointer")
        return cls(**fields)

    @classmethod
    def coerce(cls, value: Any) -> "RedirectPtrSq":
        if value is None:
            return cls()
        if isinstance(value, cls):
            return value
        if isinstance(value, Mapping) or isinstance(value, (list, tuple)):
            return cls.from_payload(value)
        raise TransactionContractError(
            "sq redirect pointer must be a RedirectPtrSq or a field mapping, "
            "got %r" % (value,))


@dataclass(frozen=True)
class CycleDrive:
    """Every input driven in one cycle except clock and reset.

    clock is owned by the Toffee backend; reset is applied by
    LsqEnqCtrlEnv.reset as a sequence rather than a single cycle.
    """

    redirect: int = 0
    rename: tuple = field(default_factory=lambda: tuple(RenameLane() for _ in range(LANES)))
    dispatch: tuple = field(
        default_factory=lambda: tuple(DispatchLane() for _ in range(LANES)))
    lq_deq_valid: int = 0
    lq_deq_bits: int = 0
    sq_deq_valid: int = 0
    sq_deq_bits: int = 0
    lq_redirect_ptr: RedirectPtrLq = field(default_factory=RedirectPtrLq)
    sq_redirect_ptr: RedirectPtrSq = field(default_factory=RedirectPtrSq)
    lq_recover_stall: int = 0
    sq_recover_stall: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "redirect", _bits("redirect", self.redirect, 1))
        object.__setattr__(self, "rename", coerce_rename_lanes(self.rename))
        object.__setattr__(self, "dispatch",
                           coerce_dispatch_lanes(self.dispatch))
        object.__setattr__(self, "lq_deq_valid",
                           _bits("lq.deq.valid", self.lq_deq_valid, 1))
        object.__setattr__(self, "lq_deq_bits",
                           _bits("lq.deq.bits", self.lq_deq_bits, 4))
        object.__setattr__(self, "sq_deq_valid",
                           _bits("sq.deq.valid", self.sq_deq_valid, 1))
        object.__setattr__(self, "sq_deq_bits",
                           _bits("sq.deq.bits", self.sq_deq_bits, 2))
        object.__setattr__(self, "lq_redirect_ptr",
                           RedirectPtrLq.coerce(self.lq_redirect_ptr))
        object.__setattr__(self, "sq_redirect_ptr",
                           RedirectPtrSq.coerce(self.sq_redirect_ptr))
        object.__setattr__(self, "lq_recover_stall",
                           _bits("lq.recoverStall", self.lq_recover_stall, 1))
        object.__setattr__(self, "sq_recover_stall",
                           _bits("sq.recoverStall", self.sq_recover_stall, 1))

    @property
    def lq_deq_count(self) -> int:
        return int(self.lq_deq_bits) if self.lq_deq_valid else 0

    @property
    def sq_deq_count(self) -> int:
        return int(self.sq_deq_bits) if self.sq_deq_valid else 0

    def leaf_values(self) -> dict:
        """Return the complete driven-leaf mapping for the single input driver."""
        values = {"io_redirect_valid": int(self.redirect)}
        for lane in range(LANES):
            req = self.rename[lane]
            values["io_fromRename_req_%d_valid" % lane] = int(req.valid)
            values["io_fromRename_req_%d_bits_fuType" % lane] = int(req.fu_type)
        for lane in range(LANES):
            values["io_fromDispatch_needAlloc_%d" % lane] = int(
                self.dispatch[lane].need_alloc)
        for lane in range(LANES):
            req = self.dispatch[lane]
            prefix = "io_fromDispatch_req_%d_" % lane
            values[prefix + "valid"] = int(req.valid)
            values[prefix + "bits_uop_robIdx_flag"] = int(req.rob_idx_flag)
            values[prefix + "bits_uop_robIdx_value"] = int(req.rob_idx_value)
            values[prefix + "bits_uop_robIdx_isFormer"] = int(req.rob_idx_is_former)
            values[prefix + "bits_reqEndPtr_sqIdx_first_flag"] = int(
                req.sq_idx_first_flag)
            values[prefix + "bits_reqEndPtr_sqIdx_second_flag"] = int(
                req.sq_idx_second_flag)
            values[prefix + "bits_reqEndPtr_sqIdx_value"] = int(req.sq_idx_value)
            values[prefix + "bits_reqStartPtr_lqIdx_flag"] = int(req.lq_idx_flag)
            values[prefix + "bits_reqStartPtr_lqIdx_value"] = int(req.lq_idx_value)
        for lane in range(LANES):
            values["io_fromDispatch_iqAccept_%d" % lane] = int(
                self.dispatch[lane].iq_accept)
        values["io_lqDeq_valid"] = int(self.lq_deq_valid)
        values["io_lqDeq_bits"] = int(self.lq_deq_bits)
        values["io_sqDeq_valid"] = int(self.sq_deq_valid)
        values["io_sqDeq_bits"] = int(self.sq_deq_bits)
        values["io_lqRedirectPtr_valid"] = int(self.lq_redirect_ptr.valid)
        values["io_lqRedirectPtr_bits_flag"] = int(self.lq_redirect_ptr.flag)
        values["io_lqRedirectPtr_bits_value"] = int(self.lq_redirect_ptr.value)
        values["io_sqRedirectPtr_valid"] = int(self.sq_redirect_ptr.valid)
        values["io_sqRedirectPtr_bits_first_flag"] = int(
            self.sq_redirect_ptr.first_flag)
        values["io_sqRedirectPtr_bits_second_flag"] = int(
            self.sq_redirect_ptr.second_flag)
        values["io_sqRedirectPtr_bits_value"] = int(self.sq_redirect_ptr.value)
        values["io_lqRecoverStall"] = int(self.lq_recover_stall)
        values["io_sqRecoverStall"] = int(self.sq_recover_stall)
        return values


@dataclass(frozen=True)
class EnqLane:
    """One observed enqLsq request lane."""

    valid: int
    rob_idx_flag: int
    rob_idx_value: int
    rob_idx_is_former: int
    sq_idx_first_flag: int
    sq_idx_second_flag: int
    sq_idx_value: int
    lq_idx_flag: int
    lq_idx_value: int
    need_alloc: int


@dataclass(frozen=True)
class RenamePreviewLane:
    start: LanePtrs
    end: LanePtrs


@dataclass(frozen=True)
class RenameExchange:
    """Same-cycle result of offering one Rename request.

    offered_lanes are the lanes whose request valid was high in the driven
    cycle.  can_accept is the combinational rename.canAccept indicator sampled
    in that same cycle; Rename has no registered acceptance event.  preview is
    the same-cycle start/end pointer response for all 8 lanes.
    """

    offered_lanes: tuple
    can_accept: int
    preview: tuple


@dataclass(frozen=True)
class DispatchExchange:
    """Result of offering one Dispatch request cycle.

    offered_lanes are the driven request lanes.  accept_ready is the registered
    dispatch.canAccept readiness value; it is NOT the acceptance of this
    request.  accepted_lanes is the independent acceptance predicate result for
    this drive; that registered acceptance must be observed on enqLsq.req on the
    following edge.  accepted_payloads keeps the per-lane identity that must be
    forwarded unchanged.
    """

    offered_lanes: tuple
    accept_ready: int
    accepted_lanes: tuple
    accepted_payloads: tuple


@dataclass(frozen=True)
class ForwardedBatch:
    """The registered enqLsq.req response observed on one later edge."""

    forwarded_lanes: tuple
    lanes: tuple
    payloads: tuple
    need_alloc: tuple

    @classmethod
    def from_snapshot(cls, snapshot: "OutputSnapshot") -> "ForwardedBatch":
        lanes = tuple(snapshot.enq)
        return cls(
            forwarded_lanes=tuple(
                lane for lane, item in enumerate(lanes) if item.valid),
            lanes=lanes,
            payloads=tuple(
                snapshot.enq_payload(lane) for lane in range(LANES)),
            need_alloc=tuple(item.need_alloc for item in lanes),
        )


@dataclass(frozen=True)
class DispatchSettlement:
    """One Dispatch offer bound to the forwarded response it produced."""

    offer: DispatchExchange
    forwarded: ForwardedBatch

    @property
    def forwarded_as_predicted(self) -> bool:
        return self.offer.accepted_lanes == self.forwarded.forwarded_lanes


@dataclass(frozen=True)
class OutputSnapshot:
    """Immutable decode of all 168 output leaves at one clock edge."""

    raw: Mapping[str, int]
    rename: tuple
    can_accept: int
    dispatch_can_accept: int
    dispatch_recover_stall: int
    to_dispatch: LanePtrs
    enq: tuple

    @classmethod
    def from_bundle(cls, bundle_value: Any) -> "OutputSnapshot":
        raw = {}
        for name, value in bundle_value.items():
            if not getattr(value, "is_known", False):
                raise SnapshotFormatError(
                    "output leaf %s sampled X/Z instead of a known value" % name)
            raw[name] = int(value)
        return cls.from_raw(raw)

    @classmethod
    def from_raw(cls, raw: Mapping[str, int]) -> "OutputSnapshot":
        def get(name: str) -> int:
            try:
                return int(raw[name])
            except KeyError as error:
                raise SnapshotFormatError(
                    "output snapshot is missing leaf %s" % name) from error

        def lq(prefix: str) -> LqPtr:
            return LqPtr(get(prefix + "_flag"), get(prefix + "_value"))

        def sq(prefix: str) -> SqPtr:
            return SqPtr(
                get(prefix + "_first_flag"),
                get(prefix + "_second_flag"),
                get(prefix + "_value"),
            )

        rename = []
        for lane in range(LANES):
            start_prefix = "io_fromRename_respStartPtr_%d_" % lane
            end_prefix = "io_fromRename_respEndPtr_%d_" % lane
            rename.append(RenamePreviewLane(
                start=LanePtrs(lq(start_prefix + "lqIdx"),
                               sq(start_prefix + "sqIdx")),
                end=LanePtrs(lq(end_prefix + "lqIdx"),
                             sq(end_prefix + "sqIdx")),
            ))
        enq = []
        for lane in range(LANES):
            prefix = "io_enqLsq_req_%d_" % lane
            enq.append(EnqLane(
                valid=get(prefix + "valid"),
                rob_idx_flag=get(prefix + "bits_uop_robIdx_flag"),
                rob_idx_value=get(prefix + "bits_uop_robIdx_value"),
                rob_idx_is_former=get(prefix + "bits_uop_robIdx_isFormer"),
                sq_idx_first_flag=get(prefix + "bits_reqEndPtr_sqIdx_first_flag"),
                sq_idx_second_flag=get(prefix + "bits_reqEndPtr_sqIdx_second_flag"),
                sq_idx_value=get(prefix + "bits_reqEndPtr_sqIdx_value"),
                lq_idx_flag=get(prefix + "bits_reqStartPtr_lqIdx_flag"),
                lq_idx_value=get(prefix + "bits_reqStartPtr_lqIdx_value"),
                need_alloc=get("io_enqLsq_needAlloc_%d" % lane),
            ))
        return cls(
            raw=dict(raw),
            rename=tuple(rename),
            can_accept=get("io_fromRename_canAccept"),
            dispatch_can_accept=get("io_fromDispatch_canAccept"),
            dispatch_recover_stall=get("io_fromDispatch_recoverStall"),
            to_dispatch=LanePtrs(
                lq=lq("io_toDispatch_lqIdx"),
                sq=sq("io_toDispatch_sqIdx"),
            ),
            enq=tuple(enq),
        )

    def enq_payload(self, lane: int) -> dict:
        item = self.enq[lane]
        return {
            "rob_idx_flag": item.rob_idx_flag,
            "rob_idx_value": item.rob_idx_value,
            "rob_idx_is_former": item.rob_idx_is_former,
            "sq_idx_first_flag": item.sq_idx_first_flag,
            "sq_idx_second_flag": item.sq_idx_second_flag,
            "sq_idx_value": item.sq_idx_value,
            "lq_idx_flag": item.lq_idx_flag,
            "lq_idx_value": item.lq_idx_value,
        }
