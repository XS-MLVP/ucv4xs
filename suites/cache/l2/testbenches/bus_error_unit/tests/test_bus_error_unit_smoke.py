"""Functional smoke for the repository-managed native fixture."""

from ..env.native import ReadResponse, observe_idle, read_reset_enable


def test_smoke(bus_error_native_dut):
    assert observe_idle(bus_error_native_dut) == (0, 0, 0, 0)
    assert read_reset_enable(bus_error_native_dut) == ReadResponse(
        a_ready=1, d_valid=1, opcode=1, size=3, source=7, data=0xF
    )
    assert observe_idle(bus_error_native_dut) == (0, 0, 0, 0)
