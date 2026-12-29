"""Reusable Toffee drivers for Slice request channels."""

from __future__ import annotations

from typing import Any, Callable, Iterable, Mapping

from toffee import (
    AsyncDriver,
    AsyncSingleCycleDriver,
    Bundle,
    DriveStable,
    drive_ready_valid,
)


class SliceLevelDriver(AsyncDriver[Mapping[str, int], Any]):
    """Claim level-controlled inputs and optionally drive a mapping."""

    def __init__(
        self,
        *,
        clock: Any,
        signals: Mapping[str, Any],
        name: str,
    ) -> None:
        self.clock = clock
        self._signals = dict(signals)
        super().__init__(tuple(self._signals.values()), name=name)

    async def _drive_one(self, levels: Mapping[str, int]):
        unknown = set(levels) - set(self._signals)
        if unknown:
            raise KeyError(f"unknown level signals: {sorted(unknown)}")
        for name, value in levels.items():
            if type(value) is not int:
                raise TypeError(f"{name} level must be an integer")
            self._signals[name].Set(value)
        return await DriveStable(self.clock)


class SliceReadyValidDriver(AsyncDriver[Any, Any]):
    """Drive one Slice producer channel with valid/ready hold semantics."""

    def __init__(
        self,
        *,
        clock: Any,
        channel_bundle: Bundle,
        payload_fields: Iterable[str],
        valid_pin: Any,
        ready_pin: Any,
        encoder: Callable[[Any], Mapping[str, int]],
        name: str,
    ) -> None:
        self.clock = clock
        self.valid_pin = valid_pin
        self.ready_pin = ready_pin
        self._encoder = encoder
        self.bits = Bundle(
            **{
                field: getattr(channel_bundle, field)
                for field in payload_fields
            },
            path=f"slice.{name}.bits",
        )
        # valid is deasserted until the helper acquires a drive slot. Payload
        # reset is explicit and follows the same direction-safe ownership path.
        self.valid_pin.Set(0)
        for pin in self.bits.values():
            pin.Set(0)
        signals = (self.valid_pin, *tuple(self.bits.values()))
        super().__init__(signals, name=name)

    async def _drive_one(self, request: Any):
        payload = dict(self._encoder(request))
        return await drive_ready_valid(
            self.clock,
            self.valid_pin,
            self.ready_pin,
            lambda: self.bits.drive(payload),
            bits=self.bits,
        )


def make_single_cycle_driver(
    *,
    clock: Any,
    bundle: Bundle,
    field_names: Iterable[str],
    name: str,
) -> AsyncSingleCycleDriver:
    """Create a one-cycle valid-only input driver with explicit zero idle."""
    idle = {field: 0 for field in field_names}
    return AsyncSingleCycleDriver(
        clock,
        bundle,
        idle=idle,
        name=name,
    )


__all__ = [
    "SliceLevelDriver",
    "SliceReadyValidDriver",
    "make_single_cycle_driver",
]
