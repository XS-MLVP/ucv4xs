"""Infrastructure self-check for the root native_dut fixture."""

import pytest


@pytest.mark.selftest
def test_native_dut_fixture(native_dut):
    assert native_dut.GetSimulator() == "verilator"
    assert hasattr(native_dut, "io_valid")
    assert hasattr(native_dut, "io_bits_coreid")
