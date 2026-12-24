"""Root fixture registration for the WbDataPath native DUT.

This is the single fixture entry point for the project (see workspace.json
``fixtures: conftest.py``).  Every test gets its own freshly built native
``DUTWbDataPath`` instance, registered with the Toffee pytest integration
before the simulator is advanced, and finished on both the normal and the
exceptional teardown path.

The ``env`` fixture owns the single Toffee ``Execution`` (and therefore the only
clock-advance path) plus its driver, monitor and checker.  Its teardown closes
the components/Execution and the clock backend before the dependent ``dut``
fixture releases the native DUT.
"""

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTWbDataPath = _ucv_load_dut_class('wb_data_path')
from suites.backend.vec_region.testbenches.wb_data_path.env import WbDataPathEnv

# pytest_plugins registered at suite root

# The native ``DUTWbDataPath`` constructor has no seed parameter (it only
# forwards positional arguments to ``DutUnifiedBase``), so the requested run
# seed drives the Python constrained-random stimulus generator instead.  The
# ToffeeUT pytest plugin exposes the requested value as ``--toffee-ut-seed``
# (default 1); ``RunToffee(seed=...)`` sets it to this task seed.  The fixture
# records the resolved value as the case's declared native seed and the random
# test asserts it equals the seed carried on its marker, so a mismatch fails
# loudly instead of silently changing the traffic.
TASK_RANDOM_SEED = 20261203


def _configured_seed(config):
    """Read the requested run seed from the ToffeeUT pytest option."""

    try:
        value = config.getoption("toffee_ut_seed")
    except (AttributeError, ValueError):
        value = None
    if value is None:
        return TASK_RANDOM_SEED
    return int(value)


@pytest.fixture
def wb_data_path__stimulus_seed(request):
    """The reproducible run seed that drives constrained-random stimulus."""

    seed = _configured_seed(request.config)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    return seed


def _reset_dut(dut):
    """Drive the active-high asynchronous reset, then release it."""
    dut.reset.value = 1
    dut.Step(2)
    dut.reset.value = 0
    dut.Step(1)


@pytest.fixture
def wb_data_path__dut(toffee_register_dut):
    """Create, register, reset and finish one native WbDataPath instance.

    ``toffee_register_dut`` is a Toffee pytest fixture returning the managed
    discovery callable; it is called before the first clock advance so the
    instance is associated with this run's native build.
    """
    instance = DUTWbDataPath()
    instance.InitClock("clock")
    toffee_register_dut(instance)
    _reset_dut(instance)
    try:
        yield instance
    finally:
        instance.Finish()


def _is_selfcheck(request):
    node = getattr(request, "node", None)
    if node is None:
        return False
    return (
        node.get_closest_marker("envcheck") is not None
        or node.get_closest_marker("selftest") is not None
        or node.get_closest_marker("modelcheck") is not None
    )


@pytest.fixture
async def wb_data_path__env(wb_data_path__dut, request):
    """Return an entered :class:`WbDataPathEnv` bound to the real DUT.

    The Execution is entered before the test and always exited afterwards, so
    the driver/monitor/backend are released on both the normal and exceptional
    paths.  Environment/model self-checks instantiate only the capture=False
    auxiliary coverage groups so they never enter the formal functional goal.
    The underlying ``dut`` fixture finishes the native instance after this
    fixture's teardown.
    """
    dut = wb_data_path__dut
    environment = WbDataPathEnv(dut, enable_formal_coverage=not _is_selfcheck(request))
    await environment.__aenter__()
    try:
        yield environment
    finally:
        await environment.__aexit__(None, None, None)
