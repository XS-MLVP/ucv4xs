"""Root pytest fixture registration for the IssueQueueFaluFmulFcvtFcmp DUT.

This module is the single fixture-registration point for the project. Every
test receives its own native DUT instance built from the shared package under
``dut/IssueQueueFaluFmulFcvtFcmp``. The instance is created before any clock is
advanced, registered through Toffee's managed-execution fixture (which owns
native coverage discovery), and always finalized through ``Finish`` on both the
normal and the exceptional teardown path.

The frozen RTL has no ``$random``/``seed`` construct, so the run seed is not a
hardware input. It is still resolved from the run request, exposed to scenarios
through the ``seed`` fixture, and declared to the Toffee evidence plugin so the
run receipt can bind the declared seed. The receipt alone never proves the seed
was effective.
"""

import os

import pytest

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueFaluFmulFcvtFcmp = _ucv_load_dut_class('iq_falu_fmul_fcvt_fcmp')


_DEFAULT_SEED = 1
_SEED_OPTION_NAMES = ("toffee_ut_seed", "toffee_seed", "seed")
_SEED_ENV_NAMES = ("TOFFEE_SEED", "TOFFEE_UT_SEED", "PYTEST_SEED")


def _option_value(config, name):
    try:
        return config.getoption(name)
    except (ValueError, KeyError):
        return None


def _requested_seed(config):
    """Return the run seed requested by RunToffee/toffee or its default."""
    for name in _SEED_OPTION_NAMES:
        value = _option_value(config, name)
        if value is not None:
            return int(value)
    for arg in config.invocation_params.args:
        if arg in ("--seed", "--toffee-seed", "--toffee-ut-seed"):
            index = config.invocation_params.args.index(arg)
            if index + 1 < len(config.invocation_params.args):
                return int(config.invocation_params.args[index + 1])
        for prefix in ("--seed=", "--toffee-seed=", "--toffee-ut-seed="):
            if arg.startswith(prefix):
                return int(arg[len(prefix):])
    for name in _SEED_ENV_NAMES:
        value = os.environ.get(name)
        if value:
            return int(value)
    return _DEFAULT_SEED


@pytest.fixture
def iq_falu_fmul_fcvt_fcmp__seed(request):
    """Requested run seed for stimulus randomization and run reconciliation."""
    return _requested_seed(request.config)


@pytest.fixture
def iq_falu_fmul_fcvt_fcmp__native_dut(request, iq_falu_fmul_fcvt_fcmp__seed, toffee_register_dut):
    """Create, register and finalize one native DUT for a single test.

    ``toffee_register_dut`` is the managed-execution fixture supplied by the
    installed Toffee pytest plugin. It routes the native DUT to the correct
    coverage/native collector for this case; it is not an importable function.
    """
    seed = iq_falu_fmul_fcvt_fcmp__seed
    dut = DUTIssueQueueFaluFmulFcvtFcmp()
    dut.seed = seed
    toffee_register_dut(dut)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def iq_falu_fmul_fcvt_fcmp__dut(iq_falu_fmul_fcvt_fcmp__native_dut):
    """Alias used by transaction-level tests and environments."""
    native_dut = iq_falu_fmul_fcvt_fcmp__native_dut
    return native_dut


@pytest.fixture
async def iq_falu_fmul_fcvt_fcmp__env(iq_falu_fmul_fcvt_fcmp__native_dut):
    """One owning transaction environment (single Execution) per test.

    Teardown order is environment/Execution -> backend -> native DUT: the env
    closes its Execution (which releases the XCommClockBackend) before the
    ``native_dut`` fixture calls ``Finish``.
    """
    native_dut = iq_falu_fmul_fcvt_fcmp__native_dut
    from suites.backend.fp_region.testbenches.iq_falu_fmul_fcvt_fcmp.env.iss_queue_env import IssueQueueEnv

    environment = IssueQueueEnv(native_dut)
    async with environment:
        yield environment
