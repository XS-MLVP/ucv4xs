"""Immutable all-channel cycle monitor for ForwardModule.

Uses Toffee SamplingMonitor triggered on the shared XClock rising edge. The
capture callback synchronously samples the complete bound Bundle into an
immutable BundleValue and decodes an immutable CycleSnapshot; it never drives
pins and never reads live DUT attributes at consumption time.
"""

from __future__ import annotations

from typing import Any

from toffee import RisingEdge, SamplingMonitor

from transactions import CycleSnapshot, build_cycle_snapshot


class ForwardCycleMonitor(SamplingMonitor[CycleSnapshot]):
    """One consumer-owned stream of immutable CycleSnapshot per rising edge."""

    def __init__(
        self,
        bundle: Any,
        clock: Any,
        *,
        delivery: str = "lossless",
        capacity: int = 64,
    ) -> None:
        self.bundle = bundle
        super().__init__(
            RisingEdge(clock),
            capture=self._capture_cycle,
            delivery=delivery,
            capacity=capacity,
        )

    def _capture_cycle(self, event: Any) -> CycleSnapshot:
        value = self.bundle.sample()
        return build_cycle_snapshot(value, tick=int(event.tick))


__all__ = ["ForwardCycleMonitor"]
