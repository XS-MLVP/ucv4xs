"""Native initialization and transaction environment for MSHRCtl."""

from .bundle import DRIVE_FIELDS, MSHRCtlBundle


def initialize_native_dut(dut):
    """Establish quiet reset history before handing time to the environment."""
    bundle = MSHRCtlBundle(dut)
    setup = object()
    bundle.claim(setup, DRIVE_FIELDS)
    try:
        # The setup phase owns time until the native clock is left low.
        dut.GetXPort().Get("clock").ImmSet(0)
        bundle.drive(setup, dict.fromkeys(DRIVE_FIELDS, 0))
        dut.InitClock("clock")
        dut.GetXClock().default_stop_on_rise(False)
        bundle.drive(setup, {"reset": 1})
        dut.Step(2)
        bundle.drive(setup, {"reset": 0})
        dut.RefreshComb()
    finally:
        bundle.release(setup)
    return bundle
