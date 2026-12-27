"""Root fixtures for the registered CDPPrefetcher testbench."""

import os

from contextlib import contextmanager

import pytest
import pytest_asyncio


@pytest.fixture
def cdp_prefetcher_reference_model_scope():
    """Supply a fresh input-history model with cleanup on either exit path."""
    from suites.cache.l2.testbenches.cdp_prefetcher.model import SRAMHistory

    @contextmanager
    def model_scope():
        history = SRAMHistory()
        try:
            yield history
        finally:
            history.clear()

    return model_scope


@pytest.fixture
def cdp_prefetcher_reference_model(cdp_prefetcher_reference_model_scope):
    """Own this case's SRAM answer history independently of the native fixtures."""
    with cdp_prefetcher_reference_model_scope() as history:
        yield history


@pytest.fixture
def cdp_prefetcher_seed(request):
    """Use the managed runner's requested seed, or 1 for a direct run."""
    requested_seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    native_seed = 1 if requested_seed is None else requested_seed
    if not 1 <= native_seed <= 2**31 - 1:
        raise ValueError("The Verilator seed must be a positive signed 32-bit integer")
    return native_seed


@pytest.fixture
def cdp_prefetcher_open_registered_cdp(cdp_prefetcher_seed, toffee_register_dut, record_property):
    """Create and register a fresh simulator before any clock step."""
    from suites.cache.l2.dut.cdp_prefetcher import DUTCdpPrefetcherDut

    @contextmanager
    def open_dut(startup_mode=None):
        argv = ["cdp_prefetcher", f"+verilator+seed+{cdp_prefetcher_seed}"]
        if startup_mode is not None:
            if startup_mode not in (0, 1, 2):
                raise ValueError(f"Unknown Verilator startup mode: {startup_mode}")
            argv.append(f"+verilator+rand+reset+{startup_mode}")
            record_property("startup_mode", startup_mode)
        dut = DUTCdpPrefetcherDut(argv)
        try:
            toffee_register_dut(dut)
            record_property("verilator_seed_argument", cdp_prefetcher_seed)
            record_property("toffee_ut_seed", cdp_prefetcher_seed)
            dut.InitClock("clock")
            yield dut
        finally:
            dut.Finish()

    return open_dut


@pytest.fixture
def cdp_prefetcher_registered_cdp(request, cdp_prefetcher_open_registered_cdp):
    """Own the simulator through registration and teardown."""
    with cdp_prefetcher_open_registered_cdp(startup_mode=getattr(request, "param", None)) as dut:
        yield dut


def _drive_quiet_inputs(dut):
    port = dut.GetXPort()
    for name in port.GetKeys():
        pin = port[name]
        if name != "clock" and pin.mIOType == pin.In:
            pin.value = 0


@pytest.fixture
def cdp_prefetcher_quiet_startup_cdp(cdp_prefetcher_open_registered_cdp):
    """Expose the cold-start pins before the first rising edge."""
    @contextmanager
    def open_quiet_dut(mode):
        with cdp_prefetcher_open_registered_cdp(startup_mode=mode) as dut:
            _drive_quiet_inputs(dut)
            dut.reset.AsImmWrite()
            dut.reset.value = 1
            yield dut

    return open_quiet_dut


@pytest.fixture
def cdp_prefetcher_native_dut(request, cdp_prefetcher_registered_cdp):
    """Let the trace collector see the registered instance before the first step."""
    dut = cdp_prefetcher_registered_cdp
    if getattr(request, "param", None) == "parent_pre_eval_low":
        # Settle quiet pins before the captured reset sequence without advancing time.
        assert dut.GetXClock().GetHalfTick() == 0
        ports = dut.GetXPort()
        for name in ports.GetKeys():
            pin = ports[name]
            if pin.mIOType == pin.In:
                pin.ImmSet(0)
        assert dut.clock.value == dut.reset.value == 0
        dut.RefreshComb()
        assert dut.GetXClock().GetHalfTick() == 0
        return dut
    if getattr(request, "param", None) == "parent_reset":
        # Replay includes the original parent reset edges.
        return dut
    # Start with quiet peers and functional SRAM controls. Keep the
    # post-reset sweep visible to the environment and its reset scenarios.
    _drive_quiet_inputs(dut)
    dut.reset.AsImmWrite()
    dut.reset.value = 1
    dut.Step(2)
    dut.reset.value = 0
    dut.reset.AsRiseWrite()
    return dut


@pytest_asyncio.fixture
async def cdp_prefetcher_execution(cdp_prefetcher_native_dut):
    """Own clock execution after native setup and close it before DUT teardown."""
    from toffee import Execution

    from suites.cache.l2.testbenches.cdp_prefetcher.env.backend import CDPClockBackend

    backend = CDPClockBackend(cdp_prefetcher_native_dut.GetXClock())
    try:
        # Execution owns registered components. Close them before the backend.
        async with Execution(backend) as cdp_prefetcher_execution:
            yield cdp_prefetcher_execution
    finally:
        backend.close()


_CALL_REPORT = pytest.StashKey()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.when == "call":
        item.stash[_CALL_REPORT] = report
    return report


@pytest_asyncio.fixture
async def cdp_prefetcher_env(cdp_prefetcher_native_dut, cdp_prefetcher_execution, request):
    """Attach one transaction agent to the existing native clock owner."""
    from suites.cache.l2.testbenches.cdp_prefetcher.env import CDPAgent

    scenarios = tuple(
        str(value) for marker in request.node.iter_markers("scenario") for value in marker.args
    )
    agent = CDPAgent(
        cdp_prefetcher_native_dut, scenarios=scenarios, capture=request.node.get_closest_marker("selftest") is None,
    )
    async with agent.activate(cdp_prefetcher_execution):
        yield agent
        report = request.node.stash.get(_CALL_REPORT, None)
        if report is None or report.passed:
            agent.verify_test_finished(expected_fault=request.node.get_closest_marker("envcheck") is not None)
        if report is not None and report.passed:
            agent.publish_checked_coverage()
