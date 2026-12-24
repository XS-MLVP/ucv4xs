"""Root fixtures for the IssuePipeVstd_1 native DUT.

The compiled package in ``dut/IssuePipeVstd_1`` is the only DUT source for this
project.  Each test gets a fresh native instance, a real active-high reset pulse
on the ``clock``/``reset`` pins, registration with the Toffee native collector
before simulation advances, and an unconditional ``Finish`` during teardown.
"""

import os
import sys

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeVstd_1 = _ucv_load_dut_class('pipe_vstd_1')
from suites.backend.vec_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('pipe_vstd_1')


def _requested_seed(config):
    """Resolve the runner's requested native seed (``--toffee-ut-seed``)."""
    for option in ("toffee_ut_seed", "seed", "toffee_seed", "native_seed", "randomly_seed"):
        try:
            value = config.getoption(option)
        except (ValueError, AttributeError):
            continue
        if value is not None:
            try:
                return int(value)
            except (TypeError, ValueError):
                pass

    argv = getattr(config, "invocation_params", None)
    args = list(argv.args) if argv is not None and hasattr(argv, "args") else list(sys.argv[1:])
    prefixes = ("--toffee-ut-seed=", "--seed=", "--toffee-seed=", "--native-seed=", "--randomly-seed=")
    for arg in args:
        for prefix in prefixes:
            if arg.startswith(prefix):
                try:
                    return int(arg[len(prefix):])
                except ValueError:
                    pass

    for env_name in ("TOFFEE_NATIVE_SEED", "TOFFEE_SEED", "TOFFEE_UT_SEED", "UCAGENT_SEED"):
        value = os.environ.get(env_name)
        if value:
            try:
                return int(value)
            except ValueError:
                pass

    return 1


@pytest.fixture
def pipe_vstd_1__native_seed(pytestconfig):
    """The seed the ``dut`` fixture resolves and applies to the native DUT.

    Constrained-random tests reuse it to derive reproducible stimulus so the
    same requested seed reproduces the same frames and native clock run.
    """
    return _requested_seed(pytestconfig)


@pytest.fixture
def pipe_vstd_1__dut(pytestconfig, toffee_register_dut, request):
    """Create, seed, register, reset, and deterministically finish one native DUT."""
    seed = _requested_seed(pytestconfig)
    xsp.XSeed(seed)

    instance = DUTIssuePipeVstd_1()
    try:
        toffee_register_dut(instance)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        instance.InitClock("clock")
        instance.reset.value = 1
        instance.Step(2)
        instance.reset.value = 0
        instance.Step(1)
        yield instance
    finally:
        instance.Finish()


@pytest.fixture
def pipe_vstd_1__native_dut(pipe_vstd_1__dut):
    """Compatibility alias for the native DUT fixture."""
    dut = pipe_vstd_1__dut
    return dut


@pytest.fixture
async def pipe_vstd_1__env(pipe_vstd_1__dut):
    """Expose the DUT through its transaction environment.

    Entering the environment constructs the single ``Execution`` that owns the
    input frame driver, the same-edge output monitor, the coverage groups and the
    clock backend.  Leaving it closes components, then the backend; the ``dut``
    fixture remains the only owner of the native ``Finish``.
    """
    dut = pipe_vstd_1__dut
    from suites.backend.vec_region.testbenches.pipe_vstd_1.env import IssuePipeVstd_1Env

    async with IssuePipeVstd_1Env(dut) as environment:
        yield environment
