"""Native fixture bootstrap before the transaction clock takes ownership."""

from .bundle import DRIVEN_PINS, PORTS, PortBundle, idle_values


def drive_idle(bundle, owner, *, reset=False):
    """Withdraw all offers and decisions, and prevent downstream consumption."""
    bundle.write(owner, idle_values(reset=reset))


def reset_native(dut, *, initially_in_reset=True):
    """Initialize a fresh instance before the transaction clock takes ownership."""
    bundle = PortBundle(dut)
    owner = object()
    dut.InitClock(PORTS["clock"].name)
    with bundle.claim(owner, DRIVEN_PINS):
        if not initially_in_reset:
            # Sample the other startup phase under idle before the reset pulse.
            # No clock edge or transaction observes the uninitialized state.
            drive_idle(bundle, owner)
            dut.RefreshComb()
        drive_idle(bundle, owner, reset=True)
        dut.RefreshComb()
        # Hold asynchronous reset across two rising edges, then settle under idle.
        dut.Step(2)
        drive_idle(bundle, owner)
        dut.RefreshComb()
