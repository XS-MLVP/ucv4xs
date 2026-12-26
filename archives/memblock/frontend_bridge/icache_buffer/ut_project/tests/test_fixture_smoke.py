"""Fixture self-check: the registered native DUT belongs to the current ICacheBuffer build."""

import pytest

from dut.ICacheBuffer import DUTICacheBuffer


@pytest.mark.selftest
def test_native_dut_is_real(native_dut, request):
    assert isinstance(native_dut, DUTICacheBuffer)
    assert type(native_dut).__module__ == "dut.ICacheBuffer"
    assert hasattr(native_dut, "auto_in_a_ready")
    assert hasattr(native_dut, "auto_in_a_valid")
    assert hasattr(native_dut, "auto_in_d_valid")
    assert hasattr(native_dut, "auto_out_a_ready")
    assert hasattr(native_dut, "auto_out_a_valid")
    assert hasattr(native_dut, "auto_out_d_ready")
    assert hasattr(native_dut, "auto_out_d_valid")
    props = dict(request.node.user_properties)
    assert props.get("toffee_ut_seed") == request.config.getoption("toffee_ut_seed")
