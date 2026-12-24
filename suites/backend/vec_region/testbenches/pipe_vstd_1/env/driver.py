"""Single-cycle frame driver for all IssuePipeVstd_1 input channels.

The DUT has no ``ready``: an asserted ``issue0.valid`` is accepted on the next
rising edge.  This driver owns every non-reset input leaf exactly once, writes
the full frame before each rising edge, and advances only through the Toffee
reactor (``ClockCycles``) so a running :class:`~toffee.Execution` stays the sole
timing owner.  Persistent producers reuse the same frame across cycles; the
``IssuePipeVstd_1Env`` always drives an explicit frame per edge.
"""

from __future__ import annotations

from typing import Mapping

from toffee import ClockCycles, SignalDriver
from toffee.data import Bundle, as_xdata

from .transactions import IDLE_FRAME, InputFrame


class InputFrameDriver(SignalDriver[InputFrame]):
    """Drive the complete input frame each clock and wait for one rising edge."""

    def __init__(self, clock, bundles: Mapping[str, Bundle], *, idle: InputFrame = IDLE_FRAME) -> None:
        self.clock = as_xdata(clock)
        self.bundles = dict(bundles)
        if not self.bundles:
            raise ValueError("input frame driver requires at least one input channel bundle")
        signals = [signal for bundle in self.bundles.values() for _, signal in bundle.leaves()]
        super().__init__(signals, name="issuepipe_inputs")
        self.idle = idle

    def prime(self, frame: InputFrame = IDLE_FRAME) -> None:
        """Write ``frame`` without advancing the clock (deterministic pre-state)."""

        self._drive(frame)

    def _drive(self, frame: InputFrame) -> None:
        values = frame.channel_values()
        missing = sorted(set(self.bundles) - set(values))
        if missing:
            raise KeyError(f"input frame is missing channel values: {missing}")
        for name, bundle in self.bundles.items():
            bundle.drive(values[name])

    async def send(self, frame: InputFrame):
        """Drive one frame and return the acceptance event (implicit accept)."""

        self._claim()
        self._drive(frame)
        return await ClockCycles(self.clock, 1)

    async def cycle(self, frame: InputFrame | None = None, *, count: int = 1) -> None:
        """Drive ``frame`` for ``count`` rising edges; each edge accepts one frame."""

        frame = IDLE_FRAME if frame is None else frame
        for _ in range(count):
            await self.send(frame)


async def advance(driver: InputFrameDriver, frame: InputFrame | None = None, *, count: int = 1) -> None:
    """Convenience wrapper so tests never touch the raw clock."""

    await driver.cycle(frame, count=count)
