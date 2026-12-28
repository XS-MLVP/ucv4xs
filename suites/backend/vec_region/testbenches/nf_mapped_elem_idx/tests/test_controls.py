from dataclasses import replace

import pytest

from suites.backend.vec_region.testbenches.nf_mapped_elem_idx.checker import compare
from suites.backend.vec_region.testbenches.nf_mapped_elem_idx.transactions import Request, Snapshot


@pytest.mark.selftest
@pytest.mark.envcheck
def test_controls():
    req = Request(0, 1)
    expected = ((0, 16), (16, 32), (32, 48), (48, 64),
                (64, 80), (80, 96), (96, 112), (112, 128))
    good = Snapshot(0, 1, expected)
    compare(req, good, expected)
    bad = replace(good, ranges=expected[:-1] + ((112, 0),))
    with pytest.raises(AssertionError, match="112"):
        compare(req, bad, expected)
    with pytest.raises(AssertionError):
        compare(req, replace(good, ranges=expected[:-1]), expected)
    with pytest.raises(AssertionError):
        compare(req, replace(good, nf=1), expected)
