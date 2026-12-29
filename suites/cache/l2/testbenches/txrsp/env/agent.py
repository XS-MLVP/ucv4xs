"""Transaction-level TXRSP API over one Toffee clock execution."""

from asyncio import Lock
from dataclasses import dataclass

from toffee import Agent, CombStable, Execution, RisingEdge, SamplingMonitor, XCommClockBackend

from suites.cache.l2.testbenches.txrsp.checker import Completion, ExpectedResponse, TxrspChecker
from suites.cache.l2.testbenches.txrsp.transactions import Drive, Edge, Offer, require_uid

from .bundle import TxrspBundle
from .driver import TxrspDriver
from .monitor import TxrspMonitor


@dataclass(frozen=True)
class Cycle:
    pre: Edge
    post: Edge
    completion: Completion | None = None

    @property
    def mshr_accepted(self) -> bool:
        """The MSHR handshake on this cycle's sampled normal rising edge."""
        return self.pre.accepts_mshr


@dataclass(frozen=True)
class Reset:
    before: Edge
    asserted: Edge
    held: tuple[Cycle, ...]
    released: Edge


class _IndexedNativeResult:
    """Keep the native vector alive while Toffee converts its individual hits."""

    def __init__(self, result):
        self._result = result
        self._native_hits = result.hits
        self.hits = tuple(self._native_hits[i] for i in range(len(self._native_hits)))

    def __getattr__(self, name):
        return getattr(self._result, name)


class _IndexedClockBackend(XCommClockBackend):
    """Adapt the Picker SWIG hit vector to Toffee's result conversion.

    In this export libUT_txrsp also registers SwigPyIterator. Iterating the
    xspcomm hit vector aborts in that iterator at its end. Indexed access
    preserves every hit and leaves ticks and phase handling to Toffee.
    """

    def _convert_native_result(self, result, *args, **kwargs):
        return super()._convert_native_result(_IndexedNativeResult(result), *args, **kwargs)


def _cycle_count(value: int, name: str, *, minimum: int = 1) -> None:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


