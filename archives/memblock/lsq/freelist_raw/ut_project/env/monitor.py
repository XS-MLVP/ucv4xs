"""Rising-edge and pre-edge all-channel SamplingMonitors for BitMapFreeList_1."""

from __future__ import annotations

from typing import Any, Callable

from toffee import DriveStable, RisingEdge, SamplingMonitor

from transactions import CycleSnapshot


def _make_capture(ports: Any) -> Callable[[Any], CycleSnapshot]:
    def capture(event: Any) -> CycleSnapshot:
        value = ports.sample()
        return CycleSnapshot.from_bundle_value(
            value,
            tick=int(event.tick),
            phase=event.phase.name,
        )
    return capture


class PreEdgeCycleMonitor(SamplingMonitor):
    """Capture the immutable input-stable snapshot before the rising edge."""

    def __init__(self, ports: Any, *, capacity: int = 256) -> None:
        super().__init__(
            DriveStable(ports.clock),
            capture=_make_capture(ports),
            delivery="lossless",
            capacity=capacity,
        )


class PostEdgeCycleMonitor(SamplingMonitor):
    """Capture the immutable all-channel snapshot on the rising edge."""

    def __init__(self, ports: Any, *, capacity: int = 256) -> None:
        super().__init__(
            RisingEdge(ports.clock),
            capture=_make_capture(ports),
            delivery="lossless",
            capacity=capacity,
        )
