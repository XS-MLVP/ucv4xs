"""Real selftest: Toffee's Scoreboard is the comparison primitive and flags mismatch."""

import pytest
from toffee import Scoreboard, ScoreboardMismatch


@pytest.mark.selftest
def test_scoreboard_passes_and_flags_mismatch():
    board = Scoreboard("selftest", max_differences=4, capacity=4)
    board.check(expected=("rule", 0), actual=("rule", 0))
    assert board.status.passed >= 1

    with pytest.raises(ScoreboardMismatch):
        board.check(expected=("rule", 0), actual=("rule", 1))
    assert board.status.failed >= 1
