"""Root pytest fixture registration for the real native DCacheEccDetect_160 DUT."""

import pytest

from dut.DCacheEccDetect_160 import DUTDCacheEccDetect_160
from env import DCacheEccDetect160Env


@pytest.fixture()
def native_seed(request):
    """Requested seed supplied by the managed RunToffee invocation."""
    return int(request.config.getoption("toffee_ut_seed"))


@pytest.fixture()
def native_dut(toffee_register_dut, native_seed, record_property):
    """Create, register, and always finish a fresh real DUT per test case."""
    # Declare the requested seed consumed by this case for RunToffee evidence.
    record_property("toffee_ut_seed", native_seed)
    # The combinational RTL has no internal RNG; seed the xspcomm runtime and
    # pass the seed to the wrapper constructor for reproducible native runs.
    from dut.DCacheEccDetect_160 import xspcomm as xsp

    xsp.XSeed(native_seed)
    dut = DUTDCacheEccDetect_160(seed=native_seed)
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture()
async def env(native_dut):
    """Own the real DUT environment and its single Execution for one test case."""
    environment = DCacheEccDetect160Env(native_dut)
    async with environment:
        yield environment
