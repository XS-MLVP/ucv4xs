"""Root pytest fixtures for the LoadUnitS4 native DUT and environment.

LoadUnitS4 is a purely combinational S4 pass-through stage with no clock or
reset pins.  Each test gets its own real native instance, registered before
any simulation activity and always finished on the normal and exceptional
paths.  The `env` fixture owns one Toffee Execution (components first,
backend, then native DUT teardown) and exposes only the transaction API.
"""

import os

import pytest

from dut.LoadUnitS4 import DUTLoadUnitS4
from env import LoadUnitS4Env


def _requested_seed(config):
    """Return the seed requested by the current runner invocation."""
    for option in ("toffee_ut_seed", "toffee_seed", "seed"):
        try:
            value = config.getoption(option)
        except (AttributeError, ValueError):
            continue
        if value is not None:
            return int(value)
    for variable in ("TOFFEE_SEED", "UCAGENT_SEED"):
        value = os.environ.get(variable)
        if value not in (None, ""):
            return int(value)
    return 1


@pytest.fixture
def requested_seed(request):
    """Return the runner-requested seed shared by native DUT and random tests."""
    return _requested_seed(request.config)


@pytest.fixture
def native_dut(request, toffee_register_dut, requested_seed):
    """Create, register and tear down the real LoadUnitS4 native DUT."""
    seed = requested_seed
    dut = DUTLoadUnitS4(f"+verilator+seed+{seed}")
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Enter the LoadUnitS4 transaction environment; close before DUT teardown."""
    async with LoadUnitS4Env(native_dut) as environment:
        yield environment
