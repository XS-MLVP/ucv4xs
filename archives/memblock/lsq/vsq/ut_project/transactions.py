"""Transaction types for the VirtualStoreQueue Toffee UT environment.

These types encode only the hardware transaction fields and their explicit
widths/legal ranges inferred from docs/spec/design/VirtualStoreQueue.md. They
do not read DUT state and do not synthesize expected answers from observed
outputs. Invalid or missing fields are rejected at construction time.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence


class TransactionContractError(ValueError):
    """Raised when a transaction field is missing, out of range or malformed."""


def _require_bit(value: Any, name: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if not isinstance(value, int):
        raise TransactionContractError(f"{name} must be an int bit, got {value!r}")
    if value not in (0, 1):
        raise TransactionContractError(f"{name} must be 0 or 1, got {value}")
    return value


def _require_uint(value: Any, width: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionContractError(f"{name} must be an integer, got {value!r}")
    if value < 0 or value >= (1 << width):
        raise TransactionContractError(
            f"{name} must fit in {width} bits (0..{(1 << width) - 1}), got {value}"
        )
    return value


@dataclass(frozen=True, slots=True)
class RobIdx:
    """10-bit ROB identity: flag(1) + value(8) + isFormer(1)."""

    flag: int
    value: int
    is_former: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "flag", _require_bit(self.flag, "robIdx.flag"))
        object.__setattr__(self, "value", _require_uint(self.value, 8, "robIdx.value"))
        object.__setattr__(
            self, "is_former", _require_bit(self.is_former, "robIdx.isFormer")
        )

    def as_dict(self) -> dict[str, int]:
        return {
            "flag": self.flag,
            "value": self.value,
            "isFormer": self.is_former,
        }

    def as_key(self) -> tuple[int, int, int]:
        return (self.flag, self.value, self.is_former)


@dataclass(frozen=True, slots=True)
class PhysicalPtr:
    """8-bit physical SQ pointer: first_flag(1) + second_flag(1) + value(6)."""

    first_flag: int
    second_flag: int
    value: int

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "first_flag", _require_bit(self.first_flag, "ptr.first_flag")
        )
        object.__setattr__(
            self, "second_flag", _require_bit(self.second_flag, "ptr.second_flag")
        )
        object.__setattr__(self, "value", _require_uint(self.value, 6, "ptr.value"))

    @classmethod
    def from_int(cls, raw: int) -> "PhysicalPtr":
        raw = _require_uint(raw, 8, "physical_ptr")
        return cls(
            first_flag=(raw >> 7) & 1,
            second_flag=(raw >> 6) & 1,
            value=raw & 0x3F,
        )

    def as_int(self) -> int:
        return (self.first_flag << 7) | (self.second_flag << 6) | self.value

    def as_dict(self) -> dict[str, int]:
        return {
            "first_flag": self.first_flag,
            "second_flag": self.second_flag,
            "value": self.value,
        }


@dataclass(frozen=True, slots=True)
class DispatchLane:
    """One of the eight dispatch request lanes."""

    valid: int
    need_alloc: int
    rob_idx: RobIdx
    num_ls_elem: int
    req_end_ptr: PhysicalPtr

    def __post_init__(self) -> None:
        object.__setattr__(self, "valid", _require_bit(self.valid, "lane.valid"))
        object.__setattr__(
            self, "need_alloc", _require_bit(self.need_alloc, "lane.needAlloc")
        )
        if not isinstance(self.rob_idx, RobIdx):
            raise TransactionContractError("lane.robIdx must be a RobIdx")
        object.__setattr__(
            self,
            "num_ls_elem",
            _require_uint(self.num_ls_elem, 5, "lane.numLsElem"),
        )
        if not isinstance(self.req_end_ptr, PhysicalPtr):
            raise TransactionContractError("lane.reqEndPtr must be a PhysicalPtr")

    @property
    def accepted(self) -> bool:
        """Inferred candidate accept rule: valid && needAlloc (legal domain)."""

        return bool(self.valid and self.need_alloc)

    def as_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "needAlloc": self.need_alloc,
            "robIdx": self.rob_idx.as_dict(),
            "numLsElem": self.num_ls_elem,
            "reqEndPtr": self.req_end_ptr.as_dict(),
        }

    @classmethod
    def idle(cls) -> "DispatchLane":
        return cls(
            valid=0,
            need_alloc=0,
            rob_idx=RobIdx(0, 0, 0),
            num_ls_elem=0,
            req_end_ptr=PhysicalPtr(0, 0, 0),
        )


@dataclass(frozen=True, slots=True)
class DispatchRequest:
    """Single-cycle dispatch request with eight ordered lanes."""

    lanes: tuple[DispatchLane, ...]

    def __post_init__(self) -> None:
        lanes = tuple(self.lanes)
        if len(lanes) != 8:
            raise TransactionContractError(
                f"dispatch request requires exactly 8 lanes, got {len(lanes)}"
            )
        if any(not isinstance(lane, DispatchLane) for lane in lanes):
            raise TransactionContractError("all dispatch lanes must be DispatchLane")
        object.__setattr__(self, "lanes", lanes)

    @classmethod
    def idle(cls) -> "DispatchRequest":
        return cls(tuple(DispatchLane.idle() for _ in range(8)))

    @classmethod
    def from_lanes(cls, lanes: Sequence[DispatchLane | None]) -> "DispatchRequest":
        """Build a request from exactly eight explicitly supplied lanes.

        Missing or None lanes are rejected rather than silently zero-filled;
        callers that need idle lanes must pass DispatchLane.idle() explicitly.
        """
        supplied = tuple(lanes)
        if len(supplied) != 8:
            raise TransactionContractError(
                f"dispatch request requires exactly 8 explicit lanes, got {len(supplied)}"
            )
        if any(lane is None for lane in supplied):
            raise TransactionContractError(
                "dispatch lanes must be explicitly supplied; None is not a default"
            )
        if any(not isinstance(lane, DispatchLane) for lane in supplied):
            raise TransactionContractError("all dispatch lanes must be DispatchLane")
        return cls(supplied)

    def accepted_lanes(self) -> tuple[tuple[int, DispatchLane], ...]:
        return tuple(
            (index, lane)
            for index, lane in enumerate(self.lanes)
            if lane.accepted
        )

    @property
    def accepted_count(self) -> int:
        return len(self.accepted_lanes())

    def as_dict(self) -> dict[str, Any]:
        return {f"lane_{i}": lane.as_dict() for i, lane in enumerate(self.lanes)}


@dataclass(frozen=True, slots=True)
class DispatchOutcome:
    """Explicit separation of emission, acceptance, response and finish views.

    - request: the exact DispatchRequest emitted on the dispatch input channel.
    - accepted_lanes: lanes accepted at the rising edge under the inferred
      contract (valid == 1 and needAlloc == 1, ascending lane order). The DUT
      has no ready/accept port; this is contract-level acceptance, not a
      fabricated ready handshake.
    - response: immutable public-output snapshot observed after the acceptance
      edge (settled registered state), compared against the independent ledger.
    - event_tick: monitor event tick of that response snapshot when available.
    """

    request: DispatchRequest
    accepted_lanes: tuple[tuple[int, DispatchLane], ...]
    response: OutputSnapshot
    event_tick: int | None


@dataclass(frozen=True, slots=True)
class RedirectRequest:
    """Single-cycle ROB redirect request."""

    valid: int
    level: int
    rob_idx: RobIdx

    def __post_init__(self) -> None:
        object.__setattr__(self, "valid", _require_bit(self.valid, "redirect.valid"))
        object.__setattr__(self, "level", _require_bit(self.level, "redirect.level"))
        if not isinstance(self.rob_idx, RobIdx):
            raise TransactionContractError("redirect.robIdx must be a RobIdx")

    @classmethod
    def idle(cls) -> "RedirectRequest":
        return cls(valid=0, level=0, rob_idx=RobIdx(0, 0, 0))

    def as_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "level": self.level,
            "robIdx": self.rob_idx.as_dict(),
        }


def rob_head_payload(rob_idx: RobIdx) -> dict[str, int]:
    if not isinstance(rob_idx, RobIdx):
        raise TransactionContractError("rob_head payload requires a RobIdx")
    return rob_idx.as_dict()


def deq_ptr_payload(ptr: PhysicalPtr) -> dict[str, int]:
    if not isinstance(ptr, PhysicalPtr):
        raise TransactionContractError("deq_ptr payload requires a PhysicalPtr")
    return ptr.as_dict()


def _mapping_get(node: Any, key: str) -> Any:
    if isinstance(node, Mapping):
        return node[key]
    return getattr(node, key)


def _to_int(value: Any) -> int:
    if hasattr(value, "value"):
        return int(value.value)
    return int(value)


def decode_output_snapshot(value: Any) -> "OutputSnapshot":
    """Decode an immutable BundleValue snapshot of the 19 public outputs."""

    def bit(path: Sequence[str]) -> int:
        node = value
        for part in path:
            node = _mapping_get(node, part)
        return _to_int(node)

    redirect_ptr = PhysicalPtr(
        first_flag=bit(("redirectPtr", "bits", "first_flag")),
        second_flag=bit(("redirectPtr", "bits", "second_flag")),
        value=bit(("redirectPtr", "bits", "value")),
    )
    precommit_ptr = PhysicalPtr(
        first_flag=bit(("preCommitPtr", "bits", "first_flag")),
        second_flag=bit(("preCommitPtr", "bits", "second_flag")),
        value=bit(("preCommitPtr", "bits", "value")),
    )
    retired_ptr = PhysicalPtr(
        first_flag=bit(("retiredPtr", "first_flag")),
        second_flag=bit(("retiredPtr", "second_flag")),
        value=bit(("retiredPtr", "value")),
    )
    enq_ptr = PhysicalPtr(
        first_flag=bit(("physicalQueueEnqPtr", "first_flag")),
        second_flag=bit(("physicalQueueEnqPtr", "second_flag")),
        value=bit(("physicalQueueEnqPtr", "value")),
    )
    head_rob_idx = RobIdx(
        flag=bit(("headRobIdx", "flag")),
        value=bit(("headRobIdx", "value")),
        is_former=bit(("headRobIdx", "isFormer")),
    )
    return OutputSnapshot(
        redirect_ptr_valid=bit(("redirectPtr", "valid")),
        redirect_ptr=redirect_ptr,
        precommit_ptr_valid=bit(("preCommitPtr", "valid")),
        precommit_ptr=precommit_ptr,
        retired_ptr=retired_ptr,
        enq_ptr=enq_ptr,
        head_rob_idx=head_rob_idx,
        sq_recover_stall=bit(("sqRecoverStall",)),
        empty=bit(("empty",)),
    )


@dataclass(frozen=True, slots=True)
class OutputSnapshot:
    """Immutable snapshot of the 19 public DUT outputs at a declared phase."""

    redirect_ptr_valid: int
    redirect_ptr: PhysicalPtr
    precommit_ptr_valid: int
    precommit_ptr: PhysicalPtr
    retired_ptr: PhysicalPtr
    enq_ptr: PhysicalPtr
    head_rob_idx: RobIdx
    sq_recover_stall: int
    empty: int

    def __post_init__(self) -> None:
        for name in (
            "redirect_ptr_valid",
            "precommit_ptr_valid",
            "sq_recover_stall",
            "empty",
        ):
            object.__setattr__(
                self, name, _require_bit(getattr(self, name), f"outputs.{name}")
            )
        for name in ("redirect_ptr", "precommit_ptr", "retired_ptr", "enq_ptr"):
            if not isinstance(getattr(self, name), PhysicalPtr):
                raise TransactionContractError(
                    f"outputs.{name} must be a PhysicalPtr"
                )
        if not isinstance(self.head_rob_idx, RobIdx):
            raise TransactionContractError("outputs.head_rob_idx must be a RobIdx")

    def field(self, name: str) -> Any:
        return getattr(self, name)

    def as_dict(self) -> dict[str, Any]:
        return {
            "redirect_ptr_valid": self.redirect_ptr_valid,
            "redirect_ptr": self.redirect_ptr.as_int(),
            "precommit_ptr_valid": self.precommit_ptr_valid,
            "precommit_ptr": self.precommit_ptr.as_int(),
            "retired_ptr": self.retired_ptr.as_int(),
            "enq_ptr": self.enq_ptr.as_int(),
            "head_rob_idx": self.head_rob_idx.as_key(),
            "sq_recover_stall": self.sq_recover_stall,
            "empty": self.empty,
        }
