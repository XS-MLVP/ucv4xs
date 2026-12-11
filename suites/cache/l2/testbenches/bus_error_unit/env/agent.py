"""Transaction API and single consumer for the BusErrorUnit boundary."""

from asyncio import current_task
from collections import deque
from contextlib import contextmanager
from inspect import iscoroutinefunction, signature

from toffee import CombStable, FallingEdge, RisingEdge

from ..checker import CheckFailure, LinkChecker
from ..model import State
from ..transactions import Event, Frame, InactiveA, Offer, Progress, Request, Slot

from .completion import require_window
from .ledger import cov


ADMISSION = "docs/spec/verification/bus_error_unit.md#事务设施准入与证据"


class BusErrorEnv:
    """One native instance, one Execution, one held offer, zero queued transfers."""

    def __init__(self, execution, clock, driver, monitor, scoreboard, *, capture):
        self._coverage = cov.Coverage(capture=capture)
        self._checker = LinkChecker(scoreboard)
        self._monitor = monitor
        self._driver = driver
        self._execution = execution
        self._clock = clock
        self._state = State()
        self._frame = Frame()
        self._epoch = self._edge = self._sequence = 0
        self._held = None
        self._reported_last_edge = False
        self._history = deque(maxlen=16)
        self._witnesses = {}
        self._pending_closures = {}
        self._ran = self._busy = self._finished = False
        self._owner = None
        self._failure = None

    async def run(self, scenario):
        """Run one finite async callback inline, auto-settle, then return its result."""
        if self._ran:
            raise RuntimeError("environment allows one Execution lifecycle")
        if not iscoroutinefunction(scenario):
            raise TypeError("run requires an async scenario callback")
        # Check that run can supply its only argument before clock alignment.
        signature(scenario).bind(self)
        self._ran = True

        body_error = None
        try:
            async with self._execution:
                self._owner = current_task()
                try:
                    # The reset fixture may leave the physical clock high. Align
                    # while all inputs are quiet, before admitting any offer.
                    if self._clock.U():
                        await self._fall(self._monitor.half_tick() + 1)
                    result = await scenario(self)
                    self.finish()
                except BaseException as error:
                    body_error = self._failure if self._failure is not None else error
                    if body_error is not error:
                        raise body_error from error
                    raise
                finally:
                    self._owner = None
        except BaseException as error:
            if body_error is not None and body_error is not error:
                raise body_error from error
            raise
        if body_error is not None:
            raise body_error  # An SDK context must not suppress a checker failure.
        return result

    async def _fall(self, expected_tick):
        await FallingEdge(self._clock)
        actual = (self._monitor.half_tick(), self._clock.U())
        if actual != (expected_tick, 0):
            raise RuntimeError(f"falling alignment got {actual}; expected ({expected_tick}, 0)")

    async def cycle(self, frame: Frame = Frame(), *, readbacks: tuple[Slot, ...] = (),
                    control: cov.Trace | None = None) -> cov.Trace:
        """Return the first E-/E+ of one edge and optional ordered, later readbacks."""
        self._require_ready()
        # Validate the entire call before an offer, a drive, or any trigger.
        if type(frame) is not Frame:
            raise TypeError("cycle requires a Frame")
        if frame.request is not None and frame.request.write_data is not None:
            if not frame.request.source_put:
                raise ValueError("physical write requires an explicitly reviewed put_mask")
            if not frame.ready or self._held is not None:
                raise ValueError("source-backed Put requires immediate delivery on an empty link")
        if type(readbacks) is not tuple:
            raise TypeError("readbacks must be a tuple of named slots")
        if (any(not isinstance(slot, Slot) for slot in readbacks)
                or len(readbacks) != len(set(readbacks))):
            raise ValueError("readbacks require distinct named slots")
        if readbacks and (frame.reset or (frame.request is not None and not frame.ready)):
            raise ValueError("readbacks require a released or idle bus outside reset")
        if frame.reset != self._frame.reset:
            raise ValueError("use reset_level to change reset without a clock edge")
        if frame.event is not None and self._reported_last_edge:
            raise ValueError("reports require an intervening quiet edge")
        if self._held is not None and frame.request != self._held[1]:
            raise ValueError("held request payload must remain stable until consumed")
        if control is not None and (not isinstance(control, cov.Trace) or control.control is not None
                                    or frame.reset or frame.payload != control.target.a.payload
                                    or (int(frame.request is not None), int(frame.ready)) !=
                                       (control.target.a.valid, control.target.d.ready)
                                    or frame.reports != tuple((r.valid, r.bits) for r in control.target.reports)):
            raise ValueError("control must match target input levels and payload")
        control_checks = self._checked_witness(control) if control is not None else ()
        with self._operation():
            return await self._observe_cycle(frame, readbacks, control, control_checks)

    async def probe_inactive(self, probe: InactiveA, *, clocked=False):
        """No A issuance: either a one-field COMB pair or one inactive write edge."""
        self._require_ready()
        if type(probe) is not InactiveA or type(clocked) is not bool:
            raise TypeError("probe requires InactiveA and a boolean clocked mode")
        if self._held is not None or self._frame.reset or probe.payload == probe.frame.payload:
            raise ValueError("probe requires a change on an empty reset-low link")
        if clocked:
            if not (probe.field == "opcode" and probe.value in (0, 1) and probe.ready):
                raise ValueError("clocked probe requires inactive ordinary write opcode and D.ready")
            with self._operation():
                return await self._observe_cycle(probe.frame, tuple(Slot), drive=probe)
        if probe.ready:
            raise ValueError("combinational probe requires D.ready=0")
        with self._operation():
            return await self._observe_no_edge(probe.frame, probe, probe.frame, readbacks=True)

    async def probe_raw(self, event: Event, *, select=Slot.ACCRUED):
        """Observe a single report rising before an edge, with no A offer or reset."""
        self._require_ready()
        if type(event) is not Event or self._held is not None or self._frame.reset or self._reported_last_edge:
            raise ValueError("raw probe requires a single report and quiet reset-low prehistory")
        baseline = Frame(select=select)
        changed = Frame(event=event, select=select)
        with self._operation():
            return await self._observe_no_edge(baseline, changed, changed, readbacks=True)

    def _expected(self, state, frame, drive):
        fields = state.expected(frame)
        if drive is not frame:
            op, size, source, _, mask, data = drive.payload
            fields.update({"a.opcode": (op, 15), "a.size": (size, 3), "a.source": (source, 31),
                           "a.mask": (mask, 255), "a.data": (data, (1 << 64) - 1),
                           "d.opcode": (int(op == 4), 15), "d.size": (size, 3), "d.source": (source, 31)})
        return fields

    async def _observe_no_edge(self, baseline, drive, intent, *, readbacks=False):
        low = self._monitor.half_tick()
        observed = []
        for frame, pins in ((baseline, baseline), (intent, drive)):
            self._driver.drive(pins)
            await CombStable()
            phase = cov.Phase.COMB if not observed else cov.Phase.NO_EDGE
            snap = self._monitor.capture(phase, self._epoch, self._edge, None, half_tick=low)
            checks, failure = self._checker.inspect(snap, self._expected(self._state, frame, pins),
                                                    (phase, self._epoch, self._edge, None))
            if failure is not None:
                self._failure = failure
                raise failure
            observed.append((snap, checks))
        (pre, before_checks), (post, after_checks) = observed
        history, known_history, history_checks = self._trace_history()
        known = self._state.known
        prior = self._observed_prior(pre)
        linked, failure = await self._read_slots(tuple(Slot) if readbacks else ())
        trace = cov.Trace(pre, post, history=history, prior=prior,
                          readbacks=tuple(snap for snap, _ in linked), value_known=known,
                          value_known_after=known, value_known_history=known_history)
        self._record(trace, history_checks + before_checks + after_checks +
                     tuple(c for _, checks in linked for c in checks), failure)
        self._history.extend((snap, known, checks) for snap, checks in linked)
        return trace

    async def _read_slots(self, slots):
        linked = []
        failure = None
        for slot in slots:
            snap, _, _, _, extra, failure = await self._clock_frame(Frame(Request(slot), ready=True), readback=True)
            if snap.phase is cov.Phase.READBACK:
                linked.append((snap, tuple(c for c in extra if c.snapshot is snap)))
            if failure is not None:
                break
        return linked, failure

    async def _observe_cycle(self, frame, readbacks, control=None, control_checks=(), *, drive=None):
        target, after, known, known_after, checks, failure = await self._clock_frame(frame, drive=drive)
        history = self._trace_history()
        linked = []
        if failure is None:
            reads, failure = await self._read_slots(readbacks)
            linked = [snap for snap, _ in reads]
            checks += tuple(c for _, extra in reads for c in extra)
        try:
            trace = cov.Trace(target, after, history=history[0],
                              prior=self._observed_prior(target), readbacks=tuple(linked), value_known=known,
                              value_known_after=known_after, value_known_history=history[1], control=control)
        except ValueError as invalid_trace:
            if failure is not None:
                self._failure = failure
                raise failure from invalid_trace
            raise
        self._record(trace, history[2] + checks + control_checks, failure)
        self._history.append((target, known, tuple(c for c in checks if c.snapshot is target)))
        for snap in linked:
            self._history.append((snap, known_after, tuple(c for c in checks if c.snapshot is snap)))
        return trace

    async def _clock_frame(self, frame, *, readback=False, drive=None):
        prior = self._state
        projected = prior.project(frame)
        pins = frame if drive is None else drive
        expected_pre = self._expected(prior, frame, pins)
        expected_post = self._expected(projected, frame, pins)
        expected_fire = frame.request is not None and frame.ready
        if self._held is not None:
            request, _ = self._held  # Public admission has verified the original payload.
        elif frame.request is not None:
            self._sequence += 1
            request = self._sequence
            self._checker.offer(request, self._epoch, frame.payload)
            self._held = (request, frame.request)
        else:
            request = None
        # Capture both half-cycle observations in this one consumer so that
        # A/D, the four reports and the IRQs share each sampling phase.
        low_tick = self._monitor.half_tick()
        self._driver.drive(pins)
        await CombStable()
        edge = self._edge + 1
        pre = self._monitor.capture(cov.Phase.E_MINUS, self._epoch, edge, request,
                                    half_tick=low_tick, readback=readback)
        await RisingEdge(self._clock)
        if self._monitor.half_tick() != low_tick + 1:
            raise RuntimeError("rising trigger did not advance exactly one native half-tick")
        self._edge = edge
        # READBACK qualifies a measured delivery for coverage, not a different
        # clock phase. A failed delivery must still reach the handshake checks.
        expected_phase = (cov.Phase.E_MINUS, cov.Phase.READBACK) if readback else cov.Phase.E_MINUS
        checks, failure = self._checker.inspect(pre, expected_pre,
                                                (expected_phase, self._epoch, edge, request), fire=expected_fire)
        if failure is not None:
            self._failure = failure  # Keep E- as first failure even if later awaits are cancelled.
        try:
            await CombStable()
            post = self._monitor.capture(cov.Phase.E_PLUS, self._epoch, edge, request, half_tick=low_tick + 1)
            extra, post_failure = self._checker.inspect(post, expected_post,
                                                        (cov.Phase.E_PLUS, self._epoch, edge, request))
            failure = failure or post_failure
            if failure is not None:
                self._failure = failure
            else:
                if expected_fire:  # Both measured deliveries have matched the plan.
                    self._held = None
                self._state = projected
            self._frame = frame
            self._reported_last_edge = frame.event is not None
            await self._fall(low_tick + 2)
        except Exception as later_error:
            if failure is not None:
                self._failure = failure
                raise failure from later_error
            raise
        return pre, post, prior.known, projected.known, checks + extra, failure

    async def reset_level(self, asserted: bool, *, select: Slot = Slot.CAUSE) -> cov.Trace:
        """Return a quiet COMB/NO_EDGE pair at the same physical half-tick."""
        self._require_ready()
        if self._held is not None:
            raise ValueError("reset cannot cancel a held request")
        baseline = Frame(reset=self._frame.reset, select=select)
        changed = Frame(reset=asserted, select=select)
        if asserted == baseline.reset:
            raise ValueError("reset_level requires a transition")
        with self._operation():
            return await self._observe_reset(baseline, changed)

    async def _observe_reset(self, baseline, changed):
        prior = self._state
        projected = prior.reset_defaults() if changed.reset else prior
        expected_pre = prior.expected(baseline)
        expected_post = projected.expected(changed)
        next_epoch = self._epoch + int(changed.reset)
        low_tick = self._monitor.half_tick()
        self._driver.drive(baseline)
        await CombStable()
        pre = self._monitor.capture(cov.Phase.COMB, self._epoch, self._edge, None, half_tick=low_tick)
        checks, failure = self._checker.inspect(pre, expected_pre, (cov.Phase.COMB, self._epoch, self._edge, None))
        if failure is not None:
            self._failure = failure
        try:
            self._driver.drive(changed)
            await CombStable()
            post = self._monitor.capture(cov.Phase.NO_EDGE, next_epoch, self._edge, None, half_tick=low_tick)
            extra, post_failure = self._checker.inspect(post, expected_post,
                                                        (cov.Phase.NO_EDGE, next_epoch, self._edge, None))
            failure = failure or post_failure
            if failure is not None:
                self._failure = failure
            history = self._trace_history()
            trace = cov.Trace(pre, post, history=history[0], value_known=prior.known,
                              value_known_after=projected.known, value_known_history=history[1])
        except Exception as later_error:
            if failure is not None:
                self._failure = failure
                raise failure from later_error
            raise
        self._epoch, self._frame = next_epoch, changed
        self._record(trace, history[2] + checks + extra, failure)
        self._state = projected
        if not changed.reset:
            # Resume classification needs both monitor snapshots captured at
            # the same native half-tick, before the first post-release edge.
            self._history.append((pre, prior.known, checks))
        self._history.append((post, projected.known, extra))
        return trace

    def _observed_prior(self, target):
        """Link only already-checked Gets in the contiguous quiet prehistory."""
        latest = {}
        edge = target.edge - int(target.edge_input)
        tick = target.half_tick - 2
        for snap, known, _ in reversed(self._history):
            # No stale read across a report, an active Put, a reset transition,
            # or a hole in the measured history. Even writes to other slots
            # are barriers; don't assume the DUT confined their side effects.
            if (not snap.edge_input or snap.epoch != target.epoch or snap.edge != edge
                    or snap.half_tick != tick or snap.reset or snap.raw
                    or (snap.a.valid and snap.operation != "read")):
                break
            edge -= 1
            tick -= 2
            if (snap.delivered and snap.a.size == 3 and snap.a.mask == 0xff
                    and snap.a.address in (0, 8, 16, 24, 32, 40)
                    and (snap.slot != "value" or known == 0x3f)):
                latest.setdefault(snap.slot, snap)
        return tuple(sorted(latest.values(), key=lambda snap: snap.tick))

    def _trace_history(self):
        return (tuple(x[0] for x in self._history), tuple((x[0].tick, x[1]) for x in self._history),
                tuple(c for snap, _, checks in self._history for c in checks if c.snapshot is snap))

    def _checked_witness(self, trace):
        entry = self._witnesses.get(trace.target.tick)
        if entry is None or entry[0] is not trace:
            raise ValueError("witness must be a checked trace from this execution")
        return entry[1]

    def _record(self, trace, comparisons, failure):
        # Reached samples are emitted once, even if an applicable comparison failed.
        if failure is not None:
            self._failure = failure
        control_tick = None if trace.control is None else trace.control.target.tick
        try:
            self._coverage.sample(trace, cov.Admission(ADMISSION, trace.target.tick, control_tick), comparisons)
        except Exception as coverage_error:
            if failure is not None:
                raise failure from coverage_error
            self._failure = coverage_error
            raise
        if failure is not None:
            raise failure
        self._witnesses[trace.target.tick] = trace, comparisons

    def close_window(self, trace, tail, *, target_uid, readbacks, checkpoints, budget=12):
        """Register an observed bounded window. Credit is granted only by finish."""
        self._require_ready()
        self._checked_witness(trace)
        if type(tail) is not tuple or len(tail) != 2:
            raise ValueError("closure requires two actual tail traces")
        for quiet in tail:
            self._checked_witness(quiet)
        if tuple(r.slot for r in trace.readbacks) != tuple(slot.name.lower() for slot in readbacks):
            raise ValueError("completion readback selection differs from the obligation")
        if not checkpoints or any(cp not in {p.checkpoint for p in cov.POINTS} for cp in checkpoints):
            raise ValueError("completion needs known checkpoints")
        s = trace.target
        if s.tick in self._pending_closures:
            raise ValueError("duplicate closure for one target")
        uids = require_window(trace, tuple(t.target for t in tail), target_uid=target_uid, budget=budget)
        if trace.control is not None:
            control_closures = self._pending_closures.get(trace.control.target.tick, ())
            if not set(checkpoints) <= {c.checkpoint for c in control_closures}:
                raise ValueError("matched control must have its own bounded closure for each checkpoint")
        start = s.edge + int(not s.edge_input)
        end = tail[-1].target.edge
        for ledger in (self._checker.accepted, self._checker.consumed):
            if tuple(uid for uid in ledger if start <= uid[1] <= end) != uids:
                raise CheckFailure("completion_ledger", s, detail="window A/D deliveries differ")
        witness = f"paired A/D={uids}, through edge={end}, two silent edges; budget={budget}"
        self._pending_closures[s.tick] = tuple(cov.Completion(cp, s.tick, witness) for cp in checkpoints)

    def progress(self) -> Progress:
        """Observe clock position and both real ledgers, without another sample or drive."""
        self._require_owner()
        entries = self._checker.offered.items()
        return Progress(
            epoch=self._epoch, edge=self._edge, half_tick=self._monitor.half_tick(),
            finished=self._finished,
            offered=tuple(Offer(epoch=item.epoch, request=seq, payload=item.payload)
                          for seq, item in entries),
            accepted=tuple(self._checker.accepted), consumed=tuple(self._checker.consumed),
            outstanding=tuple(seq for seq, item in entries
                              if item.accepted is None or item.accepted != item.consumed),
        )

    def finish(self) -> Progress:
        """Settle on the existing evidence only; no drain, reset, or extra edges."""
        self._require_owner()
        if self._failure is not None:
            raise self._failure
        self._checker.require_settled()
        if not self._finished:
            for tick, completions in self._pending_closures.items():
                self._coverage.close(self._witnesses[tick][0], completions)
                print(f"settled target sample {tick}: {completions[0].witness}; outstanding=0")
        self._finished = True
        return self.progress()

    def coverage_status(self):
        return self._coverage.status()

    def _require_owner(self):
        if self._owner is None:
            raise RuntimeError("transaction API requires an active env.run")
        if current_task() is not self._owner or self._busy:
            raise RuntimeError("parallel or reentrant transaction API calls are not supported")

    def _require_ready(self):
        self._require_owner()
        if self._failure is not None:
            raise self._failure
        if self._finished:
            raise RuntimeError("transaction API has already finished")

    @contextmanager
    def _operation(self):
        self._busy = True
        try:
            yield
        except BaseException as error:
            # After admission the DUT/clock may already have changed. Do not
            # resume or allow a caught monitor/checker/cancellation error to pass.
            if self._failure is not None and self._failure is not error:
                raise self._failure from error
            self._failure = error
            raise
        finally:
            self._busy = False
