"""Root pytest fixtures for the PTWFilter_1 ToffeeUT project."""

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_dtlb.coverage import create_coverage
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent import PTWFilterEnv


@pytest.fixture(name="uca_ptwfilter_dtlb_native_dut")
def native_dut_fixture(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and release this test's real PTWFilter_1 DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTPTWFilter_1 = ucagent_native_class("ptwfilter_dtlb", "PtwFilterDtLbDut")
    dut = DUTPTWFilter_1(*toffee_ut_sim_args(DUTPTWFilter_1, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture(name="uca_ptwfilter_dtlb_env")
async def env_fixture(uca_ptwfilter_dtlb_native_dut, request, ut_check):
    """Provide the public transaction environment for one real case."""
    native_dut = uca_ptwfilter_dtlb_native_dut
    environment = PTWFilterEnv(native_dut, create_coverage(), ut_check)
    if request.node.get_closest_marker("selftest") is not None:
        environment.functional_sampling_enabled = False
    await environment.start()
    try:
        yield environment
    finally:
        await environment.aclose()
