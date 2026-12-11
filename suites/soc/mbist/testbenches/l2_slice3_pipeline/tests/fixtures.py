"""Register native DUT, transaction environment, and model fixtures."""

import os
from contextlib import contextmanager

import pytest


_CALL_REPORT = pytest.StashKey()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.when == "call":
        item.stash[_CALL_REPORT] = report
    return report


@contextmanager
def _native_simulator(request, toffee_register_dut, tmp_path):
    from suites.soc.mbist.dut.l2_slice3_pipeline import DUTL2Slice_3Dut

    requested_seed = int(os.environ.get("UCV_SEED", "1"))
    seed = 1 if requested_seed is None else int(requested_seed)
    argv = ["l2_slice3_pipeline", f"+verilator+seed+{seed}"]
    dut = DUTL2Slice_3Dut(argv)
    try:
        dut.dut.SetWaveform(str(tmp_path / "l2_slice3_pipeline.fst"))
        print(f"Native constructor argv: {argv!r}")
        request.node.user_properties.append(("toffee_ut_seed", seed))
        toffee_register_dut(dut)
        dut.InitClock("clock")
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def l2_slice3_pipeline_native_dut(request, toffee_register_dut, tmp_path):
    """Native bootstrap for construction and port-binding controls."""
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.env import reset_native_dut

    with _native_simulator(request, toffee_register_dut, tmp_path) as dut:
        reset_native_dut(dut)
        yield dut


@pytest.fixture
def l2_slice3_pipeline_transaction_dut(request, toffee_register_dut, tmp_path):
    """Register the DUT in pytest's synchronous setup before async execution."""
    with _native_simulator(request, toffee_register_dut, tmp_path) as dut:
        yield dut


@pytest.fixture
async def l2_slice3_pipeline_env(l2_slice3_pipeline_transaction_dut, request):
    """Use only the transaction Execution for clock and reset on this path."""
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.env.agent import SliceAgent

    selftest = request.node.get_closest_marker("selftest") is not None
    async with SliceAgent(l2_slice3_pipeline_transaction_dut, capture=not selftest) as agent:
        yield agent
        report = request.node.stash.get(_CALL_REPORT, None)
        # A failed comparison is already in the call report. Facility
        # controls explicitly verify both kinds of finish.
        if not selftest and (report is None or report.passed):
            agent.finish()


@pytest.fixture(scope="function")
def l2_slice3_pipeline_model_answer():
    """Bind declared input history and phase to each immutable expected sample."""
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.model import Expected
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.transactions import input_levels

    def answer(source, *, command, feedback, phase, reset=0, **outputs):
        return Expected(source, phase=phase, input_fields=input_levels(command, feedback, reset),
                        **outputs)

    return answer


@pytest.fixture(scope="function")
def l2_slice3_pipeline_model_checker():
    """Give each self-test a fresh, unbound checker and UID ledger."""
    from suites.soc.mbist.testbenches.l2_slice3_pipeline.checker import SliceChecker

    return SliceChecker()
