"""Cycle-accurate sampling monitor for the real DuplicatedTagArray DUT."""

from __future__ import annotations

from toffee import RisingEdge, SamplingMonitor

from env.bundle import DuplicatedTagArrayBundle, EXPECTED_PORT_NAMES
from transactions import CycleSnapshot


class DuplicatedTagArrayMonitor(SamplingMonitor):
    """Capture an immutable full-port snapshot at every rising clock edge.

    Inputs are held by the driver through the edge and the synchronous
    capture callback reads the Bundle once.  No live DUT state is stored in
    the snapshot; later comparison uses only this immutable CycleSnapshot.
    """

    def __init__(
        self,
        bundle: DuplicatedTagArrayBundle,
        clock,
        *,
        capacity: int = 4096,
    ) -> None:
        self.bundle = bundle
        self._cycle = 0
        super().__init__(
            RisingEdge(clock),
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture(self, event) -> CycleSnapshot:
        self._cycle += 1
        sampled = self.bundle.sample().as_dict()
        missing = EXPECTED_PORT_NAMES - set(sampled)
        if missing:
            raise KeyError(
                "monitor snapshot missing real DUT field(s): "
                + ", ".join(sorted(missing))
            )
        return CycleSnapshot(cycle=self._cycle, raw=sampled)

    async def next_snapshot(self) -> CycleSnapshot:
        transfer = await self.recv()
        value = transfer.value
        if not isinstance(value, CycleSnapshot):
            raise TypeError(
                "monitor delivered an unexpected snapshot type "
                f"{type(value).__name__}"
            )
        return value


__all__ = ["DuplicatedTagArrayMonitor"]
