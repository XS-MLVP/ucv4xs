"""Project-wide pytest fixtures for the IssuePipeFaluFmulFcvtFcmp native DUT.

This is the only fixture registration point for the project. Every test gets a
fresh native Verilator instance, the requested run seed is forwarded to the
native constructor, and the instance is always finished on teardown.

The ``env`` fixture registers the real transaction environment (Execution +
issue driver + monitor + independent checker). It owns the clock while entered
and never advances it, resets it, or injects responses at teardown.
"""

import os

import pytest

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeFaluFmulFcvtFcmp = _ucv_load_dut_class('pipe_falu_fmul_fcvt_fcmp')
from suites.backend.fp_region.testbenches.pipe_falu_fmul_fcvt_fcmp.env import IssuePipeFaluFmulFcvtFcmpEnv


def _requested_seed(config) -> int:
    """Return the seed requested by RunToffee/pytest, defaulting to 1.

    ``toffee_ut_seed`` is the option the ToffeeUT runner sets from
    ``RunToffee(seed=...)``; it must be read first or the native constructor
    silently falls back to the default seed instead of the requested one.
    """
    for option in ("toffee_ut_seed", "--seed", "seed"):
        try:
            value = config.getoption(option)
        except (ValueError, KeyError):
            continue
        if value is not None:
            return int(value)
    for name in ("TOFFEE_SEED", "UCAGENT_SEED", "UT_RUN_SEED"):
        value = os.environ.get(name)
        if value:
            return int(value)
    return 1


@pytest.fixture
def pipe_falu_fmul_fcvt_fcmp__run_seed(request) -> int:
    """The native seed requested for this test (declared on the case record)."""
    return _requested_seed(request.config)


@pytest.fixture
def pipe_falu_fmul_fcvt_fcmp__native_dut(request, toffee_register_dut, pipe_falu_fmul_fcvt_fcmp__run_seed):
    """Create, register and release one real native IssuePipeFaluFmulFcvtFcmp."""
    run_seed = pipe_falu_fmul_fcvt_fcmp__run_seed
    args = [f"+verilator+seed+{run_seed}"]
    dut = DUTIssuePipeFaluFmulFcvtFcmp(args)
    # Declare the seed actually forwarded to the native constructor so the run
    # receipt can compare it with the requested seed, and keep the exact argv
    # on the wrapper so a test can prove the plusarg was passed (a declared
    # value alone does not prove the native constructor received it).
    request.node.user_properties.append(("toffee_ut_seed", run_seed))
    dut.native_constructor_args = tuple(args)
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def pipe_falu_fmul_fcvt_fcmp__dut(pipe_falu_fmul_fcvt_fcmp__native_dut):
    """Alias for the registered native DUT used by transaction environments."""
    native_dut = pipe_falu_fmul_fcvt_fcmp__native_dut
    return native_dut


@pytest.fixture
async def pipe_falu_fmul_fcvt_fcmp__env(pipe_falu_fmul_fcvt_fcmp__dut):
    """Yield the transaction environment bound to one fresh native DUT.

    The Execution is the only clock advancer while entered. Tests call
    ``await env.finish()`` themselves so a body failure is not masked by a
    teardown-time completion error.
    """
    dut = pipe_falu_fmul_fcvt_fcmp__dut
    environment = IssuePipeFaluFmulFcvtFcmpEnv(dut)
    async with environment:
        await environment.reset()
        yield environment
