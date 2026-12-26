"""Fixture smoke selftest (not a DUT functional scenario)."""

import pytest


@pytest.mark.selftest
def test_native_dut_fixture(native_dut):
    assert native_dut is not None
    assert native_dut.GetSimulator() == "verilator"
    assert native_dut.GetXClock() is not None
    assert native_dut.dut is not None
    assert int(native_dut.reset.value) == 0
