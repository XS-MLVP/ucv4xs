"""Root pytest fixtures for the LoadUnitDataPath Toffee UT project."""

import pytest

from dut.LoadUnitDataPath import DUTLoadUnitDataPath
from env import LoadUnitDataPathEnv


def _requested_seed(request):
    """Return the seed supplied by the managed Toffee runner."""
    option = request.config.getoption("--toffee-ut-seed")
    return int(option if option is not None else 1)


@pytest.fixture
def requested_seed(request):
    """Return the seed supplied by the managed Toffee runner."""
    return _requested_seed(request)


@pytest.fixture
def native_dut(request, toffee_register_dut, record_property):
    """Create, register and finish one real native DUT per test."""
    seed = _requested_seed(request)
    # Declare the seed actually passed to the native Verilator constructor so
    # the run receipt can reconcile random tests with the requested seed.
    record_property("toffee_ut_seed", seed)
    dut = DUTLoadUnitDataPath(["LoadUnitDataPath", f"+verilator+seed+{seed}"])
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Create the transaction environment on the real DUT and clean it up first."""
    environment = LoadUnitDataPathEnv(native_dut)
    async with environment:
        yield environment
