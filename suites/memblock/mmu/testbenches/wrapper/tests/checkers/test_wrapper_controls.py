from dataclasses import replace

import pytest

from suites.memblock.mmu.testbenches.wrapper.checker import check_flags
from suites.memblock.mmu.testbenches.wrapper.transactions import PayloadFlags


def test_reject_single_flag_corruption_and_spurious_conflict():
    expected = PayloadFlags(0, 1, 0, 1)
    check_flags(expected, expected, 0, "clean")
    for name, value in vars(expected).items():
        with pytest.raises(AssertionError, match="expected"):
            check_flags(expected, replace(expected, **{name: 1 - value}), 0, name)
    with pytest.raises(AssertionError, match="conflict"):
        check_flags(expected, expected, 1, "single match")
