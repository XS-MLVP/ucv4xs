"""Root pytest fixtures for the FpRFReadArbiter Toffee UT project.

This is the only fixture registration point.  ``dut`` owns the native instance
and registers it for the run signature; ``env`` owns the single Toffee
``Execution``/backend/driver/monitor lifecycle on top of that DUT and releases
them before the DUT is finished.
"""

import random

import pytest

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTFpRFReadArbiter = _ucv_load_dut_class('fp_rf_read_arbiter')
from suites.backend.fp_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('fp_rf_read_arbiter')

_RESET_CYCLES = 2


@pytest.fixture
def fp_rf_read_arbiter__ut_seed(request):
    """Apply and declare the requested UT seed on the real native DUT run.

    The RTL has no native random input, so the seed cannot change DUT state;
    it does make the constrained-random legal stimulus reproducible and it is
    applied to the native xspcomm RNG.  The same value is recorded through the
    ``toffee_ut_seed`` metadata so the signed receipt reports the requested
    seed instead of an empty ``declared_native_seed``.
    """
    seed = int(request.config.getoption("toffee_ut_seed"))
    xsp.XSeed(seed)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    return seed


@pytest.fixture
def fp_rf_read_arbiter__rng(fp_rf_read_arbiter__ut_seed):
    """Seeded RNG used only to generate legal stimulus, never expected values."""
    ut_seed = fp_rf_read_arbiter__ut_seed
    return random.Random(ut_seed)


@pytest.fixture
def fp_rf_read_arbiter__dut(request, toffee_register_dut, fp_rf_read_arbiter__ut_seed):
    """Create, register, and reset a per-test real native FpRFReadArbiter DUT."""
    ut_seed = fp_rf_read_arbiter__ut_seed
    native_dut = DUTFpRFReadArbiter()
    native_dut.requested_seed = ut_seed
    toffee_register_dut(native_dut)
    try:
        native_dut.reset.value = 1
        native_dut.Step(_RESET_CYCLES)
        native_dut.reset.value = 0
        native_dut.Step(1)
        yield native_dut
    finally:
        native_dut.Finish()


@pytest.fixture
async def fp_rf_read_arbiter__env(fp_rf_read_arbiter__dut):
    """Provide the transaction environment over the real DUT for one test.

    The Execution (and its backend/driver/monitor) is closed in ``finally`` on
    both the passing and failing/exception paths; the native DUT is finished by
    the ``dut`` fixture afterwards.
    """
    dut = fp_rf_read_arbiter__dut
    from suites.backend.fp_region.testbenches.fp_rf_read_arbiter.env import FpRFReadArbiterEnv

    environment = FpRFReadArbiterEnv(dut)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
