import pytest

from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.coverage import create_coverage
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent import PTWFilterEnv


@pytest.fixture(name="uca_ptwfilter_native_dut")
def uca_ptwfilter_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's PTWFilter DUT before the environment resets it."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTPTWFilter = ucagent_native_class("ptwfilter", "PtwFilterDut")
    dut = DUTPTWFilter(*toffee_ut_sim_args(DUTPTWFilter, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_ptwfilter_env(uca_ptwfilter_native_dut, ut_check, request):
    native_dut = uca_ptwfilter_native_dut
    selftest = request.node.get_closest_marker("selftest") is not None
    scope = "PTWFilter.selftest" if selftest else "PTWFilter"
    environment = PTWFilterEnv(
        native_dut,
        ut_check=ut_check,
        coverage=create_coverage(scope, capture=not selftest),
    )
    async with environment:
        yield environment
