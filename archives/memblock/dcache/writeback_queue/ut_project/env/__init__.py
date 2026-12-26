"""WritebackQueue environment package.

The environment binds the real native DUT through the channel Bundle, owns a
single Toffee Execution with one driver per channel and one explicit
pre-edge all-channel monitor, and exposes transaction-level reset/offer/ready/
grant/finish operations.  Tests never drive or poll physical pins directly.
The environment's step_cycle() is the only clock stepper: it waits for the
pre-edge DriveStable phase, captures one immutable snapshot of every channel,
updates the independent checker, and then commits the rising edge.
"""

from __future__ import annotations

from typing import Dict, Optional, Tuple

from toffee import DriveStable, Execution, RisingEdge, XCommClockBackend

from coverage import WritebackQueueCoverage
from dut.WritebackQueue import DUTWritebackQueue

from .bundle import (
    PORT_SPECS,
    PortOwnership,
    WritebackQueueBundle,
    bind_writeback_queue_bundle,
)
from .checker import (
    CheckerError,
    GrantAckEvent,
    ReleaseResponseEvent,
    WritebackQueueChecker,
)
from .driver import (
    DownstreamDriver,
    DriverTimeoutError,
    MissCheckDriver,
    RequestDriver,
    ResetDriver,
    commit_level,
)
from .monitor import CycleSnapshot, WritebackQueueMonitor

__all__ = [
    "DUTWritebackQueue",
    "DownstreamDriver",
    "DriverTimeoutError",
    "MissCheckDriver",
    "PORT_SPECS",
    "PortOwnership",
    "RequestDriver",
    "ResetDriver",
    "WritebackQueueBundle",
    "WritebackQueueChecker",
    "WritebackQueueEnv",
    "WritebackQueueMonitor",
    "CheckerError",
    "CycleSnapshot",
    "GrantAckEvent",
    "ReleaseResponseEvent",
    "bind_writeback_queue_bundle",
    "commit_level",
]


