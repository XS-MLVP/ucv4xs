"""Root pytest fixture registration for the real LoadUnitS1 native DUT."""

from __future__ import annotations

import pytest

from dut.LoadUnitS1 import DUTLoadUnitS1
from env import LoadUnitS1Env


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register and finish one real native DUT per test case."""
    seed = int(request.config.getoption("--toffee-ut-seed"))
    request.node.user_properties.append(("toffee_ut_seed", seed))
    dut = None
    try:
        dut = DUTLoadUnitS1(["LoadUnitS1", f"+verilator+seed+{seed}"])
        toffee_register_dut(dut)
        yield dut
    finally:
        if dut is not None:
            dut.Finish()


@pytest.fixture
def dut(native_dut):
    """Expose the registered native DUT to environment fixtures and tests."""
    return native_dut


@pytest.fixture
async def env(request, dut):
    """Create the LoadUnitS1 transaction environment around the real DUT.

    Teardown order is components/Execution (owned by LoadUnitS1Env.close),
    then the XCommClockBackend, then the native DUT fixture's Finish().
    Selftest cases do not sample the DUT functional coverage groups so their
    infrastructure traffic never contributes functional coverage credit.
    """
    enable_coverage = request.node.get_closest_marker("selftest") is None
    environment = LoadUnitS1Env(dut, enable_coverage=enable_coverage)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
