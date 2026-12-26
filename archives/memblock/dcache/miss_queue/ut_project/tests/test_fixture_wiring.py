"""Self-check the root native_dut fixture wiring (not a DUT functional test)."""

import pytest

from conftest import _native_argv
from dut.MissQueue import DUTMissQueue


@pytest.mark.selftest
def test_native_dut_fixture_wiring(native_dut, request):
    """The fixture owns one real verilator DUT with requested seed declared."""
    assert isinstance(native_dut, DUTMissQueue)
    assert native_dut.GetSimulator() == "verilator"
    assert native_dut.GetXClock() is not None
    assert native_dut.GetCovMetrics() != 0

    expected_seed = int(request.config.getoption("toffee_ut_seed"))
    assert ("toffee_ut_seed", expected_seed) in request.node.user_properties
    assert _native_argv(expected_seed) == ["MissQueue", f"+verilator+seed+{expected_seed}"]


@pytest.mark.selftest
def test_native_dut_reset_state(native_dut):
    """Reset leaves no store MSHR active and the DUT can advance one cycle."""
    native_dut.Step(1)
    assert native_dut.io_mshr_store_empty.value == 1
