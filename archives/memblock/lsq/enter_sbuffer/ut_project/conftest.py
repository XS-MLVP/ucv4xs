"""Root pytest fixtures for the EnterSbufferQueue native DUT.

This file is the only fixture registration point for the project. Each test
receives a fresh real native DUT built from the registered package; the DUT is
registered with Toffee before any clock advance and is always released with
Finish() on both normal and exceptional paths. The env fixture owns one
Execution/backend/driver/monitor/checker lifecycle over that DUT.
"""

import pytest

from dut.EnterSbufferQueue import DUTEnterSbufferQueue


@pytest.fixture
def native_dut(request, toffee_register_dut, record_property):
    """Create, register, reset and release one real EnterSbufferQueue DUT."""
    seed = int(request.config.getoption("--toffee-ut-seed"))
    record_property("toffee_ut_seed", seed)
    dut = DUTEnterSbufferQueue(f"+verilator+seed+{seed}")
    toffee_register_dut(dut)
    try:
        # reset is asynchronous and active high in the RTL; hold it across
        # clock steps so all state registers are cleared before the test.
        dut.reset.value = 1
        dut.Step(2)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Enter the single transaction environment for the native DUT."""
    from env import EnterSbufferEnv

    async with EnterSbufferEnv(native_dut) as environment:
        yield environment
