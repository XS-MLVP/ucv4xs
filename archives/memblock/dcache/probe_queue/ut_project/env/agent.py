"""ProbeQueue Toffee environment (root fixture value).

ProbeQueueEnv owns one Execution for all drivers, the same-edge monitor and
the checker/coverage consumer.  The environment exposes transaction-level
operations only.

Four-phase transaction API
--------------------------
* offered / queued intent: submit_probe / submit_evict validate the legal
  domain and unknown or missing fields at the admission boundary, assign a
  unique UID and record the pending offer in the checker ledger;
* emitted: the producer driver has placed the request payload on the pins and
  asserted valid; wait_emitted returns after this point, while acceptance may
  still be blocked by ready=0 or by an earlier offer on the same channel;
* accepted: wait_accepted / offer_probe observe the real valid && ready rising
  edge through the same-edge monitor and checker ledger, returning an
  AcceptanceRecord with the assigned probe slot and immutable accept snapshot;
* completed / cancelled: status(), wait_completed() and finish() track the
  response (replay=0), evict-done recycle or reset cancellation obligation.
  finish() never resets the DUT and never injects a response to clear debt.

The remaining producer/consumer controls (respond, evict_done, set_lrsc,
update_resv_set, pipe_ready, reset) are validated at the same admission
boundary before touching their drivers.  Tests never poll or drive physical
pins directly; the single time advancer is the Execution reactor.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any

from toffee import ClockCycles, Execution, XCommClockBackend

from checker import (
    CheckerError,
    CheckerIncomplete,
    ProbeQueueChecker,
)
from env.bundle import PORTS, bind_probequeue
from env.driver import (
    EvictDoneDriver,
    EvictDoneRequest,
    EvictDriver,
    LevelRequest,
    LrscDriver,
    LrscRequest,
    PipeReadyDriver,
    ProbeDriver,
    ResetDriver,
    ResetRequest,
    RespDriver,
    RespRequest,
    ResvsetDriver,
)
from env.monitor import ProbeQueueMonitor
from transactions import (
    AcceptanceRecord,
    CycleSnapshot,
    EVICT_KINDS,
    EvictRequest,
    LedgerStatus,
    ProbeRequest,
    ProtocolError,
    TransactionStatus,
    block_of,
    require_bit,
    require_int,
    require_non_negative_int,
    require_positive_int,
)


class TransactionHandle:
    """Handle for one offered transaction across offer/emit/accept/settle.

    The handle owns one background driver submission task.  Constructing the
    handle never means the DUT accepted the request: acceptance is read back
    from the checker ledger, which is updated only from the same-edge public
    snapshot where valid && ready held.  Completion/cancellation and retries
    are likewise ledger facts, not driver-call return values.
    """

    def __init__(
        self,
        env: "ProbeQueueEnv",
        uid: Any,
        kind: str,
        request: Any,
        *,
        driver: Any,
        previous: asyncio.Task[None] | None,
    ) -> None:
        self._env = env
        self.uid = uid
        self.kind = kind
        self.request = request
        self._driver = driver
        self._previous = previous
        self._emitted = False
        self._accept_tick: int | None = None
        self._accept_snapshot: CycleSnapshot | None = None
        self._error: BaseException | None = None
        self._emitted_event = asyncio.Event()
        self._task = asyncio.create_task(self._execute())

    # -- driver submission ---------------------------------------------------
    async def _execute(self) -> None:
        send_task: asyncio.Task[Any] | None = None
        started_waiter: asyncio.Task[Any] | None = None
        try:
            if self._previous is not None:
                with contextlib.suppress(BaseException):
                    await self._previous
            pre_tick = self._env.monitor.last_tick()
            started_event = self._driver.prepare_start(self.request)
            send_task = asyncio.create_task(self._driver.send(self.request))
            started_waiter = asyncio.create_task(started_event.wait())
            await asyncio.wait(
                {send_task, started_waiter},
                return_when=asyncio.FIRST_COMPLETED,
            )
            if started_event.is_set():
                self._emitted = True
            self._emitted_event.set()
            edge = await send_task
            await self._env._sync()
            self._accept_tick = (
                int(edge)
                if isinstance(edge, int) and not isinstance(edge, bool)
                else None
            )
            self._accept_snapshot = self._env.monitor.last_handshake_snapshot(
                self.kind, after_tick=pre_tick
            )
            if self._accept_snapshot is not None and self._accept_tick is None:
                self._accept_tick = self._accept_snapshot.tick
        except BaseException as exc:  # preserve cancellation/checker failure
            self._error = exc
            self._emitted_event.set()
        finally:
            if started_waiter is not None:
                if not started_waiter.done():
                    started_waiter.cancel()
                with contextlib.suppress(BaseException):
                    await started_waiter
            if send_task is not None and not send_task.done():
                send_task.cancel()
                with contextlib.suppress(BaseException):
                    await send_task

    # -- phase queries -------------------------------------------------------
    def status(self) -> TransactionStatus:
        status = self._env.transaction_status(self.uid)
        if status is None:
            raise ProtocolError(f"unknown transaction uid {self.uid!r}")
        return status

    @property
    def offered(self) -> bool:
        return True

    @property
    def emitted(self) -> bool:
        return self._emitted

    @property
    def accepted(self) -> bool:
        return self.status().accepted

    @property
    def completed(self) -> bool:
        return self.status().completed

    @property
    def cancelled(self) -> bool:
        return self.status().cancelled

    @property
    def retried(self) -> int:
        return self.status().retried

    @property
    def phase(self) -> str:
        return self.status().phase

    @property
    def settled(self) -> bool:
        return self.status().terminal

    def acceptance(self) -> AcceptanceRecord:
        """Return the current immutable acceptance record for this UID."""

        status = self.status()
        accepted = status.accepted
        return AcceptanceRecord(
            uid=self.uid,
            kind=self.kind,
            accepted=accepted,
            accepted_tick=self._accept_tick if accepted else None,
            slot=status.slot,
            snapshot=self._accept_snapshot if accepted else None,
        )

    # -- asynchronous phase waits -------------------------------------------
    async def wait_emitted(self) -> None:
        """Wait until the producer has asserted valid for this request."""

        await self._emitted_event.wait()
        if not self._emitted and self._error is not None:
            raise self._error

    async def wait_accepted(self) -> AcceptanceRecord:
        """Wait for the real valid && ready acceptance and return its record."""

        await self._task
        if self._error is not None:
            raise self._error
        status = self.status()
        if not status.accepted:
            raise CheckerError(
                f"uid {self.uid!r} driver call returned without a recorded "
                "valid && ready acceptance in the same-edge ledger"
            )
        return self.acceptance()

    async def wait_completed(self, *, timeout_cycles: int = 200) -> TransactionStatus:
        """Wait a bounded number of cycles for completion/cancellation."""

        require_positive_int("timeout_cycles", timeout_cycles)
        status = self.status()
        waited = 0
        while not status.terminal and waited < timeout_cycles:
            await ClockCycles(self._env.clock, 1)
            await self._env._sync()
            status = self.status()
            waited += 1
        if not status.terminal:
            raise CheckerIncomplete(
                f"uid {self.uid!r} ({self.kind}) did not complete within "
                f"{timeout_cycles} cycles: phase={status.phase} "
                f"accepted={status.accepted} retried={status.retried}"
            )
        return status

    def cancel_pending(self) -> None:
        if not self._task.done():
            self._task.cancel()


class ProbeQueueEnv:
    """Transaction-level ProbeQueue environment bound to one native DUT."""

    def __init__(
        self,
        dut: Any,
        *,
        capacity: int = 16384,
        coverage_enabled: bool = True,
        uid_prefix: str = "pq",
    ) -> None:
        self.dut = dut
        self.capacity = capacity
        self.coverage_enabled = coverage_enabled
        self.uid_prefix = uid_prefix
        self.bundle = None
        self.clock = None
        self.backend = None
        self.checker: ProbeQueueChecker | None = None
        self.monitor: ProbeQueueMonitor | None = None
        self._execution: Execution | None = None
        self._consumer: asyncio.Task[None] | None = None
        self._failure: BaseException | None = None
        self._uid_seq = 0
        self._entered = False
        self._closed = False
        self._finished = False
        self._handles: list[TransactionHandle] = []
        self._channel_tails: dict[str, asyncio.Task[None] | None] = {
            "probe": None,
            "tag": None,
            "data": None,
        }
        self._probe_driver: ProbeDriver | None = None
        self._tag_driver: EvictDriver | None = None
        self._data_driver: EvictDriver | None = None
        self._resp_driver: RespDriver | None = None
        self._reset_driver: ResetDriver | None = None
        self._pipe_ready_driver: PipeReadyDriver | None = None
        self._resvset_driver: ResvsetDriver | None = None
        self._lrsc_driver: LrscDriver | None = None
        self._evict_done_driver: EvictDoneDriver | None = None

    # -- lifecycle -------------------------------------------------------------
    async def __aenter__(self) -> "ProbeQueueEnv":
        if self._entered:
            raise RuntimeError("ProbeQueueEnv cannot be entered twice")
        self.bundle = bind_probequeue(self.dut)
        self.dut.InitClock("clock")
        self.clock = self.dut.GetXClock()
        self.checker = ProbeQueueChecker(coverage_enabled=self.coverage_enabled)
        self.monitor = ProbeQueueMonitor(self.dut, self.clock, capacity=self.capacity)
        self.backend = XCommClockBackend(self.clock)

        self._probe_driver = ProbeDriver(self.dut, self.clock)
        self._tag_driver = EvictDriver(self.dut, self.clock, "tag")
        self._data_driver = EvictDriver(self.dut, self.clock, "data")
        self._resp_driver = RespDriver(self.dut, self.clock)
        self._reset_driver = ResetDriver(self.dut, self.clock)
        self._pipe_ready_driver = PipeReadyDriver(self.dut, self.clock)
        self._resvset_driver = ResvsetDriver(self.dut, self.clock)
        self._lrsc_driver = LrscDriver(self.dut, self.clock)
        self._evict_done_driver = EvictDoneDriver(self.dut, self.clock)

        # Idle input levels before the first edge; reset is asserted from time
        # zero so the asynchronous reset is active before any clock edge.
        for name, spec in PORTS.items():
            if spec.direction.value == "in" and name != "clock":
                signal = getattr(self.dut, name)
                # Immediate writes make the value visible to the very next
                # rising edge; the default Rise mode delays input changes by
                # an extra cycle and would desynchronise the model.
                signal.AsImmWrite()
                signal.Set(0)
        self.dut.reset.AsImmWrite()
        self.dut.reset.Set(1)

        drivers = [
            self._probe_driver,
            self._tag_driver,
            self._data_driver,
            self._resp_driver,
            self._reset_driver,
            self._pipe_ready_driver,
            self._resvset_driver,
            self._lrsc_driver,
            self._evict_done_driver,
        ]
        self._execution = Execution(
            self.backend,
            drivers=drivers,
            monitors=[self.monitor.sampling_monitor],
        )
        await self._execution.__aenter__()
        self._entered = True
        self._consumer = asyncio.create_task(
            self._consume(), name="probequeue-checker-consumer"
        )
        await self.reset(cycles=5, release_settle=2)
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        pending = [h._task for h in self._handles if not h._task.done()]
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        if self._consumer is not None:
            self._consumer.cancel()
            try:
                await self._consumer
            except asyncio.CancelledError:
                pass
            self._consumer = None
        self._closed = True
        if self._execution is not None:
            await self._execution.__aexit__(exc_type, exc, traceback)
            self._execution = None

    async def _consume(self) -> None:
        assert self.monitor is not None
        assert self.checker is not None
        while True:
            try:
                transfer = await self.monitor.sampling_monitor.recv()
            except asyncio.CancelledError:
                return
            except Exception:
                return
            try:
                self.checker.on_snapshot(transfer.value)
            except BaseException as error:  # preserve first failure
                self._failure = error
                return

    def _raise_if_failed(self) -> None:
        if self._failure is not None:
            raise self._failure

    async def _sync(self) -> None:
        assert self.monitor is not None
        assert self.checker is not None
        for _ in range(200000):
            if self._failure is not None:
                raise self._failure
            if self.checker.processed >= len(self.monitor.captured_ticks):
                break
            await asyncio.sleep(0)
        else:
            raise CheckerError("checker consumer did not catch up with the monitor")
        self._raise_if_failed()

    def _require_open(self) -> None:
        if not self._entered or self._closed:
            raise RuntimeError("ProbeQueueEnv is not entered or already closed")

    # -- admission helpers -----------------------------------------------------
    def _next_uid(self, kind: str, uid: Any) -> Any:
        if uid is not None:
            return uid
        value = f"{self.uid_prefix}-{kind}-{self._uid_seq}"
        self._uid_seq += 1
        return value

    def _register_offer(self, kind: str, uid: Any) -> None:
        assert self.checker is not None
        if self._find_handle(uid) is not None or self.checker.ledger.has_uid(uid):
            raise ProtocolError(f"duplicate transaction uid {uid!r}")
        self.checker.note_offer(uid, kind)

    def _check_probe_block_free(self, address: int, uid: Any) -> None:
        """Reject same-block probe offers while one is offered/in flight.

        This is the legal-input precondition from the verification spec
        (OPEN-001): B requests are legal ProbeBlocks without a same-block
        in-flight duplicate.  The generated DUT has no reject port, so the
        environment admission boundary enforces the producer-side constraint
        rather than feeding an illegal duplicate as a functional stimulus.
        """

        block = block_of(address)
        for handle in self._handles:
            if handle.kind != "probe":
                continue
            if handle.status().terminal:
                continue
            if block_of(handle.request.address) == block:
                raise ProtocolError(
                    f"probe block {block:#x} is already offered/in flight under "
                    f"uid {handle.uid!r}; uid {uid!r} would violate the legal "
                    "B-channel domain (no same-block in-flight duplicate, OPEN-001)"
                )

    def _find_handle(self, uid: Any) -> TransactionHandle | None:
        for handle in self._handles:
            if handle.uid == uid:
                return handle
        return None

    def _new_handle(
        self,
        uid: Any,
        kind: str,
        request: Any,
        driver: Any,
    ) -> TransactionHandle:
        previous = self._channel_tails.get(kind)
        handle = TransactionHandle(
            self,
            uid,
            kind,
            request,
            driver=driver,
            previous=previous,
        )
        self._channel_tails[kind] = handle._task
        self._handles.append(handle)
        return handle

    # -- transaction API -------------------------------------------------------
    async def submit_probe(
        self,
        param: int,
        address: int,
        data: int,
        *,
        uid: Any = None,
    ) -> TransactionHandle:
        """Validate and offer one probe; return its phase handle.

        The call returns after the offer is recorded and, when the producer
        channel is free, after the payload has been emitted on the pins with
        valid asserted.  It does not wait for valid && ready acceptance.
        """

        self._require_open()
        assert self.checker is not None and self._probe_driver is not None
        transaction_uid = self._next_uid("probe", uid)
        request = ProbeRequest(
            uid=transaction_uid,
            param=param,
            address=address,
            data=data,
        )
        self._check_probe_block_free(request.address, transaction_uid)
        self._register_offer("probe", transaction_uid)
        handle = self._new_handle(
            transaction_uid, "probe", request, self._probe_driver
        )
        await handle.wait_emitted()
        return handle

    async def offer_probe(
        self,
        param: int,
        address: int,
        data: int,
        *,
        uid: Any = None,
    ) -> Any:
        """Compatibility synchronous wrapper: offer and wait for acceptance."""

        handle = await self.submit_probe(param, address, data, uid=uid)
        await handle.wait_accepted()
        return handle.uid

    async def submit_evict(
        self,
        kind: str,
        *,
        addr: int,
        vaddr: int,
        way_en: int,
        clean_only: int,
        probe: int,
        probe_id: int,
        uid: Any = None,
    ) -> TransactionHandle:
        """Validate and offer one tag/data evict; return its phase handle."""

        self._require_open()
        if kind == "tag":
            driver = self._tag_driver
        elif kind == "data":
            driver = self._data_driver
        else:
            raise ProtocolError(
                f"evict kind must be one of {EVICT_KINDS}, got {kind!r}"
            )
        assert self.checker is not None and driver is not None
        transaction_uid = self._next_uid(kind, uid)
        request = EvictRequest(
            uid=transaction_uid,
            kind=kind,
            addr=addr,
            vaddr=vaddr,
            way_en=way_en,
            clean_only=clean_only,
            probe=probe,
            probe_id=probe_id,
        )
        self._register_offer(kind, transaction_uid)
        handle = self._new_handle(transaction_uid, kind, request, driver)
        await handle.wait_emitted()
        return handle

    async def offer_evict(
        self,
        kind: str,
        *,
        addr: int,
        vaddr: int,
        way_en: int,
        clean_only: int,
        probe: int,
        probe_id: int,
        uid: Any = None,
    ) -> Any:
        """Compatibility synchronous wrapper: offer and wait for acceptance."""

        handle = await self.submit_evict(
            kind,
            addr=addr,
            vaddr=vaddr,
            way_en=way_en,
            clean_only=clean_only,
            probe=probe,
            probe_id=probe_id,
            uid=uid,
        )
        await handle.wait_accepted()
        return handle.uid

    async def respond(self, id: int, replay: int = 0, *, cycles: int = 1) -> None:
        self._require_open()
        require_int("response id", id, 3)
        require_bit("response replay", replay)
        require_positive_int("response cycles", cycles)
        assert self._resp_driver is not None
        await self._resp_driver.send(
            RespRequest(id=id, replay=replay, cycles=cycles)
        )
        await self._sync()

    async def evict_done(self, bits: int, *, cycles: int = 1) -> None:
        self._require_open()
        require_bit("evict_done bits", bits)
        require_positive_int("evict_done cycles", cycles)
        assert self._evict_done_driver is not None
        await self._evict_done_driver.send(
            EvictDoneRequest(bits=bits, cycles=cycles)
        )
        await self._sync()

    async def set_lrsc(
        self, valid: int = 1, block: int = 0, *, cycles: int = 1
    ) -> None:
        self._require_open()
        require_bit("lrsc valid", valid)
        require_int("lrsc block", block, 48)
        require_positive_int("lrsc cycles", cycles)
        assert self._lrsc_driver is not None
        await self._lrsc_driver.send(
            LrscRequest(valid=valid, block=block, cycles=cycles)
        )
        await self._sync()

    async def update_resv_set(self, value: int = 1, *, cycles: int = 1) -> None:
        self._require_open()
        require_bit("update_resv_set value", value)
        require_positive_int("update_resv_set cycles", cycles)
        assert self._resvset_driver is not None
        await self._resvset_driver.send(LevelRequest(value=value, cycles=cycles))
        await self._sync()

    async def pipe_ready(self, value: int, *, cycles: int = 1) -> None:
        self._require_open()
        require_bit("pipe_ready value", value)
        require_positive_int("pipe_ready cycles", cycles)
        assert self._pipe_ready_driver is not None
        await self._pipe_ready_driver.send(LevelRequest(value=value, cycles=cycles))
        await self._sync()

    async def wait_cycles(self, cycles: int = 1) -> None:
        self._require_open()
        require_positive_int("wait_cycles", cycles)
        await ClockCycles(self.clock, cycles)
        await self._sync()

    async def reset(self, *, cycles: int = 5, release_settle: int = 2) -> None:
        self._require_open()
        require_positive_int("reset cycles", cycles)
        require_non_negative_int("reset release_settle", release_settle)
        assert self._reset_driver is not None
        await self._reset_driver.send(ResetRequest(level=1, cycles=cycles))
        await self._reset_driver.send(ResetRequest(level=0, cycles=release_settle))
        await self._sync()

    # -- phase / completion queries -------------------------------------------
    def transaction_status(self, uid: Any) -> TransactionStatus | None:
        assert self.checker is not None
        return self.checker.ledger.status_of(uid)

    def find_handle(self, uid: Any) -> TransactionHandle | None:
        return self._find_handle(uid)

    def latest_snapshot(self) -> CycleSnapshot | None:
        assert self.monitor is not None
        return self.monitor.latest()

    def ledger_status(self) -> LedgerStatus:
        assert self.checker is not None
        return self.checker.ledger.status()

    @property
    def is_settled(self) -> bool:
        return self.ledger_status().settled

    def coverage_report(self) -> dict[str, Any]:
        assert self.checker is not None
        if self.checker.coverage is None:
            return {}
        report: dict[str, Any] = {}
        for name, group in self.checker.coverage.groups.items():
            reporter = getattr(group, "report", None)
            report[name] = reporter() if callable(reporter) else None
        return report

    async def finish(
        self,
        *,
        timeout_cycles: int = 200,
        observe_cycles: int = 2,
    ) -> LedgerStatus:
        assert self.checker is not None
        require_non_negative_int("timeout_cycles", timeout_cycles)
        require_non_negative_int("observe_cycles", observe_cycles)
        self._raise_if_failed()
        waited = 0
        while waited < timeout_cycles:
            await self._sync()
            if self.checker.ledger.is_settled():
                break
            await ClockCycles(self.clock, 1)
            waited += 1
        await self._sync()
        status = self.checker.ledger.status()
        if not status.settled:
            raise CheckerIncomplete(
                "ProbeQueue obligations unresolved after bounded finish: "
                f"outstanding={status.outstanding} "
                f"pending_offer={status.pending_offer} "
                f"uids={status.outstanding_uids} pending={status.pending_uids}"
            )
        for _ in range(observe_cycles):
            await ClockCycles(self.clock, 1)
        await self._sync()
        final_status = self.checker.finalize()
        self._finished = True
        return final_status


__all__ = ["ProbeQueueEnv", "TransactionHandle"]