class WritebackQueueEnv:
    """Bind the real native DUT and own execution, drivers, monitor, checker."""

    def __init__(self, dut: DUTWritebackQueue, *, monitor_capacity: int = 4096):
        self.dut = dut
        # Register the actual clock pin with the generated XClock before the
        # Toffee backend takes its single execution lease.
        dut.InitClock("clock")
        self.bundle = bind_writeback_queue_bundle(dut, claim=False)
        self.ownership = self.bundle.ownership
        self.clock = self.bundle.clock
        self.backend = XCommClockBackend(dut)

        self.reset_driver = ResetDriver(self.bundle)
        self.request_driver = RequestDriver(self.bundle)
        self.downstream_drivers: Tuple[DownstreamDriver, DownstreamDriver] = (
            DownstreamDriver(self.bundle, 0),
            DownstreamDriver(self.bundle, 1),
        )
        self.miss_driver = MissCheckDriver(self.bundle)
        self.monitor = WritebackQueueMonitor(self.bundle, self.clock)
        self.coverage = WritebackQueueCoverage()
        self.checker = WritebackQueueChecker(coverage=self.coverage)

        # The clock pin is advanced only by the single Execution backend; the
        # ownership registry records that harness role explicitly.
        self.ownership.claim_drive("clock_reset", ("clock",), token=self.backend)
        self._claim_output_observers()
        self.ownership.validate_complete()

        self._execution = Execution(
            self.backend,
            drivers=[
                self.reset_driver,
                self.request_driver,
                self.downstream_drivers[0],
                self.downstream_drivers[1],
                self.miss_driver,
            ],
            monitors=[self.monitor],
        )
        self._entered = False
        self._checker_error: Optional[BaseException] = None
        self._steps = 0
        self._issued: Optional[object] = None
        self._issued_target = 0
        self._release_cursor = 0
        self._grant_cursor = 0

    def _claim_output_observers(self) -> None:
        by_owner: Dict[str, list] = {}
        for spec in PORT_SPECS.values():
            if spec.direction == "out":
                by_owner.setdefault(spec.owner, []).append(spec.name)
        for owner, names in by_owner.items():
            self.ownership.claim_observe(owner, names, token=self.monitor)

    # ------------------------------------------------------------------
    # Execution lifecycle
    # ------------------------------------------------------------------
    async def __aenter__(self) -> "WritebackQueueEnv":
        if self._entered:
            raise RuntimeError("WritebackQueueEnv is already entered")
        await self._execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        errors = []
        try:
            await self._execution.__aexit__(exc_type, exc, traceback)
        except BaseException as error:
            errors.append(error)
        self._entered = False
        if exc_type is None and errors:
            raise errors[0]

    # ------------------------------------------------------------------
    # Single cycle stepper + checker update
    # ------------------------------------------------------------------
    def _raise_if_failed(self) -> None:
        if self._checker_error is not None:
            raise self._checker_error

    async def step_cycle(self) -> CycleSnapshot:
        """Sample pre-edge all channels, update checker, then commit edge."""

        self._raise_if_failed()
        await DriveStable(self.clock)
        snapshot = self.monitor.capture_now()
        try:
            self.checker.observe(snapshot)
        except BaseException as error:
            self._checker_error = error
            raise
        self._steps += 1
        await RisingEdge(self.clock)
        return snapshot

    # ------------------------------------------------------------------
    # Transaction-level environment API
    # ------------------------------------------------------------------
    async def reset(self, cycles: int = 4) -> None:
        """Assert async reset for cycles, release, and verify idle recovery."""

        self._raise_if_failed()
        await self.reset_driver.pulse(cycles=cycles, env=self)
        self._raise_if_failed()

    @property
    def pending_issued(self):
        """The request currently driven on io_req but not yet accepted, if any."""

        return self._issued

    @property
    def last_snapshot(self) -> Optional[CycleSnapshot]:
        return self.monitor.last_snapshot

    async def advance(self, cycles: int = 1) -> Tuple[CycleSnapshot, ...]:
        """Advance the shared Execution by a bounded number of cycles.

        This is the environment-level clock step API so tests never touch
        physical pins or install a second stepper inside the Execution.
        """

        self._raise_if_failed()
        snapshots = []
        for _ in range(max(1, int(cycles))):
            snapshots.append(await self.step_cycle())
        return tuple(snapshots)

    async def issue(self, request):
        """Validate and drive one request on io_req; do not step or accept it.

        Observable condition: pending_issued is set and the request payload is
        driven valid, while accepted_count has not changed yet.  Acceptance
        only happens on a rising edge with io_req_valid && io_req_ready, which
        requires a subsequent accept/advance call.
        """

        from transactions import WritebackRequest, validate_payload

        self._raise_if_failed()
        if self._issued is not None:
            raise RuntimeError(
                "a previous issued request is still pending acceptance/withdrawal"
            )
        if not isinstance(request, WritebackRequest):
            request = validate_payload(dict(request))
        self.request_driver.start(request)
        self.checker.record_offered(request)
        self._issued = request
        self._issued_target = self.checker.accepted_count + 1
        return request

    async def accept(self, *, timeout_cycles: int = 20) -> CycleSnapshot:
        """Hold the issued payload until its accepting rising edge or timeout.

        Acceptance is observable only through a cycle snapshot with
        req_fire (req_valid && req_ready); the payload is withdrawn after the
        accepting edge or on timeout.  A timeout leaves the offer pending so
        finish reports the missing acceptance instead of hiding it.
        """

        if self._issued is None:
            raise RuntimeError("accept() requires a request issued by issue()/offer()")
        self._raise_if_failed()
        request = self._issued
        target = self._issued_target
        try:
            for _ in range(max(1, int(timeout_cycles))):
                snapshot = await self.step_cycle()
                if snapshot.req_fire:
                    if self.checker.accepted_count < target:
                        raise AssertionError(
                            "request driver observed a fire but checker did not "
                            "accept the offer"
                        )
                    self._raise_if_failed()
                    return snapshot
            raise DriverTimeoutError(
                f"io_req request addr=0x{request.addr:x} was not accepted "
                f"within {timeout_cycles} cycles"
            )
        finally:
            self.request_driver.withdraw()
            self._issued = None

    async def offer(self, request, *, timeout_cycles: int = 20):
        """Issue one legal request and hold until its accepting rising edge."""

        await self.issue(request)
        return await self.accept(timeout_cycles=timeout_cycles)

    async def next_release_response(
        self, *, timeout_cycles: int = 20
    ) -> ReleaseResponseEvent:
        """Wait for the next compared C response beat, if any.

        A response is observable only at a C-channel handshake rising edge
        already compared by the independent checker; timeout raises without
        synthesizing or rescanning raw idle outputs.
        """

        self._raise_if_failed()
        waited = 0
        while True:
            events = self.checker.release_events[self._release_cursor:]
            if events:
                event = events[0]
                self._release_cursor += 1
                return event
            if waited >= max(0, int(timeout_cycles)):
                raise DriverTimeoutError(
                    f"no C response beat within {timeout_cycles} cycles"
                )
            await self.step_cycle()
            waited += 1

    async def next_grant_ack(self, *, timeout_cycles: int = 20) -> GrantAckEvent:
        """Wait for the next compared D ReleaseAck handshake."""

        self._raise_if_failed()
        waited = 0
        while True:
            events = self.checker.grant_events[self._grant_cursor:]
            if events:
                event = events[0]
                self._grant_cursor += 1
                return event
            if waited >= max(0, int(timeout_cycles)):
                raise DriverTimeoutError(
                    f"no D grant ack within {timeout_cycles} cycles"
                )
            await self.step_cycle()
            waited += 1

    async def wait_for_ack_waiter(
        self, source: Optional[int] = None, *, timeout_cycles: int = 20
    ) -> Tuple[int, ...]:
        """Wait until at least one accepted entry is waiting for a D ack."""

        self._raise_if_failed()

        def waiting() -> Tuple[int, ...]:
            return tuple(
                sorted(
                    entry.source
                    for entry in self.checker.outstanding
                    if entry.waiting_ack
                    and (source is None or entry.source == source)
                )
            )

        for _ in range(max(0, int(timeout_cycles))):
            found = waiting()
            if found:
                return found
            await self.step_cycle()
        found = waiting()
        if found:
            return found
        raise DriverTimeoutError(
            f"no entry waiting for D ack (source={source}) within "
            f"{timeout_cycles} cycles"
        )

    async def set_release_ready(self, channel: int, ready: int) -> None:
        self._raise_if_failed()
        self.downstream_drivers[channel].set_release_ready(ready)

    async def send_grant(
        self, channel: int, source: int, *, timeout_cycles: int = 20
    ):
        self._raise_if_failed()
        target = self.checker.grant_acks + 1
        snapshot = await self.downstream_drivers[channel].send(
            source, env=self, timeout_cycles=timeout_cycles
        )
        if self.checker.grant_acks < target:
            raise AssertionError(
                "grant driver observed a fire but checker did not record the ack"
            )
        self._raise_if_failed()
        return snapshot

    async def drive_grant(self, channel: int, valid: int, source: int) -> None:
        """Drive grant level inputs without waiting for ready (negative control)."""

        self._raise_if_failed()
        self.downstream_drivers[channel].set_grant_inputs(valid, source)

    async def drive_miss_check(self, channel: int, valid: int, bits: int) -> None:
        self._raise_if_failed()
        self.miss_driver.drive_check(channel, valid, bits)

    async def finish(self, timeout_cycles: int = 40, observe_cycles: int = 2) -> None:
        """Settle all accepted obligations within a bound; never reset/flush."""

        self._raise_if_failed()
        waited = 0
        while waited < timeout_cycles and not self.checker.is_quiescent():
            await self.step_cycle()
            waited += 1
        self._raise_if_failed()
        self.checker.assert_complete()
        if observe_cycles > 0:
            for _ in range(observe_cycles):
                await self.step_cycle()
            self._raise_if_failed()
            self.checker.assert_complete()
        self.checker.finish()

    @property
    def steps(self) -> int:
        return self._steps

    def finish_sync(self) -> None:
        """Release the native DUT; used only when no async Execution is active."""

        self.dut.Finish()
