import pytest

from suites.backend.ctrl.testbenches.top_down_gen.checker import check_window
from suites.backend.ctrl.testbenches.top_down_gen.transactions import Cycle, Memory


@pytest.mark.parametrize("slot", range(6))
def test_miss_prefix_and_corruption(slot):
    window = (Cycle(), Cycle(), Cycle(4, memory=Memory(True, True, True, True, False, True)))
    expected = (0, 1, 0, 1, 0, 0)
    check_window(window, expected)
    wrong = list(expected)
    wrong[slot] ^= 1
    with pytest.raises(AssertionError, match="window"):
        check_window(window, tuple(wrong))


def test_reject_count_overflow():
    with pytest.raises(ValueError, match="five-bit"):
        Cycle(32)
