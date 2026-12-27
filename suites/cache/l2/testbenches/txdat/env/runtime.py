"""Shared TXDAT transaction environment using one Toffee Execution."""

from contextlib import AsyncExitStack, asynccontextmanager
from itertools import count

from suites.cache.l2.testbenches.txdat.coverage import Dat, Ingress, Snapshot, Status, TxdatCoverage
from toffee import Agent, CombStable, Execution, RisingEdge, SamplingMonitor, Scoreboard, SignalDriver

from .bundle import CONTROL, DAT, DRIVEN, STATUS, TASK, TxdatBundle
from .checker import TxdatChecker
from .clock import TxdatClockBackend
from .transactions import DrivePlan, Offer


class TxdatDriver(SignalDriver):
    """TXDAT needs a full multi-channel drive plan per service edge."""

    def __init__(self, bundle):
        self.bundle = bundle
        bundle.claim(self, DRIVEN)
        super().__init__(bundle.driver_signals(self, DRIVEN), name='txdat-drive')

    async def send(self, plan):
        """Drive one plan. The environment owns the subsequent sampling phase."""
        bundle = self.bundle
        for name, value in plan.ingress.task:
            bundle.write(self, TASK[name], value)
        bundle.write(self, CONTROL['block'], plan.ingress.data)
        bundle.write(self, CONTROL['in_valid'], plan.offer is not None)
        bundle.write(self, CONTROL['out_ready'], plan.ready)
        for pins, lane in zip(STATUS, plan.status, strict=True):
            for name, value in (('valid', lane.valid), ('channel', lane.channel),
                                ('txChannel', lane.tx_channel), ('mshrTask', lane.mshr_task)):
                bundle.write(self, pins[name], value)
        bundle.write(self, CONTROL['reset'], plan.reset)


@asynccontextmanager
async def _direct_scoreboard(board):
    # Direct comparisons share Execution lifetime. The stock bind() correlates
    # one response per request. Here a reset can cancel 0/1/2 positions and a
    # presentation (including its first appearance) also needs checking without F.
    try:
        yield board
    finally:
        await board.aclose()


_CASES = count(1)


