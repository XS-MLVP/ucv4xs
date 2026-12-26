import pytest

from suites.memblock.dcache.testbenches.shared.env.ucagent_native import ucagent_native_class
@pytest.fixture
def uca_main_pipe_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and always release this test's real MainPipe DUT."""
    DUTMainPipe = ucagent_native_class('main_pipe')
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTMainPipe(*toffee_ut_sim_args(DUTMainPipe, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_main_pipe_env(uca_main_pipe_native_dut, ut_check):
    """Expose the MainPipe transaction environment bound to the real DUT."""
    from suites.memblock.dcache.testbenches.main_pipe.env.ucagent import MainPipeEnv

    environment = MainPipeEnv(uca_main_pipe_native_dut, ut_check=ut_check)
    try:
        await environment.reset()
        yield environment
    finally:
        await environment.close()
