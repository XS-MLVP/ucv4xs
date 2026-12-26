"""Root pytest fixture registration for the LoadQueue project.

Every test owns one freshly constructed native LoadQueue DUT. The instance is
registered with ToffeeUT before any reset/clock advance and is always released
through Finish on both normal and exceptional exits. The shared env fixture
owns the single Execution/backend/driver/monitor chain for that instance.
"""

import pytest

from ut_project.dut.LoadQueue import DUTLoadQueue
from ut_project.env import LoadQueueEnvironment


@pytest.fixture(name="native_dut")
def native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and release one real LoadQueue DUT per test."""
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTLoadQueue(*toffee_ut_sim_args(DUTLoadQueue, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut, request, ut_check):
    """Provide the open LoadQueue environment for one real case."""
    is_selftest = request.node.get_closest_marker("selftest") is not None
    environment = LoadQueueEnvironment(
        native_dut,
        ut_check=ut_check,
        enable_formal_coverage=not is_selftest,
    )
    await environment.open()
    try:
        yield environment
    finally:
        await environment.close()
