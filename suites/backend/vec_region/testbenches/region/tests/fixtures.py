"""pytest fixtures for VecRegionModule Toffee UT."""

import pytest

from suites.backend.vec_region.testbenches.region import model
from suites.backend.vec_region.testbenches.region.coverage import instantiate_coverage
from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTVecRegionModule = _ucv_load_dut_class('region')
from suites.backend.vec_region.testbenches.region.env import VecRegionEnv


@pytest.fixture
def region__native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and always release this test's real VecRegionModule DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTVecRegionModule(*toffee_ut_sim_args(DUTVecRegionModule, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def region__env(region__native_dut, ut_check):
    """Provide the bound transaction environment for one real DUT case."""
    native_dut = region__native_dut
    environment = VecRegionEnv(native_dut, instantiate_coverage(), ut_check)
    try:
        yield environment
    finally:
        environment.close()


@pytest.fixture
def region__reference_model():
    """Provide the stateless independent software reference model."""
    return model
