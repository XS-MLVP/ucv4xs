"""Single-cycle input driver for LsqEnqCtrl.

One aggregate driver owns every driven leaf exactly once: all 120 exported
inputs except clock (advanced by the Toffee backend) and reset (sequenced by
`LsqEnqCtrlEnv.reset`).  Because the bundle's ownership registry rejects a
second claim on the same leaf, "one driver per input" is enforced structurally
rather than by convention.  The driver writes a complete leaf mapping each
cycle, waits the real clock edge, then restores the all-zero idle mapping.
"""

from __future__ import annotations

from toffee import Bundle, Field, SyncSingleCycleDriver

from suites.backend.ctrl.testbenches.lsq_enq_ctrl.env.bundle import EXPECTED_WIDTHS, INPUT_NAMES


CLOCK_LEAF = "clock"
RESET_LEAF = "reset"

DRIVEN_NAMES = tuple(
    name for name in INPUT_NAMES if name not in (CLOCK_LEAF, RESET_LEAF))


def build_drive_bundle(dut):
    """Bind the driven subset; every declared field keeps its frozen width."""
    fields = {
        name: Field(getattr(dut, name), width=EXPECTED_WIDTHS[name])
        for name in DRIVEN_NAMES
    }
    return Bundle.bind(dut, fields, path="env.drive")


def idle_values() -> dict:
    return {name: 0 for name in DRIVEN_NAMES}


def make_driver(dut, clock):
    """Create the unique aggregate single-cycle input driver.

    `clock` must be the backend's XClock (the Execution's owned clock
    source), not the bare `dut.clock` pin, so the driver and monitor wait on
    the same real edge as the backend.
    """
    if len(DRIVEN_NAMES) != 118:
        raise RuntimeError(
            "driven leaf count drifted: %d (expected 118 of 120 inputs)"
            % len(DRIVEN_NAMES))
    return SyncSingleCycleDriver(
        clock=clock,
        bits=build_drive_bundle(dut),
        idle=idle_values(),
        name="LsqEnqCtrl.inputs",
    )
