"""Transaction environment for the real LoadQueueRAW native DUT.

`LoadQueueRAWEnv` owns one `Execution` over `XCommClockBackend(dut.GetXClock())`,
binds every exported port through `env.bundle`, registers one driver per input
owner and one cycle-capture monitor, and exposes transaction-level methods.
Only `Execution` advances the clock; tests never call `dut.Step` directly.
"""

from __future__ import annotations

from typing import Any

from toffee import ClockCycles, Execution, FallingEdge, RisingEdge, XCommClockBackend
from toffee.signals import as_xdata

from coverage import LoadQueueRAWCoverage
from transactions import (
    CompletionStatus,
    QueryOfferResult,
    QueryRequest,
    QueryRevokePulse,
    RedirectEmissionResult,
    RedirectRequest,
    ResetResult,
    RevokeEmissionResult,
    SqPtr,
    SqPtrUpdateResult,
    StoreEmissionResult,
    StoreRequest,
    idle_mapping,
)

from .bundle import BundleSet, bind_bundles, default_channel_specs
from .checker import EnvChecker
from .driver import (
    PersistentInputDriver,
    QueryHandshakeDriver,
    ResetDriver,
    SingleCycleInputDriver,
)
from .monitor import CycleCaptureMonitor, CycleSnapshot


