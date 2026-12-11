"""Register SinkC's native environment and independent model fixtures."""

import os
from contextlib import asynccontextmanager
from unittest.mock import patch

import pytest
import pytest_asyncio
from toffee import Scoreboard

from ..env import SinkCEnvironment, initialize_native_dut
from ..checker import SinkCChecker


def native_wrapper():
    from suites.cache.l2.dut.sink_c import DUTSinkCDut, libUT_SinkCDut

    return DUTSinkCDut, libUT_SinkCDut._UT_SinkCDut

@pytest.fixture
def sink_c_native_seed():
    """One effective seed for the native constructor and per-case stimulus."""
    seed = int(os.environ.get("UCV_SEED", "1"))
    if not 1 <= seed <= 2_147_483_647:
        raise ValueError("UCV_SEED must be an integer in [1, 2147483647]")
    return seed


@pytest.fixture(scope="function")
def sink_c_native_dut(request, toffee_register_dut, tmp_path, sink_c_native_seed):
    """Create one verified native instance and release it after dependents."""
    dut_class, extension = native_wrapper()
    argv = ["sink_c", f"+verilator+seed+{sink_c_native_seed}"]
    paths = {
        "waveform_filename": str(tmp_path / "sink_c.fst"),
        "coverage_filename": str(tmp_path / "sink_c_coverage.dat"),
    }
    is_random = request.node.get_closest_marker("random") is not None
    # Observe the actual SWIG constructor boundary only for random cases.
    # The scoped spy forwards the original argument object unchanged.
    native_argv = []
    if is_random:
        native_new = extension.new_DutUnifiedBase

        def observe_new(args):
            native_argv.append(tuple(args))
            return native_new(args)

        with patch.object(extension, "new_DutUnifiedBase", observe_new):
            dut = dut_class(argv, **paths)
    else:
        dut = dut_class(argv, **paths)
    try:
        toffee_register_dut(dut)
        if is_random:
            assert native_argv == [("sink_c", f"+verilator+seed+{sink_c_native_seed}")], native_argv
            print(f"SinkC fixture seed={sink_c_native_seed}; native constructor argv={native_argv[0]!r}")
        request.node.user_properties.append(("ucv_seed", sink_c_native_seed))
        initialize_native_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def sink_c_quiet_start_dut(request, toffee_register_dut, sink_c_native_seed, tmp_path):
    """Evaluate a quiet startup cycle before the ordinary reset sequence."""
    dut_class, _ = native_wrapper()
    dut = dut_class(
        ["sink_c", f"+verilator+seed+{sink_c_native_seed}"],
        waveform_filename=str(tmp_path / "startup.fst"),
        coverage_filename=str(tmp_path / "startup.dat"),
    )
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("ucv_seed", sink_c_native_seed))
        dut.InitClock("clock")
        for pin in (dut.reset, dut.io_c_valid, dut.io_task_ready):
            pin.ImmSet(0)
        for lane in range(16):
            getattr(dut, f"io_msInfo_{lane}_valid").ImmSet(0)
        dut.Step(1)
        initialize_native_dut(dut)
        yield dut
    finally:
        dut.Finish()


_CALL_FAILURE = pytest.StashKey[BaseException]()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.when == "call" and report.failed and call.excinfo is not None:
        item.stash[_CALL_FAILURE] = call.excinfo.value
    return report


@pytest_asyncio.fixture(scope="function", loop_scope="function")
async def sink_c_env(sink_c_native_dut, request):
    """Start and close Execution on the per-case runner before native Finish."""
    environment = SinkCEnvironment(sink_c_native_dut, observe_slot2=getattr(request, "param", False))
    capture = request.node.get_closest_marker("selftest") is None
    # pytest-asyncio copies fixture ContextVars into the test and reuses the
    # original fixture context for teardown. The report supplies body errors,
    # since pytest resumes this generator without throwing them into yield.
    async with environment.session(capture=capture) as active:
        yield active
        active.record_body_failure(request.node.stash.get(_CALL_FAILURE, None))


@pytest_asyncio.fixture(scope="function", loop_scope="function")
async def sink_c_startup_env(sink_c_quiet_start_dut, request):
    async with SinkCEnvironment(sink_c_quiet_start_dut).session() as active:
        yield active
        active.record_body_failure(request.node.stash.get(_CALL_FAILURE, None))


@pytest.fixture(scope="function")
def sink_c_model_session():
    """Create an isolated, unbound instance of the production model/checker path."""
    @asynccontextmanager
    async def open_model():
        async with Scoreboard("sink_c_model") as scoreboard:
            checker = SinkCChecker(scoreboard)
            try:
                yield checker
            finally:
                # Drop outstanding obligations and history on either exit path.
                # Case completion is checked explicitly before closing the session.
                checker.cancel()
                checker.records.clear()

    return open_model


@pytest_asyncio.fixture(scope="function", loop_scope="function")
async def sink_c_reference_model(sink_c_model_session):
    """Provide plan-only prepare/observe/progress with no simulator or coverage."""
    async with sink_c_model_session() as checker:
        yield checker
