"""Real-DUT environment for reri_error_adapter."""

from __future__ import annotations

from collections import deque
from typing import Iterable

from toffee import Agent
from .backend import IndexedClockBackend as XCommClockBackend
from toffee.execution import Execution
from toffee.sync_drivers import ClockCycles

from suites.cache.l2.testbenches.reri_error_adapter.checker import (
    CheckerStatus,
    EnvironmentCheckError,
    ReriErrorAdapterChecker,
)
from suites.cache.l2.testbenches.reri_error_adapter.coverage import instantiate_formal_groups, instantiate_selftest_group
from suites.cache.l2.testbenches.reri_error_adapter.env.bundle import PortClaims, ReriErrorAdapterBundle
from suites.cache.l2.testbenches.reri_error_adapter.env.driver import ErrorEventDriver, ResetDriver, TlTransactionDriver
from suites.cache.l2.testbenches.reri_error_adapter.env.monitor import ReriErrorAdapterMonitor
from suites.cache.l2.testbenches.reri_error_adapter.transactions import (
    CycleSnapshot,
    ErrorEvent,
    TlExpectedResponse,
    TlObservation,
    TlRequest,
    TlSnapshot,
    TransactionError,
)


class ReriErrorAdapterEnv:
    """Own one Execution, all drivers, the monitor, and the checker ledger."""

    def __init__(self, dut) -> None:
        self._dut = dut
        self.bundle = ReriErrorAdapterBundle(dut)
        self.claims = PortClaims()
        dut.InitClock("clock")
        # Write input values immediately so they are stable before the sampled
        # rising edge; the Execution remains the only clock promoter.
        dut.xport.AsImmWrite()
        self.backend = XCommClockBackend(dut.GetXClock())
        self.reset_driver = ResetDriver(dut, self.bundle, self.claims)
        self.tl_driver = TlTransactionDriver(dut, self.bundle, self.claims)
        self.error_driver = ErrorEventDriver(dut, self.bundle, self.claims)
        self.monitor = ReriErrorAdapterMonitor(self.bundle)
        self.checker = ReriErrorAdapterChecker()
        self.execution = Execution(
            self.backend,
            agents=[
                Agent("reset", driver=self.reset_driver),
                Agent("tl", driver=self.tl_driver, monitors={"events": self.monitor}),
                Agent("error", driver=self.error_driver),
            ],
        )
        self.coverage = instantiate_formal_groups()
        self.selftest_coverage = instantiate_selftest_group()
        self._history: deque[CycleSnapshot] = deque(maxlen=256)
        self._reset_history: list[CycleSnapshot] = []
        self._started = False
        self._finished = False

    @property
    def clock(self):
        return self.bundle.ports["clock"]

    @property
    def history(self) -> tuple[CycleSnapshot, ...]:
        return tuple(self._history)

    @property
    def reset_history(self) -> tuple[CycleSnapshot, ...]:
        return tuple(self._reset_history)

    @property
    def status(self) -> CheckerStatus:
        return self.checker.status

    async def start(self) -> "ReriErrorAdapterEnv":
        """Enter the single Execution and establish the reset initial state."""

        if self._started:
            raise RuntimeError("environment is already started")
        if self._finished:
            raise RuntimeError("finished environment cannot be restarted")
        await self.execution.__aenter__()
        self._started = True
        try:
            await self.reset()
        except BaseException:
            await self.execution.__aexit__(None, None, None)
            self._started = False
            raise
        return self

    async def _next_snapshot(self) -> CycleSnapshot:
        transfer = await self.monitor.recv()
        snapshot = transfer.value
        # Autonomous monitor work can queue idle samples; one logical cycle
        # consumes exactly one post-edge snapshot.
        self.monitor.drain_pending()
        self._history.append(snapshot)
        return snapshot

    async def _advance_cycles(self, cycles: int) -> tuple[CycleSnapshot, ...]:
        if cycles < 0:
            raise ValueError("cycles must be non-negative")
        snapshots: list[CycleSnapshot] = []
        for _ in range(cycles):
            self.monitor.drain_pending()
            await ClockCycles(self.clock, 1)
            snapshots.append(await self._next_snapshot())
        return tuple(snapshots)

    async def reset(
        self,
        *,
        assert_cycles: int = 1,
        release_cycles: int = 1,
    ) -> tuple[CycleSnapshot, ...]:
        """Apply the candidate asynchronous reset without clearing accepted debt."""

        if not self._started:
            raise RuntimeError("reset requires a started environment")
        if assert_cycles <= 0 or release_cycles <= 0:
            raise ValueError("reset cycle counts must be positive")
        if self.checker.status.outstanding:
            raise EnvironmentCheckError(
                "reset cannot silently cancel outstanding TL obligations before "
                "the platform reset-cancel contract is established"
            )
        self.reset_driver.drive(1)
        asserted = await self._advance_cycles(assert_cycles)
        self.reset_driver.drive(0)
        released = await self._advance_cycles(release_cycles)
        snapshots = asserted + released
        self._reset_history.extend(snapshots)
        return snapshots

    async def probe_tl_channel(
        self,
        *,
        a_valid: int,
        d_ready: int,
        opcode: int = 0,
        size: int = 0,
        source: int = 0,
        address: int = 0,
        mask: int = 0,
        data: int = 0,
    ) -> TlSnapshot:
        """Observe one raw TL channel state without claiming a normal transaction.

        This entry exists for active valid/ready coverage and for explicitly
        open-domain candidate probes.  It drives through the same unique TL
        driver and lossless monitor as ``offer_tl``; callers must perform their
        own checks and must not treat the observation as a confirmed TL
        transaction where the input lies outside the normal API domain.
        """

        if not self._started or self._finished:
            raise RuntimeError("TL channel probe requires an active environment")
        self.monitor.drain_pending()
        await self.tl_driver.drive_channel(
            a_valid=a_valid,
            d_ready=d_ready,
            opcode=opcode,
            size=size,
            source=source,
            address=address,
            mask=mask,
            data=data,
        )
        try:
            snapshot = await self._next_snapshot()
        finally:
            self.tl_driver.idle()
        return snapshot.tl

    async def probe_reset_cycle(
        self,
        *,
        tl: dict | None = None,
        error_events: Iterable[ErrorEvent] = (),
    ) -> tuple[CycleSnapshot, CycleSnapshot]:
        """Observe one reset-asserted cycle and one released cycle.

        This helper is limited to explicitly uncertain OPEN-07 candidate
        probes.  It deliberately leaves transaction-ledger accounting to the
        calling test because reset cancellation semantics are not confirmed.
        """

        if not self._started or self._finished:
            raise RuntimeError("reset probe requires an active environment")
        if self.checker.status.outstanding:
            raise EnvironmentCheckError(
                "reset probe cannot bypass an outstanding normal TL obligation"
            )
        self.monitor.drain_pending()
        self.reset_driver.drive(1)
        try:
            if tl is None:
                self.tl_driver.idle()
            else:
                self.tl_driver.drive_now(**tl)
            self.error_driver.drive_now(tuple(error_events))
            asserted = await self._advance_cycles(1)
        finally:
            self.tl_driver.idle()
            self.error_driver.idle()
            self.reset_driver.drive(0)
        released = await self._advance_cycles(1)
        self._reset_history.extend(asserted + released)
        return asserted[0], released[0]

    async def offer_tl(
        self,
        request: TlRequest,
        *,
        expected_response: TlExpectedResponse | None = None,
        require_completion: bool | None = None,
        timeout_cycles: int = 4,
    ) -> TlObservation:
        """Offer one validated TL transaction for exactly one rising edge.

        Emission is the driver call. Acceptance, response observation, and
        completion are then read from the same-edge monitor snapshot and
        recorded by the checker. The candidate DUT has no buffered response
        stage, so this method never adds hidden Execution steps or waits for a
        later cycle.
        """

        if not isinstance(request, TlRequest):
            raise TypeError(
                f"offer_tl requires TlRequest, got {type(request).__name__}"
            )
        if expected_response is not None and not isinstance(
            expected_response, TlExpectedResponse
        ):
            raise TypeError(
                "expected_response must be TlExpectedResponse, got "
                f"{type(expected_response).__name__}"
            )
        if expected_response is not None and not request.d_ready:
            raise TransactionError(
                "expected_response requires d_ready=1; a backpressured offer "
                "cannot claim transaction completion"
            )
        if not self._started or self._finished:
            raise RuntimeError("TL offer requires an active environment")
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")

        self.monitor.drain_pending()
        await self.tl_driver.send(request)
        try:
            snapshot = await self._next_snapshot()
        finally:
            self.tl_driver.idle()
        completion_required = (
            bool(request.d_ready)
            if require_completion is None
            else bool(require_completion)
        )
        self.checker.observe(
            snapshot,
            offered_request=request,
            expected_response=expected_response,
            require_completion=completion_required,
            require_response_offer=True,
        )
        return TlObservation(request=request, snapshot=snapshot.tl)

    async def tl_read(
        self,
        address: int,
        *,
        source: int = 0,
        size: int = 2,
        mask: int = 0xFF,
        expected_response: TlExpectedResponse | None = None,
        timeout_cycles: int = 4,
    ) -> TlObservation:
        request = TlRequest(
            opcode=4,
            size=size,
            source=source,
            address=address,
            mask=mask,
            data=0,
            d_ready=1,
        )
        return await self.offer_tl(
            request,
            expected_response=expected_response,
            timeout_cycles=timeout_cycles,
        )

    async def tl_write(
        self,
        address: int,
        data: int,
        *,
        mask: int = 0xFF,
        source: int = 0,
        size: int = 2,
        expected_response: TlExpectedResponse | None = None,
        timeout_cycles: int = 4,
    ) -> TlObservation:
        request = TlRequest.write(
            address=address,
            data=data,
            source=source,
            size=size,
            mask=mask,
            d_ready=1,
        )
        return await self.offer_tl(
            request,
            expected_response=expected_response,
            timeout_cycles=timeout_cycles,
        )

    async def pulse_errors(
        self,
        events: Iterable[ErrorEvent],
        *,
        timeout_cycles: int = 4,
    ) -> CycleSnapshot:
        """Emit at most one legal event per source for one rising edge."""

        if not self._started or self._finished:
            raise RuntimeError("error pulse requires an active environment")
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        self.monitor.drain_pending()
        await self.error_driver.send(tuple(events))
        try:
            snapshot = await self._next_snapshot()
        finally:
            self.error_driver.idle()
        self.checker.observe(snapshot)
        return snapshot

    async def idle(self, cycles: int = 1) -> tuple[CycleSnapshot, ...]:
        """Advance idle cycles through the Execution and update the ledger."""

        snapshots = await self._advance_cycles(cycles)
        for snapshot in snapshots:
            self.checker.observe(snapshot)
        return snapshots

    async def finish(
        self,
        *,
        timeout_cycles: int = 4,
        observe_cycles: int = 0,
    ) -> CheckerStatus:
        """Seal the ledger and release Execution resources without resetting DUT."""

        if self._finished:
            return self.checker.status
        if timeout_cycles <= 0 or observe_cycles < 0:
            raise ValueError("finish budgets must be non-negative")
        try:
            if self._started and observe_cycles:
                await self.idle(observe_cycles)
            return self.checker.finish()
        finally:
            if self._started:
                await self.execution.__aexit__(None, None, None)
                self._started = False
            self._finished = True


__all__ = ["ReriErrorAdapterEnv"]
