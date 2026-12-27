"""Native IntBuffer initialization for the root pytest fixture."""

from .agent import IntBufferEnv
from .bundle import IntBufferBundle


def reset_to_idle(dut):
    """Reset the initialized native clock and leave all inputs low.

    Call before handing clock control to an Execution. The fixture binds
    the clock once, and this sequence establishes the falling-edge idle
    phase so the next rising edge is available to the first transaction.
    """
    dut.GetXClock().default_stop_on_rise(False)
    dut.clock.ImmSet(0)
    dut.auto_in_0.ImmSet(0)
    dut.reset.ImmSet(0)
    dut.RefreshComb()

    # Settle the active-high reset before advancing a full cycle.
    dut.reset.ImmSet(1)
    dut.RefreshComb()
    dut.Step(1)

    # Release reset with the clock low and settle without a rising edge.
    dut.reset.ImmSet(0)
    dut.RefreshComb()
