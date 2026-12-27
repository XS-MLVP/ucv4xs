"""Transaction agent: drive one complete input set, sample one complete edge.

RequestArb has simultaneous multi-source acceptance, zero-latency Sink
handoff, old MSHR handoff and independent valid-only side effects. A standalone
ready/valid Driver per channel would miss held/completed cross-channel events.
This agent therefore uses one protocol-specific driver/monitor and Toffee
Execution for clock scheduling, with one Scoreboard-based consumer.
"""

import sys
from collections.abc import Hashable, Mapping
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from types import MappingProxyType

from toffee import Agent, CombStable, Execution, FallingEdge, XCommClockBackend

from suites.cache.l2.testbenches.request_arb.checker import RequestArbChecker
from suites.cache.l2.testbenches.request_arb.coverage import CycleObservation, FeedbackPair, RequestArbCoverage, addresses, fire, payload
from suites.cache.l2.testbenches.request_arb.transactions import ExpectedCycle, ExpectedSidebands, Feedback, Task
from .bundle import SOURCE_PREFIX


class _IndexedNativeResult:
    """Keep the native hit vector alive while reading it by index."""

    def __init__(self, result):
        self._result = result

    @property
    def hits(self):
        hits = self._result.hits
        for index in range(len(hits)):
            yield hits[index]

    def __getattr__(self, name):
        return getattr(self._result, name)


class _RequestArbClockBackend(XCommClockBackend):
    """Avoid the generated DUT wrapper's incompatible SWIG iterator."""

    def _convert_native_result(self, native_result):
        return super()._convert_native_result(_IndexedNativeResult(native_result))


@dataclass(frozen=True)
class CycleResult(CycleObservation):
    """Logical event data from a checked edge, with snapshots for diagnostics.

    `uids` records the presented sources, including requests still waiting.
    `accepted` records only non-reset handshakes. Response and hint UIDs are
    associations established by the checker using the stimulus identity ledger.
    """

    accepted: Mapping[str, Hashable]
    response: Task | None
    mshr_hint: Task | None
    sink_c_hint: Task | None

    def source_ready(self, source: str, *, after_edge: bool = False) -> bool:
        snapshot = self.post if after_edge else self.pre
        return bool(snapshot[SOURCE_PREFIX[source] + "_ready"])

    def status_addresses(self, *, after_edge: bool = False) -> tuple[tuple[int, int], ...]:
        return addresses(self.post if after_edge else self.pre)

    def offered_task(self, source: str) -> Task | None:
        return _sampled_task(self.pre, SOURCE_PREFIX[source], self.uids.get(source))

    @property
    def directory_fire(self) -> bool:
        return fire(self.pre, "io_dirRead_s1")

    @property
    def refill_id(self) -> int | None:
        return (self.post["io_refillBufRead_s2_bits_id"]
                if self.post["io_refillBufRead_s2_valid"] else None)

    @property
    def release_id(self) -> int | None:
        return (self.post["io_releaseBufRead_s2_bits_id"]
                if self.post["io_releaseBufRead_s2_valid"] else None)


def _sampled_task(snapshot: Mapping[str, int], prefix: str, uid: Hashable | None) -> Task | None:
    if snapshot[prefix + "_valid"]:
        return Task(uid, payload(snapshot, prefix))
    return None


