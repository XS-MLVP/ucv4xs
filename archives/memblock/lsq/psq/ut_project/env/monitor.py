"""Rising-edge per-channel sampling monitor for PhysicalStoreQueue.

The monitor is the single consumer of Toffee SamplingMonitor observations.  Its
capture callback synchronously reads every public channel through the bound
Bundle and returns an immutable snapshot containing both input and output
fields for the sampled phase.  Later consumers (independent checker and
functional coverage) must use the same snapshot object rather than re-reading
live DUT state.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toffee.components import Monitor
from toffee.monitors import SamplingMonitor
from toffee.triggers import RisingEdge

from .bundle import BundleSample, ChannelSample, PhysicalStoreQueueBundle


@dataclass(frozen=True)
class PhysicalStoreQueueSnapshot:
    """Immutable rising-edge snapshot of all public channels."""

    tick: int
    phase: str
    event_id: int
    sample: BundleSample

    def channel(self, name: str) -> ChannelSample:
        return self.sample.channel(name)

    def input(self, name: str, field: str):
        return self.sample.input(name, field)

    def output(self, name: str, field: str):
        return self.sample.output(name, field)

    def as_plain(self, *, strict: bool = True) -> dict[str, dict[str, dict[str, int]]]:
        return self.sample.as_plain(strict=strict)


class PhysicalStoreQueueMonitor(Monitor[PhysicalStoreQueueSnapshot]):
    """Sampling monitor over the real exported PhysicalStoreQueue pins."""

    def __init__(
        self,
        bundle: PhysicalStoreQueueBundle,
        clock: Any,
        *,
        name: str = "psq_monitor",
        capacity: int = 4096,
        delivery: str = "lossless",
    ):
        self.bundle = bundle
        self.clock = clock
        self.name = name
        self._claimed = False
        self._started = False
        self._sampler: SamplingMonitor[PhysicalStoreQueueSnapshot] = SamplingMonitor(
            RisingEdge(clock),
            capture=self._capture,
            delivery=delivery,
            capacity=capacity,
        )

    @property
    def trigger(self) -> RisingEdge:
        return self._sampler.trigger

    @property
    def started(self) -> bool:
        return self._started

    @property
    def claimed(self) -> bool:
        return self._claimed

    def _capture(self, event: Any) -> PhysicalStoreQueueSnapshot:
        phase = getattr(event.phase, "name", str(event.phase))
        return PhysicalStoreQueueSnapshot(
            tick=int(event.tick),
            phase=str(phase),
            event_id=int(event.event_id),
            sample=self.bundle.sample_all(),
        )

    def claim_observation(self) -> "PhysicalStoreQueueMonitor":
        if not self._claimed:
            self.bundle.claim_observe(self, self.bundle.channel_names())
            self._claimed = True
        return self

    def release_observation(self) -> None:
        if self._claimed:
            self.bundle.release_observe(self, self.bundle.channel_names())
            self._claimed = False

    def start(self, execution: Any) -> "PhysicalStoreQueueMonitor":
        self.claim_observation()
        try:
            self._sampler.start(execution)
        except BaseException:
            self.release_observation()
            raise
        self._started = True
        return self

    async def recv(self):
        if not self._started:
            raise RuntimeError("monitor must be started by an Execution before recv")
        return await self._sampler.recv()

    async def aclose(self) -> None:
        try:
            if self._started:
                await self._sampler.aclose()
        finally:
            self._started = False
            self.release_observation()

    def snapshot_current(self, *, tick: int = 0, phase: str = "manual") -> PhysicalStoreQueueSnapshot:
        """Diagnostic snapshot of current pins; not a substitute for recv events."""
        return PhysicalStoreQueueSnapshot(
            tick=int(tick),
            phase=str(phase),
            event_id=-1,
            sample=self.bundle.sample_all(),
        )
