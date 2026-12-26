import pytest

from ucv.runtime import native_seed, validate_binding, validate_runtime
from suites.backend.vec_region.testbenches.nf_mapped_elem_idx.env import Environment


@pytest.fixture
def nf_mapped_elem_idx(request, tmp_path, monkeypatch):
    validate_runtime()
    from suites.backend.vec_region.dut.nf_mapped_elem_idx import DUTNfMappedElemIdxDut, xsp

    validate_binding(xsp)
    monkeypatch.chdir(tmp_path)
    dut = DUTNfMappedElemIdxDut(
        xsp.StringVector(["nf_mapped_elem_idx", native_seed()]), waveform_filename="", coverage_filename=""
    )
    try:
        if request.config.getoption("toffee_output", default=None):
            request.getfixturevalue("toffee_register_dut")(dut)
        yield Environment(dut)
    finally:
        dut.Finish()
