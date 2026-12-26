import pytest
from toffee import Execution

from suites.memblock.dcache.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.dcache.testbenches.duplicated_tag_array.env.ucagent import DuplicatedTagArrayEnv


@pytest.fixture
def uca_duplicated_tag_array_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    DUTDuplicatedTagArray = ucagent_native_class('duplicated_tag_array')
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTDuplicatedTagArray(*toffee_ut_sim_args(DUTDuplicatedTagArray, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_duplicated_tag_array_env(uca_duplicated_tag_array_native_dut, ut_check):
    env_obj = DuplicatedTagArrayEnv(uca_duplicated_tag_array_native_dut, ut_check=ut_check)
    try:
        async with Execution(env_obj.backend):
            yield env_obj
    finally:
        env_obj.close()
