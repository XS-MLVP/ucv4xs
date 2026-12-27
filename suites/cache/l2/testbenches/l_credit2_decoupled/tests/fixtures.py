"""Register isolated native, checker, and transaction fixtures."""

from __future__ import annotations

import os

import pytest
import pytest_asyncio



@pytest.fixture(scope="function")
def l_credit2_decoupled_reference_checker():
    """Own a fresh model and ledger for each offline comparison case."""
    from suites.cache.l2.testbenches.l_credit2_decoupled.checker import CreditChecker
    return CreditChecker()


_CALL_REPORT = pytest.StashKey()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if call.when == "call":
        item.stash[_CALL_REPORT] = report
    return report


@pytest.fixture(scope="function")
def l_credit2_decoupled_native_dut(request, toffee_register_dut):
    """Forward the registered seed to the actual generated constructor."""
    from suites.cache.l2.dut import l_credit2_decoupled as generated

    requested = request.config.getoption("--toffee-ut-seed", default=None)
    if requested is None:
        requested = os.environ.get("TOFFEE_UT_SEED", os.environ.get("TOFFEE_SEED", os.environ.get("UCV_SEED", "1")))
    seed = int(requested)
    if not 1 <= seed <= 2**31 - 1:
        raise ValueError(f"Verilator seed must be in [1, 2147483647], got {seed}")

    dut = generated.DUTLCredit2DecoupledDut(
        ["l_credit2_decoupled", f"+verilator+seed+{seed}"]
    )
    request.addfinalizer(dut.Finish)
    # Picker imports the DUT SWIG extension after its bundled XComm binding.
    # Restore the XComm iterator type before entering the event backend.
    binding = generated.xsp.pyxspcomm
    if type(iter(binding.XBackendHitVector())) is not binding.SwigPyIterator:
        binding._pyxspcomm.SwigPyIterator_swigregister(binding.SwigPyIterator)
    dut._toffee_native_seed = seed
    request.node.user_properties.append(("toffee_ut_seed", seed))
    toffee_register_dut(dut)
    dut.InitClock("clock")
    return dut


@pytest_asyncio.fixture
async def l_credit2_decoupled_env(request, l_credit2_decoupled_native_dut):
    """Open one per-case Execution and check completion on successful exit."""
    from suites.cache.l2.testbenches.l_credit2_decoupled.env import open_environment
    selftest = request.node.get_closest_marker("selftest") is not None
    async with open_environment(l_credit2_decoupled_native_dut, capture=not selftest) as environment:
        yield environment
        report = request.node.stash.get(_CALL_REPORT, None)
        if not selftest and (report is None or report.passed):
            environment.require_finished()
