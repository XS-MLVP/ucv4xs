import pytest
from toffee import ScoreboardMismatch

from suites.soc.aia.testbenches.imsic.checker import compare_priority


@pytest.mark.selftest
@pytest.mark.envcheck
def test_priority_comparison(imsic_check):
    ut_check = imsic_check
    cell = "M-PRIORITY-1"
    expected = 0x00050005
    compare_priority(ut_check, cell, expected, 0x00050005)
    with pytest.raises(ScoreboardMismatch, match=cell):
        compare_priority(ut_check, cell, expected, 0x00250005)
