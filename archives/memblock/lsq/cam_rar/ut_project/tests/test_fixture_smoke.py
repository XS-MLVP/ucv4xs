"""Fixture smoke self-test for the native LqPAddrModule DUT."""

import pytest

from dut.LqPAddrModule import DUTLqPAddrModule


@pytest.mark.selftest
def test_native_dut_fixture(native_dut):
    assert isinstance(native_dut, DUTLqPAddrModule)
    for name in (
        "clock",
        "io_wen_0", "io_wen_1", "io_wen_2",
        "io_waddr_0", "io_waddr_1", "io_waddr_2",
        "io_wdata_0", "io_wdata_1", "io_wdata_2",
        "io_releaseMdata_2",
        "io_releaseViolationMdata_0", "io_releaseViolationMdata_1",
        "io_releaseViolationMdata_2",
        "io_releaseMmask_2_0", "io_releaseMmask_2_95",
        "io_releaseViolationMmask_0_0", "io_releaseViolationMmask_2_95",
    ):
        assert hasattr(native_dut, name), f"missing native port {name}"
    native_dut.clock.Set(0)
    native_dut.Step(1)
