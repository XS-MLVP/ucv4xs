import pytest

from suites.memblock.dcache.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.dcache.testbenches.miss_ready_gen.env.ucagent import MissReadyGenEnv


@pytest.fixture
def uca_miss_ready_gen_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    DUTMissReadyGen = ucagent_native_class('miss_ready_gen')
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTMissReadyGen(
        *toffee_ut_sim_args(DUTMissReadyGen, f"+verilator+seed+{seed}")
    )
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def uca_miss_ready_gen_env(uca_miss_ready_gen_native_dut, ut_check):
    return MissReadyGenEnv(uca_miss_ready_gen_native_dut, ut_check)
