"""Project-root fixture registration for the LoadQueueUncache native DUT.

This is the only fixture registration point for the project.  Each test gets a
fresh real native DUT instance, registered with ToffeeUT before any clock is
advanced, reset in the fixture, and finished on both normal and exception
paths.  Teardown order is Execution -> Backend -> native DUT.
"""

import pytest

from toffee import XCommClockBackend

from dut.LoadQueueUncache import DUTLoadQueueUncache
from env import LoadQueueUncacheEnv


def _requested_seed(request):
    seed = request.config.getoption("toffee_ut_seed")
    if not isinstance(seed, int) or seed < 1 or seed > 2**31 - 1:
        raise ValueError(f"toffee_ut_seed must be in [1, 2**31-1], got {seed!r}")
    return seed


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register and reset one real DUT per test; always Finish it."""
    seed = _requested_seed(request)
    # Declare the seed actually passed into the native Verilator argv.
    request.node.user_properties.append(("toffee_ut_seed", seed))
    argv = ["LoadQueueUncache", f"+verilator+seed+{seed}"]
    dut = DUTLoadQueueUncache(argv)
    try:
        # Register the native owner before any clock/state advance.
        toffee_register_dut(dut)
        dut.InitClock("clock")
        # Provisional active-high reset (design spec still lists reset edge open).
        dut.reset.value = 1
        dut.Step(4)
        dut.reset.value = 0
        dut.Step(2)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def backend(native_dut):
    """One XComm clock backend owning the DUT clock for this test."""
    backend = XCommClockBackend(native_dut.GetXClock())
    try:
        yield backend
    finally:
        backend.close()


@pytest.fixture
async def env(native_dut, backend):
    """One transaction environment owning the single Execution for this test."""
    environment = LoadQueueUncacheEnv(native_dut, backend)
    async with environment:
        yield environment


@pytest.fixture
async def execution(env):
    """Compatibility access to the single Execution owned by the env fixture."""
    return env.execution
