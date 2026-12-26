import pytest

from suites.memblock.dcache.testbenches.banked_data_array.coverage.ucagent import instantiate_groups
from suites.memblock.dcache.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.dcache.testbenches.banked_data_array.env.ucagent import BankedDataArrayEnv


@pytest.fixture(name="uca_banked_data_array_native_dut")
def uca_banked_data_array_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and release one native BankedDataArray DUT per test."""
    DUTBankedDataArray = ucagent_native_class('banked_data_array')
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTBankedDataArray(
        *toffee_ut_sim_args(DUTBankedDataArray, f"+verilator+seed+{seed}")
    )
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture(name="uca_banked_data_array_env")
def uca_banked_data_array_env(uca_banked_data_array_native_dut, ut_check, request):
    capture = request.node.get_closest_marker("selftest") is None
    groups = instantiate_groups(capture=capture)
    environment = BankedDataArrayEnv(uca_banked_data_array_native_dut, ut_check, coverage=groups)
    try:
        yield environment
    finally:
        environment.close()