class TxrspAgent:
    """Drive typed leaf transactions through one Execution and one monitor.

    Plan each response with expect() before driving its Offer. submit_pipe()
    pulses Pipe for one edge and records an obligation from input history
    because Pipe has no ready. offer_mshr() attempts exactly one edge and returns
    the actual handshake. Keep the same Offer on each explicitly held edge.
    cycle() supports exact overlap and requires pressure=True for diagnostic
    combinations. Those probes do not establish Slice or CHI legality.

    A minimal normal leaf control starts from empty with idle status. Submit
    a Pipe with tgtID=0x512 and txnID=0x345, hold its head, then offer an MSHR
    with tgtID=0x123 and txnID=0x987 while consuming the old head. The ordered
    list formed from these authored inputs gives the head at each phase:
    empty before the Pipe edge, Pipe afterwards, then MSHR after the overlap.
    Supply both complete Response values up front using authored pass-through
    fields and candidate constants from CP-TXRSP-PIPE-FIELDS and
    CP-TXRSP-MSHR-FIELDS. These field mappings are fixed-closure diagnostics.
    Drain the MSHR and observe two empty edges to detect extra deliveries.
    """

    def __init__(self, dut):
        self._bundle = TxrspBundle(dut)
        self._driver = TxrspDriver(self._bundle)
        self._monitor = TxrspMonitor(self._bundle)
        self._sample = SamplingMonitor(CombStable(), capture=self._capture_event)
        self._backend = _IndexedClockBackend(dut.GetXClock())
        self._execution = Execution(self._backend, agents=[Agent("txrsp", driver=self._driver, monitors={"cycle": self._sample})])
        self._checker = TxrspChecker()
        self._plans: dict[object, Offer] = {}
        self._waiting_mshr: Offer | None = None
        self._cycle = 0
        self._epoch = 0
        self._resetting = False
        self._active = False
        self._command = Lock()
        self._capture_context = None

    async def __aenter__(self):
        try:
            await self._execution.__aenter__()
        except BaseException:
            self._backend.close()
            raise
        self._active = True
        return self

    async def __aexit__(self, exc_type, exc, tb):
        self._active = False
        try:
            await self._execution.__aexit__(exc_type, exc, tb)
        finally:
            self._backend.close()

    @property
    def pending(self):
        return self._checker.pending

    def _require_active(self):
        if not self._active:
            raise RuntimeError("TXRSP environment is closed")

    def _require_normal(self):
        self._require_active()
        if self._resetting:
            raise RuntimeError("normal TXRSP transactions require reset released")

    def expect(self, offer: Offer, expectation: ExpectedResponse) -> None:
        """Register independent input-side expectations before the first offer."""
        self._require_normal()
        if self._command.locked():
            raise RuntimeError("register expectations before starting a TXRSP command")
        if not isinstance(offer, Offer) or not isinstance(expectation, ExpectedResponse):
            raise TypeError("expect requires an Offer and an ExpectedResponse")
        if offer.wire_identity != expectation.response.wire_identity:
            raise ValueError(f"expected response identity disagrees with offer UID {offer.uid!r}")
        self._checker.expect(offer, expectation)
        self._plans[offer.uid] = offer

    def _check_plan(self, offer: Offer, *, required: bool) -> None:
        planned = self._plans.get(offer.uid)
        if planned is None:
            if required:
                raise ValueError(f"register an expectation before driving UID {offer.uid!r}")
            return
        if planned != offer:
            raise ValueError(f"drive differs from input plan for UID {offer.uid!r}")
        if offer.uid not in self._checker.outstanding:
            raise ValueError(f"UID {offer.uid!r} has already been accepted or cancelled")
        if any(self._plans[uid].wire_identity == offer.wire_identity for uid in self.pending):
            raise ValueError(f"wire identity {offer.wire_identity!r} is already pending")

    def _capture_event(self, event):
        drive, phase = self._capture_context
        return self._monitor.capture(
            drive, cycle=self._cycle, native_tick=event.tick, epoch=self._epoch, phase=phase,
        )

    async def _capture(self, drive, phase, *, apply=False):
        self._capture_context = (drive, phase)
        try:
            event = await self._driver.send(drive) if apply else await CombStable()
            sample = await self._sample.recv()
            if sample.event.tick != event.tick:
                raise AssertionError(f"TXRSP {phase} sample is from another simulation tick")
            return sample.value
        finally:
            self._capture_context = None

    async def _edge(self, drive, *, pipe_admitted=False, expect_mshr=None, withdraw=None):
        self._cycle += 1
        pre = await self._capture(drive, "pre", apply=True)
        rise = await RisingEdge(self._bundle.clock)
        post = await self._capture(drive, "post")
        if rise.tick - pre.native_tick not in (1, 2) or rise.tick != post.native_tick:
            raise AssertionError("TXRSP snapshots must straddle the same rising edge")
        completion = None
        if not drive.reset:
            completion = self._checker.observe(
                pre, pipe_admitted=pipe_admitted, expect_mshr=expect_mshr,
            )
            if withdraw is not None:
                self._checker.withdraw(withdraw, pre)
            self._checker.check_head(post)
            self._waiting_mshr = None if pre.accepts_mshr else drive.mshr
        return Cycle(pre, post, completion)

    def _check_drive(self, drive: Drive, *, pressure: bool) -> None:
        self._require_active()
        if not isinstance(drive, Drive):
            raise TypeError("supply a typed TXRSP Drive")
        if type(pressure) is not bool:
            raise TypeError("pressure must be boolean")
        if drive.reset != self._resetting:
            raise ValueError("drive reset transitions through set_reset or reset")
        if not pressure and (
            any(slot.valid for slot in drive.status)
            or (drive.pipe is not None and drive.mshr is not None)
            or (drive.reset and (drive.pipe is not None or drive.mshr is not None))
            or (drive.pipe is not None and drive.pipe.payload.chiOpcode >= 32)
        ):
            raise ValueError("diagnostic stimulus requires pressure=True")
        if not pressure and self._waiting_mshr is not None and drive.mshr != self._waiting_mshr:
            raise ValueError("hold the same MSHR offer until acceptance or explicitly use pressure")

    async def cycle(self, drive: Drive = Drive(), *, pipe_admitted: bool = False,
                    expect_mshr: bool | None = None, withdraw=None, pressure: bool = False) -> Cycle:
        """Drive one exact edge with explicit input obligations and diagnostic scope.

        pipe_admitted is the input-history decision, and expect_mshr is the
        separately planned handshake check. pressure allows simultaneous source
        valids, active statuses, truncated Pipe opcode bits, refused/withdrawn
        offers and reset-time valid probes. Only normal pre-edge handshakes
        produce ledger events.
        """
        async with self._command:
            self._check_drive(drive, pressure=pressure)
            if type(pipe_admitted) is not bool or (
                expect_mshr is not None and type(expect_mshr) is not bool
            ):
                raise TypeError("admission and handshake predictions must be boolean")
            if drive.reset:
                if pipe_admitted or expect_mshr is not None or withdraw is not None:
                    raise ValueError("normal transaction obligations are suspended during reset")
                return await self._edge(drive)
            if pipe_admitted and drive.pipe is None:
                raise ValueError("Pipe admission requires a Pipe offer")
            if (drive.mshr is None) != (expect_mshr is None):
                raise ValueError("supply an explicit MSHR handshake prediction with each offer")
            if drive.pipe is not None:
                if not pressure and (not pipe_admitted or len(self.pending) >= 16):
                    raise ValueError("normal Pipe submission requires planned admission within capacity")
                self._check_plan(drive.pipe, required=pipe_admitted)
            if drive.mshr is not None:
                self._check_plan(drive.mshr, required=not pressure or expect_mshr)
            if withdraw is not None:
                require_uid(withdraw)
                if not pressure or withdraw not in self._checker.outstanding:
                    raise ValueError("withdrawal requires pressure=True and an outstanding UID")
            return await self._edge(
                drive, pipe_admitted=pipe_admitted, expect_mshr=expect_mshr, withdraw=withdraw,
            )

    async def submit_pipe(self, offer: Offer, *, out_ready: bool = False) -> Cycle:
        """Submit a planned capacity-eligible Pipe offer on exactly one edge."""
        return await self.cycle(Drive(pipe=offer, out_ready=out_ready), pipe_admitted=True)

    async def offer_mshr(self, offer: Offer, *, expect_accept: bool = True,
                         out_ready: bool = False) -> Cycle:
        """Offer a planned MSHR on one edge and report actual valid/ready acceptance."""
        if type(expect_accept) is not bool:
            raise TypeError("expect_accept must be boolean")
        return await self.cycle(Drive(mshr=offer, out_ready=out_ready), expect_mshr=expect_accept)

    async def probe(self, drive: Drive = Drive(), *, pressure: bool = False) -> Edge:
        """Sample without a rising edge and clear any temporary source valids."""
        async with self._command:
            self._check_drive(drive, pressure=pressure)
            if not pressure and (drive.pipe is not None or drive.mshr is not None):
                raise ValueError("probing with active sources requires pressure=True")
            sample = await self._capture(drive, "between", apply=True)
            if drive.pipe is not None or drive.mshr is not None:
                idle = Drive(out_ready=drive.out_ready, status=drive.status, reset=drive.reset)
                cleared = await self._capture(idle, "between", apply=True)
                if cleared.native_tick != sample.native_tick:
                    raise AssertionError("TXRSP probe and restoration must be between the same edges")
            return sample

    async def backpressure(self, *, cycles: int) -> tuple[Cycle, ...]:
        """Hold the receiver stalled for exactly this many source-idle edges."""
        _cycle_count(cycles, "cycles")
        drive = Drive()
        async with self._command:
            self._require_normal()
            self._check_drive(drive, pressure=False)
            return tuple([await self._edge(drive) for _ in range(cycles)])

    async def receive(self, *, timeout_cycles: int) -> Cycle:
        """Enable the receiver and return the first compared real consumption."""
        _cycle_count(timeout_cycles, "timeout_cycles")
        drive = Drive(out_ready=True)
        async with self._command:
            self._require_normal()
            self._check_drive(drive, pressure=False)
            for _ in range(timeout_cycles):
                cycle = await self._edge(drive)
                if cycle.completion is not None:
                    return cycle
            raise TimeoutError(f"no TXRSP response consumed in {timeout_cycles} cycles")

    async def drain(self, *, timeout_cycles: int, observe_cycles: int = 2) -> tuple[Cycle, ...]:
        """Consume the known pending list, then observe the requested empty edges.

        timeout_cycles is the consumption budget. The empty observation window
        is fixed separately. All returned edges have their usual comparisons.
        """
        _cycle_count(timeout_cycles, "timeout_cycles")
        _cycle_count(observe_cycles, "observe_cycles", minimum=2)
        drive = Drive(out_ready=True)
        async with self._command:
            self._require_normal()
            if self._checker.outstanding:
                self._checker.finish()
            self._check_drive(drive, pressure=False)
            count = len(self.pending)
            if count > timeout_cycles:
                raise TimeoutError(f"{count} pending TXRSP responses exceed {timeout_cycles} cycles")
            consumed = [await self._edge(drive) for _ in range(count)]
            self._checker.finish()
            empty = [await self._edge(drive) for _ in range(observe_cycles)]
            return (*consumed, *empty)

    def _check_reset_transition(self, asserted: bool, *, cancel: bool) -> None:
        self._require_active()
        if type(asserted) is not bool or type(cancel) is not bool:
            raise TypeError("asserted and cancel must be boolean")
        if asserted == self._resetting or (cancel and not asserted):
            raise ValueError("supply a reset transition with cancellation only on assertion")
        if asserted and not cancel:
            self._checker.finish()

    async def _set_reset(self, asserted: bool, *, cancel: bool = False) -> Edge:
        if asserted:
            if cancel:
                self._checker.cancel_at_reset()
            self._waiting_mshr = None
            self._epoch += 1
        self._resetting = asserted
        return await self._capture(
            Drive(reset=asserted), "asserted" if asserted else "released", apply=True,
        )

    async def set_reset(self, asserted: bool, *, cancel: bool = False) -> Edge:
        """Sample an explicit reset transition without advancing the clock."""
        async with self._command:
            self._check_reset_transition(asserted, cancel=cancel)
            return await self._set_reset(asserted, cancel=cancel)

    async def reset(self, *, hold_cycles: int = 2, cancel: bool = False) -> Reset:
        """Capture asynchronous assertion, held edges and stable release."""
        _cycle_count(hold_cycles, "hold_cycles")
        async with self._command:
            self._check_reset_transition(True, cancel=cancel)
            before = await self._capture(Drive(), "before", apply=True)
            asserted = await self._set_reset(True, cancel=cancel)
            held = tuple([await self._edge(Drive(reset=True)) for _ in range(hold_cycles)])
            released = await self._set_reset(False)
            return Reset(before, asserted, held, released)

    def finish(self) -> None:
        """Verify ledger closure without issuing stimulus or advancing the DUT."""
        self._require_normal()
        if self._command.locked():
            raise RuntimeError("finish requires the current TXRSP command to complete")
        self._checker.finish()
