from itertools import product

from suites.backend.vec_region.testbenches.nf_mapped_elem_idx.transactions import Interval, Segment


def test_smoke(nf_mapped_elem_idx):
    mapping = nf_mapped_elem_idx.map_segment
    assert mapping(Segment(8, 8)) == (Interval(0, 2),) * 8
    assert mapping(Segment(1, 1))[-1] == Interval(112, 128)
    assert mapping(Segment(3, 4)) == (
        Interval(0, 4), Interval(0, 4), Interval(0, 4),
        Interval(4, 8), Interval(4, 8), Interval(4, 8),
        Interval(8, 12), Interval(8, 12),
    )


def test_all_field_counts_and_widths(nf_mapped_elem_idx):
    for fields, size in product(range(1, 9), (1, 2, 4, 8)):
        nf_mapped_elem_idx.map_segment(Segment(fields, size))
    nf_mapped_elem_idx.require_all_segments()
