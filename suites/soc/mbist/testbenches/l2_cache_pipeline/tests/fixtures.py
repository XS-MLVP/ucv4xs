"""Root pytest registration for the L2Cache pipeline harness and oracle."""

import os

import pytest


@pytest.fixture
def l2_cache_pipeline_startup_reset(request):
    """Opt in to a specified reset level before the first stable boundary."""
    return getattr(request, "param", None)


@pytest.fixture(scope="function")
def l2_cache_pipeline_native_dut(request, toffee_register_dut, l2_cache_pipeline_startup_reset):
    """Yield a fresh DUT with ordinary reset or the leaf startup setup."""
    from suites.soc.mbist.dut.l2_cache_pipeline import DUTL2CacheDut

    seed = int(os.environ.get("UCV_SEED", os.environ.get("TOFFEE_UT_SEED", "1")))
    if not 1 <= seed <= 2_147_483_647:
        raise ValueError("TOFFEE_UT_SEED must be in [1, 2147483647]")
    args = ["l2_cache_pipeline", f"+verilator+seed+{seed}"]
    if l2_cache_pipeline_startup_reset is not None:
        # Give the low-first control a discriminating simulator initial state.
        args.append("+verilator+rand+reset+2")
    dut = DUTL2CacheDut(args)

    # Register cleanup before any setup that can fail. Pytest runs it after
    # dependent fixtures, including their Execution and backend teardown.
    request.addfinalizer(dut.Finish)
    toffee_register_dut(dut)
    # Publish the seed actually placed in native argv for the current case.
    request.node.user_properties.append(("toffee_ut_seed", seed))

    dut.clock.ImmSet(0)
    if l2_cache_pipeline_startup_reset is None:
        dut.reset.ImmSet(0)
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
        dut.toNextPipeline_0_ack,
        dut.toNextPipeline_0_outdata,
        dut.toNextPipeline_1_ack,
        dut.toNextPipeline_1_outdata,
        dut.toNextPipeline_2_ack,
        dut.toNextPipeline_2_outdata,
        dut.toNextPipeline_3_ack,
        dut.toNextPipeline_3_outdata,
        dut.toNextPipeline_4_ack,
        dut.toNextPipeline_4_outdata,
    ):
        pin.ImmSet(0)
    if l2_cache_pipeline_startup_reset is None:
        # Ordinary reset clears ingress. Return data has no reset branch.
        dut.RefreshComb()
        dut.reset.ImmSet(1)
        dut.RefreshComb()
        dut.reset.ImmSet(0)
        dut.RefreshComb()
    else:
        # Hand the preloaded levels to Execution for the first stable window.
        dut.reset.ImmSet(l2_cache_pipeline_startup_reset)
    dut.InitClock("clock")

    yield dut


@pytest.fixture(scope="function")
def l2_cache_pipeline_env(l2_cache_pipeline_native_dut, l2_cache_pipeline_startup_reset):
    """Yield a single-use asynchronous session factory for this fresh DUT."""
    from contextlib import asynccontextmanager

    from suites.soc.mbist.testbenches.l2_cache_pipeline.env.runtime import open_env

    opened = False
    active = 0

    @asynccontextmanager
    async def managed(*, capture=True, startup_expect=None):
        nonlocal active
        active += 1
        try:
            async with open_env(
                l2_cache_pipeline_native_dut,
                capture=capture,
                startup_reset=l2_cache_pipeline_startup_reset,
                startup_expect=startup_expect,
            ) as agent:
                yield agent
        finally:
            active -= 1

    def session(*, capture=True, startup_expect=None):
        nonlocal opened
        if opened:
            raise RuntimeError("env requires a fresh native DUT for each session")
        opened = True
        return managed(capture=capture, startup_expect=startup_expect)

    yield session
    if active:
        raise RuntimeError("env session was not closed before DUT teardown")


@pytest.fixture(scope="function")
def l2_cache_pipeline_reference_model():
    """Expose the stateless return oracle to each test without a native session."""
    from suites.soc.mbist.testbenches.l2_cache_pipeline.model import sampled_return

    return sampled_return
