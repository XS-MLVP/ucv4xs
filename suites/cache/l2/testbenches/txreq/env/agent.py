"""Real TXREQ component assembly and the single checked observation path."""

from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import replace
from types import SimpleNamespace

from toffee import Agent, Execution, XCommClockBackend

from suites.cache.l2.testbenches.txreq.checker import TxreqChecker
from suites.cache.l2.testbenches.txreq.coverage import Observation, TxreqCoverage
from suites.cache.l2.testbenches.txreq.transactions import Cycle, CycleResult, IDLE_SLOTS, RequestStatus, Uid, first_read_unique

from .bundle import TxreqBundle
from .driver import TxreqDriver
from .monitor import PortHistory, TxreqMonitor


class _PickerClockBackend(XCommClockBackend):
    """Use indexed Picker hit access to avoid its incompatible SWIG iterator.

    The generated DUT and bundled xspcomm register distinct SwigPyIterator
    wrappers in this process. Iterating native hits aborts in SwigPyIterator
    from libUT_txreq.py. Indexed vector access preserves the backend results
    and leaves Toffee in charge of the clock and all trigger dispatch.
    """

    def _convert_native_result(self, native_result):
        hits = native_result.hits
        return super()._convert_native_result(SimpleNamespace(
            hits=tuple(hits[index] for index in range(hits.size())),
            advanced_ticks=native_result.advanced_ticks,
            stopped_phase=native_result.stopped_phase,
            stop_reason=native_result.stop_reason,
            IsPhaseBarrier=native_result.IsPhaseBarrier,
        ))


