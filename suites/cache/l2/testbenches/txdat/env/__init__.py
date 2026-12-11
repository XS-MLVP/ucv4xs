"""TXDAT native initialization and handoff to the transaction environment.

The root fixture owns the DUT and calls this initializer after registration.
After it returns, assemble one Execution around XCommClockBackend(dut.GetXClock()).
That Execution owns clock advancement. Close components/Execution and then the
backend before the root fixture releases the DUT. Apply the same reverse order
if assembly fails partway through.
"""


def initialize_native_dut(dut):
    """Bind the TXDAT clock and establish a quiescent, reset starting state."""
    dut.InitClock("clock")
    dut.io_in_valid.ImmSet(0)
    dut.io_out_ready.ImmSet(0)
    for status_valid in (
        dut.io_pipeStatusVec_1_valid,
        dut.io_pipeStatusVec_2_valid,
        dut.io_pipeStatusVec_3_valid,
        dut.io_pipeStatusVec_4_valid,
    ):
        status_valid.ImmSet(0)
    dut.reset.ImmSet(1)
    dut.Step(1)
    dut.reset.ImmSet(0)
    dut.RefreshComb()
