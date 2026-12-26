"""Root pytest fixtures for the FrontendBridge native DUT."""

import os

import pytest

from dut.FrontendBridge import DUTFrontendBridge
from env import FrontendBridgeEnv


def _requested_seed(request):
    """Read the seed requested by RunToffee for this test case."""
    for option in ("--seed", "--toffee-seed", "--ut-seed", "--toffee-ut-seed"):
        try:
            value = request.config.getoption(option, default=None)
        except (ValueError, AttributeError):
            value = None
        if value is not None:
            return int(value)
    for env_name in ("TOFFEE_SEED", "TOFFEE_UT_SEED", "UT_SEED"):
        value = os.environ.get(env_name)
        if value not in (None, ""):
            return int(value)
    return 1


@pytest.fixture
def seed(request):
    """Requested RunToffee seed declared for native fixture wiring and tests."""
    return _requested_seed(request)


@pytest.fixture
def native_dut(seed, toffee_register_dut, record_property):
    """Create, register and reset one real native DUT per test case."""
    # Declare the requested seed used for the native constructor in the case
    # receipt so random nodes can be reconciled with the requested run seed.
    record_property("toffee_ut_seed", seed)
    # The native constructor accepts an argv vector; carry the requested seed
    # as a Verilator plusarg without changing the fixed DUT interface.
    dut = DUTFrontendBridge([f"+verilator+seed+{seed}"])
    toffee_register_dut(dut)
    try:
        # High-active asynchronous reset establishes a known empty state.
        dut.reset.value = 1
        dut.RefreshComb()
        dut.reset.value = 0
        dut.RefreshComb()
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Create the transaction environment bound to the real native DUT."""
    environment = FrontendBridgeEnv(native_dut)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
