"""Single-cycle driver for the TLB_3 request/control inputs.

TLB_3 has no ready/backpressure handshake: every rising edge accepts the valid
query lanes and control inputs directly.  The driver prepares all input pins on
the falling edge and returns after the next rising edge so the monitor can take
one immutable snapshot of every output channel in the same cycle.
"""

from __future__ import annotations

from typing import Mapping

from toffee import FallingEdge, RisingEdge


class TLB3Driver:
    """Drive one cycle of TLB_3 inputs at the falling edge of ``clock``."""

    def __init__(self, bundle, *, clock) -> None:
        self.bundle = bundle
        self.clock = clock
        self._cycles = 0

    @property
    def cycles(self) -> int:
        return self._cycles

    async def drive_cycle(self, fields: Mapping[str, int]) -> None:
        """Apply ``fields`` on the falling edge and wait for the sampling edge."""
        await FallingEdge(self.clock)
        self.bundle.inputs.drive(fields)
        await RisingEdge(self.clock)
        self._cycles += 1
