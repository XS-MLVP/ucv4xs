"""BankedDataArray transaction environment.

Owns one native DUT per test, the validated Toffee Bundle port map, one
`Execution` with `XCommClockBackend(dut.GetXClock())`, the unique-owner
drivers (`env/driver.py`), one per-rising-edge `SamplingMonitor`, the
independent checker/model (`checker.py`, `model.py`) and the functional
coverage groups (`coverage.py`).  Tests call the transaction methods below
and never drive or poll physical pins directly.
"""

from __future__ import annotations

import asyncio
import contextlib
from pathlib import Path
from typing import Any, Iterable, Optional

from toffee import (
    ClockCycles,
    Execution,
    MonitorClosedError,
    RisingEdge,
    SamplingMonitor,
    XCommClockBackend,
)

from dut.BankedDataArray import DUTBankedDataArray
from model import BankedDataArrayModel
from checker import BankedDataArrayChecker, CheckerMismatch
from transactions import (
    NUM_READ_PORTS,
    ReadOutcome,
    ReadResponse,
    ReadlineControl,
    ReadlineRequest,
    ReadlineResponse,
    ReadRequest,
    WriteOutcome,
    WriteRequest,
)

from .bundle import Bundle, BundleContractError, PORT_SPECS, bind_dut_bundle, ownership_table
from .driver import (
    DriverTimeoutError,
    ReadDriver,
    ReadlineDriver,
    SidebandDriver,
    WriteDriver,
)

try:
    from coverage import BankedDataArrayCoverage
except ImportError:  # pragma: no cover - fallback when coverage module is shadowed
    import importlib.util

    _cov_path = Path(__file__).resolve().parent.parent / "coverage.py"
    _spec = importlib.util.spec_from_file_location("bda_coverage", _cov_path)
    _mod = importlib.util.module_from_spec(_spec)
    assert _spec.loader is not None
    _spec.loader.exec_module(_mod)
    BankedDataArrayCoverage = _mod.BankedDataArrayCoverage


