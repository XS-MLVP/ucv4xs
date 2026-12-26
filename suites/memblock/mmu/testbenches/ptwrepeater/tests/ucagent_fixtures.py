import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.ptwrepeater.env.ucagent import PTWRepeaterEnv


@pytest.fixture
def uca_ptwrepeater_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and always release this test's real PTWRepeaterNB DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTPTWRepeaterNB = ucagent_native_class("ptwrepeater", "PtwRepeaterNBDut")
    dut = DUTPTWRepeaterNB(*toffee_ut_sim_args(DUTPTWRepeaterNB, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_ptwrepeater_env(uca_ptwrepeater_native_dut, ut_check):
    """Provide the single active Execution and public transaction environment."""
    native_dut = uca_ptwrepeater_native_dut
    environment = PTWRepeaterEnv(native_dut, ut_check)
    async with environment.session():
        yield environment
