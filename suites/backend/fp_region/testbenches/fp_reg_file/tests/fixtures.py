"""Root pytest fixtures for the FpRegFile unit-test project.

This is the single fixture registration point for the project. Each test gets a
fresh native ``DUTFpRegFile`` instance built through the environment factory in
``env/__init__.py``. The instance is registered with the Toffee runtime through
the ``toffee_register_dut`` fixture before any clock is advanced and is always
finished on the normal and the exception path.

``env`` wraps that DUT in the transaction environment: one Execution, one
single-cycle driver, one passive output monitor and the independent checker.
The Execution is released before the native DUT is finished.
"""

import os

import pytest

from suites.backend.fp_region.testbenches.fp_reg_file.env import DEFAULT_SEED, FpRegFileEnv, build_native_dut


def _requested_seed(config):
    """Return the seed requested for this run.

    ``RunToffee(seed=...)`` supplies ``--toffee-ut-seed`` from the ToffeeUT
    pytest plugin, so that option is the authoritative source.  The config
    attributes and environment variables remain as fallbacks for a direct
    ``pytest`` invocation; the last-resort default is ``DEFAULT_SEED``.
    """

    try:
        option = config.getoption("toffee_ut_seed")
    except (AttributeError, ValueError):
        option = None
    if option is not None:
        return int(option)
    for name in ("toffee_seed", "native_seed"):
        for attr in (name, "_" + name):
            value = getattr(config, attr, None)
            if value is not None:
                return int(value)
    for key in ("TOFFEE_SEED", "UCA_SEED", "UT_SEED"):
        value = os.environ.get(key)
        if value:
            return int(value)
    return DEFAULT_SEED


@pytest.fixture
def fp_reg_file__toffee_seed(request):
    """Seed requested for this run; passed into the native constructor.

    The ToffeeUT pytest plugin records a case's ``declared_native_seed`` from the
    ``toffee_ut_seed`` user property.  Declare the exact value that
    ``build_native_dut`` forwards as ``--seed`` so the receipt links the case to
    the native construction argument instead of leaving it unknown.
    """

    seed = _requested_seed(request.config)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    return seed


@pytest.fixture
def fp_reg_file__native_dut(toffee_register_dut, fp_reg_file__toffee_seed):
    """Create, register and finish one real FpRegFile DUT per test."""
    toffee_seed = fp_reg_file__toffee_seed
    dut = build_native_dut(toffee_seed)
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def fp_reg_file__env(fp_reg_file__native_dut, request):
    """Transaction environment owning the single clock-advancing Execution.

    Functional tests register their formal coverage groups with the runner so
    the official functional-coverage report is populated.  Infrastructure
    self-checks keep local, unregistered groups because the runner pauses
    managed functional sampling during selftests.
    """
    native_dut = fp_reg_file__native_dut
    selftest = request.node.get_closest_marker("selftest") is not None
    environment = FpRegFileEnv(native_dut, capture_coverage=not selftest)
    async with environment:
        yield environment
