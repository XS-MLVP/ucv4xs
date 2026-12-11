"""Register per-test native environments and reference models for L2Slice."""

import os

import pytest
import pytest_asyncio


@pytest.fixture
def l2_slice0_pipeline_reference_model():
    """Use the production checker model with a fresh input history for each test."""
    from suites.soc.mbist.testbenches.l2_slice0_pipeline.model import LeafModel

    return LeafModel()


@pytest.fixture
def l2_slice0_pipeline_native_dut(toffee_register_dut, tmp_path):
    """Provide a fresh, reset instance of the registered Verilator package."""
    from suites.soc.mbist.dut.l2_slice0_pipeline import DUTL2SliceDut

    seed = int(os.environ.get("UCV_SEED", "1"))
    dut = DUTL2SliceDut([f"+verilator+seed+{seed}"])
    dut.dut.SetWaveform(str(tmp_path / "l2_slice0_pipeline.fst"))
    try:
        toffee_register_dut(dut)
        dut.InitClock("clock")

        # Bootstrap with idle leaf inputs and reset asserted. The transaction
        # environment owns clock advancement once it receives this instance.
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
        ):
            pin.ImmSet(0)

        dut.clock.ImmSet(0)
        dut.reset.ImmSet(0)
        dut.RefreshComb()
        dut.reset.ImmSet(1)
        dut.Step(1)
        # Step ends at a rising phase in this Picker package. Let XClock
        # reach the following fall so its phase agrees with the physical pin.
        dut.GetXClock().StepHalf()
        if dut.clock.value != 0:
            raise RuntimeError("native bootstrap did not end at a falling clock phase")
        dut.reset.ImmSet(0)
        dut.RefreshComb()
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
    async with open_environment(l2_slice0_pipeline_native_dut, variant=node.nodeid, capture=capture) as environment:
        yield environment
        report = getattr(node, "_l2_call_report", None)
        # A comparison failure already identifies the primary bad observation.
        # Always unwind Execution/Backend and surface independent cleanup errors.
        if report is None or report.passed:
            await environment.finish()
