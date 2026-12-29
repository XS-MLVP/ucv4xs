"""Pytest fixtures for the managed TXRSP testbench."""

from __future__ import annotations

import os

import pytest



_CALL_PASSED = pytest.StashKey[bool]()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.when == "call":
        item.stash[_CALL_PASSED] = report.passed
    return report


@pytest.fixture
def txrsp_native_dut(toffee_register_dut):
    """Create and register one seeded native simulator for each test."""
    from suites.cache.l2.dut.txrsp import DUTTxrspDut
    from suites.cache.l2.testbenches.txrsp.env import reset_to_idle
    seed = int(os.environ.get("TOFFEE_UT_SEED", os.environ.get("TOFFEE_SEED", os.environ.get("UCV_SEED", "1"))))
    argv = ["txrsp", f"+verilator+seed+{seed}"]
    dut = DUTTxrspDut(argv)
    try:
        # Preserve the constructor argument in the signed per-node setup capture.
        print(f"TXRSP native constructor argv={argv!r}")
        toffee_register_dut(dut)
        dut.InitClock("clock")
        reset_to_idle(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def txrsp_env(txrsp_native_dut, request):
    """Start one transaction execution after the registered native reset."""
    from suites.cache.l2.testbenches.txrsp.env.agent import TxrspAgent

    async with TxrspAgent(txrsp_native_dut) as agent:
        yield agent
        # Keep a body failure primary. Independent SDK cleanup always runs.
        if request.node.stash.get(_CALL_PASSED, True):
            agent.finish()


@pytest.fixture
def txrsp_model(request):
    """Create one stimulus-side planner and verify its ledger on successful calls."""
    from suites.cache.l2.testbenches.txrsp.model import TxrspModel

    model = TxrspModel()
    yield model
    if request.node.stash.get(_CALL_PASSED, True):
        model.finish()
