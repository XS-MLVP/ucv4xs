from dataclasses import replace

import pytest

from suites.memblock.mmu.testbenches.tlb.checker import check_translation
from suites.memblock.mmu.testbenches.tlb.env import PtwSnap, TlbSnap
from suites.memblock.mmu.testbenches.tlb.model import TlbResponse


@pytest.mark.parametrize("field", ["paddr", "pbmt", "pf", "af", "gpf", "fake_or_nonleaf"])
def test_detect_hit_corruption(field):
    expected = TlbResponse(0x12345080, 0, 2, 0, 0, 0, 0)
    clean = TlbSnap(0x12345080, 0, 2, 0, 0, 0, 0, 0, PtwSnap(0, 0, 0, 0))
    check_translation(clean, expected, "control")
    with pytest.raises(AssertionError, match="injected"):
        check_translation(replace(clean, **{field: 1}), expected, "injected")
