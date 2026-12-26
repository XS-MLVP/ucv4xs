"""Independent checker for SelectOldest combinational snapshots."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Mapping, Optional, Sequence

try:
    from .bundle import FIELD_WIDTHS, LANE_COUNT, PAYLOAD_FIELDS, PayloadEncodingError
except ImportError:  # pragma: no cover
    from env.bundle import FIELD_WIDTHS, LANE_COUNT, PAYLOAD_FIELDS, PayloadEncodingError


class CheckMismatch(AssertionError):
    """Comparison failure carrying structured field/bit mismatch details."""

    def __init__(self, message: str, mismatches: Sequence[Mapping[str, object]]):
        super().__init__(message)
        self.mismatches = tuple(mismatches)


@dataclass
class CheckStats:
    samples_checked: int = 0
    valid_samples: int = 0
    invalid_samples: int = 0
    fields_compared: int = 0
    bits_compared: int = 0
    mismatches: List[Dict[str, object]] = field(default_factory=list)
    invalid_observations: List[Dict[str, object]] = field(default_factory=list)


def _default_model(inputs):
    try:
        from model import expected_from_inputs
    except ImportError:  # pragma: no cover
        from env_model import expected_from_inputs
    return expected_from_inputs(inputs)


def _validate_lanes(inputs: Sequence[Mapping[str, int]]) -> None:
    lanes = list(inputs)
    if len(lanes) != LANE_COUNT:
        raise PayloadEncodingError(f"expected {LANE_COUNT} lanes, got {len(lanes)}")
    required = {"valid", *PAYLOAD_FIELDS}
    for index, lane in enumerate(lanes):
        missing = sorted(required - set(lane.keys()))
        if missing:
            raise PayloadEncodingError(
                f"snapshot lane {index} missing fields: " + ", ".join(missing)
            )


def _validate_bits(bits: Mapping[str, int], label: str) -> None:
    missing = sorted(set(PAYLOAD_FIELDS) - set(bits.keys()))
    if missing:
        raise PayloadEncodingError(
            f"{label} missing payload fields: " + ", ".join(missing)
        )


def _diff_bits(expected: int, actual: int, width: int) -> List[int]:
    diff = int(expected) ^ int(actual)
    return [bit for bit in range(width) if (diff >> bit) & 1]


class Checker:
    """Independent comparison and completion bookkeeping for SelectOldest."""

    def __init__(self, model_fn: Optional[Callable] = None):
        self._model_fn = model_fn or _default_model
        self.stats = CheckStats()

    def compare(self, expected: Mapping[str, object], actual: Mapping[str, object]) -> List[Dict[str, object]]:
        mismatches: List[Dict[str, object]] = []
        exp_valid = int(expected["valid"])
        act_valid = int(actual["out_valid"])
        if exp_valid != act_valid:
            mismatches.append({
                "field": "io_out_valid",
                "expected": exp_valid,
                "actual": act_valid,
                "bits": [0],
            })
        if exp_valid == 1:
            exp_bits = expected["bits"]
            act_bits = actual["out_bits"]
            if not isinstance(exp_bits, Mapping):
                raise ValueError("expected valid=1 must provide bits mapping")
            _validate_bits(exp_bits, "expected bits")
            _validate_bits(act_bits, "actual out_bits")
            for field in PAYLOAD_FIELDS:
                width = FIELD_WIDTHS[field]
                e_val = int(exp_bits[field])
                a_val = int(act_bits[field])
                if e_val != a_val:
                    mismatches.append({
                        "field": field,
                        "expected": e_val,
                        "actual": a_val,
                        "bits": _diff_bits(e_val, a_val, width),
                        "width": width,
                    })
        return mismatches

    def check(self, expected: Mapping[str, object], actual: Mapping[str, object]) -> int:
        mismatches = self.compare(expected, actual)
        if mismatches:
            fields = ", ".join(str(item["field"]) for item in mismatches)
            raise CheckMismatch(
                f"SelectOldest output mismatch in fields: {fields}; details={mismatches}",
                mismatches,
            )
        if int(expected["valid"]) == 1:
            return sum(FIELD_WIDTHS[field] for field in PAYLOAD_FIELDS)
        return 0

    def check_sample(
        self,
        sample: Mapping[str, object],
        expected: Optional[Mapping[str, object]] = None,
    ) -> CheckStats:
        inputs = list(sample["inputs"])
        _validate_lanes(inputs)
        if expected is None:
            expected = self._model_fn(inputs)
        actual = {
            "out_valid": int(sample["out_valid"]),
            "out_bits": sample["out_bits"],
        }
        exp_valid = int(expected["valid"])
        self.stats.samples_checked += 1
        if exp_valid:
            self.stats.valid_samples += 1
        else:
            self.stats.invalid_samples += 1
            in3 = inputs[3]
            out_bits = sample["out_bits"]
            self.stats.invalid_observations.append({
                "out_valid": int(sample["out_valid"]),
                "out_bits_equals_in3": all(
                    int(out_bits.get(field, -1)) == int(in3.get(field, 0))
                    for field in PAYLOAD_FIELDS
                ),
            })
        try:
            bits_compared = self.check(expected, actual)
        except CheckMismatch as exc:
            self.stats.mismatches.extend(dict(item) for item in exc.mismatches)
            raise
        if exp_valid:
            self.stats.fields_compared += len(PAYLOAD_FIELDS)
            self.stats.bits_compared += bits_compared
        return self.stats

    def assert_all_compared(self, expected_samples: int):
        if self.stats.samples_checked != expected_samples:
            raise AssertionError(
                f"completion obligation not met: applied={expected_samples}, "
                f"checked={self.stats.samples_checked}"
            )

    def reset_stats(self):
        self.stats = CheckStats()


SelectOldestChecker = Checker

__all__ = ["CheckMismatch", "CheckStats", "Checker", "SelectOldestChecker"]
