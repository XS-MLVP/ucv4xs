"""Single input-cycle driver for IssuePipeVialuVidivVfmacVfdiv.

The DUT has no ready/backpressure: one input snapshot is presented on the real
``in_*`` pins (except the execution-owned ``clock``) and accepted on the next
rising edge. ``SyncSingleCycleDriver`` already implements exactly that contract
and owns all driven signal leaves, so this subclass only fixes the name and
documentation; it must stay the only component that advances the clock.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import SyncSingleCycleDriver


class InputCycleDriver(SyncSingleCycleDriver):
    """Drive every exported input port except clock, one clock per request."""

    def __init__(self, clock: Any, bits: Any, *, idle: Mapping[str, int],
                 name: str = "dut.input_cycle") -> None:
        super().__init__(clock, bits, idle=dict(idle), name=name)
