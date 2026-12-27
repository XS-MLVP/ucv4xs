"""Fixture smoke checks for the real reri_error_adapter native DUT."""

import os

import pytest


@pytest.mark.selftest
def test_native_fixture_uses_real_dut(reri_error_adapter_native_dut, pytestconfig):
    expected_seed = int(pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1"))))
    assert reri_error_adapter_native_dut.__class__.__name__ == "DUTTLRERIErrorAdapterDut"
    assert reri_error_adapter_native_dut.GetSimulator() == "verilator"
    assert int(reri_error_adapter_native_dut.reset.value) == 0
    assert reri_error_adapter_native_dut._toffee_requested_seed == expected_seed
    assert reri_error_adapter_native_dut.GetCovMetrics() != 0
    for signal_name in (
        "clock",
        "auto_in_a_ready",
        "auto_in_a_valid",
        "auto_in_d_ready",
        "auto_in_d_valid",
        "io_nmi",
        "io_extern_interrupt",
    ):
        assert hasattr(reri_error_adapter_native_dut, signal_name), signal_name
