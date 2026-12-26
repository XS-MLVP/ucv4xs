import pytest

from suites.memblock.mmu.testbenches.tlbfa.checker import check_rejected_fault
from suites.memblock.mmu.testbenches.tlbfa.transactions import FaultRefresh


def test_rejection_requires_miss_no_touch_no_conflict():
    check_rejected_fault(0, 0, 0)
    for fault in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        with pytest.raises(AssertionError):
            check_rejected_fault(*fault)
    with pytest.raises(TypeError):
        FaultRefresh(True, 2)
