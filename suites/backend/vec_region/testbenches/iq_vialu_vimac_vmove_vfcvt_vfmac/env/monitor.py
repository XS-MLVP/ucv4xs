"""Same-cycle, all-channel snapshot monitor for the IssueQueue environment.

The monitor samples the complete declared port bundle at the drive-stable
phase of the owned clock.  The callback stores one frozen snapshot per driven
cycle; the raw Toffee stream is kept at ``latest`` so an unconsumed internal
queue cannot silently overflow or drop the capture history.
"""

import asyncio
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping, Tuple

from toffee import Bundle, DriveStable, SamplingMonitor


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({name: _freeze(child) for name, child in value.items()})
    if isinstance(value, tuple):
        return tuple(_freeze(child) for child in value)
    return value


@dataclass(frozen=True)
class CycleSnapshot:
    """One immutable frozen view of every declared DUT port for one cycle."""

    index: int
    values: Mapping[str, Any]

    def group(self, name: str) -> Mapping[str, Any]:
        return self.values[name]


class IssueQueueMonitor:
    """Capture a frozen full-port snapshot at every drive-stable phase."""

    def __init__(
        self,
        clock: Any,
        ports: Bundle,
        *,
        capacity: int = 4,
        timeout_seconds: float = 5.0,
    ) -> None:
        self.clock = clock
        self.ports = ports
        self.timeout_seconds = timeout_seconds
        self._snapshots: list[CycleSnapshot] = []
        self._changed = asyncio.Event()
        self.monitor = SamplingMonitor(
            DriveStable(clock),
            capture=self._capture,
            delivery="latest",
            capacity=capacity,
        )

    def _capture(self, event: Any) -> CycleSnapshot:
        snapshot = CycleSnapshot(
            index=len(self._snapshots),
            values=_freeze(self.ports.sample().as_dict()),
        )
        self._snapshots.append(snapshot)
        self._changed.set()
        return snapshot

    def start(self, execution: Any) -> "IssueQueueMonitor":
        self.monitor.start(execution)
        return self

    async def aclose(self) -> None:
        await self.monitor.aclose()

    @property
    def count(self) -> int:
        return len(self._snapshots)

    @property
    def snapshots(self) -> Tuple[CycleSnapshot, ...]:
        return tuple(self._snapshots)

    def last(self) -> CycleSnapshot:
        if not self._snapshots:
            raise AssertionError("no drive-stable snapshot has been captured")
        return self._snapshots[-1]

    def clear(self) -> None:
        self._snapshots.clear()
        self._changed.clear()

    async def wait_for(self, count: int) -> CycleSnapshot:
        """Wait for at least ``count`` captured snapshots and return the last."""

        if count <= len(self._snapshots):
            return self._snapshots[-1]

        async def _wait() -> None:
            while len(self._snapshots) < count:
                self._changed.clear()
                if len(self._snapshots) >= count:
                    return
                await self._changed.wait()

        await asyncio.wait_for(_wait(), timeout=self.timeout_seconds)
        return self._snapshots[-1]


__all__ = ["CycleSnapshot", "IssueQueueMonitor"]
