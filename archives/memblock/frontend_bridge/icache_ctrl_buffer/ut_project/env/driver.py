"""Drivers that own the ICacheCtrlBuffer input pins uniquely.

Every driven pin is claimed through Toffee's SignalDriver/AsyncDriver so
overlapping claims fail at Execution entry.  Producer channels use Toffee's
drive_ready_valid helper (payload/valid at falling-stable, ready sampled at
DriveStable, acceptance at the rising edge), preserving payload and valid
across backpressure.  Ready/reset levels are persistent inputs driven by their
own level drivers; tests never write raw pins directly.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Generic, TypeVar

from toffee import AsyncDriver, FallingEdge, SignalDriver
from toffee.data import drive_data, iter_data_leaves, normalize_data
from toffee.protocols import drive_ready_valid
from toffee.signals import as_xdata, write_signal

RequestT = TypeVar("RequestT")


def _commit_rise_write(signal: Any) -> None:
    if callable(getattr(signal, "IsRiseWrite", None)) and signal.IsRiseWrite():
        signal.WriteOnRise()


class LevelDriver(SignalDriver[bool]):
    """Own one persistent level input (ready or reset) and drive it explicitly."""

    def __init__(self, clock: Any, signal: Any, *, name: str, initial: bool) -> None:
        self.clock = as_xdata(clock)
        self.signal = as_xdata(signal)
        self.initial = bool(initial)
        super().__init__([self.signal], name=name)

    async def __aenter__(self) -> "LevelDriver":
        await super().__aenter__()
        self.write_now(self.initial)
        return self

    def write_now(self, value: bool) -> None:
        write_signal(self.signal, int(bool(value)), self.name)
        _commit_rise_write(self.signal)

    async def set(self, value: bool) -> None:
        """Change the level at the falling-stable phase before the next edge."""

        await FallingEdge(self.clock)
        self.write_now(bool(value))

    def send(self, value: bool) -> Any:
        return self.set(value)


class ValidReadyProducerDriver(AsyncDriver[RequestT, Any], Generic[RequestT]):
    """Async producer driver for one ready/valid channel with hold-until-ready."""

    def __init__(
        self,
        clock: Any,
        valid: Any,
        ready: Any,
        bits: Any,
        *,
        encode: Callable[[RequestT], Any],
        name: str,
        capacity: int = 16,
    ) -> None:
        self.clock = as_xdata(clock)
        self.valid = as_xdata(valid)
        self.ready = as_xdata(ready)
        self.bits = normalize_data(bits, name)
        self.encode = encode
        self._idle_values = {field: 0 for field in self.bits}
        signals = [self.valid, *(signal for _, signal in iter_data_leaves(self.bits, name))]
        super().__init__(signals, name=name, capacity=capacity, max_active=1)

    async def __aenter__(self) -> "ValidReadyProducerDriver[RequestT]":
        await super().__aenter__()
        try:
            self._drive_idle()
        except BaseException:
            self.close()
            raise
        return self

    def _drive_idle(self) -> None:
        drive_data(self.bits, self._idle_values, self.name)
        for _, signal in iter_data_leaves(self.bits, self.name):
            _commit_rise_write(signal)

    def _encode(self, request: RequestT) -> Any:
        values = self.encode(request)
        if not isinstance(values, dict):
            raise TypeError(f"{self.name}: encoder must return a field mapping")
        expected = set(self._idle_values)
        if set(values) != expected:
            missing = sorted(expected - set(values))
            extra = sorted(set(values) - expected)
            raise ValueError(
                f"{self.name}: encoded field mismatch: missing={missing}, extra={extra}"
            )
        return values

    async def _drive_one(self, request: RequestT) -> Any:
        values = self._encode(request)

        def drive() -> None:
            drive_data(self.bits, values, self.name)

        return await drive_ready_valid(
            self.clock,
            self.valid,
            self.ready,
            drive,
            bits=self.bits,
        )


__all__ = ["LevelDriver", "ValidReadyProducerDriver", "drive_ready_valid"]
