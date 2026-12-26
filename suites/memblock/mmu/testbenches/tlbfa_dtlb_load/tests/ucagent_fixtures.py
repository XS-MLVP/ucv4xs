import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.tlbfa_dtlb_load.env.ucagent import TLBFA1Env


@pytest.fixture
def uca_tlbfa_dtlb_load_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's DUT before the environment resets it."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTTLBFA_1 = ucagent_native_class("tlbfa_dtlb_load", "TlbfaLoadDut")
    dut = DUTTLBFA_1(*toffee_ut_sim_args(DUTTLBFA_1, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_tlbfa_dtlb_load_env(uca_tlbfa_dtlb_load_native_dut, ut_check):
    """Provide the TLBFA_1 transaction environment inside one Execution."""
    native_dut = uca_tlbfa_dtlb_load_native_dut
    environment = TLBFA1Env(native_dut, ut_check=ut_check)
    try:
        async with environment:
            yield environment
    finally:
        environment.close()
