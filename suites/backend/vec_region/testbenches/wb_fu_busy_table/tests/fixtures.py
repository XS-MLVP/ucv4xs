"""Root pytest fixtures for the WbFuBusyTable native Toffee UT project.

This is the only fixture registration point for the project.  Every test gets a
fresh real Verilator DUT (``DUTWbFuBusyTable``) that is reset before use and is
always finished on the normal and the exception path.  The requested run seed
is applied through the bundled xspcomm ``XSeed`` before the native DUT is
constructed so ``RunToffee(seed=...)`` reaches the simulator rather than only
being recorded on the receipt.
"""

import os

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTWbFuBusyTable = _ucv_load_dut_class('wb_fu_busy_table')
from suites.backend.vec_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
from suites.backend.vec_region.testbenches.shared.env.native import lazy_xspcomm_attr as _ucv_load_xspcomm_attr
XSeed = _ucv_load_xspcomm_attr('wb_fu_busy_table', 'XSeed')

from suites.backend.vec_region.testbenches.wb_fu_busy_table.env import WbFuBusyTableEnv


_SEED_OPTIONS = ("toffee_ut_seed", "toffee_seed", "seed")
_SEED_ENV_KEYS = ("TOFFEE_SEED", "TOFFEE_TEST_SEED", "UCAGENT_SEED", "RANDOM_SEED")


def _as_seed(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in ("none", "null"):
        return None
    return int(text)


def _requested_seed(config):
    for name in _SEED_OPTIONS:
        try:
            seed = _as_seed(config.getoption(name))
        except (AttributeError, ValueError):
            continue
        if seed is not None:
            return seed
    try:
        seed = _as_seed(config.getini("toffee_seed"))
    except (AttributeError, ValueError):
        seed = None
    if seed is not None:
        return seed
    for name in _SEED_ENV_KEYS:
        seed = _as_seed(os.environ.get(name))
        if seed is not None:
            return seed
    for name, value in os.environ.items():
        if name.upper().endswith("SEED"):
            seed = _as_seed(value)
            if seed is not None:
                return seed
    return None


def _reset_native_dut(dut):
    dut.reset.value = 1
    dut.Step(1)
    dut.reset.value = 0
    dut.Step(1)


def _apply_native_seed(seed):
    if seed is not None:
        XSeed(seed)


@pytest.fixture
def wb_fu_busy_table__native_seed(request):
    """Requested run seed forwarded to the native simulator and case evidence."""
    seed = _requested_seed(request.config)
    if seed is not None:
        declared = ("toffee_ut_seed", seed)
        if declared not in request.node.user_properties:
            request.node.user_properties.append(declared)
    return seed


@pytest.fixture
def wb_fu_busy_table__native_dut(wb_fu_busy_table__native_seed, toffee_register_dut):
    """Create, register and release the real WbFuBusyTable native DUT."""
    native_seed = wb_fu_busy_table__native_seed
    _apply_native_seed(native_seed)
    dut = DUTWbFuBusyTable()
    toffee_register_dut(dut)
    dut.InitClock("clock")
    try:
        _reset_native_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def wb_fu_busy_table__env(wb_fu_busy_table__native_dut, request):
    """Enter the single-Execution transaction environment for one test.

    The environment owns the only clock-advancing Execution, the coordinated
    edge driver and the rising-edge monitor; it is released on the normal and
    the exception path before the native DUT is finished.  Functional coverage
    sampling is disabled for ``@pytest.mark.selftest`` nodes so environment
    self-checks never inflate the formal DUT coverage.
    """
    native_dut = wb_fu_busy_table__native_dut
    is_selftest = request.node.get_closest_marker("selftest") is not None
    environment = WbFuBusyTableEnv(native_dut, sample_coverage=not is_selftest)
    async with environment as active:
        yield active
