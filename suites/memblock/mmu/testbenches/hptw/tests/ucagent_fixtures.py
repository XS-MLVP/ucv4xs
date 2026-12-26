import pytest

from toffee import XCommClockBackend

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class, ucagent_execution
from suites.memblock.mmu.testbenches.hptw.env.ucagent import HptwEnv


@pytest.fixture
def uca_hptw_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's real HPTW DUT before the environment drives it."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTHPTW = ucagent_native_class("hptw", "HptwDut")
    dut = DUTHPTW(*toffee_ut_sim_args(DUTHPTW, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_hptw_env(request, uca_hptw_native_dut, ut_check):
    """Provide the bound HPTW environment over one Execution for this case."""
    native_dut = uca_hptw_native_dut
    backend = XCommClockBackend(native_dut.GetXClock())
    environment = HptwEnv(native_dut, backend, ut_check)
    environment.coverage_enabled = request.node.get_closest_marker("selftest") is None
    try:
        async with ucagent_execution(backend, monitors=[environment.monitor]) as execution:
            environment.execution = execution
            await environment.reset()
            yield environment
    finally:
        backend.close()
