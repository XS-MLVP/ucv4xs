"""Root pytest fixtures for Arbiter3_StoreStageIO."""

import pytest
from toffee import Execution, XCommClockBackend

from ut_project.dut.Arbiter3_StoreStageIO import DUTArbiter3_StoreStageIO
from ut_project.env import Arbiter3StoreStageIOEnv


@pytest.fixture
def native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register, and release this test's real compiled DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTArbiter3_StoreStageIO(*toffee_ut_sim_args(DUTArbiter3_StoreStageIO, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut, ut_check):
    """Provide the public transaction environment for one real DUT case.

    Release order: Execution/Environment, Backend, then native DUT.
    """
    backend = XCommClockBackend(native_dut)
    environment = Arbiter3StoreStageIOEnv(native_dut, ut_check=ut_check)
    try:
        async with Execution(backend):
            yield environment
    finally:
        backend.close()
