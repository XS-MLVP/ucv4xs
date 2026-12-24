"""Root pytest fixtures for IssuePipeVialuVidivVfmacVfdiv.

The single fixture registration point creates one real native DUT per test,
registers it with Toffee before any execution, and always finishes it on both
the normal and the exception path.
"""

import os

import pytest

import toffee as _toffee

try:
    from toffee import toffee_register_dut
except ImportError:
    def toffee_register_dut(dut):
        """Best-effort registration for Toffee builds without the helper."""
        for name in ("toffee_register_dut", "register_dut", "registerDUT"):
            helper = getattr(_toffee, name, None)
            if callable(helper):
                return helper(dut)
        for module_name in ("dut", "utility", "utils", "runtime"):
            module = getattr(_toffee, module_name, None)
            if module is None:
                continue
            for name in ("toffee_register_dut", "register_dut", "registerDUT"):
                helper = getattr(module, name, None)
                if callable(helper):
                    return helper(dut)
        # The installed Toffee build has no global registration helper; its
        # Execution/XCommClockBackend path binds the DUT explicitly instead.
        return None

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeVialuVidivVfmacVfdiv = _ucv_load_dut_class('pipe_vialu_vidiv_vfmac_vfdiv')
from suites.backend.vec_region.testbenches.pipe_vialu_vidiv_vfmac_vfdiv.env import Env

DEFAULT_SEED = 1


def _requested_seed(request):
    """Resolve the native seed requested by RunToffee/pytest."""
    # RunToffee registers the seed as the ``toffee_ut_seed`` pytest option.
    direct = getattr(request.config.option, "toffee_ut_seed", None)
    if direct is not None:
        return int(direct)
    for option in ("--seed", "--toffee-seed", "seed"):
        try:
            value = request.config.getoption(option)
        except (ValueError, AttributeError, KeyError):
            continue
        if value is not None:
            return int(value)
    for env_name in ("TOFFEE_SEED", "UT_SEED", "UCAgent_SEED"):
        value = os.environ.get(env_name)
        if value:
            return int(value)
    return DEFAULT_SEED


@pytest.fixture
def pipe_vialu_vidiv_vfmac_vfdiv__native_dut(request):
    """Create, register and finish the real native DUT for each test case."""
    seed = _requested_seed(request)
    # The generated DutUnifiedBase for this DUT exposes no seed parameter
    # (valid prototypes are (), (int,char**), (char*), (char*,int,char**),
    # vector<string>); a bare int is rejected. Construct with no arguments and
    # keep the requested seed only as run metadata until a seed input exists.
    native = DUTIssuePipeVialuVidivVfmacVfdiv()
    native.requested_seed = seed
    # Declare the requested seed on the DUT object so the runner can bind the
    # constrained-random evidence to the same value the fixture received.  The
    # generated native wrapper exposes no seed constructor argument, so this is
    # a declared metadata value, not proof that the native argv consumed it.
    native.seed = seed
    # Declare the resolved seed to the ToffeeUT pytest plugin: it copies the
    # ``toffee_ut_seed`` user property into each case row as the declared
    # native seed, so targeted and full runs can be reconciled with the
    # requested seed.
    seed_property = ("toffee_ut_seed", seed)
    if seed_property not in request.node.user_properties:
        request.node.user_properties.append(seed_property)
    toffee_register_dut(native)
    try:
        yield native
    finally:
        native.Finish()


@pytest.fixture
def pipe_vialu_vidiv_vfmac_vfdiv__dut(pipe_vialu_vidiv_vfmac_vfdiv__native_dut):
    """Convenience alias for tests that request the native DUT directly."""
    native_dut = pipe_vialu_vidiv_vfmac_vfdiv__native_dut
    return native_dut


@pytest.fixture
async def pipe_vialu_vidiv_vfmac_vfdiv__env(pipe_vialu_vidiv_vfmac_vfdiv__native_dut):
    """Expose the transaction environment under its single Execution."""
    native_dut = pipe_vialu_vidiv_vfmac_vfdiv__native_dut
    environment = Env(native_dut)
    async with environment:
        yield environment
