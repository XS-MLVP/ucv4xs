import pytest

from suites.memblock.mmu.testbenches.wrapper.env.ucagent.coverage import build_coverage
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.wrapper.env.ucagent import TlbStorageEnv


@pytest.fixture
def uca_wrapper_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register, and always release this test's real DUT instance."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTTlbStorageWrapper = ucagent_native_class("wrapper", "TlbStorageWrapperDut")
    dut = DUTTlbStorageWrapper(
        *toffee_ut_sim_args(DUTTlbStorageWrapper, f"+verilator+seed+{seed}")
    )
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def uca_wrapper_env(request, uca_wrapper_native_dut, ut_check):
    """Provide the transaction-level environment for one real case."""
    native_dut = uca_wrapper_native_dut
    is_selftest = request.node.get_closest_marker("selftest") is not None
    return TlbStorageEnv(
        native_dut,
        coverage=None if is_selftest else build_coverage(),
        ut_check=ut_check,
    )
