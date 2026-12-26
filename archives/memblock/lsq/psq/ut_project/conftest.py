"""Root pytest fixture registration for the PhysicalStoreQueue Toffee UT project."""

from __future__ import annotations

import os

import pytest

from dut.PhysicalStoreQueue import DUTPhysicalStoreQueue
from dut.PhysicalStoreQueue import xspcomm as _xspcomm
from env import PhysicalStoreQueueEnv


def _requested_seed(request) -> int:
    """Return the seed requested for this RunToffee execution."""
    option = getattr(request.config, "option", None)
    if option is not None:
        for name in ("toffee_ut_seed", "toffee_seed", "ut_seed", "seed", "randomly_seed"):
            value = getattr(option, name, None)
            if value is not None:
                return int(value)
    for name in ("TOFFEE_UT_SEED", "TOFFEE_SEED", "UT_SEED", "PYTEST_SEED"):
        value = os.environ.get(name)
        if value not in (None, ""):
            return int(value)
    return 1


def _seed_native_rng(seed: int) -> None:
    """Seed the native xspcomm RNG used by the real DUT before construction."""
    xseed = getattr(_xspcomm, "XSeed", None)
    if callable(xseed):
        xseed(int(seed))


@pytest.fixture
def requested_seed(request) -> int:
    """Seed requested by this RunToffee execution (for seeded random tests)."""
    return _requested_seed(request)


@pytest.fixture
def native_dut(request, requested_seed, toffee_register_dut):
    """Create a fresh real native PhysicalStoreQueue DUT for each test case."""
    seed = int(requested_seed)
    _seed_native_rng(seed)
    request.node.user_properties.append(("toffee_ut_seed", int(seed)))
    dut = DUTPhysicalStoreQueue()
    toffee_register_dut(dut)
    dut.InitClock("clock")
    try:
        yield dut
    finally:
        dut.Finish()



@pytest.fixture
async def env(native_dut):
    """Create an initialized real-DUT environment with one Execution for a test."""
    environment = PhysicalStoreQueueEnv(native_dut)
    try:
        async with environment:
            yield environment
    finally:
        environment.finish()
