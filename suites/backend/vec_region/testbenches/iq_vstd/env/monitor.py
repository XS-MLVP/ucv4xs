"""Deterministic sampler for the IssueQueueVstd output channels.

Toffee's subscription-based ``SamplingMonitor`` re-arms a clock trigger for
every cycle and therefore keeps Execution clock work alive between explicit
test steps. IssueQueueVstd has no ready handshake and must be advanced only by
the environment's single step point, so this monitor keeps the same immutable
Transfer/recv contract but is fed by that one advance path instead of a
free-running subscription.
"""

from __future__ import annotations

import asyncio

from toffee import Monitor, MonitorClosedError, Transfer


class IssueQueueMonitor(Monitor):
    """Record one immutable output observation per advanced clock cycle."""

    def __init__(self, capacity=256):
        if capacity <= 0:
            raise ValueError("monitor capacity must be positive")
        self.capacity = capacity
        self._queue = asyncio.Queue(capacity)
        self._execution = None
        self._closed = False

    def start(self, execution):
        if self._closed:
            raise MonitorClosedError("monitor is closed; create a new instance")
        if self._execution is not None:
            raise RuntimeError("monitor is already started")
        if execution.reactor is None:
            raise RuntimeError("monitor requires an active Execution")
        self._execution = execution
        return self

    def record(self, event, observation):
        if self._closed:
            raise MonitorClosedError("monitor is closed")
        try:
            self._queue.put_nowait(Transfer(event, observation))
        except asyncio.QueueFull as error:
            raise RuntimeError(
                "monitor queue overflow (capacity=%d)" % self.capacity
            ) from error

    def pending(self):
        return self._queue.qsize()

    async def recv(self):
        while True:
            if not self._queue.empty():
                return self._queue.get_nowait()
            if self._closed:
                raise MonitorClosedError("monitor is closed")
            await asyncio.sleep(0)

    async def aclose(self):
        self._closed = True
        self._execution = None
