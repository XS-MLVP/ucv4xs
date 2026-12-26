
import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.env.ucagent import PTWFilterEntryEnv


@pytest.fixture
def uca_ptwfilter_entry_itlb_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's real PTWFilterEntry DUT before any reset or drive."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTPTWFilterEntry = ucagent_native_class("ptwfilter_entry_itlb", "PtwfilterEntryItlbDut")
    dut = DUTPTWFilterEntry(*toffee_ut_sim_args(DUTPTWFilterEntry, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_ptwfilter_entry_itlb_env(uca_ptwfilter_entry_itlb_native_dut, ut_check, request):
    """Provide the bundled transaction environment for one real DUT case."""
    native_dut = uca_ptwfilter_entry_itlb_native_dut
    has_scenario = any(True for _ in request.node.iter_markers("scenario"))
    environment = PTWFilterEntryEnv(
        native_dut, ut_check, auto_compare=not has_scenario
    )
    async with environment.session():
        yield environment
