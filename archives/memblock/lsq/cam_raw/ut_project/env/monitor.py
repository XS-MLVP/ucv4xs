"""Passive edge monitor capturing full input/output snapshots."""

from __future__ import annotations

from typing import Any

from toffee import Bundle, RisingEdge, SamplingMonitor

from transactions import (
    EdgeSnapshot,
    MaskSnapshot,
    QueryRequest,
    WriteBatch,
    WritePortCommand,
)


def _as_int(value: Any) -> int:
    as_int = getattr(value, "as_int", None)
    if callable(as_int):
        return int(as_int())
    raw = getattr(value, "value", value)
    return int(raw)


def decode_edge_snapshot(event: Any, root: Bundle) -> EdgeSnapshot:
    """Convert one live Bundle.sample() into immutable transaction snapshots."""
    sample = root.sample()
    writes = []
    for port_value in sample["write_ports"]:
        writes.append(WritePortCommand(
            bool(_as_int(port_value["wen"])),
            _as_int(port_value["waddr"]),
            _as_int(port_value["wdata"]),
        ))
    queries = sample["query_ports"]
    request = QueryRequest(
        tuple(_as_int(port_value["mdata"]) for port_value in queries),
        tuple(_as_int(port_value["check_line"]) for port_value in queries),
    )
    rows = []
    for port_value in sample["masks"]:
        rows.append(tuple(_as_int(slot) for slot in port_value["slots"]))
    return EdgeSnapshot(
        tick=int(getattr(event, "tick", -1)),
        clock=_as_int(sample["clock"]),
        write=WriteBatch(tuple(writes)),
        query=request,
        masks=MaskSnapshot(tuple(rows)),
    )


class EdgeMonitor(SamplingMonitor[EdgeSnapshot]):
    """Capture all write/query inputs and both 56-bit masks at every rising edge.

    The capture callback is synchronous and reads an immutable Bundle.sample().
    `last_snapshot` holds the same immutable snapshot returned to the monitor
    stream (latest-only, bounded capacity 1), so no unbounded queue can grow
    while the environment is running.
    """

    def __init__(self, clock: Any, root: Bundle, *, name: str = "edge_monitor") -> None:
        self.name = name
        self.root = root
        self.last_snapshot: EdgeSnapshot | None = None
        super().__init__(
            RisingEdge(clock),
            capture=self._capture,
            delivery="latest",
            capacity=1,
        )

    def _capture(self, event: Any) -> EdgeSnapshot:
        snapshot = decode_edge_snapshot(event, self.root)
        self.last_snapshot = snapshot
        return snapshot
