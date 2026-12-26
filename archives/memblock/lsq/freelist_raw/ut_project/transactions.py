"""Transaction types, legal-domain helpers and API receipts for BitMapFreeList_1.

Every clock cycle drives one immutable request (reset, freeBitmap,
allocateCount) and observes one immutable all-channel snapshot on the same
rising-edge consumption path. All request fields are required; missing or
unknown fields and out-of-range values raise instead of being defaulted to
zero. The DUT has no valid/ready handshake: a request is emitted before the
rising edge, accepted at the rising edge that samples the inputs, and its
same-edge response is compared and completed after that edge.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

SLOT_COUNT = 56
ALLOC_WIDTH = 3
WINDOW_SIZE = 6
ALL_FREE_BITMAP = (1 << SLOT_COUNT) - 1
RESERVED_ONLY_BITMAP = (1 << WINDOW_SIZE) - 1
COUNT_MAX = ALLOC_WIDTH

REQUEST_FIELDS = ("reset", "free_bitmap", "allocate_count")
SNAPSHOT_FIELDS = (
    "clock",
    "reset",
    "io_freeBitmap",
    "io_allocateCount",
    "io_canAllocate_0",
    "io_canAllocate_1",
    "io_canAllocate_2",
    "io_allocateSlot_0",
    "io_allocateSlot_1",
    "io_allocateSlot_2",
)
REQUIRED_SNAPSHOT_FIELDS = tuple(
    name for name in SNAPSHOT_FIELDS if name != "clock"
)


class TransactionError(ValueError):
    """Base error for malformed transactions or snapshots."""


class LegalDomainError(TransactionError):
    """Raised when a request violates the producer legal input domain."""


@dataclass(frozen=True)
class BitMapCycleRequest:
    reset: int
    free_bitmap: int
    allocate_count: int

    def __post_init__(self) -> None:
        if type(self.reset) is not int or self.reset not in (0, 1):
            raise TransactionError(f"reset must be 0 or 1, got {self.reset!r}")
        if type(self.free_bitmap) is not int:
            raise TransactionError(f"free_bitmap must be int, got {self.free_bitmap!r}")
        if not 0 <= self.free_bitmap < (1 << SLOT_COUNT):
            raise TransactionError(
                f"free_bitmap out of {SLOT_COUNT}-bit range: {self.free_bitmap!r}"
            )
        if type(self.allocate_count) is not int:
            raise TransactionError(
                f"allocate_count must be int, got {self.allocate_count!r}"
            )
        if not 0 <= self.allocate_count <= COUNT_MAX:
            raise TransactionError(
                f"allocate_count must be 0..{COUNT_MAX}, got {self.allocate_count!r}"
            )

    @classmethod
    def from_mapping(cls, values: Mapping[str, Any]) -> "BitMapCycleRequest":
        """Build a request from a mapping, rejecting missing or unknown keys."""
        if not isinstance(values, Mapping):
            raise TransactionError(
                f"request mapping must be a mapping, got {type(values).__name__}"
            )
        unknown = sorted(set(values) - set(REQUEST_FIELDS))
        if unknown:
            raise TransactionError("unknown request field(s): " + ", ".join(unknown))
        missing = [name for name in REQUEST_FIELDS if name not in values]
        if missing:
            raise TransactionError(
                "missing required request field(s): " + ", ".join(missing)
            )
        return cls(
            reset=values["reset"],
            free_bitmap=values["free_bitmap"],
            allocate_count=values["allocate_count"],
        )

    def as_pins(self) -> dict[str, int]:
        return {
            "reset": self.reset,
            "io_freeBitmap": self.free_bitmap,
            "io_allocateCount": self.allocate_count,
        }


@dataclass(frozen=True)
class CycleSnapshot:
    tick: int
    phase: str
    reset: int
    free_bitmap: int
    allocate_count: int
    can_allocate: tuple[int, int, int]
    allocate_slots: tuple[int, int, int]

    @property
    def effective_candidates(self) -> int:
        count = 0
        for bit in self.can_allocate:
            if bit == 1:
                count += 1
            else:
                break
        return count

    @property
    def valid_ranks(self) -> tuple[int, ...]:
        return tuple(rank for rank, bit in enumerate(self.can_allocate) if bit == 1)

    @property
    def valid_slots(self) -> tuple[int, ...]:
        return tuple(
            self.allocate_slots[rank]
            for rank in self.valid_ranks
        )

    @classmethod
    def from_bundle_value(
        cls,
        value: Mapping[str, Any],
        *,
        tick: int,
        phase: str,
    ) -> "CycleSnapshot":
        if not isinstance(value, Mapping):
            raise TransactionError(
                f"bundle snapshot must be a mapping, got {type(value).__name__}"
            )
        unexpected = sorted(set(value) - set(SNAPSHOT_FIELDS))
        if unexpected:
            raise TransactionError(
                "bundle snapshot has unexpected field(s): " + ", ".join(unexpected)
            )
        missing = [name for name in REQUIRED_SNAPSHOT_FIELDS if name not in value]
        if missing:
            raise TransactionError(
                "bundle snapshot missing field(s): " + ", ".join(missing)
            )
        return cls(
            tick=int(tick),
            phase=phase,
            reset=int(value["reset"]),
            free_bitmap=int(value["io_freeBitmap"]),
            allocate_count=int(value["io_allocateCount"]),
            can_allocate=(
                int(value["io_canAllocate_0"]),
                int(value["io_canAllocate_1"]),
                int(value["io_canAllocate_2"]),
            ),
            allocate_slots=(
                int(value["io_allocateSlot_0"]),
                int(value["io_allocateSlot_1"]),
                int(value["io_allocateSlot_2"]),
            ),
        )


@dataclass(frozen=True)
class CycleReceipt:
    """One emitted, accepted, compared and completed transaction cycle.

    offered_index is the 1-based offer count recorded before driving;
    accepted_tick is the rising edge that sampled the request inputs;
    response is the same-edge post-edge all-channel snapshot; outstanding is
    the remaining obligation count after completion. A failed comparison raises
    before a receipt is returned and leaves the checker obligation imbalance
    visible to finish().
    """

    request: BitMapCycleRequest
    offered_index: int
    accepted: bool
    accepted_tick: int
    pre_snapshot: CycleSnapshot
    response: CycleSnapshot
    completed: bool
    outstanding: int
