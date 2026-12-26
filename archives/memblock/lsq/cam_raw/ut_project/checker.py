"""Environment-level checker for observed 2 x 56-bit CAM mask snapshots.

The checker compares complete 56-slot mask vectors for both query ports and
reports the first differing (port, slot) locations.  Expected values are
provided by an independent caller/model; this module never reads DUT internals
or derives expected values from the observed output.
"""

from __future__ import annotations

from dataclasses import dataclass

from transactions import MASK_WIDTH, NUM_QUERY_PORTS, MaskSnapshot


@dataclass(frozen=True)
class MaskDifference:
    port: int
    slot: int
    expected: int
    actual: int


class MaskMismatch(AssertionError):
    """Complete 56-bit mask comparison failed for one or both query ports."""

    def __init__(self, context: str, differences: tuple[MaskDifference, ...]):
        self.context = context
        self.differences = differences
        detail = ", ".join(
            f"port={diff.port} slot={diff.slot} expected={diff.expected} "
            f"actual={diff.actual}"
            for diff in differences[:12]
        )
        super().__init__(f"{context}: {len(differences)} mask bit(s) differ: {detail}")


def _expected_masks(expected: MaskSnapshot | tuple[int, int]) -> tuple[int, int]:
    if isinstance(expected, MaskSnapshot):
        return expected.port_masks
    if isinstance(expected, tuple) and len(expected) == NUM_QUERY_PORTS:
        for index, value in enumerate(expected):
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"expected mask[{index}] must be an integer")
            if value < 0 or value >= (1 << MASK_WIDTH):
                raise ValueError(f"expected mask[{index}] exceeds {MASK_WIDTH} bits")
        return expected[0], expected[1]
    raise TypeError("expected must be a MaskSnapshot or a pair of 56-bit integers")


class MaskChecker:
    """Strict full-vector comparator with bounded mismatch diagnostics."""

    def __init__(self, name: str = "mask_checker") -> None:
        self.name = name
        self.checked = 0
        self.mismatches = 0

    def check(
        self,
        expected: MaskSnapshot | tuple[int, int],
        actual: MaskSnapshot,
        *,
        context: str = "",
    ) -> None:
        if not isinstance(actual, MaskSnapshot):
            raise TypeError("actual must be a MaskSnapshot")
        expected_masks = _expected_masks(expected)
        actual_masks = actual.port_masks
        differences: list[MaskDifference] = []
        for port in range(NUM_QUERY_PORTS):
            expected_mask = expected_masks[port]
            actual_mask = actual_masks[port]
            if expected_mask == actual_mask:
                continue
            for slot in range(MASK_WIDTH):
                expected_bit = (expected_mask >> slot) & 1
                actual_bit = (actual_mask >> slot) & 1
                if expected_bit != actual_bit:
                    differences.append(MaskDifference(port, slot, expected_bit, actual_bit))
        self.checked += 1
        if differences:
            self.mismatches += 1
            label = f"{self.name}: {context}" if context else self.name
            raise MaskMismatch(label, tuple(differences))

    def check_slot_mask(
        self,
        expected: MaskSnapshot | tuple[int, int],
        actual: MaskSnapshot,
        *,
        port: int,
        slot_mask: int,
        context: str = "",
    ) -> None:
        """Compare only the selected slots (used by bounded interaction checks)."""
        if not isinstance(actual, MaskSnapshot):
            raise TypeError("actual must be a MaskSnapshot")
        if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port < NUM_QUERY_PORTS:
            raise ValueError(f"invalid query port: {port}")
        if slot_mask < 0 or slot_mask >= (1 << MASK_WIDTH):
            raise ValueError("slot_mask must fit in 56 bits")
        expected_masks = _expected_masks(expected)
        expected_mask = expected_masks[port] & slot_mask
        actual_mask = actual.port_masks[port] & slot_mask
        differences = []
        for slot in range(MASK_WIDTH):
            expected_bit = (expected_mask >> slot) & 1
            actual_bit = (actual_mask >> slot) & 1
            if expected_bit != actual_bit:
                differences.append(MaskDifference(port, slot, expected_bit, actual_bit))
        self.checked += 1
        if differences:
            self.mismatches += 1
            label = f"{self.name}: {context}" if context else self.name
            raise MaskMismatch(label, tuple(differences))
