"""Root pytest fixtures for the StoreQueue ToffeeUT project.

This is the single fixture registration entry. Every test case receives its own
DUTStoreQueue instance from the native package built by BuildToffeeDUT, and the
instance is registered before simulation advances and always released in
`finally` on normal and error exit paths.
"""

import pytest

from ut_project.dut.StoreQueue import DUTStoreQueue
from ut_project.env import open_storequeue_env


@pytest.fixture(name="native_dut")
def native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and always release this test's real native DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTStoreQueue(*toffee_ut_sim_args(DUTStoreQueue, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut, ut_check):
    """Provide the transaction environment bound to one real StoreQueue DUT.

    Cleanup order is: Execution/monitor components, XCommClockBackend, then the
    native_dut fixture calls Finish().  Every path closes the backend in the
    finally block.
    """
    async with open_storequeue_env(native_dut, ut_check) as transaction_env:
        yield transaction_env
