"""Self-check for the native slice2 XClock execution path."""

import pytest
from toffee import ClockCycles, Execution
from suites.cache.l2.testbenches.shared.env import IndexedClockBackend as XCommClockBackend


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_native_xclock_advances(slice2_native_dut):
    """The generated clock pin advances through the shared Execution."""
    slice2_native_dut.InitClock("clock")
    backend = XCommClockBackend(slice2_native_dut.GetXClock())
    try:
        async with Execution(backend):
            event = await ClockCycles(slice2_native_dut.clock, 2)
            assert event.tick >= 2
    finally:
        backend.close()
