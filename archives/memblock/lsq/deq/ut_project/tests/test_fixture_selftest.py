"""Fixture registration selftest for the real native DeqModule DUT."""

import pytest

from dut.DeqModule import DUTDeqModule


@pytest.mark.selftest
def test_native_dut_fixture_registers_real_dut(native_dut, request):
    """The shared fixture must yield a fresh real native DUT and declare its seed."""
    assert isinstance(native_dut, DUTDeqModule)
    assert native_dut.GetXClock() is not None
    declared = [value for key, value in request.node.user_properties if key == "toffee_ut_seed"]
    expected = int(request.config.getoption("--toffee-ut-seed"))
    assert declared == [expected]
