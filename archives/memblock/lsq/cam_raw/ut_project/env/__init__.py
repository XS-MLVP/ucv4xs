"""Transaction environment for the LqPAddrModule_1 CAM DUT.

The environment binds the real exported pins through the strict Toffee Bundle
mapping, owns one Toffee Execution with a single XCommClockBackend, drives
write/query inputs through claimed SignalDrivers, observes every rising edge
with a SamplingMonitor, and compares complete 2 x 56-bit masks with the
independent MaskChecker.  This DUT has no reset port and no valid/ready
handshake: writes are accepted at rising edges with a 2-edge visibility
latency, while queries are pure combinational and sampled at CombStable.
"""

from __future__ import annotations

import asyncio
from typing import Any

from toffee import Execution, RisingEdge, XCommClockBackend

from checker import MaskChecker
from dut.LqPAddrModule_1 import DUTLqPAddrModule_1
from transactions import (
    EdgeSnapshot,
    FinishResult,
    MaskSnapshot,
    QueryRequest,
    QueryResponse,
    WriteAcceptance,
    WriteBatch,
)

from .bundle import (
    KEY_WIDTH,
    NUM_ENTRIES,
    NUM_QUERY_PORTS,
    NUM_WRITE_PORTS,
    WADDR_WIDTH,
    BoundPorts,
    PortClaimConflict,
    PortMapError,
    PortOwnership,
    PortSpec,
    bind_dut_ports,
    validate_exported_ports,
)
from .driver import QueryDriver, WriteDriver
from .monitor import EdgeMonitor

__all__ = [
    "CamEnv",
    "DUTLqPAddrModule_1",
    "FinishResult",
    "INPUT_PINS",
    "BoundPorts",
    "KEY_WIDTH",
    "NUM_ENTRIES",
    "NUM_QUERY_PORTS",
    "NUM_WRITE_PORTS",
    "PortClaimConflict",
    "PortMapError",
    "PortOwnership",
    "PortSpec",
    "WADDR_WIDTH",
    "WriteAcceptance",
    "bind_dut_ports",
    "native_argv",
    "reset_inputs",
    "validate_exported_ports",
]

# Every writable input pin of the generated LqPAddrModule_1 top (no reset port).
INPUT_PINS = (
    "clock",
    "io_wen_0", "io_wen_1", "io_wen_2",
    "io_waddr_0", "io_waddr_1", "io_waddr_2",
    "io_wdata_0", "io_wdata_1", "io_wdata_2",
    "io_violationMdata_0", "io_violationMdata_1",
    "io_violationCheckLine_0", "io_violationCheckLine_1",
)


def native_argv(seed: int) -> list[str]:
    """Return the Verilator argv carrying the requested native random seed.

    VerilatedContext::commandArgs() skips argv[0], so argv[0] is a program
    name and the seed plusarg is parsed from the following element.
    """
    return ["LqPAddrModule_1", f"+verilator+seed+{int(seed)}"]


def reset_inputs(dut: DUTLqPAddrModule_1) -> None:
    """Drive every input pin to its idle value (this DUT has no reset port).

    Slots are uninitialised in hardware, so tests must still establish their
    own legal written state; this only clears pending write/query inputs.
    Input pins are switched to immediate writes first so the idle values are
    visible to the DUT before the first sampling edge instead of being queued
    as rise-write values.
    """
    for name in INPUT_PINS:
        signal = getattr(dut, name)
        as_imm = getattr(signal, "AsImmWrite", None)
        if name != "clock" and callable(as_imm):
            as_imm()
        signal.value = 0