class BankedDataArrayEnv:
    """Transaction environment bound to one native BankedDataArray DUT."""

    def __init__(self, dut: DUTBankedDataArray):
        self.dut = dut
        self.bundle = bind_dut_bundle(dut)
        self.port_specs = PORT_SPECS
        self.ownership = ownership_table()
        self.model = BankedDataArrayModel()
        self.coverage = BankedDataArrayCoverage()
        self.checker = BankedDataArrayChecker(self.model, self.coverage)
        self.backend: Optional[XCommClockBackend] = None
        self.execution: Optional[Execution] = None
        self.monitor: Optional[SamplingMonitor] = None
        self.write_driver: Optional[WriteDriver] = None
        self.read_driver: Optional[ReadDriver] = None
        self.readline_driver: Optional[ReadlineDriver] = None
        self.sideband_driver: Optional[SidebandDriver] = None
        self._consumer_task: Optional[asyncio.Task[Any]] = None
        self._checker_error: Optional[BaseException] = None
        self._started = False

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def start(self) -> "BankedDataArrayEnv":
        if self._started:
            raise RuntimeError("environment is already started")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.write_driver = WriteDriver(self.bundle, self.dut.clock)
        self.read_driver = ReadDriver(self.bundle, self.dut.clock)
        self.readline_driver = ReadlineDriver(self.bundle, self.dut.clock)
        self.sideband_driver = SidebandDriver(self.bundle)
        self.monitor = SamplingMonitor(
            RisingEdge(self.dut.clock),
            capture=self._capture_snapshot,
            delivery="lossless",
            capacity=1024,
        )
        # Formal groups are transaction-sampled in the single checker consumer
        # path from immutable snapshots (see coverage.py); they stay standalone
        # CoverGroup instances (capture=True) rather than signal-bound Execution
        # collectors, so no second sampling path can double count.
        self.execution = Execution(
            self.backend,
            drivers=[
                self.write_driver,
                self.read_driver,
                self.readline_driver,
                self.sideband_driver,
            ],
            monitors=[self.monitor],
        )
        await self.execution.__aenter__()
        self._consumer_task = self.execution.external_task(
            self._consume_loop(), name="bda-checker-consumer"
        )
        self._started = True
        return self

    async def close(self) -> None:
        if self._consumer_task is not None:
            self._consumer_task.cancel()
            with contextlib.suppress(BaseException):
                await self._consumer_task
            self._consumer_task = None
        if self.execution is not None:
            execution = self.execution
            self.execution = None
            await execution.__aexit__(None, None, None)
        self._started = False

    async def __aenter__(self) -> "BankedDataArrayEnv":
        return await self.start()

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.close()

    def _capture_snapshot(self, _event: Any) -> Any:
        return self.bundle.sample()

    async def _consume_loop(self) -> None:
        assert self.monitor is not None
        while True:
            try:
                transfer = await self.monitor.recv()
            except MonitorClosedError:
                return
            except asyncio.CancelledError:
                raise
            if self._checker_error is not None:
                # Keep draining so a recorded first failure cannot be masked
                # by a secondary monitor overflow during teardown.
                continue
            try:
                self.checker.process_snapshot(transfer.value)
            except Exception as error:  # noqa: BLE001 - first failure is preserved
                self._checker_error = error

    def _check_error(self) -> None:
        if self._checker_error is not None:
            raise self._checker_error

    async def _sync_consumer(self) -> None:
        """Let the monitor consumer process already captured snapshots."""
        for _ in range(2):
            await asyncio.sleep(0)

    # ------------------------------------------------------------------
    # API boundary validation
    # ------------------------------------------------------------------
    def _require_started(self) -> None:
        if not self._started or self.execution is None:
            raise RuntimeError(
                "environment is not started; use 'async with BankedDataArrayEnv(...)' "
                "or 'await env.start()' before issuing transactions"
            )

    @staticmethod
    def _require_request(request: Any, cls: type, name: str = "request") -> Any:
        if not isinstance(request, cls):
            raise TypeError(
                f"{name} must be {cls.__name__}, got {type(request).__name__}"
            )
        return request

    @staticmethod
    def _require_positive_int(value: Any, name: str) -> int:
        if type(value) is not int or value <= 0:
            raise ValueError(f"{name} must be a positive int, got {value!r}")
        return value

    @staticmethod
    def _require_bool(value: Any, name: str) -> bool:
        if type(value) is not bool:
            raise TypeError(f"{name} must be bool, got {type(value).__name__}")
        return value

    @staticmethod
    def _normalize_read_batch(
        requests: Iterable[Optional[ReadRequest]],
    ) -> list[Optional[ReadRequest]]:
        reqs = list(requests)
        if len(reqs) != NUM_READ_PORTS:
            raise ValueError(
                f"read batch requires {NUM_READ_PORTS} entries, got {len(reqs)}"
            )
        for port, request in enumerate(reqs):
            if request is None:
                continue
            if not isinstance(request, ReadRequest):
                raise TypeError(
                    f"requests[{port}] must be ReadRequest or None, "
                    f"got {type(request).__name__}"
                )
            if request.port != port:
                raise ValueError(
                    f"requests[{port}].port={request.port} does not match slot {port}"
                )
        return reqs

    # ------------------------------------------------------------------
    # Low-level cycle / control helpers
    # ------------------------------------------------------------------
    async def idle(self, cycles: int = 1) -> None:
        self._require_started()
        self._require_positive_int(cycles, "cycles")
        await ClockCycles(self.dut.clock, cycles)
        await self._sync_consumer()
        self._check_error()

    async def reset(self, cycles: int = 2) -> None:
        """Apply reset while all drivers are idle (initialization path)."""
        self._require_started()
        self._require_positive_int(cycles, "cycles")
        if self.write_driver is not None:
            self.write_driver.drive(None)
        if self.read_driver is not None:
            self.read_driver.drive_batch([None, None, None])
        if self.readline_driver is not None:
            self.readline_driver.drive(None, ReadlineControl())
        if self.sideband_driver is not None:
            self.sideband_driver.drive_inactive()
        self.dut.reset.Set(1)
        await ClockCycles(self.dut.clock, cycles)
        self.dut.reset.Set(0)
        await ClockCycles(self.dut.clock, 1)
        await self._sync_consumer()
        self._check_error()

    # ------------------------------------------------------------------
    # Transaction API
    # ------------------------------------------------------------------
    async def write(self, request: WriteRequest, *, wait_commit: bool = True) -> WriteOutcome:
        """Drive one main-write + write_dup beat and optionally observe commit.

        Stage distinction: the DUT has no write-ready port, so emitting the
        valid beat is the acceptance edge; the write commits on the following
        rising edge.  wait_commit=True advances that commit edge; wait_commit=
        False leaves the commit obligation to the next transaction or finish().
        """
        self._require_started()
        self._require_request(request, WriteRequest)
        self._require_bool(wait_commit, "wait_commit")
        assert self.write_driver is not None
        await self.write_driver.send(request)
        await self._sync_consumer()
        self._check_error()
        committed = False
        if wait_commit:
            await ClockCycles(self.dut.clock, 1)
            await self._sync_consumer()
            self._check_error()
            committed = request.valid
        return WriteOutcome(
            valid=request.valid,
            committed=committed,
            selected_banks=tuple(request.selected_banks()),
        )

    async def write_read_same_cycle(
        self,
        write_request: WriteRequest,
        read_request: ReadRequest,
        *,
        wait_response: bool = True,
    ) -> tuple[WriteOutcome, ReadOutcome]:
        """Drive one main-write beat and one load read beat on the same edge.

        The read acceptance is observed on the shared edge; the write is
        sampled on that edge and commits on the following rising edge.  With
        wait_response=True that following edge is also the read response
        comparison beat (old value), after which the commit is applied.
        """
        self._require_started()
        self._require_request(write_request, WriteRequest)
        self._require_request(read_request, ReadRequest)
        self._require_bool(wait_response, "wait_response")
        assert self.write_driver is not None
        assert self.read_driver is not None
        reqs: list[Optional[ReadRequest]] = [None] * NUM_READ_PORTS
        reqs[read_request.port] = read_request
        self.write_driver.drive(write_request)
        self.read_driver.drive_batch(reqs)
        try:
            await ClockCycles(self.dut.clock, 1)
            ready = [
                reqs[port] is not None
                and int(self.bundle.read[port].ready.U()) == 1
                for port in range(NUM_READ_PORTS)
            ]
        finally:
            self.write_driver.drive(None)
            self.read_driver.drive_batch([None] * NUM_READ_PORTS)
        await self._sync_consumer()
        self._check_error()
        if wait_response:
            await ClockCycles(self.dut.clock, 1)
            await self._sync_consumer()
            self._check_error()
        write_out = WriteOutcome(
            valid=write_request.valid,
            committed=bool(wait_response and write_request.valid),
            selected_banks=tuple(write_request.selected_banks()),
        )
        read_out = ReadOutcome(
            accepted=tuple(bool(ready[port]) for port in range(NUM_READ_PORTS)),
            response_waited=wait_response,
        )
        return write_out, read_out

    async def read(
        self,
        request: ReadRequest,
        *,
        wait_response: bool = True,
        max_cycles: int = 64,
    ) -> ReadOutcome:
        """Send one load read request, hold valid until accepted, optionally wait response.

        Stage distinction: request emission and acceptance are one valid&&ready
        rising edge; the response is observed at the following beat by the
        checker from the immutable snapshot.  wait_response=False returns right
        after acceptance and leaves the response obligation open (finish()
        detects an unobserved response).
        """
        self._require_started()
        self._require_request(request, ReadRequest)
        self._require_bool(wait_response, "wait_response")
        self._require_positive_int(max_cycles, "max_cycles")
        assert self.read_driver is not None
        accepted = await self.read_driver.send(request, max_cycles=max_cycles)
        await self._sync_consumer()
        self._check_error()
        if wait_response:
            await ClockCycles(self.dut.clock, 1)
            await self._sync_consumer()
            self._check_error()
        flags = [False] * NUM_READ_PORTS
        flags[request.port] = bool(accepted)
        return ReadOutcome(accepted=tuple(flags), response_waited=wait_response)

    async def read_batch(
        self,
        requests: Iterable[Optional[ReadRequest]],
        *,
        wait_response: bool = True,
        max_cycles: int = 64,
    ) -> ReadOutcome:
        """Send up to three load read requests in the same beat.

        Each active port holds valid until its own valid&&ready acceptance;
        inactive slots are None.  The returned ReadOutcome marks only real
        accepted ports.
        """
        self._require_started()
        self._require_bool(wait_response, "wait_response")
        self._require_positive_int(max_cycles, "max_cycles")
        reqs = self._normalize_read_batch(requests)
        assert self.read_driver is not None
        accepted_raw = await self.read_driver.send_batch(reqs, max_cycles=max_cycles)
        await self._sync_consumer()
        self._check_error()
        if wait_response:
            await ClockCycles(self.dut.clock, 1)
            await self._sync_consumer()
            self._check_error()
        accepted = tuple(
            bool(reqs[port] is not None and accepted_raw[port])
            for port in range(NUM_READ_PORTS)
        )
        return ReadOutcome(accepted=accepted, response_waited=wait_response)

    async def read_cycle(self, requests: Iterable[Optional[ReadRequest]]) -> list[bool]:
        """Drive one read beat without retry; return observed ready per port.

        This is the single-beat attempt entry: emission and acceptance are
        observed on the same edge and a blocked port is reported as False
        rather than retried.  No response wait is included.
        """
        self._require_started()
        reqs = self._normalize_read_batch(requests)
        assert self.read_driver is not None
        ready = await self.read_driver.cycle_batch(reqs)
        await self._sync_consumer()
        self._check_error()
        return ready

    async def read_with_readline_same_cycle(
        self,
        readline_request: ReadlineRequest,
        read_request: ReadRequest,
        *,
        wait_response: bool = True,
    ) -> tuple[bool, ReadOutcome]:
        """Drive one readline request and one load read request on the same edge.

        Returns (readline_ready, ReadOutcome).  The readline request is
        accepted when readline_ready is true; its response data becomes
        available for a subsequent typical can_resp control beat.
        """
        self._require_started()
        self._require_request(readline_request, ReadlineRequest)
        self._require_request(read_request, ReadRequest)
        self._require_bool(wait_response, "wait_response")
        assert self.readline_driver is not None
        assert self.read_driver is not None
        reqs: list[Optional[ReadRequest]] = [None] * NUM_READ_PORTS
        reqs[read_request.port] = read_request
        self.readline_driver.drive(readline_request, ReadlineControl())
        self.read_driver.drive_batch(reqs)
        try:
            await ClockCycles(self.dut.clock, 1)
            readline_ready = int(self.bundle.readline.ready.U()) == 1
            ready = [
                reqs[port] is not None
                and int(self.bundle.read[port].ready.U()) == 1
                for port in range(NUM_READ_PORTS)
            ]
        finally:
            self.readline_driver.drive(None, ReadlineControl())
            self.read_driver.drive_batch([None] * NUM_READ_PORTS)
        await self._sync_consumer()
        self._check_error()
        if wait_response:
            await ClockCycles(self.dut.clock, 1)
            await self._sync_consumer()
            self._check_error()
        read_out = ReadOutcome(
            accepted=tuple(bool(ready[port]) for port in range(NUM_READ_PORTS)),
            response_waited=wait_response,
        )
        return readline_ready, read_out

    async def readline_accept(self, request: ReadlineRequest, *, max_cycles: int = 64) -> int:
        """Hold readline valid until ready acceptance; return cycles waited."""
        self._require_started()
        self._require_request(request, ReadlineRequest)
        self._require_positive_int(max_cycles, "max_cycles")
        assert self.readline_driver is not None
        cycles = await self.readline_driver.send_accept(request, max_cycles=max_cycles)
        await self._sync_consumer()
        self._check_error()
        return cycles

    async def readline_control(self, control: ReadlineControl) -> None:
        """Emit one readline can_go/stall/can_resp control beat."""
        self._require_started()
        self._require_request(control, ReadlineControl, "control")
        assert self.readline_driver is not None
        await self.readline_driver.cycle(control)
        await self._sync_consumer()
        self._check_error()

    async def readline(
        self,
        request: ReadlineRequest,
        *,
        capture: bool = True,
        hold_update: bool = False,
        hold_read: bool = False,
    ) -> None:
        """Run a typical readline sequence: accept then can_resp/can_go/stall.

        Typical sequence contract (candidate, basis inferred):
        - accept beat: valid=1, control=0;
        - capture beat: can_go=1 & can_resp=1;
        - optional hold update beat: can_go=1 & stall=1;
        - optional hold read beat: can_go=0 & can_resp=1;
        - one trailing idle beat lets the captured output be compared.
        """
        self._require_started()
        self._require_request(request, ReadlineRequest)
        self._require_bool(capture, "capture")
        self._require_bool(hold_update, "hold_update")
        self._require_bool(hold_read, "hold_read")
        await self.readline_accept(request)
        if capture:
            await self.readline_control(ReadlineControl(can_go=True, can_resp=True))
        if hold_update:
            await self.readline_control(ReadlineControl(can_go=True, stall=True))
        if hold_read:
            await self.readline_control(ReadlineControl(can_resp=True))
        await ClockCycles(self.dut.clock, 1)
        await self._sync_consumer()
        self._check_error()

    async def finish(self, *, observe_cycles: int = 1) -> None:
        """Observe a bounded tail and verify no outstanding obligation remains.

        Does not reset, flush, or inject extra requests to clear debts.
        """
        self._require_started()
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError(
                f"observe_cycles must be a non-negative int, got {observe_cycles!r}"
            )
        await self._sync_consumer()
        self._check_error()
        if observe_cycles > 0:
            await ClockCycles(self.dut.clock, observe_cycles)
            await self._sync_consumer()
        self._check_error()
        self.checker.assert_settled()

    # ------------------------------------------------------------------
    # Response observation API (immutable snapshots recorded by checker)
    # ------------------------------------------------------------------
    def read_response(self, port: int) -> Optional[ReadResponse]:
        """Return the last immutable 8-slot load response snapshot for one port."""
        if type(port) is not int or not 0 <= port < NUM_READ_PORTS:
            raise ValueError(
                f"port must be int in [0, {NUM_READ_PORTS - 1}], got {port!r}"
            )
        return self.checker.last_read_response[port]

    def readline_response(self) -> Optional[ReadlineResponse]:
        """Return the last immutable whole-line response snapshot at can_resp."""
        return self.checker.last_line_response

    # ------------------------------------------------------------------
    # Coverage report helper
    # ------------------------------------------------------------------
    def coverage_report(self) -> dict[str, Any]:
        report: dict[str, Any] = {}
        for group in self.coverage.groups:
            name = getattr(group, "name", type(group).__name__)
            report[name] = group.report() if hasattr(group, "report") else None
        return report
