import pytest
from toffee import ScoreboardMismatch

from suites.backend.ctrl.testbenches.top_down_gen.checker import compare, predict
from suites.backend.ctrl.testbenches.top_down_gen.transactions import Cycle, QUIET


@pytest.mark.envcheck
@pytest.mark.selftest
def test_event_identity(top_down_gen_check):
    ut_check = top_down_gen_check
    history = [QUIET, Cycle(), Cycle(integer=4, replay=1, misses=3), QUIET]
    expected, _ = predict(history)
    good = (0, 1, 0, 1, 1, 0)
    assert expected == good
    compare(ut_check, expected, good)
    for i, name in enumerate(("EXEC", "LOAD", "STORE", "L1", "L2", "L3")):
        wrong = list(good)
        wrong[i] ^= 32
        with pytest.raises(ScoreboardMismatch, match=f"M-{name}-{good[i]}"):
            compare(ut_check, expected, wrong)
    with pytest.raises(ScoreboardMismatch, match="M-LOAD-1"):
        compare(ut_check, expected, (0, 0, 1, 1, 1, 0))
    with pytest.raises(AssertionError):
        compare(ut_check, expected, good[:-1])
