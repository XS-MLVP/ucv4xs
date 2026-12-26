"""Input driver for BitMapFreeList_1.

Reuses Toffee's SyncSingleCycleDriver: it claims exactly the writable input
leaves, drives one cycle-stable request, waits for the next rising-edge
acceptance event, and then restores an explicit idle value. There is no
valid/ready handshake on this DUT; acceptance is the rising edge that samples
io_freeBitmap and io_allocateCount.
"""

from __future__ import annotations

from typing import Any

from toffee import SyncSingleCycleDriver

from transactions import ALL_FREE_BITMAP, BitMapCycleRequest


def encode_cycle_request(request: BitMapCycleRequest) -> dict[str, int]:
    if not isinstance(request, BitMapCycleRequest):
        raise TypeError(
            f"driver expects BitMapCycleRequest, got {type(request).__name__}"
        )
    return request.as_pins()


IDLE_INPUTS = {
    "reset": 0,
    "io_freeBitmap": ALL_FREE_BITMAP,
    "io_allocateCount": 0,
}


class BitMapCycleDriver(SyncSingleCycleDriver):
    """One-cycle input acceptance driver over the bound input Bundle."""

    def __init__(self, clock: Any, input_bits: Any, *, name: str = "bitmapfreelist_cycle_driver") -> None:
        super().__init__(
            clock,
            input_bits,
            idle=dict(IDLE_INPUTS),
            name=name,
            encoder=encode_cycle_request,
        )
