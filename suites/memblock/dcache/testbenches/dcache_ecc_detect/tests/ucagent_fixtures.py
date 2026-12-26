import pytest
from toffee import Execution, XCommClockBackend

from suites.memblock.dcache.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.dcache.testbenches.dcache_ecc_detect.env.ucagent import Environment


@pytest.fixture
def uca_dcache_ecc_detect_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    DUTDCacheEccDetect = ucagent_native_class('dcache_ecc_detect')
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTDCacheEccDetect(
        *toffee_ut_sim_args(DUTDCacheEccDetect, f"+verilator+seed+{seed}")
    )
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def uca_dcache_ecc_detect_env(uca_dcache_ecc_detect_native_dut, ut_check):
    backend = XCommClockBackend(uca_dcache_ecc_detect_native_dut)
    try:
        async with Execution(backend):
            yield Environment(uca_dcache_ecc_detect_native_dut, ut_check)
    finally:
        backend.close()
