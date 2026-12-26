"""Independent comparison helpers for the LoadQueue test environment."""

from __future__ import annotations

from typing import Any, Mapping

from toffee import LogicValue


def decode_logic(value) -> int:
    """Convert one sampled LogicValue to int, rejecting X/Z values."""
    if isinstance(value, LogicValue):
        return value.as_int()
    if hasattr(value, "as_int"):
        return value.as_int()
    if type(value) is int:
        return value
    raise TypeError(f"unsupported sampled value: {type(value)!r}")


def decode_view(view_value: Mapping[str, Any]) -> dict[str, int]:
    """Decode one sampled view bundle into plain field -> int mapping."""
    if hasattr(view_value, "as_dict"):
        raw = view_value.as_dict()
    elif isinstance(view_value, Mapping):
        raw = view_value
    else:
        raise TypeError(f"unsupported view value: {type(view_value)!r}")
    return {name: decode_logic(value) for name, value in raw.items()}


class LoadQueueChecker:
    """Compare complete independent expected payloads with real snapshots."""

    def __init__(self, ports, ut_check=None) -> None:
        self.ports = ports
        self.ut_check = ut_check

    def width_report(self):
        """Return all spec-versus-actual port width mismatches."""
        return self.ports.check_widths()

    def assert_spec_widths(self):
        """Raise when the bound DUT does not expose the specification widths."""
        return self.ports.check_widths(strict=True)

    def decode_output_view(self, snapshot, view: str) -> dict[str, int]:
        """Decode one named output view from an immutable aggregate snapshot."""
        schema = self.ports.view_schema(view)
        try:
            raw_view = snapshot[view]
        except Exception as exc:
            raise KeyError(f"output view {view!r} missing from snapshot") from exc
        decoded = decode_view(raw_view)
        if set(decoded) != set(schema):
            raise ValueError(
                f"decoded {view} fields {sorted(decoded)} do not match schema "
                f"{sorted(schema)}"
            )
        return decoded

    def check_output_view(self, ut_check, matrix_id: str, view: str, expected, snapshot):
        """Compare every field of one complete output view against expected."""
        schema = self.ports.view_schema(view)
        if set(expected) != set(schema):
            raise ValueError(
                f"expected for {view} must cover all fields; "
                f"missing={sorted(set(schema) - set(expected))} "
                f"extra={sorted(set(expected) - set(schema))}"
            )
        actual = self.decode_output_view(snapshot, view)
        check = ut_check or self.ut_check
        if check is None:
            raise ValueError("no ut_check callback available for comparison")
        check(matrix_id, expected=dict(expected), actual=actual)
        return actual

    def check_value(self, ut_check, matrix_id: str, expected, actual):
        """Direct full-value comparison through the matrix checker."""
        check = ut_check or self.ut_check
        if check is None:
            raise ValueError("no ut_check callback available for comparison")
        check(matrix_id, expected=expected, actual=actual)
        return actual
