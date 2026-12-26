"""Single-owner snapshot monitor for the real DCache native DUT.

The monitor captures one immutable snapshot of every exported pin on each
rising edge of `clock` (same-edge all-channel sampling).  Every consumer
(env methods, checker and coverage) reads the same immutable snapshot; no
consumer re-reads live DUT pins during comparison.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toffee import RisingEdge, SamplingMonitor

__all__ = ["Snapshot", "DCacheSamplingMonitor", "logic_value", "logic_known"]


def logic_value(value: Any) -> int:
    """Return the unsigned integer value of a sampled LogicValue/int."""

    raw = getattr(value, "value", value)
    return int(raw)


def logic_known(value: Any) -> bool:
    """Return True when a sampled value contains no X/Z bits."""

    known = getattr(value, "is_known", None)
    if known is not None:
        return bool(known)
    x_mask = getattr(value, "x_mask", 0)
    return int(x_mask) == 0


@dataclass(frozen=True)
class Snapshot:
    """Immutable rising-edge snapshot of all real DUT pins."""

    cycle: int
    tick: int
    values: Any  # BundleValue (Mapping[str, LogicValue])

    def __getitem__(self, name: str) -> Any:
        return self.values[name]

    def u(self, name: str) -> int:
        return logic_value(self.values[name])

    def known(self, name: str) -> bool:
        return logic_known(self.values[name])

    def as_dict(self) -> dict[str, Any]:
        return self.values.as_dict()


class DCacheSamplingMonitor(SamplingMonitor):
    """Capture a full immutable DCache pin snapshot at every rising edge."""

    def __init__(self, clock: Any, bundle: Any, *, capacity: int = 512) -> None:
        self.bundle = bundle
        self.cycle = 0
        super().__init__(
            trigger=RisingEdge(clock),
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture(self, event: Any) -> Snapshot:
        self.cycle += 1
        return Snapshot(
            cycle=self.cycle,
            tick=int(getattr(event, "tick", self.cycle)),
            values=self.bundle.sample(),
        )

    def drain_nowait(self) -> list[Snapshot]:
        """Return already-delivered snapshots without blocking."""

        snapshots: list[Snapshot] = []
        queue = getattr(self, "_queue", None)
        if queue is None:
            return snapshots
        while not queue.empty():
            transfer = queue.get_nowait()
            queue.task_done()
            snapshots.append(transfer.value)
        return snapshots
