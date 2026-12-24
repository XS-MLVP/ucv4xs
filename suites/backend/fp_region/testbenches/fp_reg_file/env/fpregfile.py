"""Transaction-level environment for the real FpRegFile DUT.

One ``Execution`` owns the single :class:`XCommClockBackend`, one
``SyncSingleCycleDriver`` for the data inputs and one passive output monitor.
The environment is the only clock advancer: a cycle drives every read address
and write port, waits exactly one rising edge, forces combinational settling and
then compares an immutable post-edge snapshot against the independent oracle.
No reset and no response compensation exist in this DUT or in this environment.
"""

from __future__ import annotations

import asyncio
from typing import Iterable, Optional, Sequence, Tuple

from toffee import CombStable, Execution, SyncSingleCycleDriver, XCommClockBackend

from suites.backend.fp_region.testbenches.fp_reg_file.env.checker import FpRegFileChecker
from suites.backend.fp_region.testbenches.fp_reg_file.env.coverage_bridge import CycleCoverage
from suites.backend.fp_region.testbenches.fp_reg_file.env.monitor import FpRegFileOutputMonitor
from suites.backend.fp_region.testbenches.fp_reg_file.env.oracle import FpRegFileOracle
from suites.backend.fp_region.testbenches.fp_reg_file.env.ports import PORT_GROUPS, FpRegFilePorts
from suites.backend.fp_region.testbenches.fp_reg_file.env.transactions import (
    CycleObservation,
    ReadRequest,
    ReadResponse,
    TransactionContractError,
    WriteRequest,
    normalize_read_addresses,
    normalize_writes,
)

WRITE_IDLE = tuple(WriteRequest(port, 0, 0, wen=False) for port in range(7))


