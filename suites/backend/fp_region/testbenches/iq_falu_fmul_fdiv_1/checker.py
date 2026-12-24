"""Independent field checker for observed deq transactions.

The checker never reads DUT internals and never derives expected data from the
observed output.  Callers submit an expected payload snapshot (from their own
input history/model) and then pass the monitor's deq snapshot; only fields named
in the expectation are compared, every comparison reads the same immutable
snapshot, and an expectation that is never matched keeps the run incomplete.

This is the environment-level comparator.  A full independent reference model
for every behaviour family is added in the reference-model stage and reuses this
comparison protocol.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.transactions import flatten


class CheckerError(AssertionError):
    """A submitted expectation did not match the observed transaction."""


class CheckerIncomplete(CheckerError):
    """Expectations were still outstanding when the run was finished."""


@dataclass
class _Obligation:
    expected: Mapping[str, Any]
    label: str


@dataclass
class DeqChecker:
    """Match expected deq payloads against monitored deq snapshots in order."""

    _pending: list[_Obligation] = field(default_factory=list)
    checked: int = 0
    mismatches: int = 0

    def expect(self, expected: Mapping[str, Any], *, label: str = "") -> None:
        self._pending.append(_Obligation(dict(expected), label))

    @property
    def outstanding(self) -> int:
        return len(self._pending)

    def check(self, actual: Mapping[str, Any]) -> None:
        if not self._pending:
            raise CheckerError("observed a deq transaction with no expectation")
        obligation = self._pending.pop(0)
        flat_actual = flatten("", actual)
        for key, expected_value in obligation.expected.items():
            if key not in flat_actual:
                raise CheckerError(
                    f"{obligation.label or 'expected'}: field '{key}' is not "
                    "present in the observed deq snapshot"
                )
            if int(flat_actual[key]) != int(expected_value):
                self.mismatches += 1
                raise CheckerError(
                    f"{obligation.label or 'expected'}: field '{key}' expected "
                    f"{int(expected_value)} but observed {int(flat_actual[key])}"
                )
        self.checked += 1

    def finish(self) -> None:
        if self._pending:
            labels = ", ".join(item.label or "expected" for item in self._pending)
            raise CheckerIncomplete(f"unmatched expectations remain: {labels}")
