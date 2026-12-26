import pytest

from suites.soc.mbist.testbenches.mbist_intf_frontend.checker import check_transfer
from suites.soc.mbist.testbenches.mbist_intf_frontend.transactions import Transfer


@pytest.mark.parametrize("name,bit", [("mask", 75), ("write_data", 191), ("read_data", 191),
                                      ("acknowledge", 0), ("read_address", 9), ("write_address", 9)])
def test_dropped_bits_fail(name, bit):
    transfer = Transfer(**{name: 1 << bit})
    check_transfer(transfer, dict(vars(transfer)))
    with pytest.raises(AssertionError, match=name):
        check_transfer(transfer, {**vars(transfer), name: 0})
    with pytest.raises(ValueError, match=name):
        Transfer(**{name: 1 << (bit + 1)})
