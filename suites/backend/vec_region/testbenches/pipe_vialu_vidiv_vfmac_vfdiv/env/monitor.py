"""Output sampling monitor for IssuePipeVialuVidivVfmacVfdiv.

Every rising edge produces one immutable snapshot of all exported output
channels. The monitor never drives pins and never infers acceptance; it only
delivers the same-edge snapshot to the single consumer (the environment
checker) in lossless order.
"""

from __future__ import annotations

from typing import Any

from toffee import RisingEdge, SamplingMonitor


def build_output_monitor(clock: Any, bundle: Any, *, name: str = "dut.output_monitor",
                         capacity: int = 256) -> SamplingMonitor:
    """Create the single lossless rising-edge output sampler."""
    return SamplingMonitor(
        RisingEdge(clock),
        capture=lambda event: bundle.sample(),
        delivery="lossless",
        capacity=capacity,
    )
