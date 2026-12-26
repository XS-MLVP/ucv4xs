import pytest
from toffee import Execution, XCommClockBackend

from suites.memblock.dcache.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.dcache.testbenches.miss_queue.env.ucagent import MissQueueEnv


@pytest.fixture(name="uca_miss_queue_native_dut")
def uca_miss_queue_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and always release this test's compiled MissQueue DUT."""
    DUTMissQueue = ucagent_native_class('miss_queue')
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTMissQueue(*toffee_ut_sim_args(DUTMissQueue, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        dut.InitClock("clock")
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture(name="uca_miss_queue_env")
async def uca_miss_queue_env(uca_miss_queue_native_dut):
    """Provide the MissQueue transaction environment under one Execution owner."""
    backend = XCommClockBackend(uca_miss_queue_native_dut)
    mq_env = MissQueueEnv(uca_miss_queue_native_dut)
    try:
        async with Execution(backend):
            try:
                await mq_env.start()
                yield mq_env
            finally:
                await mq_env.close()
    finally:
        backend.close()
