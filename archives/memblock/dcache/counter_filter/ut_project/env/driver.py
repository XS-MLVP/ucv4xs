"""Toffee SignalDriver-based channel drivers for CounterFilter.

CounterFilter has no ready/backpressure handshake and its query response is a
same-cycle combinational function, so the generic protocol drivers do not
match the exact cycle contract.  These drivers still use Toffee's
`SignalDriver` ownership/claim lifecycle: each channel driver claims only its
own input leaves, rejects output leaves, and drives a complete payload every
cycle (inactive ports are explicitly driven to idle zero rather than left
stale).

The environment orchestrates both channels atomically for same-cycle
enqueue/query snapshots.  Each driver also provides a concrete `send` for
single-channel use: an enqueue batch awaits one clock cycle, while a query or
reset write awaits combinational settling.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import ClockCycles, CombStable, SignalDriver
from toffee.signals import signal_width

from transactions import EnqBatch, QueryBatch


class _ChannelDriver(SignalDriver):
    def __init__(
        self,
        bundle: Any,
        *,
        name: str,
        idle_values: Mapping[str, int],
    ) -> None:
        self._bundle = bundle
        self._field_names = tuple(bundle.keys())
        if not self._field_names:
            raise ValueError(f"{name} requires at least one channel field")
        missing_idle = [field for field in self._field_names if field not in idle_values]
        if missing_idle:
            raise ValueError(f"{name} idle values missing fields: {missing_idle}")
        self._idle_values = {
            field: int(idle_values[field]) for field in self._field_names
        }
        signals = tuple(bundle.fields[field] for field in self._field_names)
        super().__init__(signals, name=name)

    def _drive_mapping(self, values: Mapping[str, int]) -> None:
        self._claim()
        missing = [field for field in self._field_names if field not in values]
        extra = [field for field in values if field not in self._field_names]
        if missing or extra:
            raise ValueError(
                f"{self.name} drive shape mismatch: missing={missing}, extra={extra}"
            )
        for field in self._field_names:
            value = values[field]
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{self.name}.{field} must be an integer, got {value!r}")
            width = signal_width(self._bundle.fields[field])
            if value < 0 or value >= (1 << width):
                raise ValueError(
                    f"{self.name}.{field} out of {width}-bit range: {value}"
                )
        self._bundle.drive(values)

    def idle(self) -> None:
        """Drive all channel fields to their explicit idle values."""

        self._drive_mapping(self._idle_values)


class EnqueueDriver(_ChannelDriver):
    """Exclusive owner of the three `io_ld_in` input channels."""

    def __init__(self, bundle: Any, *, clock: Any, name: str = "enqueue_driver") -> None:
        super().__init__(
            bundle,
            name=name,
            idle_values={field: 0 for field in bundle.keys()},
        )
        self._clock = clock

    def drive_batch(self, batch: EnqBatch) -> None:
        self._drive_mapping(batch.drive_values())

    async def send(self, batch: EnqBatch) -> Any:
        """Drive one enqueue batch for a cycle and await its rising-edge event."""

        self._claim()
        self.drive_batch(batch)
        try:
            return await ClockCycles(self._clock, 1)
        finally:
            self.idle()


class QueryDriver(_ChannelDriver):
    """Exclusive owner of the three `io_query_*_req_*` input channels."""

    def __init__(self, bundle: Any, *, name: str = "query_driver") -> None:
        super().__init__(
            bundle,
            name=name,
            idle_values={field: 0 for field in bundle.keys()},
        )

    def drive_query(self, query: QueryBatch) -> None:
        self._drive_mapping(query.drive_values())

    async def send(self, query: QueryBatch) -> Any:
        """Drive one combinational query batch and await combinational settling."""

        self._claim()
        self.drive_query(query)
        try:
            return await CombStable()
        finally:
            self.idle()


class ResetDriver(_ChannelDriver):
    """Exclusive owner of the asynchronous active-high `reset` input."""

    def __init__(self, bundle: Any, *, name: str = "reset_sequencer") -> None:
        super().__init__(bundle, name=name, idle_values={"reset": 0})
        self._level = 0

    @property
    def level(self) -> int:
        return self._level

    def drive_reset(self, level: int) -> None:
        if isinstance(level, bool) or level not in (0, 1):
            raise ValueError(f"reset level must be 0 or 1, got {level!r}")
        self._drive_mapping({"reset": level})
        self._level = level

    def assert_reset(self) -> None:
        self.drive_reset(1)

    def release_reset(self) -> None:
        self.drive_reset(0)

    async def send(self, level: int) -> Any:
        """Drive one reset level and await combinational settling."""

        self._claim()
        self.drive_reset(level)
        return await CombStable()
