"""Fixture smoke self-test: real DUT creation, registration, reset, teardown.

Marked ``selftest`` so it is infrastructure evidence only and never counts as
functional DUT coverage. Functional scenarios arrive in later stages.
"""

import pytest

from suites.backend.fp_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeFaluFmulFdiv = _ucv_load_dut_class('pipe_falu_fmul_fdiv')


@pytest.mark.selftest
def test_dut_fixture_creates_registers_and_resets(pipe_falu_fmul_fdiv__native_dut):
    native_dut = pipe_falu_fmul_fdiv__native_dut
    dut = native_dut
    assert isinstance(dut, DUTIssuePipeFaluFmulFdiv)
    assert dut.GetXClock() is not None
    # After reset the exported pipeline state must be idle.
    assert int(dut.out_ex0_valid.value) == 0
    assert int(dut.out_robWbNext_valid.value) == 0
    assert int(dut.out_is0Resp_success.value) == 0
    assert int(dut.out_is1Resp_success.value) == 0
