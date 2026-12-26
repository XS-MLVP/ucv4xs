"""Unique input driver for LoadUnitDataPath."""

from __future__ import annotations

from typing import Any

from toffee import ClockCycles, SyncDriver, XEvent

from transactions import CycleInput


class LoadUnitDataPathDriver(SyncDriver[CycleInput]):
    """Single owner of reset, S1 metadata and S2 response inputs.

    The clock pin is owned by the Toffee XCommClockBackend; this driver owns
    the reset channel and both input data channels through validated Bundle
    views.  Each send() drives one full cycle of inputs and awaits the next
    rising edge through ClockCycles (one Execution is the only clock advancer).
    """

    def __init__(self, channels: Any, *, clock: Any) -> None:
        self.channels = channels
        self.clock = clock
        self.current_scenario: str | None = None
        signals = (
            list(channels.reset.leaves.values())
            + list(channels.s1_meta.leaves.values())
            + list(channels.s2_response.leaves.values())
        )
        super().__init__(signals, name="LoadUnitDataPath.driver")

    async def _drive_one(self, request: CycleInput) -> XEvent:
        if not isinstance(request, CycleInput):
            raise TypeError(f"driver expects CycleInput, got {type(request).__name__}")
        self.current_scenario = request.s1_meta.scenario
        self.channels.reset.drive({"reset": int(request.reset)})
        self.channels.s1_meta.drive(request.s1_meta.drive_value())
        self.channels.s2_response.drive(request.s2_response.drive_value())
        try:
            return await ClockCycles(self.clock, 1)
        finally:
            # Return data/valid inputs to idle after the sampled edge.  Keep
            # reset unchanged so multi-cycle reset requests are not glitched.
            self.channels.s1_meta.drive({"valid": 0, "bits": request.s1_meta.drive_value()["bits"]})
            self.channels.s2_response.drive(request.s2_response.idle().drive_value())
