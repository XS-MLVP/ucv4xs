import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTVfRegFile = _ucv_load_dut_class('vf_reg_file')
from suites.backend.vec_region.testbenches.vf_reg_file.env import VfRegFileEnv


@pytest.fixture
def vf_reg_file__native_dut(request, toffee_register_dut):
    seed = int(request.config.getoption("toffee_ut_seed"))
    request.node.user_properties.append(("toffee_ut_seed", seed))
    device = DUTVfRegFile(["toffee", f"+verilator+seed+{seed}"])
    device.InitClock("clock")
    toffee_register_dut(device)
    try:
        yield device
    finally:
        device.Finish()


@pytest.fixture
def vf_reg_file__dut(vf_reg_file__native_dut):
    native_dut = vf_reg_file__native_dut
    return native_dut


@pytest.fixture
async def vf_reg_file__env(vf_reg_file__native_dut):
    native_dut = vf_reg_file__native_dut
    environment = VfRegFileEnv(native_dut)
    async with environment:
        yield environment


@pytest.fixture
async def vf_reg_file__coverage_env(vf_reg_file__native_dut):
    """Environment that registers the formal functional covergroups."""

    native_dut = vf_reg_file__native_dut
    environment = VfRegFileEnv(native_dut, enable_coverage=True)
    async with environment:
        yield environment
