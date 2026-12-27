"""Assemble the transaction agent and its single native clock runtime."""

from toffee import CombStable, FallingEdge

from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.checker import MbistChecker
from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.model import StimulusLedger
from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.transactions import Command, LaneReturn, Phase, ProducerContractUnavailable, check_unsigned

from .bundle import MbistBundle
from .driver import MbistDriver
from .monitor import MbistMonitor


class MbistAgent:
    """Public transaction interface for the local MBIST pipeline."""

    def __init__(self, native_dut, execution_factory, *, capture=True):
        bundle = MbistBundle(native_dut)
        self._clock = bundle.claim("clock backend", ("clock",))["clock"]
        self._driver = MbistDriver(bundle)
        bundle.assert_all_inputs_claimed()
        self._monitor = MbistMonitor(native_dut, self._clock, capture=capture)
        self._execution_factory = execution_factory
        self._checker = MbistChecker()
        self._ledger = StimulusLedger()
        self._first_edge_pending = False

    async def run(self, scenario):
        """Execute a transaction scenario with the runtime active in this task."""
        async with self._execution_factory(drivers=[self._driver], monitors=[self._monitor.rising]):
            return await scenario()

    def _observe(self, before, after, plan, *, check_idle=False, check_reset_quiet=False):
        observation = self._monitor.pair(before, after, plan.phase)
        eligible = self._checker.check_plan(observation, plan)
        if check_idle and check_reset_quiet:
            raise ValueError("check_idle and check_reset_quiet are mutually exclusive")
        if check_idle:
            self._checker.check_idle_edge(observation)
        if check_reset_quiet:
            self._checker.check_reset_quiet(observation)
        self._monitor.record(observation, before, after, eligible)
        self._ledger.commit(plan)
        return observation

    async def _stable_event(self, phase, *, command=None, reset=None, returns=(),
                            check_reset_quiet=False):
        plan = self._ledger.plan(phase, command=command, reset=reset, returns=returns)
        await CombStable()
        before = self._monitor.capture()
        if command is not None or reset is not None or returns:
            await self._driver.send(command=command, reset=reset, returns=returns)
            await CombStable()
        after = self._monitor.capture()
        return self._observe(before, after, plan,
                             check_reset_quiet=check_reset_quiet)

    async def sample(self):
        """Read a stable port observation without scheduling an edge."""
        return await self._stable_event(Phase.STABLE)

    async def offer(self, command):
        """Request a producer-authorized launch. The current baseline has none confirmed."""
        if not isinstance(command, Command):
            raise TypeError("offer requires a complete Command")
        raise ProducerContractUnavailable(
            "public-292ba8ef6: OPEN-CONTRACT and OPEN-PARENT require producer "
            "permission, stable timing and prior history before a functional launch"
        )

    async def drive(self, command):
        """Drive encoded levels for a port probe and observe input delivery.

        Phase.COMMAND records an explicit pin write and the stable before/after
        frames at the same edge index. A high request here is a driven level.
        Target acceptance and a valid response require separate evidence.
        """
        if not isinstance(command, Command):
            raise TypeError("drive requires a complete Command")
        return await self._stable_event(Phase.COMMAND, command=command)

    async def set_returns(self, *updates):
        """Drive target-side input levels for a port probe."""
        if not updates or not all(isinstance(update, LaneReturn) for update in updates):
            raise ValueError("set_returns requires one or more LaneReturn transactions")
        if len({update.lane for update in updates}) != len(updates):
            raise ValueError("duplicate drive for a physical return lane")
        return await self._stable_event(Phase.RETURNS, returns=updates)

    async def set_reset(self, level, *, check_reset_quiet=False):
        """Observe a local reset transition; release permission stays open."""
        check_unsigned("reset", level, 1)
        if level == self._ledger.stimulus.reset:
            raise ValueError("set_reset requires a transition")
        phase = Phase.RESET_ASSERT if level else Phase.RESET_RELEASE
        observation = await self._stable_event(
            phase, reset=level, check_reset_quiet=check_reset_quiet)
        self._first_edge_pending = not level
        return observation

    async def tick(self, *, check_idle=False, check_reset_quiet=False):
        """Observe the next rising edge and optionally check a fixed quiet property."""
        phase = Phase.RISING
        if self._ledger.stimulus.reset:
            phase = Phase.RESET_HOLD
        elif self._first_edge_pending:
            phase = Phase.FIRST_EDGE
        plan = self._ledger.plan(phase)
        if int(self._clock.value):
            await FallingEdge(self._clock)
        await CombStable()
        before = self._monitor.capture()
        transfer = await self._monitor.rising.recv()
        observation = self._observe(
            before, transfer.value, plan, check_idle=check_idle,
            check_reset_quiet=check_reset_quiet)
        self._first_edge_pending = False
        return observation

    def finish(self, *, observations, edges):
        """Reconcile local observation counts without advancing the DUT.

        The result preserves unknown product acceptance, response and terminal
        obligations. Observation counts give no evidence about those events.
        """
        completion = self._monitor.finish()
        self._checker.check_completion(completion, observations=observations, edges=edges)
        return completion
