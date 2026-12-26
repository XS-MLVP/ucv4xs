"""Root pytest fixtures for the VirtualLoadQueue Toffee unit-test project.

`conftest.py` is the single fixture registration entry for this project.
Every test gets its own real native DUT instance, registered with the
ToffeeUT runtime before the simulation is advanced, and finished on both
normal and exception paths.  The `env` fixture wraps that DUT in one
Execution (backend, unique drivers, snapshot monitor) and releases the
Execution/backend before the native DUT fixture finishes.
"""

import os
import sys

import pytest

_PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from dut.VirtualLoadQueue import DUTVirtualLoadQueue
from env import VirtualLoadQueueEnv


_SEED_OPTIONS = (
    "--toffee-ut-seed",
    "toffee_ut_seed",
    "--toffee-seed",
    "toffee_seed",
    "--ut-seed",
    "ut_seed",
    "--seed",
    "seed",
)
_SEED_ENV_VARS = (
    "TOFFEE_SEED",
    "TOFFEE_UT_SEED",
    "TOFFEE_NATIVE_SEED",
    "UCAGENT_SEED",
    "UCAGENT_UT_SEED",
    "UT_SEED",
    "UT_RUN_SEED",
    "UT_NATIVE_SEED",
    "SEED",
)


def _requested_seed(config):
    """Resolve the seed requested through the Toffee/pytest runner."""
    args = list(getattr(getattr(config, "invocation_params", None), "args", ()) or ())
    for index, token in enumerate(args):
        for option in _SEED_OPTIONS:
            if token == option and index + 1 < len(args):
                return int(args[index + 1])
            if token.startswith(option + "="):
                return int(token.split("=", 1)[1])
    for name in _SEED_ENV_VARS:
        value = os.environ.get(name)
        if value not in (None, ""):
            return int(value)
    for option in _SEED_OPTIONS:
        try:
            value = config.getoption(option)
        except (ValueError, KeyError, AttributeError):
            continue
        if value is not None:
            return int(value)
    return 1


@pytest.fixture()
def native_dut(request, toffee_register_dut):
    """Create, register, reset and always finish a per-test native DUT."""
    seed = _requested_seed(request.config)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    # Pass the requested seed as the native Verilator command-line plusarg.
    dut = DUTVirtualLoadQueue([f"+verilator+seed+{seed}"])
    toffee_register_dut(dut)
    try:
        dut.InitClock("clock")
        dut.reset.value = 1
        dut.Step(6)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture()
def dut(native_dut):
    """Alias fixture exposing the registered per-test native DUT."""
    return native_dut


@pytest.fixture()
async def env(native_dut):
    """Per-test transaction environment: one Execution, unique drivers, monitor."""
    environment = VirtualLoadQueueEnv(native_dut)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
