"""pytest fixture registration for FltRegionModule Toffee unit tests."""

import pytest

from suites.backend.fp_region.testbenches.region import model as reference_model
from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTFltRegionModule = _ucv_load_dut_class('region')
from suites.backend.fp_region.testbenches.region.env import FltRegionEnv


@pytest.fixture
def region__model():
    """Independent IEEE-754 / RISC-V reference model entry (stateless)."""
    return reference_model


@pytest.fixture
def region__native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and always release this test's real native DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTFltRegionModule(*toffee_ut_sim_args(DUTFltRegionModule, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def region__env(region__native_dut, ut_check):
    """Provide the public transaction interface over one real DUT."""
    native_dut = region__native_dut
    e = FltRegionEnv(native_dut, ut_check)
    await e.start()
    try:
        yield e
    finally:
        await e.close()
