import pytest

from suites.backend.vec_region.testbenches.nf_mapped_elem_idx.checker import check_intervals
from suites.backend.vec_region.testbenches.nf_mapped_elem_idx.transactions import Interval, Segment


@pytest.mark.parametrize("fields,size", [(0, 1), (9, 1), (True, 4), (2, 0), (2, 3), (1, 16)])
def test_reject_invalid_segment(fields, size):
    with pytest.raises(ValueError):
        Segment(fields, size)


def test_reject_endpoint_and_slot_corruption():
    segment = Segment(1, 1)
    legal = tuple(Interval(start, start + 16) for start in range(0, 128, 16))
    check_intervals(segment, legal)
    for fault in (Interval(112, 0), Interval(112, 127), Interval(111, 128), legal[6]):
        with pytest.raises(AssertionError, match="slot 7"):
            check_intervals(segment, legal[:-1] + (fault,))
    with pytest.raises(AssertionError, match="expected 8 slots"):
        check_intervals(segment, legal[:-1])
