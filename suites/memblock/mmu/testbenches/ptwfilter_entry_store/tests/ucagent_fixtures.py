import pytest

from toffee import XCommClockBackend

from suites.memblock.mmu.testbenches.ptwfilter_entry_store.coverage import instantiate_formal
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class, ucagent_execution
from suites.memblock.mmu.testbenches.ptwfilter_entry_store.env.ucagent import PTWFilterEnv


@pytest.fixture
def uca_ptwfilter_entry_store_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's real PTWFilterEntry_2 DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTPTWFilterEntry_2 = ucagent_native_class("ptwfilter_entry_store", "PtwfilterEntryStoreDut")
    dut = DUTPTWFilterEntry_2(*toffee_ut_sim_args(DUTPTWFilterEntry_2, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_ptwfilter_entry_store_env(uca_ptwfilter_entry_store_native_dut, request):
    """Provide the single authenticated transaction environment per test."""
    native_dut = uca_ptwfilter_entry_store_native_dut
    native_dut.InitClock("clock")
    backend = XCommClockBackend(native_dut)
    selftest = request.node.get_closest_marker("selftest") is not None
    coverage = None if selftest else instantiate_formal()
    environment = PTWFilterEnv(native_dut, coverage=coverage)
    try:
        async with ucagent_execution(
            backend,
            drivers=[environment.driver],
            monitors=[environment.monitor],
        ) as execution:
            environment.attach_execution(execution)
            await environment.reset()
            yield environment
    finally:
        backend.close()
