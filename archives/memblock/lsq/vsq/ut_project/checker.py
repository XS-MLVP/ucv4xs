"""Environment checker for VirtualStoreQueue.

Comparison uses Toffee Scoreboard in direct mode. Expected values come from the
independent StoreQueueReferenceModel input ledger; actual values come from the
immutable public-output snapshot sampled by the environment monitor. No DUT
internal register is read. Each comparison is attached to a checkpoint ID so a
failure names the promised check location.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from toffee import Scoreboard

from model import compare_snapshot_fields
from transactions import OutputSnapshot, PhysicalPtr, RobIdx


class CheckerContractError(ValueError):
    """Raised when a checkpoint plan or expected field set is malformed."""


def _normalize_value(value: Any) -> Any:
    if isinstance(value, PhysicalPtr):
        return value.as_int()
    if isinstance(value, RobIdx):
        return value.as_key()
    return value


@dataclass(frozen=True, slots=True)
class CheckRecord:
    checkpoint: str
    fields: tuple[str, ...]
    passed: bool


class EnvironmentChecker:
    """Direct-mode Scoreboard wrapper with checkpoint-labelled comparisons."""

    def __init__(self, checkpoints: Sequence[str] | None = None) -> None:
        self._boards: dict[str, Scoreboard] = {}
        self._records: list[CheckRecord] = []
        self._planned = 0
        self._checked = 0
        for checkpoint in checkpoints or ():
            self.board(checkpoint)

    def board(self, checkpoint: str) -> Scoreboard:
        if not isinstance(checkpoint, str) or not checkpoint:
            raise CheckerContractError("checkpoint id must be a nonempty string")
        if checkpoint not in self._boards:
            self._boards[checkpoint] = Scoreboard(checkpoint)
        return self._boards[checkpoint]

    @property
    def records(self) -> tuple[CheckRecord, ...]:
        return tuple(self._records)

    @property
    def planned(self) -> int:
        return self._planned

    @property
    def checked(self) -> int:
        return self._checked

    @property
    def outstanding(self) -> int:
        return self._planned - self._checked

    def check(
        self,
        checkpoint: str,
        expected_fields: Mapping[str, Any],
        actual: OutputSnapshot,
    ) -> None:
        """Compare the named fields against the snapshot at one checkpoint."""

        if not isinstance(expected_fields, Mapping) or not expected_fields:
            raise CheckerContractError(
                f"checkpoint {checkpoint} requires at least one expected field"
            )
        if not isinstance(actual, OutputSnapshot):
            raise CheckerContractError("actual must be an OutputSnapshot")
        expected = {
            name: _normalize_value(value)
            for name, value in expected_fields.items()
        }
        observed = compare_snapshot_fields(actual, dict(expected_fields))
        board = self.board(checkpoint)
        self._planned += 1
        try:
            board.check(expected=expected, actual=observed)
        except Exception:
            self._records.append(
                CheckRecord(
                    checkpoint=checkpoint,
                    fields=tuple(sorted(expected)),
                    passed=False,
                )
            )
            self._checked += 1
            raise
        else:
            self._records.append(
                CheckRecord(
                    checkpoint=checkpoint,
                    fields=tuple(sorted(expected)),
                    passed=True,
                )
            )
            self._checked += 1

    def check_plan(
        self,
        plan: Sequence[tuple[str, Sequence[str]]],
        expected_fields: Mapping[str, Any],
        actual: OutputSnapshot,
    ) -> None:
        """Run a checkpoint plan against one snapshot."""

        if not plan:
            raise CheckerContractError("check plan must not be empty")
        for checkpoint, field_names in plan:
            names = tuple(field_names)
            missing = [name for name in names if name not in expected_fields]
            if missing:
                raise CheckerContractError(
                    f"checkpoint {checkpoint} requests unmodeled fields {missing}; "
                    f"available={sorted(expected_fields)}"
                )
            subset = {name: expected_fields[name] for name in names}
            self.check(checkpoint, subset, actual)

    def summary(self) -> dict[str, Any]:
        per_checkpoint: dict[str, dict[str, int]] = {}
        for name, board in self._boards.items():
            status = board.status
            per_checkpoint[name] = {
                "checked": status.checked,
                "passed": status.passed,
                "failed": status.failed,
            }
        return {
            "planned": self._planned,
            "checked": self._checked,
            "outstanding": self.outstanding,
            "passed": sum(1 for record in self._records if record.passed),
            "failed": sum(1 for record in self._records if not record.passed),
            "checkpoints": per_checkpoint,
        }


# Promised check plans used by the environment transaction methods. The
# field-to-checkpoint mapping is an inferred candidate traceability link to
# docs/spec/design/VirtualStoreQueue.md and coverage.py checkpoint IDs.
DISPATCH_CHECK_PLAN: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("C-ADMIT-ORDER", ("empty",)),
    ("C-ENDPTR-TAIL", ("enq_ptr",)),
    ("C-EMPTY", ("empty", "sq_recover_stall", "redirect_ptr_valid")),
)

RESET_CHECK_PLAN: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "C-RESET-ASYNC",
        ("empty", "sq_recover_stall", "redirect_ptr_valid", "enq_ptr"),
    ),
)

IDLE_CHECK_PLAN: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("C-ENDPTR-TAIL", ("enq_ptr",)),
    ("C-EMPTY", ("empty", "sq_recover_stall", "redirect_ptr_valid")),
)
