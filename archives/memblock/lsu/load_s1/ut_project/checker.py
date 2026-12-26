"""Independent checker and completion ledger for LoadUnitS1.

Expected values are supplied by the caller (the independent model in a later
stage); this module never reads DUT internals or derives expected values from
actual outputs.  Toffee Scoreboard performs the field comparison, while the
ledger records offered / cancelled / accepted / completed / outstanding
obligations per cycle uid so finish() cannot silently accept unpaid work.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from toffee import Scoreboard

from env.monitor import PortSnapshot


@dataclass(frozen=True)
class CycleExpectation:
    """Expected public-port values and obligation outcome for one cycle."""

    uid: int
    ports: Mapping[str, int]
    offered: bool = False
    cancelled: bool = False
    completed: bool = False

    def __post_init__(self) -> None:
        if self.cancelled and not self.offered:
            raise ValueError(
                f"uid {self.uid}: cancelled cycle must also be offered"
            )
        if self.completed and self.cancelled:
            raise ValueError(
                f"uid {self.uid}: cancelled cycle cannot complete"
            )
        if self.completed and not self.offered:
            raise ValueError(
                f"uid {self.uid}: completion requires an offered cycle"
            )
        if "io_pipeOut_valid" in self.ports:
            declared = bool(int(self.ports["io_pipeOut_valid"]))
            if declared != self.completed:
                raise ValueError(
                    f"uid {self.uid}: io_pipeOut_valid expectation "
                    f"{declared} disagrees with completed={self.completed}"
                )


@dataclass(frozen=True)
class CheckerStatus:
    cycles_checked: int
    offered: int
    accepted: int
    cancelled: int
    completed: int
    outstanding: tuple[int, ...]
    scoreboard_status: Any = None


class LoadUnitS1Checker:
    """Direct Scoreboard comparison plus per-uid completion accounting."""

    def __init__(self, name: str = "loadunits1.checker", *, max_differences: int = 20) -> None:
        self.name = name
        self._scoreboard = Scoreboard(
            name, compare=self._compare, max_differences=max_differences
        )
        self._cycles_checked = 0
        self._offered = 0
        self._accepted = 0
        self._cancelled = 0
        self._completed = 0
        self._seen_uids: set[int] = set()
        self._outstanding: dict[int, CycleExpectation] = {}
        self._last_snapshot: PortSnapshot | None = None

    @property
    def scoreboard(self) -> Scoreboard:
        return self._scoreboard

    @property
    def last_snapshot(self) -> PortSnapshot | None:
        return self._last_snapshot

    @staticmethod
    def _compare(expected: Mapping[str, int], actual: PortSnapshot) -> None:
        if not isinstance(expected, Mapping):
            raise TypeError("expected must be a mapping of port name to integer")
        if not isinstance(actual, PortSnapshot):
            raise TypeError("actual must be a PortSnapshot")
        differences: list[str] = []
        expected_keys = set(expected)
        actual_keys = set(actual.keys())
        missing = sorted(expected_keys - actual_keys)
        if missing:
            differences.append(f"missing actual ports: {missing}")
        for port in sorted(expected_keys & actual_keys):
            if port in actual.unknown:
                differences.append(f"{port}: actual is X/Z")
                continue
            ev = int(expected[port])
            av = int(actual[port])
            if ev != av:
                differences.append(
                    f"{port}: expected=0x{ev:x} actual=0x{av:x}"
                )
        if differences:
            raise AssertionError("; ".join(differences))

    def check_cycle(self, expected: CycleExpectation, actual: PortSnapshot) -> None:
        """Compare one cycle snapshot and update the obligation ledger."""

        if not isinstance(expected, CycleExpectation):
            raise TypeError("expected must be a CycleExpectation")
        if not isinstance(actual, PortSnapshot):
            raise TypeError("actual must be a PortSnapshot")
        if expected.uid in self._seen_uids:
            raise ValueError(f"duplicate cycle uid {expected.uid}")

        ports = dict(expected.ports)
        ports.setdefault("io_pipeOut_valid", int(expected.completed))
        self._scoreboard.check(expected=ports, actual=actual)

        self._seen_uids.add(expected.uid)
        self._cycles_checked += 1
        if expected.offered:
            self._offered += 1
            if expected.cancelled:
                self._cancelled += 1
            else:
                self._accepted += 1
                if expected.completed:
                    self._completed += 1
                else:
                    self._outstanding[expected.uid] = expected
        self._last_snapshot = actual

    def finish(self) -> CheckerStatus:
        """Seal the ledger and reject outstanding or unbalanced obligations."""

        problems: list[str] = []
        if self._outstanding:
            problems.append(
                f"outstanding accepted cycles: {sorted(self._outstanding)}"
            )
        if self._offered != self._cancelled + self._accepted:
            problems.append(
                f"offered={self._offered} != cancelled={self._cancelled} "
                f"+ accepted={self._accepted}"
            )
        if self._accepted != self._completed:
            problems.append(
                f"accepted={self._accepted} != completed={self._completed}"
            )
        if problems:
            raise AssertionError("; ".join(problems))
        return CheckerStatus(
            cycles_checked=self._cycles_checked,
            offered=self._offered,
            accepted=self._accepted,
            cancelled=self._cancelled,
            completed=self._completed,
            outstanding=tuple(sorted(self._outstanding)),
            scoreboard_status=self._scoreboard.status,
        )
