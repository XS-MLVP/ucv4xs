"""Rising-edge monitor for BitMapFreeList.

At every ``RisingEdge(clock)`` the monitor synchronously samples the request
inputs, reset, and candidate outputs into one immutable ``CycleObservation``.
Empirical/contract timing: the captured candidate outputs are the pre-update
values visible for the cycle being closed (matching the spec statement that
the rising edge samples inputs and advances state for the next cycle).  The
consumer compares this snapshot and only then applies the request to its
independent model state.
"""

from __future__ import annotations

from typing import Any

from toffee import Bundle, RisingEdge, SamplingMonitor

from env.bundle import BitMapFreeListBundle
from transactions import CandidateSnapshot, CycleObservation, CycleRequest


class CandidateMonitor(SamplingMonitor):
    """Lossless per-edge snapshot of all relevant BitMapFreeList channels."""

    def __init__(
        self,
        clock: Any,
        bundle: BitMapFreeListBundle,
        *,
        delivery: str = "lossless",
        capacity: int = 64,
    ) -> None:
        self._clock = clock
        self._bundle = bundle
        self._request_view = bundle.request_inputs
        self._candidate_view = bundle.candidate_outputs
        self._control_view = Bundle(
            {"reset": bundle["reset"]}, path="bitmapfreelist.control"
        )
        super().__init__(
            RisingEdge(clock),
            capture=self._capture,
            delivery=delivery,
            capacity=capacity,
        )

    def _capture(self, event: Any) -> CycleObservation:
        request_snapshot = self._request_view.sample()
        candidate_snapshot = self._candidate_view.sample()
        control_snapshot = self._control_view.sample()
        outputs = CandidateSnapshot(
            allocate_slots=tuple(
                int(candidate_snapshot[f"io_allocateSlot_{index}"])
                for index in range(3)
            ),
            can_allocate=tuple(
                bool(int(candidate_snapshot[f"io_canAllocate_{index}"]))
                for index in range(3)
            ),
            tick=int(event.tick),
            phase=str(event.phase),
        )
        request = CycleRequest(
            free_bitmap=int(request_snapshot["io_freeBitmap"]),
            allocate_count=int(request_snapshot["io_allocateCount"]),
        )
        return CycleObservation(
            tick=int(event.tick),
            phase=str(event.phase),
            reset=bool(int(control_snapshot["reset"])),
            request=request,
            outputs=outputs,
        )
