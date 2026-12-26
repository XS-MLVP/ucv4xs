"""Root fixture registration for the PMPChecker ToffeeUT project."""

import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent import PMPCheckerEnv


@pytest.fixture
def uca_pmp_checker_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and release this test's real compiled PMPChecker DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTPMPChecker = ucagent_native_class("pmp_checker", "PmpCheckerDut")
    dut = DUTPMPChecker(*toffee_ut_sim_args(DUTPMPChecker, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def uca_pmp_checker_env(uca_pmp_checker_native_dut, ut_check):
    """Provide the public transaction environment for one real case."""
    native_dut = uca_pmp_checker_native_dut
    return PMPCheckerEnv(native_dut, ut_check)
