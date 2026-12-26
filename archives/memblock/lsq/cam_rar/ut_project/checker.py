"""Independent mask comparison chain for LqPAddrModule.

Uses Toffee Scoreboard in direct check mode to compare each expected mask
snapshot against the observed snapshot, masking out unwritten slots because
the DUT has no reset and their power-up contents are undefined (CAM-INIT).
"""

from __future__ import annotations

from toffee import Scoreboard

from transactions import (
    FULL_MASK,
    MASK_PORT_KEYS,
    MaskSnapshot,
    QueryKeys,
)


def _bit_slots(bits: int, limit: int = 10) -> list[int]:
    slots: list[int] = []
    remaining = bits
    while remaining and len(slots) < limit:
        lowest = remaining & -remaining
        slots.append(lowest.bit_length() - 1)
        remaining ^= lowest
    return slots


def _compare_mask_dicts(expected: dict[str, int], actual: dict[str, int]) -> None:
    differences: list[str] = []
    for key in MASK_PORT_KEYS:
        if key not in expected or key not in actual:
            raise AssertionError(
                f"mask snapshot is missing port {key!r}: "
                f"expected_keys={sorted(expected)}, actual_keys={sorted(actual)}"
            )
        exp = int(expected[key])
        act = int(actual[key])
        if exp != act:
            missing = exp & ~act
            extra = act & ~exp
            differences.append(
                f"{key}: expected=0x{exp:024x} actual=0x{act:024x} "
                f"missing_slots={_bit_slots(missing)} extra_slots={_bit_slots(extra)}"
            )
    if differences:
        raise AssertionError("LqPAddrModule mask mismatch: " + "; ".join(differences))


class MaskChecker:
    """Compare expected and actual mask snapshots through a Toffee Scoreboard."""

    def __init__(self, name: str = "lq_paddr_mask_checker") -> None:
        self.name = name
        self.scoreboard = Scoreboard(name, compare=_compare_mask_dicts)
        self.checks = 0
        self.last_tag: str | None = None

    def check(
        self,
        *,
        keys: QueryKeys,
        expected: MaskSnapshot,
        actual: MaskSnapshot,
        written_mask: int,
        tag: str = "",
    ) -> None:
        if not isinstance(keys, QueryKeys):
            raise TypeError(f"keys must be QueryKeys, got {type(keys).__name__}")
        if not isinstance(expected, MaskSnapshot) or not isinstance(actual, MaskSnapshot):
            raise TypeError("expected and actual must be MaskSnapshot instances")
        if not isinstance(written_mask, int) or written_mask < 0 or written_mask > FULL_MASK:
            raise ValueError(f"invalid written_mask: {written_mask!r}")

        expected_dict = expected.as_dict()
        actual_dict = actual.as_dict()
        for key in MASK_PORT_KEYS:
            outside = expected_dict[key] & ~written_mask
            if outside:
                raise AssertionError(
                    f"oracle expected bit(s) outside written mask for {key}: "
                    f"slots={_bit_slots(outside)}"
                )
        masked_actual = {
            key: actual_dict[key] & written_mask for key in MASK_PORT_KEYS
        }
        self.scoreboard.check(expected=expected_dict, actual=masked_actual)
        self.checks += 1
        self.last_tag = tag
