"""Toffee drivers for the real NewLoadUnit input channels.

Each driver owns a disjoint set of real input ports (verified by the
NewLoadUnitBundle ownership ledger before Execution starts).  The ldin driver
uses Toffee's ready/valid driving helper so payload and valid stay stable
through backpressure; reset and persistent level drivers only drive inputs
that are explicitly declared in the bundle schema.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from toffee import (
    ClockCycles,
    FallingEdge,
    RisingEdge,
    SignalDriver,
    SyncDriver,
    drive_ready_valid,
)
from toffee.signals import write_signal

from env.bundle import PORT_SPECS
from transactions import LDIN_PAYLOAD_FIELDS, LdinRequest


def _validate_value(name: str, value: Any) -> int:
    if type(value) is not int:
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    width = PORT_SPECS[name].width
    if value < 0 or value >= (1 << width):
        raise ValueError(f"{name}={value} does not fit {width} bits")
    return value


class ResetDriver(SignalDriver):
    """Owns the asynchronous active-high reset pin."""

    def __init__(self, *, clock: Any, reset: Any, name: str = "reset_driver") -> None:
        self.clock = clock
        self.reset = reset
        super().__init__([reset], name=name)

    async def __aenter__(self) -> "ResetDriver":
        await super().__aenter__()
        write_signal(self.reset, 0, "reset")
        return self

    async def send(self, transaction: Any = 2) -> Any:
        cycles = transaction if type(transaction) is int else 2
        return await self.pulse(cycles)

    async def pulse(self, cycles: int = 2) -> Any:
        """Hold reset high for cycles rising edges, then release it."""
        if type(cycles) is not int or cycles <= 0:
            raise ValueError("reset cycles must be a positive int")
        write_signal(self.reset, 1, "reset")
        await ClockCycles(self.clock, cycles)
        await FallingEdge(self.clock)
        write_signal(self.reset, 0, "reset")
        return await RisingEdge(self.clock)


class LdinDriver(SyncDriver):
    """Drive one complete ldin request and return its accepting rising edge."""

    def __init__(
        self,
        *,
        clock: Any,
        valid: Any,
        ready: Any,
        payload_bundle: Any,
        name: str = "ldin_driver",
    ) -> None:
        self.clock = clock
        self.valid = valid
        self.ready = ready
        self.payload_bundle = payload_bundle
        self.idle_payload = {
            f"io_ldin_bits_{field}": 0 for field in LDIN_PAYLOAD_FIELDS
        }
        signals = [valid]
        for _, leaf in payload_bundle.leaves():
            signals.append(leaf)
        super().__init__(signals, name=name)

    async def __aenter__(self) -> "LdinDriver":
        driver = await super().__aenter__()
        write_signal(self.valid, 0, "io_ldin_valid")
        self.payload_bundle.drive(self.idle_payload)
        return driver

    async def _drive_one(self, request: LdinRequest) -> Any:
        if not isinstance(request, LdinRequest):
            raise TypeError(f"ldin driver requires LdinRequest, got {type(request).__name__}")
        try:
            return await drive_ready_valid(
                self.clock,
                self.valid,
                self.ready,
                lambda: self.payload_bundle.drive(request.payload()),
                bits=self.payload_bundle,
            )
        finally:
            # Withdraw the complete payload, not only valid, to avoid stale
            # override/flag side effects after the accepting edge.
            self.payload_bundle.drive(self.idle_payload)

    def quiesce(self) -> None:
        write_signal(self.valid, 0, "io_ldin_valid")
        self.payload_bundle.drive(self.idle_payload)


class LevelInputDriver(SignalDriver):
    """Owns persistent-level input ports for one role and drives legal idle."""

    def __init__(
        self,
        *,
        clock: Any,
        names: Iterable[str],
        signals: Iterable[Any],
        idle_values: Mapping[str, int] | None = None,
        name: str = "level_driver",
    ) -> None:
        self.clock = clock
        self.names = tuple(names)
        self.signal_map = dict(zip(self.names, signals))
        if len(self.signal_map) != len(self.names):
            raise ValueError("level driver names and signals differ in length")
        self.idle_values = {name: 0 for name in self.names}
        if idle_values:
            unknown = set(idle_values) - set(self.names)
            if unknown:
                raise KeyError(f"idle values for unowned ports: {sorted(unknown)}")
            self.idle_values.update(
                {name: _validate_value(name, value) for name, value in idle_values.items()}
            )
        super().__init__(list(signals), name=name)

    async def __aenter__(self) -> "LevelInputDriver":
        driver = await super().__aenter__()
        for name, value in self.idle_values.items():
            write_signal(self.signal_map[name], value, name)
        return driver

    def drive(self, values: Mapping[str, int]) -> None:
        unknown = set(values) - set(self.names)
        if unknown:
            raise KeyError(f"ports not owned by {self.name}: {sorted(unknown)}")
        for name, value in values.items():
            write_signal(self.signal_map[name], _validate_value(name, value), name)

    async def send(self, transaction: Mapping[str, int]) -> Any:
        if not isinstance(transaction, Mapping):
            raise TypeError("level driver send expects a field mapping")
        self.drive(transaction)
        return await ClockCycles(self.clock, 1)

    def read(self, name: str) -> int:
        if name not in self.signal_map:
            raise KeyError(f"port not owned by {self.name}: {name}")
        signal = self.signal_map[name]
        getter = getattr(signal, "U", None)
        return int(getter()) if callable(getter) else int(signal.value)

    def quiesce(self) -> None:
        for name, value in self.idle_values.items():
            write_signal(self.signal_map[name], value, name)


__all__ = ["LevelInputDriver", "LdinDriver", "ResetDriver"]
