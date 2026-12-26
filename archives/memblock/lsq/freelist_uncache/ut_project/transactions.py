"""Transaction and snapshot types for the BitMapFreeList_3 Toffee UT environment.

The DUT has no valid/ready handshake.  Each clock beat is described by the
level-sampled inputs `io_freeBitmap` and `io_allocateCount` and the
combinational outputs `io_canAllocate_0..2` / `io_allocateSlot_0..2`.
`io_canAllocate_rank=0` makes the corresponding `io_allocateSlot_rank`
don't-care: valid offers are selected only through `valid_offers`, never by
reading raw slot fields outside the valid prefix.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import LogicValue

FREE_BITMAP_WIDTH = 16
ALLOCATE_COUNT_WIDTH = 2
ALLOCATE_SLOT_WIDTH = 4
ALLOCATE_RANKS = 3
SLOT_COUNT = 16
WINDOW_SIZE = 6
ALL_SLOT_MASK = (1 << SLOT_COUNT) - 1
CONTIGUOUS_PREFIX_VALUES = (0, 1, 3, 7)


class TransactionError(ValueError):
    """Raised when a transaction or snapshot field violates the interface."""


class MissingFieldError(TransactionError):
    """A required snapshot field is absent; fields are never default-filled."""


class SnapshotFieldError(TransactionError):
    """A snapshot field has an out-of-width value."""


def _to_int(value: Any, name: str) -> int:
    if isinstance(value, LogicValue):
        if not value.is_known:
            raise SnapshotFieldError(f"{name} contains unknown X/Z bits: {value!r}")
        return int(value.as_int())
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    try:
        return int(value)
    except (TypeError, ValueError) as error:
        raise SnapshotFieldError(f"{name} is not integer-compatible: {value!r}") from error


def _bounded_int(value: Any, name: str, maximum: int) -> int:
    integer = _to_int(value, name)
    if integer < 0 or integer > maximum:
        raise TransactionError(f"{name}={integer} outside legal width range 0..{maximum}")
    return integer


@dataclass(frozen=True)
class CycleRequest:
    """Request emission: one input beat driven before one rising clock edge.

    All three fields are required.  Width/value legality is checked here; the
    state-dependent legal domain (current valid prefix, held/reserved bitmap)
    is checked by the environment before the beat is emitted.  No field is
    silently defaulted.
    """

    free_bitmap: int
    allocate_count: int
    reset: int

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "free_bitmap", _bounded_int(self.free_bitmap, "free_bitmap", ALL_SLOT_MASK)
        )
        object.__setattr__(
            self, "allocate_count", _bounded_int(self.allocate_count, "allocate_count", 3)
        )
        object.__setattr__(self, "reset", _bounded_int(self.reset, "reset", 1))

    def drive_mapping(self) -> dict[str, int]:
        return {
            "reset": self.reset,
            "free_bitmap": self.free_bitmap,
            "allocate_count": self.allocate_count,
        }


def coerce_request(value: Any) -> CycleRequest:
    """Accept a CycleRequest or a mapping with the exact required input keys.

    A mapping must supply all three fields; missing or unknown keys raise
    TransactionError instead of being default-filled or ignored.
    """
    if isinstance(value, CycleRequest):
        return value
    if isinstance(value, Mapping):
        keys = set(value)
        required = {"free_bitmap", "allocate_count", "reset"}
        missing = sorted(required - keys)
        extra = sorted(keys - required)
        if missing or extra:
            raise TransactionError(
                f"CycleRequest shape mismatch: missing={missing}, extra={extra}"
            )
        return CycleRequest(
            free_bitmap=value["free_bitmap"],
            allocate_count=value["allocate_count"],
            reset=value["reset"],
        )
    raise TransactionError(f"expect CycleRequest or mapping, got {type(value).__name__}")


@dataclass(frozen=True)
class BeatSnapshot:
    """Immutable real-port snapshot captured at one contract sampling phase."""

    reset: int
    free_bitmap: int
    allocate_count: int
    can_allocate: int
    allocate_slots: tuple[int, int, int]
    clock: int | None = None
    tick: int | None = None
    phase: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "reset", _bounded_int(self.reset, "reset", 1))
        object.__setattr__(
            self, "free_bitmap", _bounded_int(self.free_bitmap, "free_bitmap", ALL_SLOT_MASK)
        )
        object.__setattr__(
            self, "allocate_count", _bounded_int(self.allocate_count, "allocate_count", 3)
        )
        object.__setattr__(
            self, "can_allocate", _bounded_int(self.can_allocate, "can_allocate", 7)
        )
        slots = tuple(self.allocate_slots)
        if len(slots) != ALLOCATE_RANKS:
            raise SnapshotFieldError(
                f"allocate_slots requires {ALLOCATE_RANKS} ranks, got {len(slots)}"
            )
        normalized = tuple(
            _bounded_int(slot, f"allocate_slot_{rank}", ALL_SLOT_MASK)
            for rank, slot in enumerate(slots)
        )
        object.__setattr__(self, "allocate_slots", normalized)

    @classmethod
    def from_bundle_value(
        cls,
        value: Any,
        *,
        tick: int | None = None,
        phase: Any = None,
    ) -> "BeatSnapshot":
        if hasattr(value, "as_dict"):
            values = dict(value.as_dict())
        elif isinstance(value, Mapping):
            values = dict(value)
        else:
            raise SnapshotFieldError(
                f"snapshot value must be a BundleValue or mapping, got {type(value).__name__}"
            )
        required = (
            "reset",
            "free_bitmap",
            "allocate_count",
            "allocate_slot_0",
            "allocate_slot_1",
            "allocate_slot_2",
            "can_allocate_0",
            "can_allocate_1",
            "can_allocate_2",
        )
        missing = [name for name in required if name not in values]
        if missing:
            raise MissingFieldError(
                "DUT snapshot is missing required fields: " + ", ".join(missing)
            )
        can_bits = tuple(
            _to_int(values[f"can_allocate_{rank}"], f"can_allocate_{rank}")
            for rank in range(ALLOCATE_RANKS)
        )
        for rank, bit in enumerate(can_bits):
            if bit not in (0, 1):
                raise SnapshotFieldError(
                    f"can_allocate_{rank}={bit} is not a single-bit value"
                )
        can_allocate = sum(bit << rank for rank, bit in enumerate(can_bits))
        slots = tuple(
            _to_int(values[f"allocate_slot_{rank}"], f"allocate_slot_{rank}")
            for rank in range(ALLOCATE_RANKS)
        )
        clock_value = (
            _to_int(values["clock"], "clock") if "clock" in values else None
        )
        return cls(
            reset=_to_int(values["reset"], "reset"),
            free_bitmap=_to_int(values["free_bitmap"], "free_bitmap"),
            allocate_count=_to_int(values["allocate_count"], "allocate_count"),
            can_allocate=can_allocate,
            allocate_slots=slots,
            clock=clock_value,
            tick=tick,
            phase=None if phase is None else str(phase),
        )

    @property
    def is_contiguous_prefix(self) -> bool:
        return self.can_allocate in CONTIGUOUS_PREFIX_VALUES

    @property
    def prefix_count(self) -> int:
        count = 0
        for rank in range(ALLOCATE_RANKS):
            if (self.can_allocate >> rank) & 1:
                count += 1
            else:
                break
        return count

    @property
    def valid_offers(self) -> tuple[int, ...]:
        """Slot values whose canAllocate rank is 1 (rank=0 is don't-care)."""
        return tuple(self.allocate_slots[rank] for rank in range(self.prefix_count))

    @property
    def consumed_offers(self) -> tuple[int, ...]:
        """Offers confirmed by allocateCount (must be within the valid prefix)."""
        if self.allocate_count > self.prefix_count:
            raise TransactionError(
                f"allocateCount={self.allocate_count} exceeds valid prefix "
                f"{self.prefix_count} (canAllocate=0b{self.can_allocate:03b})"
            )
        return tuple(self.allocate_slots[rank] for rank in range(self.allocate_count))

    def output_view(self) -> dict[str, Any]:
        """Compared view: valid prefix and only offers inside that prefix."""
        return {
            "can_allocate": self.can_allocate,
            "valid_offers": list(self.valid_offers),
        }

    def input_view(self) -> dict[str, int]:
        return {
            "reset": self.reset,
            "free_bitmap": self.free_bitmap,
            "allocate_count": self.allocate_count,
        }
