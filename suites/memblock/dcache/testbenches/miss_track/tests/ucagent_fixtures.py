"""Root pytest fixture registration for MissTrack.

Each test owns one real native DUT from the current build package, registers it
with the ToffeeUT runner before driving, and releases it on normal and error
paths in the fixture finalizer. The env fixture owns one Execution/backend for
the test's clocked transaction path.
"""
from __future__ import annotations

import pytest
from toffee import Execution, RisingEdge, SamplingMonitor, XCommClockBackend

from suites.memblock.dcache.testbenches.miss_track.coverage.ucagent import MissTrackCoverage
from suites.memblock.dcache.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.dcache.testbenches.miss_track.env.ucagent import MissTrackEnv


@pytest.fixture
def uca_miss_track_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register, yield and always finish this test's native DUT."""
    DUTMissTrack = ucagent_native_class('miss_track')
    seed = request.config.getoption("toffee_ut_seed")
    uca_miss_track_dut = DUTMissTrack(*toffee_ut_sim_args(DUTMissTrack, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(uca_miss_track_dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield uca_miss_track_dut
    finally:
        uca_miss_track_dut.Finish()


@pytest.fixture
def uca_miss_track_dut(uca_miss_track_native_dut):
    """Expose the test-owned native MissTrack DUT."""
    return uca_miss_track_native_dut


@pytest.fixture
async def uca_miss_track_env(uca_miss_track_native_dut, ut_check):
    """Provide the real-DUT transaction environment with one owned Execution."""
    uca_miss_track_native_dut.InitClock("clock")
    backend = XCommClockBackend(uca_miss_track_native_dut.GetXClock())
    execution = Execution(backend)
    await execution.__aenter__()
    try:
        environment = MissTrackEnv(uca_miss_track_native_dut, MissTrackCoverage(), ut_check)
        await environment.reset()
        async with environment.monitor.start(execution):
            environment.attach_monitor()
            yield environment
    finally:
        await execution.__aexit__(None, None, None)
        backend.close()
