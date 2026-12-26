"""Root pytest fixtures for the AgeDetector_36 Toffee unit-test project."""

import pytest

from dut.AgeDetector_36 import DUTAgeDetector_36
from env import AgeDetectorEnv


def _requested_seed(config):
    """Return the native seed requested by the ToffeeUT runner (template default: 1)."""
    return int(config.getoption("--toffee-ut-seed"))


def _native_argv(seed):
    """Build the native Verilator constructor argv carrying the requested seed."""
    return [f"+verilator+seed+{seed}"]


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register and reset a fresh real DUT for each test, then finish it."""
    seed = _requested_seed(request.config)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    dut = DUTAgeDetector_36(_native_argv(seed))
    toffee_register_dut(dut)
    dut.InitClock("clock")
    try:
        dut.reset.value = 1
        dut.Step(2)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Enter the single transaction environment/Execution for one test."""
    environment = AgeDetectorEnv(native_dut)
    async with environment:
        yield environment
