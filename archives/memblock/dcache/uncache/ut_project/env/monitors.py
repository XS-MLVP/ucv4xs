"""Cycle-level sampling monitor for the Uncache environment."""

from __future__ import annotations

from typing import Any, Callable

from toffee import DriveStable, SamplingMonitor

from transactions import CycleSnapshot


def build_cycle_monitor(
    clock: Any,
    bundle: Any,
    *,
    capacity: int = 2048,
    on_capture: Callable[[int], None] | None = None,
) -> SamplingMonitor:
    """Create the single pre-edge cycle monitor over the validated Bundle.

    DriveStable is the phase where all handshake inputs and combinational
    outputs of a cycle are stable before the rising edge that consumes them.
    capture() reads the full Bundle synchronously and returns an immutable
    CycleSnapshot; the single consumer path feeds model, checker and coverage.
    """

    def capture(event: Any) -> CycleSnapshot:
        if on_capture is not None:
            on_capture(int(event.tick))
        return CycleSnapshot.from_sample(event.tick, bundle.sample().as_dict())

    return SamplingMonitor(
        DriveStable(clock),
        capture=capture,
        delivery="lossless",
        capacity=capacity,
    )
