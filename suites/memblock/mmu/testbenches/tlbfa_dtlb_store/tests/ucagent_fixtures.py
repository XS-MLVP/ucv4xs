import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.tlbfa_dtlb_store.env.ucagent import TLBFA2Env


@pytest.fixture(name="uca_tlbfa_dtlb_store_native_dut")
def uca_tlbfa_dtlb_store_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's real TLBFA_2 DUT before the environment resets it."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTTLBFA_2 = ucagent_native_class("tlbfa_dtlb_store", "TlbfaStoreDut")
    dut = DUTTLBFA_2(*toffee_ut_sim_args(DUTTLBFA_2, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture(name="uca_tlbfa_dtlb_store_env")
def uca_tlbfa_dtlb_store_env(uca_tlbfa_dtlb_store_native_dut, ut_check):
    """Provide the transaction environment for one real DUT case."""
    native_dut = uca_tlbfa_dtlb_store_native_dut
    environment = TLBFA2Env(native_dut, ut_check=ut_check)
    try:
        yield environment
    finally:
        environment.close()
