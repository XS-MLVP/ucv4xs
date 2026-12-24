"""Transaction environment for the real IssueQueueVstd native DUT.

One :class:`toffee.Execution` owns the XComm clock backend, the single input
driver and the deterministic output monitor. The environment is the only place
that advances the clock, so scenarios never call ``Step`` or poll raw pins.

Lifecycle of one basic transaction is explicit:

* :meth:`request` builds and validates a :class:`transactions.Request`; it does
  not touch pins yet.
* :meth:`accept` drives that request for exactly one edge and returns an
  :class:`transactions.Acceptance` (accepted flag, tick and immutable snapshot).
* :meth:`response` drives the execution-side is0/is1 response and records the
  following snapshot.
* :meth:`finish` only verifies the accumulated obligations; it never invents a
  response, reset or extra cycle to clear debt.

Every advance captures one coherent issue/capacity snapshot. Expected values
come from the caller's producer history or the fixed spec answer in
:mod:`checker`, never from the captured output.
"""

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueVstd = _ucv_load_dut_class('iq_vstd')

from toffee import ClockCycles, Execution, RisingEdge, XCommClockBackend

from suites.backend.vec_region.testbenches.iq_vstd.checker import IssueChecker
from suites.backend.vec_region.testbenches.iq_vstd.coverage import (
    COVERAGE_TARGETS,
    FORMAL_COVERAGE_TARGETS,
    register_checkpoint_samples,
    sample_checkpoint,
)
from suites.backend.vec_region.testbenches.iq_vstd.transactions import (
    Acceptance,
    FlushRequest,
    IssueView,
    Observation,
    Request,
    Response,
    TransactionError,
    Uop,
    Wakeup,
)

from .bundle import BundleError, IssueQueueVstdBundle, build_bundle  # noqa: F401
from .driver import IssueQueueDriver
from .monitor import IssueQueueMonitor


