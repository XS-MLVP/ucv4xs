"""Synchronous cycle driver for the real SnoopUnit Picker DUT.

Toffee's ready/valid drivers do not apply here: SnoopUnit has no input-ready
port, and a request is accepted (bypass, buffer allocation, or full-buffer
drop) according to the independent buffer/dependency model in a single cycle.
The driver therefore owns the full input frame, writes all non-clock pins
immediately inside the drive window, and advances exactly one rising clock
edge per cycle.  ``ExecutionContext``/``XCommClockBackend`` remains the sole
timing owner; this class never calls ``dut.Step()`` or ``dut.RefreshComb()``.
"""

from __future__ import annotations

from toffee import CombStable, DriveStable, RisingEdge

from .bundle import INPUT_WIDTHS, SnoopUnitBundles
from .transactions import CycleFrame


class SnoopUnitCycleDriver:
    """Apply complete input frames and step the single SnoopUnit clock."""

    def __init__(self, dut, bundles: SnoopUnitBundles):
        self.dut = dut
        self.bundles = bundles
        self.clock = dut.clock
        self._configured = False

    def configure(self) -> None:
        """Set immediate writes for every non-clock input and drive a safe reset frame."""
        if self._configured:
            return
        for name in INPUT_WIDTHS:
            if name == "clock":
                continue
            self.bundles.input_pin(name).AsImmWrite()
        self.bundles.drive(CycleFrame(reset=1).to_input_values())
        self._configured = True

    def drive_frame(self, frame: CycleFrame) -> None:
        """Write every non-clock input pin from an explicit, validated frame."""
        self.bundles.drive(frame.to_input_values())

    async def begin_cycle(self) -> None:
        """Wait for the drive window after a falling edge."""
        await DriveStable(self.clock)

    async def settle(self) -> None:
        """Evaluate combinational logic with the currently driven inputs."""
        await CombStable()

    async def commit(self) -> None:
        """Advance the single rising clock edge that commits state updates."""
        await RisingEdge(self.clock)


__all__ = ["SnoopUnitCycleDriver"]
