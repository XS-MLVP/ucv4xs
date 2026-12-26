"""Native DUT fixture reset/lifecycle self-check (no scenario credit)."""

import pytest


@pytest.mark.selftest
def test_native_dut_fixture_reset_state(native_dut):
    """The fixture must hand the test a freshly reset native instance."""
    assert native_dut.reset.value == 0
    assert native_dut.io_query_0_req_valid.value == 0
    assert native_dut.io_redirect_valid.value == 0
    assert native_dut.SIMULATOR == "verilator"
