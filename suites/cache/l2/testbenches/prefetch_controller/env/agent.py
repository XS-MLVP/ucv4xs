"""Replay semantic transactions through the native DUT and settle each plan."""

import asyncio
from contextlib import AsyncExitStack
from dataclasses import dataclass
from time import monotonic

from toffee import Agent, CombStable, Execution

from suites.cache.l2.testbenches.prefetch_controller.checker import Completion, PrefetchChecker
from suites.cache.l2.testbenches.prefetch_controller.coverage import PrefetchCoverage
from suites.cache.l2.testbenches.prefetch_controller.model import plan_obligations
from suites.cache.l2.testbenches.prefetch_controller.transactions import IDLE, PrefetchPlan, ResetTransition, Snapshot

from .backend import PrefetchClockBackend
from .bundle import FIELDS, PrefetchBundle
from .driver import PrefetchDriver
from .monitor import PrefetchMonitor


@dataclass(frozen=True)
class ReplayResult:
    snapshots: tuple[Snapshot, ...]
    completion: Completion


class PrefetchAgent:
    def __init__(self, io, driver, monitor, coverage):
        self._io = io
        self._driver = driver
        self._monitor = monitor
        self._coverage = coverage
        self._lock = asyncio.Lock()

    async def finish(self, plan: PrefetchPlan, *, scenario=None, max_events=4096, timeout_seconds=10):
        """Run one snapshot of the queued events and close its observation window."""
        if not isinstance(plan, PrefetchPlan):
            raise TypeError("finish requires a PrefetchPlan")
        return await self.replay(
            plan.events, scenario=scenario, max_events=max_events, timeout_seconds=timeout_seconds
        )

    async def replay(self, events, *, scenario=None, max_events=4096, timeout_seconds=10):
        """Run a complete reset-prefixed sequence through the same observation window."""

        if max_events <= 0 or timeout_seconds <= 0:
            raise ValueError("replay budgets must be positive")
        if len(events) > max_events:
            raise ValueError(f"replay requires {len(events)} events, budget is {max_events}")
        obligations = plan_obligations(tuple(events))
        window = self._coverage.window(scenario) if scenario is not None else None
        checker = PrefetchChecker(obligations)
        keys = {}

        def observe_arrival(observed):
            keys[observed.uid] = _cover_observation(window, observed)

        deadline = monotonic() + timeout_seconds
        try:
            async with asyncio.timeout(timeout_seconds), self._lock:
                await self._monitor.low_phase()
                self._driver.stage_feedback(IDLE)
                for plan in obligations:
                    if monotonic() >= deadline:
                        raise TimeoutError(f"replay exceeded its time budget before uid={plan.uid}")
                    observed = await self._observe(plan)
                    if not isinstance(observed, Snapshot):
                        raise AssertionError(f"uid={plan.uid}: missing or invalid monitor snapshot")
                    checker.observe(observed, observe_arrival=observe_arrival if window is not None else None)
                if monotonic() >= deadline:
                    raise TimeoutError("replay exceeded its time budget before completion")
                completion = checker.finish()
        except Exception as first_error:
            if window is not None:
                try:
                    window.finish_observation()
                except Exception as coverage_error:
                    first_error.add_note(f"coverage finalization also failed: {coverage_error!r}")
            raise

        if window is not None:
            window.finish_observation()
            event_keys = tuple(keys[plan.uid] for plan in obligations)
            window.complete(
                expected_inputs=event_keys,
                checked_inputs=tuple(keys[uid] for uid in checker.checked_uids),
                expected_outputs=event_keys,
                compared_pins={
                    keys[uid]: tuple(FIELDS[name].pin for name in fields)
                    for uid, fields in checker.compared_fields.items()
                },
            )
        return ReplayResult(checker.snapshots, completion)

    async def _observe(self, plan):
        await self._monitor.low_phase()
        if isinstance(plan.event, ResetTransition):
            before = self._monitor.input_at(await CombStable())
            self._driver.set_reset(plan.event.asserted)
            return await self._monitor.reset_snapshot(plan.uid, before)
        before = self._monitor.input_at(await self._io.send(plan.event))
        return await self._monitor.rising_snapshot(plan.uid, before)


def _cover_observation(window, snapshot):
    before, stable, rise = snapshot.before, snapshot.stable, snapshot.rise
    if rise is None:
        key = window.observe_reset(tick=stable.when.order, clock=stable.clock,
                                   reset_before=before.reset, reset_after=stable.reset)
    else:
        key = window.observe_edge(
            before_tick=before.when.order, rise_tick=rise.order,
            clock_before=before.clock, clock_after=stable.clock, reset=before.reset,
            training=before.feedback.training, valid=before.feedback.valid,
            latency=before.feedback.latency,
        )
    pins = {FIELDS[name].pin: value for name, value in snapshot.degrees.named().items()}
    window.observe_degree(key, stable_tick=stable.when.order, pins=pins)
    return key


class PrefetchEnvironment:
    """Own one DUT's Execution and clock backend for an explicit async lifecycle."""

    def __init__(self, dut, *, capture=True):
        self._dut = dut
        self._capture = capture
        self._stack = AsyncExitStack()

    async def __aenter__(self):
        try:
            bundle = PrefetchBundle(self._dut)
            driver = PrefetchDriver(bundle)
            clock = self._dut.GetXClock()
            backend = PrefetchClockBackend(clock)
            self._stack.callback(backend.close)
            bundle.attach_clock(backend)
            monitor = PrefetchMonitor(bundle, clock)
            io = Agent("prefetch input agent", driver=driver)
            await self._stack.enter_async_context(Execution(backend, agents=(io,)))
            await monitor.low_phase(initialize=True)
            driver.set_reset(False)
            return PrefetchAgent(
                io, driver, monitor, PrefetchCoverage(capture=self._capture)
            )
        except BaseException:
            await self._stack.aclose()
            raise

    async def __aexit__(self, exc_type, exc, traceback):
        return await self._stack.__aexit__(exc_type, exc, traceback)


def open_prefetch_env(dut, *, capture=True):
    """Return the explicit async context manager registered by the root fixture."""

    return PrefetchEnvironment(dut, capture=capture)
