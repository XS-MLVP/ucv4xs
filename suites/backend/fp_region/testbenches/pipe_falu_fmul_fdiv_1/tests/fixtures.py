"""Root fixtures for the IssuePipeFaluFmulFdiv_1 Toffee UT project.

The real Verilator-compiled native package under ``dut/IssuePipeFaluFmulFdiv_1``
is the single DUT source. Each test builds its own instance, optionally registers
it with Toffee, and always releases it through ``Finish``.
"""

import os

import pytest

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeFaluFmulFdiv_1 = _ucv_load_dut_class('pipe_falu_fmul_fdiv_1')
from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv_1.env import IssuePipeFaluFmulFdiv_1Env

try:  # Newer Toffee builds expose a registration hook; older ones do not.
    from toffee import toffee_register_dut
except ImportError:  # pragma: no cover - depends on installed Toffee layout
    toffee_register_dut = None


DEFAULT_SEED = 1


def _requested_seed(config):
    """Resolve the seed requested by the Toffee runner for this test."""
    for option in ("toffee_ut_seed", "--toffee_ut_seed", "--toffee-seed", "--seed"):
        try:
            value = config.getoption(option, default=None)
        except (AttributeError, KeyError, ValueError):
            value = None
        if value is not None:
            return int(value)
    return int(os.environ.get("TOFFEE_SEED", DEFAULT_SEED))


@pytest.fixture
def pipe_falu_fmul_fdiv_1__native_dut(request):
    """Create, reset and release one real native DUT instance."""
    # The compiled DUT is deterministic; the native constructor has no scalar
    # seed overload (only ()/(argv)/vector<string>), so construct plainly.
    dut = DUTIssuePipeFaluFmulFdiv_1()
    if toffee_register_dut is not None:
        toffee_register_dut(dut)
    try:
        dut.InitClock("clock")
        dut.reset.value = 1
        dut.Step(1)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def pipe_falu_fmul_fdiv_1__dut(pipe_falu_fmul_fdiv_1__native_dut):
    """Expose the registered native DUT to functional scenarios."""
    native_dut = pipe_falu_fmul_fdiv_1__native_dut
    return native_dut


@pytest.fixture
def pipe_falu_fmul_fdiv_1__random_seed(request, record_property):
    """Requested reproducible seed for constrained-random scenarios.

    This is the same seed the Toffee runner requests for the run, so the
    stimulus stream can be replayed exactly and reconciled with the run receipt.
    The native model is deterministic and exposes no scalar seed overload, so
    the seed drives the test-side stimulus generation; tests print the resolved
    value to prove the requested seed reached them. The resolved seed is also
    recorded as ``toffee_ut_seed`` so each random node's ``declared_native_seed``
    equals the run's requested seed in the receipt.
    """
    seed = int(_requested_seed(request.config))
    record_property("toffee_ut_seed", seed)
    return seed


@pytest.fixture
async def pipe_falu_fmul_fdiv_1__env(pipe_falu_fmul_fdiv_1__native_dut, request):
    """Start one Execution that owns the driver, monitor and checker chain.

    The environment is the only component that advances the clock while active;
    teardown closes the Execution before the native DUT is released by the
    ``native_dut`` fixture, which keeps the release order Component/Execution ->
    Backend -> DUT.

    DUT functional scenarios register the formal signal coverage groups so the
    same-run ``RunToffee`` report carries real samples. Infrastructure
    self-checks (``selftest`` marker) run with coverage disabled: their synthetic
    vectors are not DUT functional stimulus and must not pollute the report.
    """
    native_dut = pipe_falu_fmul_fdiv_1__native_dut
    enable_coverage = "selftest" not in request.node.keywords
    environment = IssuePipeFaluFmulFdiv_1Env(native_dut, enable_coverage=enable_coverage)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
