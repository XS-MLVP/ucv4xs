"""Rising-edge phase monitor for FusionDecoder.

The monitor is passive.  It snapshots every relevant input and output channel at
the contract sampling phase (the rising edge) and returns one immutable cycle
snapshot.  Sampling the rising-edge stable phase lets ``await_accept`` see the
held request levels (``slot.valid``/``accept.ready``) and the first latched
response of the same acceptance cycle.  Tests and the checker consume the same
snapshot; there is no second reader on the response path.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Mapping

from toffee import RisingEdge, SamplingMonitor


@dataclass(frozen=True)
class CycleSnapshot:
    tick: int
    phase: str
    inputs: Mapping
    outputs: Mapping

    def slot_word(self, slot: int) -> int:
        return int(self.inputs["slots"][f"slot{slot}"]["bits"])

    def slot_valid(self, slot: int) -> int:
        return int(self.inputs["slots"][f"slot{slot}"]["valid"])

    def ready(self, pair: int) -> int:
        return int(self.inputs["ready"][f"ready{pair}"])

    def accepted_pairs(self) -> tuple:
        return tuple(
            pair
            for pair in range(7)
            if self.slot_valid(pair) and self.slot_valid(pair + 1) and self.ready(pair)
        )

    def clear_vector(self) -> int:
        value = 0
        for slot in range(1, 8):
            value |= int(self.outputs["clear"][f"clear{slot}"]) << (slot - 1)
        return value

    def out_valid_vector(self) -> int:
        value = 0
        for slot in range(7):
            value |= int(self.outputs["out"][f"out{slot}"]["valid"]) << slot
        return value

    def out(self, slot: int) -> Mapping:
        return self.outputs["out"][f"out{slot}"]

    def info(self, slot: int) -> Mapping:
        return self.outputs["info"][f"info{slot}"]

    def as_coverage_snapshot(self) -> dict:
        return {
            "inputs": dict(self.inputs),
            "outputs": dict(self.outputs),
            "tick": self.tick,
            "phase": self.phase,
        }


class FusionDecoderMonitor(SamplingMonitor[CycleSnapshot]):
    """Capture the complete input/output snapshot at each rising edge."""

    def __init__(self, bundle) -> None:
        self.bundle = bundle
        super().__init__(
            RisingEdge(bundle.dut.GetXClock()),
            capture=self._capture,
            delivery="lossless",
            capacity=256,
        )

    def drain(self) -> int:
        """Discard queued snapshots so the next transaction starts aligned."""

        drained = 0
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except asyncio.QueueEmpty:
                break
            drained += 1
        return drained

    def _capture(self, event) -> CycleSnapshot:
        return CycleSnapshot(
            tick=int(event.tick),
            phase=event.phase.name,
            inputs=self.bundle.inputs.sample().as_dict(),
            outputs=self.bundle.outputs.sample().as_dict(),
        )
