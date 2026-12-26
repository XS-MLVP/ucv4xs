"""Root pytest fixtures for the BitmapCache unit test project."""

import pytest

from suites.memblock.mmu.testbenches.bitmapcache.env.ucagent.coverage import BitmapCacheCoverage
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.bitmapcache.env.ucagent import BitmapCacheEnv


_FUNCTIONAL_COVERAGE = BitmapCacheCoverage()


@pytest.fixture
def uca_bitmapcache_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register one compiled BitmapCache DUT for each test case."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTBitmapCache = ucagent_native_class("bitmapcache", "BitmapCacheDut")
    dut = DUTBitmapCache(*toffee_ut_sim_args(DUTBitmapCache, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def uca_bitmapcache_ut_seed(request):
    """Return the task seed wired into the native DUT fixture."""
    return request.config.getoption("toffee_ut_seed")


@pytest.fixture
def uca_bitmapcache_functional_coverage(request):
    """Return the shared formal coverage model for functional DUT tests only."""
    from suites.memblock.mmu.testbenches.bitmapcache.env.ucagent import refmodel

    if request.node.get_closest_marker("selftest") is not None:
        refmodel.COVERAGE = None
        return None
    refmodel.COVERAGE = _FUNCTIONAL_COVERAGE
    return _FUNCTIONAL_COVERAGE


@pytest.fixture
async def uca_bitmapcache_env(uca_bitmapcache_native_dut, ut_check, uca_bitmapcache_functional_coverage):
    """Provide the single-Execution transaction environment for one case."""
    native_dut = uca_bitmapcache_native_dut
    functional_coverage = uca_bitmapcache_functional_coverage
    environment = BitmapCacheEnv(
        native_dut, ut_check=ut_check, coverage=functional_coverage
    )
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
