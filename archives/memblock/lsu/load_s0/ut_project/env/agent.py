"""Transaction environment and agent API for LoadUnitS0.

One LoadUnitS0Env is owned by the root env fixture.  Execution is the only
stepper; the background snapshot consumer is the single consumer of the
DutCycleMonitor stream and feeds the DutCycleChecker.  Tests interact only
through environment methods, never direct DUT pins or Step calls.

Transaction API phases are distinct:

* submit(...) starts request emission in the background and returns a task;
  the task resolves only when the request is accepted (valid&&ready edge).
* offer(...) is the synchronous offer-to-acceptance helper returning an
  AcceptedTransaction handle (acceptance is not response consumption).
* receive(handle) returns the immutable PipeOutResponse observed at the
  accepting edge's registered output phase; it never polls or steps.
* finish(...) checks completion obligations and never fabricates responses.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

from toffee import ClockCycles

from checker import DutCycleChecker
from coverage_sampling import observe_and_sample
from env.driver import ControlDriver, LaneDriver
from env.monitor import CycleSnapshot, DutCycleMonitor, snapshot_value
from transactions import (
    AcceptedTransaction,
    LANE_NAMES,
    LaneRequest,
    PIPE_OUT_FIELDS,
    PipeOutResponse,
    ResponseError,
)

__all__ = ["LANE_NAMES", "LoadUnitS0Env"]


class LoadUnitS0Env:
    """Own the LoadUnitS0 bundle, drivers, monitor, checker and lifecycle."""

    def __init__(
        self,
        *,
        dut: Any,
        bundle: Any,
        backend: Any,
        execution: Any,
        lane_drivers: Mapping[str, LaneDriver],
        control_driver: ControlDriver,
        monitor: DutCycleMonitor,
        checker: DutCycleChecker,
        coverage_sampler: Any = None,
        max_snapshots: int = 4096,
    ) -> None:
        self.dut = dut
        self.bundle = bundle
        self.backend = backend
        self.execution = execution
        self.lane_drivers = dict(lane_drivers)
        self.control_driver = control_driver
        self.monitor = monitor
        self.checker = checker
        self.coverage_sampler = coverage_sampler
        self.clock = dut.clock
        self.snapshots: deque[CycleSnapshot] = deque(maxlen=max_snapshots)
        self._processed_tick = -1
        self._snapshot_count = 0
        self._changed = asyncio.Event()
        self._consumer_task: asyncio.Task[None] | None = None
        self._consumer_error: BaseException | None = None
        self._consumer_error_delivered = False
        self._stopped = False
        self._pending_responses: deque[AcceptedTransaction] = deque()
        self._received_ticks: set[int] = set()

    @property
    def last_snapshot(self) -> CycleSnapshot | None:
        return self.snapshots[-1] if self.snapshots else None

    @property
    def processed_tick(self) -> int:
        return self._processed_tick

    @property
    def snapshot_count(self) -> int:
        return self._snapshot_count

    async def __aenter__(self) -> "LoadUnitS0Env":
        await self.start()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        await self.stop()

    async def start(self) -> None:
        if self._consumer_task is not None or self._stopped:
            raise RuntimeError("environment is already started or stopped")
        self._consumer_task = self.execution.external_task(
            self._consume_snapshots(),
            name="loadunit-snapshot-consumer",
        )

    async def stop(self) -> None:
        if self._stopped:
            return
        self._stopped = True
        task = self._consumer_task
        self._consumer_task = None
        if task is not None:
            task.cancel()
            result = await asyncio.gather(task, return_exceptions=True)
            for item in result:
                if isinstance(item, BaseException) and not isinstance(
                    item, asyncio.CancelledError
                ):
                    if (
                        item is self._consumer_error
                        and self._consumer_error_delivered
                    ):
                        continue
                    if self._consumer_error is None:
                        self._consumer_error = item
                    self._consumer_error_delivered = True
                    raise item
        if (
            self._consumer_error is not None
            and not self._consumer_error_delivered
        ):
            self._consumer_error_delivered = True
            raise self._consumer_error

    async def _consume_snapshots(self) -> None:
        try:
            while True:
                transfer = await self.monitor.recv()
                snapshot = transfer.value
                self.checker.observe(snapshot)
                if self.coverage_sampler is not None:
                    observe_and_sample(snapshot, self.coverage_sampler)
                self.snapshots.append(snapshot)
                self._snapshot_count += 1
                if snapshot.tick > self._processed_tick:
                    self._processed_tick = snapshot.tick
                self._changed.set()
        except asyncio.CancelledError:
            raise
        except BaseException as error:
            self._consumer_error = error
            self._changed.set()
            raise

    async def _wait_processed_tick(self, tick: int) -> None:
        while True:
            if self._consumer_error is not None:
                self._consumer_error_delivered = True
                raise self._consumer_error
            if self._processed_tick >= tick:
                return
            self._changed.clear()
            if self._consumer_error is not None:
                self._consumer_error_delivered = True
                raise self._consumer_error
            if self._processed_tick >= tick:
                return
            await self._changed.wait()

    def snapshot_at(self, tick: int) -> CycleSnapshot:
        """Return the immutable snapshot recorded at one rising-edge tick."""
        for snapshot in reversed(self.snapshots):
            if snapshot.tick == tick:
                return snapshot
            if snapshot.tick < tick:
                break
        raise LookupError(f"no cycle snapshot recorded for tick {tick}")

    def _validated_request(
        self,
        lane: str | LaneRequest,
        payload: Mapping[str, Any] | None,
        uid: int | None,
    ) -> LaneRequest:
        if isinstance(lane, LaneRequest):
            if payload is not None or uid is not None:
                raise TypeError("cannot pass payload or uid with a LaneRequest")
            request = lane
        else:
            request = LaneRequest.from_mapping(lane, payload, uid=uid)
        if request.lane not in self.lane_drivers:
            raise KeyError(
                f"unknown lane {request.lane!r}; expected one of {tuple(self.lane_drivers)}"
            )
        return request

    async def _offer_request(self, request: LaneRequest) -> AcceptedTransaction:
        event = await self.lane_drivers[request.lane].send(dict(request.payload))
        await self._wait_processed_tick(event.tick)
        snapshot = self.snapshot_at(event.tick)
        handle = AcceptedTransaction(
            request=request,
            tick=event.tick,
            snapshot=snapshot,
        )
        self._pending_responses.append(handle)
        return handle

    def submit(
        self,
        lane: str | LaneRequest,
        payload: Mapping[str, Any] | None = None,
        *,
        uid: int | None = None,
    ) -> asyncio.Task[AcceptedTransaction]:
        """Start emitting a validated request; await the task for acceptance."""
        request = self._validated_request(lane, payload, uid)
        return asyncio.create_task(
            self._offer_request(request),
            name=f"loadunit-offer-{request.lane}-{request.source}",
        )

    async def offer(
        self,
        lane: str | LaneRequest,
        payload: Mapping[str, Any] | None = None,
        *,
        uid: int | None = None,
    ) -> AcceptedTransaction:
        """Emit one validated request and wait for its accepting edge.

        Returns an AcceptedTransaction handle.  Acceptance is distinct from
        response consumption: call receive(handle) for the pipeOut response.
        """
        return await self.submit(lane, payload, uid=uid)

    def _response_for(self, handle: AcceptedTransaction) -> PipeOutResponse:
        snapshot = handle.snapshot
        valid = int(snapshot_value(snapshot, "outputs.pipe_out.valid"))
        if not valid:
            raise ResponseError(
                f"tick {handle.tick}: accepted {handle.source} has no pipeOut response (valid=0)"
            )
        bits = {
            name: int(snapshot_value(snapshot, f"outputs.pipe_out.bits.{name}"))
            for name in PIPE_OUT_FIELDS
        }
        return PipeOutResponse(
            tick=handle.tick,
            lane=handle.lane,
            source=handle.source,
            valid=valid,
            bits=MappingProxyType(bits),
        )

    async def receive(
        self,
        handle: AcceptedTransaction | None = None,
        *,
        timeout_cycles: int = 0,
    ) -> PipeOutResponse:
        """Return the immutable pipeOut response for an accepted transaction.

        When handle is None the oldest accepted, not-yet-received transaction
        is consumed.  This DUT commits its response at the accepting edge;
        timeout_cycles is validated for API compatibility but receive never
        advances the clock or polls for a favourable response.
        """
        if isinstance(timeout_cycles, bool) or not isinstance(timeout_cycles, int) or timeout_cycles < 0:
            raise ValueError("timeout_cycles must be a non-negative integer")
        if handle is None:
            if not self._pending_responses:
                raise ResponseError(
                    "no accepted transaction is pending a response; offer a request first"
                )
            handle = self._pending_responses.popleft()
        else:
            if not isinstance(handle, AcceptedTransaction):
                raise TypeError(
                    f"receive expects an AcceptedTransaction, got {type(handle).__name__}"
                )
            try:
                self._pending_responses.remove(handle)
            except ValueError:
                pass
        if handle.tick in self._received_ticks:
            raise ResponseError(
                f"tick {handle.tick}: response for {handle.source} was already received"
            )
        response = self._response_for(handle)
        self._received_ticks.add(handle.tick)
        return response

    async def reset(
        self,
        *,
        hold_cycles: int = 1,
        dcache_req_ready: int = 1,
        lrq_alloc_index: int = 0,
    ) -> Any:
        """Pulse the DUT reset and set the default legal control levels."""
        event = await self.control_driver.pulse_reset(
            hold_cycles=hold_cycles,
            dcache_req_ready=dcache_req_ready,
            lrq_alloc_index=lrq_alloc_index,
        )
        await self._wait_processed_tick(event.tick)
        return event

    async def send_lane(self, lane: str, payload: Mapping[str, Any]) -> Any:
        """Low-level compatibility: offer one complete lane payload directly.

        Prefer offer()/submit() for transaction-level tests; this helper
        preserves the earlier environment self-check call shape.
        """
        if lane not in self.lane_drivers:
            raise KeyError(
                f"unknown lane {lane!r}; expected one of {tuple(self.lane_drivers)}"
            )
        event = await self.lane_drivers[lane].send(payload)
        await self._wait_processed_tick(event.tick)
        return event

    async def set_dcache_req_ready(self, value: int) -> Any:
        return await self.control_driver.set_dcache_req_ready(value)

    async def set_lrq_alloc_index(self, value: int) -> Any:
        return await self.control_driver.set_lrq_alloc_index(value)

    async def advance_cycles(self, cycles: int = 1) -> Any:
        if isinstance(cycles, bool) or not isinstance(cycles, int) or cycles <= 0:
            raise ValueError("cycles must be a positive integer")
        event = await ClockCycles(self.clock, cycles)
        await self._wait_processed_tick(event.tick)
        return event

    async def finish(self, *, timeout_cycles: int = 1, observe_cycles: int = 0) -> dict[str, Any]:
        """Check completion obligations without resetting or fabricating responses."""
        if isinstance(timeout_cycles, bool) or not isinstance(timeout_cycles, int) or timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be a positive integer")
        if isinstance(observe_cycles, bool) or not isinstance(observe_cycles, int) or observe_cycles < 0:
            raise ValueError("observe_cycles must be a non-negative integer")
        if observe_cycles:
            await self.advance_cycles(observe_cycles)
        self.checker.assert_balanced()
        return self.checker.summary()
