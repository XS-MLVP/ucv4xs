import pytest

from suites.memblock.mmu.testbenches.pmp.coverage import create_groups
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.pmp.env.ucagent import PMPEnv


@pytest.fixture
def uca_pmp_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's real PMP DUT before the environment resets it."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTPMP = ucagent_native_class("pmp", "PmpDut")
    dut = DUTPMP(*toffee_ut_sim_args(DUTPMP, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_pmp_env(uca_pmp_native_dut, ut_check, request):
    """Provide the public transaction environment for one real PMP case."""
    native_dut = uca_pmp_native_dut
    sampling = request.node.get_closest_marker("selftest") is None
    pmp_env = PMPEnv(
        native_dut,
        coverage=create_groups() if sampling else None,
        ut_check=ut_check,
        coverage_sampling=sampling,
    )
    await pmp_env.start()
    try:
        yield pmp_env
    finally:
        await pmp_env.close()
