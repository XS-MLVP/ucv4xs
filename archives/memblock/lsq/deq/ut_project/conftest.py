"""Root pytest fixture registration for the DeqModule Toffee UT project.

This is the single fixture registration point for the project. Each test gets
its own freshly constructed real native DeqModule DUT. The requested seed is
passed as a Verilator plusarg to the native constructor, the real clock pin is
registered with the xspcomm XClock, and the DUT is registered with ToffeeUT
before any simulation advances.

Release order: env fixture (Execution, driver, monitor, coverage) -> backend
fixture (XCommClockBackend) -> native_dut fixture (DUT Finish).
"""

import pytest
from toffee import Execution, XCommClockBackend

from dut.DeqModule import DUTDeqModule


def requested_seed(config):
    """Return the requested native seed, defaulting to 1 for direct toffee run."""
    for option in ("--toffee-ut-seed", "--seed", "--toffee-seed"):
        try:
            value = config.getoption(option)
        except (ValueError, AttributeError):
            continue
        if value is not None:
            return int(value)
    return 1


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, seed, register and release one real native DeqModule DUT."""
    seed = requested_seed(request.config)
    # Pass the requested seed into the native Verilator constructor argv.
    dut = DUTDeqModule([f"+verilator+seed+{seed}"])
    # Register the real clock pin with the xspcomm XClock so Toffee Execution
    # can own timing and await RisingEdge/ClockCycles on this actual pin.
    dut.InitClock("clock")
    # Record the seed actually used for native construction in case evidence.
    request.node.user_properties.append(("toffee_ut_seed", seed))
    # Register before any simulation or waveform capture advances the DUT.
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def backend(native_dut):
    """Single XCommClockBackend over the real DUT XClock, closed after env."""
    backend = XCommClockBackend(native_dut.GetXClock())
    try:
        yield backend
    finally:
        backend.close()


@pytest.fixture
async def env(native_dut, backend):
    """Transaction environment bound to the real DUT and single Execution."""
    from env import DeqModuleEnv

    environment = DeqModuleEnv(native_dut, backend=backend)
    execution = environment.make_execution()
    async with execution:
        await environment.start_in(execution)
        try:
            yield environment
        finally:
            await environment.aclose(close_execution=False)
