"""Per-cycle output sampling monitor for LoadQueue."""

from __future__ import annotations

from toffee import RisingEdge, SamplingMonitor


def make_output_monitor(ports, clock, *, capacity: int = 4096):
    """Create a lossless SamplingMonitor capturing all output views each cycle."""
    outputs = ports.outputs
    return SamplingMonitor(
        RisingEdge(clock),
        capture=lambda event: outputs.sample(),
        delivery="lossless",
        capacity=capacity,
    )
