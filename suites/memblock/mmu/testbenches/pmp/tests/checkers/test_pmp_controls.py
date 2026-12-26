import pytest

from suites.memblock.mmu.testbenches.pmp.checker import check_entries
from suites.memblock.mmu.testbenches.pmp.model import PmpModel, match_mask, pma_reset
from suites.memblock.mmu.testbenches.pmp.transactions import CsrWrite


def test_pma_reset_rejects_old_map_and_truncated_table():
    expected = pma_reset()
    assert expected[19]["a"] == 0 and expected[20]["addr"] == 0x4000000
    assert expected[30] == dict(c=1, atomic=1, a=1, x=1, w=1, r=1, addr=0x20000000000, mask=4095)
    actual = PmpModel().snapshot("pma")
    check_entries("pma", actual, expected)
    actual[19] = dict(actual[20])
    with pytest.raises(AssertionError, match=r"pma\[19\]"):
        check_entries("pma", actual, expected)
    with pytest.raises(AssertionError, match="32 pma"):
        check_entries("pma", actual[1:], expected)


def test_mask_grain_and_bad_lock_response():
    assert [match_mask(address) for address in (0, 511, 512, 1023, 2047)] == [4095, 4095, 8191, 8191, 16383]
    model = PmpModel()
    model.write_addr("pmp", 7, 0x7000)
    model.write_cfg("pmp", 8, 0x8F)
    model.write_addr("pmp", 7, 0x123)
    expected = model.snapshot("pmp")
    assert expected[7]["addr"] == 0x7000
    actual = model.snapshot("pmp")
    actual[7]["addr"] = 0x123
    with pytest.raises(AssertionError, match=r"pmp\[7\].addr"):
        check_entries("pmp", actual, expected)


def test_csr_transaction_rejects_aliasing():
    CsrWrite(4095, (1 << 64) - 1)
    for address, data in ((4096, 0), (-1, 0), (0, -1), (0, 1 << 64)):
        with pytest.raises(ValueError, match="does not fit"):
            CsrWrite(address, data)
