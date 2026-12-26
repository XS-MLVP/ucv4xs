import pytest
from toffee import Execution, XCommClockBackend

from ucv.runtime import native_seed, validate_binding, validate_runtime
from suites.soc.clock_reset.testbenches.reset_gen.env import Environment, ResetDriver


@pytest.fixture
async def reset_gen(request, tmp_path, monkeypatch):
    validate_runtime()
    from suites.soc.clock_reset.dut.reset_gen import DUTResetGenDut, xsp

    validate_binding(xsp)
    monkeypatch.chdir(tmp_path)
    dut = DUTResetGenDut(xsp.StringVector(["reset_gen", native_seed()]),
                         waveform_filename="", coverage_filename="")
    try:
        if request.config.getoption("toffee_output", default=None):
            request.getfixturevalue("toffee_register_dut")(dut)
        dut.InitClock("clock")
        backend = XCommClockBackend(dut.GetXClock())
        try:
            async with Execution(backend), ResetDriver(dut) as driver:
                yield Environment(driver)
        finally:
            backend.close()
    finally:
        dut.Finish()
