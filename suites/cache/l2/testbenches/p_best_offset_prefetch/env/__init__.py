"""Root fixture environment for the native PBestOffsetPrefetch."""

from contextlib import asynccontextmanager

from toffee import Agent, Execution

from suites.cache.l2.testbenches.p_best_offset_prefetch.checker import PrefetchChecker
from suites.cache.l2.testbenches.p_best_offset_prefetch.coverage import FunctionalCoverage
from suites.cache.l2.testbenches.p_best_offset_prefetch.transactions import (
    BoreReturn, Control, CycleDrive, DftAccess, TrainIdentity, TrainOffer,
    TrainProgress, unsigned,
)

from .backend import PickerClockBackend
from .bundle import PrefetchBundle
from .driver import PrefetchDriver
from .monitor import PrefetchMonitor


class PrefetchEnv:
    def __init__(self, dut, *, capture=True):
        ports = PrefetchBundle(dut)
        clock = dut.GetXClock()
        self._coverage = FunctionalCoverage(capture=capture)
        self._checker = PrefetchChecker(self._coverage)
        self._monitor = PrefetchMonitor(ports, clock, dut)
        self._driver = PrefetchDriver(ports)
        self._agent = Agent("prefetch", driver=self._driver, monitors={"pins": self._monitor})
        self._backend = PickerClockBackend(clock)
        self._execution = Execution(self._backend, agents=[self._agent])
        self._control = Control()
        self._ready = False
        self._trained = False
        self._in_dft = False
        self._released_edges = 0
        self._active = False
        self.finished = False
        self.reset_edge = None

    @property
    def coverage(self):
        """Record checked, correlated scenario windows in the monitor's groups."""
        return self._coverage

    def observe(self, **rtl_paths):
        self._require_active()
        self._monitor.bind_readonly(rtl_paths)

    @asynccontextmanager
    async def running(self):
        """Release agents and Execution, then backend, before the fixture releases DUT."""
        try:
            async with self._execution:
                self._active = True
                yield self
        finally:
            self._active = False
            self._backend.close()

    def offer(self, train: TrainOffer) -> TrainIdentity:
        """Queue a TRAIN and return its identity before any pin activity."""
        self._require_active()
        if not isinstance(train, TrainOffer):
            raise TypeError("expected TrainOffer")
        if self._in_dft:
            raise ValueError("return to a clean reset epoch before mixing BORE with TRAIN")
        identity = self._checker.start(self._monitor.epoch, train)
        self.finished = False
        return identity

    def train_progress(self, identity: TrainIdentity) -> TrainProgress:
        """Return checked TRAIN and REQ milestones without advancing time."""
        self._require_active()
        return self._checker.train_progress(identity)

    async def step(self, *, control=None, req_ready=None, dft=None):
        """Drive one edge, then compare every sampled channel before advancing."""
        self._require_active()
        if control is not None and not isinstance(control, Control):
            raise TypeError("expected Control")
        if req_ready is not None:
            unsigned("REQ ready", req_ready, 1)
        if dft is not None:
            if not isinstance(dft, DftAccess):
                raise TypeError("expected DftAccess")
            if self._trained or self._checker.offer is not None:
                raise ValueError("OPEN-DFT: BORE requires a separate epoch without TRAIN")
            if dft.bank == 0 and not dft.hold_only and self._released_edges < 256:
                raise ValueError("OPEN-DFT: isolated RRT word history requires the startup sweep to elapse")
            self._checker.validate_dft(dft)
        if control is not None:
            self._control = control
        if req_ready is not None:
            self._ready = bool(req_ready)
        offer = self._checker.offer
        self._trained |= offer is not None
        self._in_dft |= dft is not None and not dft.hold_only
        self.finished = False
        drive = CycleDrive(self._control, offer.payload if offer is not None else None,
                           self._ready, False, dft)
        await self._monitor.low()
        await self._agent.send(drive)
        cycle = await self._monitor.edge()
        self._checker.check(cycle, drive, sample_train=not self._in_dft)
        self._released_edges += 1
        return cycle

    async def accept(self, offer, *, within):
        """Drive exactly this offer until a real acceptance or a bounded error."""
        self._budget("TRAIN acceptance", within, minimum=1)
        self.offer(offer)
        for _ in range(within):
            cycle = await self.step()
            if cycle.before.edge.train_fire:
                return cycle
        raise AssertionError(f"TRAIN {offer.uid} not accepted within {within} cycles")

    async def accept_after_isolated_dft(self, offer, *, within):
        """Return to TRAIN after a settled, deselected edge in this leaf test."""
        if not self._in_dft:
            raise ValueError("no isolated DFT mode to leave")
        self._checker.assert_settled()
        await self.step()
        self._checker.leave_isolated_dft()
        self._in_dft = False
        return await self.accept(offer, within=within)

    async def read_dft(self, access: DftAccess, *, expected_after_reset=None) -> BoreReturn:
        """Issue an isolated selected read and check E+1 data and the E+2 tail."""
        self._require_active()
        if not isinstance(access, DftAccess):
            raise TypeError("expected DftAccess")
        if not access.selected or not access.read:
            raise ValueError("read_dft requires a selected read")
        if self._checker.waiting:
            raise ValueError("read_dft requires no outstanding transaction")

        if expected_after_reset is not None:
            if self._trained or self._released_edges < 256:
                raise ValueError("post-reset BORE comparison requires a quiet elapsed sweep")
            self._checker.expect_post_reset_word(access, expected_after_reset)
        trigger = await self.step(dft=access)
        returned = await self.step()
        tail = await self.step()
        bank = access.bank
        return BoreReturn(
            trigger.before.banks[bank], trigger.before.read_data[bank],
            trigger.after.read_data[bank], returned.after.read_data[bank],
            tail.after.read_data[bank],
        )

    async def reset(self, *, cancel=()):
        """Apply reset at clock low. Outstanding visible obligations need explicit UIDs."""
        self._require_active()
        self._checker.reset(cancel=cancel)
        await self._monitor.low()
        before = await self._monitor.settled()
        self._monitor.epoch += 1
        # Keep the REQ gate open through assertion when it was open before
        # reset. Otherwise masking valid could hide a stale pending request.
        drive = CycleDrive(self._control, None, self._ready, True, None)
        self._trained = self._in_dft = False
        self._released_edges = 0
        self.finished = False
        await self._agent.send(drive)
        cycle = await self._monitor.edge()
        self._checker.check(cycle, drive, sample_train=False)
        assert before.tick == cycle.before.tick, "asynchronous reset advanced the clock"
        assert not cycle.before.edge.req_valid, "REQ remained valid after asynchronous reset"
        self.reset_edge = cycle
        self._coverage.sample_reset_assertion(
            cycle.before.edge.epoch, cycle.before.edge.cycle,
            req_valid_before=before.edge.req_valid, req_valid_after=cycle.before.edge.req_valid,
        )
        await self._monitor.low()
        self._control = Control()
        self._ready = False
        await self._agent.send(CycleDrive(self._control, None, self._ready, False, None))
        return await self._monitor.settled()

    async def finish(self, *, timeout_cycles, observe_cycles=2):
        """Drain only autonomous work within the budget and check a quiet tail."""
        self._require_active()
        self._budget("finish timeout", timeout_cycles)
        self._budget("observation tail", observe_cycles)
        if self._checker.offer is not None:
            self._checker.finish()
        for _ in range(timeout_cycles):
            if not self._checker.waiting:
                break
            await self.step()
        self._checker.assert_settled()
        for _ in range(observe_cycles):
            await self.step()
        self._checker.finish()
        self.finished = True

    def read_coverage(self, family):
        """Report the group owned by this monitor, including isolated selftests."""
        return self._coverage.groups[family].report()

    def _require_active(self):
        if not self._active:
            raise RuntimeError("PrefetchEnv requires its active root fixture")

    @staticmethod
    def _budget(name, value, *, minimum=0):
        if type(value) is not int or value < minimum:
            raise ValueError(f"{name} must be an integer >= {minimum}")
