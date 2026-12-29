"""Public leaf transaction API and exclusive Toffee runtime ownership."""

import asyncio
from contextlib import contextmanager

from toffee import Agent, Execution, RisingEdge

from suites.cache.l2.testbenches.spec_miss_a_buffer.checker import CycleChecker, StimulusError
from suites.cache.l2.testbenches.spec_miss_a_buffer.coverage import FunctionalCoverage
from suites.cache.l2.testbenches.spec_miss_a_buffer.transactions import Drive, NO_ALLOCATIONS, NO_RESOLVES

from .backend import SpecMissClockBackend
from .bundle import DRIVEN_PINS, bound_ports
from .driver import CycleDriver
from .monitor import CycleMonitor


class SpecMissEnvironment:
    """Single driver, stable monitor, and a single checking/coverage consumer."""

    def __init__(self, dut, *, slice_id=0, selftest=False):
        bundle = bound_ports(dut)
        self._bundle = bundle
        self._coverage = FunctionalCoverage(slice_id, capture=not selftest)
        self._checker = CycleChecker(slice_id, self._coverage)
        self._clock = dut.GetXClock()
        self._backend = SpecMissClockBackend(self._clock)
        self._agent = Agent(
            "spec_miss_a_buffer",
            driver=CycleDriver(bundle),
            monitors={"cycle": CycleMonitor(bundle)},
        )
        # The generic response Agent pairs one request and one response.
        # Here a cycle can accept, notify, cancel and deliver different UIDs.
        # The Agent owns the components and CycleChecker composes its compare
        # calls and UID transitions in the sole cycle consumer.
        self._execution = Execution(self._backend, agents=[self._agent])
        self._selftest = selftest
        self._capture_probe = None
        self._busy = False
        self._active = False
        self._finished = False
        self._fault = None

    async def __aenter__(self):
        try:
            await self._execution.__aenter__()
        except BaseException:
            self._backend.close()
            raise
        self._active = True
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        self._active = False
        try:
            await self._execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._backend.close()

    @property
    def next_edge(self):
        return self._checker.edge + 1

    def status(self, uid):
        return self._checker.status(uid)

    def withdraw(self, uid):
        self._require_available()
        self._checker.withdraw(uid)

    def _require_available(self):
        if self._fault is not None:
            raise RuntimeError("cycle consumer previously stopped on an error") from self._fault
        if not self._active:
            raise RuntimeError("transaction environment is outside its active context")
        if self._finished or self._busy:
            raise RuntimeError("transaction environment is finished or another operation owns the clock")

    @contextmanager
    def _operation(self):
        self._require_available()
        self._busy = True
        try:
            yield
        finally:
            self._busy = False

    async def _advance(self, drive, consume):
        try:
            settled = await self._agent.send(drive)
            # A persistent monitor must deliver the same combination event.
            # No edge may run while waiting for this one stable snapshot.
            async with asyncio.timeout(5):
                transfer = await self._agent.recv("cycle")
            if transfer.event != settled:
                raise AssertionError("monitor and driver did not observe the same settled event")
            capture = transfer.value
            if self._capture_probe is not None:
                probe, self._capture_probe = self._capture_probe, None
                capture = probe(capture)
            await RisingEdge(self._clock)
            return consume(capture)
        except BaseException as error:
            self._fault = error
            raise

    async def cycle(
        self, *, offer=None, ready=False, allocations=NO_ALLOCATIONS, inactive=NO_RESOLVES,
        must_accept=None, sustained=False, remote_accepts=(), attempt=None,
    ):
        """Offer one cycle, returning the snapshot and observed handshake UIDs.

        An Offer labels the driven attempt. Speculative winner metadata implies
        expected ingress fire. To model a blocked candidate, send its payload
        with no-winner metadata and a RoutedCandidate attempt. To model a lost
        arbitration, the no-winner offer carries the distinct ordinary payload.
        S2 allocations describe independent facts in their owner slots.
        """
        with self._operation():
            return await self._cycle(
                offer=offer, ready=ready, allocations=allocations, inactive=inactive,
                must_accept=must_accept, sustained=sustained, remote_accepts=remote_accepts,
                attempt=attempt,
            )

    async def _cycle(
        self, *, offer=None, ready=False, allocations=NO_ALLOCATIONS, inactive=NO_RESOLVES,
        must_accept=None, sustained=False, remote_accepts=(), attempt=None,
    ):
        if type(ready) is not bool or type(sustained) is not bool:
            raise StimulusError("ready and sustained must be booleans")
        if must_accept is not None and type(must_accept) is not bool:
            raise StimulusError("the optional acceptance obligation must be a boolean")
        if offer is None and (sustained or must_accept is True):
            raise StimulusError("a sustained drive or required acceptance needs an offer")
        self._checker.check_offer(offer, attempt)
        expected = self._checker.check_routes(offer, remote_accepts, attempt)
        if expected is not None:
            if must_accept is not None and must_accept != expected:
                raise StimulusError("must_accept contradicts this producer history")
            must_accept = expected
        decision = self._checker.resolve_slots(allocations, inactive)
        self._checker.check_payload_reuse(offer, decision, ready, must_accept)
        drive = Drive(offer, decision, ready)
        remote_accepts = tuple(remote_accepts)
        return await self._advance(
            drive,
            lambda capture: self._checker.consume(
                drive, capture, must_accept=must_accept, sustained=sustained,
                remote_accepts=remote_accepts, attempt=attempt,
            ),
        )

    async def reset(self):
        """Record isolated reset and clear the modeled local case history."""
        with self._operation():
            drive = Drive(None, NO_RESOLVES, False, reset=True)
            observed = await self._advance(
                drive, lambda capture: self._checker.consume_reset(drive, capture),
            )
            await self._cycle()
            return observed

    async def finish(self, *, timeout_cycles=8, observe_cycles=2):
        """Drain authorized UIDs, then observe late or extra valid samples."""
        with self._operation():
            if type(timeout_cycles) is not int or type(observe_cycles) is not int:
                raise ValueError("finish budgets must be integer cycle counts")
            if timeout_cycles < 0 or observe_cycles < 1:
                raise ValueError("finish requires a nonnegative drain and positive observation budget")
            if self._checker.resolutions_due or "offered" in self._checker.obligations.values():
                self._checker.check_complete()
            for _ in range(timeout_cycles):
                if not self._checker.obligations:
                    break
                await self._cycle(ready=True)
            self._checker.check_complete()
            for _ in range(observe_cycles):
                await self._cycle(ready=True)
            self._checker.check_complete()
            self._finished = True

    def verify_finish(self):
        """Enforce explicit completion after a successful ordinary test body."""
        if not self._finished:
            self._checker.check_complete()
            raise AssertionError("successful transaction case must call env.finish()")

    def inject_capture_for_selftest(self, transform):
        """Control one observed snapshot for an isolated checker selftest."""
        self._require_available()
        if not self._selftest or self._capture_probe is not None or not callable(transform):
            raise RuntimeError("a capture probe requires an isolated selftest and an empty probe slot")
        self._capture_probe = transform

    def check_competing_driver_for_selftest(self):
        """Exercise the actual binding's claim conflict while the agent owns it."""
        self._require_available()
        if not self._selftest:
            raise RuntimeError("competing writer probe requires an isolated selftest")
        with self._bundle.claim(object(), DRIVEN_PINS):
            raise AssertionError("the second writer incorrectly obtained the live claim")

    def selftest_coverage(self):
        if not self._selftest:
            raise RuntimeError("local reports are reserved for isolated selftests")
        return {name: group.report() for name, group in self._coverage.groups.items()}
