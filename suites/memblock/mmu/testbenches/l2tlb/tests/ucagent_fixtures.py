import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.l2tlb.env.ucagent import L2TLBEnv


@pytest.fixture(name="uca_l2tlb_native_dut")
def uca_l2tlb_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's L2TLB DUT before the environment resets it."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTL2TLB = ucagent_native_class("l2tlb", "L2TlbDut")
    dut = DUTL2TLB(*toffee_ut_sim_args(DUTL2TLB, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_l2tlb_env(uca_l2tlb_native_dut, ut_check, request):
    """Provide the public L2TLB transaction environment for one real case."""
    native_dut = uca_l2tlb_native_dut
    collect_coverage = request.node.get_closest_marker("selftest") is None
    environment = L2TLBEnv(native_dut, ut_check, coverage_enabled=collect_coverage)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
