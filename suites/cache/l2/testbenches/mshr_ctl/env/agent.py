"""MSHRCtl transaction API and the single native execution owner."""

from contextlib import asynccontextmanager

from toffee import (
    Agent, Execution, FallingEdge, RisingEdge, SamplingMonitor,
)

from suites.cache.l2.testbenches.mshr_ctl.checker import QuietChecker
from suites.cache.l2.testbenches.mshr_ctl.coverage import MSHRCtlCoverage
from suites.cache.l2.testbenches.mshr_ctl.transactions import ALL_READY, ObservedCycle, QuietCycle

from .backend import MSHRXCommBackend
from .driver import QuietDriver
from .monitor import MSHRCtlMonitor, decode


class MSHRCtlAgent:
    """Drive quiet vectors and pair actual samples at each rising edge.

    The native fixture establishes the initial Q history. A vector launch
    establishes one observation duty, with no input transaction to accept.
    """

    def __init__(self, dut, bundle, *, capture=True):
        self._coverage = MSHRCtlCoverage(capture=capture)
        self._checker = QuietChecker()
        self._driver = QuietDriver(bundle)
        self._clock = dut.clock
        self._monitor = MSHRCtlMonitor(bundle)
        self._post_monitor = SamplingMonitor(
            RisingEdge(self._clock), capture=lambda event: self._monitor.capture(),
        )
        agent = Agent("mshr_ctl", driver=self._driver, monitors={"post": self._post_monitor})
        self._backend = MSHRXCommBackend(dut.GetXClock())
        try:
            self._execution = Execution(self._backend, agents=[agent])
        except BaseException as error:
            self._close_backend(error)
            raise
        self._offered_edges = 0
        self._quiet_edges = 0
        self._active = False
        self._clean_history = True
        self._finished = False
        self._busy = False

    async def __aenter__(self):
        try:
            await self._execution.__aenter__()
        except BaseException as error:
            self._close_backend(error)
            raise
        self._active = True
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        self._active = False
        try:
            await self._execution.__aexit__(exc_type, exc, traceback)
        except BaseException as error:
            self._close_backend(error)
            raise
        else:
            self._close_backend(exc)

    def _close_backend(self, original_error):
        try:
            self._backend.close()
        except Exception as cleanup_error:
            if original_error is None:
                raise
            original_error.add_note(f"XComm backend cleanup also failed: {cleanup_error!r}")

    @staticmethod
    def _check_inputs(actual, vector, *, clock):
        if actual["clock"] != clock:
            raise AssertionError(f"CK-SAMPLE expected clock={clock}, got {actual['clock']}")
        for field, expected in vector.items():
            if actual[field] != expected:
                raise AssertionError(f"CK-STIMULUS {field}: expected {expected}, got {actual[field]}")

    @asynccontextmanager
    async def _transaction(self):
        if not self._active or self._finished or self._busy or not self._clean_history:
            raise RuntimeError("MSHRCtl agent requires active, exclusive, verified Q history")
        self._busy = True
        try:
            yield
        except BaseException:
            self._clean_history = False
            raise
        finally:
            self._busy = False

    @staticmethod
    def _require_quiet(request):
        if type(request) is not QuietCycle:
            raise TypeError("Only QuietCycle is supported without a non-empty history contract")

    async def _sample(self, request, *, reset=False, reset_window=False):
        vector = self._driver.encode(request, reset=reset)
        drive = await self._driver.send(vector)
        pre = self._monitor.capture()
        self._check_inputs(pre, vector, clock=0)
        if reset_window:
            self._coverage.sample_reset_window(pre, quiet_history=True)
            self._checker.check_window(
                decode(pre, cycle=self._offered_edges, perf_defined=False),
                reset_only=True,
            )

        # Record the verified launch before observing or checking the edge.
        self._offered_edges += 1
        # The monitor captures at the first rising event. The consumer gets
        # the immutable samples after both the complete sets of reads.
        rising = await self._post_monitor.recv()
        if rising.event.tick != drive.tick + 1:
            raise AssertionError(f"CK-SAMPLE skipped rising edge after native tick {drive.tick}")
        post = rising.value
        self._check_inputs(post, vector, clock=1)
        pre_perf = not reset and self._quiet_edges >= 2
        self._quiet_edges = 0 if reset else self._quiet_edges + 1
        pair = ObservedCycle(
            pre=decode(pre, cycle=self._offered_edges, perf_defined=pre_perf),
            post=decode(post, cycle=self._offered_edges, perf_defined=self._quiet_edges >= 2),
        )
        self._coverage.sample_cycle(pre, post, quiet_history=True)
        self._checker.advance(pair, reset=reset)
        falling = await FallingEdge(self._clock)
        if falling.tick != rising.event.tick + 1:
            raise AssertionError(f"CK-SAMPLE skipped falling edge after native tick {rising.event.tick}")
        return pair

    async def cycle(self, request=QuietCycle()):
        """Return the next checked edge after driving one complete Q vector."""
        self._require_quiet(request)
        async with self._transaction():
            return await self._sample(request)

    async def reset(self):
        """Observe reset assertion and two rising edges, then release on low."""
        ready = QuietCycle(ready=ALL_READY)
        async with self._transaction():
            first = await self._sample(ready, reset=True, reset_window=True)
            second = await self._sample(ready, reset=True)
            # Clear reset on the low phase; the caller chooses the next edge.
            release = self._driver.encode(ready, reset=False)
            await self._driver.send(release)
            self._check_inputs(self._monitor.capture(), release, clock=0)
            return first, second

    async def finish(self, *, observe_cycles=0, quiet=QuietCycle()):
        """Check exactly the requested extra Q edges and close the observation ledger."""
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError("observe_cycles must be a nonnegative integer")
        self._require_quiet(quiet)
        async with self._transaction():
            for _ in range(observe_cycles):
                await self._sample(quiet)
            self._checker.finish(self._offered_edges)
            self._finished = True
