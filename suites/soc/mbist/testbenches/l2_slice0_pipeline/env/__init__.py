"""Native fixture support and physical bindings for the L2Slice environment."""

from .bundle import (
    BindingError,
    ClaimError,
    DRIVE_PINS,
    L2SliceBundle,
    OBSERVE_PINS,
    PORTS,
    Port,
)
from .agent import L2SliceEnv, open_environment


def bootstrap_native_dut(dut) -> None:
    """Put a freshly registered DUT into idling, quiescent reset state."""
    for pin in (
        dut.mbist_array,
        dut.mbist_all,
        dut.mbist_req,
        dut.mbist_writeen,
        dut.mbist_be,
        dut.mbist_addr,
        dut.mbist_indata,
        dut.mbist_readen,
        dut.mbist_addr_rd,
        dut.toNextPipeline_0_ack,
        dut.toNextPipeline_0_outdata,
        dut.toNextPipeline_1_ack,
        dut.toNextPipeline_1_outdata,
    ):
        pin.ImmSet(0)

    dut.clock.ImmSet(0)
    dut.reset.ImmSet(0)
    dut.RefreshComb()
    dut.reset.ImmSet(1)
    dut.Step(1)
    # Picker's Step leaves the physical pin high; align XClock to falling.
    dut.GetXClock().StepHalf()
    if dut.clock.value != 0:
        raise RuntimeError("native bootstrap did not end at a falling clock phase")
    dut.reset.ImmSet(0)
    dut.RefreshComb()


__all__ = [
    "BindingError",
    "ClaimError",
    "DRIVE_PINS",
    "L2SliceBundle",
    "L2SliceEnv",
    "OBSERVE_PINS",
    "PORTS",
    "Port",
    "bootstrap_native_dut",
    "open_environment",
]
