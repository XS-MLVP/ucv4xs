import pytest
from toffee import Execution, XCommClockBackend

from ucv.runtime import native_seed, validate_binding, validate_runtime
from suites.backend.ctrl.testbenches.perf_events_module.env import Environment, Driver


@pytest.fixture
async def perf_events_module(request, tmp_path, monkeypatch):
    validate_runtime()
    from suites.backend.ctrl.dut.perf_events_module import DUTPerfEventsModuleDut, xsp

    validate_binding(xsp)
    monkeypatch.chdir(tmp_path)
    dut = DUTPerfEventsModuleDut(
        xsp.StringVector(["perf_events_module", native_seed()]), waveform_filename="", coverage_filename=""
    )
    try:
        if request.config.getoption("toffee_output", default=None):
            request.getfixturevalue("toffee_register_dut")(dut)
        dut.InitClock("clock")
        backend = XCommClockBackend(dut.GetXClock())
        try:
            async with Execution(backend), Driver(dut) as driver:
                yield Environment(driver)
        finally:
            backend.close()
    finally:
        dut.Finish()
