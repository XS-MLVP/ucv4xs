"""Root pytest fixture registration for the real BitMapFreeList_1 native DUT."""

import pytest


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register, and finish a fresh native DUT for each test."""
    from dut.BitMapFreeList_1 import DUTBitMapFreeList_1

    seed = int(request.config.getoption("--toffee-ut-seed"))
    dut = DUTBitMapFreeList_1([f"+verilator+seed+{seed}"])
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Open the single-Execution BitMapFreeList_1 environment and close it cleanly."""
    from env import BitMapFreeListEnv

    environment = BitMapFreeListEnv(native_dut)
    async with environment:
        yield environment
