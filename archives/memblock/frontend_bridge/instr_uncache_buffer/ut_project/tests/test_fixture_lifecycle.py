"""Self-check for the root native_dut fixture registration and lifecycle.

This is verification-infrastructure evidence only (marked `selftest`); it is
not DUT functional credit.
"""

import pytest

from dut.InstrUncacheBuffer import DUTInstrUncacheBuffer


@pytest.mark.selftest
def test_native_dut_fixture_lifecycle(native_dut):
    """The fixture exposes a real native DUT already reset to idle."""
    assert isinstance(native_dut, DUTInstrUncacheBuffer)
    assert native_dut.GetSimulator() == "verilator"
    assert native_dut.auto_in_a_ready.value == 1
    assert native_dut.auto_in_d_valid.value == 0
    assert native_dut.auto_out_a_valid.value == 0
    assert native_dut.auto_out_d_ready.value == 1
    native_dut.Step(1)
    assert native_dut.auto_in_a_ready.value == 1
