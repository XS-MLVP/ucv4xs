"""Root pytest fixtures for the VirtualStoreQueue Toffee UT project."""

import pytest

from dut.VirtualStoreQueue import DUTVirtualStoreQueue
from env import VirtualStoreQueueEnv


def _requested_seed(request) -> int:
    """Return the requested native seed, defaulting to 1 for direct toffee run."""
    for option in ("toffee_ut_seed", "--toffee-ut-seed", "seed", "--seed"):
        try:
            value = request.config.getoption(option)
        except (ValueError, AttributeError):
            continue
        if value is not None:
            return int(value)
    return 1


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, reset, register, and always finish one real native DUT per test."""
    seed = _requested_seed(request)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    # Picker passes RTL argv to Verilator::commandArgs; this is the native seed plusarg.
    dut = DUTVirtualStoreQueue(f"+verilator+seed+{seed}")
    try:
        dut.InitClock("clock")
        toffee_register_dut(dut)
        # The RTL reset is active-high asynchronous; start every test from reset.
        dut.reset.value = 1
        dut.Step(2)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Enter the single-Execution transaction environment over the real DUT."""
    environment = VirtualStoreQueueEnv(native_dut)
    async with environment:
        yield environment
