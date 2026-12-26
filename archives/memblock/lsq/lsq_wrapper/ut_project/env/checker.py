"""Comparison and coverage-sampling adapter for the LsqWrapper environment.

All actual-vs-expected checks are delegated to the framework-provided
``ut_check`` callable (which uses a Toffee Scoreboard and binds the matrix id).
This module never reads expected values from the DUT and never fills missing
fields with zero: a field absent from the actual snapshot raises immediately,
and X/Z values fail through LogicValue.as_int(strict=True) conversion.

Coverage sampling is deliberately separate from the value comparison.  Callers
must classify the *actual* DUT observation at the checkpoint and pass that
categorical observation explicitly via ``sample_coverage``, after the full-value
comparison has run.  No sample is taken from expected values.
"""

from __future__ import annotations

from typing import Any, Mapping

from ..coverage import LsqWrapperCoverage


def _as_int(value: Any, *, field: str) -> int:
    if hasattr(value, "as_int"):
        return value.as_int()
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    raise TypeError(
        f"actual field {field!r} has unsupported type {type(value).__name__}; "
        "expected LogicValue or int"
    )


def _get_actual(actual: Any, field: str) -> Any:
    if isinstance(actual, Mapping):
        if field not in actual:
            raise KeyError(f"actual snapshot is missing field {field!r}")
        return actual[field]
    try:
        return actual[field]
    except (KeyError, IndexError, TypeError) as exc:
        raise KeyError(f"actual snapshot is missing field {field!r}") from exc


class LsqWrapperChecker:
    """Check full payload/timing values and sample actual-outcome coverage."""

    def __init__(self, ut_check, coverage: LsqWrapperCoverage | None = None) -> None:
        self.ut_check = ut_check
        self.coverage = coverage if coverage is not None else LsqWrapperCoverage()

    def check_value(self, matrix_id: str, *, expected: Any, actual: Any) -> None:
        """Compare one complete value via the framework Scoreboard wrapper."""
        self.ut_check(matrix_id, expected=expected, actual=actual)

    def check_fields(
        self,
        matrix_id: str,
        *,
        expected: Mapping[str, Any],
        actual: Any,
    ) -> dict[str, int]:
        """Compare every named field; missing fields fail rather than default 0.

        Returns the extracted actual mapping for diagnostics/callers.
        """
        if not isinstance(expected, Mapping):
            raise TypeError("expected must be a field mapping")
        actual_values: dict[str, int] = {}
        for field in expected:
            raw = _get_actual(actual, field)
            actual_values[field] = _as_int(raw, field=field)
        self.ut_check(matrix_id, expected=dict(expected), actual=actual_values)
        return actual_values

    def check_widths(
        self,
        matrix_id: str,
        *,
        expected_widths: Mapping[str, int],
        actual_widths: Mapping[str, int],
    ) -> None:
        """Check actual sampled widths against the independent width expectation."""
        actual_subset = {}
        for field in expected_widths:
            if field not in actual_widths:
                raise KeyError(f"actual width table is missing field {field!r}")
            actual_subset[field] = int(actual_widths[field])
        self.ut_check(
            matrix_id,
            expected=dict(expected_widths),
            actual=actual_subset,
        )

    def sample_coverage(
        self,
        checkpoint: str,
        value: Any = None,
        *,
        metadata: Mapping[str, Any] | None = None,
        **fields: Any,
    ):
        """Record a categorical *actual* DUT observation for a checkpoint."""
        if self.coverage is None:
            raise RuntimeError("no coverage model is attached to this checker")
        return self.coverage.sample(checkpoint, value, metadata=metadata, **fields)

    def check_and_sample(
        self,
        matrix_id: str,
        *,
        expected: Any,
        actual: Any,
        checkpoint: str | None = None,
        coverage_value: Any = None,
        coverage_fields: Mapping[str, Any] | None = None,
        metadata: Mapping[str, Any] | None = None,
    ) -> None:
        """Run the full-value comparison first, then sample actual coverage.

        The coverage classification cannot block the full value comparison:
        comparison always runs before coverage sampling.
        """
        self.check_value(matrix_id, expected=expected, actual=actual)
        if checkpoint is not None:
            if coverage_fields is not None:
                self.sample_coverage(
                    checkpoint,
                    metadata=metadata,
                    **dict(coverage_fields),
                )
            else:
                self.sample_coverage(checkpoint, coverage_value, metadata=metadata)
