"""Register the native Slice_3 DUT fixture for this test suite."""

from __future__ import annotations

import os

import pytest



@pytest.fixture(scope="session")
def slice3_functional_coverage():
    """Keep one captured formal coverage registry per pytest worker."""
    from suites.cache.l2.testbenches.slice3.coverage import instantiate_coverage
    return instantiate_coverage("slice3")


@pytest.fixture
def slice3_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's DUT before the environment resets it."""
    from suites.cache.l2.dut.slice3 import DUTSlice_3Dut
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    dut = DUTSlice_3Dut(*toffee_ut_sim_args(DUTSlice_3Dut, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def slice3_env(slice3_native_dut, ut_check, slice3_functional_coverage):
    """Open the real transaction environment and close all resources on exit."""
    from suites.cache.l2.testbenches.slice3.env import Slice3Env
    environment = Slice3Env(
        slice3_native_dut,
        ut_check=ut_check,
        coverage=slice3_functional_coverage,
    )
    await environment.open()
    try:
        yield environment
    finally:
        await environment.close()


@pytest.fixture
def slice3_reference_model():
    """Yield an isolated independent model and clear it on every exit path."""

    from suites.cache.l2.testbenches.slice3.model import Slice3ReferenceModel
    model = Slice3ReferenceModel()
    try:
        yield model
    finally:
        model.close()
