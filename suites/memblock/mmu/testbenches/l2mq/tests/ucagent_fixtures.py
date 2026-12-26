"""Root pytest fixture registration for the L2TlbMissQueue verification project."""

import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.l2mq.env.ucagent import L2TlbMissQueueEnv


@pytest.fixture(name="uca_l2mq_native_dut")
def uca_l2mq_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own, register and reset one real compiled DUT per test."""
    seed = request.config.getoption("toffee_ut_seed", default=None)
    DUTL2TlbMissQueue = ucagent_native_class("l2mq", "L2TlbMissQueueDut")
    sim_args = []
    if seed is not None:
        sim_args.append(f"+verilator+seed+{seed}")
    dut = DUTL2TlbMissQueue(*toffee_ut_sim_args(DUTL2TlbMissQueue, *sim_args))
    try:
        toffee_register_dut(dut)
        if seed is not None:
            request.node.user_properties.append(("toffee_ut_seed", seed))
        dut.reset.value = 1
        dut.Step(2)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_l2mq_env(uca_l2mq_native_dut, ut_check):
    """Provide the public transaction interface for one real case.

    Teardown order is components/Execution, Backend, then the native DUT
    (owned by ``native_dut``): exiting the context closes Execution first and
    then the clock backend before pytest releases the DUT fixture.
    """
    native_dut = uca_l2mq_native_dut
    environment = L2TlbMissQueueEnv(native_dut, ut_check=ut_check)
    async with environment:
        yield environment
