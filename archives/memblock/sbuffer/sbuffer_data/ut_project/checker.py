"""Independent snapshot comparison helpers for SbufferData.

Expected values come from the input-history ModelSnapshot, never from the DUT.
Comparison covers all 1024 mask bits and every known data byte.  Unwritten data
bytes are excluded through the model's known ledger.  Actual readable widths are
taken from the sampled Bundle leaves; a truncated output is compared on its
readable bits and recorded in width_gaps, while a restored output is compared
automatically by the same path.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .model import ModelSnapshot
from .transactions import BYTES, LANES, ROWS

TOTAL_BYTES = ROWS * LANES * BYTES
UNKNOWN_ACTUAL = "<X>"


@dataclass(frozen=True)
class SnapshotComparison:
    expected: dict[str, tuple[Any, ...]]
    actual: dict[str, tuple[Any, ...]]
    width_gaps: tuple[tuple[str, int, int], ...]

    @property
    def has_width_gaps(self) -> bool:
        return bool(self.width_gaps)


def _logic_value_int(leaf: Any) -> int | None:
    """Convert a LogicValue leaf to int, preserving X/Z as None."""
    if not getattr(leaf, "is_known", True):
        return None
    try:
        return int(leaf.as_int())
    except Exception:
        return None


def compare_snapshot(
    state: ModelSnapshot,
    snapshot: Any,
    spec_widths: Mapping[str, int],
) -> SnapshotComparison:
    """Build full expected/actual structures for one output snapshot."""
    data_expected: list[Any] = [None] * TOTAL_BYTES
    data_actual: list[Any] = [None] * TOTAL_BYTES
    mask_expected: list[Any] = [None] * TOTAL_BYTES
    mask_actual: list[Any] = [None] * TOTAL_BYTES
    width_gaps: list[tuple[str, int, int]] = []

    for line in range(ROWS):
        for lane in range(LANES):
            for byte in range(BYTES):
                idx = (line * LANES + lane) * BYTES + byte
                data_leaf = snapshot["data"][f"d_{line}_{lane}_{byte}"]
                mask_leaf = snapshot["mask"][f"m_{line}_{lane}_{byte}"]
                data_width = int(data_leaf.width)
                mask_width = int(mask_leaf.width)

                data_name = f"io_dataOut_{line}_{lane}_{byte}"
                mask_name = f"io_maskOut_{line}_{lane}_{byte}"
                data_spec = int(spec_widths[data_name])
                mask_spec = int(spec_widths[mask_name])
                if data_width != data_spec:
                    width_gaps.append((data_name, data_spec, data_width))
                if mask_width != mask_spec:
                    width_gaps.append((mask_name, mask_spec, mask_width))

                # Data byte: compare only bytes the model marks as known.
                if state.known[idx] and data_width > 0:
                    compare_bits = min(data_width, data_spec)
                    bit_mask = (1 << compare_bits) - 1
                    data_expected[idx] = state.data[idx] & bit_mask
                    actual_value = _logic_value_int(data_leaf)
                    if actual_value is None:
                        data_actual[idx] = UNKNOWN_ACTUAL
                    else:
                        data_actual[idx] = actual_value & bit_mask
                # else: unknown or unreadable byte stays None on both sides.

                # Mask bit: always part of the contract when readable.
                if mask_width > 0:
                    mask_expected[idx] = state.mask[idx] & 1
                    actual_mask = _logic_value_int(mask_leaf)
                    if actual_mask is None:
                        mask_actual[idx] = UNKNOWN_ACTUAL
                    else:
                        mask_actual[idx] = actual_mask & 1

    return SnapshotComparison(
        expected={"data": tuple(data_expected), "mask": tuple(mask_expected)},
        actual={"data": tuple(data_actual), "mask": tuple(mask_actual)},
        width_gaps=tuple(width_gaps),
    )


__all__ = ["SnapshotComparison", "compare_snapshot", "UNKNOWN_ACTUAL"]
