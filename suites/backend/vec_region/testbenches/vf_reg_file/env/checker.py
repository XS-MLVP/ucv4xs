"""Independent comparison helpers for the VfRegFile environment.

Expected values come from the test's independent oracle.  This checker only
compares an expected/actual pair; it never reads the DUT to build an expected
value and it treats the read-port index or debug index as part of the compared
identity so a right payload on the wrong channel is still a failure.
"""

from __future__ import annotations

from typing import Sequence

from toffee import Scoreboard

from .transactions import DEBUG_PORT_COUNT, READ_PORT_COUNT


class CheckError(AssertionError):
    """A comparison or identity check failed."""


class VfRegFileChecker:
    """Single comparison path used by legitimate scenarios and error controls."""

    def __init__(self, name: str = "vfregfile") -> None:
        self._board = Scoreboard(name)
        self.checks = 0

    def check_read(
        self,
        port: int,
        expected: int,
        actual: int,
        *,
        cycle: int | None = None,
    ) -> None:
        self._check_index("read port", port, READ_PORT_COUNT)
        self._board.check(
            expected=(port, int(expected)),
            actual=(port, int(actual)),
        )
        self.checks += 1

    def check_reads(
        self,
        expected: Sequence[int],
        actual: Sequence[int],
        *,
        cycle: int | None = None,
    ) -> None:
        if len(expected) != READ_PORT_COUNT or len(actual) != READ_PORT_COUNT:
            raise CheckError(
                f"read comparison needs {READ_PORT_COUNT} values per side, "
                f"expected={len(expected)} actual={len(actual)}"
            )
        for port, (want, got) in enumerate(zip(expected, actual)):
            self.check_read(port, want, got, cycle=cycle)

    def check_debug(
        self,
        index: int,
        expected: int,
        actual: int,
        *,
        cycle: int | None = None,
    ) -> None:
        self._check_index("debug index", index, DEBUG_PORT_COUNT)
        self._board.check(
            expected=(index, int(expected)),
            actual=(index, int(actual)),
        )
        self.checks += 1

    def check_debug_snapshot(
        self,
        expected: Sequence[int],
        actual: Sequence[int],
        *,
        indexes: Sequence[int] | None = None,
        cycle: int | None = None,
    ) -> None:
        if len(expected) != len(actual):
            raise CheckError(
                f"debug comparison length mismatch: "
                f"expected={len(expected)} actual={len(actual)}"
            )
        selected = list(range(len(expected))) if indexes is None else list(indexes)
        if len(selected) != len(expected):
            raise CheckError("debug index selection does not match values")
        for index, want, got in zip(selected, expected, actual):
            self.check_debug(index, want, got, cycle=cycle)

    @staticmethod
    def _check_index(label: str, index: int, limit: int) -> None:
        if isinstance(index, bool) or not isinstance(index, int):
            raise CheckError(f"{label} must be an integer: {index!r}")
        if not 0 <= index < limit:
            raise CheckError(f"{label} out of range [0, {limit}): {index}")


class ObservationError(AssertionError):
    """An observation stream is missing, duplicated or out of order."""


class CycleLedger:
    """Require exactly one immutable observation for each issued cycle."""

    def __init__(self) -> None:
        self._seen: set[int] = set()
        self.count = 0

    def record(self, observation: object) -> None:
        cycle = getattr(observation, "cycle", None)
        if isinstance(cycle, bool) or not isinstance(cycle, int):
            raise ObservationError(
                f"observation cycle must be an integer: {cycle!r}"
            )
        if cycle in self._seen:
            raise ObservationError(f"duplicate observation for cycle {cycle}")
        self._seen.add(cycle)
        self.count += 1

    def finish(self, expected: int) -> int:
        if expected < 0:
            raise ValueError("expected cycle count cannot be negative")
        if self.count != expected:
            raise ObservationError(
                f"observed {self.count} cycles, expected {expected}"
            )
        return self.count
