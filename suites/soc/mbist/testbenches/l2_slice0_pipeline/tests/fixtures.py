"""Register per-test native environments for the L2Slice DUT."""

import os

import pytest
import pytest_asyncio


@pytest.fixture(scope="function")
def l2_slice0_pipeline_reference_model():
    """Provide a fresh production model with isolated input history per test."""
    from suites.soc.mbist.testbenches.l2_slice0_pipeline.model import LeafModel

    # LeafModel owns only instance-local state and has no external resources;
    # function scope ensures teardown drops the history before the next case.
    yield LeafModel()


@pytest.fixture(scope="function")
def l2_slice0_pipeline_native_seed(request):
    """Return and declare the RunToffee seed used by the native constructor."""
    seed = int(os.environ.get("UCV_SEED", os.environ.get("TOFFEE_UT_SEED", "1")))
    request.node.user_properties.append(("toffee_ut_seed", seed))
    return seed


@pytest.fixture
def l2_slice0_pipeline_native_dut(toffee_register_dut, l2_slice0_pipeline_native_seed):
    """Provide a fresh, reset instance of the current Verilator package."""
    from suites.soc.mbist.dut.l2_slice0_pipeline import DUTL2SliceDut
    from suites.soc.mbist.testbenches.l2_slice0_pipeline.env import bootstrap_native_dut

    dut = DUTL2SliceDut([f"+verilator+seed+{l2_slice0_pipeline_native_seed}"])
    try:
        toffee_register_dut(dut)
        dut.InitClock("clock")
        bootstrap_native_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if call.when == "call":
        item._l2_call_report = report
    return report


@pytest_asyncio.fixture
async def l2_slice0_pipeline_env(l2_slice0_pipeline_native_dut, request):
    """Own one transaction environment and unwind it before native Finish."""
    from suites.soc.mbist.testbenches.l2_slice0_pipeline.env import open_environment

    node = request.node
    capture = node.get_closest_marker("selftest") is None
    async with open_environment(
        l2_slice0_pipeline_native_dut, variant=node.nodeid, capture=capture
    ) as environment:
        yield environment
        report = getattr(node, "_l2_call_report", None)
        # A comparison failure already identifies the primary bad observation.
        # Always unwind Execution/Backend and surface independent cleanup errors.
        if report is None or report.passed:
            await environment.finish()
