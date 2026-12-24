"""Minimal fixture self-check for the real MemCtrl native DUT.

This is infrastructure evidence only: it proves that the project fixture
resolves the built native package, receives the runner seed, and can advance
the real simulator. It makes no functional claim about MemCtrl.
"""

import pytest

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTMemCtrl = _ucv_load_dut_class('mem_ctrl')


@pytest.mark.selftest
def test_native_dut_fixture_resolves_built_package(mem_ctrl__native_dut):
    """The fixture yields the built MemCtrl DUT, not a stand-in."""
    native_dut = mem_ctrl__native_dut
    assert isinstance(native_dut, DUTMemCtrl)
    assert type(native_dut).__name__ == "DUTMemCtrl"
    assert native_dut.dut is not None
    assert native_dut.GetXClock() is native_dut.xclock


@pytest.mark.selftest
def test_native_dut_fixture_uses_requested_seed(mem_ctrl__native_dut, request):
    """The requested runner seed reaches the fixture construction path."""
    native_dut = mem_ctrl__native_dut
    requested = int(request.config.getoption("toffee_ut_seed"))
    assert native_dut.requested_seed == requested


@pytest.mark.selftest
def test_native_dut_fixture_advances_real_simulator(mem_ctrl__native_dut):
    """One real clock step evaluates the built simulator and ports stay readable."""
    native_dut = mem_ctrl__native_dut
    native_dut.Step(1)
    assert native_dut.dut is not None
    assert isinstance(native_dut.io_ssit2Rename_0_valid.value, int)
