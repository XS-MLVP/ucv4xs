"""Fixture-level smoke checks for the real native DUT registration.

These are infrastructure self-checks (``@pytest.mark.selftest``); they do not
count as DUT functional credit.  They verify that the root fixture yields the
actual generated Verilator DUT, that it can be advanced and reset, and that the
environment binds to the same instance.
"""

import pytest


@pytest.mark.selftest
def test_native_dut_is_real_generated_dut(iq_falu_fmul_fdiv__native_dut, request):
    native_dut = iq_falu_fmul_fdiv__native_dut
    assert native_dut.GetSimulator() == "verilator"
    assert native_dut.GetCovMetrics() != 0
    assert native_dut.GetXClock() is not None


@pytest.mark.selftest
def test_native_dut_carries_requested_seed(iq_falu_fmul_fdiv__native_dut, request):
    native_dut = iq_falu_fmul_fdiv__native_dut
    declared = [value for key, value in request.node.user_properties if key == "toffee_ut_seed"]
    assert declared, "fixture did not declare the native seed"
    requested = int(request.config.getoption("toffee_ut_seed"))
    assert declared[-1] == requested


@pytest.mark.selftest
async def test_env_binds_same_native_dut(iq_falu_fmul_fdiv__env):
    env = iq_falu_fmul_fdiv__env
    async with env:
        await env.reset(cycles=1)
        assert env.dut.GetSimulator() == "verilator"
        assert env.dut is env.ownership.dut
