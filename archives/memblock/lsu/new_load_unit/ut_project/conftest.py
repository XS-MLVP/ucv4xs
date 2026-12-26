"""Root pytest fixtures for the real NewLoadUnit native DUT.

This is the single fixture registration point for the project.  Every test case
constructs its own native DUT, registers it before simulation advances, and
always releases it through Finish() on both normal and exceptional paths.
The env fixture owns one Execution/backend and releases components, backend,
then the native DUT through fixture dependency order.
"""

import os

import pytest
import pytest_asyncio

from dut.NewLoadUnit import DUTNewLoadUnit
from dut.NewLoadUnit.xspcomm import XSeed
from env import NewLoadUnitEnv


DEFAULT_SEED = 1


def _requested_seed(request):
    """Resolve the seed requested by RunToffee / pytest for this case."""
    for attr in ("seed", "ut_seed", "toffee_seed", "toffee_ut_seed"):
        value = getattr(request.config, attr, None)
        if value is not None:
            return int(value)
    for option in ("toffee_ut_seed", "--toffee-ut-seed", "--seed", "--ut-seed", "--toffee-seed"):
        try:
            value = request.config.getoption(option)
        except (ValueError, AttributeError):
            value = None
        if value is not None:
            return int(value)
    for name in ("TOFFEE_SEED", "TOFFEE_UT_SEED", "UT_SEED"):
        value = os.environ.get(name)
        if value not in (None, ""):
            return int(value)
    return DEFAULT_SEED


@pytest.fixture
def seed(request):
    """Requested native seed for this test case (template default is 1)."""
    return _requested_seed(request)


@pytest.fixture
def native_dut(toffee_register_dut, seed, request):
    """Create the real native DUT for one test case and release it safely."""
    # The generated wrapper accepts native argv strings; route the requested
    # seed into the Verilator runtime and the xspcomm RNG explicitly.
    requested = int(seed)
    XSeed(requested)
    dut = DUTNewLoadUnit(["NewLoadUnit", f"+verilator+seed+{requested}"])
    request.node.user_properties.append(("toffee_ut_seed", requested))
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest_asyncio.fixture
async def env(native_dut):
    """Open the transaction environment for one test case and close cleanly."""
    environment = NewLoadUnitEnv(native_dut)
    await environment.open()
    try:
        yield environment
    finally:
        await environment.close()
