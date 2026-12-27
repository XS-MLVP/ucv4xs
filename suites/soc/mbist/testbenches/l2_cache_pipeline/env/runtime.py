"""One native Toffee Execution, one stable snapshot stream, seven drive claims."""

import asyncio
from contextlib import asynccontextmanager
from dataclasses import replace
from types import SimpleNamespace

from toffee import (
    Agent,
    CombStable,
    Execution,
    FallingEdge,
    RisingEdge,
    SamplingMonitor,
    XCommClockBackend,
    XPhase,
)

from . import DriveGroup, PORT_FIELDS, bind_ports
from .checker import Boundary, CompletionError, Levels, LocalRise, PhaseChecker
from .transactions import (
    Command,
    CoverageObserver,
    Expectation,
    Feedback,
    IDLE,
    Snapshot,
    command_levels,
    feedback_levels,
    level,
    validate_single_request,
)


class _NativeBackend(XCommClockBackend):
    def _convert_native_result(self, native):
        # Current generated DUT/SDK combination aborts in SwigPyIterator.__next__.
        # Use the vector's indexed API, preserving native hits, phase and barrier.
        hits = native.hits
        return super()._convert_native_result(
            SimpleNamespace(
                advanced_ticks=native.advanced_ticks,
                stopped_phase=native.stopped_phase,
                stop_reason=native.stop_reason,
                IsPhaseBarrier=native.IsPhaseBarrier,
                hits=tuple(hits[i] for i in range(len(hits))),
            )
        )


def _decode(sample):
    def group(name):
        values = {}
        for key, field in PORT_FIELDS[name].items():
            leaf = sample[name][key]
            if leaf.x_mask or leaf.width != field.width:
                raise ValueError(
                    f"{field.port}: unknown sample or unexpected width: {leaf!r}"
                )
            values[key] = leaf.value
        return values

    timing = group("timing")
    up = group("upstream")
    ack, data = up.pop("ack"), up.pop("outdata")
    lanes, acks, returns = [], [], []
    for i in range(5):
        lane = group(f"lane{i}")
        acks.append(lane.pop("ack"))
        returns.append(lane.pop("outdata"))
        lanes.append(Command(**lane))
    snap = Snapshot(
        **timing,
        incoming=Command(**up),
        lanes=tuple(lanes),
        feedback_ack=tuple(acks),
        feedback_data=tuple(returns),
        ack=ack,
        data=data,
    )
    snap.validate()
    return snap


_STARTUP_INGRESS = (
    "arrayReg",
    "reqReg",
    "allReg",
    "wenReg",
    "beReg",
    "addrReg",
    "dataInReg",
    "renReg",
    "addrRdReg",
)


def _bind_startup_ingress(dut):
    names = dut.GetInternalSignalList()
    pins = []
    for register in _STARTUP_INGRESS:
        matches = [name for name in names if name.rsplit(".", 1)[-1] == register]
        if len(matches) != 1:
            raise RuntimeError(
                f"startup native binding for {register}: {matches}"
            )
        pin = dut.GetInternalSignal(matches[0])
        if pin is None:
            raise RuntimeError(
                f"startup native binding unavailable: {matches[0]}"
            )
        pins.append(pin)
    return tuple(pins)


