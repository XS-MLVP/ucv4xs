"""Root pytest fixtures for the IssueQueueVialu native Toffee DUT.

This module is the single fixture registration point for the project. Every
test case receives its own freshly constructed native DUT, which is registered
with Toffee before the simulation is advanced and is always finished during
teardown, including on exceptional paths.  The ``env`` fixture wraps the same
DUT in one ``Execution`` and releases Execution, then Backend, before the
native DUT is finished.
"""

import os

import pytest
import pytest_asyncio

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueVialu = _ucv_load_dut_class('iq_vialu')
from suites.backend.vec_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('iq_vialu')
from suites.backend.vec_region.testbenches.iq_vialu.env import IssueQueueVialuEnv

DEFAULT_SEED = 1


def _requested_seed(request):
    """Return the seed requested for the current run, if any."""
    option_names = sorted(name for name in dir(request.config.option)
                          if "seed" in name.lower())
    for name in option_names:
        value = getattr(request.config.option, name, None)
        if value is None:
            continue
        try:
            return int(value)
        except (TypeError, ValueError):
            continue
    for variable in ("TOFFEE_UT_SEED", "TOFFEE_SEED", "SEED"):
        value = os.environ.get(variable)
        if value:
            try:
                return int(value)
            except ValueError:
                continue
    return DEFAULT_SEED


@pytest.fixture
def iq_vialu__toffee_register_dut(request):
    """Declare the native seed for the owning test and register the DUT.

    The ToffeeUT pytest plugin wraps a fixture of this name (see its
    ``pytest_fixture_setup`` hook) so the DUT is associated with the current
    node.  Recording ``toffee_ut_seed`` as a user property is what binds the
    requested seed to the node's ``declared_native_seed`` evidence.
    """
    seed = _requested_seed(request)

    def register(dut):
        request.node.user_properties.append(("toffee_ut_seed", int(seed)))
        return dut

    return register


@pytest.fixture
def iq_vialu__run_seed(request):
    """Requested run seed, exposed to constrained-random scenario tests."""
    return _requested_seed(request)


@pytest.fixture
def iq_vialu__native_dut(request, iq_vialu__toffee_register_dut):
    """Create, seed, reset, register and later finish the real native DUT."""
    toffee_register_dut = iq_vialu__toffee_register_dut
    seed = _requested_seed(request)
    if hasattr(xsp, "XSeed"):
        xsp.XSeed(seed)
    dut = DUTIssueQueueVialu()
    dut.InitClock("clock")
    toffee_register_dut(dut)
    try:
        dut.reset.value = 1
        dut.Step(2)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def iq_vialu__dut(iq_vialu__native_dut):
    """Alias of the registered native DUT used by scenario tests."""
    native_dut = iq_vialu__native_dut
    return native_dut


@pytest_asyncio.fixture
async def iq_vialu__env(iq_vialu__native_dut):
    """Start the transaction environment, reset it, and release it in order."""
    native_dut = iq_vialu__native_dut
    environment = IssueQueueVialuEnv(native_dut)
    await environment.start()
    try:
        await environment.reset()
        yield environment
    finally:
        await environment.close()
