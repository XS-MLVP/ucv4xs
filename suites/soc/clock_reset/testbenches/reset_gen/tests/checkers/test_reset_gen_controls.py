import pytest

from suites.soc.clock_reset.testbenches.reset_gen.checker import check_reset
from suites.soc.clock_reset.testbenches.reset_gen.model import ReleaseTimer
from suites.soc.clock_reset.testbenches.reset_gen.transactions import ResetLevels, ResetObservation


def test_requires_known_history_and_boolean_inputs():
    with pytest.raises(ValueError, match="assert the selected reset"):
        ReleaseTimer().cycle(ResetLevels(system=True, use_logic=True))
    with pytest.raises(TypeError, match="boolean"):
        ResetLevels(logic=2)


@pytest.mark.parametrize("fault,phase", [(ResetObservation(0, 0), "before_edge"),
                                         (ResetObservation(1, 1), "after_edge")])
def test_early_or_late_release_is_detected(fault, phase):
    timer = ReleaseTimer()
    timer.cycle(ResetLevels(logic=True, use_logic=True))
    for _ in range(2):
        timer.cycle(ResetLevels())
    expected = timer.cycle(ResetLevels())
    check_reset(ResetLevels(), expected, ResetObservation(1, 0))
    with pytest.raises(AssertionError, match=phase):
        check_reset(ResetLevels(), expected, fault)
