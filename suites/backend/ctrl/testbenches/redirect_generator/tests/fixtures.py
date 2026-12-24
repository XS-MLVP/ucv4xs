"""Root pytest fixture registration for the RedirectGenerator UT project.

This is the single fixture registration point for the project (see
`workspace.json`: "fixtures": "conftest.py"). Every test receives its own real
native RedirectGenerator model produced by this round's BuildToffeeDUT build
(`ut_project/dut/RedirectGenerator`, class `DUTRedirectGenerator`), registered
with Toffee before any simulation advance, and finished on both the normal and
the exceptional teardown path. No Python stand-in DUT is provided here.
"""

import os

import pytest

try:  # installed Toffee build exposes no explicit registration helper
    from toffee import toffee_register_dut
except ImportError:  # pragma: no cover - compatibility with toffeeut-9a57f4fe venv
    def toffee_register_dut(dut):
        return dut

from suites.backend.ctrl.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('redirect_generator')
from suites.backend.ctrl.testbenches.redirect_generator.env import RedirectEnv, create_dut

DEFAULT_SEED = 1


def _requested_seed(request):
    """Resolve the native seed requested for this session.

    The runner may hand the requested seed to pytest through an option or an
    environment variable. When none is supplied the Toffee template default of
    seed 1 is used, so the native RNG is always seeded explicitly instead of
    depending on an implicit constructor default.
    """
    # The toffee_ut runner plugin registers `--toffee-ut-seed`; keep the older
    # aliases as fallbacks for direct `toffee run` invocations.
    for option in ("--toffee-ut-seed", "--toffee-seed", "--ut-seed", "--seed"):
        try:
            value = request.config.getoption(option)
        except (ValueError, KeyError):
            continue
        if value not in (None, ""):
            return int(value)
    for name in ("TOFFEE_SEED", "UT_SEED"):
        value = os.environ.get(name)
        if value not in (None, ""):
            return int(value)
    return DEFAULT_SEED


@pytest.fixture()
def redirect_generator__native_dut(request, record_property):
    """Create, seed, register and release one real native RedirectGenerator DUT."""
    seed = _requested_seed(request)
    # Publish the seed actually handed to the native model so the ToffeeUT
    # plugin records it as the case's declared native seed (the plugin reads
    # the pytest user property "toffee_ut_seed", not a DUT attribute).
    record_property("toffee_ut_seed", seed)
    # Apply the requested seed to the native model before it is constructed;
    # the generated wrapper exposes no seed parameter of its own.
    xsp.XSeed(seed)
    dut = create_dut()
    dut.declared_native_seed = seed
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture()
async def redirect_generator__env(redirect_generator__native_dut):
    """Enter the single Execution-managed transaction environment.

    Teardown order is components/Execution first (the `async with` exit closes
    scoreboards, drivers and monitors, then releases the backend), and only then
    the `native_dut` fixture's `finally` closes the native model.
    """
    native_dut = redirect_generator__native_dut
    environment = RedirectEnv(native_dut)
    async with environment:
        yield environment
