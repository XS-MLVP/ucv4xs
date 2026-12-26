import pytest

from suites.backend.vec_region.testbenches.get_e8_offset_in_vreg.checker import check_offset
from suites.backend.vec_region.testbenches.get_e8_offset_in_vreg.transactions import Element


@pytest.mark.parametrize("index,size", [(-1, 1), (128, 1), (1, 0), (1, 3), (1, 16), (1, True)])
def test_reject_invalid_inputs(index, size):
    with pytest.raises(ValueError):
        Element(index, size)


def test_reject_wrong_unit_and_missed_wrap():
    element = Element(5, 4)
    check_offset(element, 4)
    for wrong in (5, 20, 0):
        with pytest.raises(AssertionError, match="expected byte offset 4"):
            check_offset(element, wrong)
