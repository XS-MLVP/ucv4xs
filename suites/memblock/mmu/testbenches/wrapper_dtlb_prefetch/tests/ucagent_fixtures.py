import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.wrapper_dtlb_prefetch.env.ucagent import TlbStorageEnv


@pytest.fixture(name="uca_wrapper_dtlb_prefetch_native_dut")
def uca_wrapper_dtlb_prefetch_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's DUT before the environment resets it."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTTlbStorageWrapper_3 = ucagent_native_class("wrapper_dtlb_prefetch", "TlbStorageWrapperPrefetchDut")
    dut = DUTTlbStorageWrapper_3(*toffee_ut_sim_args(DUTTlbStorageWrapper_3, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture(name="uca_wrapper_dtlb_prefetch_env")
async def uca_wrapper_dtlb_prefetch_env(uca_wrapper_dtlb_prefetch_native_dut, ut_check):
    """Provide the single registered transaction environment for one test."""
    native_dut = uca_wrapper_dtlb_prefetch_native_dut
    environment = TlbStorageEnv(native_dut, ut_check=ut_check)
    await environment.__aenter__()
    try:
        yield environment
    finally:
        await environment.__aexit__(None, None, None)
