"""Check the pytest harness using the registered native DUT."""

import os

import pytest


@pytest.mark.selftest
def test_native_dut_fixture(p_best_offset_prefetch_native_dut, pytestconfig):
    """Check the native instance after reset and its declared constructor seed."""
    requested_seed = pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    assert p_best_offset_prefetch_native_dut.native_seed == (1 if requested_seed is None else int(requested_seed))
    assert p_best_offset_prefetch_native_dut.GetSimulator() == "verilator"
    assert p_best_offset_prefetch_native_dut.GetXClock() is not None
    assert p_best_offset_prefetch_native_dut.reset.value == 0
