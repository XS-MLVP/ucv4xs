"""Cycle snapshot monitor for FpRFReadArbiter.

The DUT output has no ``ready`` and is sampled combinationally in the cycle it
is valid, so the monitor captures the *whole* interface at one rising edge:
every input payload leaf (what was actually driven) and every input ``ready`` /
output leaf.  The snapshot is an immutable :class:`CycleSnapshot`; the checker
consumes it without re-reading live DUT state.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toffee import RisingEdge, SamplingMonitor
from toffee.data import Bundle, BundleValue

from suites.backend.fp_region.testbenches.fp_rf_read_arbiter.transactions import PAYLOAD_FIELDS


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable same-edge view of the input payloads and observed outputs."""

    tick: int
    inputs: BundleValue
    outputs: BundleValue

    def input_fields(self, channel: str) -> dict[str, int]:
        node = self.inputs[f"in_{channel}"]
        return {field: int(node[field]) for field in PAYLOAD_FIELDS}

    def output_fields(self, channel: str) -> dict[str, int]:
        node = self.outputs[f"out_{channel}"]
        return {field: int(node[field]) for field in PAYLOAD_FIELDS}

    def input_ready(self, channel: str) -> int:
        return int(self.outputs[f"in_{channel}"]["ready"])


class FpRFReadArbiterMonitor(SamplingMonitor):
    """Capture payload inputs, input ``ready`` and all outputs at one edge."""

    def __init__(self, clock: Any, stimulus: Bundle, observe: Bundle) -> None:
        self.stimulus = stimulus
        self.observe = observe
        super().__init__(RisingEdge(clock), capture=self._capture)

    def _capture(self, event: Any) -> CycleSnapshot:
        return CycleSnapshot(
            tick=int(event.tick),
            inputs=self.stimulus.sample(),
            outputs=self.observe.sample(),
        )
