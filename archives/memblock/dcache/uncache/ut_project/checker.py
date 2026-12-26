"""Checker and completion obligations for the Uncache environment.

The checker compares independent model expectations with the same immutable
snapshot consumed by coverage sampling.  It uses Toffee Scoreboard direct
checks so every mismatch is reported as a pytest-native failure with the
check label and expected/actual values.
"""

from __future__ import annotations

from typing import Any

from toffee import Scoreboard

from model import CheckItem, StepReport, UncacheModel
from transactions import CycleSnapshot


class UncacheChecker:
    """Owns the independent model, direct scoreboard checks and coverage feed."""

    def __init__(self, *, coverage: Any = None, model: UncacheModel | None = None):
        self.model = model if model is not None else UncacheModel()
        self.coverage = coverage
        self.scoreboard = Scoreboard("uncache")
        self.first_error: BaseException | None = None
        self.snapshots_processed = 0
        self.last_tick: int | None = None

    def check_value(self, label: str, expected: Any, actual: Any) -> None:
        """Compare one labeled expected/actual pair through Toffee Scoreboard."""

        try:
            self.scoreboard.check(
                expected={"check": label, "value": expected},
                actual={"check": label, "value": actual},
            )
        except BaseException as error:
            if self.first_error is None:
                self.first_error = error
            raise

    def check_items(self, items: list[CheckItem]) -> None:
        for item in items:
            self.check_value(item.label, item.expected, item.actual)

    def on_snapshot(self, snapshot: CycleSnapshot) -> StepReport:
        """Process one same-edge snapshot in the single observation path."""

        report = self.model.step(snapshot)
        self.check_items(report.checks)
        if self.coverage is not None:
            for method, kwargs in report.coverage:
                getattr(self.coverage, method)(**kwargs)
        self.snapshots_processed += 1
        self.last_tick = snapshot.tick
        return report

    def finish(self) -> UncacheModel:
        """Validate completion obligations (no pending/inflight/extra work)."""

        self.check_items(self.model.finish_checks())
        return self.model
