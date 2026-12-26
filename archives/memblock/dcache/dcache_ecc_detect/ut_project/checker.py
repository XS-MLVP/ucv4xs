"""Checker for DCacheEccDetect real output pins against the independent model.

Comparison contract:

* The expected value is computed by model.SECDEDModel from the offered
  (io_encoded, io_valid) request only; the checker never reads DUT internals
  or derives expected values from actual outputs.
* Every full check compares all three exported output fields:
  io_errorMask[15:0], io_correctable and io_uncorrectable. A mismatch raises
  CheckFailure naming the exact fields, expected values and observed values.
* Mutex mode checks only the declared interface invariant
  !(io_correctable && io_uncorrectable), as required for the S-CLASS-MUTEX
  scenario; observe mode records actual values without granting correctness
  credit for the deferred >=3-bit open domain.
* Expected values can be injected explicitly for negative self-tests; an
  incorrect expected value is rejected at the comparison point.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from model import SECDEDModel
from transactions import (
    CheckOutcome,
    DetectRequest,
    DetectResponse,
    ExpectedResult,
)

try:  # Toffee Scoreboard is referenced for protocol continuity; the direct
    # single-vector comparison below is used because this DUT has no clocked
    # transaction stream/scoreboard queue.
    from toffee import Scoreboard as _ToffeeScoreboard  # noqa: F401
except Exception:  # pragma: no cover
    _ToffeeScoreboard = None


class CheckFailure(AssertionError):
    """Raised when observed DUT outputs do not match the independent expected."""

    def __init__(
        self,
        message: str,
        request: Optional[DetectRequest] = None,
        expected: Optional[ExpectedResult] = None,
        actual: Optional[DetectResponse] = None,
        field_diffs: Optional[List[Dict[str, Any]]] = None,
    ):
        super().__init__(message)
        self.request = request
        self.expected = expected
        self.actual = actual
        self.field_diffs = field_diffs or []


@dataclass
class CompareStats:
    """Counters for actual comparisons performed by this checker."""

    full_checks: int = 0
    mutex_checks: int = 0
    observe_samples: int = 0
    failures: int = 0
    compared_fields: Tuple[str, ...] = (
        "error_mask",
        "correctable",
        "uncorrectable",
    )


class DetectChecker:
    """Compare one immutable DUT response snapshot with independent expected."""

    def __init__(self, model: Optional[SECDEDModel] = None):
        self.model = model if model is not None else SECDEDModel()
        self.stats = CompareStats()
        self._last_expected: Optional[ExpectedResult] = None

    def expected_for(self, request: DetectRequest) -> ExpectedResult:
        """Compute independent expected values from request fields only."""
        expected = self.model.decode(request.encoded, request.valid)
        self._last_expected = expected
        return expected

    def check_expected(
        self,
        request: DetectRequest,
        expected: ExpectedResult,
        actual: DetectResponse,
    ) -> CheckOutcome:
        """Compare all three exported output fields against the given expected."""
        diffs: List[Dict[str, Any]] = []
        for field_name in ("error_mask", "correctable", "uncorrectable"):
            exp_value = getattr(expected, field_name)
            act_value = getattr(actual, field_name)
            if exp_value != act_value:
                diffs.append(
                    {
                        "field": field_name,
                        "expected": exp_value,
                        "actual": act_value,
                    }
                )
        if diffs:
            self.stats.failures += 1
            details = ", ".join(
                f"{d['field']}: expected={d['expected']} actual={d['actual']}"
                for d in diffs
            )
            raise CheckFailure(
                f"DCacheEccDetect output mismatch for request "
                f"(encoded=0x{request.encoded:06x}, valid={request.valid}): {details}",
                request=request,
                expected=expected,
                actual=actual,
                field_diffs=diffs,
            )
        self.stats.full_checks += 1
        return CheckOutcome(
            request=request,
            expected=expected,
            actual=actual,
            compared_fields=("error_mask", "correctable", "uncorrectable"),
            ok=True,
        )

    def check(
        self, request: DetectRequest, actual: DetectResponse
    ) -> CheckOutcome:
        """Full check using the independent model expectation."""
        expected = self.expected_for(request)
        return self.check_expected(request, expected, actual)

    def check_mutex(self, request: DetectRequest, actual: DetectResponse) -> CheckOutcome:
        """Check only the classification mutex invariant for irregular samples."""
        if actual.correctable not in (0, 1) or actual.uncorrectable not in (0, 1):
            self.stats.failures += 1
            raise CheckFailure(
                f"non-binary classification output for request "
                f"(encoded=0x{request.encoded:06x}, valid={request.valid}): "
                f"correctable={actual.correctable} uncorrectable={actual.uncorrectable}",
                request=request,
                actual=actual,
            )
        if actual.correctable == 1 and actual.uncorrectable == 1:
            self.stats.failures += 1
            raise CheckFailure(
                f"classification mutex violated for request "
                f"(encoded=0x{request.encoded:06x}, valid={request.valid}): "
                f"correctable=1 and uncorrectable=1",
                request=request,
                actual=actual,
            )
        self.stats.mutex_checks += 1
        expected = self.expected_for(request)
        return CheckOutcome(
            request=request,
            expected=expected,
            actual=actual,
            compared_fields=("correctable", "uncorrectable"),
            ok=True,
        )

    def observe(
        self, request: DetectRequest, actual: DetectResponse
    ) -> CheckOutcome:
        """Record an open-domain sample without correctness credit."""
        self.stats.observe_samples += 1
        expected = self.expected_for(request)
        return CheckOutcome(
            request=request,
            expected=expected,
            actual=actual,
            compared_fields=(),
            ok=True,
        )

    def check_together(
        self, request: DetectRequest, actual: DetectResponse
    ) -> CheckOutcome:
        """Backward-compatible alias for the full three-field comparison."""
        return self.check(request, actual)
