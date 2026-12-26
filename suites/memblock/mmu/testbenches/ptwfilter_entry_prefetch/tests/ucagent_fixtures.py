import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.ptwfilter_entry_prefetch.env.ucagent import PTWFilterEntry3Env


@pytest.fixture(name="uca_ptwfilter_entry_prefetch_native_dut")
def uca_ptwfilter_entry_prefetch_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own, register and release one real native DUT for each test."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTPTWFilterEntry_3 = ucagent_native_class("ptwfilter_entry_prefetch", "PtwfilterEntryPrefetchDut")
    dut = DUTPTWFilterEntry_3(
        *toffee_ut_sim_args(DUTPTWFilterEntry_3, f"+verilator+seed+{seed}")
    )
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_ptwfilter_entry_prefetch_env(uca_ptwfilter_entry_prefetch_native_dut, ut_check, request):
    """Provide the cycle-accurate transaction environment for one real case."""
    native_dut = uca_ptwfilter_entry_prefetch_native_dut
    is_selftest = request.node.get_closest_marker("selftest") is not None
    environment = PTWFilterEntry3Env(
        native_dut,
        check=ut_check,
        track_functional_coverage=not is_selftest,
    )
    async with environment.session():
        yield environment
