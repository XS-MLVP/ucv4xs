"""Root pytest fixture registration for the real DCache native DUT.

The DUT package under dut/DCache is built from the current DCache RTL by the
native build tool. Each test gets its own DUT instance; the instance is
registered through the managed coverage hook before any clock advance and is
always finished on normal and exceptional exit. Fixture teardown order is
components/Execution, then Backend, then DUT.
"""

import pytest

from toffee import Execution, XCommClockBackend
from dut.DCache import DUTDCache


def _requested_seed(config):
    """Return the native seed requested by the ToffeeUT runner (default 1)."""
    try:
        value = config.getoption("toffee_ut_seed")
    except (AttributeError, ValueError):
        value = None
    if value is None:
        value = getattr(config.option, "toffee_ut_seed", None)
    return 1 if value is None else int(value)


@pytest.fixture
def seed(request):
    """Requested seed for the native DUT constructor."""
    return _requested_seed(request.config)


@pytest.fixture
def native_dut(request, toffee_register_dut, seed):
    """Create, register and finish one real DCache native DUT per test."""
    request.node.user_properties.append(("toffee_ut_seed", seed))
    # The native constructor forwards argv to VerilatedContext::commandArgs.
    dut = DUTDCache([f"+verilator+seed+{seed}"])
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def backend(native_dut):
    """Clock backend over the DUT XClock; released before the DUT."""
    # Register the real clock pin with the XClock so RisingEdge(clock) and
    # ClockCycles sample/advance the actual DUT clock leaf.
    native_dut.InitClock("clock")
    backend = XCommClockBackend(native_dut.GetXClock())
    try:
        yield backend
    finally:
        backend.close()


@pytest.fixture
async def env(native_dut, backend):
    """Single-owner DCache transaction environment with one Execution."""
    from env import DCacheEnv

    environment = DCacheEnv(native_dut, backend)
    async with environment:
        yield environment


@pytest.fixture
def execution(env):
    """Execution owner; exited before the clock backend and DUT."""
    return env.execution
