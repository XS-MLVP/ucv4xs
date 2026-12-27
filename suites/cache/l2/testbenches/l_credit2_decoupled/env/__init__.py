"""Assemble the transaction driver, simultaneous monitor and leaf checker."""

from asyncio import timeout
from contextlib import ExitStack, asynccontextmanager

from toffee import Agent, CombStable, Execution, XCommClockBackend

from suites.cache.l2.testbenches.l_credit2_decoupled.checker import CreditChecker, CycleResult
from suites.cache.l2.testbenches.l_credit2_decoupled.coverage import CoverageSampler
from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import Flit, validate_uint

from .bundle import LCreditBundle
from .driver import CreditDriver
from .monitor import CreditMonitor


class CreditEnvironment:
    """Drive complete input images and consume each observation exactly once."""

    def __init__(self, dut, agent, monitor, execution, *, capture):
        self.native_seed = dut._toffee_native_seed
        self._agent = agent
        self._monitor = monitor
        self._execution = execution
        self._checker = CreditChecker()
        self._coverage = CoverageSampler(capture=capture)
        self._latest = None
        self._reset = False
        self._link_state = 0
        self._ready = False
        self._finished = False

    @property
    def ledger(self):
        return self._checker.ledger

    @property
    def pending(self):
        return self._checker.pending

    @property
    def latest(self):
        return self._latest

    @property
    def missing_observations(self):
        return self._monitor.missing

    @property
    def cycle_count(self):
        return self._checker.cycle

    def _require_active(self):
        if self._finished:
            raise RuntimeError("transaction environment is finished")

    async def _settle(self, *, reset, link_state, ready, offer=None, record=True):
        previous = self._latest
        await self._agent.driver.send(
            reset=reset,
            link_state=link_state,
            ready=ready,
            offer=offer,
        )
        await CombStable()
        settled = self._monitor.capture()
        if previous is not None and (settled.tick, settled.clock) != (previous.tick, previous.clock):
            raise RuntimeError(
                f"combination-only update advanced the native clock: "
                f"{previous.tick}/{previous.clock} -> {settled.tick}/{settled.clock}"
            )
        self._checker.check_input(
            settled,
            reset=reset,
            link_state=link_state,
            ready=ready,
            offer=offer,
        )
        reset_changed = reset != self._reset
        self._checker.asynchronous(settled, assertion=reset and reset_changed)
        if record and previous is not None:
            if reset_changed:
                sample = (
                    self._coverage.sample_reset_assertion
                    if reset
                    else self._coverage.sample_reset_release
                )
                sample(previous, settled)
            elif link_state != self._link_state:
                self._coverage.sample_link_change(previous, settled)
        self._latest = settled
        self._reset, self._link_state, self._ready = reset, link_state, ready
        return settled

    async def _rising(self, before, offer, *, record):
        async with timeout(5):
            after = await self._monitor.observe_rising(self._execution)
        if after.clock != 1 or not 0 < after.tick - before.tick <= 2:
            raise RuntimeError(f"expected next rising snapshot, got ticks {before.tick}->{after.tick}")
        self._checker.check_input(
            after,
            reset=self._reset,
            link_state=self._link_state,
            ready=self._ready,
            offer=offer,
        )
        self._latest = after
        result = self._checker.edge(
            before,
            after,
            offer,
            reset=self._reset,
            ready=self._ready,
            link_state=self._link_state,
        )
        if record:
            self._coverage.sample_edge(before, after)
        return result

    async def initialize(self):
        before = await self._settle(reset=True, link_state=0, ready=False, record=False)
        await self._rising(before, None, record=False)
        await self._settle(reset=False, link_state=0, ready=False, record=False)

    async def set_controls(self, *, link_state=None, ready=None):
        """Set persistent controls and settle without crossing a clock edge."""
        self._require_active()
        link_state, ready = self._controls(link_state, ready)
        return await self._settle(reset=self._reset, link_state=link_state, ready=ready)

    async def set_reset(self, asserted: bool):
        """Assert or release reset with the source quiet and without an edge."""
        self._require_active()
        if type(asserted) is not bool:
            raise ValueError("reset must be bool")
        return await self._settle(
            reset=asserted,
            link_state=self._link_state,
            ready=self._ready,
        )

    def _controls(self, link_state, ready):
        if link_state is None:
            link_state = self._link_state
        validate_uint(link_state, 2, "link state")
        if ready is None:
            ready = self._ready
        if type(ready) is not bool:
            raise ValueError("ready must be bool")
        return link_state, ready

    async def cycle(
        self,
        flit: Flit | None = None,
        *,
        link_state: int | None = None,
        ready: bool | None = None,
        no_credit_probe: bool = False,
    ) -> CycleResult:
        """Drive one optional offer for the next edge and return checked events."""
        self._require_active()
        link_state, ready = self._controls(link_state, ready)
        if type(no_credit_probe) is not bool:
            raise ValueError("no_credit_probe must be bool")
        if flit is None:
            if no_credit_probe:
                raise ValueError("a zero-credit probe requires a flit")
            offer = None
        else:
            if self._reset or not isinstance(flit, Flit):
                raise ValueError("an offer requires released reset and a frozen Flit")
            offer = self._checker.offer(flit, probe=no_credit_probe)
        before = await self._settle(
            reset=self._reset,
            link_state=link_state,
            ready=ready,
            offer=offer,
        )
        return await self._rising(before, offer, record=True)

    async def drain(self, *, timeout_cycles: int):
        """Allow caller controls to retire outstanding flits without changing them."""
        self._require_active()
        if type(timeout_cycles) is not int or timeout_cycles < 0:
            raise ValueError("timeout_cycles must be a nonnegative integer")
        for _ in range(timeout_cycles):
            if not self.pending and not self._checker.model.state.queue:
                break
            await self.cycle()
        self._checker.require_drained()

    async def finish(self, *, timeout_cycles: int = 4, observe_cycles: int = 2):
        """Require termination, observe a quiet tail, and never repair obligations."""
        if type(observe_cycles) is not int or observe_cycles < 2:
            raise ValueError("finish requires at least two tail cycles")
        await self.drain(timeout_cycles=timeout_cycles)
        self._checker.require_finished()
        for _ in range(observe_cycles):
            await self.cycle()
        self._checker.require_finished()
        self._finished = True

    def require_finished(self):
        """Check successful fixture exit without advancing or clearing debt."""
        self._checker.require_finished()
        if not self._finished:
            raise AssertionError("call env.finish() to check the monitored tail")


@asynccontextmanager
async def open_environment(dut, *, capture=True):
    """Own the sole ticking execution and close it before the backend and DUT."""
    bundle = LCreditBundle(dut)
    monitor = CreditMonitor(dut, bundle)
    with ExitStack() as cleanup:
        backend = XCommClockBackend(dut.GetXClock())
        cleanup.callback(backend.close)
        driver = CreditDriver(bundle)
        cleanup.callback(driver.close)
        agent = Agent("lc2d", driver=driver)
        execution = Execution(backend, agents=[agent])
        async with execution:
            environment = CreditEnvironment(
                dut,
                agent,
                monitor,
                execution,
                capture=capture,
            )
            await environment.initialize()
            yield environment
