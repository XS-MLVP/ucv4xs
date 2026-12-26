"""Root pytest fixture registration for the ICacheCtrlBuffer native DUT."""

import pytest

from dut.ICacheCtrlBuffer import DUTICacheCtrlBuffer
from env import ICacheCtrlBufferEnv


def _requested_seed(config):
    """Read the seed requested through the ToffeeUT pytest option."""
    try:
        value = config.getoption("--toffee-ut-seed")
    except (AttributeError, KeyError, ValueError):
        try:
            value = config.getoption("toffee_ut_seed")
        except (AttributeError, KeyError, ValueError):
            value = 1
    return 1 if value is None else int(value)


@pytest.fixture()
def native_dut(request, toffee_register_dut):
    """Create, register and clean up one real native ICacheCtrlBuffer DUT."""
    seed = _requested_seed(request.config)
    dut = DUTICacheCtrlBuffer([f"+verilator+seed+{seed}"])
    dut.InitClock("clock")
    toffee_register_dut(dut)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture()
async def env(native_dut):
    """Run the clocked environment over the real native DUT.

    Teardown order is enforced by this dependency chain: env exits the
    Execution/components and closes the Backend before native_dut finalizes.
    """

    env = ICacheCtrlBufferEnv(native_dut)
    async with env:
        await env.reset()
        yield env
