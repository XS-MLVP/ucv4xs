import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.l2pf.env.ucagent import L2TlbPrefetchEnv


@pytest.fixture
def uca_l2pf_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    seed = request.config.getoption("toffee_ut_seed")
    DUTL2TlbPrefetch = ucagent_native_class("l2pf", "L2TlbPrefetchDut")
    dut = DUTL2TlbPrefetch(*toffee_ut_sim_args(DUTL2TlbPrefetch, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_l2pf_env(uca_l2pf_native_dut, ut_check):
    native_dut = uca_l2pf_native_dut
    async with L2TlbPrefetchEnv(native_dut, ut_check) as environment:
        yield environment
