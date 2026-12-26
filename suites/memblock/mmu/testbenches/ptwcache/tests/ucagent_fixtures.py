import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.ptwcache.env.ucagent import PtwCacheEnv


@pytest.fixture
def uca_ptwcache_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register, and always release this test's native PtwCache DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTPtwCache = ucagent_native_class("ptwcache", "PtwCacheDut")
    dut = DUTPtwCache(*toffee_ut_sim_args(DUTPtwCache, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_ptwcache_env(uca_ptwcache_native_dut, ut_check):
    """Provide one transaction environment and release it before the DUT."""
    native_dut = uca_ptwcache_native_dut
    environment = PtwCacheEnv(native_dut, ut_check)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
