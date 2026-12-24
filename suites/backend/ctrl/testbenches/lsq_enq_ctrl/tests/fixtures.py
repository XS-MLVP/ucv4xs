"""Project-level pytest fixtures for the LsqEnqCtrl native DUT.

This module is the single fixture registration point for the project.  Every test
case gets its own instance of the real native DUT built from the frozen
`LsqEnqCtrl_RTL/LsqEnqCtrl.sv` (see `results/build-*/build.json`).  The DUT is
registered with the Toffee runtime before any simulation step and is always
finished, including when the test body raises.

The fixture only wires the native DUT: transaction drivers, monitors, models and
checkers belong to the environment implemented in later stages.
"""

import os

import pytest

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTLsqEnqCtrl = _ucv_load_dut_class('lsq_enq_ctrl')
from suites.backend.ctrl.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('lsq_enq_ctrl')

try:
    from toffee import toffee_register_dut
except ImportError:  # Toffee may expose registration conditionally
    toffee_register_dut = None


def _requested_seed(config):
    """Return the native seed requested for this run, or ``None``.

    ``RunToffee(seed=...)`` publishes the requested seed to pytest.  Accept the
    documented Toffee option as well as the generic ``--seed`` option and the
    environment fallback so the value reaches the native SDK through XSeed.
    """
    for option in ("toffee_seed", "toffee_ut_seed", "seed"):
        try:
            value = config.getoption(option)
        except (ValueError, AttributeError):
            continue
        if value is not None and value != "":
            return int(value)
    for name in ("TOFFEE_SEED", "TOFFEE_UT_SEED"):
        raw = os.environ.get(name)
        if raw:
            return int(raw)
    return None


@pytest.fixture
def lsq_enq_ctrl__native_seed(request):
    """Return the seed requested for this run (the same value given to XSeed).

    Constrained-random cases use this fixture to make their input choice stream
    reproducible from the same run-level seed that the native fixture applies.
    A direct ``toffee run`` without a seed falls back to the template default 1.
    """
    seed = _requested_seed(request.config)
    return 1 if seed is None else int(seed)


@pytest.fixture
def lsq_enq_ctrl__seed(lsq_enq_ctrl__native_seed):
    """Alias exposing the run seed to constrained-random test bodies."""
    native_seed = lsq_enq_ctrl__native_seed
    return native_seed


def _reset(device):
    """Apply the design reset before the test body starts driving requests.

    Reset is asynchronous in the design, so holding it for two cycles and then
    releasing it for one cycle leaves every registered state at its reset value.
    The environment may reset again with its own clock/backend; this is only the
    per-case initial state.
    """
    device.reset.Set(1)
    device.Step(2)
    device.reset.Set(0)
    device.Step(1)


@pytest.fixture
def lsq_enq_ctrl__native_dut(request):
    """Create, register, reset and always finish one real native LsqEnqCtrl.

    The fixture is named ``native_dut`` because it exposes the raw native DUT.
    The environment layer builds its transaction API on top of it.
    """
    seed = _requested_seed(request.config)
    if seed is None:
        # Template default for a direct `toffee run` without --seed.
        seed = 1
    xsp.XSeed(seed)
    # Declare the exact seed handed to the native SDK so the receipt's
    # declared_native_seed matches the requested run seed.
    request.node.user_properties.append(("toffee_ut_seed", int(seed)))
    device = DUTLsqEnqCtrl()
    # The generated wrapper builds an XClock and adds the port, but never
    # registers which pin is the clock.  Without InitClock the clock pin is not
    # toggled by Step/Execution: inputs reach the combinational logic while no
    # sequential state (tail/head pointers, enq registers) ever advances.  This
    # is a documented wrapper API call (see dut/LsqEnqCtrl/example.py), not a
    # change to the frozen RTL or generated wrapper.
    device.InitClock("clock")
    if toffee_register_dut is not None:
        toffee_register_dut(device)
    try:
        _reset(device)
        yield device
    finally:
        device.Finish()


@pytest.fixture
def lsq_enq_ctrl__dut(lsq_enq_ctrl__native_dut):
    """Alias used by tests: one per-case native DUT owned by ``native_dut``."""
    native_dut = lsq_enq_ctrl__native_dut
    return native_dut


@pytest.fixture
async def lsq_enq_ctrl__env(lsq_enq_ctrl__native_dut):
    """Transaction-level environment for one real native LsqEnqCtrl.

    Exactly one Toffee `Execution` owns the aggregate input driver, the
    same-edge output monitor and the independent checker.  Entering the
    environment validates the 288-leaf bundle; leaving it releases the
    components, the backend and finally the native DUT through `native_dut`.
    """
    native_dut = lsq_enq_ctrl__native_dut
    from suites.backend.ctrl.testbenches.lsq_enq_ctrl.env import LsqEnqCtrlEnv

    environment = LsqEnqCtrlEnv(native_dut)
    async with environment:
        yield environment
