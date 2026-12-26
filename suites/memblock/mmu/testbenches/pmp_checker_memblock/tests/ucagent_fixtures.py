"""Root fixture registration for the PMPChecker_9 ToffeeUT project."""

import pytest

from suites.memblock.mmu.testbenches.pmp_checker_memblock.coverage import PMPCheckerCoverage
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.pmp_checker_memblock.env.ucagent import PMPCheckerEnv


@pytest.fixture
def uca_pmp_checker_memblock_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's real PMPChecker_9 DUT before it is reset."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTPMPChecker_9 = ucagent_native_class("pmp_checker_memblock", "PmpCheckerMemblockDut")
    dut = DUTPMPChecker_9(*toffee_ut_sim_args(DUTPMPChecker_9, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_pmp_checker_memblock_env(uca_pmp_checker_memblock_native_dut, ut_check):
    """Provide the checked transaction environment for one real case."""
    native_dut = uca_pmp_checker_memblock_native_dut
    environment = PMPCheckerEnv(
        native_dut,
        ut_check=ut_check,
        coverage=PMPCheckerCoverage(),
    )
    async with environment:
        yield environment
