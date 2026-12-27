"""Register the function-scoped GrantBuffer DUT and transaction environment."""

from __future__ import annotations

import os

import pytest


_CALL_PASSED = pytest.StashKey[bool]()


@pytest.fixture
def grant_buffer_independent_model():
    """Give each test a fresh input-side oracle and clear its state at teardown."""
    from suites.cache.l2.testbenches.grant_buffer.model import GrantBufferModel

    model = GrantBufferModel()
    try:
        yield model
    finally:
        model.reset()


@pytest.fixture
def grant_buffer_toffee_seed(pytestconfig):
    """Forward the ToffeeUT runner's requested seed; use 1 when run directly."""
    return int(pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1"))))


@pytest.fixture
def grant_buffer_native_dut(request, grant_buffer_toffee_seed, toffee_register_dut):
    """Give each test an independently reset, registered GrantBuffer."""
    from suites.cache.l2.dut.grant_buffer import DUTGrantBufferDut
    from suites.cache.l2.testbenches.grant_buffer.env import GrantBufferEnvironment, reset_dut
    argv = ["grant_buffer", f"+verilator+seed+{grant_buffer_toffee_seed}"]
    dut = DUTGrantBufferDut(argv)
    request.addfinalizer(dut.Finish)
    toffee_register_dut(dut)
    dut.InitClock("clock")
    reset_dut(dut)
    return dut


@pytest.fixture
async def grant_buffer_env(request, grant_buffer_native_dut):
    """Yield the transaction agent and check completion after a passing call."""
    from suites.cache.l2.testbenches.grant_buffer.env import GrantBufferEnvironment, reset_dut
    capture = request.node.get_closest_marker("selftest") is None
    async with GrantBufferEnvironment(grant_buffer_native_dut, capture=capture) as agent:
        try:
            yield agent
        finally:
            # A second completion assertion could mask a failure in the test.
            if request.node.stash.get(_CALL_PASSED, False):
                agent.require_finished()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.when == "call":
        item.stash[_CALL_PASSED] = report.passed
    return report
