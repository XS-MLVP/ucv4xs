"""Independent comparison for FpRegFile cycles.

Expected values come from :class:`env.oracle.FpRegFileOracle`, which is built
from the recorded write inputs only.  The checker never reads the DUT memory or
re-derives an answer from a read output.  Each comparison goes through a Toffee
``Scoreboard`` so the first mismatch is raised immediately with the field and
cycle that produced it.
"""

from __future__ import annotations

from toffee import Scoreboard, ScoreboardMismatch


class FpRegFileCheckError(AssertionError):
    """A real expected/actual mismatch with field and cycle context."""


class FpRegFileChecker:
    def __init__(self, name: str = "FpRegFile.cycle"):
        self.name = name
        self.scoreboard = Scoreboard(name)
        self.checked = 0
        self.skipped_uninitialized = 0

    def check(self, expected: int, actual: int, field: str) -> None:
        try:
            self.scoreboard.check(expected=int(expected), actual=int(actual))
        except ScoreboardMismatch as error:
            raise FpRegFileCheckError(
                "%s: expected %#018x, actual %#018x" % (field, expected, actual)
            ) from error
        self.checked += 1

    def skip_uninitialized(self, field: str) -> None:
        self.skipped_uninitialized += 1

    def stats(self) -> dict:
        return {
            "checked": self.checked,
            "skipped_uninitialized": self.skipped_uninitialized,
        }
