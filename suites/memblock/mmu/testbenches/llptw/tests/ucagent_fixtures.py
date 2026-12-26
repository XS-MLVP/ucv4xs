import pytest
from toffee import Execution, XCommClockBackend

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.llptw.env.ucagent import LLPTWEnv


@pytest.fixture
def uca_llptw_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's DUT before the environment resets it."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTLLPTW = ucagent_native_class("llptw", "LlptwDut")
    dut = DUTLLPTW(*toffee_ut_sim_args(DUTLLPTW, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_llptw_env(uca_llptw_native_dut, ut_check, request):
    """Provide the single cycle environment for one real LLPTW case.

    Cleanup order: environment components, Execution, Backend, then DUT
    (owned by ``native_dut``).  All resources are released on normal and
    exceptional paths.
    """
    native_dut = uca_llptw_native_dut
    scenarios = tuple(
        marker.args[0] for marker in request.node.iter_markers(name="scenario")
    )
    environment = LLPTWEnv(
        native_dut,
        ut_check=ut_check,
        active_scenarios=scenarios or None,
    )
    backend = XCommClockBackend(native_dut)
    execution = Execution(backend)
    await execution.__aenter__()
    try:
        environment._backend = backend
        environment._execution = execution
        yield environment
    finally:
        try:
            environment.close()
        finally:
            await execution.__aexit__(None, None, None)
            backend.close()
