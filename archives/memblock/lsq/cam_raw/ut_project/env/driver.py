"""Clocked write and combinational query drivers for the CAM DUT.

Each driver owns a disjoint set of real input pins through Toffee's
SignalDriver claim mechanism, so duplicate ownership fails at the Execution
boundary.  Inputs are driven only through the verified Bundle objects.

Driver phases are intentionally explicit:
- Write request issue happens on the falling stable phase before rising edge N.
- Write acceptance happens at rising edge N; the driver returns that rising
  edge event and restores idle write inputs after the following falling edge so
  the same request is never accepted twice.
- Query request issue is combinational: both query ports are driven and the
  driver returns after CombStable, so the environment samples the response in
  the same stable window without any extra clock Step.
"""

from __future__ import annotations

from typing import Any, Callable

from toffee import Bundle, CombStable, FallingEdge, RisingEdge, SyncDriver

from transactions import QueryRequest, WriteBatch


class WriteDriver(SyncDriver[WriteBatch]):
    """Drive all three write ports for one rising-edge acceptance.

    The batch is applied on the falling stable phase so it is stable before the
    next rising edge N.  The write pins return to idle right after the sampling
    edge N (after the monitor has synchronously captured the edge snapshot), so
    the same transaction is never accepted on a later edge.
    """

    def __init__(self, clock, write_ports: tuple[Bundle, ...], *, name: str = "write_driver") -> None:
        self.clock = clock
        self.write_ports = tuple(write_ports)
        signals = [
            signal
            for bundle in self.write_ports
            for _, signal in bundle.leaves()
        ]
        super().__init__(signals, name=name, max_active=1)

    def _drive(self, batch: WriteBatch) -> None:
        values = batch.as_bundle()
        for port, bundle in enumerate(self.write_ports):
            bundle.drive(values[port])

    async def _drive_one(self, request: WriteBatch):
        if not isinstance(request, WriteBatch):
            raise TypeError("WriteDriver accepts WriteBatch transactions")
        await FallingEdge(self.clock)
        self._drive(request)
        try:
            event = await RisingEdge(self.clock)
            await FallingEdge(self.clock)
            return event
        finally:
            self._drive(WriteBatch.idle())

    async def send_consecutive(
        self,
        requests: tuple[WriteBatch, ...],
        on_edge: Callable[[int, WriteBatch, Any], None] | None = None,
    ) -> tuple[Any, ...]:
        """Drive one legal batch on each consecutive rising edge (N, N+1, ...).

        Used by the adjacent-cycle rewrite scenario: every request is driven on
        the falling stable phase immediately before its own rising acceptance
        edge, with no idle rising edge inserted between accepted writes.  The
        driver still owns the real write pins and restores idle afterwards.
        Returns the acceptance events in the same order as ``requests``.
        """
        if not requests:
            raise ValueError("send_consecutive requires at least one WriteBatch")
        for request in requests:
            if not isinstance(request, WriteBatch):
                raise TypeError("WriteDriver accepts WriteBatch transactions")
        self._claim()
        events = []
        await FallingEdge(self.clock)
        try:
            self._drive(requests[0])
            for index, request in enumerate(requests):
                event = await RisingEdge(self.clock)
                events.append(event)
                if on_edge is not None:
                    on_edge(index, request, event)
                if index + 1 < len(requests):
                    await FallingEdge(self.clock)
                    self._drive(requests[index + 1])
            await FallingEdge(self.clock)
            return tuple(events)
        finally:
            self._drive(WriteBatch.idle())


class QueryDriver(SyncDriver[QueryRequest]):
    """Drive both combinational query ports and settle combinational outputs."""

    def __init__(self, query_ports: tuple[Bundle, ...], *, name: str = "query_driver") -> None:
        self.query_ports = tuple(query_ports)
        signals = [
            signal
            for bundle in self.query_ports
            for _, signal in bundle.leaves()
        ]
        super().__init__(signals, name=name, max_active=1)

    def _drive(self, request: QueryRequest) -> None:
        values = request.as_bundle()
        for port, bundle in enumerate(self.query_ports):
            bundle.drive(values[port])

    async def _drive_one(self, request: QueryRequest):
        if not isinstance(request, QueryRequest):
            raise TypeError("QueryDriver accepts QueryRequest transactions")
        self._drive(request)
        return await CombStable()
