"""Fixture self-test for the BankedDataArray native DUT lifecycle.

This node verifies only that the root fixture constructs the real native DUT
with the requested seed, applies reset, advances one clock and tears down
cleanly. It is marked selftest and does not claim functional DUT coverage.
"""

import pytest

from dut.BankedDataArray import DUTBankedDataArray


@pytest.mark.selftest
def test_native_dut_fixture_lifecycle(request, native_dut, seed):
    assert isinstance(native_dut, DUTBankedDataArray)
    assert native_dut.GetSimulator() == "verilator"
    assert seed == request.config.getoption("toffee_ut_seed")
    assert ("toffee_ut_seed", seed) in request.node.user_properties
    native_dut.Step(1)
