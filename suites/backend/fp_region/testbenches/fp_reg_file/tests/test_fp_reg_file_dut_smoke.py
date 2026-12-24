"""Environment smoke: build the real native FpRegFile DUT and advance a clock.

This only proves the fixture wiring creates, registers and steps the real
compiled DUT. It is a self-check and is not functional-verification credit.
"""

import pytest


@pytest.mark.selftest
def test_native_dut_constructs_and_steps(fp_reg_file__native_dut):
    native_dut = fp_reg_file__native_dut
    native_dut.InitClock("clock")
    native_dut.Step(1)
    assert native_dut.SIMULATOR == "verilator"
