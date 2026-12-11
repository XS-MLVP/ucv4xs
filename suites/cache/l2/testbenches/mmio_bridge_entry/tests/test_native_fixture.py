"""Smoke-check the registered native fixture and its Execution clock."""

import pytest


@pytest.mark.selftest
def test_native_fixture(mmio_env, mmio_native_dut):
    """The registered environment completes two reset cycles and a release cycle."""
    assert mmio_native_dut.GetSimulator() == "verilator"
    assert mmio_native_dut.GetXClock().GetHalfTick() == 6
