"""Transaction payloads and field-width contracts for ICacheCtrlBuffer.

A channel producer is the upstream auto_in_a interface; D channel producer is
the downstream auto_out_d interface.  Transactions carry only the fields that
exist on the real exported input ports; cropped/zero-bound fields are kept in
OBSERVATION_LIMITS in env/bundle.py and are never fabricated here.

Validation is strict at the transaction boundary: every required field must be
present with an integer value inside its unsigned bit width.  Boolean values,
out-of-range numbers, missing fields and unknown keys raise immediately instead
of being defaulted or truncated.  That width/type boundary is the minimal legal
transaction contract for basic API tests; protocol-level producer constraints
(alignment, opcode/mask combinations, valid withdrawal rules) remain open item
O-4 and are not invented here.  Expected values for responses come from the
accepted input handshake history or the independent FIFO model, never from DUT
outputs.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

A_INPUT_WIDTHS = {
    "opcode": 4,
    "param": 3,
    "size": 2,
    "source": 5,
    "address": 30,
    "mask": 8,
    "data": 64,
    "corrupt": 1,
}
A_INPUT_FIELDS = tuple(A_INPUT_WIDTHS)
A_VISIBLE_OUTPUT_FIELDS = ("opcode", "size", "source", "address", "mask", "data")
A_CROPPED_OUTPUT_FIELDS = ("param", "corrupt")

D_INPUT_WIDTHS = {
    "opcode": 4,
    "size": 2,
    "source": 5,
    "data": 64,
}
D_INPUT_FIELDS = tuple(D_INPUT_WIDTHS)
D_VISIBLE_OUTPUT_FIELDS = ("opcode", "size", "source", "data")
D_ZERO_BOUND_OUTPUT_WIDTHS = {
    "param": 2,
    "sink": 1,
    "denied": 1,
    "corrupt": 1,
}
D_ZERO_BOUND_OUTPUT_FIELDS = tuple(D_ZERO_BOUND_OUTPUT_WIDTHS)


def _require_unsigned(name: str, value: object, width: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    if not 0 <= value < (1 << width):
        raise ValueError(
            f"{name}={value} does not fit unsigned {width}-bit field"
        )
    return value


def _validate_field_names(
    kind: str, expected_fields: tuple[str, ...], values: Mapping[str, object]
) -> None:
    """Reject missing and unknown keys instead of defaulting fields to zero."""

    if not isinstance(values, Mapping):
        raise TypeError(
            f"{kind} fields must be a mapping, got {type(values).__name__}"
        )
    expected = set(expected_fields)
    supplied = set(values)
    missing = [field for field in expected_fields if field not in supplied]
    unknown = sorted(str(field) for field in supplied - expected)
    if missing or unknown:
        raise ValueError(
            f"{kind} field contract violation: missing={missing}, unknown={unknown}"
        )


@dataclass(frozen=True, slots=True)
class ARequest:
    """One legal A-channel request offered to auto_in_a."""

    opcode: int
    param: int
    size: int
    source: int
    address: int
    mask: int
    data: int
    corrupt: int

    def __post_init__(self) -> None:
        for field in A_INPUT_FIELDS:
            _require_unsigned(field, getattr(self, field), A_INPUT_WIDTHS[field])

    def input_values(self) -> dict[str, int]:
        """Values shaped for the real auto_in_a_bits Bundle."""

        return {field: getattr(self, field) for field in A_INPUT_FIELDS}

    def visible_values(self) -> dict[str, int]:
        """Fields observable on the real auto_out_a_bits export."""

        return {field: getattr(self, field) for field in A_VISIBLE_OUTPUT_FIELDS}

    @classmethod
    def from_mapping(cls, values: Mapping[str, object]) -> "ARequest":
        """Build a request from all eight real A input fields with no defaults."""

        _validate_field_names("ARequest", A_INPUT_FIELDS, values)
        return cls(**{field: values[field] for field in A_INPUT_FIELDS})

    @classmethod
    def from_snapshot(cls, snapshot: Mapping[str, int]) -> "ARequest":
        return cls(
            opcode=int(snapshot["a_in_opcode"]),
            param=int(snapshot["a_in_param"]),
            size=int(snapshot["a_in_size"]),
            source=int(snapshot["a_in_source"]),
            address=int(snapshot["a_in_address"]),
            mask=int(snapshot["a_in_mask"]),
            data=int(snapshot["a_in_data"]),
            corrupt=int(snapshot["a_in_corrupt"]),
        )


@dataclass(frozen=True, slots=True)
class DResponse:
    """One legal D-channel response offered to auto_out_d."""

    opcode: int
    size: int
    source: int
    data: int

    def __post_init__(self) -> None:
        for field in D_INPUT_FIELDS:
            _require_unsigned(field, getattr(self, field), D_INPUT_WIDTHS[field])

    def input_values(self) -> dict[str, int]:
        """Values shaped for the real auto_out_d_bits Bundle."""

        return {field: getattr(self, field) for field in D_INPUT_FIELDS}

    def visible_values(self) -> dict[str, int]:
        """Fields observable on the real auto_in_d_bits export."""

        return {field: getattr(self, field) for field in D_VISIBLE_OUTPUT_FIELDS}

    @classmethod
    def from_mapping(cls, values: Mapping[str, object]) -> "DResponse":
        """Build a response from all four real D input fields with no defaults."""

        _validate_field_names("DResponse", D_INPUT_FIELDS, values)
        return cls(**{field: values[field] for field in D_INPUT_FIELDS})

    @classmethod
    def from_snapshot(cls, snapshot: Mapping[str, int]) -> "DResponse":
        return cls(
            opcode=int(snapshot["d_out_opcode"]),
            size=int(snapshot["d_out_size"]),
            source=int(snapshot["d_out_source"]),
            data=int(snapshot["d_out_data"]),
        )


def visible_output_fields(channel: str) -> tuple[str, ...]:
    if channel == "A":
        return A_VISIBLE_OUTPUT_FIELDS
    if channel == "D":
        return D_VISIBLE_OUTPUT_FIELDS
    raise ValueError(f"unknown channel: {channel!r}")


def compare_visible_fields(
    channel: str,
    expected_owner: int,
    expected_fields: Mapping[str, int],
    actual_fields: Mapping[str, int],
) -> list[str]:
    """Compare every exported function field of one delivered transaction."""

    mismatches = []
    for field in visible_output_fields(channel):
        expected = int(expected_fields[field])
        actual = int(actual_fields[field])
        if expected != actual:
            mismatches.append(
                f"{channel}[seq={expected_owner}].{field}: expected=0x{expected:x} "
                f"actual=0x{actual:x}"
            )
    return mismatches


def sample_visible_fields(channel: str, snapshot: Mapping[str, int]) -> dict[str, int]:
    prefix = "a_out_" if channel == "A" else "d_in_"
    return {
        field: int(snapshot[f"{prefix}{field}"])
        for field in visible_output_fields(channel)
    }


def sample_d_zero_bound_fields(snapshot: Mapping[str, int]) -> dict[str, int]:
    return {
        field: int(snapshot[f"d_in_{field}"])
        for field in D_ZERO_BOUND_OUTPUT_FIELDS
    }


__all__ = [
    "A_CROPPED_OUTPUT_FIELDS",
    "A_INPUT_FIELDS",
    "A_INPUT_WIDTHS",
    "A_VISIBLE_OUTPUT_FIELDS",
    "ARequest",
    "D_INPUT_FIELDS",
    "D_INPUT_WIDTHS",
    "D_VISIBLE_OUTPUT_FIELDS",
    "D_ZERO_BOUND_OUTPUT_FIELDS",
    "D_ZERO_BOUND_OUTPUT_WIDTHS",
    "DResponse",
    "compare_visible_fields",
    "sample_d_zero_bound_fields",
    "sample_visible_fields",
    "visible_output_fields",
]
