"""Independent checker and snapshot normalization for LoadUnitS4.

LoadUnitS4 is a purely combinational pass-through stage.  The independent
expected value for a driven vector is the input snapshot (valid + 43 payload
fields) together with the design-spec identity contract; it is never derived
from the DUT output.  Toffee Scoreboard performs the direct field comparison.

Rules enforced here:
* missing/extra fields or out-of-range values raise before any comparison;
* valid is always compared (REQ-VALID);
* when valid=1 all 43 payload fields (301 bit) are compared by name/identity
  (REQ-PAYLOAD);
* when valid=0 the payload comparison rule is open (R2), so payload is
  observed and returned but not counted as compared/PASS.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from toffee import Scoreboard
from toffee.events import LogicValue

from .bundle import PAYLOAD_FIELDS, PayloadField


class CheckerError(AssertionError):
    """Base checker / completion error for LoadUnitS4."""


class CheckerInputError(CheckerError):
    """Invalid or incomplete input snapshot supplied to the checker."""


class CheckerOutputError(CheckerError):
    """Invalid, incomplete or X/Z output snapshot observed from the DUT."""


class CheckerCompletionError(CheckerError):
    """Outstanding, missing, extra or failed transaction obligation."""


def _field_names(fields: Sequence[PayloadField]) -> tuple[str, ...]:
    return tuple(field.name for field in fields)


def normalize_input_snapshot(
    valid: int,
    payload: Mapping[str, int],
    fields: Sequence[PayloadField] = PAYLOAD_FIELDS,
) -> dict[str, Any]:
    """Validate a complete input vector and return a detached snapshot."""
    if isinstance(valid, bool) or not isinstance(valid, int) or valid not in (0, 1):
        raise CheckerInputError(f"valid must be integer 0 or 1, got {valid!r}")
    if not isinstance(payload, Mapping):
        raise CheckerInputError(
            f"payload must be a mapping of {len(fields)} fields, got {type(payload).__name__}"
        )
    names = _field_names(fields)
    missing = tuple(name for name in names if name not in payload)
    extra = tuple(name for name in payload if name not in set(names))
    if missing or extra:
        raise CheckerInputError(
            f"payload shape mismatch: missing={missing}, extra={extra}"
        )
    normalized: dict[str, int] = {}
    for field in fields:
        value = payload[field.name]
        if isinstance(value, bool) or not isinstance(value, int):
            raise CheckerInputError(
                f"payload field {field.name!r} must be an int, got {type(value).__name__}"
            )
        if value < 0 or value >= (1 << field.width):
            raise CheckerInputError(
                f"payload field {field.name!r} value {value:#x} does not fit "
                f"width {field.width}"
            )
        normalized[field.name] = value
    return {"valid": valid, "bits": normalized}


def _value_to_int(value: Any, path: str, width: int) -> int:
    if isinstance(value, LogicValue):
        if not value.is_known:
            raise CheckerOutputError(f"{path} contains unknown X/Z bits")
        if value.width != width:
            raise CheckerOutputError(
                f"{path} sampled width mismatch: expected={width}, actual={value.width}"
            )
        result = value.as_int()
    elif isinstance(value, bool):
        raise CheckerOutputError(f"{path} must be an integer, got bool")
    elif isinstance(value, int):
        result = value
    else:
        raise CheckerOutputError(
            f"{path} must be an integer/LogicValue, got {type(value).__name__}"
        )
    if result < 0 or result >= (1 << width):
        raise CheckerOutputError(
            f"{path} value {result:#x} does not fit width {width}"
        )
    return result


def normalize_output_snapshot(
    output: Any,
    fields: Sequence[PayloadField] = PAYLOAD_FIELDS,
) -> dict[str, Any]:
    """Validate an immutable output sample and return plain integer values."""
    try:
        keys = set(output.keys())
    except Exception as error:
        raise CheckerOutputError(
            f"output snapshot must be mapping-like with valid/bits, got {type(output).__name__}"
        ) from error
    if keys != {"valid", "bits"}:
        raise CheckerOutputError(
            f"output snapshot shape mismatch: keys={sorted(keys)}, expected=['bits', 'valid']"
        )
    try:
        bit_keys = set(output["bits"].keys())
    except Exception as error:
        raise CheckerOutputError("output snapshot bits must be a mapping") from error
    names = _field_names(fields)
    missing = tuple(name for name in names if name not in bit_keys)
    extra = tuple(name for name in bit_keys if name not in set(names))
    if missing or extra:
        raise CheckerOutputError(
            f"output payload shape mismatch: missing={missing}, extra={extra}"
        )
    actual_bits = {}
    for field in fields:
        actual_bits[field.name] = _value_to_int(
            output["bits"][field.name],
            f"io_unalignConcat_bits_{field.name}",
            field.width,
        )
    actual_valid = _value_to_int(
        output["valid"], "io_unalignConcat_valid", 1
    )
    return {"valid": actual_valid, "bits": actual_bits}


@dataclass(frozen=True, slots=True)
class LoadUnitS4CheckResult:
    """Detached expected/actual snapshots plus comparison disposition."""

    expected_input: Mapping[str, Any]
    actual_output: Mapping[str, Any]
    payload_compared: bool
    payload_fields_compared: tuple[str, ...]
    note: str


class LoadUnitS4Checker:
    """Direct Toffee Scoreboard comparison of independent input vs output."""

    def __init__(self, fields: Sequence[PayloadField] = PAYLOAD_FIELDS):
        self.fields = tuple(fields)
        self.scoreboard = Scoreboard(
            "LoadUnitS4.combinational_checker",
            compare=self._compare,
        )
        self.checked = 0
        self.valid_comparisons = 0
        self.payload_field_comparisons = 0
        self.valid0_payload_uncompared = 0

    @staticmethod
    def _compare(expected: Mapping[str, Any], actual: Mapping[str, Any]) -> None:
        if set(expected) != set(actual):
            raise AssertionError(
                f"field set mismatch: expected={sorted(expected)}, actual={sorted(actual)}"
            )
        for key in expected:
            if expected[key] != actual[key]:
                raise AssertionError(
                    f"field {key!r} mismatch: expected={expected[key]:#x}, "
                    f"actual={actual[key]:#x}"
                )

    def check(
        self,
        *,
        valid: int,
        payload: Mapping[str, int],
        output: Any,
    ) -> LoadUnitS4CheckResult:
        """Compare one driven input vector against its same-event output snapshot."""
        expected_input = normalize_input_snapshot(valid, payload, self.fields)
        actual_output = normalize_output_snapshot(output, self.fields)

        expected_flat: dict[str, int] = {"valid": expected_input["valid"]}
        actual_flat: dict[str, int] = {"valid": actual_output["valid"]}
        payload_compared = expected_input["valid"] == 1
        compared_fields: tuple[str, ...] = ()
        if payload_compared:
            for field in self.fields:
                key = f"bits.{field.name}"
                expected_flat[key] = expected_input["bits"][field.name]
                actual_flat[key] = actual_output["bits"][field.name]
            compared_fields = _field_names(self.fields)

        self.scoreboard.check(expected=expected_flat, actual=actual_flat)
        self.checked += 1
        self.valid_comparisons += 1
        if payload_compared:
            self.payload_field_comparisons += len(compared_fields)
            note = "valid=1: valid + 43 payload fields compared by name"
        else:
            self.valid0_payload_uncompared += 1
            note = (
                "valid=0: valid compared; payload comparison rule open (R2), "
                "payload observed but not counted as compared/PASS"
            )
        return LoadUnitS4CheckResult(
            expected_input=MappingProxyType(
                {
                    "valid": expected_input["valid"],
                    "bits": MappingProxyType(dict(expected_input["bits"])),
                }
            ),
            actual_output=MappingProxyType(
                {
                    "valid": actual_output["valid"],
                    "bits": MappingProxyType(dict(actual_output["bits"])),
                }
            ),
            payload_compared=payload_compared,
            payload_fields_compared=compared_fields,
            note=note,
        )

    def summary(self) -> dict[str, Any]:
        status = self.scoreboard.status
        return {
            "checked": self.checked,
            "valid_comparisons": self.valid_comparisons,
            "payload_field_comparisons": self.payload_field_comparisons,
            "valid0_payload_uncompared": self.valid0_payload_uncompared,
            "scoreboard_checked": status.checked,
            "scoreboard_passed": status.passed,
            "scoreboard_failed": status.failed,
        }
