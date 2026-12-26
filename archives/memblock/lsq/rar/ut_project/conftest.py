"""Root fixtures for the LoadQueueRAR Toffee UT project.

Each test receives its own real native DUT instance. The DUT is registered
with Toffee before any clock advance and is always finished on both normal and
error paths. The async `env` fixture enters one Toffee Execution that owns the
cycle driver and sampling monitor; its teardown completes before the native
DUT is finished.
"""

import os

import pytest

from dut.LoadQueueRAR import DUTLoadQueueRAR


def _requested_seed(request):
    """Resolve the seed requested by RunToffee for the native constructor."""
    for option in ("--seed", "--toffee-seed", "--toffee-ut-seed"):
        try:
            value = request.config.getoption(option)
        except (ValueError, AttributeError):
            value = None
        if value is not None:
            return int(value)
    for fixture_name in ("seed", "toffee_seed"):
        try:
            value = request.getfixturevalue(fixture_name)
        except Exception:
            value = None
        if value is not None:
            return int(value)
    for env_name in ("TOFFEE_SEED", "TOFFEE_UT_SEED"):
        value = os.environ.get(env_name)
        if value:
            return int(value)
    return 1


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register and finish one real native DUT per test."""
    seed = _requested_seed(request)
    if not any(key == "toffee_ut_seed" for key, _ in request.node.user_properties):
        request.node.user_properties.append(("toffee_ut_seed", seed))
    dut = DUTLoadQueueRAR([f"+verilator+seed+{seed}"])
    toffee_register_dut(dut)
    try:
        dut.InitClock("clock")
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def requested_seed(request):
    """Expose the seed requested by RunToffee to reproducible random tests."""
    return _requested_seed(request)


@pytest.fixture
def dut(native_dut):
    """Alias exposing the registered native DUT to tests and environments."""
    return native_dut


@pytest.fixture
async def env(native_dut):
    """Enter one Execution with the real DUT's unique driver and monitor."""
    from env import LoadQueueRAREnv

    async with LoadQueueRAREnv(native_dut) as environment:
        yield environment
