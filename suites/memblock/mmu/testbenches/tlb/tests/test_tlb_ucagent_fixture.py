import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class


@pytest.mark.selftest
def test_native_dut_fixture_returns_real_tlb(uca_tlb_native_dut):
    native_dut = uca_tlb_native_dut
    assert type(native_dut) is ucagent_native_class("tlb", "TlbDut")
    assert type(native_dut).__module__ == ucagent_native_class("tlb", "TlbDut").__module__
    assert native_dut.GetSimulator() == "verilator"
