"""Smoke check that the registered native DUT is alive after reset."""

import pytest

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueFaluFmul = _ucv_load_dut_class('iq_falu_fmul')


@pytest.mark.selftest
def test_native_dut_reset_smoke(iq_falu_fmul__dut):
    dut = iq_falu_fmul__dut
    assert isinstance(dut, DUTIssueQueueFaluFmul)
    assert dut.GetXClock() is not None
    assert dut.out_validNum.value == 0
    assert dut.out_canAccept.value == 1
