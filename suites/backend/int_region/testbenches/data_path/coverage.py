"""Functional coverage model for the DataPath verification plan.

Each group is tied to one checkpoint in the design/verification specification.
Sampling is performed by the transaction environment after a real DUT snapshot
has been captured and compared; these definitions only declare the observable
result domains and their bins.
"""

from __future__ import annotations

from typing import Any

from toffee import Bin, CoverGroupDef, CoverPointDef


def _one_point(name: str, point_name: str, bins: dict[str, str], description: str):
    definition = CoverGroupDef(
        name,
        (
            CoverPointDef(
                point_name,
                {bin_name: Bin.values(value) for bin_name, value in bins.items()},
                description=description,
            ),
        ),
        description=f"DataPath functional coverage for {description.split(']', 1)[0][1:]}",
    )
    return definition.instantiate(f"datapath.{name}")


class DataPathCoverage:
    """Instantiated formal coverage groups and a small sampling facade."""

    def __init__(self) -> None:
        self.issue_accept = _one_point(
            "issue_accept",
            "result",
            {"accepted": "accepted", "blocked": "blocked"},
            "[CK-ISSUE-ACCEPT] OG0 ready/valid acceptance or contention outcome",
        )
        self.s1_transfer = _one_point(
            "s1_transfer",
            "result",
            {"transferred": "transferred", "suppressed": "suppressed"},
            "[CK-S1-TRANSFER] accepted OG0 enters or is suppressed from stage-1 transfer",
        )
        self.iq_response = _one_point(
            "iq_response",
            "result",
            {
                "og0_blocked": "og0_blocked",
                "og1_success": "og1_success",
                "og1_blocked": "og1_blocked",
            },
            "[CK-IQ-RESP] observed OG0 block or OG1 response outcome",
        )
        self.rf_read = _one_point(
            "rf_read",
            "result",
            {"int": "int", "fp": "fp", "unselected": "unselected"},
            "[CK-RF-READ] integer read, external FP forwarding, or unselected source result",
        )
        self.rf_write = _one_point(
            "rf_write",
            "result",
            {
                "int_update": "int_update",
                "int_disabled": "int_disabled",
                "vl_update": "vl_update",
            },
            "[CK-RF-WRITE] integer write update, disabled write hold, or VL write result",
        )
        self.rc_bypass = _one_point(
            "rc_bypass",
            "result",
            {"data": "data", "wakeup": "wakeup"},
            "[CK-RC-BYPASS] register-cache bypass data or wakeup-index observation",
        )
        self.flush_cancel = _one_point(
            "flush_cancel",
            "result",
            {
                "flush_match": "flush_match",
                "flush_nomatch": "flush_nomatch",
                "loadcancel_match": "loadcancel_match",
                "loadcancel_nomatch": "loadcancel_nomatch",
            },
            "[CK-FLUSH-CANCEL] current/previous flush and load-cancel match controls",
        )
        self.pc_forward = _one_point(
            "pc_forward",
            "result",
            {"request": "request", "pc": "pc", "predtarget": "predtarget"},
            "[CK-PC-FORWARD] PC request, PC data, or predicted-target forwarding",
        )
        self.topdown = _one_point(
            "topdown",
            "result",
            {"single": "single", "dual": "dual", "nostore": "nostore"},
            "[CK-TOPDOWN] issue-count and no-store top-down statistics",
        )

    def groups(self) -> tuple[Any, ...]:
        return (
            self.issue_accept,
            self.s1_transfer,
            self.iq_response,
            self.rf_read,
            self.rf_write,
            self.rc_bypass,
            self.flush_cancel,
            self.pc_forward,
            self.topdown,
        )

    @staticmethod
    def _sample(group: Any, point_name: str, value: str, metadata: dict[str, Any] | None = None) -> None:
        group.sample({point_name: value}, metadata=metadata)

    def sample_issue_accept(self, result: str, **metadata: Any) -> None:
        self._sample(self.issue_accept, "result", result, metadata or None)

    def sample_s1_transfer(self, result: str, **metadata: Any) -> None:
        self._sample(self.s1_transfer, "result", result, metadata or None)

    def sample_iq_response(self, result: str, **metadata: Any) -> None:
        self._sample(self.iq_response, "result", result, metadata or None)

    def sample_rf_read(self, result: str, **metadata: Any) -> None:
        self._sample(self.rf_read, "result", result, metadata or None)

    def sample_rf_write(self, result: str, **metadata: Any) -> None:
        self._sample(self.rf_write, "result", result, metadata or None)

    def sample_rc_bypass(self, result: str, **metadata: Any) -> None:
        self._sample(self.rc_bypass, "result", result, metadata or None)

    def sample_flush_cancel(self, result: str, **metadata: Any) -> None:
        self._sample(self.flush_cancel, "result", result, metadata or None)

    def sample_pc_forward(self, result: str, **metadata: Any) -> None:
        self._sample(self.pc_forward, "result", result, metadata or None)

    def sample_topdown(self, result: str, **metadata: Any) -> None:
        self._sample(self.topdown, "result", result, metadata or None)


COVERAGE = DataPathCoverage()