class LoadQueueRAWEnv:
    """Async transaction environment for LoadQueueRAW."""

    def __init__(
        self,
        dut: Any,
        *,
        instance_prefix: str = "loadqueueraw",
        enable_coverage: bool = True,
    ) -> None:
        self.dut = dut
        self.clock = as_xdata(dut.clock)
        self.bound: BundleSet = bind_bundles(dut)
        self.backend = XCommClockBackend(dut.GetXClock())
        self.monitor = CycleCaptureMonitor(self.bound, self.clock, capacity=4096)

        self.coverage = (
            LoadQueueRAWCoverage(instance_prefix) if enable_coverage else None
        )
        self.checker = EnvChecker(self.coverage)

        raw_specs = default_channel_specs()
        self.reset_driver = ResetDriver(
            self.clock, self.bound, "reset", {"reset": 0}, name="reset"
        )
        self.query_drivers = [
            QueryHandshakeDriver(
                self.clock,
                self.bound,
                lane,
                idle_mapping(raw_specs[f"query_{lane}_in"]),
            )
            for lane in range(3)
        ]
        self.store_drivers = [
            SingleCycleInputDriver(
                self.clock,
                self.bound,
                f"storeIn_{port}",
                idle_mapping(raw_specs[f"storeIn_{port}"]),
                name=f"storeIn_{port}",
            )
            for port in range(2)
        ]
        self.redirect_driver = SingleCycleInputDriver(
            self.clock,
            self.bound,
            "redirect",
            idle_mapping(raw_specs["redirect"]),
            name="redirect",
        )
        self.sq_ptr_driver = PersistentInputDriver(
            self.clock,
            self.bound,
            "stAddrReadySqPtr",
            idle_mapping(raw_specs["stAddrReadySqPtr"]),
            name="stAddrReadySqPtr",
        )

        # Formal coverage groups in coverage.py are transaction-level manual
        # samplers (sample_* methods called from the single checker path after
        # independent comparison); they are not signal-bound groups and must
        # not be passed to Execution(coverage=...).  They register themselves
        # with the runner's capture context when sampled.
        self.execution = Execution(
            self.backend,
            drivers=[
                self.reset_driver,
                *self.query_drivers,
                *self.store_drivers,
                self.redirect_driver,
                self.sq_ptr_driver,
            ],
            monitors=[self.monitor],
        )
        self._history: list[CycleSnapshot] = []
        self._started = False
        self._last_rollback_tick = [-1, -1]
        self._last_mdp_train_tick = -1

        if "clock" in self.bound.driver_owners():
            raise RuntimeError("clock pin must be owned by XCommClockBackend, not a driver")

    # -- lifecycle ---------------------------------------------------------
    async def __aenter__(self) -> "LoadQueueRAWEnv":
        if self._started:
            raise RuntimeError("LoadQueueRAWEnv cannot be entered twice")
        await self.execution.__aenter__()
        self._started = True
        self._process_snapshots()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        try:
            await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._started = False

    # -- single snapshot consumer -----------------------------------------
    def _process_snapshots(self) -> None:
        for snapshot in self.monitor.consume_new():
            self._history.append(snapshot)
            self.checker.on_snapshot(snapshot)

    @property
    def history(self) -> tuple[CycleSnapshot, ...]:
        return tuple(self._history)

    @property
    def tick(self) -> int:
        return int(self.backend.tick)

    def latest_snapshot(self) -> CycleSnapshot:
        if not self._history:
            raise RuntimeError("no cycle snapshot captured yet")
        return self._history[-1]

    def _new_snapshots(self, start_index: int) -> tuple[CycleSnapshot, ...]:
        return tuple(self._history[start_index:])

    # -- cycle advancement ------------------------------------------------
    async def wait_cycles(self, cycles: int) -> int:
        """Advance exactly `cycles` rising edges and process their snapshots."""

        if type(cycles) is not int or cycles < 0:
            raise ValueError(f"cycles must be a non-negative int, got {cycles!r}")
        if cycles:
            await ClockCycles(self.clock, cycles)
            self._process_snapshots()
        return self.tick

    # -- input transaction API -------------------------------------------
    async def reset(self, cycles: int = 6, warmup_cycles: int = 4) -> ResetResult:
        """Assert reset for `cycles` rising edges, release, then warm up."""

        event = await self.reset_driver.send(cycles)
        self._process_snapshots()
        if warmup_cycles:
            await self.wait_cycles(warmup_cycles)
        return ResetResult(
            reset_cycles=cycles,
            warmup_cycles=warmup_cycles,
            deassert_tick=int(event.tick),
            tick=self.tick,
        )

    async def offer_query(self, lane: int, query: QueryRequest) -> QueryOfferResult:
        """Offer a query on `lane` and report emission vs handshake acceptance.

        The returned `offered_tick` marks the start of the offer; the
        `accepted_tick` is taken from the captured rising-edge snapshot that
        showed both `req_valid == 1` and `req_ready == 1`.  Driver return alone
        is not treated as acceptance.
        """

        if lane not in (0, 1, 2):
            raise ValueError(f"query lane must be 0, 1 or 2, got {lane!r}")
        if not isinstance(query, QueryRequest):
            raise TypeError(f"query must be QueryRequest, got {type(query).__name__}")
        start_tick = self.tick
        start_index = len(self._history)
        await self.query_drivers[lane].send(query.to_bundle_mapping())
        self._process_snapshots()
        accepted_snapshot = None
        for snapshot in self._new_snapshots(start_index):
            lane_snapshot = snapshot.query[lane]
            if lane_snapshot.req_valid == 1 and lane_snapshot.req_ready == 1:
                accepted_snapshot = snapshot
                break
        if accepted_snapshot is None:
            observed = [
                (snapshot.tick, snapshot.query[lane].req_valid, snapshot.query[lane].req_ready)
                for snapshot in self._new_snapshots(start_index)
            ]
            raise AssertionError(
                f"query lane {lane} was driven but no captured rising edge showed "
                f"req_valid && req_ready; observed (tick, valid, ready)={observed}"
            )
        accepted_tick = accepted_snapshot.tick
        return QueryOfferResult(
            lane=lane,
            request=query,
            offered=True,
            offered_tick=start_tick,
            accepted=True,
            accepted_tick=accepted_tick,
            wait_cycles=(accepted_tick - start_tick) // 2,
            acceptance_snapshot_tick=accepted_snapshot.tick,
        )

    async def send_query_revoke(
        self, lane: int, revoke_last_cycle: int = 0, revoke_last_last_cycle: int = 0
    ) -> RevokeEmissionResult:
        """Drive one legal single-cycle revoke pulse on a query lane.

        The pulse carries `req_valid=0` and only the requested history revoke
        bits.  It targets the lane's real accept history from one or two rising
        edges earlier; tests must establish that legal history before pulsing.
        """

        if lane not in (0, 1, 2):
            raise ValueError(f"query lane must be 0, 1 or 2, got {lane!r}")
        pulse = QueryRevokePulse(
            revoke_last_cycle=revoke_last_cycle,
            revoke_last_last_cycle=revoke_last_last_cycle,
        )
        start_index = len(self._history)
        await self.query_drivers[lane].send(pulse)
        self._process_snapshots()
        emitted = next(
            (
                snapshot
                for snapshot in self._new_snapshots(start_index)
                if snapshot.query[lane].req_valid == 0
                and snapshot.query[lane].revoke_last_cycle == pulse.revoke_last_cycle
                and snapshot.query[lane].revoke_last_last_cycle
                == pulse.revoke_last_last_cycle
            ),
            None,
        )
        if emitted is None:
            raise AssertionError(
                f"query lane {lane} revoke pulse was driven but no captured rising "
                f"edge showed the expected sideband; ticks="
                f"{[s.tick for s in self._new_snapshots(start_index)]}"
            )
        return RevokeEmissionResult(
            lane=lane, request=pulse, emitted_tick=emitted.tick
        )

    async def send_store(self, port: int, store: StoreRequest) -> StoreEmissionResult:
        """Drive one Valid-only store address event on `port`."""

        if port not in (0, 1):
            raise ValueError(f"store port must be 0 or 1, got {port!r}")
        if not isinstance(store, StoreRequest):
            raise TypeError(f"store must be StoreRequest, got {type(store).__name__}")
        start_index = len(self._history)
        await self.store_drivers[port].send(store.to_bundle_mapping())
        self._process_snapshots()
        emitted = next(
            (
                snapshot
                for snapshot in self._new_snapshots(start_index)
                if snapshot.store_in[port].valid == 1
            ),
            None,
        )
        if emitted is None:
            raise AssertionError(
                f"store port {port} was driven but no captured rising edge showed "
                f"valid=1; ticks={[s.tick for s in self._new_snapshots(start_index)]}"
            )
        return StoreEmissionResult(
            port=port, request=store, emitted_tick=emitted.tick
        )

    async def send_redirect(self, redirect: RedirectRequest) -> RedirectEmissionResult:
        """Drive one Valid-only redirect event."""

        if not isinstance(redirect, RedirectRequest):
            raise TypeError(
                f"redirect must be RedirectRequest, got {type(redirect).__name__}"
            )
        start_index = len(self._history)
        await self.redirect_driver.send(redirect.to_bundle_mapping())
        self._process_snapshots()
        emitted = next(
            (
                snapshot
                for snapshot in self._new_snapshots(start_index)
                if snapshot.redirect.valid == 1
            ),
            None,
        )
        if emitted is None:
            raise AssertionError(
                "redirect was driven but no captured rising edge showed valid=1; "
                f"ticks={[s.tick for s in self._new_snapshots(start_index)]}"
            )
        return RedirectEmissionResult(request=redirect, emitted_tick=emitted.tick)

    async def set_st_addr_ready_sq_ptr(self, sq_ptr: SqPtr) -> SqPtrUpdateResult:
        """Apply a persistent stAddrReadySqPtr input value."""

        if not isinstance(sq_ptr, SqPtr):
            raise TypeError(f"sq_ptr must be SqPtr, got {type(sq_ptr).__name__}")
        start_index = len(self._history)
        await self.sq_ptr_driver.send(sq_ptr.to_mapping())
        self._process_snapshots()
        applied = next(
            (
                snapshot
                for snapshot in self._new_snapshots(start_index)
                if snapshot.sq_ptr.first_flag == sq_ptr.first_flag
                and snapshot.sq_ptr.second_flag == sq_ptr.second_flag
                and snapshot.sq_ptr.value == sq_ptr.value
            ),
            None,
        )
        if applied is None:
            raise AssertionError(
                "stAddrReadySqPtr was driven but no captured rising edge showed "
                f"the applied value {sq_ptr}; ticks="
                f"{[s.tick for s in self._new_snapshots(start_index)]}"
            )
        return SqPtrUpdateResult(value=sq_ptr, emitted_tick=applied.tick)

    async def drive_invalid_payload_cycle(
        self,
        *,
        query_payloads: dict[int, QueryRequest] | None = None,
        store_payloads: dict[int, StoreRequest] | None = None,
        redirect: RedirectRequest | None = None,
    ) -> int:
        """Drive one rising edge with every input valid=0 and optional bits.

        Only payload bits are taken from the supplied transactions; their valid
        bits are forced to 0 so the cycle is protocol-idle while invalid input
        payload bytes remain non-zero.  Unspecified channels receive their zero
        idle payload.  Returns the rising-edge tick and restores idle payloads.
        """

        query_map = {} if query_payloads is None else dict(query_payloads)
        store_map = {} if store_payloads is None else dict(store_payloads)
        for lane in query_map:
            if lane not in (0, 1, 2):
                raise ValueError(f"query lane must be 0, 1 or 2, got {lane!r}")
        for port in store_map:
            if port not in (0, 1):
                raise ValueError(f"store port must be 0 or 1, got {port!r}")
        payloads: dict[str, dict[str, Any]] = {}
        for lane in range(3):
            if lane in query_map:
                query = query_map[lane]
                if not isinstance(query, QueryRequest):
                    raise TypeError("query_payloads values must be QueryRequest")
                mapping = query.to_bundle_mapping()
                mapping["req_valid"] = 0
                mapping["revokeLastCycle"] = 0
                mapping["revokeLastLastCycle"] = 0
                payloads[f"query_{lane}_in"] = mapping
            else:
                payloads[f"query_{lane}_in"] = dict(self.query_drivers[lane].idle)
        for port in range(2):
            if port in store_map:
                store = store_map[port]
                if not isinstance(store, StoreRequest):
                    raise TypeError("store_payloads values must be StoreRequest")
                mapping = store.to_bundle_mapping()
                mapping["valid"] = 0
                payloads[f"storeIn_{port}"] = mapping
            else:
                payloads[f"storeIn_{port}"] = dict(self.store_drivers[port].idle)
        if redirect is not None:
            if not isinstance(redirect, RedirectRequest):
                raise TypeError("redirect must be RedirectRequest")
            mapping = redirect.to_bundle_mapping()
            mapping["valid"] = 0
            payloads["redirect"] = mapping
        else:
            payloads["redirect"] = dict(self.redirect_driver.idle)
        await FallingEdge(self.clock)
        for owner, mapping in payloads.items():
            self.bound.drive(owner, mapping)
        try:
            event = await RisingEdge(self.clock)
        finally:
            for lane in range(3):
                self.bound.drive(
                    f"query_{lane}_in", dict(self.query_drivers[lane].idle)
                )
            for port in range(2):
                self.bound.drive(
                    f"storeIn_{port}", dict(self.store_drivers[port].idle)
                )
            self.bound.drive("redirect", dict(self.redirect_driver.idle))
        self._process_snapshots()
        return int(event.tick)

    # -- response observation --------------------------------------------
    async def receive_rollback(
        self, port: int, timeout_cycles: int = 20
    ) -> CycleSnapshot:
        """Return the next snapshot with rollback valid on `port`, bounded."""

        if port not in (0, 1):
            raise ValueError(f"rollback port must be 0 or 1, got {port!r}")
        if type(timeout_cycles) is not int or timeout_cycles <= 0:
            raise ValueError(
                f"timeout_cycles must be a positive int, got {timeout_cycles!r}"
            )
        elapsed = 0
        while True:
            for snapshot in self._history:
                if (
                    snapshot.tick > self._last_rollback_tick[port]
                    and snapshot.rollback[port].valid
                ):
                    self._last_rollback_tick[port] = snapshot.tick
                    return snapshot
            if elapsed >= timeout_cycles:
                raise TimeoutError(
                    f"no rollback on port {port} within {timeout_cycles} cycles "
                    f"(tick={self.tick})"
                )
            await RisingEdge(self.clock)
            self._process_snapshots()
            elapsed += 1

    async def receive_mdp_train(self, timeout_cycles: int = 20) -> CycleSnapshot:
        """Return the next snapshot with mdpTrain valid, bounded by cycles."""

        if type(timeout_cycles) is not int or timeout_cycles <= 0:
            raise ValueError(
                f"timeout_cycles must be a positive int, got {timeout_cycles!r}"
            )
        elapsed = 0
        while True:
            for snapshot in self._history:
                if (
                    snapshot.tick > self._last_mdp_train_tick
                    and snapshot.mdp_train.valid
                ):
                    self._last_mdp_train_tick = snapshot.tick
                    return snapshot
            if elapsed >= timeout_cycles:
                raise TimeoutError(
                    f"no mdpTrain valid within {timeout_cycles} cycles (tick={self.tick})"
                )
            await RisingEdge(self.clock)
            self._process_snapshots()
            elapsed += 1

    async def expect_no_rollback(
        self, cycles: int, ports: tuple[int, ...] = (0, 1)
    ) -> tuple[CycleSnapshot, ...]:
        """Observe `cycles` rising edges and check rollback invalid on `ports`."""

        start = len(self._history)
        await self.wait_cycles(cycles)
        observed = tuple(self._history[start:])
        for snapshot in observed:
            self.checker.check_no_rollback(snapshot, ports)
        return observed

    async def finish(
        self, timeout_cycles: int = 20, observe_cycles: int = 2
    ) -> CompletionStatus:
        """Observe a bounded tail and verify all valid events were checked.

        Completion never resets the DUT, never synthesizes responses and never
        clears unchecked obligations.  If any observed valid rollback/mdpTrain
        was not explicitly compared, `finish_check()` raises.
        """

        if type(timeout_cycles) is not int or timeout_cycles <= 0:
            raise ValueError(
                f"timeout_cycles must be a positive int, got {timeout_cycles!r}"
            )
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError(
                f"observe_cycles must be a non-negative int, got {observe_cycles!r}"
            )
        if observe_cycles:
            await self.wait_cycles(observe_cycles)
        status = self.checker.finish_check()
        return CompletionStatus(
            tick=self.tick,
            timeout_cycles=timeout_cycles,
            observe_cycles=observe_cycles,
            history=len(self._history),
            cycles=status["cycles"],
            observed_rollbacks=status["observed_rollbacks"],
            checked_rollbacks=status["checked_rollbacks"],
            observed_mdp_train=status["observed_mdp_train"],
            checked_mdp_train=status["checked_mdp_train"],
            scoreboard=status["scoreboard"],
            settled=True,
        )
