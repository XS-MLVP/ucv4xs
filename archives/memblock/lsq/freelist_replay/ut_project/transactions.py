"""Immutable transaction records for one BitMapFreeList_2 clock cycle.

The unit of interaction is a single rising clock edge with the three caller
inputs (reset, io_freeBitmap, io_allocateCount) and the three combinational
offer outputs (io_allocateSlot_0..2).  Records reject missing/extra fields and
out-of-width values instead of silently padding them with zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

POOL_SIZE = 36
ALLOC_WIDTH = 3
WINDOW_SIZE = 6
FULL_MASK = (1 << POOL_SIZE) - 1
INITIAL_RESERVED_MASK = (1 << WINDOW_SIZE) - 1  # slots 0..5 reserved after reset

REQUEST_FIELD_NAMES = (
    "reset",
    "free_bitmap",
    "allocate_count",
)

SNAPSHOT_FIELD_NAMES = (
    "clock",
    "reset",
    "io_freeBitmap",
    "io_allocateCount",
    "io_allocateSlot_0",
    "io_allocateSlot_1",
    "io_allocateSlot_2",
)

_SNAPSHOT_WIDTHS = {
    "clock": 1,
    "reset": 1,
    "io_freeBitmap": POOL_SIZE,
    "io_allocateCount": 2,
    "io_allocateSlot_0": 6,
    "io_allocateSlot_1": 6,
    "io_allocateSlot_2": 6,
}


def _int_in_range(label: str, value: Any, width: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label}: expected int, got {type(value).__name__}")
    upper = 1 << width
    if not 0 <= value < upper:
        raise ValueError(
            f"{label}: value {value} outside {width}-bit range 0..{upper - 1}"
        )
    return value


@dataclass(frozen=True, slots=True)
class CycleRequest:
    """Caller drive for one rising clock edge.

    All three port fields are required: a missing field is a construction
    error rather than a silently zero-padded pin value. Width/type checks use
    the real exported port widths.
    """

    reset: int
    free_bitmap: int
    allocate_count: int

    def __post_init__(self) -> None:
        _int_in_range("CycleRequest.reset", self.reset, 1)
        _int_in_range("CycleRequest.free_bitmap", self.free_bitmap, POOL_SIZE)
        _int_in_range("CycleRequest.allocate_count", self.allocate_count, 2)

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "CycleRequest":
        """Build from an exact field mapping, rejecting missing/unknown keys."""
        if not isinstance(value, Mapping):
            raise ValueError(
                f"CycleRequest requires a mapping, got {type(value).__name__}"
            )
        keys = set(value.keys())
        expected = set(REQUEST_FIELD_NAMES)
        missing = tuple(name for name in REQUEST_FIELD_NAMES if name not in keys)
        extra = tuple(sorted(keys - expected))
        if missing or extra:
            raise ValueError(
                f"CycleRequest field mismatch: missing={missing}, extra={extra}"
            )
        return cls(
            **{name: value[name] for name in REQUEST_FIELD_NAMES}
        )


@dataclass(frozen=True, slots=True)
class CycleSnapshot:
    """Immutable pre-edge observation of all real DUT pins."""

    clock: int
    reset: int
    io_freeBitmap: int
    io_allocateCount: int
    io_allocateSlot_0: int
    io_allocateSlot_1: int
    io_allocateSlot_2: int

    def __post_init__(self) -> None:
        for name, width in _SNAPSHOT_WIDTHS.items():
            _int_in_range(f"CycleSnapshot.{name}", getattr(self, name), width)

    @staticmethod
    def _plain_int(name: str, value: Any) -> int:
        if isinstance(value, bool):
            raise ValueError(f"CycleSnapshot.{name}: bool is not a logic value")
        if isinstance(value, int):
            return value
        raw = getattr(value, "value", None)
        if isinstance(raw, int):
            x_mask = getattr(value, "x_mask", 0)
            try:
                unknown = int(x_mask) != 0
            except (TypeError, ValueError):
                unknown = bool(x_mask)
            if unknown:
                raise ValueError(f"CycleSnapshot.{name}: X/Z value is not known")
            return raw
        raise ValueError(
            f"CycleSnapshot.{name}: expected int-like logic value, got {type(value).__name__}"
        )

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "CycleSnapshot":
        if not isinstance(value, Mapping):
            raise ValueError(
                f"CycleSnapshot requires a mapping, got {type(value).__name__}"
            )
        keys = set(value.keys())
        expected = set(SNAPSHOT_FIELD_NAMES)
        missing = tuple(name for name in SNAPSHOT_FIELD_NAMES if name not in keys)
        extra = tuple(sorted(keys - expected))
        if missing or extra:
            raise ValueError(
                f"CycleSnapshot field mismatch: missing={missing}, extra={extra}"
            )
        return cls(
            **{
                name: cls._plain_int(name, value[name])
                for name in SNAPSHOT_FIELD_NAMES
            }
        )

    @classmethod
    def from_ports(cls, value: Mapping[str, Any]) -> "CycleSnapshot":
        """Build from a full BitMapFreeList2Ports BundleValue."""
        if hasattr(value, "as_dict"):
            value = value.as_dict()
        return cls.from_mapping(value)

    @property
    def slots(self) -> tuple[int, int, int]:
        return (
            self.io_allocateSlot_0,
            self.io_allocateSlot_1,
            self.io_allocateSlot_2,
        )

    @property
    def request(self) -> CycleRequest:
        return CycleRequest(
            reset=self.reset,
            free_bitmap=self.io_freeBitmap,
            allocate_count=self.io_allocateCount,
        )


@dataclass(frozen=True, slots=True)
class OfferResponse:
    """Pre-edge combinational response from the DUT.

    The DUT has no ready/valid handshake: the response is the combinational
    offer sampled before the rising edge (all three slot pins plus the valid
    prefix length derived from the independent ledger).
    """

    valid_prefix: tuple[int, ...]
    slots: tuple[int, int, int]

    def __post_init__(self) -> None:
        if len(self.slots) != 3:
            raise ValueError(f"OfferResponse needs 3 slot values, got {len(self.slots)}")
        for rank, slot in enumerate(self.slots):
            _int_in_range(f"OfferResponse.slots[{rank}]", slot, 6)
        if len(self.valid_prefix) > 3:
            raise ValueError(
                f"OfferResponse valid prefix length {len(self.valid_prefix)} exceeds 3"
            )
        for rank, slot in enumerate(self.valid_prefix):
            _int_in_range(f"OfferResponse.valid_prefix[{rank}]", slot, 6)

    @property
    def valid_slots(self) -> tuple[int, ...]:
        """The compared prefix of offered slots (rank < valid prefix length)."""
        return self.slots[: len(self.valid_prefix)]


@dataclass(frozen=True, slots=True)
class CycleOutcome:
    """Result of one checked and committed cycle.

    Phase distinction for this no-handshake DUT:
    - emitted: request was driven for the cycle (request emission);
    - accepted: a legal request is consumed unconditionally at the rising edge
      (there is no ready/valid rejection path);
    - response: pre-edge combinational OfferResponse captured at DriveStable
      and compared against the independent ledger;
    - completed: the edge transition was committed into the ledger; the
      bounded completion obligation is settled separately by env.finish.
    """

    request: CycleRequest
    snapshot: CycleSnapshot
    expected_valid_prefix: tuple[int, ...]
    step: Any
    kind: str

    @property
    def emitted(self) -> CycleRequest:
        """The request that was emitted for this cycle."""
        return self.request

    @property
    def accepted(self) -> bool:
        """Legal request accepted at the rising edge (no handshake refusal)."""
        return True

    @property
    def accepted_slots(self) -> tuple[int, ...]:
        """Slots confirmed and consumed by this rising edge."""
        return tuple(self.step.allocated_slots)

    @property
    def response(self) -> OfferResponse:
        """Pre-edge combinational offer response."""
        return OfferResponse(
            valid_prefix=tuple(self.expected_valid_prefix),
            slots=self.snapshot.slots,
        )
