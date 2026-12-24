"""Infrastructure self-checks for the root native DUT fixture."""

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeVstd_1 = _ucv_load_dut_class('pipe_vstd_1')
from suites.backend.vec_region.testbenches.pipe_vstd_1.env import IssuePipeVstd_1Env


@pytest.mark.selftest
def test_native_fixture_is_real_dut(pipe_vstd_1__dut):
    """The fixture must hand out the compiled native DUT, not a Python stand-in."""
    dut = pipe_vstd_1__dut
    assert isinstance(dut, DUTIssuePipeVstd_1)
    assert dut.GetSimulator() == "verilator"
    assert dut.GetXClock() is not None


@pytest.mark.selftest
async def test_fixture_reset_and_step(pipe_vstd_1__env):
    """Reset and clock advance must run on the native instance without error."""
    env = pipe_vstd_1__env
    assert isinstance(env, IssuePipeVstd_1Env)
    await env.reset()
    await env.idle(1)


@pytest.mark.selftest
def test_fixture_declares_requested_seed(pipe_vstd_1__dut, request, pytestconfig):
    """The fixture must declare the same seed the runner requested."""
    dut = pipe_vstd_1__dut
    properties = dict(request.node.user_properties)
    assert properties.get("toffee_ut_seed") == pytestconfig.getoption("toffee_ut_seed")
