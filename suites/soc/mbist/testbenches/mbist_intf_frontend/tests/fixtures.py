import pytest

from ucv.runtime import native_seed, validate_binding, validate_runtime
from suites.soc.mbist.testbenches.mbist_intf_frontend.env import Environment


@pytest.fixture
def mbist_intf_frontend(request, tmp_path, monkeypatch):
    validate_runtime()
    from suites.soc.mbist.dut.mbist_intf_frontend import DUTMbistIntfFrontendDut, xsp

    validate_binding(xsp)
    monkeypatch.chdir(tmp_path)
    dut = DUTMbistIntfFrontendDut(
        xsp.StringVector(["mbist_intf_frontend", native_seed()]), waveform_filename="", coverage_filename=""
    )
    try:
        if request.config.getoption("toffee_output", default=None):
            request.getfixturevalue("toffee_register_dut")(dut)
        yield Environment(dut)
    finally:
        dut.Finish()
