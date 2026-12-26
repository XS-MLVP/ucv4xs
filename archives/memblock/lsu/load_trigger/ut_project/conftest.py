"""Root pytest fixtures for the MemTrigger Toffee UT project.

This file is the single fixture registration point for the project. Each test
creates its own native DUT instance from the real RTL package under
ut_project/dut/MemTrigger, registers it with Toffee before simulation advances,
and finishes it on both normal and exceptional teardown paths.  The env
fixture owns one Execution with the single input driver and single observation
monitor; teardown releases Execution/components first, then the backend, and
finally the native DUT.
"""

import pytest

from dut.MemTrigger import DUTMemTrigger
from env import MemTriggerEnv


def _requested_seed(request) -> int:
    """Return the seed supplied by RunToffee / toffee run (pytest option)."""
    return int(request.config.getoption("toffee_ut_seed"))


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register and tear down one fresh native MemTrigger DUT."""
    seed = _requested_seed(request)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    dut = DUTMemTrigger([f"+verilator+seed+{seed}"])
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def dut(native_dut):
    """Alias for tests and the transaction environment."""
    return native_dut


@pytest.fixture
async def env(native_dut):
    """Return the MemTrigger environment bound to an active Execution.

    Entering starts the single XCommClockBackend and Execution with the single
    input driver and monitor.  Teardown closes Execution/components and then
    the backend before the native DUT fixture finishes the DUT.
    """
    environment = MemTriggerEnv(native_dut)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
