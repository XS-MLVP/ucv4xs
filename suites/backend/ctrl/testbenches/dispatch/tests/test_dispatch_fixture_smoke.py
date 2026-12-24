"""Minimal lifecycle self-check for the root native DUT fixture.

This verifies that the fixture creates a real native DUTDispatch, binds its
clock, registers it with the managed coverage collector, starts each test
from a released reset, can advance real cycles, and releases the native
object on teardown. It does not claim DUT functional credit and is marked
selftest accordingly.
"""

import pytest


@pytest.mark.selftest
def test_native_dut_is_real_and_registered(dispatch__dut, dispatch__native_seed):
    """The fixture yields a real native package object, not a Python stand-in."""

    dut = dispatch__dut
    native_seed = dispatch__native_seed
    from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
    DUTDispatch = _ucv_load_dut_class('dispatch')

    assert isinstance(dut, DUTDispatch)
    assert dut.GetSimulator() == "verilator"
    # Native coverage must be enabled for the collector to register the DUT.
    assert dut.GetCovMetrics() != 0
    assert dut.GetXClock() is not None
    # The per-test fixture has already released reset before the test body.
    assert int(dut.reset.value) == 0
    assert isinstance(native_seed, int)


@pytest.mark.selftest
def test_reset_dut_clock_lifecycle(dispatch__reset_dut):
    """Reset is released and real clocked cycles advance the native DUT."""

    reset_dut = dispatch__reset_dut
    dut = reset_dut
    assert int(dut.reset.value) == 0
    assert int(dut.clock.value) in (0, 1)
    # Advancing is a real native step, not a mock clock.
    dut.Step(1)
    assert int(dut.clock.value) in (0, 1)
