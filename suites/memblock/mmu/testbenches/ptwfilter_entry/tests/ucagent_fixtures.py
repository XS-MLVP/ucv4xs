"""Root pytest fixture registration for the PTWFilterEntry_1 ToffeeUT project."""

import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.ptwfilter_entry.env.ucagent import PTWFilterEntryEnv


@pytest.fixture(name="uca_ptwfilter_entry_native_dut")
def uca_ptwfilter_entry_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's real compiled DUT before the environment resets it."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTPTWFilterEntry_1 = ucagent_native_class("ptwfilter_entry", "PtwfilterEntryDut")
    dut = DUTPTWFilterEntry_1(*toffee_ut_sim_args(DUTPTWFilterEntry_1, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_ptwfilter_entry_env(uca_ptwfilter_entry_native_dut, ut_check):
    """Provide the transaction environment for one real case and clean it up."""
    native_dut = uca_ptwfilter_entry_native_dut
    environment = PTWFilterEntryEnv(native_dut, ut_check)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