class TxdatEnv:
    def __init__(self, dut, *, capture=True):
        self.dut = dut
        self.capture = capture
        self.clock = dut.GetXClock()
        self._case = next(_CASES)
        self._keys = count(1)
        self._active = False
        self._used = False
        self._busy = False
        self._first_error = None
        self.plan = DrivePlan()

    async def __aenter__(self):
        if self._used:
            raise RuntimeError('TXDAT env is single-use')
        self._used = True
        self._stack = AsyncExitStack()
        try:
            self.bundle = TxdatBundle.connect(self.dut)
            self._stack.callback(self.bundle.close)
            self.backend = TxdatClockBackend(self.clock)
            self._stack.callback(self.backend.close)
            self.bundle.claim(self.backend, (CONTROL['clock'],), role='clock')
            self.driver = TxdatDriver(self.bundle)
            self.board = Scoreboard('txdat')
            self.checker = TxdatChecker(self.board, TxdatCoverage(capture=self.capture))
            self.monitor = SamplingMonitor(RisingEdge(self.clock), capture=self._capture_rising,
                                           capacity=1)
            self.execution = Execution(self.backend,
                                       agents=[Agent("txdat", driver=self.driver, monitors={"sample": self.monitor}),
                                               Agent("txdat_checks", driver=_direct_scoreboard(self.board))])
            await self._stack.enter_async_context(self.execution)
            self._active = True
            # native_dut owns power-on reset. Establish a complete known-bit
            # idle plan before using readback as the prehistory of later resets.
            await self.driver.send(self.plan)
            self.checker.observe(await self._settle('start'), self.plan)
            return self
        except BaseException as error:
            self._active = False
            await self._release(type(error), error, error.__traceback__)
            raise

    async def _release(self, exc_type, error, traceback):
        try:
            await self._stack.__aexit__(exc_type, error, traceback)
        except BaseException as cleanup:
            if error is None or cleanup is error:
                raise
            raise BaseExceptionGroup('TXDAT first failure and independent cleanup failure',
                                     [error, cleanup]) from None

    async def __aexit__(self, exc_type, error, traceback):
        self._active = False
        if error is None:
            try:
                if self._first_error is not None:
                    raise self._first_error
                self.checker.finish()
            except BaseException as first:
                await self._release(type(first), first, first.__traceback__)
                raise
        await self._release(exc_type, error, traceback)
        return False

    def _key(self, phase):
        return f'txdat-{self._case}:{next(self._keys)}:{phase}'

    def _snapshot(self, phase):
        key = self._key(phase)
        read = self.bundle.read
        control = {name: read(pin) for name, pin in CONTROL.items() if name != 'clock'}
        valid = bool(control['in_valid'])
        ingress = Ingress(self.plan.ingress.uid if valid else None,
                          tuple((name, read(pin)) for name, pin in TASK.items()), control['block'])
        out_valid = bool(control['out_valid'])
        dat = Dat(**{name: read(pin) for name, pin in DAT.items()}) if out_valid else None
        status = tuple(Status(read(pins['valid']), read(pins['mshrTask']), read(pins['channel']),
                              read(pins['txChannel'])) for pins in STATUS)
        return Snapshot(key, bool(control['reset']), valid, bool(control['in_ready']),
                        bool(control['out_ready']), out_valid, ingress, dat, status,
                        bool(control['mshr_hint']), bool(control['sinkb_hint']))

    def _capture_rising(self, event):
        return self._snapshot('N+')

    async def _settle(self, phase):
        tick = self.clock.GetHalfTick()
        await CombStable()
        if self.clock.GetHalfTick() != tick:
            raise AssertionError(f'{phase}: combinational sampling advanced the clock')
        return self._snapshot(phase)

    @asynccontextmanager
    async def _command(self):
        if not self._active or self._busy:
            raise RuntimeError('TXDAT requires an active env and a single stimulus writer')
        if self._first_error is not None:
            raise self._first_error
        self._busy = True
        try:
            yield
        except BaseException as error:
            self._first_error = error
            raise
        finally:
            self._busy = False

    async def _drive(self, plan, phase):
        self.checker.validate_plan(plan)
        self.plan = plan
        await self.driver.send(plan)
        return await self._settle(phase)

    async def _cycle(self, plan):
        before = await self._drive(plan, 'N-')
        tick = self.clock.GetHalfTick()
        event = await RisingEdge(self.clock)
        transfer = await self.monitor.recv()
        if (transfer.event.tick != event.tick or event.tick - tick not in (1, 2)
                or self.clock.GetHalfTick() != event.tick
                or transfer.event.phase.name != 'RISING_STABLE'):
            raise AssertionError(f'TXDAT wrong edge phase: start={tick}, edge={event}, '
                                 f'monitored={transfer.event}')
        self.checker.edge(before, transfer.value, plan, event.tick)
        return self.checker.edges[-1]

    async def cycle(self, offer=None, *, ready=False, status=None, inactive=None):
        """Authorize one rising edge; inactive task/data drive only with valid low."""
        plan = DrivePlan(offer, ready, self.plan.status if status is None else status,
                         inactive=inactive)
        async with self._command():
            return await self._cycle(plan)

    async def offer(self, uid, block, *, ready=False, status=None, **fields):
        """Drive one strict local offer for one edge, returning the actual A/F record.

        A blocked offer can only be repeated unchanged or withdrawn by reset.
        Successful acceptance does not consume the newly presented low beat.
        """
        request = Offer.local(uid, block, **fields)
        return await self.cycle(request, ready=ready, status=status)

    def transaction(self, uid):
        """Return immutable emitted/offered/accepted/terminal evidence for one UID."""
        if not hasattr(self, 'checker') or self._busy:
            raise RuntimeError('TXDAT transaction lookup requires an initialized, idle environment')
        return self.checker.transaction(uid)

    @property
    def transactions(self):
        """Return immutable traces in emission order without clock activity."""
        if not hasattr(self, 'checker') or self._busy:
            raise RuntimeError('TXDAT transaction lookup requires an initialized, idle environment')
        return self.checker.transactions()

    @property
    def outstanding(self):
        """UIDs with accepted beats still owed and no resolving terminal."""
        return tuple(trace.uid for trace in self.transactions if trace.outstanding)

    async def status(self, status):
        """Check a status transition immediately, without advancing either clock edge."""
        requested = DrivePlan(self.plan.offer, self.plan.ready, status, self.plan.reset,
                              inactive=self.plan.inactive)
        async with self._command():
            plan = requested
            # After A the physically driven offer may still be on pins. Retire
            # its drive plan before settling a new combination window.
            if plan.offer is not None and self.checker.offered is None:
                plan = DrivePlan(ready=plan.ready, status=plan.status, reset=plan.reset)
            observation = await self._drive(plan, 'comb')
            self.checker.observe(observation, plan)
            self.checker.quiet.clear()
            return observation

    async def reset(self, *, status=None, hold_cycle=False):
        """Explicit async reset action between rising edges, with optional reset-high edge."""
        if type(hold_cycle) is not bool:
            raise ValueError('hold_cycle requires a boolean')
        plan = DrivePlan(status=self.plan.status if status is None else status, reset=True)
        async with self._command():
            # No new drive before capturing the old pins. They may still show
            # the last accepted request, but cancellation uses the offer ledger.
            before = await self._settle('before-reset')
            self.checker.observe_previous(before, self.plan)
            asserted = await self._drive(plan, 'reset-high')
            self.checker.assert_reset(before, asserted, plan)
            if hold_cycle:
                await self._cycle(plan)
            plan = DrivePlan(status=plan.status)
            released = await self._drive(plan, 'reset-release')
            self.checker.observe(released, plan)
            return asserted

    async def drain(self):
        """Authorize uninterrupted service through the 3*U bound and two quiet edges."""
        async with self._command():
            if self.checker.offered is not None:
                raise AssertionError(f'TXDAT drain would withdraw {self.checker.offered.uid}')
            plan = DrivePlan(ready=True, status=self.plan.status)
            bound = 3 * len(self.checker.outstanding)
            for _ in range(bound):
                if not self.checker.outstanding:
                    break
                await self._cycle(plan)
            if self.checker.outstanding:
                debt = next(iter(self.checker.outstanding.values()))
                raise AssertionError(f'TXDAT drain exceeded {bound} edges: UID={debt.uid} '
                                     f'epoch={debt.epoch} missing positions={debt.pending}')
            for _ in range(2):
                await self._cycle(plan)
            return self.checker.finish()

    def finish(self, *, min_accepted=0):
        """Finalize accounting from existing samples without writes or clock activity."""
        if self._first_error is not None:
            raise self._first_error
        if not self._active or self._busy:
            raise RuntimeError('TXDAT finish requires an idle, active environment')
        try:
            return self.checker.finish(min_accepted=min_accepted)
        except BaseException as error:
            self._first_error = error
            raise
