"""Passive sampling monitors for AgeDetector_36.

Both monitors capture immutable public-port snapshots at contract phases:
DriveStable is the pre-edge snapshot (old registered age with held inputs);
RisingEdge is the post-edge snapshot (new registered age).  Neither monitor
drives any pin.
"""

from __future__ import annotations

from typing import Any, Tuple

from toffee import DriveStable, RisingEdge, SamplingMonitor


def create_sampling_monitors(ports: Any, clock: Any) -> Tuple[SamplingMonitor, SamplingMonitor]:
    """Create the pre-edge and post-edge passive SamplingMonitor pair."""
    pre = SamplingMonitor(
        DriveStable(clock),
        capture=lambda event: ports.sample(),
    )
    post = SamplingMonitor(
        RisingEdge(clock),
        capture=lambda event: ports.sample(),
    )
    return pre, post
