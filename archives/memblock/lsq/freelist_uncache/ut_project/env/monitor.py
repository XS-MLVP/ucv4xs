"""Relevant-channel SamplingMonitors for BitMapFreeList_3.

Two explicit sampling phases are used for every clock beat:

* `DriveStable(clock)`: pre-edge snapshot of the inputs and combinational
  valid-prefix offers (inputs are already driven for this beat);
* `RisingEdge(clock)`: post-edge snapshot of the state/offers visible after
  the same edge, still carrying the sampled input level.

Each capture synchronously reads the bound real Bundle and returns an
immutable BeatSnapshot; no live DUT state is retained in the monitor queue.
"""

from __future__ import annotations

from toffee import DriveStable, RisingEdge, SamplingMonitor

from env.bundle import DUTPortBundle
from transactions import BeatSnapshot


def _decoder(port_bundle: DUTPortBundle):
    def capture(event):
        return BeatSnapshot.from_bundle_value(
            port_bundle.sample(),
            tick=getattr(event, "tick", None),
            phase=getattr(event, "phase", None),
        )

    return capture


def build_stable_monitor(
    port_bundle: DUTPortBundle,
    *,
    name: str = "bitmap_freelist.stable_beat",
    capacity: int = 64,
) -> SamplingMonitor:
    """Capture pre-edge full-port snapshots at DriveStable(clock)."""
    return SamplingMonitor(
        DriveStable(port_bundle.full["clock"]),
        capture=_decoder(port_bundle),
        delivery="lossless",
        capacity=capacity,
    )


def build_post_edge_monitor(
    port_bundle: DUTPortBundle,
    *,
    name: str = "bitmap_freelist.post_edge",
    capacity: int = 64,
) -> SamplingMonitor:
    """Capture post-edge full-port snapshots at RisingEdge(clock)."""
    return SamplingMonitor(
        RisingEdge(port_bundle.full["clock"]),
        capture=_decoder(port_bundle),
        delivery="lossless",
        capacity=capacity,
    )
