import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.wrapper_dtlb_load.env.ucagent import TlbStorageEnv


@pytest.fixture
def uca_wrapper_dtlb_load_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and release this test's own compiled DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTTlbStorageWrapper_1 = ucagent_native_class("wrapper_dtlb_load", "TlbStorageWrapperLoadDut")
    dut = DUTTlbStorageWrapper_1(
        *toffee_ut_sim_args(DUTTlbStorageWrapper_1, f"+verilator+seed+{seed}")
    )
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_wrapper_dtlb_load_env(uca_wrapper_dtlb_load_native_dut, ut_check, request):
    """Provide the public transaction environment for one real case."""
    native_dut = uca_wrapper_dtlb_load_native_dut
    sampling = request.node.get_closest_marker("selftest") is None
    environment = TlbStorageEnv(native_dut, ut_check, sample_coverage=sampling)
    await environment.open()
    try:
        yield environment
    finally:
        await environment.close()
