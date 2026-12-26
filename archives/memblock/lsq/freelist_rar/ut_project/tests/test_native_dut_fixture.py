"""Fixture smoke selftest: the native_dut fixture owns a real BitMapFreeList DUT."""

import pytest

from dut.BitMapFreeList import DUTBitMapFreeList


@pytest.mark.selftest
def test_native_dut_fixture_is_real(native_dut, request):
    assert isinstance(native_dut, DUTBitMapFreeList)
    assert native_dut.GetSimulator() == "verilator"
    assert native_dut.clock is not None
    assert native_dut.io_freeBitmap is not None
    requested = request.config.getoption("--toffee-ut-seed")
    assert ("toffee_ut_seed", requested) in request.node.user_properties
