"""Public transaction entry point for the native CDP environment."""

import asyncio
from contextlib import asynccontextmanager

from ..checker import CDPChecker, CompletionError, TransactionError
from ..transactions import CycleInputs
from .bundle import CDPBundle
from .coverage import NativeCoverage
from .driver import CDPDriver
from .internal import InternalMonitor
from .monitor import CDPMonitor, EdgeCaptureError


class CDPAgent:
    """Advance the existing Execution one atomic peer frame at a time."""

    def __init__(self, dut, *, scenarios=(), capture=True):
        bundle = CDPBundle(dut)
        self._driver = CDPDriver(bundle)
        self._internal = InternalMonitor(dut)
        self._monitor = CDPMonitor(bundle, dut.GetXClock(), self._internal)
        self._checker = CDPChecker(scenarios)
        self._coverage = NativeCoverage(scenarios, capture=capture)
        self._input_keys = tuple(bundle.input_widths)
        self._active = False
        self._stepping = False
        self._finished = False
        self._first_error = None
        self._edge = 0
        self._last_tick = None
        self._last_frame = CycleInputs()

    @asynccontextmanager
    async def activate(self, execution):
        async with self._driver:
            self._monitor.start(execution)
            self._active = True
            try:
                yield self
            finally:
                self._active = False
                await self._monitor.aclose()

    def _check_active(self):
        if self._first_error is not None:
            raise self._first_error
        if not self._active or self._finished:
            raise RuntimeError("CDP transaction environment is inactive or already finished")
        if self._stepping:
            raise RuntimeError("concurrent CDP transactions must be combined in one CycleInputs frame")

    def observe_internal(self, *groups):
        """Enable reviewed read-only observations before the first driven frame."""
        self._check_active()
        if self._edge:
            raise RuntimeError("select CDP observation groups before driving frames")
        return self._internal.select(groups)

    def expect_tlb(self, uid, expected):
        """Declare the ordered TLB request from an independent stimulus plan."""
        self._check_active()
        return self._checker.expect("tlb", uid, expected)

    def expect_tlb_one_of(self, uid, requests):
        """Declare a retry by the legal original lines of its accepted page."""
        self._check_active()
        return self._checker.expect_tlb_one_of(uid, requests)

    def expect_l2(self, uid, expected):
        """Declare an ordered L2 handoff with fields from the planned history."""
        self._check_active()
        return self._checker.expect("l2", uid, expected)

    def allow_l2_reordering(self):
        """Match distinct planned L2 lines by address when order is unspecified."""
        self._check_active()
        self._checker.allow_l2_reordering()

    async def cycle(self, frame=CycleInputs()):
        """Admit one frame and return its first immutable rising-edge observation.

        A rejected frame leaves the edge and ledger unchanged. A failure after
        admission is kept as the first execution error for this agent.
        """
        self._check_active()
        if not isinstance(frame, CycleInputs):
            raise TypeError("cycle requires CycleInputs")
        self._checker.validate_frame(frame)
        self._stepping = True
        edge = self._edge + 1
        try:
            await self._driver.send(frame)
            written = self._driver.written
            self._monitor.prepare(edge)
            try:
                async with asyncio.timeout(5):
                    captured = await self._monitor.receive(edge)
            except TimeoutError as error:
                raise EdgeCaptureError(f"edge {edge}: sampling stream did not deliver") from error
            snapshot = captured.snapshot
            if self._last_tick is not None and snapshot.native_tick != self._last_tick + 2:
                raise EdgeCaptureError(
                    f"edge {edge}: missed or repeated native rising edge "
                    f"(ticks {self._last_tick}, {snapshot.native_tick})"
                )
            self._last_tick = snapshot.native_tick
            self._edge = edge
            self._last_frame = frame
            events = self._checker.observe(snapshot, frame, written, captured.input_levels)
            self._coverage.observe(snapshot, events, dict(zip(self._input_keys, captured.input_levels, strict=True)))
            return snapshot
        except Exception as error:
            self._first_error = error
            raise
        finally:
            self._stepping = False

    async def advance(self, cycles):
        """Observe a bounded span while maintaining the current persistent levels."""
        if type(cycles) is not int or cycles < 0:
            raise ValueError("cycle budget must be a nonnegative integer")
        self._check_active()
        result = None
        for _ in range(cycles):
            result = await self.cycle(self._last_frame.idle())
        return result

    async def reset(self, *, cycles=2):
        """Explicitly assert reset and start a new local observation epoch."""
        if type(cycles) is not int or cycles < 1:
            raise ValueError("reset requires at least one rising edge")
        for _ in range(cycles):
            await self.cycle(CycleInputs(reset=True))
        return await self.cycle(CycleInputs())

    async def finish(self, *, timeout_cycles, observe_cycles=0, require_quiet=False):
        """Check all obligations and a bounded tail without inventing peer actions."""
        if any(type(value) is not int or value < 0 for value in (timeout_cycles, observe_cycles)):
            raise ValueError("finish cycle budgets must be nonnegative integers")
        self._check_active()
        try:
            for _ in range(timeout_cycles):
                if not self._checker.outstanding():
                    break
                await self.cycle(self._last_frame.idle())
            self._checker.require_complete()
            for _ in range(observe_cycles):
                sample = await self.cycle(self._last_frame.idle())
                if require_quiet and (sample.before.tlb_request or sample.before.l2_request):
                    raise TransactionError(f"edge {sample.edge}: unexpected offer during the quiet tail")
            self._checker.require_complete()
        except Exception as error:
            self._first_error = error
            raise
        self._finished = True
        return self.history()

    def history(self):
        """Return detached ledger entries without advancing the native clock."""
        return self._checker.history()

    def coverage_report(self, group):
        """Read the named group's current counts without sampling another edge."""
        return self._coverage.coverage.groups[group].report()

    def publish_checked_coverage(self):
        if self._finished and self._first_error is None:
            self._coverage.coverage.publish_checked()

    def verify_test_finished(self, *, expected_fault=False):
        """Detect an omitted finish without generating edges during cleanup."""
        if self._first_error is not None and not expected_fault:
            raise self._first_error
        if self._first_error is None and not self._finished:
            self._checker.require_complete()
            if self._edge:
                raise CompletionError("CDP transaction test returned without an explicit finish")
