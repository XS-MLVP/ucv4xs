"""Self-check that the root fixture exposes this build's real PMPChecker_9."""

import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class


@pytest.mark.selftest
def test_native_dut_is_compiled_pmpchecker_9(uca_pmp_checker_memblock_native_dut):
    native_dut = uca_pmp_checker_memblock_native_dut
    assert type(native_dut) is ucagent_native_class("pmp_checker_memblock", "PmpCheckerMemblockDut")
    assert type(native_dut).__module__ == ucagent_native_class("pmp_checker_memblock", "PmpCheckerMemblockDut").__module__
    assert native_dut.SIMULATOR == "verilator"
