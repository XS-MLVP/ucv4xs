"""Root pytest fixtures for the verified Slice native DUT package."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from toffee import Agent, Execution
from suites.cache.l2.testbenches.shared.env import IndexedClockBackend as XCommClockBackend



@pytest.fixture
def slice0_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register, and always release one native DUT for each test."""
    from suites.cache.l2.dut.slice0 import DUTSliceDut
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    dut = DUTSliceDut(*toffee_ut_sim_args(DUTSliceDut, f"+verilator+seed+{seed}"))
    try:
        dut.InitClock("clock")
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture(name='slice0_reference_model')
def reference_model_fixture(request):
    """Provide one isolated reference-model oracle when the runtime enables it.

    The model is pure input-history bookkeeping, but clearing it in ``finally``
    makes teardown deterministic for both passing and failing tests and leaves
    no outstanding obligation visible to a later fixture consumer.
    """
    from suites.cache.l2.testbenches.slice0.env import SliceEnv, SliceReferenceModel
    model = SliceReferenceModel()
    try:
        yield model
    finally:
        model.clear()


@pytest.fixture(name='slice0_env')
async def env_fixture(slice0_native_dut, request):
    """Provide one real-port Slice environment with one execution owner.

    The native fixture owns DUT release after this fixture exits. ``Execution``
    closes drivers and the monitor first; the backend is then closed and all
    externally driven pins are returned to idle on both normal and failing
    paths.
    """
    from suites.cache.l2.testbenches.slice0.env import SliceEnv, SliceReferenceModel
    backend = XCommClockBackend(slice0_native_dut)
    environment = None
    try:
        environment = SliceEnv(
            slice0_native_dut,
            capture_coverage=request.node.get_closest_marker("selftest") is None,
        )
        async with Execution(
            backend,
            agents=[
                Agent(f"driver{i}", driver=driver)
                for i, driver in enumerate(environment.drivers)
            ] + [Agent("observer", monitors={f"port{i}": m for i, m in enumerate([environment.monitor])})],
        ):
            try:
                await environment.initialize()
                yield environment
            finally:
                await environment.shutdown()
    finally:
        if environment is not None:
            environment.release_inputs()
        backend.close()
