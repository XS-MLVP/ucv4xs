"""Independent candidate reference model for SelectOldest.

Basis: design specification requirements R-VALID-OR, R-SELECT-PAIR, R-COMPARE,
R-TIE, R-TREE and R-PAYLOAD.  Because the input inventory has no independent
documents (derive mode, documents: {}), the comparison predicate and tie
direction remain inferred candidate semantics, not confirmed requirements.

This model is written from the documented selection rule using explicit
branching rather than copying the generated RTL bitwise expression.  It never
reads DUT outputs or internal RTL nodes to construct expected values.
"""

from __future__ import annotations

from typing import Dict, List, Mapping, Optional, Sequence

from env.bundle import LANE_COUNT, PAYLOAD_FIELDS


def _rob_idx(lane: Mapping[str, int]):
    return (
        int(lane["robIdx_flag"]),
        int(lane["robIdx_value"]),
        int(lane["robIdx_isFormer"]),
    )


def is_older(left: Mapping[str, int], right: Mapping[str, int]) -> bool:
    """Candidate isOlder(left, right) predicate from R-COMPARE (inferred).

    Rule:
      * different robIdx_flag -> left is older when value_left >= value_right;
      * same robIdx_flag and different value -> left is older when value_left < value_right;
      * same flag and value -> left is older only when isFormer_left=1 and
        isFormer_right=0;
      * fully equal triple -> predicate false (right side wins, R-TIE).
    """
    flag_l, value_l, former_l = _rob_idx(left)
    flag_r, value_r, former_r = _rob_idx(right)
    if flag_l != flag_r:
        return value_l >= value_r
    if value_l != value_r:
        return value_l < value_r
    return bool(former_l and not former_r)


def _pick_pair(left_index: int, right_index: int, lanes: Sequence[Mapping[str, int]]):
    """Return (valid, selected_index) for one fixed pair; right wins on tie."""
    left = lanes[left_index]
    right = lanes[right_index]
    left_valid = bool(int(left.get("valid", 0)))
    right_valid = bool(int(right.get("valid", 0)))
    if left_valid and right_valid:
        return True, (left_index if is_older(left, right) else right_index)
    if left_valid:
        return True, left_index
    if right_valid:
        return True, right_index
    # Internal pair selection when both invalid is not observable at top level;
    # keep right as deterministic internal fallback but top valid is 0.
    return False, right_index


def select_oldest_index(lanes: Sequence[Mapping[str, int]]) -> Optional[int]:
    """Return the winning lane index using the fixed halving tree, or None."""
    lanes = list(lanes)
    if len(lanes) != LANE_COUNT:
        raise ValueError(f"expected {LANE_COUNT} lanes, got {len(lanes)}")
    left_valid, left_index = _pick_pair(0, 1, lanes)
    right_valid, right_index = _pick_pair(2, 3, lanes)
    if left_valid and right_valid:
        left = lanes[left_index]
        right = lanes[right_index]
        return left_index if is_older(left, right) else right_index
    if left_valid:
        return left_index
    if right_valid:
        return right_index
    return None


def expected_from_inputs(inputs: Sequence[Mapping[str, int]]) -> Dict[str, object]:
    """Compute independent expected output for one captured input snapshot.

    Returns {"valid": 0/1, "selected_index": int|None, "bits": dict|None}.
    When all lanes are invalid, bits is None because R-INVALID-BITS is open;
    only io_out_valid=0 is a required expectation.
    """
    lanes = list(inputs)
    for index, lane in enumerate(lanes):
        for field in ("valid", *PAYLOAD_FIELDS):
            if field not in lane:
                raise ValueError(f"lane {index} missing field {field} for model")
    selected = select_oldest_index(lanes)
    if selected is None:
        return {"valid": 0, "selected_index": None, "bits": None}
    payload = {field: int(lanes[selected][field]) for field in PAYLOAD_FIELDS}
    return {"valid": 1, "selected_index": selected, "bits": payload}


def expected_output_valid(inputs: Sequence[Mapping[str, int]]) -> int:
    return 1 if any(int(lane.get("valid", 0)) for lane in inputs[:LANE_COUNT]) else 0


__all__ = [
    "expected_from_inputs",
    "expected_output_valid",
    "is_older",
    "select_oldest_index",
]
