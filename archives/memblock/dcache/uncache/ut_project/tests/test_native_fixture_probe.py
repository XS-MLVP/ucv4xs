"""Self-check for the root native DUT fixture lifecycle and seed wiring."""

import pytest

from dut.Uncache import DUTUncache


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_dut_fixture_registers_and_uses_requested_seed(native_dut, request):
    """The fixture yields a real native DUT for the requested seed."""
    assert isinstance(native_dut, DUTUncache)
    assert native_dut.SIMULATOR == "verilator"
    requested = int(request.config.getoption("toffee_ut_seed"))
    declared = dict(request.node.user_properties).get("toffee_ut_seed")
    assert declared == requested
    native_dut.Step(1)
