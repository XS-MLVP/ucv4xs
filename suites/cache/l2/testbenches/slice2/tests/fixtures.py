"""Root fixtures for the slice2 ToffeeUT project.

The native DUT package is produced by the registered Picker build recipe
(inputs/rtl/Slice_2.sv, top Slice_2, Verilator, mem_direct) into
ut_project/dut/slice2 and exports the Picker wrapper class DUTSlice_2Dut.
"""

from __future__ import annotations

import os

import pytest
from toffee import Agent, Execution
from suites.cache.l2.testbenches.shared.env import IndexedClockBackend as XCommClockBackend



@pytest.fixture
def slice2_reference_model():
    """Provide one fresh independent model per case and always release it."""
    from suites.cache.l2.testbenches.slice2.model import Slice2RequestModel
    model = Slice2RequestModel()
    try:
        yield model
    finally:
        model.close()


@pytest.fixture
def slice2_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's real DUT before the environment resets it."""
    from suites.cache.l2.dut.slice2 import DUTSlice_2Dut
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    dut = DUTSlice_2Dut(*toffee_ut_sim_args(DUTSlice_2Dut, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def slice2_coverage():
    """Provide a fresh functional coverage model for one native DUT case."""
    from suites.cache.l2.testbenches.slice2.coverage import Slice2FunctionalCoverage
    return Slice2FunctionalCoverage()


@pytest.fixture
async def slice2_env(slice2_native_dut, slice2_coverage, ut_check):
    """Own one shared Execution and close components, backend, then DUT."""
    from suites.cache.l2.testbenches.slice2.env import Slice2Env, Slice2PinEnv
    slice2_native_dut.InitClock("clock")
    backend = XCommClockBackend(slice2_native_dut.GetXClock())
    environment = Slice2Env(
        slice2_native_dut,
        backend,
        coverage=slice2_coverage,
        ut_check=ut_check,
    )
    try:
        async with Execution(
            backend,
            agents=[
                Agent(f"driver{i}", driver=driver)
                for i, driver in enumerate(environment.drivers)
            ],
        ) as execution:
            environment.bind(execution)
            yield environment
    finally:
        backend.close()


@pytest.fixture
async def slice2_pin_env(slice2_native_dut):
    """Own a driver-free real-DUT execution for per-cycle scenario stimulus."""
    from suites.cache.l2.testbenches.slice2.env import Slice2Env, Slice2PinEnv
    slice2_native_dut.InitClock("clock")
    async with Slice2PinEnv(slice2_native_dut) as environment:
        yield environment
