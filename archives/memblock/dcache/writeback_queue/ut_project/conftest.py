"""Root pytest fixtures for the WritebackQueue Toffee UT project."""

import os

import pytest

from dut.WritebackQueue import DUTWritebackQueue, xsp
from env import WritebackQueueEnv


def _requested_seed(request):
    """Return the seed requested by RunToffee/pytest for this test run."""
    try:
        value = request.config.getoption("toffee_ut_seed")
    except (AttributeError, ValueError):
        value = None
    if value is None:
        value = os.environ.get("TOFFEE_SEED", "1")
    return int(value)


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register, seed, and deterministically release this native DUT."""
    seed = _requested_seed(request)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    xsp.XSeed(seed)
    dut = DUTWritebackQueue()
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Root environment fixture; one Execution owns drivers and monitor."""
    environment = WritebackQueueEnv(native_dut)
    async with environment:
        yield environment