class FpRegFileEnv:
    """Drive and check real FpRegFile transactions."""

    def __init__(
        self,
        dut,
        *,
        oracle=None,
        record_coverage: bool = True,
        capture_coverage: bool = True,
    ):
        self.dut = dut
        self.dut.InitClock("clock")
        self.ports = FpRegFilePorts(dut)
        self._immediate_inputs()
        self.oracle = oracle if oracle is not None else FpRegFileOracle()
        self.monitor = FpRegFileOutputMonitor(self.ports)
        self.checker = FpRegFileChecker()
        self.backend = XCommClockBackend(dut.GetXClock())
        self.driver = SyncSingleCycleDriver(
            self.ports.clock,
            self.ports.drive,
            idle=self._idle_values(None),
            name="FpRegFile.cycle",
        )
        self.coverage = (
            CycleCoverage(capture=capture_coverage) if record_coverage else None
        )
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        self._entered = False
        self._in_cycle = False
        self._index = 0
        self._last_read: Optional[Tuple[int, ...]] = None
        self._age: dict[int, int] = {}
        self._pending_writes: list[WriteRequest] = []
        self._pending_reads: dict[int, ReadRequest] = {}
        self._offered_writes = 0
        self._accepted_writes = 0
        self._completed_writes = 0
        self._offered_reads = 0
        self._accepted_reads = 0
        self._completed_reads = 0

    def _immediate_inputs(self) -> None:
        for group in ("read_addr", "write_wen", "write_addr", "write_data"):
            for name in PORT_GROUPS[group]:
                getattr(self.dut, name).AsImmWrite()

    def _idle_values(self, read_addrs: Optional[Sequence[int]]) -> dict:
        reads = list(read_addrs) if read_addrs is not None else [0] * 14
        return {
            "read_addr": reads,
            "write": [item.drive_value() for item in WRITE_IDLE],
        }

    async def __aenter__(self) -> "FpRegFileEnv":
        if self._entered:
            raise RuntimeError("FpRegFileEnv cannot be entered twice")
        self.ports.claims.claim(self.backend, PORT_GROUPS["clock"], "drive")
        self.ports.claim_inputs(
            self.driver, ["read_addr", "write_wen", "write_addr", "write_data"]
        )
        self.ports.claim_outputs(self.monitor, ["read_data", "debug"])
        try:
            await self.execution.__aenter__()
            self.ports.drive.drive(self._idle_values(None))
        except BaseException:
            self.ports.release(self.backend)
            self.ports.release(self.driver)
            self.ports.release(self.monitor)
            raise
        self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        self._entered = False
        try:
            await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            self.ports.release(self.backend)
            self.ports.release(self.driver)
            self.ports.release(self.monitor)

    def _drive_values(
        self,
        writes: Tuple[WriteRequest, ...],
        read_addrs: Tuple[int, ...],
    ) -> dict:
        by_port = {item.port: item for item in writes}
        values = [
            by_port.get(port, WRITE_IDLE[port]).drive_value() for port in range(7)
        ]
        return {"read_addr": list(read_addrs), "write": values}

    def _check_pre(self, snapshot, last_read: Optional[Tuple[int, ...]]) -> None:
        if last_read is None:
            for port in range(14):
                self.checker.skip_uninitialized(
                    "cycle=%d read_pre[%d] first latch" % (self._index, port)
                )
            return
        for port, addr in enumerate(last_read):
            expected = self.oracle.value(addr)
            if expected is None:
                self.checker.skip_uninitialized(
                    "cycle=%d read_pre[%d] addr=%d" % (self._index, port, addr)
                )
                continue
            self.checker.check(
                expected,
                snapshot.read_data[port],
                "cycle=%d read_pre[%d] addr=%d" % (self._index, port, addr),
            )

    def _check_post(self, snapshot, read_addrs: Tuple[int, ...]) -> None:
        for port, addr in enumerate(read_addrs):
            expected = self.oracle.value(addr)
            if expected is None:
                self.checker.skip_uninitialized(
                    "cycle=%d read_post[%d] addr=%d" % (self._index, port, addr)
                )
                continue
            self.checker.check(
                expected,
                snapshot.read_data[port],
                "cycle=%d read_post[%d] addr=%d" % (self._index, port, addr),
            )
        for addr in self.oracle.known_addresses():
            self.checker.check(
                int(self.oracle.value(addr)),
                snapshot.debug[addr],
                "cycle=%d debug[%d]" % (self._index, addr),
            )

    def _update_ages(self, written: set) -> None:
        for addr in self.oracle.known_addresses():
            if addr in written:
                self._age[addr] = 0
            else:
                self._age[addr] = self._age.get(addr, 0) + 1

    async def cycle(
        self,
        writes: Iterable[WriteRequest] = (),
        read_addrs: Optional[object] = None,
        *,
        wall_timeout: float = 10.0,
    ) -> CycleObservation:
        """Drive one cycle, sample it and compare it against the oracle."""

        if not self._entered:
            raise RuntimeError("enter the environment before driving cycles")
        if self._in_cycle:
            raise RuntimeError("cycles must not overlap")
        write_requests = normalize_writes(writes)
        if read_addrs is None:
            if self._last_read is None:
                raise TransactionContractError(
                    "explicit read addresses are required on the first cycle"
                )
            addresses = self._last_read
        else:
            addresses = normalize_read_addresses(read_addrs)
        started = (self.checker.checked, self.checker.skipped_uninitialized)
        self._in_cycle = True
        try:
            pre = self.monitor.capture()
            self._check_pre(pre, self._last_read)
            await asyncio.wait_for(
                self.driver.send(self._drive_values(write_requests, addresses)),
                timeout=wall_timeout,
            )
            await asyncio.wait_for(CombStable(), timeout=wall_timeout)
            post = self.monitor.capture()
            newly = self.oracle.apply(write_requests)
            self._check_post(post, addresses)
            written = {item.addr for item in write_requests if item.wen}
            self._update_ages(written)
            checked = self.checker.checked - started[0]
            skipped = self.checker.skipped_uninitialized - started[1]
            read_requests = tuple(
                ReadRequest(port, addr) for port, addr in enumerate(addresses)
            )
            responses = tuple(
                ReadResponse(port, addr, post.read_data[port])
                for port, addr in enumerate(addresses)
            )
            pre_responses = ()
            if self._last_read is not None:
                pre_responses = tuple(
                    ReadResponse(port, self._last_read[port], pre.read_data[port])
                    for port in range(14)
                )
            observation = CycleObservation(
                index=self._index,
                read_addrs=addresses,
                writes=write_requests,
                pre_read_data=pre.read_data,
                post_read_data=post.read_data,
                debug=post.debug,
                checked=checked,
                skipped_uninitialized=skipped,
                newly_initialized=newly,
                read_requests=read_requests,
                pre_responses=pre_responses,
                responses=responses,
            )
            if self.coverage is not None:
                self.coverage.record(
                    observation, self.oracle, self._last_read, self._age
                )
            self._last_read = addresses
            self._index += 1
            return observation
        finally:
            self._in_cycle = False

    def emit_write(
        self, *, port: int, addr: int, data: int, wen: bool = True
    ) -> WriteRequest:
        """Validate and queue a write request; no pin is driven yet."""

        if not self._entered:
            raise RuntimeError("enter the environment before emitting transactions")
        request = WriteRequest(port=port, addr=addr, data=data, wen=wen)
        self._pending_writes.append(request)
        return request

    def produce_write(self, **fields) -> WriteRequest:
        """Alias for :meth:`emit_write` with an explicit field set."""

        return self.emit_write(**fields)

    def emit_read(self, *, port: int, addr: int) -> ReadRequest:
        """Validate and queue a read address for the next rising edge."""

        if not self._entered:
            raise RuntimeError("enter the environment before emitting transactions")
        request = ReadRequest(port=port, addr=addr)
        if request.port in self._pending_reads:
            raise TransactionContractError(
                "read port %d already has a pending request" % request.port
            )
        self._pending_reads[request.port] = request
        return request

    def produce_read(self, **fields) -> ReadRequest:
        """Alias for :meth:`emit_read` with an explicit field set."""

        return self.emit_read(**fields)

    @property
    def outstanding_writes(self) -> Tuple[WriteRequest, ...]:
        return tuple(self._pending_writes)

    @property
    def outstanding_reads(self) -> Tuple[ReadRequest, ...]:
        return tuple(self._pending_reads.values())

    @staticmethod
    def response(observation: CycleObservation, port: int) -> ReadResponse:
        """Return the post-edge response of one read port."""

        return observation.response(port)

    @staticmethod
    def pre_response(observation: CycleObservation, port: int) -> ReadResponse:
        """Return the pre-edge response of one read port."""

        return observation.pre_response(port)

    async def accept(
        self,
        *,
        read_addrs: Optional[object] = None,
        wall_timeout: float = 10.0,
    ) -> CycleObservation:
        """Advance exactly one rising edge and consume pending requests.

        Pending writes are committed on the edge and pending reads replace the
        corresponding read address.  Read ports without a pending request keep
        their previous address.  The returned observation carries the post-edge
        read responses; there is no separate write response channel.
        """

        if not self._entered:
            raise RuntimeError("enter the environment before accepting transactions")
        if self._in_cycle:
            raise RuntimeError("cycles must not overlap")
        pending_writes = tuple(self._pending_writes)
        pending_reads = dict(self._pending_reads)
        if read_addrs is None:
            if self._last_read is None:
                if len(pending_reads) != 14:
                    raise TransactionContractError(
                        "explicit read addresses or all 14 pending reads are "
                        "required on the first cycle"
                    )
                base = [0] * 14
            else:
                base = list(self._last_read)
            for port, request in pending_reads.items():
                base[port] = request.addr
            addresses = tuple(base)
        else:
            base = list(normalize_read_addresses(read_addrs))
            for port, request in pending_reads.items():
                base[port] = request.addr
            addresses = tuple(base)
        try:
            observation = await self.cycle(
                pending_writes, addresses, wall_timeout=wall_timeout
            )
        finally:
            self._pending_writes.clear()
            self._pending_reads.clear()
        active = tuple(item for item in pending_writes if item.wen)
        self._offered_writes += len(pending_writes)
        self._accepted_writes += len(active)
        self._completed_writes += len(active)
        self._offered_reads += len(pending_reads)
        self._accepted_reads += len(pending_reads)
        self._completed_reads += len(pending_reads)
        return observation

    async def write(self, port: int, addr: int, data: int, *, wall_timeout: float = 10.0):
        """Commit one write and let every read port observe the written address."""

        self.emit_write(port=port, addr=addr, data=data)
        for read_port in range(14):
            self.emit_read(port=read_port, addr=addr)
        return await self.accept(wall_timeout=wall_timeout)

    async def read(self, addr: int, *, wall_timeout: float = 10.0):
        """Latch one address on all read ports for one cycle."""

        for read_port in range(14):
            self.emit_read(port=read_port, addr=addr)
        return await self.accept(wall_timeout=wall_timeout)

    async def settle(
        self, cycles: int = 1, read_addrs: Optional[object] = None, *, wall_timeout: float = 10.0
    ):
        """Advance idle cycles while holding the requested read addresses."""

        if cycles < 1:
            raise ValueError("settle cycles must be positive")
        observations = []
        for _ in range(cycles):
            observations.append(
                await self.cycle((), read_addrs, wall_timeout=wall_timeout)
            )
        return tuple(observations)

    async def finish(self) -> dict:
        """Finish a scenario without resetting the DUT or inventing responses."""

        if self._in_cycle:
            raise RuntimeError("cannot finish during a cycle")
        if self._pending_writes or self._pending_reads:
            raise TransactionContractError(
                "finish with outstanding transactions: %d write request(s), "
                "%d read request(s)"
                % (len(self._pending_writes), len(self._pending_reads))
            )
        return self.stats()

    async def end(self) -> dict:
        """Alias for :meth:`finish`."""

        return await self.finish()

    def stats(self) -> dict:
        return {
            "cycles": self._index,
            "checked": self.checker.checked,
            "skipped_uninitialized": self.checker.skipped_uninitialized,
            "offered_writes": self._offered_writes,
            "accepted_writes": self._accepted_writes,
            "completed_writes": self._completed_writes,
            "offered_reads": self._offered_reads,
            "accepted_reads": self._accepted_reads,
            "completed_reads": self._completed_reads,
            "outstanding_writes": len(self.outstanding_writes),
            "outstanding_reads": len(self.outstanding_reads),
        }
