"""Checker and completion-obligation ledger for LoadQueueRAR.

The checker consumes the same immutable monitor snapshot used by coverage and
compares the real DUT outputs against the independent `LoadQueueRARModel`.
Comparisons use Toffee's direct `Scoreboard.check` path so mismatches carry
structured differences.  `resp_bits_nuke` is compared only when the expected
`resp_valid` is 1; invalid-response payload is explicitly don't-care (OBS-4).
While the reset warmup pipeline is unknown (OPEN-7), only reset-covered
combinational outputs are compared and the warmup observations are retained.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Optional

from toffee import Scoreboard

from model import ExpectedOutputs, LoadQueueRARModel, StepResult
from transactions import CycleInputs, LANE_COUNT


class IncompleteObligationError(AssertionError):
    """A one-cycle response obligation was still outstanding at finish."""


@dataclass(frozen=True)
class CheckerSummary:
    cycles_checked: int
    passed: int
    failed: int
    pending_responses: int


class LoadQueueRARChecker:
    """Independent expected-output comparison and obligation ledger."""

    def __init__(self, model: Optional[LoadQueueRARModel] = None) -> None:
        self.model = model if model is not None else LoadQueueRARModel()
        self.scoreboard = Scoreboard("loadqueerar.cycle")
        self.cycles_checked = 0
        self._recent: deque[tuple[int, ExpectedOutputs, Any]] = deque(maxlen=64)
        self.warmup_observations: list[tuple[int, Any]] = []

    def compare(
        self,
        expected: ExpectedOutputs,
        actual: Any,
        *,
        cycle: Optional[int] = None,
        include_pipeline: bool = True,
    ) -> None:
        expected_map: dict[str, Any] = {
            "cycle": cycle,
            "req_ready": list(expected.req_ready),
            "lq_full": expected.lq_full,
        }
        actual_map: dict[str, Any] = {
            "cycle": cycle,
            "req_ready": list(actual.req_ready),
            "lq_full": actual.lq_full,
        }
        if include_pipeline:
            expected_map.update(
                resp_valid=list(expected.resp_valid),
                perf0=expected.perf0,
                perf1=expected.perf1,
            )
            actual_map.update(
                resp_valid=list(actual.resp_valid),
                perf0=actual.perf0,
                perf1=actual.perf1,
            )
            for lane in range(LANE_COUNT):
                if expected.resp_valid[lane]:
                    key = f"resp_nuke_lane{lane}"
                    expected_map[key] = expected.resp_nuke[lane]
                    actual_map[key] = actual.resp_nuke[lane]
        self.scoreboard.check(expected=expected_map, actual=actual_map)

    def check_cycle(
        self,
        inputs: CycleInputs,
        actual: Any,
        *,
        cycle: Optional[int] = None,
    ) -> StepResult:
        result = self.model.step(inputs)
        include_pipeline = self.model.pipeline_known
        if not include_pipeline:
            self.warmup_observations.append((cycle if cycle is not None else -1, actual))
        self.compare(
            result.expected,
            actual,
            cycle=cycle,
            include_pipeline=include_pipeline,
        )
        self.cycles_checked += 1
        self._recent.append((cycle if cycle is not None else -1, result.expected, actual))
        return result

    def pending_responses(self) -> int:
        return self.model.pending_responses()

    def summary(self) -> CheckerSummary:
        status = self.scoreboard.status
        return CheckerSummary(
            cycles_checked=self.cycles_checked,
            passed=status.passed,
            failed=status.failed,
            pending_responses=self.pending_responses(),
        )
