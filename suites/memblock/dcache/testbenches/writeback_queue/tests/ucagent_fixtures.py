import pytest

from suites.memblock.dcache.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.dcache.testbenches.writeback_queue.env.ucagent import WritebackQueueEnv


@pytest.fixture(name="uca_writeback_queue_native_dut")
def _native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    DUTWritebackQueue = ucagent_native_class('writeback_queue')
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTWritebackQueue(*toffee_ut_sim_args(DUTWritebackQueue, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture(name="uca_writeback_queue_env")
def _env(request, uca_writeback_queue_native_dut):
    capture_coverage = request.node.get_closest_marker("selftest") is None
    environment = WritebackQueueEnv(uca_writeback_queue_native_dut, capture_coverage=capture_coverage)
    try:
        yield environment
    finally:
        environment.close()
