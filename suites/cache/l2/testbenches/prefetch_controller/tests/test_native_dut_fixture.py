"""Check the native fixture handoff before the transaction environment is built."""

import pytest

from suites.cache.l2.testbenches.prefetch_controller.env.bundle import PrefetchBundle


@pytest.mark.selftest
def test_native_dut_fixture(prefetch_controller_native_dut):
    """Require released reset and a Verilator build with native coverage enabled."""
    assert prefetch_controller_native_dut.GetSimulator() == "verilator"
    assert PrefetchBundle(prefetch_controller_native_dut).read("reset") == (0,)
    assert prefetch_controller_native_dut.GetCovMetrics()
