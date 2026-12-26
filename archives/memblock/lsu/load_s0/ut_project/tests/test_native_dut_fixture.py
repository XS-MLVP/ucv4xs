"""Environment self-check for the root LoadUnitS0 native DUT fixture."""

import pytest


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_dut_fixture_lifecycle(native_dut):
    assert type(native_dut).__name__ == "DUTLoadUnitS0"
    assert native_dut.GetSimulator() == "verilator"
    native_dut.Step(1)
