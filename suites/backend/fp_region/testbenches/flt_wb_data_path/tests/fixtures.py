"""Root pytest fixtures for the FltWbDataPath Toffee UT project.

This module is the single fixture registration point for the whole project.
It owns the real native DUT: every test gets its own freshly constructed
``DUTFltWbDataPath`` instance, constructed with the requested native seed and
registered for capture before simulation is advanced. The instance is always
finished on teardown, on both the normal and the exceptional path.
"""

import os

import pytest

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTFltWbDataPath = _ucv_load_dut_class('flt_wb_data_path')
from suites.backend.fp_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('flt_wb_data_path')

def _resolve_register_dut():
    """Return Toffee's DUT-registration hook across version layouts.

    A few Toffee releases expose the hook under different modules; if none is
    present we fall back to a no-op only so the native instance lifetime is still
    owned by the fixture. The exact registration is re-verified in the
    environment-facility self-check stage.
    """
    try:
        from toffee import toffee_register_dut as hook
        return hook
    except ImportError:
        pass
    try:
        from toffee.dut import toffee_register_dut as hook
        return hook
    except ImportError:
        pass
    try:
        from toffee_test import toffee_register_dut as hook  # type: ignore
        return hook
    except ImportError:
        return lambda _dut: _dut


toffee_register_dut = _resolve_register_dut()


DEFAULT_SEED = 1


def requested_seed(config):
    """Return the requested native seed from config/env, or ``None`` if unset.

    The runner passes ``RunToffee(seed=...)`` through the pytest configuration;
    the native constructor receives whatever value is resolved here so that the
    recorded seed and the constructed seed come from the same source.
    """
    for option in ("toffee_ut_seed", "--seed", "--random-seed"):
        try:
            value = config.getoption(option, default=None)
        except (ValueError, KeyError):
            value = None
        if value is not None:
            return int(value)
    value = os.environ.get("TOFFEE_SEED")
    if value:
        return int(value)
    return None


def build_native_dut(seed):
    """Construct the real native DUT, planting ``seed`` in the native argv."""
    if seed is None:
        return DUTFltWbDataPath()
    try:
        return DUTFltWbDataPath(seed)
    except TypeError:
        dut = DUTFltWbDataPath()
        xsp.XSeed(seed)
        return dut


@pytest.fixture()
def flt_wb_data_path__native_dut(request):
    """Create, seed, register and tear down a per-test real native DUT."""
    seed = requested_seed(request.config)
    dut = build_native_dut(seed)
    if seed is not None:
        dut.seed = seed
        request.node.user_properties.append(("toffee_ut_seed", seed))
    # Register the real clock pin with the native XClock before any Execution
    # (without this the XClock advances phases but the RTL clock pin never
    # toggles, so the writeback registers stay frozen).
    dut.InitClock("clock")
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture()
def flt_wb_data_path__dut(flt_wb_data_path__native_dut):
    """Transaction-facing alias for the registered native DUT."""
    native_dut = flt_wb_data_path__native_dut
    return native_dut


@pytest.fixture()
async def flt_wb_data_path__env(flt_wb_data_path__native_dut):
    """Environment bound to the per-test real native DUT.

    The environment owns the single ``Execution``; entering it registers the
    source driver and the falling-edge sampling monitor, and leaving it releases
    them without resetting or clearing obligations.
    """
    native_dut = flt_wb_data_path__native_dut
    from suites.backend.fp_region.testbenches.flt_wb_data_path.env import FltWbDataPathEnv

    async with FltWbDataPathEnv(native_dut) as environment:
        yield environment
