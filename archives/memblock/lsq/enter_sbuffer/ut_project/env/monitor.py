"""Per-cycle snapshot monitor for EnterSbufferQueue.

Reuses Toffee SamplingMonitor on the DriveStable clock phase.  The captured
CycleSnapshot is an immutable pre-edge snapshot of every input and output
port.  The observer (checker) runs synchronously on that same snapshot before
it is enqueued, so comparison and future coverage sampling share one immutable
observation and first comparison failures propagate immediately through the
reactor.  delivery='latest' with capacity=1 keeps the newest snapshot for
diagnostics without overflowing when tests do not call recv().
"""

from __future__ import annotations

from typing import Any, Callable

from toffee import DriveStable, SamplingMonitor

from transactions import CycleSnapshot


class EnterSbufferCycleMonitor(SamplingMonitor[CycleSnapshot]):
    """Toffee SamplingMonitor whose capture also drives the cycle observer."""

    def __init__(
        self,
        clock: Any,
        snapshot_builder: Callable[[Any], CycleSnapshot],
        *,
        observer: Callable[[CycleSnapshot], None] | None = None,
        capacity: int = 1,
    ) -> None:
        self._snapshot_builder = snapshot_builder
        self._observer = observer
        super().__init__(
            trigger=DriveStable(clock),
            capture=self._capture_and_observe,
            delivery="latest",
            capacity=capacity,
        )

    @property
    def observer(self) -> Callable[[CycleSnapshot], None] | None:
        return self._observer

    def _capture_and_observe(self, event: Any) -> CycleSnapshot:
        snapshot = self._snapshot_builder(event)
        if self._observer is not None:
            self._observer(snapshot)
        return snapshot
