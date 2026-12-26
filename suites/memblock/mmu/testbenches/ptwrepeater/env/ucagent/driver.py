"""Cycle-accurate input driver for PTWRepeaterNB.

The DUT has two independent ready/valid channels, five delayed-clear inputs, an
asynchronous reset and two sink ready signals that must be sampled together on
the same rising edge. The generic single-channel Toffee drivers cannot express
that coupled per-edge contract, so this driver owns the single pin writer and
uses Toffee triggers for low-phase drive and rising-edge advancement.
"""

from __future__ import annotations

from toffee import FallingEdge, RisingEdge


class PTWRepeaterDriver:
    def __init__(self, pins):
        self.pins = pins

    async def drive_for_edge(self, payload: dict) -> dict:
        """Move to the low phase and immediately drive every testbench input."""
        await FallingEdge(self.pins.clock)
        self.pins.inputs.drive(payload)
        return payload

    async def advance_edge(self) -> None:
        """Advance exactly one rising sampling edge under the active Execution."""
        await RisingEdge(self.pins.clock)
