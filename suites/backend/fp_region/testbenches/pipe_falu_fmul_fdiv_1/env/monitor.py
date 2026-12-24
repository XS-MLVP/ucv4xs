"""Output sampling monitor for ``IssuePipeFaluFmulFdiv_1``.

A single ``SamplingMonitor`` is triggered on every rising clock edge and captures
an immutable ``CycleSnapshot`` of all observed channels *in the same cycle*.
The snapshot is taken synchronously inside the capture callback, so the checker
and any coverage consumer see the same values for one edge; they never read live
pins at different times.
"""

from __future__ import annotations

from toffee import RisingEdge, SamplingMonitor

from .transactions import CycleSnapshot

__all__ = ["IssueOutputMonitor"]


class IssueOutputMonitor(SamplingMonitor):
    """Capture one immutable multi-channel snapshot per rising edge."""

    def __init__(self, clock, output_bundles, capacity: int = 512) -> None:
        self.output_bundles = dict(output_bundles)
        super().__init__(
            RisingEdge(clock),
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture(self, event):
        return CycleSnapshot(
            {
                name: bundle.snapshot()
                for name, bundle in self.output_bundles.items()
            }
        )

    async def next_snapshot(self) -> CycleSnapshot:
        """Await the next captured snapshot on the single consumer path."""
        transfer = await self.recv()
        return transfer.value
