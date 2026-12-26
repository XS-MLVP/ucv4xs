"""Uncache verification environment package.

The package owns the real DUT Bundle mapping, unique port ownership, the
Toffee Execution lifecycle, transaction drivers, the single pre-edge cycle
monitor, the independent model/checker and coverage sampling wiring.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Mapping
from typing import Any

from toffee import ClockCycles, Execution, XCommClockBackend

from checker import UncacheChecker
from coverage import UncacheCoverage
from transactions import (
    CycleSnapshot,
    ForwardReq,
    ForwardResp,
    LsqIdResp,
    LsqReq,
    LsqResp,
    TlAReq,
    TlDResp,
    TlDResp as _TlDResp,
)

from .bundle import (
    BUNDLE_SCHEMA,
    DRIVER_CLAIMS,
    IN,
    OBSERVER_CLAIMS,
    OUT,
    PORT_SPECS,
    BundleBindingError,
    PortSpec,
    actual_dut_ports,
    bind_uncache_bundle,
    validate_claims,
    validate_port_contract,
)
from .drivers import (
    EnvTimeout,
    ForwardDriver,
    LevelDriver,
    LsqReqDriver,
    ResetDriver,
    TlDDriver,
)
from .monitors import build_cycle_monitor


class EnvError(RuntimeError):
    """Raised when the environment lifecycle or consumer path fails."""


def _coerce_lsq_req(request: LsqReq | Mapping[str, Any]) -> LsqReq:
    if isinstance(request, LsqReq):
        return request
    if isinstance(request, Mapping):
        return LsqReq.from_mapping(request)
    raise TypeError(
        f"LSQ request must be LsqReq or mapping, got {type(request).__name__}"
    )


def _coerce_tl_d(response: TlDResp | Mapping[str, Any]) -> TlDResp:
    if isinstance(response, TlDResp):
        return response
    if isinstance(response, Mapping):
        return TlDResp.from_mapping(response)
    raise TypeError(
        f"TL D response must be TlDResp or mapping, got {type(response).__name__}"
    )


def _coerce_forward(request: ForwardReq | Mapping[str, Any]) -> ForwardReq:
    if isinstance(request, ForwardReq):
        return request
    if isinstance(request, Mapping):
        return ForwardReq.from_mapping(request)
    raise TypeError(
        f"forward request must be ForwardReq or mapping, got {type(request).__name__}"
    )


def _level_value(name: str, value: Any) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return value
    raise ValueError(f"{name} level must be 0 or 1, got {value!r}")


class UncacheEnv:
    """Transaction-level environment for the real Uncache DUT.

    Exactly one Execution owns the clock backend and all drivers/monitors.
    The single consumer of the cycle monitor updates the independent model,
    runs direct scoreboard checks and feeds functional coverage in the same
    observation path.
    """

    def __init__(
        self,
        dut: Any,
        *,
        coverage_capture: bool = True,
        monitor_capacity: int = 2048,
    ) -> None:
        self.dut = dut
        self.coverage_capture = bool(coverage_capture)
        self.bundle = bind_uncache_bundle(dut)
        dut.InitClock("clock")
        self.backend = XCommClockBackend(dut.GetXClock())

        b = self.bundle
        self.reset_driver = ResetDriver(b.clock, b.reset)
        self.control_driver = LevelDriver(
            {
                "enable_outstanding": b.control.enable_outstanding,
                "flush_valid": b.control.flush_valid,
            },
            name="control",
        )
        self.tl_a_ready_driver = LevelDriver({"ready": b.tl_a.ready}, name="tl_a_ready")
        self.lsq_resp_ready_driver = LevelDriver(
            {"ready": b.lsq_resp.ready}, name="lsq_resp_ready"
        )
        self.lsq_req_driver = LsqReqDriver(
            b.clock,
            b.lsq_req.valid,
            b.lsq_req.ready,
            {
                "cmd": b.lsq_req.bits.cmd,
                "addr": b.lsq_req.bits.addr,
                "vaddr": b.lsq_req.bits.vaddr,
                "data": b.lsq_req.bits.data,
                "mask": b.lsq_req.bits.mask,
                "id": b.lsq_req.bits.id,
                "nc": b.lsq_req.bits.nc,
                "mm": b.lsq_req.bits.memBackTypeMM,
            },
        )
        self.tl_d_driver = TlDDriver(
            b.clock,
            b.tl_d.valid,
            {
                "source": b.tl_d.bits.source,
                "denied": b.tl_d.bits.denied,
                "data": b.tl_d.bits.data,
                "corrupt": b.tl_d.bits.corrupt,
            },
        )
        self.forward_drivers = [
            ForwardDriver(
                b.clock,
                b.forward[port].s0_req.valid,
                b.forward[port].s0_req.vaddr,
                b.forward[port].s1_req.paddr,
                b.forward[port].s1_req.kill,
                port=port,
            )
            for port in range(3)
        ]
        self.wfi_driver = LevelDriver({"req": b.wfi.req}, name="wfi")
        self.drivers = [
            self.reset_driver,
            self.control_driver,
            self.tl_a_ready_driver,
            self.lsq_resp_ready_driver,
            self.lsq_req_driver,
            self.tl_d_driver,
            *self.forward_drivers,
            self.wfi_driver,
        ]

        self._captured_count = 0
        self._processed_count = 0
        self._cycle_count = 0
        self._processed_tick: int | None = None
        self._event_signal = asyncio.Event()
        self._queues: dict[str, deque[Any]] = {
            "idresp": deque(),
            "resp": deque(),
            "tl_a": deque(),
            "tl_d": deque(),
            "lsq_req": deque(),
            "forward": deque(),
        }
        self._consumer_task: asyncio.Task[None] | None = None
        self._execution: Execution | None = None
        self._consumer_error: BaseException | None = None
        self._consumer_error_reported = False
        self._closed = False
        self._last_snapshot: CycleSnapshot | None = None

        self.monitor = build_cycle_monitor(
            b.clock,
            b,
            capacity=monitor_capacity,
            on_capture=self._on_capture,
        )
        self.coverage = UncacheCoverage(capture=self.coverage_capture)
        self.checker = UncacheChecker(coverage=self.coverage)

    # ------------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------------
    def _on_capture(self, tick: int) -> None:
        self._captured_count += 1

    async def __aenter__(self) -> "UncacheEnv":
        if self._execution is not None:
            raise EnvError("UncacheEnv cannot be entered twice")
        self._execution = Execution(
            self.backend,
            drivers=self.drivers,
            monitors=[self.monitor],
        )
        await self._execution.__aenter__()
        self._consumer_task = asyncio.create_task(
            self._consume(), name="uncache-cycle-consumer"
        )
        # Safe default levels: downstream accepts and LSQ consumes responses;
        # tests can change any level through the transaction API.
        self.control_driver.apply({"enable_outstanding": 0, "flush_valid": 0})
        self.tl_a_ready_driver.apply({"ready": 1})
        self.lsq_resp_ready_driver.apply({"ready": 1})
        self.wfi_driver.apply({"req": 0})
        self.lsq_req_driver.clear()
        self.tl_d_driver.clear()
        for driver in self.forward_drivers:
            driver.clear()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self._closed = True
        task, self._consumer_task = self._consumer_task, None
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        execution, self._execution = self._execution, None
        if execution is not None:
            await execution.__aexit__(exc_type, exc, traceback)
        if (
            exc is None
            and self._consumer_error is not None
            and not self._consumer_error_reported
        ):
            self._consumer_error_reported = True
            raise self._consumer_error

    async def _consume(self) -> None:
        try:
            while True:
                transfer = await self.monitor.recv()
                snapshot: CycleSnapshot = transfer.value
                report = self.checker.on_snapshot(snapshot)
                self._last_snapshot = snapshot
                self._processed_count += 1
                self._cycle_count += 1
                self._processed_tick = snapshot.tick
                for key, values in report.events.items():
                    queue = self._queues.get(key)
                    if queue is not None:
                        queue.extend(values)
                self._event_signal.set()
        except asyncio.CancelledError:
            raise
        except BaseException as error:
            self._consumer_error = error
            self._event_signal.set()

    def _raise_consumer_error(self) -> None:
        if self._consumer_error is not None:
            self._consumer_error_reported = True
            raise self._consumer_error

    async def _settle(self) -> None:
        """Pause the pump and wait until all captured snapshots are consumed."""

        if self._execution is None:
            self._raise_consumer_error()
            return
        async with self._execution.paused():
            for _ in range(100000):
                self._raise_consumer_error()
                if self._processed_count >= self._captured_count:
                    return
                await asyncio.sleep(0)
            raise EnvError("cycle consumer did not catch up with captured snapshots")

    # ------------------------------------------------------------------
    # transaction API
    # ------------------------------------------------------------------
    async def reset(self, cycles: int = 2):
        """Apply asynchronous reset for the requested number of cycles."""

        event = await self.reset_driver.send(cycles)
        await self._settle()
        return event

    async def wait_cycles(self, cycles: int):
        event = await ClockCycles(self.bundle.clock, max(1, int(cycles)))
        await self._settle()
        return event

    async def issue(
        self,
        request: LsqReq | Mapping[str, Any],
        *,
        timeout_cycles: int | None = None,
    ):
        """Issue one LSQ request and return at its acceptance handshake.

        Acceptance is the rising edge where io_lsq_req_valid &&
        io_lsq_req_ready held.  Acceptance is NOT response completion: idResp,
        TL A issue, TL D response and the LSQ response remain separate
        obligations that finish() verifies.
        """

        req = _coerce_lsq_req(request)
        event = await self.lsq_req_driver.send(req, timeout_cycles=timeout_cycles)
        await self._settle()
        return event

    async def offer(
        self,
        request: LsqReq | Mapping[str, Any],
        *,
        timeout_cycles: int | None = None,
    ):
        """Compatibility alias of issue(); returns at acceptance, not response."""

        return await self.issue(request, timeout_cycles=timeout_cycles)

    async def send_tl_d(self, response: TlDResp | Mapping[str, Any]):
        """Drive one single-cycle TL D response (downstream memory input)."""

        resp = _coerce_tl_d(response)
        event = await self.tl_d_driver.send(resp)
        await self._settle()
        return event

    async def forward(self, request: ForwardReq | Mapping[str, Any]):
        """Drive the s0/s1 forward pipeline on the selected port."""

        req = _coerce_forward(request)
        if not 0 <= req.port <= 2:
            raise ValueError(f"forward port must be 0..2, got {req.port}")
        event = await self.forward_drivers[req.port].send(req)
        await self._settle()
        return event

    def set_tl_a_ready(self, value: int | bool) -> None:
        self.tl_a_ready_driver.apply({"ready": _level_value("tl_a_ready", value)})

    def set_lsq_resp_ready(self, value: int | bool) -> None:
        self.lsq_resp_ready_driver.apply(
            {"ready": _level_value("lsq_resp_ready", value)}
        )

    def set_enable_outstanding(self, value: int | bool) -> None:
        self.control_driver.apply(
            {"enable_outstanding": _level_value("enable_outstanding", value)}
        )

    def set_flush(self, value: int | bool) -> None:
        self.control_driver.apply({"flush_valid": _level_value("flush_valid", value)})

    def set_wfi_req(self, value: int | bool) -> None:
        self.wfi_driver.apply({"req": _level_value("wfi_req", value)})

    # ------------------------------------------------------------------
    # observation API
    # ------------------------------------------------------------------
    async def _next_event(self, key: str, timeout_cycles: int) -> Any:
        queue = self._queues[key]
        elapsed = 0
        while True:
            self._raise_consumer_error()
            if queue:
                return queue.popleft()
            if elapsed > timeout_cycles:
                raise EnvTimeout(
                    f"timeout waiting for {key} after {timeout_cycles} cycles"
                )
            await self.wait_cycles(1)
            elapsed += 1

    async def next_idresp(self, *, timeout_cycles: int = 32) -> LsqIdResp:
        return await self._next_event("idresp", timeout_cycles)

    async def next_resp(self, *, timeout_cycles: int = 32) -> LsqResp:
        return await self._next_event("resp", timeout_cycles)

    async def response(self, *, timeout_cycles: int = 32) -> LsqResp:
        """Wait for one completed LSQ response handshake (valid && ready).

        This is response completion, distinct from request acceptance and from
        the intermediate idResp/TL A events.
        """

        return await self.next_resp(timeout_cycles=timeout_cycles)

    async def next_tl_a(self, *, timeout_cycles: int = 32) -> TlAReq:
        return await self._next_event("tl_a", timeout_cycles)

    async def next_tl_d(self, *, timeout_cycles: int = 32) -> TlDResp:
        return await self._next_event("tl_d", timeout_cycles)

    async def next_lsq_req(self, *, timeout_cycles: int = 32) -> LsqReq:
        return await self._next_event("lsq_req", timeout_cycles)

    async def next_forward(self, *, timeout_cycles: int = 32) -> ForwardResp:
        return await self._next_event("forward", timeout_cycles)

    def pending_counts(self) -> dict[str, int]:
        return {key: len(queue) for key, queue in self._queues.items()}

    def transaction_counts(self) -> dict[str, int]:
        """Return independent bookkeeping counters for each transaction phase."""

        model = self.checker.model
        return {
            "accepted": model.accepted_count,
            "idresp": model.idresp_count,
            "tl_a": model.tl_a_count,
            "tl_d": model.d_count,
            "resp": model.resp_count,
            "pending": len(model.pending),
            "entries": len(model.entries),
            "inflight": len(model.inflight_order),
        }

    def last_snapshot(self) -> CycleSnapshot:
        """Return the most recently consumed pre-edge observation snapshot."""
        if self._last_snapshot is None:
            raise EnvError("no cycle snapshot has been observed yet")
        return self._last_snapshot

    def wfi_safe(self) -> int:
        return self.last_snapshot().wfi_safe

    def flush_empty(self) -> int:
        return self.last_snapshot().flush_empty

    def lsq_req_ready(self) -> int:
        return self.last_snapshot().lsq_req_ready

    async def finish(self, *, timeout_cycles: int = 64, observe_cycles: int = 2) -> None:
        """Observe outstanding work and validate completion obligations.

        This never injects responses or resets the DUT to clear obligations.
        """

        for _ in range(max(1, int(timeout_cycles))):
            await self._settle()
            self._raise_consumer_error()
            model = self.checker.model
            if not model.pending and not model.entries and not model.inflight_order:
                break
            await ClockCycles(self.bundle.clock, 1)
        await self._settle()
        self.checker.finish()
        if observe_cycles > 0:
            await ClockCycles(self.bundle.clock, int(observe_cycles))
            await self._settle()
            self.checker.finish()


__all__ = [
    "BUNDLE_SCHEMA",
    "DRIVER_CLAIMS",
    "IN",
    "OBSERVER_CLAIMS",
    "OUT",
    "PORT_SPECS",
    "BundleBindingError",
    "EnvError",
    "EnvTimeout",
    "PortSpec",
    "UncacheEnv",
    "actual_dut_ports",
    "bind_uncache_bundle",
    "validate_claims",
    "validate_port_contract",
]