class TxreqEnv:
    def __init__(self, dut, *, capture=True, reset_trace=None):
        bundle = TxreqBundle(dut)
        native_clock = dut.GetXClock()
        self._monitor = TxreqMonitor(bundle, dut.clock, native_clock)
        self._agent = Agent("txreq", driver=TxreqDriver(bundle), monitors={"txreq": self._monitor})
        self.checker = TxreqChecker()
        self.coverage = TxreqCoverage(capture=capture)
        self._history = PortHistory()
        self._edge = 0
        self._frame = Cycle()
        self._first_error = None
        self._busy = False
        self._finished = False
        self._started = False
        self._session_manager = None
        self._active = False
        self._reset_trace = tuple(reset_trace) if reset_trace is not None else None
        self._released = [] if reset_trace is not None else None
        self._backend = _PickerClockBackend(native_clock)
        self._execution = Execution(
            self._backend, agents=[self._agent]
        )

    async def __aenter__(self):
        # Reserve the manager before yielding control to Execution startup.
        if self._session_manager is not None or self._started:
            raise RuntimeError("TXREQ session cannot be reopened")
        manager = self.session()
        self._session_manager = manager
        try:
            return await manager.__aenter__()
        except BaseException:
            self._session_manager = None
            raise

    async def __aexit__(self, exc_type, exc, traceback):
        manager = self._session_manager
        if manager is None:
            raise RuntimeError("TXREQ context was not entered")
        try:
            return await manager.__aexit__(exc_type, exc, traceback)
        finally:
            self._session_manager = None

    @asynccontextmanager
    async def session(self):
        if self._started:
            raise RuntimeError("TXREQ session cannot be reopened")
        self._started = True
        async with AsyncExitStack() as cleanup:
            cleanup.callback(self._backend.close)
            await cleanup.enter_async_context(self._execution)
            self._active = True
            try:
                yield self
            finally:
                self._active = False

    def require_complete(self):
        if self._first_error is not None:
            raise self._first_error
        if not self._finished:
            raise AssertionError("TXREQ scenario did not complete its finish checks")

    async def _settle(self, frame, expected, *, pressure=False):
        before = self._monitor.snapshot(self._edge + 1, self._history.depth)
        tick = self._monitor.half_tick()
        await self._agent.send(frame)
        if self._monitor.half_tick() != tick:
            raise AssertionError("TXREQ combinational settlement advanced the native clock")
        after = self._monitor.snapshot(self._edge + 1, self._history.depth)
        self.checker.check_window(frame, after, expected)
        if not before.reset and after.reset:
            self.coverage.sample_reset_assert(before, after)
            self._history.reset()
        elif before.slice_id != after.slice_id:
            self.coverage.sample_slice_change(before, after)
            self._history.on_slice(after.slice_id)
        self.checker.reset_window(frame, after)
        if pressure:
            self.coverage.sample_pressure(after)
        self._frame = frame
        return after

    def plan(self, frame: Cycle) -> Cycle:
        """Predict ingress from input history without driving or advancing time."""
        if not isinstance(frame, Cycle):
            raise TypeError("TXREQ requires a Cycle")
        return self.checker.plan(frame)

    def _release_frame(self, frame: Cycle) -> Cycle:
        """Limit simulation preconditioning to a silent start and one fresh offer."""
        if self._reset_trace is None:
            return frame
        if frame.reset or frame.slice_id != 0 or frame.pipe or frame.slots != IDLE_SLOTS:
            raise ValueError("TXREQ release requires fixed Slice 0, silent pipe and slots")
        if frame.mshr is None:
            return frame
        if self._edge != 1 or frame.ready or not frame.mshr_accept:
            raise ValueError("TXREQ release requires first MSHR acceptance on edge 2 under stall")
        request = first_read_unique(frame.mshr.bits, expected=frame.mshr.expected)
        if request.uid != frame.mshr.uid:
            raise ValueError("TXREQ release requires a fresh MSHR UID (0, MSHR, 0)")
        return replace(frame, mshr=request)

    @asynccontextmanager
    async def _operation(self, frame: Cycle):
        if not self._active or self._busy or self._finished:
            raise RuntimeError("TXREQ environment requires one active caller and an open session")
        if self._first_error is not None:
            raise self._first_error
        if not isinstance(frame, Cycle):
            raise TypeError("TXREQ requires a Cycle")
        self._busy = True
        try:
            frame = self._release_frame(frame)
            self.checker.check_plan(frame)
            yield frame
        except Exception as exc:
            self._first_error = exc
            raise
        finally:
            self._busy = False

    async def settle(self, frame: Cycle, *, pressure: bool = False) -> Observation:
        """Drive and compare a stable window without consuming a rising edge."""
        if type(pressure) is not bool:
            raise TypeError("TXREQ pressure sampling requires a Boolean")
        async with self._operation(frame) as frame:
            return await self._settle(frame, self.checker.freeze_head(frame), pressure=pressure)

    async def exchange(self, frame: Cycle) -> CycleResult:
        """Advance one checked edge and report observed events by input UID."""
        async with self._operation(frame) as frame:
            expected = self.checker.freeze_head(frame)
            expected_after = self.checker.freeze_next_head(frame, expected)
            before = await self._settle(frame, expected)
            after = await self._monitor.observe_edge(before.edge, self._history.depth)
            self._edge = before.edge
            delivery = self.checker.commit_edge(frame, before)
            self.checker.check_head(f"edge {before.edge} after rise", after, expected_after)
            self.coverage.sample_edge(before, head=self._history.head(before))
            self._history.on_edge(before)

            pipe_uid = frame.pipe.uid if frame.pipe is not None else None
            mshr_uid = frame.mshr.uid if before.accepts_mshr and frame.mshr is not None else None
            result = CycleResult(
                before=before,
                after=after,
                pipe_emitted=pipe_uid,
                pipe_candidate=pipe_uid if frame.pipe_enqueue else None,
                mshr_offered=frame.mshr.uid if frame.mshr is not None else None,
                mshr_accepted=mshr_uid,
                delivery=delivery,
            )
            if self._released is not None and self._edge <= 5:
                self._released.append(result)
            return result

    async def cycle(self, frame: Cycle) -> Observation:
        """Apply one checked edge and return its pre-edge observation."""
        return (await self.exchange(frame)).before

    def check_simulation_convergence(self, results, uid: Uid) -> None:
        """Sample the paired reset history from this session's checked observations."""
        if self._reset_trace is None:
            raise RuntimeError("TXREQ simulation reset trace is unavailable for this case")
        results = tuple(results)
        if len(results) != 5 or any(not isinstance(result, CycleResult) for result in results):
            raise ValueError("TXREQ convergence requires five checked CycleResults")
        if not self._active or self._edge != 5 or self._released is None or any(
            result is not saved for result, saved in zip(results, self._released, strict=True)
        ):
            raise ValueError("TXREQ convergence requires this session's first five checked results")
        status = self.status(uid)
        self.checker.check_convergence(results, uid, status)
        self.coverage.sample_convergence(
            reset_levels=self._reset_trace, results=results, status=status,
        )
        self._released = None

    def status(self, uid: Uid) -> RequestStatus:
        """Inspect an immutable snapshot of local progress without clock activity."""
        return self.checker.status(uid)

    async def finish(self, *, timeout_cycles: int, observe_cycles: int = 2) -> None:
        """Bounded drain and quiet check using only the already driven levels."""
        if self._first_error is not None:
            raise self._first_error
        if type(timeout_cycles) is not int or timeout_cycles < 0:
            raise ValueError("TXREQ finish budget must be a nonnegative cycle count")
        if type(observe_cycles) is not int or observe_cycles < 2:
            raise ValueError("TXREQ finish requires at least two quiet observation edges")
        if self._frame.pipe or self._frame.mshr or self._frame.reset:
            raise AssertionError("TXREQ finish requires explicitly stopped ingress and released reset")
        for _ in range(timeout_cycles):
            if not self.checker.outstanding:
                break
            await self.cycle(self._frame)
        self.checker.require_finished()
        for _ in range(observe_cycles):
            await self.cycle(self._frame)
        self._finished = True
