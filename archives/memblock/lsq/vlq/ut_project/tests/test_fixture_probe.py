"""Fixture self-check for the per-test native DUT registration.

This node verifies only fixture construction, reset and declared seed wiring.
It is marked `selftest` and does not provide DUT functional coverage credit.
"""

import pytest


@pytest.mark.selftest
def test_native_dut_fixture(native_dut, request):
    assert type(native_dut).__name__ == "DUTVirtualLoadQueue"
    assert int(native_dut.reset.value) == 0
    assert int(native_dut.io_lqDeq_valid.value) == 0
    assert int(native_dut.io_lqRedirect_valid.value) == 0
    assert int(native_dut.io_lqRecoverStall.value) == 0
    assert int(native_dut.io_ldWbPtr_value.value) == 0
    requested = request.config.getoption("toffee_ut_seed")
    declared = dict(request.node.user_properties).get("toffee_ut_seed")
    assert declared == requested
