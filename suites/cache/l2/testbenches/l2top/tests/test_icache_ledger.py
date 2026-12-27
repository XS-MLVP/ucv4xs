"""Paired controls for the two-beat comparison, outside DUT coverage."""

import pytest

from suites.cache.l2.testbenches.l2top.checker import ColdLedger
from suites.cache.l2.testbenches.l2top.coverage import COLD_COVERAGE
from suites.cache.l2.testbenches.l2top.transactions import ICacheGet


@pytest.mark.selftest
def test_cold_ledger_controls():
    def pending():
        ledger = ColdLedger(ICacheGet(), COLD_COVERAGE.instantiate("control", capture=False))
        ledger.accepted, ledger.req, ledger.dat_count = 1, 2, 2
        return ledger

    # Independent byte vectors from the archived peer input.
    lo = dict(opcode=1, param=0, size=6, source=0, sink=0x300, denied=0, corrupt=0,
              data=0x01030204060708091b1d21282a30ff0011553300050a0ab1ceffe018badc0102)
    hi = dict(lo, data=0xfdfe7f803030c3d6e7f8afc0a7ff11234657e9e70549f7fdbade8b4424009008)
    with pytest.raises(AssertionError, match="D source"):
        pending().consume_d(5, dict(lo, source=1))
    with pytest.raises(AssertionError, match="D data"):
        pending().consume_d(5, hi)
    ledger = pending()
    ledger.consume_d(5, lo)
    with pytest.raises(AssertionError, match="outstanding"):
        ledger.finish(17)
    ledger.consume_d(6, hi)
    with pytest.raises(AssertionError, match="extra D"):
        ledger.consume_d(7, lo)
    ledger.finish(18)

    stalled = pending()
    stalled.record("dat2", 4)
    offered = {"d_" + key: value for key, value in lo.items()}
    offered.update(d_valid=1, d_ready=0)
    assert not stalled.ready_for_d(1)
    stalled.observe_d(5, dict(offered, d_valid=0, d_data=0))
    assert not stalled.ready_for_d(1)
    with pytest.raises(AssertionError, match="D data"):
        stalled.observe_d(6, dict(offered, d_data=hi["data"]))
    stalled.observe_d(7, offered)
    assert stalled.ready_for_d(1) and not stalled.sinks
    stalled.observe_d(8, dict(offered, d_ready=1))
    assert not stalled.ready_for_d(1) and len(stalled.sinks) == 1
    with pytest.raises(AssertionError, match="D data"):
        stalled.observe_d(9, offered)
    stalled.observe_d(10, dict(offered, d_data=hi["data"]))
    assert stalled.ready_for_d(1) and stalled.completed is None
    stalled.observe_d(11, dict(offered, d_ready=1, d_data=hi["data"]))
    stalled.finish(23)
