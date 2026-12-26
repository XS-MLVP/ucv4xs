"""Root pytest fixture registration for the Sbuffer Toffee verification project."""

import pytest

from ut_project.dut.Sbuffer import DUTSbuffer
from ut_project.env import SbufferEnv
import ut_project.coverage  # instantiate formal captured covergroups before tests run


@pytest.fixture(name="native_dut")
def native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and always release this test's real compiled Sbuffer DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTSbuffer(*toffee_ut_sim_args(DUTSbuffer, f"+verilator+seed+{seed}"))
    try:
        dut.InitClock("clock")
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut, ut_check):
    """Provide the single-Execution Sbuffer transaction environment."""
    environment = SbufferEnv(native_dut, ut_check=ut_check)
    async with environment.session():
        yield environment
