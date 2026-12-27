"""Register SinkC's native environment and independent model fixtures."""

from __future__ import annotations

import inspect
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import patch

import pytest
from toffee import Scoreboard



_WRAPPER_PATH = Path(__file__).resolve().parents[3] / "dut" / "sink_c" / "__init__.py"


def _requested_seed(config: pytest.Config) -> int:
    import os
    seed = config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    if seed is None:
        return 1
    if type(seed) is not int or not 1 <= seed <= 2_147_483_647:
        raise ValueError(
            f"toffee_ut_seed must be an integer in [1, 2147483647], got {seed!r}"
        )
    return seed


def _verify_wrapper_source() -> None:
    from suites.cache.l2.dut.sink_c import DUTSinkCDut, libUT_SinkCDut
    source = Path(inspect.getfile(DUTSinkCDut)).resolve()
    if source != _WRAPPER_PATH.resolve(strict=True):
        raise ImportError(f"SinkC wrapper resolved to {source}, expected {_WRAPPER_PATH}")


@pytest.fixture(scope="function")
def sink_c_native_seed(request):
    """Return one effective seed for native construction and per-case stimulus."""
    return _requested_seed(request.config)


@pytest.fixture(scope="function")
def sink_c_native_dut(request, toffee_register_dut, tmp_path, sink_c_native_seed):
    """Create, register, reset, and always finish one real SinkC instance."""
    from suites.cache.l2.dut.sink_c import DUTSinkCDut, libUT_SinkCDut
    from suites.cache.l2.testbenches.sink_c.env import SinkCEnvironment, initialize_native_dut
    _verify_wrapper_source()
    argv = ["sink_c", f"+verilator+seed+{sink_c_native_seed}"]
    paths = {
        "waveform_filename": str(tmp_path / "sink_c.fst"),
        "coverage_filename": str(tmp_path / "sink_c_coverage.dat"),
    }
    is_random = request.node.get_closest_marker("random") is not None

    # Observe the SWIG constructor boundary for random cases. The spy forwards
    # the exact argv object and verifies that the requested seed reaches native code.
    native_argv = []
    if is_random:
        extension = libUT_SinkCDut._UT_SinkCDut
        native_new = extension.new_DutUnifiedBase

        def observe_new(args):
            native_argv.append(tuple(args))
            return native_new(args)

    dut = None
    try:
        if is_random:
            with patch.object(extension, "new_DutUnifiedBase", observe_new):
                dut = DUTSinkCDut(argv, **paths)
        else:
            dut = DUTSinkCDut(argv, **paths)

        toffee_register_dut(dut)
        if is_random:
            expected = [("sink_c", f"+verilator+seed+{sink_c_native_seed}")]
            assert native_argv == expected, native_argv
            print(f"SinkC fixture seed={sink_c_native_seed}; native constructor argv={native_argv[0]!r}")
        request.node.user_properties.append(("toffee_ut_seed", sink_c_native_seed))
        initialize_native_dut(dut)
        yield dut
    finally:
        if dut is not None:
            dut.Finish()


def pytest_configure(config):
    config.addinivalue_line("markers", "modelcheck: independent model and checker self-test")


_CALL_FAILURE = pytest.StashKey[BaseException]()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.when == "call" and report.failed and call.excinfo is not None:
        item.stash[_CALL_FAILURE] = call.excinfo.value
    return report


@pytest.fixture(scope="function")
async def sink_c_env(sink_c_native_dut, request):
    """Start and close Execution on the per-case runner before native Finish."""
    from suites.cache.l2.testbenches.sink_c.env import SinkCEnvironment, initialize_native_dut
    environment = SinkCEnvironment(
        sink_c_native_dut,
        observe_slot2=getattr(request, "param", False),
    )
    capture = request.node.get_closest_marker("selftest") is None
    # pytest-asyncio copies fixture ContextVars into the test and reuses the
    # original fixture context for teardown. The report supplies body errors,
    # since pytest resumes this generator without throwing them into yield.
    async with environment.session(capture=capture) as active:
        yield active
        active.record_body_failure(request.node.stash.get(_CALL_FAILURE, None))


@pytest.fixture(scope="function")
def sink_c_model_session():
    """Create an isolated, unbound instance of the production model/checker path."""
    from suites.cache.l2.testbenches.sink_c.env.checker import SinkCChecker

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


@pytest.fixture(scope="function")
async def sink_c_reference_model(sink_c_model_session):
    """Provide plan-only prepare/observe/progress with no simulator or coverage."""
    async with sink_c_model_session() as checker:
        yield checker


@pytest.fixture
def sink_c_quiet_start_dut(request, toffee_register_dut, sink_c_native_seed, tmp_path):
    """Register the alternate startup instance during pytest fixture setup."""
    from suites.cache.l2.dut.sink_c import DUTSinkCDut
    from suites.cache.l2.testbenches.sink_c.env import initialize_native_dut

    dut = DUTSinkCDut(
        ["sink_c", f"+verilator+seed+{sink_c_native_seed}"],
        waveform_filename=str(tmp_path / "startup.fst"),
        coverage_filename=str(tmp_path / "startup.dat"),
    )
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", sink_c_native_seed))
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
