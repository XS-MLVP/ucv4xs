from dataclasses import replace

import pytest

from suites.soc.aia.testbenches.imsic_wrap.checker import check_step
from suites.soc.aia.testbenches.imsic_wrap.model import delivery
from suites.soc.aia.testbenches.imsic_wrap.transactions import Snapshot, Transfer


@pytest.mark.parametrize("changes", [dict(guest=0), dict(guest=0, machine=0xff00ff), dict(ack=1),
                                     dict(pending=128), dict(read_valid=1), dict(illegal=1), dict(data=1)])
def test_misroute_or_delay(changes):
    expected = delivery(8, 255)
    control = Snapshot(pending=256, guest=0xff00ff)
    check_step(1, Transfer(8), expected, control)
    with pytest.raises(AssertionError, match="edge 1"):
        check_step(1, Transfer(8), expected, replace(control, **changes))
