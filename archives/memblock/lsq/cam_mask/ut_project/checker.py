"""Independent observation checker for LqMaskModule.

Comparison policy
-----------------

The DUT has no handshake or valid/ready response.  At every selected phase
the monitor captures an immutable snapshot of both 16-bit query masks and the
complete 2x56-bit combinational candidate vectors.  Expected vectors are
supplied by an independent oracle/model (or literal expectations in facility
self-tests); the checker never reads DUT internal registers or derives
expected values from the actual outputs.

``ExpectedQuery.known_slots`` is the bit mask of slots whose stored value is
known from legal write history.  Unwritten slots remain unknown (M-INIT is
open) and are masked out of the comparison; a masked slot is never silently
treated as a zero expectation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

from toffee import Scoreboard, ScoreboardError, ScoreboardMismatch

from transactions import (
    CycleInput,
    CycleObservation,
    FULL_MASK,
    NUM_SLOTS,
    PortSnapshot,
    SLOT_MASK,
    TransactionError,
)


@dataclass(frozen=True)
class ExpectedQuery:
    """Expected 2x56-bit candidate vectors with a known-slot mask."""

    masks: Tuple[int, int]
    known_slots: int = SLOT_MASK

    def __post_init__(self) -> None:
        if not isinstance(self.masks, tuple) or len(self.masks) != 2:
            raise TransactionError("expected masks must be a tuple of two ints")
        for index, value in enumerate(self.masks):
            if isinstance(value, bool) or not isinstance(value, int):
                raise TransactionError(f"expected mask {index} must be int")
            if not 0 <= value <= SLOT_MASK:
                raise TransactionError(
                    f"expected mask {index} must be in 0..0x{SLOT_MASK:x}, got {value}"
                )
        if isinstance(self.known_slots, bool) or not isinstance(self.known_slots, int):
            raise TransactionError("known_slots must be an int bitmask")
        if not 0 <= self.known_slots <= SLOT_MASK:
            raise TransactionError("known_slots must be a 56-bit mask")

    def masked(self) -> Tuple[int, int]:
        return (
            self.masks[0] & self.known_slots,
            self.masks[1] & self.known_slots,
        )


class LqMaskChecker:
    """Scoreboard-backed comparator for LqMaskModule observations."""

    def __init__(self, name: str = "lqmask_checker") -> None:
        self.name = name
        self.scoreboard = Scoreboard(name)
        self.query_checks = 0
        self.input_checks = 0

    def check_query(
        self,
        expected: ExpectedQuery | Tuple[int, int],
        actual: PortSnapshot,
        *,
        port: Optional[int] = None,
        known_slots: int = SLOT_MASK,
        label: str = "",
    ) -> None:
        """Compare the complete 2x56-bit query result of a snapshot.

        Args:
            expected: ExpectedQuery or explicit (mask0, mask1) tuple.
            actual: Immutable snapshot from the monitor.
            port: Optional query port index to restrict comparison to one port.
            known_slots: 56-bit known-slot mask when a raw tuple is passed.
            label: Optional contextual label included only when errors surface.
        """
        if not isinstance(actual, PortSnapshot):
            raise TypeError("actual must be a PortSnapshot")
        if isinstance(expected, ExpectedQuery):
            exp_masks = expected.masked()
            mask = expected.known_slots
        else:
            exp_masks = (
                expected[0] & known_slots,
                expected[1] & known_slots,
            )
            mask = known_slots
        if port is not None:
            if port not in (0, 1):
                raise TransactionError(f"query port must be 0 or 1, got {port!r}")
            self.scoreboard.check(
                expected=exp_masks[port],
                actual=actual.result_masks[port] & mask,
                context=None,
            )
        else:
            actual_masks = (
                actual.result_masks[0] & mask,
                actual.result_masks[1] & mask,
            )
            self.scoreboard.check(
                expected=exp_masks,
                actual=actual_masks,
                context=None,
            )
        self.query_checks += 1

    def check_observation(
        self,
        expected: ExpectedQuery | Tuple[int, int],
        observation: CycleObservation,
        *,
        known_slots: int = SLOT_MASK,
    ) -> None:
        """Compare both pre-edge and post-edge snapshots of one driven cycle."""
        self.check_query(expected, observation.pre, known_slots=known_slots)
        self.check_query(expected, observation.post, known_slots=known_slots)

    def check_inputs(self, request: CycleInput, snapshot: PortSnapshot) -> None:
        """Verify the monitored input pins match the driven transaction."""
        if not isinstance(request, CycleInput):
            raise TypeError("request must be CycleInput")
        if not isinstance(snapshot, PortSnapshot):
            raise TypeError("snapshot must be PortSnapshot")
        expected = (
            request.port_inputs()[0],
            request.port_inputs()[1],
            request.port_inputs()[2],
            tuple(request.query_masks),
        )
        actual = (
            tuple(snapshot.wen),
            tuple(snapshot.waddr),
            tuple(snapshot.wdata),
            tuple(snapshot.query_masks),
        )
        self.scoreboard.check(expected=expected, actual=actual, context=None)
        self.input_checks += 1

    def check_value(self, expected, actual) -> None:
        """Generic direct comparison for non-vector fields via the same board."""
        self.scoreboard.check(expected=expected, actual=actual, context=None)

    @property
    def checked(self) -> int:
        return self.scoreboard.status.checked
