"""Root pytest fixture registration for the VlRegFile Toffee UT project.

This is the single fixture registration point declared by ``workspace.json``
(``fixtures = conftest.py``). Every test owns its own native DUT instance: the
fixture creates the real ``DUTVlRegFile`` from the built native package,
registers it with Toffee before any simulation step, and always calls
``Finish`` on the DUT at teardown.

The ``env`` fixture builds the single transaction environment (validated Bundle,
unique input driver, coverage assembly) and enters its one ``Execution``. The
release order is ``env/Execution -> backend -> DUT``; pytest dependency order
gives the same reverse order automatically.
"""

import os

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTVlRegFile = _ucv_load_dut_class('vl_reg_file')
from toffee import XCommClockBackend


_SEED_ENV_KEYS = ("TOFFEE_SEED", "TOFFEE_UT_SEED", "UT_SEED", "PYTEST_SEED")


def _requested_seed(config):
    """Return the seed requested for this run for the native constructor."""
    for option in ("seed", "--seed", "toffee_seed", "native_seed"):
        try:
            value = config.getoption(option)
        except (ValueError, AttributeError):
            continue
        if value not in (None, ""):
            return int(value)
    for key in _SEED_ENV_KEYS:
        value = os.environ.get(key)
        if value not in (None, ""):
            return int(value)
    return 1


@pytest.fixture
def vl_reg_file__native_dut(request, toffee_register_dut):
    """Create, register and always release one real native VlRegFile DUT."""
    seed = _requested_seed(request.config)
    dut = DUTVlRegFile(["+verilator+seed+{}".format(seed)])
    dut.InitClock("clock")
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def vl_reg_file__backend(vl_reg_file__native_dut):
    """Expose the single DUT clock backend used by the timed environment."""
    native_dut = vl_reg_file__native_dut
    clock_backend = XCommClockBackend(native_dut.GetXClock())
    try:
        yield clock_backend
    finally:
        for name in ("Close", "Finish", "close"):
            release = getattr(clock_backend, name, None)
            if callable(release):
                release()
                break


@pytest.fixture
async def vl_reg_file__env(vl_reg_file__native_dut, vl_reg_file__backend):
    """Build the transaction environment and enter its single Execution."""
    native_dut = vl_reg_file__native_dut
    backend = vl_reg_file__backend
    from suites.backend.vec_region.testbenches.vl_reg_file.env import Env

    async with Env(native_dut, backend=backend) as environment:
        yield environment
