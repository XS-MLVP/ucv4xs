
import pytest

from suites.memblock.dcache.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.dcache.testbenches.dcache_ecc_detect_tag.env.ucagent import EccDetectEnv


@pytest.fixture
def uca_dcache_ecc_detect_tag_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    DUTDCacheEccDetect_160 = ucagent_native_class('dcache_ecc_detect_tag')
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTDCacheEccDetect_160(
        *toffee_ut_sim_args(DUTDCacheEccDetect_160, f"+verilator+seed+{seed}")
    )
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def uca_dcache_ecc_detect_tag_env(uca_dcache_ecc_detect_tag_native_dut, ut_check):
    return EccDetectEnv(uca_dcache_ecc_detect_tag_native_dut, ut_check)
