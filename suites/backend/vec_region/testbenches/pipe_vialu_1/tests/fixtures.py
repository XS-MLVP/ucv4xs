"""Root pytest fixtures for the IssuePipeVialu_1 real native DUT.

This is the single fixture-registration point for the project. Each test gets
its own freshly constructed native DUT, brought to a known post-reset state
before any simulation advance. The compiled native package (dut/IssuePipeVialu_1)
is shared; the instance is not.

Release order: dependent components (Execution/backend, owned by an env fixture
built on top of ``native_dut``) tear down before this DUT owner; the DUT is
always ``Finish()``-ed on both normal and exceptional paths.
"""

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeVialu_1 = _ucv_load_dut_class('pipe_vialu_1')
from suites.backend.vec_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('pipe_vialu_1')

CLOCK_PIN = "clock"
RESET_PIN = "reset"
DEFAULT_SEED = 1


def _requested_seed(request):
    """Return the seed requested for this run, defaulting to 1."""
    try:
        value = request.config.getoption("toffee_ut_seed")
    except (AttributeError, ValueError):
        return DEFAULT_SEED
    if value is None:
        return DEFAULT_SEED
    return int(value)


@pytest.fixture
def pipe_vialu_1__native_dut(request, toffee_register_dut):
    """Construct, register and reset one real native DUT for a single test.

    The optional seed is applied through the native random-seed API
    (``xspcomm.XSeed``) before the model is advanced; the same value is recorded
    as the declared native seed for the run receipt. Whether register
    randomization is actually active depends on the compiled build, so the
    recorded value alone is not asserted to change hardware stimulus.
    """
    seed = _requested_seed(request)
    xsp.XSeed(seed)

    dut = DUTIssuePipeVialu_1()
    request.node.user_properties.append(("toffee_ut_seed", seed))
    dut.InitClock(CLOCK_PIN)

    # Register with the managed native collector before advancing simulation.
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
def pipe_vialu_1__dut(pipe_vialu_1__native_dut):
    """Convenience alias for the single native DUT owned by ``native_dut``."""
    native_dut = pipe_vialu_1__native_dut
    return native_dut


@pytest.fixture
def pipe_vialu_1__env(pipe_vialu_1__native_dut):
    """Transaction-level environment bound to this test's native DUT.

    Depends on ``native_dut`` so the environment is closed before the DUT owner
    calls ``Finish()``.  ``IssuePipeEnv`` is the single clock advancer for this
    valid-only entry: tests call ``env.dispatch``/``env.idle`` and never call
    ``dut.Step`` themselves.
    """
    native_dut = pipe_vialu_1__native_dut
    from suites.backend.vec_region.testbenches.pipe_vialu_1.env import IssuePipeEnv

    environment = IssuePipeEnv(native_dut)
    try:
        environment.reset()
        yield environment
    finally:
        environment.close()


@pytest.fixture
def pipe_vialu_1__checker(pipe_vialu_1__env):
    """Independent environment-level checker bound to this test's env."""
    env = pipe_vialu_1__env
    return env.checker
