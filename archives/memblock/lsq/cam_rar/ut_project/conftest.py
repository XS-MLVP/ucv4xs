"""Root pytest fixtures for the LqPAddrModule Toffee UT project.

This module is the single fixture registration point for the project. Each
test gets a freshly constructed native DUT instance, registered with the
Toffee runtime before simulation advances and always finished on teardown.
The env fixture owns the single Toffee Execution/Backend lifecycle so tests
only call public transaction methods.
"""

from __future__ import annotations

import pytest

from dut.LqPAddrModule import DUTLqPAddrModule, xsp


def _requested_seed(request) -> int:
    """Return the seed supplied by RunToffee via --toffee-ut-seed."""
    value = request.config.getoption("--toffee-ut-seed")
    return int(value) if value is not None else 1


@pytest.fixture()
def native_dut(request, toffee_register_dut):
    """Create, seed, register and tear down one real LqPAddrModule instance.

    LqPAddrModule has no reset input port; a fresh instance per test is the
    only reset boundary, so the fixture never reuses previous test state.
    """
    seed = _requested_seed(request)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    xsp.XSeed(seed)
    dut = DUTLqPAddrModule([f"+verilator+seed+{seed}"])
    try:
        # Register the native instance before the test advances simulation.
        toffee_register_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture()
def dut(native_dut):
    """Alias fixture exposing the registered native DUT as `dut`."""
    return native_dut


@pytest.fixture()
async def env(native_dut):
    """Provide the async LqPAddrModule transaction environment.

    Entering the environment creates the Toffee Execution/Backend over the
    native clock and binds all exported ports; teardown closes components and
    backend before the native DUT fixture finishes it.
    """
    from env import LqPAddrEnv

    environment = LqPAddrEnv(native_dut)
    async with environment:
        yield environment