class L2CacheAgent:
    """Scenario API for a port cut with no response-valid/ready/identity wire.

    The owning task makes explicit interedge and single-edge requests. The edge
    wait ends at the native stable barrier; the monitor captures in the next
    combinational delta of that *same tick*, with no intervening drive or edge.
    Passive comb subscriptions do not advance clock while the scenario is idle.
    """

    def __init__(
        self,
        ports,
        backend,
        *,
        capture,
        startup_reset=None,
        ingress_pins=(),
    ):
        self._clock = ports["timing"]["clock"]
        self._backend = backend

        def sample(_):
            return _decode(ports.sample()), tuple(
                pin.value for pin in ingress_pins
            ) or None

        self._tap = SamplingMonitor(
            CombStable(), capture=sample, delivery="lossless", capacity=4
        )
        self._reset = DriveGroup(ports, "timing", owner="reset-driver")
        self._command = DriveGroup(ports, "upstream", owner="command-driver")
        self._feedback = tuple(
            DriveGroup(ports, f"lane{i}", owner=f"feedback-driver[{i}]")
            for i in range(5)
        )
        observer = CoverageObserver(capture=capture)
        self._checker = PhaseChecker(observer)
        # Execution coverage= is for signal-bound groups. These groups are
        # transaction-sampled exclusively by the observer after comparison.
        self._execution = Execution(
            backend,
            agents=[Agent("timing", driver=self._reset, monitors={"tap": self._tap}),
                    Agent("command", driver=self._command),
                    *(Agent(f"feedback_{i}", driver=driver) for i, driver in enumerate(self._feedback))],
        )
        self._startup_reset = startup_reset
        self._levels = Levels(
            0, startup_reset or 0, IDLE, (Feedback(0, 0),) * 5
        )
        self._boundary = None
        self._last_expect = None
        self._uid = 0
        self._owner = None
        self._error = None

    @asynccontextmanager
    async def _session(self, startup_expect):
        primary = None
        try:
            async with self._execution:
                self._owner = asyncio.current_task()
                try:
                    await self._sample("baseline", startup_expect)
                    yield self
                    self.finish()
                except BaseException as exc:
                    primary = exc
                    raise
                finally:
                    self._owner = None
        except BaseException as exc:
            if primary is not None and exc is not primary:
                raise BaseExceptionGroup(
                    "environment failure and Execution teardown failure",
                    [primary, exc],
                ) from None
            raise

    def _require_owner(self):
        if self._owner is None or self._owner is not asyncio.current_task():
            raise RuntimeError(
                "agent boundary operations require the owning scenario task"
            )
        if self._error is not None:
            raise self._error

    @staticmethod
    def _expect(expect):
        if not isinstance(expect, Expectation):
            raise TypeError("provide a typed independent Expectation")
        return expect

    async def _sample(self, phase, expect, *, edge=None, uid=None):
        """One requested stable boundary; never wait for a matching payload."""
        previous = self._boundary
        try:
            async with asyncio.timeout(2):
                start = self._backend.tick
                if edge is not None:
                    event = await edge
                    target = (
                        XPhase.RISING_STABLE
                        if phase == "rise"
                        else XPhase.FALLING_STABLE
                    )
                    if event.phase is not target or event.tick != start + 1:
                        raise CompletionError(
                            f"{phase} uid={uid}: expected {target} at tick "
                            f"{start + 1}, got {event}"
                        )
                tick = start if edge is None else event.tick
                comb = await CombStable()
                transfer = await self._tap.recv()
                actual_event = transfer.event
                if (
                    actual_event.phase is not XPhase.COMB_STABLE
                    or comb.phase is not XPhase.COMB_STABLE
                    or actual_event.tick != tick
                    or comb.tick != tick
                    or self._backend.tick != tick
                    or actual_event.delta != comb.delta
                ):
                    raise CompletionError(
                        f"{phase} uid={uid}: missing or stale first snapshot "
                        f"at tick {tick}"
                    )
                snap, ingress = transfer.value
                if previous is not None:
                    delta = (
                        snap.clock - previous.snapshot.clock,
                        snap.reset - previous.snapshot.reset,
                    )
                    wanted = {
                        "rise": (1, 0),
                        "fall": (-1, 0),
                        "assert": (0, 1),
                        "release": (0, -1),
                        "interedge": (0, 0),
                        "initial-low": (0, 0),
                    }[phase]
                    if delta != wanted:
                        raise CompletionError(
                            f"{phase} uid={uid}: actual clock/reset transition "
                            f"{delta}, expected {wanted}"
                        )
                boundary = Boundary(
                    0 if previous is None else previous.sequence + 1,
                    uid,
                    tick,
                    phase,
                    snap,
                    ingress,
                )
                self._checker.consume(actual_event, boundary, self._levels, expect)
        except TimeoutError as exc:
            error = CompletionError(
                f"{phase} uid={uid}: stable monitor did not deliver within "
                "the watchdog"
            )
            self._error = error
            self._checker.invalidate()
            raise error from exc
        except BaseException as exc:
            self._error = exc
            self._checker.invalidate()
            raise
        self._boundary = boundary
        self._last_expect = expect
        return boundary

    def startup_boundary(self):
        """Return the first stable monitor sample before any scenario drives."""
        self._require_owner()
        if self._startup_reset is None or self._boundary.sequence != 0:
            raise CompletionError(
                "startup boundary requires an unadvanced startup session"
            )
        return self._boundary

    async def settle(self, expect, *, command=None, feedback=None):
        """Observe stable pins at the current clock, optionally after new peers."""
        self._require_owner()
        self._expect(expect)
        cmd = command_levels(command) if command is not None else None
        fb = tuple(feedback_levels(feedback)) if feedback is not None else None
        if cmd is not None:
            await self._command.send(cmd)
            self._levels = replace(self._levels, incoming=command)
        if fb is not None:
            for driver, values in zip(self._feedback, fb, strict=True):
                await driver.send(values)
            self._levels = replace(self._levels, feedback=feedback)
        return await self._sample("interedge", expect)

    async def sample_single_request(
        self,
        command: Command,
        *,
        feedback: tuple[Feedback, ...],
        before: Expectation,
        after: Expectation,
    ) -> tuple[Boundary, Boundary]:
        """Drive one local single-target request and compare its first rising sample.

        Return the settled pre-edge cut and the compared post-edge cut. The
        post-edge UID identifies a checked local observation. Target acceptance
        and upstream response consumption require separate system evidence.
        """
        self._require_owner()
        validate_single_request(command)
        self._expect(before)
        self._expect(after)
        if after.outputs.data is None:
            raise ValueError("single request requires a full post-edge expectation")
        if self._levels.clock or self._levels.reset:
            raise ValueError("single request requires clock and reset low")
        self._checker.finish()  # Verify no pending local rise before driving.
        if feedback is None:
            raise TypeError("single request requires explicit five-lane feedback")
        offered = await self.settle(
            before, command=command, feedback=feedback
        )
        sampled = await self.rise(after)
        return offered, sampled

    async def reset(self, asserted, expect):
        """Assert/release reset alone. This does not cancel any MBIST transaction."""
        self._require_owner()
        self._expect(expect)
        level(asserted, 1, "reset")
        if self._levels.reset == asserted:
            raise ValueError(
                "reset boundary requires a change; use settle for stable observation"
            )
        await self._reset.send({"reset": asserted})
        self._levels = replace(self._levels, reset=asserted)
        return await self._sample("assert" if asserted else "release", expect)

    def offer_rise(self, expect):
        """Schedule the expected first rising sample of the current settled levels."""
        self._require_owner()
        self._expect(expect)
        if self._levels.clock:
            raise ValueError("sample fall before offering another rise")
        uid = self._uid + 1
        self._checker.offer(
            LocalRise(uid, replace(self._levels, clock=1), expect)
        )
        self._uid = uid
        return uid

    def cancel_rise(self, uid):
        """Withdraw an environment-only observation plan, not pin levels or hardware work."""
        self._require_owner()
        self._checker.cancel(uid)

    async def sample_rise(self, uid):
        self._require_owner()
        plan = self._checker.pending(uid)
        if plan.levels != replace(self._levels, clock=1):
            raise CompletionError(
                f"local rise uid={uid}: offered levels changed before sampling"
            )
        if self._backend.tick == 0:
            # With the fixture's low clock the first native falling barrier is
            # a low-to-low tick. Consume it without crediting a physical fall.
            expect = self._last_expect
            if expect is not None:
                expect = replace(expect, checked=frozenset())
            await self._sample(
                "initial-low", expect, edge=FallingEdge(self._clock)
            )
        self._levels = plan.levels
        return await self._sample(
            "rise",
            plan.expect,
            edge=RisingEdge(self._clock),
            uid=uid,
        )

    async def rise(self, expect):
        return await self.sample_rise(self.offer_rise(expect))

    async def fall(self, expect):
        self._require_owner()
        self._expect(expect)
        if not self._levels.clock:
            raise ValueError("fall requires a sampled high clock")
        self._levels = replace(self._levels, clock=0)
        return await self._sample(
            "fall", expect, edge=FallingEdge(self._clock)
        )

    def finish(self):
        """No hidden stepping, reset, feedback or clearing of outstanding plans."""
        self._require_owner()
        self._checker.finish()


