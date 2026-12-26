"""Immutable same-edge sampling monitor for the ProbeQueue environment."""

from __future__ import annotations

from collections import deque
from types import MappingProxyType
from typing import Any

from toffee import DriveStable, SamplingMonitor

from env.bundle import PORTS
from transactions import CycleSnapshot, ProtocolError


class ProbeQueueMonitor:
    """Capture every public port at the DriveStable pre-edge phase.

    The capture callback reads all public leaves at the same simulation phase
    and immediately converts them to plain ints inside an immutable
    CycleSnapshot; no live mutable DUT state escapes the callback.
    """

    def __init__(self, dut: Any, clock: Any, *, capacity: int = 16384) -> None:
        self._signals = [(name, getattr(dut, name)) for name in PORTS]
        self.captured_ticks: list[int] = []
        self.history: deque[CycleSnapshot] = deque(maxlen=128)
        self.sampling_monitor = SamplingMonitor(
            trigger=DriveStable(clock),
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture(self, event: Any) -> CycleSnapshot:
        values: dict[str, int] = {}
        for name, signal in self._signals:
            # U() returns the fresh value at this phase; the plain value
            # property can lag one delta cycle in a sampling callback.
            fresh = signal.U()
            try:
                values[name] = int(fresh)
            except (TypeError, ValueError):
                values[name] = int(signal.value)
        self.captured_ticks.append(event.tick)
        snapshot = CycleSnapshot(tick=event.tick, values=MappingProxyType(values))
        self.history.append(snapshot)
        return snapshot

    # -- public snapshot queries (read-only views of immutable captures) -------
    def latest(self) -> CycleSnapshot | None:
        """Return the most recent immutable same-edge snapshot, if any."""

        return self.history[-1] if self.history else None

    def last_tick(self) -> int | None:
        """Return the tick of the most recent capture, if any."""

        return self.captured_ticks[-1] if self.captured_ticks else None

    def last_handshake_snapshot(
        self, kind: str, *, after_tick: int | None = None
    ) -> CycleSnapshot | None:
        """Find the latest immutable valid && ready snapshot for one channel.

        Only snapshots captured after after_tick are considered so a caller
        cannot accidentally attribute an older acceptance to a new request.
        """

        if kind == "probe":
            selector = lambda snap: snap.mem_probe_valid and snap.mem_probe_ready
        elif kind == "tag":
            selector = lambda snap: snap.tag_valid and snap.tag_ready
        elif kind == "data":
            selector = lambda snap: snap.data_valid and snap.data_ready
        else:
            raise ProtocolError(f"unknown handshake channel {kind!r}")
        for snapshot in reversed(self.history):
            if after_tick is not None and snapshot.tick <= after_tick:
                return None
            if snapshot.reset:
                continue
            if selector(snapshot):
                return snapshot
        return None
