"""Drivers for the DecodeStage transaction environment.

Each driver owns one interface direction.  The upstream driver is the only
producer of mop request pins; the rename driver is the only producer of
``out_uop_*_ready``; control, CSR and stall drivers own their respective input
pins.  No test may write these pins directly.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Dict, Tuple

from toffee import FallingEdge, RisingEdge, SignalDriver, SyncDriver

from .bundle import BoundPortBundle, DecodeStageBundles
from .transactions import ControlState, CsrConfig, MopRequest, StallReasons


def _as_int(value) -> int:
    raw = getattr(value, "value", value)
    return int(raw)


class DriverError(ValueError):
    """A driver request is outside the accepted transaction domain."""


@dataclass(frozen=True)
class MopOffer:
    """One mop offered on a specific upstream channel."""

    channel: int
    request: MopRequest

    def __post_init__(self) -> None:
        if not 0 <= self.channel < 8:
            raise DriverError(f"mop channel must be 0..7, got {self.channel}")


class UpstreamDriver(SyncDriver):
    """Drive the eight mop request channels through real ready/valid handshakes."""

    def __init__(self, clock, bundles: DecodeStageBundles, *, name: str = "upstream") -> None:
        self.clock = clock
        self.bundles = bundles
        signals = []
        for index in range(8):
            signals.extend(signal for _, signal in bundles.mop_request[index].bundle.leaves())
        super().__init__(signals, name=name, max_active=8)

    async def _drive_one(self, offer: MopOffer):
        bundle = self.bundles.mop_request[offer.channel]
        payload = offer.request.to_payload()
        declared = set(bundle.specs) - {"valid"}
        if set(payload) != declared:
            missing = declared - set(payload)
            extra = set(payload) - declared
            raise DriverError(
                f"mop channel {offer.channel} payload mismatch: missing={sorted(missing)} "
                f"extra={sorted(extra)}"
            )
        values = dict(payload)
        values["valid"] = 1
        try:
            await FallingEdge(self.clock)
            bundle.drive(values)
            while True:
                event = await RisingEdge(self.clock)
                ready = _as_int(self.bundles.mop_ready[offer.channel].sample()["ready"])
                if ready:
                    break
            await FallingEdge(self.clock)
            values["valid"] = 0
            bundle.drive(values)
            return event
        except asyncio.CancelledError:
            values["valid"] = 0
            bundle.drive(values)
            raise


class RenameDriver(SignalDriver):
    """Own and drive the eight downstream ``out_uop_*_ready`` pins."""

    def __init__(self, clock, bundles: DecodeStageBundles, *, name: str = "rename") -> None:
        self.clock = clock
        self.bundles = bundles
        self._mask = 0
        signals = [bundles.uop_ready[index]["ready"] for index in range(8)]
        super().__init__(signals, name=name)

    async def send(self, mask: int):
        if not 0 <= mask < (1 << 8):
            raise DriverError(f"rename ready mask must fit 8 bits, got {mask}")
        event = await FallingEdge(self.clock)
        self._mask = mask
        for index in range(8):
            self.bundles.uop_ready[index].drive({"ready": (mask >> index) & 1})
        return event

    async def set_bit(self, slot: int, value: int):
        if not 0 <= slot < 8:
            raise DriverError(f"uop slot must be 0..7, got {slot}")
        if value not in (0, 1):
            raise DriverError(f"ready value must be 0 or 1, got {value}")
        mask = (self._mask & ~(1 << slot)) | (value << slot)
        return await self.send(mask)

    @property
    def mask(self) -> int:
        return self._mask


class ControlDriver(SignalDriver):
    """Own reset and redirect control inputs."""

    def __init__(self, clock, bundles: DecodeStageBundles, *, name: str = "control") -> None:
        self.clock = clock
        self.bundles = bundles
        super().__init__([bundles.control["reset"], bundles.control["redirect_valid"]], name=name)

    async def send(self, state: ControlState):
        event = await FallingEdge(self.clock)
        self.bundles.control.drive(state.to_payload())
        return event


class CsrDriver(SignalDriver):
    """Own the real-time CSR/vtype/vstart configuration inputs."""

    def __init__(self, clock, bundles: DecodeStageBundles, *, name: str = "csr") -> None:
        self.clock = clock
        self.bundles = bundles
        signals = [signal for _, signal in bundles.csr.bundle.leaves()]
        super().__init__(signals, name=name)

    async def send(self, config: CsrConfig):
        event = await FallingEdge(self.clock)
        self.bundles.csr.drive(config.to_payload())
        return event


class StallDriver(SignalDriver):
    """Own the eight stall-reason inputs."""

    def __init__(self, clock, bundles: DecodeStageBundles, *, name: str = "stall") -> None:
        self.clock = clock
        self.bundles = bundles
        signals = [bundles.stall_in[f"reason_{index}"] for index in range(8)]
        super().__init__(signals, name=name)

    async def send(self, reasons: StallReasons):
        event = await FallingEdge(self.clock)
        self.bundles.stall_in.drive(reasons.to_payload())
        return event
