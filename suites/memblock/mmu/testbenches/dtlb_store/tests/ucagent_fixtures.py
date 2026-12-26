"""Shared pytest fixtures for the TLB_2 unit-test project."""

import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.dtlb_store.env.ucagent import TLB2Env


@pytest.fixture(name="uca_dtlb_store_native_dut")
def uca_dtlb_store_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's TLB_2 DUT before the environment resets it."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTTLB_2 = ucagent_native_class("dtlb_store", "TLB_2Dut")
    dut = DUTTLB_2(*toffee_ut_sim_args(DUTTLB_2, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_dtlb_store_env(uca_dtlb_store_native_dut, ut_check, request):
    """Provide the single-Execution TLB_2 transaction environment."""
    native_dut = uca_dtlb_store_native_dut
    enabled = request.node.get_closest_marker("selftest") is None
    environment = TLB2Env(native_dut, ut_check, coverage_enabled=enabled)
    await environment.open()
    try:
        yield environment
    finally:
        await environment.close()
