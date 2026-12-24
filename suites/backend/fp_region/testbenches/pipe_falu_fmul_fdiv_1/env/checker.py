"""Independent field checker for ``IssuePipeFaluFmulFdiv_1``.

The checker owns a Toffee ``Scoreboard`` in direct mode. Expected values are
built from the independently known input history and the confirmed document
contract (``OR-INPUT`` / ``OR-DOC`` in the verification spec); they are never
read back from the DUT. ``check_fields`` compares every declared field of a
snapshot against that expectation and raises a contextual ``ScoreboardMismatch``
on the first difference, so a wrong field is reported at the comparison point
instead of being hidden by a later aggregate count.

Numeric data/fflags exactness stays out of scope here (``R-NUM-ORACLE`` is
open); the checker only compares identity, counts, phase and protocol-level
fields whose expectation is independently derivable.
"""

from __future__ import annotations

from typing import Mapping

from toffee import Scoreboard

__all__ = ["IssueChecker", "CheckerMismatch"]

# Re-export the concrete mismatch type for callers that want to assert on it.
try:  # pragma: no cover - name available in all observed Toffee builds
    from toffee import ScoreboardMismatch as CheckerMismatch
except ImportError:  # pragma: no cover
    CheckerMismatch = AssertionError


class IssueChecker:
    """Field-by-field comparison over immutable cycle snapshots."""

    def __init__(self, name: str = "issue_checker") -> None:
        self.name = name
        self.board = Scoreboard(name)
        self.fields_checked = 0

    def check_equal(self, expected, actual, label: str = "value") -> None:
        """Compare one expected/actual pair through the Toffee scoreboard."""
        self.board.check(expected=expected, actual=actual)
        self.fields_checked += 1

    def check_fields(
        self,
        expected: Mapping[str, object],
        actual: Mapping[str, object],
        label: str = "fields",
    ) -> None:
        """Compare each expected key against the same key in ``actual``.

        Every key in ``expected`` must exist in ``actual``; a missing observation
        is itself a failure, not a silently skipped comparison.
        """
        for key in expected:
            if key not in actual:
                raise AssertionError(
                    f"{self.name}: {label} field {key!r} missing from observation"
                )
            self.check_equal(expected[key], actual[key], label=f"{label}.{key}")

    def check_ex0_identity(
        self,
        expected_ctrl: Mapping[str, int],
        snapshot,
    ) -> None:
        """Compare the ex0 control mirror identity for an accepted uop.

        The caller supplies the expected ``out_ex0_bits_ctrl_*`` mapping derived
        from the input uop; the snapshot must also show ``out_ex0_valid == 1``.
        """
        if snapshot.ex0_valid() != 1:
            raise AssertionError(
                f"{self.name}: expected ex0 valid for the tracked uop, got 0"
            )
        self.check_fields(expected_ctrl, snapshot.ex0_ctrl(), label="ex0.ctrl")

    def status(self) -> dict:
        """Return the scoreboard counters for diagnostics."""
        status = self.board.status
        return {
            "name": status.name,
            "checked": status.checked,
            "passed": status.passed,
            "failed": status.failed,
            "fields_checked": self.fields_checked,
        }
