"""Self-test that the root fixture owns the real native DUT lifecycle."""

import pytest


@pytest.mark.selftest
def test_native_dut_fixture_registers_real_dut(native_dut):
    """The fixture must yield the generated native DUT class, not a Python stand-in."""
    assert type(native_dut).__name__ == "DUTLoadUnitDataPath"
    assert native_dut.GetSimulator() == "verilator"
    assert hasattr(native_dut, "io_s3ShiftData")
    assert hasattr(native_dut, "io_s3ShiftAndExtData")
