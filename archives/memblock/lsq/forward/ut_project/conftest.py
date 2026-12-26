"""Root pytest fixtures for the ForwardModule Toffee UT project.

This file is the single fixture registration point for the project. Each test
creates its own real native ForwardModule DUT instance, registers it before
any simulation advance, and finalizes it on both normal and exceptional exit
paths.
"""

import os
import sys
from pathlib import Path

import pytest
import pytest_asyncio

_PROJECT_ROOT = Path(__file__).resolve().parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from dut.ForwardModule import DUTForwardModule


def _requested_seed(request):
    """Return the seed requested by RunToffee or a direct toffee run."""
    for option_name in (
        "toffee_ut_seed",
        "--toffee-ut-seed",
        "seed",
        "--seed",
        "toffee_seed",
        "--toffee-seed",
    ):
        try:
            value = request.config.getoption(option_name)
        except (AttributeError, ValueError):
            continue
        if value is not None:
            return int(value)

    for attr_name, value in vars(request.config.option).items():
        if "seed" in attr_name.lower() and value is not None:
            return int(value)

    for env_name in (
        "TOFFEE_SEED",
        "TOFFEE_UT_SEED",
        "TOFFEE_UT_RUN_SEED",
        "UCAGENT_SEED",
        "UCAGENT_UT_SEED",
        "UT_SEED",
        "UT_RUN_SEED",
    ):
        value = os.environ.get(env_name)
        if value is not None and value.strip():
            return int(value)

    for env_name, value in os.environ.items():
        upper_name = env_name.upper()
        if "SEED" in upper_name and ("TOFFEE" in upper_name or upper_name.startswith("UT_")):
            if value.strip():
                return int(value)

    return 1


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register and finish one real native ForwardModule DUT."""
    seed = _requested_seed(request)
    request.config._forwardmodule_requested_seed = seed
    # Declare the native seed for this case so the per-case evidence can be
    # reconciled with the run request (cases.json declared_native_seed).
    request.node.user_properties.append(("toffee_ut_seed", seed))
    # Picker's DutUnifiedBase exposes a std::vector<std::string> constructor
    # (SWIG maps a Python list of strings); pass the Verilator seed plusarg
    # through the native constructor rather than only recording the request.
    dut = DUTForwardModule(["forwardmodule", f"+verilator+seed+{seed}"])
    try:
        toffee_register_dut(dut)
        dut._forwardmodule_requested_seed = seed
        yield dut
    finally:
        dut.Finish()


@pytest_asyncio.fixture
async def env(native_dut):
    """Register the single Execution-owned ForwardModule transaction env.

    Depends on native_dut so teardown order is components/Execution ->
    Backend -> DUT on both normal and exceptional paths.
    """
    from env import ForwardModuleEnvironment

    environment = ForwardModuleEnvironment(native_dut)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
