"""Root pytest fixture registration for the LoadUnitS3 native DUT."""

from __future__ import annotations

import pytest

from dut.LoadUnitS3 import DUTLoadUnitS3
from env import LoadUnitS3Bundle, LoadUnitS3Env


_DEFAULT_SEED = 1


def _requested_seed(request) -> int:
    """Return the seed requested by RunToffee, defaulting to 1 for direct runs."""
    try:
        return int(request.config.getoption("toffee_ut_seed"))
    except (ValueError, AttributeError):
        return _DEFAULT_SEED


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register and always finish one real LoadUnitS3 DUT per test."""
    seed = _requested_seed(request)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    dut = DUTLoadUnitS3(["LoadUnitS3", f"+verilator+seed+{seed}"])
    try:
        toffee_register_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def loadunits3_bundle(native_dut):
    """Bind all real exported LoadUnitS3 ports through a validated Toffee Bundle."""
    return LoadUnitS3Bundle(native_dut)


@pytest.fixture
async def env(native_dut):
    """One Execution-owned LoadUnitS3 environment per test.

    Teardown closes the Execution/monitors/driver/backend before the native_dut
    fixture finishes the DUT (fixture finalizer ordering).
    """
    environment = LoadUnitS3Env(native_dut)
    await environment.__aenter__()
    try:
        yield environment
    finally:
        await environment.__aexit__(None, None, None)
