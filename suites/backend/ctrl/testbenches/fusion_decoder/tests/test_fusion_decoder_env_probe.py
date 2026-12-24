"""Fixture smoke: the root fixture owns one registered native DUT."""

import pytest

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTFusionDecoder = _ucv_load_dut_class('fusion_decoder')


@pytest.mark.selftest
@pytest.mark.envcheck
def test_dut_fixture_registers_native_dut(fusion_decoder__dut):
    dut = fusion_decoder__dut
    assert isinstance(dut, DUTFusionDecoder)
    assert dut.GetSimulator() == "verilator"
    assert dut.GetXClock() is not None
