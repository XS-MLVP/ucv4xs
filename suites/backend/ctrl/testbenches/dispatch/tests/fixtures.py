"""Root pytest fixtures for the Dispatch Toffee UT project.

This is the single fixture registration entry point declared by
``workspace.json`` (``"fixtures": "conftest.py"``). Each test receives its
own real native ``DUTDispatch`` instance. The instance is created, its real
clock pin is bound, it is registered with the managed Toffee native coverage
collector *before* any cycle is advanced, and it is reset before the test
body runs. Every normal and exceptional teardown path calls ``Finish()`` so
the native package releases its resources and exports coverage.

The Dispatch package exposes a clock + asynchronous reset; it has no Python
stand-in here and no integer seed constructor. The requested per-run seed is
therefore installed through the native xspcomm seed entry point immediately
before the native object is constructed, and the applied value is recorded
for the ToffeeUT evidence row.
"""

import pytest


def _pulse_reset(dut, assert_cycles=5, release_cycles=2):
    """Drive the real asynchronous reset and release it for N native cycles."""

    dut.reset.value = 1
    dut.Step(assert_cycles)
    dut.reset.value = 0
    dut.Step(release_cycles)


@pytest.fixture
def dispatch__native_seed(request):
    """Return the per-run seed requested through RunToffee(seed=...)."""

    try:
        value = request.config.getoption("--toffee-ut-seed")
    except (AttributeError, ValueError):
        return 1
    if value is None:
        return 1
    return int(value)


@pytest.fixture
def dispatch__native_dut(toffee_register_dut, dispatch__native_seed, request):
    """Create, register, reset and always finish one real native DUT."""

    native_seed = dispatch__native_seed
    from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
    DUTDispatch = _ucv_load_dut_class('dispatch')
    from suites.backend.ctrl.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
    xspcomm = _ucv_load_xspcomm('dispatch')

    # Native class has no seed constructor argument. XSeed is the native
    # xspcomm seed entry point and must run before the native DUT and its
    # clocks are constructed so the requested seed is actually used.
    xspcomm.XSeed(int(native_seed))

    dut = DUTDispatch()
    try:
        # Bind the real top-level clock pin to the native clock backend.
        dut.InitClock("clock")
        # Register the live native object before advancing any cycle, so the
        # collector owns the same build that the test will exercise.
        toffee_register_dut(dut)
        # Record the seed actually handed to the native runtime.
        request.node.user_properties.append(("toffee_ut_seed", int(native_seed)))
        # Every test starts from a freshly reset native DUT.
        _pulse_reset(dut)
        yield dut
    finally:
        # Release order: timing components (none at this stage) then the DUT,
        # which owns the clock backend. Finish runs on normal and error paths.
        dut.Finish()


@pytest.fixture
def dispatch__dut(dispatch__native_dut):
    """Primary native DUT fixture used by upcoming environments and tests."""

    native_dut = dispatch__native_dut
    return native_dut


@pytest.fixture
async def dispatch__env(dispatch__dut, dispatch__native_seed):
    """One transaction environment per test over the real native DUT.

    The environment owns the single ``Execution`` (clock backend + driver +
    monitor + checker).  It is entered here and released before the native DUT
    fixture finishes, so component teardown always precedes ``dut.Finish()``.
    No cycle is advanced by the fixture itself: tests call ``env.reset()`` /
    ``env.idle()`` / ``env.offer()`` explicitly.
    """

    dut = dispatch__dut
    native_seed = dispatch__native_seed
    from suites.backend.ctrl.testbenches.dispatch.env import make_env

    dispatch_env = make_env(dut)
    async with dispatch_env:
        yield dispatch_env


@pytest.fixture
def dispatch__reset_dut(dispatch__native_dut):
    """Return a DUT after an explicit extra reset pulse."""

    native_dut = dispatch__native_dut
    _pulse_reset(native_dut)
    return native_dut
