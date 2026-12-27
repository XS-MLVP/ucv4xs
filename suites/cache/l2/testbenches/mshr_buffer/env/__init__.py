"""Native startup for the MSHRBuffer harness."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from suites.cache.l2.dut.mshr_buffer import DUTMshrBufferDut


def reset_to_idle(dut: DUTMshrBufferDut) -> None:
    """Reset the response register and leave all request inputs idle at clock low.

    Call before handing clock and input ownership to the transaction environment.
    Slot contents have no known value until established by a write history.
    """
    clock_pin = dut.clock
    pins = (
        dut.reset,
        dut.io_r_valid,
        dut.io_r_bits_id,
        dut.io_w_0_valid,
        dut.io_w_0_bits_id,
        dut.io_w_0_bits_data_data,
        dut.io_w_0_bits_beatMask,
        dut.io_w_1_valid,
        dut.io_w_1_bits_id,
        dut.io_w_1_bits_data_data,
    )
    write_modes = [(pin, pin.GetWriteMode()) for pin in pins]
    try:
        # Keep the XClock-owned pin immediate and low when Execution takes ownership.
        clock_pin.AsImmWrite()
        clock_pin.value = 0
        for pin in pins:
            pin.AsImmWrite()
            pin.value = 0
        dut.RefreshComb()

        # Assert the active-high reset at clock low and hold across a rising edge.
        dut.reset.value = 1
        dut.RefreshComb()
        clock = dut.GetXClock()
        if not clock.HasClockPin(dut.clock):
            dut.InitClock("clock")
        clock.default_stop_on_rise(False)
        dut.Step(1)

        # XClock stops on the falling edge. Release reset before the first request.
        dut.reset.value = 0
        dut.RefreshComb()
    finally:
        for pin, mode in write_modes:
            pin.SetWriteMode(mode)
