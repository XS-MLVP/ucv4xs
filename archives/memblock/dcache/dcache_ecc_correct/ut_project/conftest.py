"""Root pytest fixture registration for the DCacheEccCorrect native DUT."""

import pytest

import dut.DCacheEccCorrect as _native_module
from dut.DCacheEccCorrect import DUTDCacheEccCorrect
from env import DCacheEccEnv


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register, reset and release one real native DUT per test case."""
    seed = int(getattr(request.config.option, "toffee_ut_seed", 1))
    request.node.user_properties.append(("toffee_ut_seed", seed))

    # Seed both the native xspcomm RNG and the Verilator runtime argv before
    # constructing the native DUT, so the requested seed reaches the native
    # constructor rather than only being recorded in evidence.
    _native_module.xsp.XSeed(seed)
    dut = DUTDCacheEccCorrect(f"+verilator+seed+{seed}")
    try:
        toffee_register_dut(dut)
        dut.InitClock("clock")
        # The design has an asynchronous active-high reset; hold it across a
        # rising edge, then release it before any test drives the DUT.
        dut.reset.value = 1
        dut.Step(1)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Environment fixture owning Driver, SamplingMonitors and Execution."""
    instance = DCacheEccEnv(native_dut)
    await instance.start()
    try:
        yield instance
    finally:
        await instance.close()
