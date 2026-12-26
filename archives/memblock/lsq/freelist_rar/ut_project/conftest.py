"""Root pytest fixture registration for the real BitMapFreeList native DUT."""

import pytest

from dut.BitMapFreeList import DUTBitMapFreeList
from env import BitMapFreeListEnv


def _requested_seed(config) -> int:
    """Read the seed requested by RunToffee/toffee run (default 1)."""
    for option in ("--toffee-ut-seed", "--seed"):
        try:
            value = config.getoption(option)
        except (ValueError, AttributeError):
            continue
        if value is not None:
            return int(value)
    return 1


@pytest.fixture
def native_dut(request, toffee_register_dut, record_property):
    """Create, register and always finish one real BitMapFreeList DUT per case."""
    seed = _requested_seed(request.config)
    dut = DUTBitMapFreeList([f"+verilator+seed+{seed}"])
    toffee_register_dut(dut)
    record_property("toffee_ut_seed", seed)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def requested_seed(request) -> int:
    """Expose the same requested seed that seeds the native DUT plusarg."""

    return _requested_seed(request.config)


@pytest.fixture
async def env(native_dut):
    """Create the single-Execution transaction env; close it before DUT finish."""
    environment = BitMapFreeListEnv(native_dut)
    async with environment:
        yield environment
