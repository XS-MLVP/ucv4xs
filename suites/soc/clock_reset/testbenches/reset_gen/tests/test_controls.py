import pytest
from toffee import ScoreboardMismatch
from suites.soc.clock_reset.testbenches.reset_gen.model import ResetModel
from suites.soc.clock_reset.testbenches.reset_gen.transactions import Levels
from suites.soc.clock_reset.testbenches.reset_gen.checker import compare, complete


@pytest.mark.selftest
@pytest.mark.envcheck
def test_timing(reset_gen_check):
    ut_check = reset_gen_check
    model = ResetModel()
    trace = [Levels(reset=1), Levels(), Levels(), Levels()]
    expected = [1, 1, 1, 0]
    assert [model.predict(x, True) for x in trace] == expected
    compare(ut_check, "M-10", expected, expected.copy())
    early = expected.copy()
    early[2] = 0
    with pytest.raises(ScoreboardMismatch, match="M-10"):
        compare(ut_check, "M-10", expected, early)
    complete(8, 4)
    with pytest.raises(AssertionError):
        complete(7, 4)
