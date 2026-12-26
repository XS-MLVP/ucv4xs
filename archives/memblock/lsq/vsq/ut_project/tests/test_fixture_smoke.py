"""Fixture lifecycle selftest for the real native VirtualStoreQueue DUT."""

import pytest


@pytest.mark.selftest
def test_native_dut_fixture_lifecycle(native_dut):
    assert native_dut.__class__.__name__ == "DUTVirtualStoreQueue"
    assert native_dut.SIMULATOR == "verilator"
    assert native_dut.reset.value == 0
    assert native_dut.clock.value in (0, 1)
