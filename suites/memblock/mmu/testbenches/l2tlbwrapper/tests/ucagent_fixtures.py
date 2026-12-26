import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.l2tlbwrapper.env.ucagent import L2TLBWrapperEnv


@pytest.fixture(name="uca_l2tlbwrapper_native_dut")
def uca_l2tlbwrapper_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register one real DUT per case; release on normal and error paths."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTL2TLBWrapper = ucagent_native_class("l2tlbwrapper", "L2TlbWrapperDut")
    dut = DUTL2TLBWrapper(*toffee_ut_sim_args(DUTL2TLBWrapper, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_l2tlbwrapper_env(uca_l2tlbwrapper_native_dut, ut_check, request):
    """Provide the transaction environment over one reset, registered DUT."""
    native_dut = uca_l2tlbwrapper_native_dut
    capture_coverage = request.node.get_closest_marker("selftest") is None
    environment = L2TLBWrapperEnv(
        native_dut, ut_check, capture_coverage=capture_coverage
    )
    async with environment:
        await environment.reset()
        yield environment
