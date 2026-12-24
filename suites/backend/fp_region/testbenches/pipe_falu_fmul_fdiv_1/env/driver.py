"""Input driver for ``IssuePipeFaluFmulFdiv_1``.

The DUT has no ready/backpressure: an ``is0Next`` uop is accepted on any rising
edge where ``valid`` is high and the same-cycle flush does not hit it. A single
``SyncSingleCycleDriver`` owns every real input pin (except the clock driven by
the execution backend), drives one complete per-cycle input vector, waits one
rising edge, and restores the all-idle vector. No other component drives these
pins, so the pin ownership is unique.
"""

from __future__ import annotations

from toffee import SyncSingleCycleDriver

__all__ = ["IssueInputDriver"]


class IssueInputDriver(SyncSingleCycleDriver):
    """Drive the full per-cycle input vector and await one rising edge."""

    def __init__(self, clock, input_bundle, idle, name: str = "issue_input") -> None:
        self.input_bundle = input_bundle
        super().__init__(clock, input_bundle, idle=idle, name=name)

    async def cycle(self, values):
        """Drive ``values`` (a full pin->int mapping) for exactly one edge."""
        return await self.send(values)
