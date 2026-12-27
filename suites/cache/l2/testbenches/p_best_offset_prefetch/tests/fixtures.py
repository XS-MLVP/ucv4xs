"""Register the PBestOffsetPrefetch native, environment and model fixtures."""

from __future__ import annotations

import os

import pytest



@pytest.fixture
def p_best_offset_prefetch_native_dut(request, pytestconfig, record_property, toffee_register_dut):
    """Reset ordinary DUTs and let startup tests observe the first reset edge."""
    from suites.cache.l2.dut.p_best_offset_prefetch import DUTPBestOffsetPrefetchDut
    requested_seed = pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    seed = 1 if requested_seed is None else int(requested_seed)
    if not 1 <= seed <= 0x7FFFFFFF:
        raise ValueError("The Verilator seed must be between 1 and 2147483647")

    argv = ["p_best_offset_prefetch", f"+verilator+seed+{seed}"]
    mode = getattr(request, "param", None)
    if mode is not None:
        assert mode in (0, 1, 2)
        argv.append(f"+verilator+rand+reset+{mode}")
    dut = DUTPBestOffsetPrefetchDut(argv)
    try:
        dut.native_seed = seed
        record_property("toffee_ut_declared_native_seed", seed)
        record_property("toffee_ut_seed", seed)
        toffee_register_dut(dut)
        if mode is not None:
            yield dut
            return

        # Use idle inputs for reset. The environment owns post-reset sweep timing.
        ports = dut.GetXPort()
        for name in ports.GetKeys():
            pin = ports.Get(name)
            if pin.IsInIO():
                pin.ImmSet(0)

        dut.InitClock("clock")
        dut.reset.ImmSet(1)
        dut.Step(1)
        dut.reset.ImmSet(0)
        dut.RefreshComb()
        yield dut
    finally:
        dut.Finish()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.when == "call":
        item.prefetch_call_passed = report.passed
    return report


@pytest.fixture
async def p_best_offset_prefetch_env(p_best_offset_prefetch_native_dut, request):
    """Own Toffee components while retaining the native fixture's lifetime."""
    from suites.cache.l2.testbenches.p_best_offset_prefetch.env import PrefetchEnv

    capture = request.node.get_closest_marker("selftest") is None
    async with PrefetchEnv(p_best_offset_prefetch_native_dut, capture=capture).running() as environment:
        yield environment
        if getattr(request.node, "prefetch_call_passed", False) and not environment.finished:
            pytest.fail("PrefetchEnv.finish() must verify completion before fixture teardown")



@pytest.fixture
def p_best_offset_prefetch_address_model():
    """Provide the stateless O2 oracle without constructing a DUT."""
    from suites.cache.l2.testbenches.p_best_offset_prefetch.model import translated_request

    return translated_request


@pytest.fixture
def p_best_offset_prefetch_dft_model():
    """Own one O6 known-word history for this test and clear it on exit."""
    from suites.cache.l2.testbenches.p_best_offset_prefetch.model import DftWords

    words = DftWords()
    try:
        yield words
    finally:
        words.clear()


@pytest.fixture
def p_best_offset_prefetch_model_checker():
    """Provide a fresh unbound checker with local-only coverage and no native resources."""
    from suites.cache.l2.testbenches.p_best_offset_prefetch.checker import PrefetchChecker
    from suites.cache.l2.testbenches.p_best_offset_prefetch.coverage import FunctionalCoverage

    return PrefetchChecker(FunctionalCoverage(capture=False))
