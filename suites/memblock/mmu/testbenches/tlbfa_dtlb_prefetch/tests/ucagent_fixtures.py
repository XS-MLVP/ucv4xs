"""Project-wide pytest fixtures for the TLBFA_3 ToffeeUT environment."""

import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.tlbfa_dtlb_prefetch.env.ucagent import TLBFA_3Env


@pytest.fixture(name="uca_tlbfa_dtlb_prefetch_native_dut")
def uca_tlbfa_dtlb_prefetch_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and release a fresh native DUT for every test."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTTLBFA_3 = ucagent_native_class("tlbfa_dtlb_prefetch", "TlbfaPrefetchDut")
    dut = DUTTLBFA_3(*toffee_ut_sim_args(DUTTLBFA_3, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_tlbfa_dtlb_prefetch_env(uca_tlbfa_dtlb_prefetch_native_dut, ut_check):
    """Provide a started TLBFA_3 transaction environment for one real case."""
    native_dut = uca_tlbfa_dtlb_prefetch_native_dut
    environment = TLBFA_3Env(native_dut, ut_check)
    try:
        await environment.start()
        yield environment
    finally:
        await environment.close()
