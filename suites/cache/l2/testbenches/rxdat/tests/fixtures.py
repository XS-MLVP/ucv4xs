"""Project-wide pytest fixtures for RXDAT simulation and model self-checks."""

from __future__ import annotations

import os

import pytest



@pytest.fixture
def rxdat_reference_model():
    """Provide the stateless input-to-expected callable for one test."""
    from suites.cache.l2.testbenches.rxdat.model import predict

    return predict


@pytest.fixture
def rxdat_native_dut(request, toffee_register_dut):
    """Create, register, and release one seeded RXDAT simulator per test."""
    from suites.cache.l2.dut.rxdat import DUTRxdatDut, xsp
    seed = int(request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1"))))
    argv = ["rxdat", f"+verilator+seed+{seed}"]
    if hasattr(request, "param"):
        mode = request.param
        if type(mode) is not int or mode not in (0, 1, 2):
            raise ValueError("Verilator rand reset mode must be 0, 1 or 2")
        argv.append(f"+verilator+rand+reset+{mode}")

    xsp.XSeed(seed)
    dut = DUTRxdatDut(argv)
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        if hasattr(request, "param"):
            request.node.user_properties.append(("verilator_rand_reset", mode))
        yield dut
    finally:
        try:
            dut.Finish()
        finally:
            # DUTRxdatDut.__del__ also calls Finish. Clear its native handle so
            # explicit cleanup remains exactly once, including on exceptions.
            dut.dut = None


_CALL_REPORT = pytest.StashKey()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.when == "call":
        item.stash[_CALL_REPORT] = report
    return report


@pytest.fixture
async def rxdat_env(rxdat_native_dut, request):
    """Expose transactions; release Execution before the registered simulator."""
    from suites.cache.l2.testbenches.rxdat.env import RxdatAgent

    capture_coverage = request.node.get_closest_marker("selftest") is None
    async with RxdatAgent(rxdat_native_dut, capture_coverage=capture_coverage) as agent:
        yield agent
        report = request.node.stash.get(_CALL_REPORT, None)
        if report is None or report.passed:
            agent.finish()
