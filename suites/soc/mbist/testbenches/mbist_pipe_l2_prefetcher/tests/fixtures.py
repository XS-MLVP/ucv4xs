"""Provide per-test native and independent MBIST verification fixtures."""

import os
from contextlib import asynccontextmanager

import pytest


@pytest.fixture
def mbist_pipe_l2_prefetcher_registered_native_dut(request, toffee_register_dut):
    """Construct and register the actual package before driving pins or a clock."""
    from suites.soc.mbist.dut.mbist_pipe_l2_prefetcher import DUTMbistPipeL2PrefetcherDut

    seed = int(os.environ.get("UCV_SEED", os.environ.get("TOFFEE_UT_SEED", "1")))
    argv = ["mbist_pipe_l2_prefetcher", f"+verilator+seed+{seed}"]
    dut = DUTMbistPipeL2PrefetcherDut(argv)
    request.addfinalizer(dut.Finish)
    toffee_register_dut(dut)
    print(f"native simulator={dut.GetSimulator()} constructor argv={argv!r}")
    return dut


@pytest.fixture
def mbist_pipe_l2_prefetcher_identity_observer(mbist_pipe_l2_prefetcher_registered_native_dut):
    """Observe registered native identity without bootstrap or pin writes."""
    from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.env.monitor import MbistMonitor

    return MbistMonitor(mbist_pipe_l2_prefetcher_registered_native_dut, mbist_pipe_l2_prefetcher_registered_native_dut.clock, capture=True)


@pytest.fixture
def mbist_pipe_l2_prefetcher_native_dut(mbist_pipe_l2_prefetcher_registered_native_dut):
    """Bootstrap local reset before the transaction environment owns the clock."""
    dut = mbist_pipe_l2_prefetcher_registered_native_dut
    # Bootstrap the local active-high reset before the environment owns the clock.
    dut.InitClock("clock")
    dut.clock.ImmSet(0)
    dut.reset.ImmSet(1)
    for pin in (
        dut.mbist_array,
        dut.mbist_all,
        dut.mbist_req,
        dut.mbist_writeen,
        dut.mbist_be,
        dut.mbist_addr,
        dut.mbist_indata,
        dut.mbist_readen,
        dut.mbist_addr_rd,
    ):
        pin.ImmSet(0)
    for lane in range(17):
        getattr(dut, f"toSRAM_{lane}_rdata").ImmSet(0)
    dut.Step()
    dut.reset.ImmSet(0)
    dut.RefreshComb()

    yield dut


@pytest.fixture
def mbist_pipe_l2_prefetcher_env(mbist_pipe_l2_prefetcher_native_dut, request):
    """Own the transaction agent while the native fixture owns finalization."""
    from toffee import Agent, Execution, MemoryBackend, XPhase

    from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.env import MbistAgent

    clock = mbist_pipe_l2_prefetcher_native_dut.clock
    clock.AsImmWrite()

    def evaluate_phase(phase, _cycle):
        if phase is XPhase.RISING_STABLE:
            clock.ImmSet(1)
        elif phase is XPhase.FALLING_STABLE:
            clock.ImmSet(0)
        mbist_pipe_l2_prefetcher_native_dut.RefreshComb()

    # The native batch bridge aborts while converting COMB_STABLE results for
    # this Picker package. Schedule phases in Python and evaluate the same
    # native DUT for every phase and zero-edge sample.
    backend = MemoryBackend(clock, on_phase=evaluate_phase, on_comb=mbist_pipe_l2_prefetcher_native_dut.RefreshComb)

    @asynccontextmanager
    async def execution_factory(*, drivers, monitors):
        driver, = drivers
        monitor, = monitors
        bus = Agent("mbist", driver=driver, monitors={"rising": monitor})
        async with Execution(backend, agents=[bus]) as execution:
            yield execution

    try:
        yield MbistAgent(mbist_pipe_l2_prefetcher_native_dut, execution_factory,
                         capture=request.node.get_closest_marker("selftest") is None)
    finally:
        backend.close()


@pytest.fixture
def mbist_pipe_l2_prefetcher_facility_oracle():
    """Give each case a fresh ledger and an unbound Scoreboard-backed checker."""
    from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.checker import MbistChecker
    from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.model import StimulusLedger

    return StimulusLedger(), MbistChecker()
