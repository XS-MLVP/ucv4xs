"""Register per-test StashPrefetcher hardware and model fixtures."""

import os

import pytest


@pytest.fixture
def stash_prefetcher_native_dut(toffee_register_dut, request):
    """Register the native DUT; the transaction fixture owns reset and stepping."""
    from suites.cache.l2.dut.stash_prefetcher import DUTStashPrefetcherDut

    seed = int(request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1"))))
    arguments = ["stash_prefetcher", f"+verilator+seed+{seed}"]
    dut = DUTStashPrefetcherDut(arguments)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    if request.node.get_closest_marker("random"):
        print(f"native_fixture_seed={seed}; constructor_arg={arguments[1]}")
    try:
        toffee_register_dut(dut)
        dut.InitClock("clock")

        # Dependent fixtures close Execution and Backend before this resumes.
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def stash_prefetcher_env(stash_prefetcher_native_dut, request):
    """Bind a fresh environment, isolating coverage for facility controls."""
    from suites.cache.l2.testbenches.stash_prefetcher.env import environment

    capture = request.node.get_closest_marker("selftest") is None
    async with environment(stash_prefetcher_native_dut, capture=capture) as agent:
        yield agent


@pytest.fixture
async def stash_prefetcher_reference_model():
    """Own a fresh snapshot-only leaf oracle for model controls."""
    from toffee import Scoreboard

    from suites.cache.l2.testbenches.stash_prefetcher.checker import LeafChecker
    from suites.cache.l2.testbenches.stash_prefetcher.coverage import Coverage

    async with Scoreboard("stash_prefetcher.modelcheck") as scoreboard:
        yield LeafChecker(scoreboard, Coverage(capture=False))
