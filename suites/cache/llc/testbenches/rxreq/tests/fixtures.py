"""Function-scoped fixtures for RXREQ native runs and model self-checks."""

from __future__ import annotations

import os

import pytest



@pytest.fixture
def rxreq_reference_model():
    """Use the input-only model, which returns a fresh answer for every call."""
    from suites.cache.llc.testbenches.rxreq.model import chi_identity

    return chi_identity


@pytest.fixture
def rxreq_model_checker():
    """Own an unbound checker and local coverage for one self-check."""
    from suites.cache.llc.testbenches.rxreq.checker import RxreqChecker

    return RxreqChecker(bank=0, capture=False)


@pytest.fixture
def rxreq_native_dut(request, toffee_register_dut):
    """Register one seeded DUT and finish it even if clock setup or a test fails."""
    from suites.cache.llc.dut.rxreq import DUTRxreqDut
    requested_seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    seed = int(os.environ.get("UCV_SEED", 1)) if requested_seed is None else requested_seed
    dut = DUTRxreqDut(["rxreq", f"+verilator+seed+{seed}"])
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        # Establish the inactive phase before registering the clock. The
        # native wrapper can power up high with randomized initialization.
        dut.clock.ImmSet(0)
        dut.InitClock("clock")
        if not dut.GetXClock().HasClockPin(dut.clock):
            raise RuntimeError("RXREQ native clock pin was not registered")
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def rxreq_startup_env(rxreq_native_dut):
    """Use the same native lifecycle with a quiescent first evaluation before reset."""
    from suites.cache.llc.testbenches.rxreq.env import open_environment

    async with open_environment(rxreq_native_dut, startup_low=True) as agent:
        yield agent


@pytest.fixture
async def rxreq_env(rxreq_native_dut, request):
    """Own one Execution, reset the leaf and release it before native Finish."""
    from suites.cache.llc.testbenches.rxreq.env import open_environment

    capture = request.node.get_closest_marker("selftest") is None
    async with open_environment(rxreq_native_dut, capture=capture) as agent:
        yield agent


@pytest.fixture
async def rxreq_isolated_env(rxreq_native_dut):
    """One fresh reset and local-only coverage reports for leaf edge diagnostics."""
    from suites.cache.llc.testbenches.rxreq.env import open_environment

    async with open_environment(rxreq_native_dut, capture=False) as agent:
        yield agent