@asynccontextmanager
async def _open_env_session(
    dut,
    *,
    capture=True,
    startup_reset=None,
    startup_expect=None,
):
    """Acquire the existing native DUT once per case; close before DUT finalizer."""
    ports = bind_ports(dut)
    ingress_pins = (
        _bind_startup_ingress(dut) if startup_reset is not None else ()
    )
    backend = _NativeBackend(dut.GetXClock())
    primary = None
    try:
        agent = L2CacheAgent(
            ports,
            backend,
            capture=capture,
            startup_reset=startup_reset,
            ingress_pins=ingress_pins,
        )
        async with agent._session(startup_expect):
            yield agent
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            backend.close()
        except BaseException as exc:
            if primary is not None and exc is not primary:
                raise BaseExceptionGroup(
                    "environment failure and native backend close failure",
                    [primary, exc],
                ) from None
            raise


class L2CacheEnvironment:
    """Single-use async environment entry with explicit lifecycle methods."""

    def __init__(
        self,
        dut,
        *,
        capture=True,
        startup_reset=None,
        startup_expect=None,
    ):
        self._context = _open_env_session(
            dut,
            capture=capture,
            startup_reset=startup_reset,
            startup_expect=startup_expect,
        )
        self._entered = False

    async def __aenter__(self):
        if self._entered:
            raise RuntimeError("environment session cannot be entered twice")
        self._entered = True
        return await self._context.__aenter__()

    async def __aexit__(self, exc_type, exc, traceback):
        if not self._entered:
            raise RuntimeError("environment session was not entered")
        return await self._context.__aexit__(exc_type, exc, traceback)


def open_env(
    dut,
    *,
    capture=True,
    startup_reset=None,
    startup_expect=None,
):
    """Return a single-use async context manager for the registered DUT."""
    return L2CacheEnvironment(
        dut,
        capture=capture,
        startup_reset=startup_reset,
        startup_expect=startup_expect,
    )
