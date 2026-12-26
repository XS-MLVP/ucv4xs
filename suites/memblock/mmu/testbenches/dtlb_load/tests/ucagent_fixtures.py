import pytest

from suites.memblock.mmu.testbenches.dtlb_load.coverage import CoverageModel
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.dtlb_load.env.ucagent import TLB1Env

_SESSION_COVERAGE = None


@pytest.fixture(name="uca_dtlb_load_native_dut")
def uca_dtlb_load_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and release this test's real TLB_1 DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTTLB_1 = ucagent_native_class("dtlb_load", "TLB_1Dut")
    dut = DUTTLB_1(*toffee_ut_sim_args(DUTTLB_1, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture(name="uca_dtlb_load_env")
async def uca_dtlb_load_env(request, uca_dtlb_load_native_dut, ut_check):
    """Provide the TLB_1 transaction environment over the compiled DUT.

    Release order: Execution (and its driver/monitor components), then the
    clock backend, then the native DUT fixture releases the DUT itself.
    Selftest cases pause managed functional sampling so their synthetic
    observations are never mixed with real DUT functional coverage.
    """
    native_dut = uca_dtlb_load_native_dut
    global _SESSION_COVERAGE
    if request.node.get_closest_marker("selftest") is not None:
        coverage = None
    else:
        if _SESSION_COVERAGE is None:
            _SESSION_COVERAGE = CoverageModel()
        coverage = _SESSION_COVERAGE
    environment = TLB1Env(native_dut, ut_check=ut_check, coverage=coverage)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
