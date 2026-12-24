"""All-lane sampling monitor for WbDataPath.

One snapshot captures all seven input lanes and all seven ``wb0``/``wb1`` output
lanes from the same post-edge observation point and returns an immutable
:class:`~env.transactions.CycleSnapshot`.  The same snapshot is fed to the
checker and (when enabled) functional coverage, so there is exactly one
consumer of the monitor response stream.

Why a custom :class:`toffee.Monitor` instead of ``SamplingMonitor``: on this
native ``XClock`` backend the phase triggers (``RisingEdge``/``DriveStable``)
deliver their capture *before* the sequential register update settles, so a
phase-triggered sampling monitor reads stale pre-edge ``wb0`` values.  The
environment therefore captures synchronously immediately after the driver's
one-cycle edge returns, when the registered outputs have settled and the driver
still holds the edge's request values.  All-lane capture is still one
synchronous operation and the response stream still has a single consumer.
"""

import asyncio

from toffee import Monitor, MonitorClosedError

from .bundle import LANES
from .transactions import CycleSnapshot


def _values(bundle, group, field):
    return tuple(int(bundle[group][lane][field].value) for lane in LANES)


def capture_snapshot(io, *, phase: str, tick: int) -> CycleSnapshot:
    """Read one immutable all-lane snapshot from the bound bundle."""

    return CycleSnapshot(
        phase=phase,
        tick=tick,
        reset=int(io["reset"].value),
        req_wen=_values(io, "wb_req", "wen"),
        req_pdest=_values(io, "wb_req", "pdest"),
        req_data=_values(io, "wb_req", "data"),
        wb0_wen=_values(io, "wb0", "wen"),
        wb0_pdest=_values(io, "wb0", "pdest"),
        wb0_data=_values(io, "wb0", "data"),
        wb1_data=_values(io, "wb1", "data"),
    )


class WbDataPathMonitor(Monitor):
    """Passive same-tick all-lane snapshot source with one consumer queue."""

    def __init__(self, io, *, capacity=64):
        if capacity <= 0:
            raise ValueError("monitor capacity must be positive")
        self.io = io
        self.capacity = capacity
        self._queue = asyncio.Queue(capacity)
        self._execution = None
        self._closed = False

    def start(self, execution):
        if self._closed:
            raise MonitorClosedError("monitor is closed; create a new instance")
        self._execution = execution
        return self

    def capture(self, *, phase="posedge") -> CycleSnapshot:
        """Capture all lanes synchronously and enqueue the immutable snapshot."""

        if self._closed:
            raise MonitorClosedError("monitor is closed")
        tick = 0 if self._execution is None else int(self._execution.backend.tick)
        snapshot = capture_snapshot(self.io, phase=phase, tick=tick)
        try:
            self._queue.put_nowait(snapshot)
        except asyncio.QueueFull as error:
            raise RuntimeError(
                f"monitor queue overflow (capacity={self.capacity})"
            ) from error
        return snapshot

    async def recv(self) -> CycleSnapshot:
        if self._closed and self._queue.empty():
            raise MonitorClosedError("monitor is closed")
        return await self._queue.get()

    async def aclose(self):
        self._closed = True
        while not self._queue.empty():
            self._queue.get_nowait()
            self._queue.task_done()


def build_monitor(io):
    """Build the single post-edge monitor over the bound port bundle."""

    return WbDataPathMonitor(io)
