import pytest
from toffee import XCommClockBackend

from suites.memblock.mmu.testbenches.tlb.env.ucagent.coverage import TlbCoverage
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class, ucagent_execution
from suites.memblock.mmu.testbenches.tlb.env.ucagent import TlbEnv


@pytest.fixture(name="uca_tlb_native_dut")
def uca_tlb_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's real TLB DUT before the environment resets it."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTTLB = ucagent_native_class("tlb", "TlbDut")
    dut = DUTTLB(*toffee_ut_sim_args(DUTTLB, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_tlb_env(uca_tlb_native_dut, ut_check):
    """Provide the single TLB transaction environment and Execution owner."""
    native_dut = uca_tlb_native_dut
    coverage = TlbCoverage()
    environment = TlbEnv(native_dut, coverage=coverage, ut_check=ut_check)
    native_dut.InitClock("clock")
    backend = XCommClockBackend(native_dut.GetXClock())
    try:
        async with ucagent_execution(backend, monitors=[environment.monitor]) as execution:
            environment.attach_runtime(backend=backend, execution=execution)
            yield environment
    finally:
        backend.close()
