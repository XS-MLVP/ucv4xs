"""Root pytest fixtures for the DummyDPICWrapper_LrScEvent UT project."""

import pytest

from dut.DummyDPICWrapper_LrScEvent import DUTDummyDPICWrapper_LrScEvent
from env import LrScEventEnv


def _requested_seed(request):
    """Return the seed requested by RunToffee/toffee run, defaulting to 1."""

    try:
        seed = request.config.getoption("toffee_ut_seed")
    except (AttributeError, ValueError):
        seed = None
    return 1 if seed is None else int(seed)


@pytest.fixture
def native_dut(toffee_register_dut, request):
    """Create the real native DUT, register it before simulation, and finish it."""

    seed = _requested_seed(request)
    dut = DUTDummyDPICWrapper_LrScEvent([f"+verilator+seed+{seed}"])
    request.node.user_properties.append(("toffee_ut_seed", seed))
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Create the transaction env; close Execution/Backend before DUT Finish."""

    sim_env = LrScEventEnv(native_dut)
    await sim_env.start()
    try:
        yield sim_env
    finally:
        await sim_env.aclose()