class IssueQueueVstdEnv:
    """Bind the real native DUT and expose the transactional environment."""

    def __init__(self, dut):
        self.dut = dut
        # The generated wrapper only toggles a pin that is explicitly attached
        # to its XClock. Without this, only asynchronous reset/combinational
        # logic would react and no synchronous state would ever advance.
        dut.InitClock("clock")
        self.clock = dut.GetXClock()
        self.bundle = build_bundle(dut)
        self.backend = XCommClockBackend(dut)
        self.driver = IssueQueueDriver(self.bundle, clock=self.clock)
        self.monitor = IssueQueueMonitor()
        self.checker = IssueChecker()
        formal = {
            name: COVERAGE_TARGETS[name]["group"].instantiate(
                "%s.functional" % name
            )
            for name in FORMAL_COVERAGE_TARGETS
        }
        auxiliary = {
            name: target["group"].instantiate("%s.audit" % name, capture=False)
            for name, target in COVERAGE_TARGETS.items()
            if target["kind"] == "auxiliary"
        }
        self.coverage_groups = {**formal, **auxiliary}
        self.coverage_registry = register_checkpoint_samples(self.coverage_groups)
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        self._entered = False
        self._reset_level = 0
        self._flush_active = False
        self._tick = 0

    async def __aenter__(self):
        if self._entered:
            raise RuntimeError("environment is already entered")
        await self.execution.__aenter__()
        self._entered = True
        try:
            self.driver.idle()
            await self.reset()
        except BaseException:
            await self.execution.__aexit__(None, None, None)
            self._entered = False
            raise
        return self

    async def __aexit__(self, exc_type=None, exc=None, traceback=None):
        self._entered = False
        await self.execution.__aexit__(exc_type, exc, traceback)

    def _capture(self, event):
        return Observation(
            tick=int(event.tick),
            issue=IssueView(self.bundle.snapshot("issue")),
            capacity=int(self.bundle.snapshot("capacity")["canAccept"]),
            event=event,
        )

    async def step(self, cycles=1):
        """Advance the only clock path and record one coherent snapshot."""

        if cycles == 1:
            event = await RisingEdge(self.clock)
        else:
            event = await ClockCycles(self.clock, cycles)
        observation = self._capture(event)
        self._tick = observation.tick
        self.monitor.record(event, observation)
        return observation

    async def reset(self, cycles=2):
        self.driver.idle()
        self._reset_level = 1
        self.driver.set_reset(1)
        await self.step(cycles)
        self.driver.set_reset(0)
        self._reset_level = 0
        return await self.step(1)

    def assert_reset(self):
        """Assert the asynchronous reset without advancing the clock."""

        self._reset_level = 1
        self.driver.set_reset(1)

    def release_reset(self):
        """Release the asynchronous reset without advancing the clock."""

        self._reset_level = 0
        self.driver.set_reset(0)

    def set_wakeup(self, wakeup):
        """Drive a wakeup channel without consuming a clock edge."""

        wakeup = self._coerce_wakeup(wakeup)
        channel = "wakeup_%s_%d" % (wakeup.kind, wakeup.index)
        self.driver.apply({channel: wakeup.fields()})
        return channel

    def clear_wakeup(self, wakeup):
        """Drop a previously driven wakeup channel."""

        wakeup = wakeup if isinstance(wakeup, Wakeup) else self._coerce_wakeup(wakeup)
        self.driver.clear_wakeup(wakeup.kind, wakeup.index)

    async def response_with_flush(self, response, flush):
        """Drive one response and one flush on the same edge."""

        response = self._coerce_response(response)
        flush = self._coerce_flush(flush)
        self.driver.apply({"resp": response.fields(), "flush": flush.fields()})
        self._flush_active = True
        try:
            observation = await self.step(1)
        finally:
            self._flush_active = False
            self.driver.clear_response()
            self.driver.clear_flush()
        return observation

    async def enqueue_with_flush(self, requests, flush):
        """Drive one or two enqueue ports plus a flush on the same edge."""

        flush = self._coerce_flush(flush)
        command = {"flush": flush.fields()}
        for request in requests:
            if not isinstance(request, Request):
                raise TypeError(
                    "enqueue_with_flush expects env.request() objects"
                )
            command["enq%d" % request.port] = request.fields()
        self.driver.apply(command)
        self._flush_active = True
        try:
            observation = await self.step(1)
        finally:
            self._flush_active = False
            for request in requests:
                self.driver.clear_enq(request.port)
            self.driver.clear_flush()
        return observation

    async def idle(self, cycles=1):
        self.driver.idle()
        return await self.step(cycles)

    @staticmethod
    def _coerce_uop(uop):
        if isinstance(uop, dict):
            return Uop.from_fields(uop, require_all=True)
        if isinstance(uop, Uop):
            return uop.validate()
        raise TypeError("enqueue payload must be a Uop or a full field mapping")

    @staticmethod
    def _coerce_flush(request):
        if isinstance(request, dict):
            return FlushRequest.from_fields(request, require_all=True)
        if isinstance(request, FlushRequest):
            return request.validate()
        raise TypeError("flush expects a FlushRequest or a full field mapping")

    @staticmethod
    def _coerce_response(response):
        if isinstance(response, dict):
            return Response.from_fields(response, require_all=True)
        if isinstance(response, Response):
            return response.validate()
        raise TypeError("response expects a Response or a full field mapping")

    @staticmethod
    def _coerce_wakeup(wakeup):
        if isinstance(wakeup, dict):
            return Wakeup.from_fields(wakeup, require_all=True)
        if isinstance(wakeup, Wakeup):
            return wakeup.validate()
        raise TypeError("wakeup expects a Wakeup or a full field mapping")

    def request(self, port, uop):
        """Build a validated enqueue request without touching any pin."""

        if port not in (0, 1):
            raise TransactionError("enqueue port must be 0 or 1, got %r" % port)
        return Request(port=port, uop=self._coerce_uop(uop))

    async def accept(self, request):
        """Drive one request through one rising edge and report acceptance."""

        if not isinstance(request, Request):
            raise TypeError("accept expects a Request built by env.request()")
        channel = "enq%d" % request.port
        self.driver.apply({channel: request.fields()})
        try:
            observation = await self.step(1)
        finally:
            self.driver.clear_enq(request.port)
        accepted = bool(int(request.valid)) and not self._reset_level and not self._flush_active
        return Acceptance(
            tick=observation.tick,
            port=request.port,
            uop=request.uop,
            accepted=accepted,
            observation=observation,
        )

    async def offer(self, port, uop):
        """Convenience request+accept for one enqueue port."""

        return await self.accept(self.request(port, uop))

    async def offer_dual(self, uop0, uop1):
        """Drive both enqueue ports on the same edge; port0 is accepted first."""

        request0 = self.request(0, uop0)
        request1 = self.request(1, uop1)
        self.driver.apply(
            {"enq0": request0.fields(), "enq1": request1.fields()}
        )
        try:
            observation = await self.step(1)
        finally:
            self.driver.clear_enq(0)
            self.driver.clear_enq(1)
        accepted = not self._reset_level and not self._flush_active
        return (
            Acceptance(observation.tick, 0, request0.uop, accepted, observation),
            Acceptance(observation.tick, 1, request1.uop, accepted, observation),
        )

    async def flush(self, request):
        request = self._coerce_flush(request)
        self.driver.apply({"flush": request.fields()})
        self._flush_active = True
        try:
            observation = await self.step(1)
        finally:
            self._flush_active = False
            self.driver.clear_flush()
        return observation

    async def response(self, response):
        """Apply the execution-side response and record the following snapshot."""

        response = self._coerce_response(response)
        self.driver.apply({"resp": response.fields()})
        try:
            observation = await self.step(1)
        finally:
            self.driver.clear_response()
        return observation

    async def respond(self, response):
        """Backward-compatible alias of :meth:`response`."""

        return await self.response(response)

    async def response_window(self, response, cycles=2):
        """Hold a response across a bounded window and return each snapshot.

        The execution-side response is a level input: a real consumer asserts
        success/fail for the cycle in which the issued timer matches. Holding
        the level for a small bounded window keeps the legal timer-0/timer-1
        window observable without polling for an expected value.
        """

        response = self._coerce_response(response)
        self.driver.apply({"resp": response.fields()})
        observations = []
        try:
            for _ in range(cycles):
                observations.append(await self.step(1))
        finally:
            self.driver.clear_response()
        return observations

    async def wakeup(self, wakeup):
        wakeup = self._coerce_wakeup(wakeup)
        channel = "wakeup_%s_%d" % (wakeup.kind, wakeup.index)
        self.driver.apply({channel: wakeup.fields()})
        try:
            observation = await self.step(1)
        finally:
            self.driver.clear_wakeup(wakeup.kind, wakeup.index)
        return observation

    async def wait_issue(self, timeout_cycles=20):
        for _ in range(timeout_cycles):
            observation = await self.step(1)
            if observation.issue.valid:
                return observation
        raise AssertionError(
            "no issue.valid within %d cycles" % timeout_cycles
        )

    def check_issued(self, uop, observation):
        self.checker.check_issue_uop(uop, observation)

    def check_capacity(self, expected, observation):
        self.checker.check_capacity_value(expected, observation)

    def check_empty_queue(self, observation):
        self.checker.check_empty_queue(observation)

    def sample_coverage(self, checkpoint, observation):
        """Sample one formal group after its assertion has compared the event."""

        event = dict(observation)
        defaults = {
            "C-WAKEUP-BYPASS": {"no_match_hold_case": 0, "is_vector": 0},
            "C-RESP-SUCCESS": {"mismatch_case": 0},
            "C-RESP-FAIL": {"replay_observed": 0},
            "C-RESET": {"stale_response": 0},
            "C-FULL": {"below_two": 0},
        }
        for key, value in defaults.get(checkpoint, {}).items():
            event.setdefault(key, value)
        return sample_checkpoint(self.coverage_registry, checkpoint, event)

    async def finish(self, timeout_cycles=0, observe_cycles=0):
        if timeout_cycles:
            await self.step(timeout_cycles)
        if observe_cycles:
            await self.step(observe_cycles)
        self.checker.assert_no_failures()
        return self.checker.statuses

    def finish_native(self):
        self.dut.Finish()


__all__ = [
    "BundleError",
    "IssueQueueVstdBundle",
    "IssueQueueVstdEnv",
    "build_bundle",
]
