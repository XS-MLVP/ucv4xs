import pytest
from toffee import ScoreboardMismatch
from suites.soc.mbist.testbenches.mbist_intf_frontend.checker import Checker
from suites.soc.mbist.testbenches.mbist_intf_frontend.transactions import WIDTHS


@pytest.mark.selftest
@pytest.mark.envcheck
def test_integrity(mbist_intf_frontend_check):
    ut_check = mbist_intf_frontend_check
    expected = dict(array=129, all=0, req=1, writeen=0, readen=1,
                    be=1 << 75, addr=31, addr_rd=992, indata=17,
                    ack=1, outdata=1 << 191)
    checker = Checker(ut_check)
    checker.compare(0, expected, expected.copy())
    assert checker.completed == 1
    for name, width in WIDTHS.items():
        corrupted = expected.copy()
        corrupted[name] ^= 1 << (width - 1)
        with pytest.raises(ScoreboardMismatch, match="M-" + name.upper() + "-"):
            checker.compare(1, expected, corrupted)
    for wrong_uid in (0, 2):
        with pytest.raises(AssertionError):
            checker.compare(wrong_uid, expected, expected.copy())
    checker.compare(1, expected, expected.copy())
    assert checker.completed == 2
