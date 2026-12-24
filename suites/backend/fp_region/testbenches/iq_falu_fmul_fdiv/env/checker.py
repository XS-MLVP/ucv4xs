"""Independent comparison for the environment self-check.

Expected values come from ``EnqRequest`` (the driver input history) and
``HistoryModel``; actual values come from the sampled egress snapshot.  No
expectation is derived from reading the DUT.  Only the confirmed direct
input-to-egress fields are compared; derived and open fields are excluded.
"""

from __future__ import annotations

from toffee import Scoreboard

from .bundle import ISSUE_DIRECT_FIELDS
from .transactions import EnqRequest, IssueSample

__all__ = ["IssueChecker"]


class IssueChecker:
    def __init__(self) -> None:
        self.issue = Scoreboard("iq_issue_direct")
        self.occupancy = Scoreboard("iq_occupancy")

    @staticmethod
    def expected_issue_payload(request: EnqRequest) -> dict[str, int]:
        expected = request.direct_payload()
        return {name: expected[name] for name in ISSUE_DIRECT_FIELDS}

    def check_issue(self, request: EnqRequest, sample: IssueSample) -> None:
        if not sample.valid:
            raise AssertionError(
                f"expected an issue for {request.tag or request.rob_tag()!r} "
                f"but out_deq_0_valid=0")
        expected = self.expected_issue_payload(request)
        actual = {name: sample.bits[name] for name in ISSUE_DIRECT_FIELDS}
        self.issue.check(expected=expected, actual=actual)

    def check_occupancy(self, expected: int, actual: int) -> None:
        self.occupancy.check(expected={"validNum": int(expected)},
                             actual={"validNum": int(actual)})
