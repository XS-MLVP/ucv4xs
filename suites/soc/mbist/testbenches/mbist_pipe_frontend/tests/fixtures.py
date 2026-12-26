import pytest
from toffee import Execution, XCommClockBackend

from ucv.runtime import native_seed, validate_binding, validate_runtime
from suites.soc.mbist.testbenches.mbist_pipe_frontend.env import Environment, Driver


@pytest.fixture
async def mbist_pipe_frontend(request, tmp_path, monkeypatch):
    validate_runtime()
    from suites.soc.mbist.dut.mbist_pipe_frontend import DUTMbistPipeFrontendDut, xsp

    validate_binding(xsp)
    monkeypatch.chdir(tmp_path)
    dut = DUTMbistPipeFrontendDut(
        xsp.StringVector(["mbist_pipe_frontend", native_seed()]), waveform_filename="", coverage_filename=""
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
