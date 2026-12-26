"""Root pytest fixture registration for the real ICacheBuffer native DUT."""

import pytest
import xspcomm

from dut.ICacheBuffer import DUTICacheBuffer
from env import ICacheBufferEnv


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create one real ICacheBuffer native DUT per test and finish it on all paths."""
    seed = int(request.config.getoption("toffee_ut_seed"))
    xspcomm.XSeed(seed)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    dut = DUTICacheBuffer()
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut, request):
    """Enter the Toffee ICacheBuffer environment and release it before the DUT.

    Functional tests use capture=True so the official coverage groups register
    with the managed run.  Self-tests use auxiliary groups with capture=False so
    local sampling/assertions do not count as DUT functional coverage.
    """
    capture = request.node.get_closest_marker("selftest") is None
    environment = ICacheBufferEnv(native_dut, capture=capture)
    async with environment:
        yield environment
