import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class


@pytest.mark.selftest
def test_native_dut_fixture(uca_tlbfa_native_dut):
    native_dut = uca_tlbfa_native_dut
    assert isinstance(native_dut, ucagent_native_class("tlbfa", "TlbfaDut"))
    assert type(native_dut).__module__ == ucagent_native_class("tlbfa", "TlbfaDut").__module__
