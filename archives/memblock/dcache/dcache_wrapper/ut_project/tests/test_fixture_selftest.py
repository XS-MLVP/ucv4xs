"""Self-checks for the root native DUT fixture lifecycle."""

import pytest

from dut.DCacheWrapper import DUTDCacheWrapper


pytestmark = pytest.mark.selftest

_CONSTRUCTED_DUTS = []


def _assert_fresh_native_dut(dut):
    assert isinstance(dut, DUTDCacheWrapper)
    assert dut.GetSimulator() == "verilator"
    assert hasattr(dut, "clock")
    assert hasattr(dut, "reset")
    assert all(existing is not dut for existing in _CONSTRUCTED_DUTS)
    _CONSTRUCTED_DUTS.append(dut)


def test_native_dut_is_real_native_instance(native_dut):
    _assert_fresh_native_dut(native_dut)


def test_native_dut_is_fresh_for_each_case(native_dut):
    _assert_fresh_native_dut(native_dut)
