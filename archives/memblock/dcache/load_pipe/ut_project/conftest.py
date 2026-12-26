"""Root pytest fixtures for the LoadPipe Toffee UT project.

This is the single fixture registration point for the project. Each test gets
its own native DUT instance; the instance is registered with ToffeeUT before
any clock advance and is always finished on normal or exceptional teardown.
"""

import os

import pytest

from dut.LoadPipe import DUTLoadPipe
from env import LoadPipeEnv


def _requested_seed(request):
    """Return the seed requested for this pytest run (default 1)."""
    for key in ("TOFFEE_UT_SEED", "TOFFEE_SEED", "UT_SEED", "PYTEST_SEED"):
        raw = os.environ.get(key)
        if raw not in (None, ""):
            return int(raw)
    for name in (
        "toffee_ut_seed",
        "--toffee-ut-seed",
        "seed",
        "--seed",
        "--ut-seed",
    ):
        try:
            value = request.config.getoption(name, default=None)
        except (ValueError, TypeError):
            value = None
        if value is not None:
            try:
                return int(value)
            except (ValueError, TypeError):
                continue
    for key, raw in os.environ.items():
        if "SEED" in key.upper() and raw.strip():
            try:
                return int(raw)
            except ValueError:
                continue
    return 1


def _reset(dut):
    """Apply a synchronous reset pulse through the native clock."""
    dut.reset.value = 1
    dut.Step(2)
    dut.reset.value = 0
    dut.Step(1)


@pytest.fixture
def seed(request):
    """Expose the requested run seed for reproducible stimulus generation."""
    return _requested_seed(request)


@pytest.fixture
def native_dut(request, toffee_register_dut, seed):
    """Create, register, reset and finally finish a real LoadPipe DUT."""
    # Declare the requested seed for this native fixture so the signed receipt
    # can match the requested seed. Generated DutUnifiedBase has no integer
    # seed constructor overload in this build; calling DUTLoadPipe(seed) raises
    # TypeError. The seed drives deterministic constrained-random stimulus in
    # tests and is declared here, but is not claimed as native-applied.
    request.node.user_properties.append(("toffee_ut_seed", seed))
    dut = DUTLoadPipe()
    toffee_register_dut(dut)
    dut.InitClock("clock")
    _reset(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def dut(native_dut):
    """Alias exposing the per-test registered native DUT instance."""
    return native_dut


@pytest.fixture
async def env(native_dut):
    """Per-test LoadPipe environment bound to the registered native DUT.

    The environment owns one Toffee Execution over the native clock backend and
    is released before native_dut, so the root fixture owns the final Finish
    call after all environment components are gone.
    """
    environment = LoadPipeEnv(native_dut)
    await environment.__aenter__()
    try:
        yield environment
    finally:
        try:
            await environment.__aexit__(None, None, None)
        finally:
            environment.close()
