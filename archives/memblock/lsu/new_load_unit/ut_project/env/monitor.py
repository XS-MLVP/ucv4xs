"""Same-edge output sampling for the real NewLoadUnit DUT.

A single SamplingMonitor on RisingEdge(clock) captures every exported pin into
an immutable CycleSnapshot.  The environment consumes the monitor stream once
and feeds both the checker/ledger and the formal snapshot coverage groups, so
there is only one consumer for the response stream.
"""

from __future__ import annotations

from toffee import RisingEdge, SamplingMonitor

from transactions import CycleSnapshot, WritebackEvent


def capture_cycle_snapshot(bound_bundle, event) -> CycleSnapshot:
    """Synchronously capture all exported pins at one trigger event."""
    sampled = bound_bundle.sample()
    values: dict[str, int] = {}
    xmask: dict[str, int] = {}
    for name, value in sampled.items():
        if hasattr(value, "value") and hasattr(value, "x_mask"):
            values[name] = int(value.value)
            xmask[name] = int(value.x_mask)
        else:
            values[name] = int(value)
            xmask[name] = 0
    return CycleSnapshot(tick=int(event.tick), values=values, xmask=xmask)


def build_output_monitor(
    *,
    clock,
    bound_bundle,
    capacity: int = 8192,
) -> SamplingMonitor:
    """Create the lossless rising-edge snapshot monitor for all DUT pins."""

    def capture(event) -> CycleSnapshot:
        return capture_cycle_snapshot(bound_bundle, event)

    return SamplingMonitor(
        RisingEdge(clock),
        capture=capture,
        delivery="lossless",
        capacity=capacity,
    )


def decode_writeback(snapshot: CycleSnapshot) -> WritebackEvent:
    """Decode one same-edge snapshot into a writeback/cancel event."""
    return WritebackEvent.from_snapshot(snapshot)


__all__ = [
    "build_output_monitor",
    "capture_cycle_snapshot",
    "decode_writeback",
]
