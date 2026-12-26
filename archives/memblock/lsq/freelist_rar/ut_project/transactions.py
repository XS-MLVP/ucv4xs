"""Immutable transaction, observation and lifecycle types for BitMapFreeList.

The DUT has no valid/ready handshake.  A ``CycleRequest`` carries the two
inputs sampled at one rising edge: ``io_freeBitmap`` (96-bit caller-owned
free-slot bitmap) and ``io_allocateCount`` (confirmed prefix count 0..3).
``CandidateSnapshot`` is the immutable output view captured before that edge
update (candidate slots and contiguous valid prefix flags).  ``CycleObservation``
ties both to the same event tick/phase and reset value so the checker updates
state only after comparing the whole snapshot.

Transaction API contract (stage 9):

- Request launch (offer) is separate from acceptance: a ``CycleTransaction``
  starts in ``LAUNCHED`` when its validated fields are driven onto the request
  channel, and only becomes ``ACCEPTED`` when the rising edge samples the same
  request with reset low.
- Acceptance is separate from response: ``RESPONDED`` means the immutable
  same-edge candidate snapshot was read as the response; ``COMPLETED`` means
  that response was compared against an independent expected snapshot.
- Unknown or missing fields are rejected at the mapping boundary
  (``from_fields`` / ``from_port_fields``); encodings and legal-domain relations
  (bit widths, count range, allocateCount <= valid prefix, reserved slots keep
  freeBitmap=1, allocated slots keep freeBitmap=0) raise ``LegalDomainError``.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping

POOL_SIZE = 96
ALLOC_WIDTH = 3
COUNT_WIDTH = 2
SLOT_WIDTH = 7
MAX_ALLOCATE_COUNT = (1 << COUNT_WIDTH) - 1
MAX_FREE_BITMAP = (1 << POOL_SIZE) - 1
MAX_SLOT_ID = (1 << SLOT_WIDTH) - 1

REQUEST_FIELDS: tuple[str, ...] = ("free_bitmap", "allocate_count")
CANDIDATE_PORT_FIELDS: tuple[str, ...] = (
    "io_allocateSlot_0",
    "io_allocateSlot_1",
    "io_allocateSlot_2",
    "io_canAllocate_0",
    "io_canAllocate_1",
    "io_canAllocate_2",
)


class TransactionError(ValueError):
    """Base error for transaction field and lifecycle violations."""


class UnknownFieldError(TransactionError):
    """A mapping supplied an unknown field name."""


class MissingFieldError(TransactionError):
    """A mapping omitted a required field name."""


class LegalDomainError(TransactionError):
    """A value lies outside the documented legal input/output domain."""


def _require_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    return value


def _require_mapping(fields: object, name: str) -> Mapping[str, Any]:
    if not isinstance(fields, Mapping):
        raise TypeError(f"{name} must be a mapping, got {type(fields).__name__}")
    return fields


def _check_exact_fields(
    fields: Mapping[str, Any],
    required: tuple[str, ...],
    context: str,
) -> None:
    present = set(fields)
    required_set = set(required)
    unknown = sorted(present - required_set)
    if unknown:
        raise UnknownFieldError(
            f"{context}: unknown field(s) {unknown}; expected exactly {list(required)}"
        )
    missing = sorted(required_set - present)
    if missing:
        raise MissingFieldError(
            f"{context}: missing required field(s) {missing}; required {list(required)}"
        )


@dataclass(frozen=True)
class CycleRequest:
    """One legal-encoding input cycle for the caller-side producer."""

    free_bitmap: int
    allocate_count: int = 0

    def __post_init__(self) -> None:
        _require_int(self.free_bitmap, "free_bitmap")
        _require_int(self.allocate_count, "allocate_count")
        if not 0 <= self.free_bitmap <= MAX_FREE_BITMAP:
            raise LegalDomainError(
                f"free_bitmap must fit in {POOL_SIZE} bits, got {self.free_bitmap!r}"
            )
        if not 0 <= self.allocate_count <= MAX_ALLOCATE_COUNT:
            raise LegalDomainError(
                f"allocate_count must be in 0..{MAX_ALLOCATE_COUNT}, got {self.allocate_count!r}"
            )

    @classmethod
    def from_fields(cls, fields: Mapping[str, Any]) -> "CycleRequest":
        """Build a request from an exact field mapping; reject unknown/missing keys."""

        mapping = _require_mapping(fields, "request fields")
        _check_exact_fields(mapping, REQUEST_FIELDS, "CycleRequest")
        return cls(
            free_bitmap=mapping["free_bitmap"],
            allocate_count=mapping["allocate_count"],
        )

    def validate_legal(
        self,
        *,
        valid_prefix_len: int | None = None,
        reserved_mask: int | None = None,
        allocated_mask: int | None = None,
    ) -> "CycleRequest":
        """Check legal-domain relations beyond stateless encoding bounds.

        - ``valid_prefix_len``: contiguous valid candidate prefix of the cycle
          being requested; ``allocate_count`` must not exceed it.
        - ``reserved_mask``: slots currently cached by the DUT must remain 1 in
          the caller-owned ``free_bitmap``.
        - ``allocated_mask``: slots held by the caller must be 0 in
          ``free_bitmap`` and must not overlap the reserved set.
        """

        if valid_prefix_len is not None:
            _require_int(valid_prefix_len, "valid_prefix_len")
            if not 0 <= valid_prefix_len <= ALLOC_WIDTH:
                raise LegalDomainError(
                    f"valid_prefix_len must be in 0..{ALLOC_WIDTH}, got {valid_prefix_len!r}"
                )
            if self.allocate_count > valid_prefix_len:
                raise LegalDomainError(
                    f"allocate_count={self.allocate_count} exceeds contiguous valid "
                    f"prefix length {valid_prefix_len}"
                )
        if reserved_mask is not None:
            _require_int(reserved_mask, "reserved_mask")
            if not 0 <= reserved_mask <= MAX_FREE_BITMAP:
                raise LegalDomainError(
                    f"reserved_mask must fit in {POOL_SIZE} bits, got {reserved_mask!r}"
                )
        if allocated_mask is not None:
            _require_int(allocated_mask, "allocated_mask")
            if not 0 <= allocated_mask <= MAX_FREE_BITMAP:
                raise LegalDomainError(
                    f"allocated_mask must fit in {POOL_SIZE} bits, got {allocated_mask!r}"
                )
        if reserved_mask is not None and allocated_mask is not None:
            overlap = reserved_mask & allocated_mask
            if overlap:
                raise LegalDomainError(
                    f"reserved_mask and allocated_mask overlap at 0x{overlap:x}"
                )
        if reserved_mask is not None:
            cleared_reserved = reserved_mask & ~self.free_bitmap
            if cleared_reserved:
                raise LegalDomainError(
                    "reserved cached slots must keep free_bitmap=1; "
                    f"cleared reserved bits=0x{cleared_reserved:x}"
                )
        if allocated_mask is not None:
            still_free_allocated = allocated_mask & self.free_bitmap
            if still_free_allocated:
                raise LegalDomainError(
                    "allocated slots must keep free_bitmap=0; "
                    f"allocated bits still 1=0x{still_free_allocated:x}"
                )
        return self

    def as_drive(self) -> dict[str, int]:
        return {
            "io_freeBitmap": self.free_bitmap,
            "io_allocateCount": self.allocate_count,
        }


@dataclass(frozen=True)
class CandidateSnapshot:
    """Immutable view of io_allocateSlot_0..2 and io_canAllocate_0..2."""

    allocate_slots: tuple[int, int, int]
    can_allocate: tuple[bool, bool, bool]
    tick: int | None = None
    phase: str | None = None

    def __post_init__(self) -> None:
        if len(self.allocate_slots) != ALLOC_WIDTH:
            raise LegalDomainError("allocate_slots must contain three entries")
        if len(self.can_allocate) != ALLOC_WIDTH:
            raise LegalDomainError("can_allocate must contain three entries")
        slots = tuple(_require_int(slot, "allocate_slot") for slot in self.allocate_slots)
        for index, slot in enumerate(slots):
            if not 0 <= slot <= MAX_SLOT_ID:
                raise LegalDomainError(
                    f"allocate_slot[{index}] must fit in {SLOT_WIDTH} bits, got {slot!r}"
                )
        raw_flags = tuple(self.can_allocate)
        for index, flag in enumerate(raw_flags):
            if not isinstance(flag, (bool, int)) or int(flag) not in (0, 1):
                raise LegalDomainError(
                    f"can_allocate[{index}] must be 0/1 or bool, got {flag!r}"
                )
        flags = tuple(bool(flag) for flag in raw_flags)
        object.__setattr__(self, "allocate_slots", slots)
        object.__setattr__(self, "can_allocate", flags)

    @classmethod
    def from_port_fields(cls, fields: Mapping[str, Any]) -> "CandidateSnapshot":
        """Build an expected snapshot from exact output-port field names."""

        mapping = _require_mapping(fields, "candidate fields")
        _check_exact_fields(mapping, CANDIDATE_PORT_FIELDS, "CandidateSnapshot")
        return cls(
            allocate_slots=tuple(
                mapping[f"io_allocateSlot_{index}"] for index in range(ALLOC_WIDTH)
            ),
            can_allocate=tuple(
                mapping[f"io_canAllocate_{index}"] for index in range(ALLOC_WIDTH)
            ),
        )

    def to_port_fields(self) -> dict[str, int]:
        fields: dict[str, int] = {}
        for index, slot in enumerate(self.allocate_slots):
            fields[f"io_allocateSlot_{index}"] = slot
        for index, flag in enumerate(self.can_allocate):
            fields[f"io_canAllocate_{index}"] = int(flag)
        return fields

    @property
    def can_bits(self) -> int:
        """Return lane0 as bit 0 in the 3-bit io_canAllocate pattern."""

        return sum((1 << index) for index, flag in enumerate(self.can_allocate) if flag)

    @property
    def is_contiguous_prefix(self) -> bool:
        seen_invalid = False
        for flag in self.can_allocate:
            if flag:
                if seen_invalid:
                    return False
            else:
                seen_invalid = True
        return True

    @property
    def valid_prefix_len(self) -> int:
        length = 0
        for flag in self.can_allocate:
            if not flag:
                break
            length += 1
        return length

    @property
    def valid_slots(self) -> tuple[int, ...]:
        return tuple(
            slot
            for slot, flag in zip(self.allocate_slots, self.can_allocate)
            if flag
        )

    def comparison_key(self) -> tuple[tuple[bool, bool, bool], tuple[int, ...]]:
        """Mask allocateSlot_r when canAllocate_r=0 (don't-care per contract)."""

        return (self.can_allocate, self.valid_slots)


@dataclass(frozen=True)
class CycleObservation:
    """All relevant channels captured at the same rising-edge event."""

    tick: int
    phase: str
    reset: bool
    request: CycleRequest
    outputs: CandidateSnapshot

    def __post_init__(self) -> None:
        _require_int(self.tick, "tick")
        if not isinstance(self.phase, str) or not self.phase:
            raise LegalDomainError("phase must be a non-empty string")
        if not isinstance(self.request, CycleRequest):
            raise TypeError("request must be a CycleRequest")
        if not isinstance(self.outputs, CandidateSnapshot):
            raise TypeError("outputs must be a CandidateSnapshot")
        object.__setattr__(self, "reset", bool(self.reset))

    @property
    def accepted(self) -> bool:
        """A valid transaction is accepted only when reset is low at the edge."""

        return not self.reset


class TransactionStage(str, Enum):
    """Explicit lifecycle stages of one caller transaction."""

    LAUNCHED = "launched"
    ACCEPTED = "accepted"
    RESPONDED = "responded"
    COMPLETED = "completed"


class CycleTransaction:
    """Handle recording launch/accept/response/completion of one request.

    - ``LAUNCHED``: fields validated and driven to the request channel for the
      next rising edge; the DUT has not sampled it yet.
    - ``ACCEPTED``: the rising edge sampled the identical request with reset
      low.  Acceptance is not response comparison or completion.
    - ``RESPONDED``: the immutable same-edge candidate snapshot was read as
      the transaction response.
    - ``COMPLETED``: the response was compared with an independent expected
      snapshot and the checker obligation was recorded.
    """

    def __init__(self, sequence: int, request: CycleRequest) -> None:
        if not isinstance(request, CycleRequest):
            raise TypeError("transaction requires a CycleRequest")
        self.sequence = sequence
        self.request = request
        self.stage = TransactionStage.LAUNCHED
        self.accepted_tick: int | None = None
        self.accepted_phase: str | None = None
        self.completed_tick: int | None = None
        self._observation: CycleObservation | None = None
        self._expected: CandidateSnapshot | None = None

    @property
    def launched(self) -> bool:
        return True

    @property
    def accepted(self) -> bool:
        return self.stage in (
            TransactionStage.ACCEPTED,
            TransactionStage.RESPONDED,
            TransactionStage.COMPLETED,
        )

    @property
    def responded(self) -> bool:
        return self.stage in (
            TransactionStage.RESPONDED,
            TransactionStage.COMPLETED,
        )

    @property
    def completed(self) -> bool:
        return self.stage is TransactionStage.COMPLETED

    @property
    def observation(self) -> CycleObservation:
        if self._observation is None:
            raise TransactionError("transaction has not been accepted")
        return self._observation

    @property
    def response(self) -> CandidateSnapshot:
        if not self.responded or self._observation is None:
            raise TransactionError(
                "transaction response is not available before the RESPONDED stage"
            )
        return self._observation.outputs

    @property
    def expected(self) -> CandidateSnapshot | None:
        return self._expected

    def mark_accepted(self, observation: CycleObservation) -> None:
        if self.stage is not TransactionStage.LAUNCHED:
            raise TransactionError(
                f"cannot accept transaction from stage {self.stage.value}"
            )
        if not isinstance(observation, CycleObservation):
            raise TypeError("acceptance requires a CycleObservation")
        if observation.request != self.request:
            raise TransactionError(
                "accepted request does not match launched request: "
                f"launched={self.request}, sampled={observation.request}"
            )
        if observation.reset:
            raise LegalDomainError(
                "transaction launched while reset was asserted; reset-period valid "
                "transactions are out-of-domain"
            )
        self._observation = observation
        self.accepted_tick = observation.tick
        self.accepted_phase = observation.phase
        self.stage = TransactionStage.ACCEPTED

    def mark_responded(self) -> CandidateSnapshot:
        if self.stage is TransactionStage.LAUNCHED:
            raise TransactionError("cannot read response before acceptance")
        if self.stage is TransactionStage.COMPLETED:
            assert self._observation is not None
            return self._observation.outputs
        self.stage = TransactionStage.RESPONDED
        assert self._observation is not None
        return self._observation.outputs

    def mark_completed(self, expected: CandidateSnapshot) -> None:
        if not isinstance(expected, CandidateSnapshot):
            raise TypeError("completion requires a CandidateSnapshot expected")
        if self.stage in (TransactionStage.LAUNCHED, TransactionStage.ACCEPTED):
            raise TransactionError("cannot complete before response is read")
        if self.stage is TransactionStage.COMPLETED:
            raise TransactionError("transaction already completed")
        self._expected = expected
        assert self._observation is not None
        self.completed_tick = self._observation.tick
        self.stage = TransactionStage.COMPLETED
