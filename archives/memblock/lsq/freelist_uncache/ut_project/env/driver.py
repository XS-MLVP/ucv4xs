"""Single input driver for BitMapFreeList_3.

The driver has unique ownership (claim) of `reset`, `io_freeBitmap` and
`io_allocateCount`.  It never drives outputs or the clock.  Input pins use
immediate write mode so values driven at the current stable phase are sampled
by the DUT on the next rising edge; `send()` drives one CycleRequest and
waits for exactly one rising edge via Toffee `ClockCycles` (no raw Step).
"""

from __future__ import annotations

from typing import Any

from toffee import ClockCycles, SyncDriver
from toffee.data import drive_data

from env.bundle import DUTPortBundle
from transactions import CycleRequest, coerce_request


class BitMapFreeListDriver(SyncDriver[CycleRequest]):
    """Owns and drives the DUT input bundle; awaits one rising edge per send."""

    def __init__(
        self,
        port_bundle: DUTPortBundle,
        clock: Any,
        *,
        name: str = "bitmap_freelist.driver",
    ) -> None:
        self.port_bundle = port_bundle
        self.clock = clock
        self.bits = port_bundle.driver
        signals = tuple(signal for _, signal in self.bits.leaves())
        super().__init__(signals, name=name, max_active=1)
        self._last_request: CycleRequest | None = None
        for path, signal in self.bits.leaves():
            immediate = getattr(signal, "AsImmWrite", None)
            if not callable(immediate):
                raise TypeError(
                    f"driver-owned input {path!r} does not support AsImmWrite()"
                )
            immediate()

    @property
    def last_request(self) -> CycleRequest | None:
        return self._last_request

    def drive_only(self, request: Any) -> CycleRequest:
        """Drive one input beat without advancing the clock (async reset setup)."""
        normalized = coerce_request(request)
        self._claim()
        drive_data(self.bits, normalized.drive_mapping(), self.name)
        self._last_request = normalized
        return normalized

    async def _drive_one(self, request: Any):
        normalized = coerce_request(request)
        drive_data(self.bits, normalized.drive_mapping(), self.name)
        self._last_request = normalized
        return await ClockCycles(self.clock, 1)
