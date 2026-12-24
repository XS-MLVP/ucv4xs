"""Root fixture registration for the real IssueQueueFaluFmulFdiv_1 native DUT.

This module is the single fixture registration point for the project.  Every
test receives its own freshly constructed and reset native DUT instance.  The
instance is registered with the managed Toffee collector before the simulation
advances and is always finished during teardown, including error paths.
"""

import pytest

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueFaluFmulFdiv_1 = _ucv_load_dut_class('iq_falu_fmul_fdiv_1')
from suites.backend.fp_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('iq_falu_fmul_fdiv_1')
from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv_1.env import IssueQueueEnv

_MAX_SEED = 2**31 - 1


def _requested_seed(request):
    """Read the managed runner seed and reject values the native API cannot take."""
    seed = request.config.getoption("toffee_ut_seed", default=1)
    if seed is None:
        seed = 1
    if type(seed) is not int or not 1 <= seed <= _MAX_SEED:
        raise ValueError(f"native seed must be an integer in [1, {_MAX_SEED}], got {seed!r}")
    return seed


@pytest.fixture
def iq_falu_fmul_fdiv_1__native_dut(request, toffee_register_dut):
    """Create, seed, reset and register the actual native DUT for this test."""
    seed = _requested_seed(request)
    # The generated Pickler wrapper has no scalar constructor seed: its SWIG
    # overloads are ``()`` and ``(int, char**)`` and the argv form is not
    # callable from Python.  Seed the simulator RNG through the shipped native
    # xspcomm binding before the DUT context exists instead of silently
    # accepting an ignored keyword.
    xsp.XSeed(seed)
    dut = DUTIssueQueueFaluFmulFdiv_1()
    request.node.user_properties.append(("toffee_ut_seed", seed))
    toffee_register_dut(dut)
    try:
        dut.InitClock("clock")
        # control.reset is asynchronous and active high.
        dut.reset.value = 1
        dut.Step(2)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def iq_falu_fmul_fdiv_1__dut(iq_falu_fmul_fdiv_1__native_dut):
    """Expose the same per-test native DUT under the conventional name."""
    native_dut = iq_falu_fmul_fdiv_1__native_dut
    return native_dut


@pytest.fixture
async def iq_falu_fmul_fdiv_1__env(iq_falu_fmul_fdiv_1__native_dut):
    """Enter one transaction environment over the per-test native DUT.

    The environment owns the single clock backend, Execution, drivers, monitor,
    checker and the functional coverage groups.  It is torn down (Execution then
    backend) before the native DUT fixture calls ``Finish``.
    """
    native_dut = iq_falu_fmul_fdiv_1__native_dut
    async with IssueQueueEnv(native_dut) as environment:
        yield environment
