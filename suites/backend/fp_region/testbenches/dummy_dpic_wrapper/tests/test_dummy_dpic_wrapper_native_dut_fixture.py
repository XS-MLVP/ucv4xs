"""Smoke-test the root native DUT fixture against the built package."""

import pytest


@pytest.mark.selftest
def test_native_dut_creation_and_finish(dummy_dpic_wrapper__native_dut):
    """The real package must construct, step one cycle and be finished."""
    native_dut = dummy_dpic_wrapper__native_dut
    assert type(native_dut).__name__ == "DUTDummyDPICWrapper_PhyFpRegState"
    assert hasattr(native_dut, "GetXClock")
    assert hasattr(native_dut, "Finish")
    native_dut.Step(1)
