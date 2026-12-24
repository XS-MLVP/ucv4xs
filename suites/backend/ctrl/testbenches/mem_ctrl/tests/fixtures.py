"""Root fixture registration for the MemCtrl UT project.

This is the single fixture entry point declared by workspace.json
("fixtures": "conftest.py"). Every scenario creates its own real native DUT,
registers it for the current run, and releases it on both the normal and the
exceptional path.

Ownership/release order (see Guide_Doc/ut-environment.md): components/Execution
-> Backend -> DUT.  The environment fixture implemented in a later stage owns
the Execution and its XCommClockBackend and depends on this fixture, so pytest
tears it down before the DUT finalizer below runs.
"""

import random

import pytest

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTMemCtrl = _ucv_load_dut_class('mem_ctrl')
from suites.backend.ctrl.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('mem_ctrl')

# Registered by the automation-owned pytest plugin; the runner passes the
# requested native seed through this option (default 1).
_SEED_OPTION = "toffee_ut_seed"


from suites.backend.ctrl.testbenches.mem_ctrl.env.memctrl_env import MemCtrlEnv

# The single transaction environment used by scenarios.  It enters the one
# Toffee Execution (clock backend, driver, monitor, coverage) for the duration
# of the test and tears the components down before the DUT finalizer above.
@pytest.fixture
async def mem_ctrl__memctrl_env(mem_ctrl__native_dut):
    native_dut = mem_ctrl__native_dut
    async with MemCtrlEnv(native_dut) as env:
        yield env


# Short alias used by scenario files; the same fixture instance is shared.
mem_ctrl__env = mem_ctrl__memctrl_env


@pytest.fixture
def mem_ctrl__native_dut(request, toffee_register_dut):
    """Create, register, and finish the real MemCtrl native DUT.

    The DutUnifiedBase overloads accept only (), (int, char**), (char*),
    (char*, int, char**) or a vector<string>; a bare integer seed is not a
    valid native constructor argument. The native simulator seed is therefore
    passed to Verilator through its seed plusarg. XSeed also seeds the
    xspcomm RNG before construction. Record the same seed on the test receipt.
    """
    seed = int(request.config.getoption(_SEED_OPTION))
    xsp.XSeed(seed)
    dut = DUTMemCtrl([f"+verilator+seed+{seed}"])
    dut.requested_seed = seed
    request.node.user_properties.append(("toffee_ut_seed", seed))
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        # Always release the native simulator, including on setup/body errors.
        dut.Finish()


@pytest.fixture
def mem_ctrl__random_seed(request):
    """The runner-provided native seed, exposed to constrained-random tests.

    The same value is applied to the native simulator by ``native_dut``
    (``xsp.XSeed``) and to the Python stimulus RNG below, so a recorded
    ``RunToffee(seed=...)`` actually drives the generated transactions.
    """

    return int(request.config.getoption(_SEED_OPTION))


@pytest.fixture
def mem_ctrl__rng(mem_ctrl__random_seed):
    """Reproducible stimulus RNG wired to the runner seed.

    Constrained-random scenarios draw their addresses, ssids and sqIdx values
    from this instance.  Expected values are still produced only by
    ``env/model.py`` from the accepted input history, never from DUT output.
    """

    random_seed = mem_ctrl__random_seed
    return random.Random(random_seed)
