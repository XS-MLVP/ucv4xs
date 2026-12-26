import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.tlbfa.env.ucagent import TLBFAEnv


@pytest.fixture
def uca_tlbfa_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's native TLBFA DUT before reset or drive."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTTLBFA = ucagent_native_class("tlbfa", "TlbfaDut")
    dut = DUTTLBFA(*toffee_ut_sim_args(DUTTLBFA, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_tlbfa_env(request, uca_tlbfa_native_dut, ut_check):
    """Provide the TLBFA transaction environment for one real case."""
    native_dut = uca_tlbfa_native_dut
    record_coverage = request.node.get_closest_marker("selftest") is None
    environment = TLBFAEnv(native_dut, ut_check, record_coverage=record_coverage)
    await environment.open()
    try:
        yield environment
    finally:
        await environment.close()
