"""The single MemCtrl input driver.

MemCtrl has no ready/valid back-pressure: an input is "accepted" at the clock
edge that samples it.  The driver therefore owns every input pin except
`clock` (the Execution-owned clock backend is the only advancer), drives one
complete input image, and returns the event of the edge that sampled it.

Reuse vs. custom: Toffee's `SyncDriver` supplies component lifetime, signal
ownership and single-driver arbitration.  The generic single/multi-cycle
drivers assume one packed data node plus an idle encoder; MemCtrl's inputs are
88 heterogeneous pins across ten channels, so the encoding step is explicit
here instead of pretending the pins form one data node.
"""

from __future__ import annotations

from typing import Mapping

from toffee import ClockCycles, SyncDriver, XEvent

from .bundle import PORT_SPECS, validate_export
from .transactions import MemCtrlDrive

#: Inputs the driver writes every transaction (clock is owned by the backend).
DRIVER_OWNED_NAMES = tuple(
    spec.name for spec in PORT_SPECS if spec.is_input and spec.name != "clock"
)

#: Idle image: no request, no redirect, no read, no store, no CSR switch.
#: `reset` idles low, so a reset pulse is released by the next transaction.
IDLE_VALUES = {name: 0 for name in DRIVER_OWNED_NAMES}


class DriverEncodingError(ValueError):
    """A transaction names a pin the driver does not own."""


class MemCtrlDriver(SyncDriver[MemCtrlDrive]):
    """Drive a complete MemCtrl input image for an explicit number of edges."""

    def __init__(self, dut: object, *, clock: object, name: str = "memctrl_driver") -> None:
        pins = validate_export(dut)
        self._pins = {pin: pins[pin] for pin in DRIVER_OWNED_NAMES}
        self.clock = clock
        #: The exact image that was written for the most recent transaction.
        self.last_image: Mapping[str, int] | None = None
        self.drives = 0
        self.cycles = 0
        super().__init__(self._pins.values(), name=name)

    # -- encoding ---------------------------------------------------------
    @staticmethod
    def idle_image() -> dict:
        return dict(IDLE_VALUES)

    def encode(self, drive: MemCtrlDrive) -> dict:
        unknown = sorted(set(drive.values) - set(DRIVER_OWNED_NAMES))
        if unknown:
            raise DriverEncodingError(
                "%s cannot drive unknown or non-input pin(s): %s"
                % (self.name, ", ".join(unknown))
            )
        image = self.idle_image()
        image.update({name: int(value) for name, value in drive.values.items()})
        return image

    # -- pin writes -------------------------------------------------------
    def _write(self, image: Mapping[str, int]) -> None:
        for name, value in image.items():
            self._pins[name].value = value

    def _verify(self, image: Mapping[str, int]) -> None:
        stale = [
            name for name, value in image.items()
            if int(self._pins[name].value) != int(value)
        ]
        if stale:
            raise AssertionError(
                "input pin write did not take effect for: " + ", ".join(stale)
            )

    # -- SyncDriver -------------------------------------------------------
    async def _drive_one(self, drive: MemCtrlDrive) -> XEvent:
        if drive.cycles < 1:
            raise ValueError(
                "MemCtrlDrive.cycles must advance at least one clock edge, got %r"
                % (drive.cycles,)
            )
        image = self.encode(drive)
        self._write(image)
        self._verify(image)
        try:
            event = await ClockCycles(self.clock, int(drive.cycles))
        finally:
            # Idle immediately after the sampling edge: the next cycle must not
            # silently repeat this request.
            self._write(IDLE_VALUES)
        self.last_image = image
        self.drives += 1
        self.cycles += int(drive.cycles)
        return event
