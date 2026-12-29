"""Public one-edge transaction API for the RequestBuffer leaf."""

from dataclasses import fields

from suites.cache.l2.testbenches.request_buffer.checker import Ledger
from suites.cache.l2.testbenches.request_buffer.coverage import EdgeObservation, RequestBufferCoverage
from suites.cache.l2.testbenches.request_buffer.transactions import Expect, Request, Response, UID, Window
from .bundle import RequestBufferBundle
from .driver import WindowDriver
from .monitor import Monitor


class RequestBufferAgent:
    def __init__(self, dut, *, capture):
        self.bundle = RequestBufferBundle(dut)
        self.monitor = Monitor(self.bundle, dut)
        self.ledger = Ledger()
        self.coverage = RequestBufferCoverage(capture=capture)
        self.history = []
        self.driver = WindowDriver(self.bundle)
        self._capture = capture
        self._diagnostic = False
        self._advancing = False

    async def cycle(self, window: Window = Window(), expected: Expect = Expect()) -> EdgeObservation:
        """Drive a single window and return all events from the same edge.

        Offered records the actual presentation. Accepted and transferred require
        their respective handshakes. Target records ordinary valid even under
        backpressure. The caller supplies each additional hold or retry window.
        """
        return await self._cycle(window, expected, diagnostic=False)

    async def diagnostic_cycle(self, window: Window, expected: Expect) -> EdgeObservation:
        """Drive a width-valid leaf probe in an environment with capture=False."""
        if self._capture:
            raise RuntimeError("leaf diagnostics require capture=False")
        return await self._cycle(window, expected, diagnostic=True)

    async def _cycle(self, window: Window, expected: Expect, *, diagnostic) -> EdgeObservation:
        if not isinstance(expected, Expect):
            raise TypeError("cycle requires an Expect")
        if self._advancing:
            raise RuntimeError("RequestBuffer agent already has a cycle in progress")
        self._advancing = True
        try:
            assertion = isinstance(window, Window) and window.reset and not self.ledger.in_reset
            before_reset = None
            if assertion:
                raw = await self.monitor.before_low_reset()
                before_reset = self.ledger.reset_snapshot(raw)
            driven = self.driver.drive(window, diagnostic=diagnostic)
            self._diagnostic |= diagnostic
            frame = await self.monitor.sample(driven, low_reset=assertion)
            self.history.append(frame)
            edge = self.ledger.check(frame, window, expected)
            if not self._diagnostic:
                if before_reset is not None:
                    self.coverage.observe_reset_assertion(
                        new_epoch=edge.epoch, before=before_reset, settled=edge.before)
                self.coverage.observe_edge(edge)
            return edge
        finally:
            self._advancing = False

    def first_response(self, uid: UID) -> Response | None:
        """Read the first ordinary valid snapshot for this UID, without advancing."""
        cycle = self.ledger.first_valid.get(uid)
        if cycle is None:
            return None
        pins = self.history[cycle - 1].pins
        payload = Request(**{
            field.name: pins["io_out_bits_" + field.name] for field in fields(Request)
        })
        return Response(uid, cycle, payload, transferred=bool(pins["io_out_ready"]))

    async def finish(self, *, minimum=1, observe_cycles=0):
        """Require all accepted obligations settled, then check a finite quiet tail."""
        for name, count in (("minimum", minimum), ("observe_cycles", observe_cycles)):
            if type(count) is not int or count < 0:
                raise ValueError(f"{name} must be a nonnegative integer")
        self.ledger.finish(minimum)
        for _ in range(observe_cycles):
            await self.cycle(Window(), Expect(accept=False, output=False))
        self.ledger.finish(minimum)
