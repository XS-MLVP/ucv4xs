"""Root pytest fixtures for the TLB_3 testbench.

This is the single fixture registration point for the project. Every test owns
its own native DUT and releases it on both normal and error exits.
"""

import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent import TLB3Env


@pytest.fixture(name="uca_dtlb_prefetch_native_dut")
def uca_dtlb_prefetch_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create and register this test's native TLB_3 DUT, then release it."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTTLB_3 = ucagent_native_class("dtlb_prefetch", "TLB_3Dut")
    dut = DUTTLB_3(*toffee_ut_sim_args(DUTTLB_3, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture(name="uca_dtlb_prefetch_env")
async def env_fixture(request, uca_dtlb_prefetch_native_dut, ut_check):
    """Provide the bound transaction environment for one real DUT case.

    Release order is Execution, Backend, then the native DUT (owned by
    ``native_dut``).  Self-check cases do not contribute formal coverage.
    """
    native_dut = uca_dtlb_prefetch_native_dut
    is_selftest = (
        request.node.get_closest_marker("selftest") is not None
        or request.node.get_closest_marker("envcheck") is not None
    )
    environment = TLB3Env(
        native_dut,
        ut_check=ut_check,
        enable_coverage=not is_selftest,
    )
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
