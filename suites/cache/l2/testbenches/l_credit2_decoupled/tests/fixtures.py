"""Register isolated reference and native transaction fixtures."""

import os

import pytest
import pytest_asyncio

from suites.cache.l2.testbenches.l_credit2_decoupled.checker import CreditChecker
from suites.cache.l2.testbenches.l_credit2_decoupled.env import open_environment


@pytest.fixture(scope="function")
def l_credit2_decoupled_reference_checker():
    """Own a fresh model and ledger for each offline comparison case."""
    return CreditChecker()


_CALL_REPORT = pytest.StashKey()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if call.when == "call":
        item.stash[_CALL_REPORT] = report
    return report


@pytest.fixture(scope="function")
def l_credit2_decoupled_native_dut(request, toffee_register_dut, tmp_path):
    """Forward the registered seed to the actual generated constructor."""
    from suites.cache.l2.dut import l_credit2_decoupled as generated

    requested = int(os.environ.get("UCV_SEED", "1"))
    if requested is None:
        requested = os.environ.get("TOFFEE_UT_SEED", os.environ.get("TOFFEE_SEED", "1"))
    seed = int(requested)
    if not 1 <= seed <= 2**31 - 1:
        raise ValueError(f"Verilator seed must be in [1, 2147483647], got {seed}")

    dut = generated.DUTLCredit2DecoupledDut(["l_credit2_decoupled", f"+verilator+seed+{seed}"])
    request.addfinalizer(dut.Finish)
    dut.dut.SetWaveform(str(tmp_path / "l_credit2_decoupled.fst"))
    # Picker imports the DUT SWIG extension after its bundled XComm binding.
    # They share the SWIG iterator type. Restore the XComm iterator for the
    # backend's native event vectors before entering the Execution.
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
    """Open the per-case Execution and verify completion on successful exit."""
    selftest = request.node.get_closest_marker("selftest") is not None
    async with open_environment(l_credit2_decoupled_native_dut, capture=not selftest) as environment:
        yield environment
        report = request.node.stash.get(_CALL_REPORT, None)
        if not selftest and (report is None or report.passed):
            environment.require_finished()
