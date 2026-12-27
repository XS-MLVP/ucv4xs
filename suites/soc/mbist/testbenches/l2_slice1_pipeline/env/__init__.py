"""Native startup for the L2Slice_1 verification environment."""

_IDLE_INPUTS = (
    "mbist_array",
    "mbist_all",
    "mbist_req",
    "mbist_writeen",
    "mbist_be",
    "mbist_addr",
    "mbist_indata",
    "mbist_readen",
    "mbist_addr_rd",
    "toNextPipeline_0_ack",
    "toNextPipeline_0_outdata",
    "toNextPipeline_1_ack",
    "toNextPipeline_1_outdata",
)


def reset_to_idle(dut, *, start_asserted=False):
    """Establish the fixture's idle state before an Execution takes the clock.

    Optionally settle with reset high before the usual low baseline.
    With clock low, always assert and release the
    active-high asynchronous reset at clock low. The readback register
    has no reset assignment, so this helper leaves its value unspecified.
    """
    if not dut.GetXClock().HasClockPin(dut.clock):
        dut.InitClock("clock")

    pins = (dut.clock, dut.reset, *(getattr(dut, name) for name in _IDLE_INPUTS))
    write_modes = [(pin, pin.GetWriteMode()) for pin in pins]
    try:
        for pin in pins:
            pin.AsImmWrite()
            pin.value = int(start_asserted and pin is dut.reset)
        dut.RefreshComb()

        if start_asserted:
            dut.reset.value = 0
            dut.RefreshComb()

        dut.reset.value = 1
        dut.RefreshComb()

        dut.reset.value = 0
        dut.RefreshComb()
    finally:
        for pin, mode in write_modes:
            pin.SetWriteMode(mode)
