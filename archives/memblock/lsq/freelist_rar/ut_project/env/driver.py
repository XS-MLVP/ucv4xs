"""Input drivers for BitMapFreeList, built on Toffee SyncDriver.

Ownership:
- ``CallerDriver`` is the single owner of ``io_freeBitmap`` and
  ``io_allocateCount`` (channel "request").
- ``ResetDriver`` is the single owner of ``reset`` (channel "control").
- ``clock`` is owned by the single Execution clock backend, never driven here.

Both drivers are ``SignalDriver`` subclasses, so Toffee's reactor rejects a
second driver claiming the same native signal when the Execution starts.
``CallerDriver`` drives one request before the rising edge and awaits the
acceptance edge through ``ClockCycles``; after acceptance it leaves
``io_allocateCount=0`` and keeps the last legal bitmap.  Tests that need an
idle edge must send an explicit ``CycleRequest(bitmap, 0)`` via the environment
so the bitmap stays legal for the current window/reserved state.
"""

from __future__ import annotations

from typing import Any

from toffee import Bundle, ClockCycles, SyncDriver, SyncSingleCycleDriver
from toffee.data import drive_data

from transactions import CycleRequest, MAX_FREE_BITMAP

INITIAL_FREE_BITMAP = 0x3F  # low 6 bits: reset window [0..5] is reserved


class CallerDriver(SyncDriver[CycleRequest]):
    """Single owner of io_freeBitmap/io_allocateCount; one request per edge."""

    def __init__(
        self,
        clock: Any,
        request_inputs: Bundle,
        *,
        name: str = "caller_driver",
        initial_free_bitmap: int = INITIAL_FREE_BITMAP,
    ) -> None:
        if not 0 <= int(initial_free_bitmap) <= MAX_FREE_BITMAP:
            raise ValueError("initial_free_bitmap must fit in 96 bits")
        self.clock = clock
        self.bits = request_inputs
        self._idle_bitmap = int(initial_free_bitmap)
        super().__init__(
            (
                request_inputs["io_freeBitmap"],
                request_inputs["io_allocateCount"],
            ),
            name=name,
        )

    async def __aenter__(self) -> "CallerDriver":
        driver = await super().__aenter__()
        self.drive_idle()
        return driver

    def drive_idle(self) -> None:
        """Drive the current legal idle values (bitmap held, count cleared)."""

        if not self._claimed:
            raise RuntimeError("caller driver must be entered before driving")
        drive_data(
            self.bits,
            {"io_freeBitmap": self._idle_bitmap, "io_allocateCount": 0},
            self.name,
        )

    def set_idle_bitmap(self, free_bitmap: int) -> None:
        """Set and immediately drive the idle bitmap (used before reset)."""

        if not 0 <= int(free_bitmap) <= MAX_FREE_BITMAP:
            raise ValueError("idle free_bitmap must fit in 96 bits")
        self._idle_bitmap = int(free_bitmap)
        self.drive_idle()

    def offer(self, request: CycleRequest) -> None:
        """Launch one validated request onto the request channel.

        This is the launch/offer stage: it drives the request values for the
        next rising edge without advancing time and does not imply acceptance
        by the DUT.
        """

        if not isinstance(request, CycleRequest):
            raise TypeError("caller driver requires a CycleRequest")
        if not self._claimed:
            raise RuntimeError("caller driver must be entered before driving")
        drive_data(self.bits, request.as_drive(), self.name)

    async def accept_edge(self, request: CycleRequest) -> Any:
        """Wait for the next rising edge (acceptance) and leave idle values."""

        if not isinstance(request, CycleRequest):
            raise TypeError("caller driver requires a CycleRequest")
        try:
            event = await ClockCycles(self.clock, 1)
        finally:
            self._idle_bitmap = request.free_bitmap
            drive_data(
                self.bits,
                {"io_freeBitmap": self._idle_bitmap, "io_allocateCount": 0},
                self.name,
            )
        return event

    async def _drive_one(self, request: CycleRequest) -> Any:
        self.offer(request)
        return await self.accept_edge(request)


def _encode_reset(value: Any) -> dict[str, int]:
    if value not in (0, 1, False, True):
        raise ValueError(f"reset value must be 0 or 1, got {value!r}")
    return {"reset": 1 if value else 0}


class ResetDriver(SyncSingleCycleDriver):
    """Single owner of the active-high asynchronous reset input."""

    def __init__(self, clock: Any, reset_signal: Any, *, name: str = "reset_driver") -> None:
        bits = Bundle({"reset": reset_signal}, path="bitmapfreelist.reset")
        super().__init__(
            clock,
            bits,
            idle={"reset": 0},
            name=name,
            encoder=_encode_reset,
        )
