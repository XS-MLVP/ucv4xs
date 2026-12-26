import pytest

from suites.backend.ctrl.testbenches.h_perf_counter.checker import check_result
from suites.backend.ctrl.testbenches.h_perf_counter.transactions import Events


@pytest.mark.parametrize("codes, wanted", [((4, 1, 2), 7), ((1, 2, 4), 3), ((0, 4, 0), 63)])
def test_grouping_and_fault(codes, wanted):
    events = Events((63, 2, 7, 6) + (0,) * 22, (1, 2, 3, 4), codes)
    check_result(events, wanted)
    with pytest.raises(AssertionError, match="fourth edge"):
        check_result(events, wanted ^ 1)


@pytest.mark.parametrize("changes", [dict(values=(0,) * 25), dict(values=(64,) * 26),
                                    dict(selectors=(0, 27, 1, 0)), dict(operators=(0, 3, 0))])
def test_invalid_sources(changes):
    with pytest.raises(ValueError):
        Events(**changes)