class RequestArbAgent:
    def __init__(self, dut, bundle, driver, monitor, post_edge, *, capture=True):
        self._clock = dut.clock
        self._lifecycle = self._run(dut, bundle)
        self._driver = driver
        self._monitor = monitor
        self._post_edge = post_edge
        self.checker = RequestArbChecker()
        self.coverage = RequestArbCoverage(capture=capture)
        self._cycle = 0
        self._reset = False
        self._finished = False
        self._sampling = False

    @asynccontextmanager
    async def _run(self, dut, bundle):
        if self._clock.U():
            raise RuntimeError("RequestArb Execution must start at a low clock phase")
        backend = _RequestArbClockBackend(dut.GetXClock())
        try:
            bundle.claim(backend, ("clock",))
            async with Execution(backend, agents=[Agent("request_arb", monitors={"post": self._post_edge})]):
                yield self
        finally:
            active_error = sys.exception()
            try:
                backend.close()
            except Exception as close_error:
                if active_error is None:
                    raise
                active_error.add_note(f"RequestArb backend close also failed: {close_error!r}")

    async def __aenter__(self):
        return await self._lifecycle.__aenter__()

    async def __aexit__(self, exc_type, exc, traceback):
        return await self._lifecycle.__aexit__(exc_type, exc, traceback)

    def _require_ready(self) -> None:
        if self._finished:
            raise RuntimeError("agent already finished")
        if self._sampling:
            raise RuntimeError("RequestArb operation already sampling an edge or reset")

    @contextmanager
    def _sample(self):
        self._require_ready()
        if self._clock.U():
            raise RuntimeError("RequestArb sampling must begin at a low clock phase")
        self._sampling = True
        try:
            yield
        finally:
            self._sampling = False

    def offer(self, source: str, task: Task) -> None:
        """Queue a complete task for presentation on the next driven edge."""
        self._require_ready()
        if not isinstance(source, str):
            raise TypeError("offer source requires a name")
        if not isinstance(task, Task):
            raise TypeError("offer requires a Task")
        # Validate UID before the driver takes ownership of the source slot.
        if task.uid in self.checker.offered:
            raise ValueError(f"UID already presented: {task.uid!r}")
        self._driver.present(source, task)
        self.checker.offer(source, task)

    def feedback(self, levels: Feedback) -> None:
        """Set a complete feedback value for the next driven observation."""
        self._require_ready()
        if not isinstance(levels, Feedback):
            raise TypeError("feedback requires Feedback")
        self._driver.feedback = levels

    async def edge(self, expected: ExpectedCycle) -> CycleResult:
        """Check the first local response snapshot at this edge's declared phase."""
        if not isinstance(expected, ExpectedCycle):
            raise TypeError("edge requires an ExpectedCycle")
        with self._sample():
            self._driver.apply(reset=self._reset)
            await CombStable()
            pre = self._monitor.capture()
            transfer = await self._post_edge.recv()
            if transfer.event is None:
                raise RuntimeError("RequestArb rising-edge snapshot is missing its trigger event")
            self._cycle += 1
            post = transfer.value
            observation = self._monitor.cycle(self._cycle, pre, post, self._driver.offers)
            accepted = self.checker.consume(observation, expected)
            self.coverage.consume(observation)
            self._driver.retire(accepted)
            await FallingEdge(self._clock)

        accepted_uids = MappingProxyType({source: observation.uids[source] for source in accepted})
        return CycleResult(
            cycle=observation.cycle,
            pre=pre,
            post=post,
            uids=observation.uids,
            accepted=accepted_uids,
            response=_sampled_task(post, "io_taskToPipe_s2", expected.emitted),
            mshr_hint=_sampled_task(pre, "io_mshrHintQInfo", expected.emitted),
            sink_c_hint=_sampled_task(pre, "io_sinkCHintQInfo", accepted_uids.get("C")),
        )

    async def reset(self):
        """Assert high asynchronously, observe clear before any live rising edge."""
        with self._sample():
            await CombStable()
            before = self._monitor.capture()
            self._reset = True
            self._driver.apply(reset=True)
            await CombStable()
            observation = self._monitor.reset(before)
            self.checker.reset(observation)
            self.coverage.consume(observation)
            self._driver.cancel()
            return observation

    async def release_reset(self) -> None:
        with self._sample():
            if not self._reset:
                raise RuntimeError("local reset is not asserted")
            self.checker.cancel_all()
            self._driver.cancel()
            self._reset = False
            self._driver.apply(reset=False)
            await CombStable()

    async def idle(self, cycles: int) -> None:
        self._require_ready()
        if not isinstance(cycles, int) or isinstance(cycles, bool):
            raise TypeError("idle cycles requires an integer")
        if cycles < 0 or self._driver.offers:
            raise ValueError("idle requires nonnegative cycles and no outstanding offers")
        for _ in range(cycles):
            await self.edge(ExpectedCycle(directory_fire=False, sidebands=ExpectedSidebands(False, None)))

    def compare_feedback_pair(self, baseline, changed, *, equivalent):
        pair = FeedbackPair(baseline, changed)
        self.checker.feedback_pair(pair, equivalent=equivalent)
        self.coverage.consume(pair)

    async def finish(self, *, observe_cycles: int = 1) -> None:
        """Require all UIDs settled now, then check exactly observe_cycles idle edges."""
        self._require_ready()
        self.checker.finish()
        await self.idle(observe_cycles)
        self.checker.finish()
        self._finished = True