class CamEnv:
    """Owns the single Execution, drivers, monitor and checker for one DUT."""

    def __init__(self, dut: DUTLqPAddrModule_1) -> None:
        self.dut = dut
        self.ports: BoundPorts = bind_dut_ports(dut)
        self.clock = self.ports.clock
        self.write_driver = WriteDriver(self.clock, self.ports.write_ports)
        self.query_driver = QueryDriver(self.ports.query_ports)
        self.edge_monitor = EdgeMonitor(self.clock, self.ports.root)
        self.checker = MaskChecker("LqPAddrModule_1.env")
        self._backend: XCommClockBackend | None = None
        self._execution: Execution | None = None
        self._lock = asyncio.Lock()
        self._last_write_snapshot: EdgeSnapshot | None = None
        self._pending_writes = 0

    async def __aenter__(self) -> "CamEnv":
        if self._execution is not None:
            raise RuntimeError("CamEnv cannot be entered twice")
        backend = XCommClockBackend(self.dut.GetXClock())
        execution = Execution(
            backend,
            drivers=(self.write_driver, self.query_driver),
            monitors=(self.edge_monitor,),
        )
        try:
            await execution.__aenter__()
        except BaseException:
            backend.close()
            raise
        self._backend = backend
        self._execution = execution
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        execution, self._execution = self._execution, None
        backend, self._backend = self._backend, None
        try:
            if execution is not None:
                await execution.__aexit__(exc_type, exc, traceback)
        finally:
            if backend is not None:
                backend.close()

    def _require_execution(self) -> Execution:
        if self._execution is None:
            raise RuntimeError("CamEnv must be entered with 'async with env:' first")
        return self._execution

    def _sample_masks(self) -> MaskSnapshot:
        rows = self.ports.sample_masks()
        return MaskSnapshot(rows)

    @property
    def last_snapshot(self) -> EdgeSnapshot | None:
        return self.edge_monitor.last_snapshot

    @property
    def outstanding_writes(self) -> int:
        """Accepted writes still awaiting their N+1 visibility rising edge."""
        return self._pending_writes

    async def reset(self) -> EdgeSnapshot:
        """Return all inputs to idle for one edge; does not clear CAM storage.

        Any previously accepted write is not cancelled: the idle rising edge
        lets it become visible and clears the outstanding-write counter.
        """
        self._require_execution()
        async with self._lock:
            await self.write_driver.send(WriteBatch.idle())
            self._pending_writes = 0
            await self.query_driver.send(QueryRequest.idle())
            snapshot = self.edge_monitor.last_snapshot
            if snapshot is None:
                raise RuntimeError("edge monitor did not capture the reset idle edge")
            return snapshot

    async def write(self, batch: WriteBatch) -> WriteAcceptance:
        """Issue one legal write batch and return acceptance evidence at edge N.

        The returned WriteAcceptance is not a response and not completion: its
        edge snapshot must capture exactly the issued request, and one more
        rising edge (N+1) is required before queries see the new key.
        """
        self._require_execution()
        if not isinstance(batch, WriteBatch):
            raise TypeError("env.write requires a WriteBatch")
        async with self._lock:
            await self.write_driver.send(batch)
            snapshot = self.edge_monitor.last_snapshot
            if snapshot is None:
                raise RuntimeError("edge monitor did not capture the write edge")
            acceptance = WriteAcceptance(request=batch, edge=snapshot)
            if not acceptance.accepted:
                raise RuntimeError(
                    "acceptance edge snapshot does not match the issued write request"
                )
            # Any earlier accepted batch has now had its next rising edge and
            # is visible; this new acceptance awaits its own N+1 edge.
            self._pending_writes = 1
            self._last_write_snapshot = snapshot
            return acceptance

    async def write_consecutive(
        self, batches: tuple[WriteBatch, ...] | list[WriteBatch]
    ) -> tuple[WriteAcceptance, ...]:
        """Issue legal write batches on consecutive rising edges (N, N+1, ...).

        Unlike write(), no idle rising edge is inserted between accepted
        requests.  This is the legal stimulus path for adjacent-cycle rewrite
        histories; each acceptance is bound to the edge snapshot that captured
        exactly its request.
        """
        self._require_execution()
        if isinstance(batches, WriteBatch):
            raise TypeError("write_consecutive requires a sequence of WriteBatch")
        batch_tuple = tuple(batches)
        if not batch_tuple:
            raise ValueError("write_consecutive requires at least one WriteBatch")
        for batch in batch_tuple:
            if not isinstance(batch, WriteBatch):
                raise TypeError("write_consecutive requires WriteBatch items")
        async with self._lock:
            acceptances: list[WriteAcceptance] = []

            def on_edge(_index: int, request: WriteBatch, _event: Any) -> None:
                snapshot = self.edge_monitor.last_snapshot
                if snapshot is None:
                    raise RuntimeError(
                        "edge monitor did not capture the consecutive write edge"
                    )
                acceptance = WriteAcceptance(request=request, edge=snapshot)
                if not acceptance.accepted:
                    raise RuntimeError(
                        "acceptance edge snapshot does not match the issued write request"
                    )
                acceptances.append(acceptance)

            await self.write_driver.send_consecutive(batch_tuple, on_edge=on_edge)
            if len(acceptances) != len(batch_tuple):
                raise RuntimeError(
                    "edge monitor did not capture every consecutive write edge"
                )
            self._pending_writes = 1
            self._last_write_snapshot = acceptances[-1].edge
            return tuple(acceptances)

    async def wait_edges(self, count: int = 1) -> EdgeSnapshot:
        """Advance exactly count rising edges with inputs unchanged."""
        self._require_execution()
        if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
            raise ValueError("count must be a positive integer")
        async with self._lock:
            for _ in range(count):
                await RisingEdge(self.clock)
            snapshot = self.edge_monitor.last_snapshot
            if snapshot is None:
                raise RuntimeError("edge monitor did not capture the waited edge")
            self._pending_writes = 0
            return snapshot

    async def query(self, request: QueryRequest) -> QueryResponse:
        """Drive both query ports, settle combinational outputs, sample masks."""
        self._require_execution()
        if not isinstance(request, QueryRequest):
            raise TypeError("env.query requires a QueryRequest")
        async with self._lock:
            await self.query_driver.send(request)
            masks = self._sample_masks()
            return QueryResponse(request=request, masks=masks)

    async def finish(self, drain_cycles: int = 2) -> FinishResult:
        """Drain accepted writes with idle inputs and report completion.

        The first idle write edge lets any pending accepted write become
        visible; drain_cycles additional rising edges then confirm stability.
        Finish never resets, invents responses or issues unrequested writes.
        """
        self._require_execution()
        if isinstance(drain_cycles, bool) or not isinstance(drain_cycles, int) or drain_cycles < 0:
            raise ValueError("drain_cycles must be a nonnegative integer")
        async with self._lock:
            await self.write_driver.send(WriteBatch.idle())
            for _ in range(drain_cycles):
                await RisingEdge(self.clock)
            snapshot = self.edge_monitor.last_snapshot
            if snapshot is None:
                raise RuntimeError("edge monitor did not capture the drained edge")
            self._pending_writes = 0
            idle_confirmed = all(not command.enabled for command in snapshot.write.ports)
            result = FinishResult(
                edge=snapshot,
                drain_cycles=drain_cycles,
                outstanding_writes=self._pending_writes,
                idle_inputs_confirmed=idle_confirmed,
            )
            if not result.complete:
                raise RuntimeError(
                    "finish did not reach completion: "
                    f"outstanding_writes={result.outstanding_writes}, "
                    f"idle_inputs_confirmed={result.idle_inputs_confirmed}"
                )
            return result
