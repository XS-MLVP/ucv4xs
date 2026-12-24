"""Independent comparison for IssueQueueVstd observations.

Expected values are supplied by the caller from its own producer history or
from the accepted specification. This checker never derives an expectation
from the observed DUT output.

The empty-queue expectation below is a fixed answer taken from the confirmed
clauses R-ISSUE (empty selection: ``valid`` low and bits zero) and R-CAPACITY
(``canAccept`` is high when at least two of the 14 fast entries are free). It
lets the basic API tests compare against an independent value even when the
optional reference-model stage is not enabled.
"""

from __future__ import annotations

from toffee import Scoreboard

from suites.backend.vec_region.testbenches.iq_vstd.transactions import ISSUE_FIELDS

EMPTY_QUEUE_CAPACITY = 1


def expected_empty_issue():
    """Fixed post-reset issue snapshot from R-ISSUE, not from DUT output."""

    return {name: 0 for name, _ in ISSUE_FIELDS}


def expected_acceptance(request, reset=False, flush=False):
    """Contract-level entry acceptance: valid, not reset and not flushing."""

    return bool(int(request.valid)) and not reset and not flush


class IssueChecker:
    """Wrap Toffee Scoreboards for issue identity and capacity indication."""

    def __init__(self):
        self.issue_board = Scoreboard("IssueQueueVstd.issue")
        self.capacity_board = Scoreboard("IssueQueueVstd.capacity")

    def check_issue(self, expected, actual, context=None):
        self.issue_board.check(expected=expected, actual=actual, context=context)

    def check_capacity(self, expected, actual, context=None):
        self.capacity_board.check(expected=expected, actual=actual, context=context)

    def check_issue_uop(self, uop, observation):
        expected = uop.issue_identity()
        actual = observation.issue.subset(expected)
        self.check_issue(expected, actual)

    def check_capacity_value(self, expected, observation, context=None):
        self.check_capacity(
            {"canAccept": int(expected)},
            {"canAccept": int(observation.capacity)},
            context=context,
        )

    def check_empty_queue(self, observation, context=None):
        """Compare the post-reset empty queue against the fixed spec answer."""

        expected_issue = expected_empty_issue()
        self.check_issue(
            expected_issue,
            observation.issue.subset(expected_issue),
            context=context,
        )
        self.check_capacity_value(EMPTY_QUEUE_CAPACITY, observation, context=context)

    @property
    def statuses(self):
        return {
            "issue": self.issue_board.status,
            "capacity": self.capacity_board.status,
        }

    def assert_no_failures(self):
        failures = [
            status
            for status in self.statuses.values()
            if status.failed
        ]
        if failures:
            raise AssertionError(
                "checker recorded failures: %s"
                % ", ".join("%s=%d" % (status.name, status.failed) for status in failures)
            )


__all__ = [
    "EMPTY_QUEUE_CAPACITY",
    "IssueChecker",
    "expected_acceptance",
    "expected_empty_issue",
]
