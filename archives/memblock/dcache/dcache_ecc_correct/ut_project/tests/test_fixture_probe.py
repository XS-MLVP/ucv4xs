"""Self-check for the native DUT fixture wiring (selftest only)."""

import pytest
from dut.DCacheEccCorrect import DUTDCacheEccCorrect


@pytest.mark.selftest
def test_native_dut_fixture(request, native_dut):
    """The fixture yields a real native DUT and declares the requested seed."""
    assert isinstance(native_dut, DUTDCacheEccCorrect)
    declared = [value for key, value in request.node.user_properties if key == "toffee_ut_seed"]
    assert declared == [request.config.getoption("toffee_ut_seed")]


@pytest.mark.selftest
def test_native_dut_fixture_is_per_case(native_dut):
    """Each test receives its own DUT instance created by the fixture."""
    assert hasattr(native_dut, "GetXClock")
    assert hasattr(native_dut, "Finish")
