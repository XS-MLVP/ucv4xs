import pytest
from toffee import Execution, XCommClockBackend

from ucv.runtime import native_seed, validate_binding, validate_runtime
from suites.backend.ctrl.testbenches.h_perf_counter.env import Environment, Driver


@pytest.fixture
async def h_perf_counter(request, tmp_path, monkeypatch):
    validate_runtime()
    from suites.backend.ctrl.dut.h_perf_counter import DUTHPerfCounterDut, xsp

    validate_binding(xsp)
    monkeypatch.chdir(tmp_path)
    dut = DUTHPerfCounterDut(
        xsp.StringVector(["h_perf_counter", native_seed()]), waveform_filename="", coverage_filename=""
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
