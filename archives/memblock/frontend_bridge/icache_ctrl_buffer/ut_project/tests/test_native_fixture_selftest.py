"""Fixture wiring self-check; does not provide DUT functional coverage."""

import pytest

from dut.ICacheCtrlBuffer import DUTICacheCtrlBuffer


@pytest.mark.selftest
def test_native_dut_fixture_is_real(native_dut):
    assert isinstance(native_dut, DUTICacheCtrlBuffer)
    assert native_dut.GetXClock() is not None
    native_dut.Step(1)
