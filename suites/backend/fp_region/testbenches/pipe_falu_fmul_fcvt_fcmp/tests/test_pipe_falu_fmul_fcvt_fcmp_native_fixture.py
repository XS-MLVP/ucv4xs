"""Native DUT fixture smoke check (harness only, not functional credit)."""

import pytest


@pytest.mark.selftest
def test_native_dut_fixture_smoke(pipe_falu_fmul_fcvt_fcmp__native_dut):
    """Create, register, reset and finish the real native DUT."""
    native_dut = pipe_falu_fmul_fcvt_fcmp__native_dut
    assert type(native_dut).__name__ == "DUTIssuePipeFaluFmulFcvtFcmp"
    native_dut.InitClock("clock")
    native_dut.reset.value = 1
    native_dut.Step(2)
    native_dut.reset.value = 0
    native_dut.Step(1)
    assert native_dut.out_is0Resp_success.value == 0
    assert native_dut.out_is1Resp_success.value == 0
