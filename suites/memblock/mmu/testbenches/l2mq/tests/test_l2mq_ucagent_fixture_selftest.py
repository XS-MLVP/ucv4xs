"""Self-check that the root native_dut fixture exposes the real compiled DUT."""

import pytest

from suites.memblock.mmu.testbenches.shared.env.ucagent_native import ucagent_native_class


@pytest.mark.selftest
def test_native_dut_fixture_returns_compiled_dut(uca_l2mq_native_dut):
    native_dut = uca_l2mq_native_dut
    assert type(native_dut) is ucagent_native_class("l2mq", "L2TlbMissQueueDut")
    assert type(native_dut).__module__ == ucagent_native_class("l2mq", "L2TlbMissQueueDut").__module__
    assert native_dut.GetSimulator() == "verilator"
    assert native_dut.io_in_ready.value == 1
    assert native_dut.io_out_valid.value == 0
