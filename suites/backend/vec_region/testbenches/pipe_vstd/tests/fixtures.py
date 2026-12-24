"""Root fixture registration for the IssuePipeVstd native DUT.

This module is the only place where the project registers pytest fixtures.
DUT-specific transaction helpers and scenarios live under ``tests``.

Lifecycle contract: each test gets a freshly constructed native DUT.  The
fixture declares the requested seed on the owning test, passes it into the
native constructor arguments, registers the instance with Toffee before the
simulation advances, and always calls ``Finish`` on the normal and exception
paths.  Fixtures that own an ``Execution`` or clock backend are added here when
the environment is implemented and depend on ``native_dut`` so pytest's reverse
teardown order is components/Execution -> Backend -> DUT.
"""

import os

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeVstd = _ucv_load_dut_class('pipe_vstd')
from suites.backend.vec_region.testbenches.pipe_vstd.env import IssuePipeVstdEnv


DEFAULT_NATIVE_SEED = 20261203
_SEED_ENV_NAMES = ("TOFFEE_SEED", "TOFFEE_NATIVE_SEED", "UT_SEED")


def _requested_native_seed(pytestconfig=None) -> int:
    """Resolve the seed supplied by the runner, defaulting to this project's seed."""
    if pytestconfig is not None:
        try:
            value = pytestconfig.getoption("toffee_ut_seed")
        except (AttributeError, ValueError):
            value = None
        if value is not None:
            return int(value)
    for name in _SEED_ENV_NAMES:
        raw = os.environ.get(name)
        if raw:
            return int(raw)
    return DEFAULT_NATIVE_SEED


def _native_constructor_arguments(seed: int) -> list:
    """Build the Verilator command line carried by the native constructor."""
    return ["IssuePipeVstd", f"+verilator+seed+{seed}"]


@pytest.fixture()
def pipe_vstd__native_dut(request, toffee_register_dut):
    """Create, register and release one real native IssuePipeVstd instance."""
    seed = _requested_native_seed(request.config)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    dut = DUTIssuePipeVstd(_native_constructor_arguments(seed))
    toffee_register_dut(dut)
    dut.InitClock("clock")
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture()
async def pipe_vstd__env(pipe_vstd__native_dut):
    """Enter the transaction env (Execution + backend) and release it first."""
    native_dut = pipe_vstd__native_dut
    environment = IssuePipeVstdEnv(native_dut)
    async with environment:
        yield environment
