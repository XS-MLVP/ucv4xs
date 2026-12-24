import pytest


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_dut_fixture(vf_reg_file__dut):
    dut = vf_reg_file__dut
    assert type(dut).__name__ == "DUTVfRegFile"
    assert dut.GetSimulator() == "verilator"
    dut.Step(1)
