"""Root pytest fixture registration for the LoadUnitS0 native DUT."""

import pytest

from dut.LoadUnitS0 import DUTLoadUnitS0

from toffee import Execution, XCommClockBackend

from checker import DutCycleChecker
from coverage import LoadUnitS0Coverage
from coverage_sampling import CoverageSampler
from env.agent import LoadUnitS0Env
from env.bundle import LoadUnitS0Bundle
from env.driver import ControlDriver, LaneDriver
from env.monitor import DutCycleMonitor


@pytest.fixture
def native_dut(request, toffee_register_dut, pytestconfig):
    """Create, register, and finish one real LoadUnitS0 DUT per test."""
    seed = int(pytestconfig.getoption("toffee_ut_seed"))
    dut = DUTLoadUnitS0([f"+verilator+seed+{seed}"])
    request.node.user_properties.append(("toffee_ut_seed", seed))
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut, request):
    """Build the LoadUnitS0 transaction environment and own its lifecycle.

    Release order: env components/Execution first, then backend, then the
    native_dut fixture finishes the DUT.  Execution is the single clock
    stepper; tests use env methods and never call Step directly.
    """
    native_dut.InitClock("clock")
    bundle = LoadUnitS0Bundle(native_dut)
    clock = native_dut.clock

    lane_drivers = {
        lane: LaneDriver(
            lane,
            clock,
            getattr(bundle.inputs, lane).valid,
            getattr(bundle.outputs.ready, lane),
            getattr(bundle.inputs, lane).bits,
        )
        for lane in ("unalign_tail", "replay", "fast_replay", "ldin")
    }
    control_driver = ControlDriver(
        clock,
        reset=bundle.inputs.reset,
        lrq_alloc_index=bundle.inputs.lrq_alloc_index,
        dcache_req_ready=bundle.inputs.dcache_req_ready,
    )
    monitor = DutCycleMonitor(clock, bundle)
    backend = XCommClockBackend(native_dut)
    # Formal functional coverage is captured only for real-DUT functional
    # (non-selftest) tests; selftests stay outside functional credit.
    coverage_sampler = None
    if request.node.get_closest_marker("selftest") is None:
        coverage_sampler = CoverageSampler(LoadUnitS0Coverage(capture=True))
    execution = Execution(
        backend,
        drivers=[*lane_drivers.values(), control_driver],
        monitors=[monitor],
    )
    try:
        async with execution as active_execution:
            checker = DutCycleChecker()
            environment = LoadUnitS0Env(
                dut=native_dut,
                bundle=bundle,
                backend=backend,
                execution=active_execution,
                lane_drivers=lane_drivers,
                control_driver=control_driver,
                monitor=monitor,
                checker=checker,
                coverage_sampler=coverage_sampler,
            )
            async with environment as active_environment:
                yield active_environment
    finally:
        backend.close()
