"""Immutable edge snapshots and the LoadUnitS1 sampling monitor.

The monitor samples every exported port at a rising clock edge (RISING_STABLE
after the edge).  With input pins in immediate-write mode, one snapshot holds
the current cycle inputs, the combinational outputs computed with the updated
redirect registers, and the registered pipeOut/perf outputs produced by the
edge.  One consumer receives each Transfer and uses the same immutable
snapshot for checking and functional coverage sampling.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from toffee import RisingEdge, SamplingMonitor


@dataclass(frozen=True, slots=True)
class PortSnapshot(Mapping[str, int]):
    """Immutable public-port snapshot captured at one clock edge."""

    tick: int
    phase: str
    kind: str
    ports: Mapping[str, int]
    unknown: tuple[str, ...] = ()

    def __getitem__(self, key: str) -> int:
        return self.ports[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self.ports)

    def __len__(self) -> int:
        return len(self.ports)

    def as_dict(self) -> dict[str, int]:
        return dict(self.ports)

    @property
    def has_unknown(self) -> bool:
        return bool(self.unknown)


def _logic_to_int(value: Any) -> tuple[int, bool]:
    if hasattr(value, "is_known"):
        is_known = bool(value.is_known)
        return int(value.as_int(strict=False)), not is_known
    return int(value), False


def snapshot_from_bundles(
    bundles: Any,
    *,
    tick: int,
    phase: str,
    kind: str,
) -> PortSnapshot:
    """Read every channel Bundle once and freeze the result."""

    ports: dict[str, int] = {}
    unknown: list[str] = []
    for channel in bundles.channels:
        sample = bundles.sample(channel)
        for port, value in sample.items():
            integer, is_unknown = _logic_to_int(value)
            ports[port] = integer
            if is_unknown:
                unknown.append(port)
    return PortSnapshot(
        tick=int(tick),
        phase=str(phase),
        kind=str(kind),
        ports=MappingProxyType(ports),
        unknown=tuple(sorted(unknown)),
    )


class LoadUnitS1EdgeMonitor(SamplingMonitor):
    """SamplingMonitor capturing one immutable PortSnapshot per rising edge."""

    def __init__(
        self,
        clock_source: Any,
        bundles: Any,
        *,
        delivery: str = "lossless",
        capacity: int = 8192,
    ) -> None:
        self._bundles = bundles
        super().__init__(
            RisingEdge(clock_source),
            capture=self._capture,
            delivery=delivery,
            capacity=capacity,
        )

    def _capture(self, event: Any) -> PortSnapshot:
        return snapshot_from_bundles(
            self._bundles,
            tick=event.tick,
            phase=event.phase.name,
            kind=event.kind.name,
        )

    async def recv_snapshot(self) -> PortSnapshot:
        transfer = await self.recv()
        return transfer.value
