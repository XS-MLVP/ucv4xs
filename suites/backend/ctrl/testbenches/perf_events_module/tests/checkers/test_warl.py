import pytest

from suites.backend.ctrl.testbenches.perf_events_module.checker import check_readback
from suites.backend.ctrl.testbenches.perf_events_module.model import update
from suites.backend.ctrl.testbenches.perf_events_module.transactions import Access, Readback


@pytest.mark.parametrize("fault", [1, 1 << 40, 1 << 45, 1 << 50, 1 << 56, 1 << 63])
def test_independent_retention_and_corruption(fault):
    old = 4 << 40
    access = Access((1 << 63) | (7 << 55) | (1 << 50) | (2 << 45) | (3 << 40) | 7, write=True)
    wanted = (1 << 63) | (1 << 50) | (2 << 45) | old | 7
    expected = update(old, access)
    check_readback(access, expected, Readback(old, wanted))
    with pytest.raises(AssertionError, match="after edge"):
        check_readback(access, expected, Readback(old, wanted ^ fault))
    with pytest.raises(AssertionError, match="before edge"):
        check_readback(access, expected, Readback(old ^ fault, wanted))
