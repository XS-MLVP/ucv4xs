"""Project-wide fixtures for the DummyDPICWrapper_PhyFpRegState UT.

The root conftest is the single fixture registration point. Every test gets its
own real native DUT; the DUT is registered with the Toffee runner before use
and finished on both normal and exceptional teardown paths.
"""

import pytest

import suites.backend.fp_region.testbenches.dummy_dpic_wrapper.coverage as coverage_model
from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTDummyDPICWrapper_PhyFpRegState = _ucv_load_dut_class('dummy_dpic_wrapper')
from suites.backend.fp_region.testbenches.dummy_dpic_wrapper.env.environment import PhyFpRegEnvironment
from toffee._pytest_plugin import toffee_register_dut


@pytest.fixture()
def dummy_dpic_wrapper__native_dut(toffee_register_dut, request):
    """Create, seed, register and finish one real native DUT per test."""
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTDummyDPICWrapper_PhyFpRegState([f"+verilator+seed+{seed}"])
    request.node.user_properties.append(("toffee_ut_seed", seed))
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture()
async def dummy_dpic_wrapper__env(dummy_dpic_wrapper__native_dut):
    """Open the transaction environment for one test (single Execution owner).

    The formal functional-coverage model is built here so non-selftest cases
    populate the run's functional-coverage JSON with observable edge classes.
    DPI-boundary outcomes stay gaps (no DIFFTEST call body / endpoint recorder).
    """

    native_dut = dummy_dpic_wrapper__native_dut
    model = coverage_model.build_coverage_model(prefix="dut", capture=True)
    async with PhyFpRegEnvironment(native_dut, coverage_model=model) as environment:
        yield environment
