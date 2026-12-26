"""Sampling monitor for the CounterFilter combinational-cycle snapshot.

The DUT has no response-valid handshake; query responses are combinational in
the same cycle.  A Toffee `SamplingMonitor` triggered on `CombStable()`
captures the complete immutable Bundle snapshot (all inputs and all three
responses) synchronously after combinational settling.  The environment is the
single consumer of this monitor stream and compares each snapshot before
updating model state or coverage.
"""

from __future__ import annotations

from typing import Any

from toffee import CombStable, SamplingMonitor


def create_snapshot_monitor(bundle: Any, *, capacity: int = 256) -> SamplingMonitor:
    """Create the single snapshot monitor over all exported DUT ports."""

    return SamplingMonitor(
        CombStable(),
        capture=lambda _event: bundle.sample(),
        delivery="lossless",
        capacity=capacity,
    )
