"""Rising-edge sampling monitor for the Rob environment.

The monitor captures immutable bundle snapshots of the exported acceptance,
commit, flush and exception channels at every rising edge.  It never drives
pins and never reads DUT internal state.
"""

from __future__ import annotations

from dataclasses import dataclass

from toffee import RisingEdge, SamplingMonitor

from suites.backend.ctrl.testbenches.rob.transactions import AcceptSnapshot, CommitSnapshot


@dataclass(frozen=True)
class RobSnapshot:
    accept: AcceptSnapshot
    commit: CommitSnapshot
    flush: dict[str, int]
    exception: dict[str, int]


class RobMonitor(SamplingMonitor):
    """Samples all relevant output channels at the documented rising edge."""

    def __init__(self, clock, channels, *, delivery: str = "lossless",
                 capacity: int = 512) -> None:
        self.channels = channels
        super().__init__(
            RisingEdge(clock),
            capture=self._capture,
            delivery=delivery,
            capacity=capacity,
        )

    def _capture(self, event) -> RobSnapshot:
        accept = self.channels["enq_accept"].bundle.sample().as_dict()
        commit = self.channels["commits"].bundle.sample().as_dict()
        flush = self.channels["flush"].bundle.sample().as_dict()
        exception = self.channels["exception"].bundle.sample().as_dict()
        return RobSnapshot(
            accept=AcceptSnapshot.from_dict(accept),
            commit=CommitSnapshot.from_dict(commit),
            flush=flush,
            exception=exception,
        )


__all__ = ["RobMonitor", "RobSnapshot"]
