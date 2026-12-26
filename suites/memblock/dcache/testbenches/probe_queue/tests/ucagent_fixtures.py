import pytest

from suites.memblock.dcache.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.dcache.testbenches.probe_queue.env.ucagent import ProbeQueueEnv


@pytest.fixture(name="uca_probe_queue_native_dut")
def uca_probe_queue_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own, register and release this test's real ProbeQueue DUT."""
    DUTProbeQueue = ucagent_native_class('probe_queue')
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTProbeQueue(*toffee_ut_sim_args(DUTProbeQueue, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def uca_probe_queue_env(uca_probe_queue_native_dut, ut_check):
    """Provide the ProbeQueue transaction environment for one real case."""
    environment = ProbeQueueEnv(uca_probe_queue_native_dut, ut_check)
    try:
        yield environment
    finally:
        environment.close()
