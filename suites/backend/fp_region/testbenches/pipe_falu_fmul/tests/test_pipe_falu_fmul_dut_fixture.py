import pytest

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeFaluFmul = _ucv_load_dut_class('pipe_falu_fmul')


@pytest.mark.selftest
def test_native_dut_fixture_smoke(pipe_falu_fmul__dut, pipe_falu_fmul__env):
    """The fixture wires the real native DUT; time is advanced only by env."""
    dut = pipe_falu_fmul__dut
    env = pipe_falu_fmul__env
    assert isinstance(dut, DUTIssuePipeFaluFmul)
    assert dut.GetSimulator() == "verilator"
    assert dut.reset.value == 0
    assert env.bundles is not None
