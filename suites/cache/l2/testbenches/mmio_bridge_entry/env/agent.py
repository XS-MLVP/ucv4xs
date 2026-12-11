"""Assemble the typed, one-edge transaction API over the registered native DUT."""

from contextlib import asynccontextmanager

from toffee import Execution, FallingEdge

from suites.cache.l2.testbenches.mmio_bridge_entry.checker import EdgeChecker
from suites.cache.l2.testbenches.mmio_bridge_entry.coverage import CoverageMonitor
from suites.cache.l2.testbenches.mmio_bridge_entry.model import RESET_EDGE
from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import Completion, EdgeExpectation, Outputs, Stimulus, TransactionProgress

from .backend import NativeClockBackend
from .bundle import bind_bundle
from .driver import InputDriver, encode
from .monitor import EdgeMonitor


class BridgeEnv:
    def __init__(self, dut, *, capture=True):
        self.dut = dut
        ports = bind_bundle(dut)
        self._driver = InputDriver(ports)
        self._monitor = EdgeMonitor(ports)
        self._checker = EdgeChecker()
        self._coverage = CoverageMonitor(capture=capture)
        self._running = False
        self._edge = 0
        self._last_rising_tick = int(dut.GetXClock().GetHalfTick())
        self._previous = None
        self._last_expectation = None
        self._stepping = False

    @asynccontextmanager
    async def start(self):
        """Run one Execution for the fixture lifetime, with reverse-order cleanup."""
        backend = NativeClockBackend(self.dut.GetXClock())
        try:
            async with Execution(
                backend, drivers=[self._driver],
            ):
                self._running = True
                try:
                    await self.reset()
                    yield self
                finally:
                    self._running = False
        finally:
            backend.close()

    async def reset(self):
        """Assert two edges of reset, then check the release edge."""
        for active in (True, True, False):
            await self.cycle(Stimulus(reset=active), RESET_EDGE)

    def progress(self, uid: int, *, epoch: int | None = None) -> TransactionProgress:
        """Return the checked history of an offer, defaulting to the current reset epoch."""
        return self._checker.progress(uid, epoch=epoch)

    async def cycle(
        self, stimulus: Stimulus, expected: EdgeExpectation, *,
        completion: Completion | None = None, diagnostic: bool = False,
    ) -> Outputs:
        """Compare one edge, then return its N^+ observation.

        Use diagnostic=True for explicit leaf-port probes outside the candidate
        producer history. Every edge still uses the same Scoreboard and ledger.
        """
        if not self._running or self._stepping:
            raise RuntimeError("cycle requires the running environment and one transaction caller")
        if not isinstance(expected, EdgeExpectation) or type(diagnostic) is not bool:
            raise TypeError("cycle requires an EdgeExpectation and a bool diagnostic flag")
        driven = encode(stimulus)
        self._checker.validate_stimulus(self._edge + 1, stimulus, completion, diagnostic)
        self._stepping = True
        try:
            fall = await FallingEdge(self._monitor.clock)
            drive = await self._driver.send(driven)
            before = self._monitor.before_rise()
            rise, after = await self._monitor.after_rise()
            if (fall.tick != self._last_rising_tick + 1 or drive.tick != fall.tick
                    or rise.tick != fall.tick + 1
                    or before.pins["clock"] != 0 or after.pins["clock"] != 1):
                raise AssertionError(
                    f"unexpected sample phases at fall={fall.tick}, drive={drive.tick}, "
                    f"rise={rise.tick}, previous rise={self._last_rising_tick}"
                )
            self._last_rising_tick = rise.tick
            self._edge += 1
            checked = self._checker.observe(
                self._edge, stimulus, driven, before, after, expected, completion,
                diagnostic=diagnostic,
            )
            if self._previous is not None:
                self._coverage.sample_live_id(self._previous.pins, before.pins, checked=checked)
                self._coverage.sample_reset(self._previous.pins, before.pins, checked=checked)
            self._coverage.sample_cycle(self._edge, before.pins, after.pins, checked=checked)
            self._previous = after
            self._last_expectation = expected
            return after.outputs()
        finally:
            self._stepping = False

    async def finish(self, *, observe_cycles: int = 2):
        """Require all scheduled obligations to be settled, then check a quiet tail."""
        if not self._running or self._stepping:
            raise RuntimeError("finish requires the running environment and one transaction caller")
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError("observe_cycles must be a nonnegative integer")
        self._checker.assert_drained()
        idle = Outputs(request_ready=True, is_read=self._last_expectation.after.is_read)
        for _ in range(observe_cycles):
            await self.cycle(Stimulus(), EdgeExpectation(idle, idle))
        self._checker.assert_drained()
