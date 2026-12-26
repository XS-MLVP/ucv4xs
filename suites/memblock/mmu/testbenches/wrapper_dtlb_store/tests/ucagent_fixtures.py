import pytest
from toffee import XCommClockBackend

from suites.memblock.mmu.testbenches.wrapper_dtlb_store.coverage import create_coverage
from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.mmu.testbenches.wrapper_dtlb_store.env.ucagent import TlbStorageEnv, make_execution


@pytest.fixture
def uca_wrapper_dtlb_store_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's DUT before the environment resets it."""
    seed = request.config.getoption("toffee_ut_seed")
    DUTTlbStorageWrapper_2 = ucagent_native_class("wrapper_dtlb_store", "TlbStorageWrapperStoreDut")
    dut = DUTTlbStorageWrapper_2(
        *toffee_ut_sim_args(DUTTlbStorageWrapper_2, f"+verilator+seed+{seed}")
    )
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_wrapper_dtlb_store_env(uca_wrapper_dtlb_store_native_dut, ut_check):
    """Provide the clocked transaction environment for one real test case."""
    native_dut = uca_wrapper_dtlb_store_native_dut
    dut = native_dut
    dut.InitClock("clock")
    backend = XCommClockBackend(dut)
    coverage = create_coverage()
    storage = TlbStorageEnv(dut, ut_check=ut_check, coverage=coverage)
    try:
        async with make_execution(backend, storage.monitor) as execution:
            storage.attach_execution(execution)
            await storage.reset()
            try:
                yield storage
            finally:
                await storage.finish()
    finally:
        backend.close()
