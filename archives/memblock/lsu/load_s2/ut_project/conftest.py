"""Root pytest fixture registration for the LoadUnitS2 native DUT.

This is the single fixture entry point for the project.  Every test receives a
fresh instance of the compiled native LoadUnitS2 DUT, registered before any
clock edge is advanced, and releases it through Finish() on both normal and
exceptional teardown paths.
"""

from __future__ import annotations

import os

import pytest

from dut.LoadUnitS2 import DUTLoadUnitS2
from env import LoadUnitS2Env


def _requested_seed(request: pytest.FixtureRequest) -> int:
    """Read the seed requested by RunToffee / --toffee-ut-seed."""
    config = request.config
    for option_name in ("toffee_ut_seed", "toffee_seed", "seed"):
        try:
            value = config.getoption(option_name)
        except (ValueError, AttributeError):
            value = getattr(config, option_name, None)
        if value is not None:
            return int(value)
    return int(os.environ.get("TOFFEE_SEED", "1"))


@pytest.fixture()
def run_seed(request: pytest.FixtureRequest) -> int:
    """Return the seed requested for this run (same value wired into the DUT)."""
    return _requested_seed(request)


@pytest.fixture()
def native_dut(request: pytest.FixtureRequest, toffee_register_dut):
    """Create, reset, register and finish one real native DUT per test."""
    seed = _requested_seed(request)
    # DUTLoadUnitS2 forwards positional args to the picker native constructor
    # (DutUnifiedBase), which passes them to VerilatedContext::commandArgs.
    dut = DUTLoadUnitS2([f"+verilator+seed+{seed}"])
    try:
        dut.InitClock("clock")
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        dut.reset.value = 1
        dut.Step(1)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Expose one Execution-owned LoadUnitS2 environment over the native instance."""
    environment = LoadUnitS2Env(native_dut)
    async with environment:
        yield environment
