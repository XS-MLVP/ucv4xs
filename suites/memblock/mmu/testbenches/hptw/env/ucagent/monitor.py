"""Cycle snapshot monitor for the HPTW output channels."""

from __future__ import annotations

from dataclasses import dataclass

from toffee import DriveStable, SamplingMonitor

from .bundle import OUTPUT_GROUPS


@dataclass(frozen=True)
class CycleObservation:
    """Immutable view of every output channel at one drive-stable phase."""

    tick: int
    outputs: dict

    def _leaf(self, group: str, field: str):
        node = self.outputs[group]
        try:
            return node[field]
        except Exception:
            return getattr(node, field)

    def try_int(self, group: str, field: str):
        value = self._leaf(group, field)
        if isinstance(value, int):
            return value
        try:
            return value.as_int()
        except Exception:
            return None

    def int(self, group: str, field: str) -> int:
        value = self._leaf(group, field)
        if isinstance(value, int):
            return value
        return value.as_int()

    def logic(self, group: str, field: str):
        return self._leaf(group, field)

    def payload(self, group: str) -> dict:
        return {
            field: self.try_int(group, field) for field in OUTPUT_GROUPS[group]
        }

    def widths(self, group: str) -> dict:
        """Return the sampled readable width of every field in one channel."""
        widths = {}
        for field in OUTPUT_GROUPS[group]:
            node = self._leaf(group, field)
            width = getattr(node, "width", None)
            widths[field] = None if width is None else int(width)
        return widths


class HptwOutputMonitor:
    """SamplingMonitor wrapper that captures all output channels together."""

    def __init__(self, clock, bundle, *, capacity: int = 4096):
        self.clock = clock
        self.bundle = bundle
        self._sampling = SamplingMonitor(
            DriveStable(clock),
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture(self, event) -> CycleObservation:
        return CycleObservation(tick=int(event.tick), outputs=self.bundle.sample_outputs())

    @property
    def monitor(self) -> SamplingMonitor:
        return self._sampling

    async def recv(self) -> CycleObservation:
        observation = await self._sampling.recv()
        return observation.value
