import pytest

from ucv.runtime import native_seed, validate_binding, validate_runtime
from suites.backend.vec_region.testbenches.get_e8_offset_in_vreg.env import Environment


@pytest.fixture
def get_e8_offset_in_vreg(request, tmp_path, monkeypatch):
    validate_runtime()
    from suites.backend.vec_region.dut.get_e8_offset_in_vreg import DUTGetE8OffsetInVregDut, xsp

    validate_binding(xsp)
    monkeypatch.chdir(tmp_path)
    dut = DUTGetE8OffsetInVregDut(
        xsp.StringVector(["get_e8_offset_in_vreg", native_seed()]), waveform_filename="", coverage_filename=""
    )
    try:
        if request.config.getoption("toffee_output", default=None):
            request.getfixturevalue("toffee_register_dut")(dut)
        yield Environment(dut)
    finally:
        dut.Finish()
