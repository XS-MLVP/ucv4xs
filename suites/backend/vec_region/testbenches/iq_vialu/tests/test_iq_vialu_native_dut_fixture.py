"""Native DUT fixture smoke self-check (not DUT functional credit)."""

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueVialu = _ucv_load_dut_class('iq_vialu')


@pytest.mark.selftest
def test_native_dut_fixture_resolves(iq_vialu__native_dut):
    """The root fixture must yield a real, steppable native DUT instance."""
    native_dut = iq_vialu__native_dut
    assert isinstance(native_dut, DUTIssueQueueVialu)
    assert native_dut.SIMULATOR == "verilator"
    native_dut.in_enq_0_valid.value = 0
    native_dut.Step(1)
