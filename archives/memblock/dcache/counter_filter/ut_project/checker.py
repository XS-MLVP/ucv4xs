"""Independent checker and comparison path for CounterFilter transactions.

The checker uses Toffee's direct `Scoreboard.check` comparison for every
same-cycle snapshot of all three query ports.  It also verifies that the
observed input fields equal the transaction the environment drove, so a
binding/driver defect cannot be mistaken for a DUT response mismatch, and
checks the model's per-identity obligation conservation at finish time.
"""

from __future__ import annotations

from dataclasses import dataclass

from toffee import Scoreboard

from model import CounterFilterReferenceModel, ResetRecord
from transactions import (
    CycleObservation,
    EnqBatch,
    QueryBatch,
    QueryPortObservation,
)

_QUERY_FIELDS = (
    "cycle_index",
    "edge_index",
    "port",
    "req_valid",
    "req_idx",
    "req_way",
    "resp",
)


def compare_query_port(
    expected: QueryPortObservation, actual: QueryPortObservation
) -> None:
    differences = [
        f"{name}: expected {getattr(expected, name)!r}, actual {getattr(actual, name)!r}"
        for name in _QUERY_FIELDS
        if getattr(expected, name) != getattr(actual, name)
    ]
    if differences:
        raise AssertionError("query port mismatch: " + "; ".join(differences))


@dataclass(frozen=True, slots=True)
class CheckSummary:
    cycles_checked: int
    ports_checked: int
    resets_recorded: int
    scoreboard_passed: int
    scoreboard_failed: int
    accounting: dict[str, int]
    accounting_issues: tuple[str, ...]
    outstanding: int


class CounterFilterChecker:
    """Compare all query ports and enforce model obligation conservation."""

    def __init__(self, name: str = "counter_filter.query") -> None:
        self.scoreboard = Scoreboard(name, compare=compare_query_port)
        self.cycles_checked = 0
        self.ports_checked = 0
        self.resets_recorded = 0
        self._reset_history: list[ResetRecord] = []

    def check_observed_inputs(
        self,
        observation: CycleObservation,
        requested_enq: EnqBatch,
        requested_query: QueryBatch,
    ) -> None:
        expected_values = requested_enq.drive_values()
        expected_values.update(requested_query.drive_values())
        actual_values = observation.raw()
        mismatches = [
            f"{name}: drove {expected!r}, observed {actual_values.get(name)!r}"
            for name, expected in expected_values.items()
            if actual_values.get(name) != expected
        ]
        if mismatches:
            raise AssertionError(
                "input drive/binding mismatch (facility error): " + "; ".join(mismatches)
            )

    def check_query_cycle(
        self,
        observation: CycleObservation,
        expected_responses: tuple[int, int, int],
    ) -> None:
        for port in (0, 1, 2):
            request = observation.query.ports[port]
            actual = QueryPortObservation(
                cycle_index=observation.cycle_index,
                edge_index=observation.edge_index,
                port=port,
                req_valid=request.valid,
                req_idx=request.idx,
                req_way=request.way,
                resp=observation.responses[port],
            )
            expected = QueryPortObservation(
                cycle_index=observation.cycle_index,
                edge_index=observation.edge_index,
                port=port,
                req_valid=request.valid,
                req_idx=request.idx,
                req_way=request.way,
                resp=expected_responses[port],
            )
            self.scoreboard.check(expected=expected, actual=actual)
        self.cycles_checked += 1
        self.ports_checked += 3

    def record_reset(self, record: ResetRecord) -> None:
        self.resets_recorded += 1
        self._reset_history.append(record)

    def finish(
        self,
        model: CounterFilterReferenceModel,
        *,
        expected_observations: int | None = None,
        require_drained: bool = False,
    ) -> CheckSummary:
        status = self.scoreboard.status
        if status.failed:
            raise AssertionError(
                f"scoreboard recorded {status.failed} failed comparisons"
            )
        issues = tuple(model.accounting_issues())
        if issues:
            raise AssertionError(
                "transaction conservation failed: " + "; ".join(issues)
            )
        if expected_observations is not None and self.cycles_checked != expected_observations:
            raise AssertionError(
                f"compared {self.cycles_checked} observations, expected {expected_observations}"
            )
        if require_drained and model.occupancy != 0:
            raise AssertionError(
                f"outstanding entries remain at finish: {model.occupancy} "
                f"({sorted(model.active_lines())})"
            )
        return CheckSummary(
            cycles_checked=self.cycles_checked,
            ports_checked=self.ports_checked,
            resets_recorded=self.resets_recorded,
            scoreboard_passed=status.passed,
            scoreboard_failed=status.failed,
            accounting=model.summary(),
            accounting_issues=issues,
            outstanding=model.occupancy,
        )
