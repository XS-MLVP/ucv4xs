"""Root pytest fixtures for the IssueQueueVialuVidivVfmacVfdiv UT project.

The only native DUT factory lives here.  Each test gets a fresh instance of the
real Verilator/Toffee native package built into ``ut_project/dut``; no Python
stand-in is created.  The release order is component/Execution, then backend,
then the native DUT.  Later stages register their components on the handle
returned by this fixture and always finish it in the same order.
"""

import os
import sys

import pytest
import pytest_asyncio

_PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_package as _ucv_load_dut_package
# noqa: E402     DUTIssueQueueVialuVidivVfmacVfdiv = getattr(_ucv_load_dut_package('iq_vialu_vidiv_vfmac_vfdiv'), '# noqa: E402     DUTIssueQueueVialuVidivVfmacVfdiv')
from suites.backend.vec_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('iq_vialu_vidiv_vfmac_vfdiv')
from suites.backend.vec_region.testbenches.iq_vialu_vidiv_vfmac_vfdiv.env import IssueQueueEnv  # noqa: E402

DEFAULT_SEED = 20261203
_SEED_ENV_KEYS = ("UT_RUN_SEED", "TOFFEE_SEED", "UCAGENT_SEED")
_SEED_OPTIONS = ("--toffee-seed", "--seed")


def _resolve_seed(request):
    """Resolve the run seed from the pytest request or the project default."""
    for option in _SEED_OPTIONS:
        try:
            value = request.config.getoption(option)
        except (ValueError, AttributeError):
            continue
        if value not in (None, ""):
            return int(value)
    for key in _SEED_ENV_KEYS:
        value = os.environ.get(key)
        if value:
            return int(value)
    return DEFAULT_SEED


def _resolve_toffee_register_dut(request):
    """Return the managed-run DUT registration hook when it is available.

    The Toffee pytest plugin exposes ``toffee_register_dut`` as a fixture, not a
    module-level function.  It is only usable inside a managed worker run (one
    that collects native coverage); a plain pytest invocation has no managed
    coverage object and raises ``pytest.UsageError``.  In that case the plugin's
    own fixture discovery (``pytest_fixture_setup``/``pytest_runtest_call``)
    still records the DUT, so registration is optional rather than a hard import
    failure.
    """
    try:
        register = request.getfixturevalue("toffee_register_dut")
    except (pytest.UsageError, pytest.FixtureLookupError, KeyError):
        return None
    return register


@pytest.fixture
def iq_vialu_vidiv_vfmac_vfdiv__native_seed(request):
    """Declare the reproducible run seed shared by the native DUT and tests."""
    seed = _resolve_seed(request)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    return seed


@pytest.fixture
def iq_vialu_vidiv_vfmac_vfdiv__native_dut(request, iq_vialu_vidiv_vfmac_vfdiv__native_seed):
    """Create, register, and always finish one real native DUT instance."""
    native_seed = iq_vialu_vidiv_vfmac_vfdiv__native_seed
    seed = native_seed
    # XSPComm's native seed entry point must be applied before the DUT is
    # constructed so the generated native model sees the requested seed.
    xsp.XSeed(seed)

    dut = DUTIssueQueueVialuVidivVfmacVfdiv()
    dut.ut_run_seed = seed

    register = _resolve_toffee_register_dut(request)
    if register is not None:
        # Register factory-owned DUTs before any early Finish().
        register(dut)

    try:
        yield dut
    finally:
        dut.Finish()


@pytest_asyncio.fixture
async def iq_vialu_vidiv_vfmac_vfdiv__env(iq_vialu_vidiv_vfmac_vfdiv__native_dut):
    """Expose the transaction environment bound to the real native DUT.

    The environment acquires the single ``XCommClockBackend`` owner and starts
    the driver/monitor/coverage.  Teardown closes the Execution before the
    ``native_dut`` fixture finishes the native DUT.
    """
    native_dut = iq_vialu_vidiv_vfmac_vfdiv__native_dut
    environment = IssueQueueEnv(native_dut)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.stop()


@pytest.fixture
def iq_vialu_vidiv_vfmac_vfdiv__port_bundles(iq_vialu_vidiv_vfmac_vfdiv__env):
    """Expose the validated real-port Bundle map for tests and components."""
    env = iq_vialu_vidiv_vfmac_vfdiv__env
    return env.ports
