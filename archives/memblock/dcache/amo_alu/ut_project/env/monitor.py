"""Toffee sampling monitor for the AMOALU combinational output phase.

The monitor subscribes to the `CombStable` trigger and captures one
immutable same-phase snapshot of all five real ports (`io_mask`, `io_cmd`,
`io_lhs`, `io_rhs`, `io_out`) synchronously when the Execution pump
publishes the stable combinational phase.  It never drives any pin and never
reads live DUT state at consumption time; consumers receive the immutable
`AmoaluObservation` value from the monitor stream.  A single consumer (the
environment/checker path) owns this stream.
"""

from __future__ import annotations

from typing import Any

from toffee import CombStable, SamplingMonitor

from .bundle import AmoaluBundle
from transactions import AmoaluObservation


class AmoaluOutputMonitor(SamplingMonitor[AmoaluObservation]):
    """Capture one same-phase snapshot of all AMOALU ports at COMB_STABLE."""

    def __init__(
        self,
        bundle: AmoaluBundle,
        *,
        name: str = "amoalu_output",
        delivery: str = "lossless",
        capacity: int = 64,
    ) -> None:
        if not isinstance(bundle, AmoaluBundle):
            raise TypeError("AmoaluOutputMonitor requires an AmoaluBundle")
        self.bundle = bundle
        self.name = name
        self._captured = 0
        super().__init__(
            CombStable(),
            capture=self._capture,
            delivery=delivery,
            capacity=capacity,
        )

    def _capture(self, event: Any) -> AmoaluObservation:
        snapshot = self.bundle.sample_snapshot()
        self._captured += 1
        return AmoaluObservation(
            io_mask=snapshot["io_mask"],
            io_cmd=snapshot["io_cmd"],
            io_lhs=snapshot["io_lhs"],
            io_rhs=snapshot["io_rhs"],
            io_out=snapshot["io_out"],
            tick=getattr(event, "tick", None),
            phase=getattr(event, "phase", None),
            kind=getattr(event, "kind", None),
        )

    @property
    def captured(self) -> int:
        return self._captured

    @property
    def pending_count(self) -> int:
        """Number of captured observations not yet consumed from the stream."""

        return int(self._queue.qsize())


__all__ = ["AmoaluOutputMonitor"]
