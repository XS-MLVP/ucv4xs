"""WbDataPath transaction environment.

The environment binds the real native ``DUTWbDataPath`` (never a Python model),
drives the seven request lanes through one aggregate driver, samples all input
and output lanes through one posedge monitor, and compares every edge against
an independent per-lane reference model.  A single Toffee ``Execution`` owns the
only clock-advance path and both the driver and monitor are registered with it.

Transaction lifecycle exposed to tests
--------------------------------------

* :meth:`WbDataPathEnv.emit` writes one validated all-lane request tuple to the
  request ports and **does not advance the clock**.  Emission is not acceptance.
* :meth:`WbDataPathEnv.step` advances exactly one rising edge and returns the
  post-edge snapshot.  With ``wen=1`` present at that edge the DUT accepts the
  write; the same snapshot carries the ``wb0`` response.
* :meth:`WbDataPathEnv.cycle` is ``emit`` followed by one ``step``: the normal
  single-edge all-lane transaction entry.
* :meth:`WbDataPathEnv.write` is the single-lane convenience entry over
  ``cycle``; the other six lanes are driven idle.
* :meth:`WbDataPathEnv.idle` drives legal all-idle input for bounded cycles.
* :meth:`WbDataPathEnv.reset` asserts the asynchronous reset, observes it
  immediately without a clock edge, holds it for at least one full cycle, then
  releases it.  Reset cancels in-flight ``wb0`` write enables and still-pending
  ``wb1`` obligations; the first post-release edge resumes normal sampling.
* :meth:`WbDataPathEnv.finish` drains the two-cycle ``wb1`` pipeline and verifies
  every injected write was compared or reset-cancelled.

The environment does not reset or inject responses during ``finish`` to erase
obligations, and it never reads DUT outputs to build an expected value.  Illegal
request domains (unknown/missing lanes or fields, wrong lane count, over-width
``wen``/``pdest``/``data``, ``wen=1`` during reset) are rejected at the API
boundary as stimulus errors, not DUT failures.
"""

from toffee import ClockCycles, Execution, XCommClockBackend

from .bundle import (
    ROLE_DRIVER,
    ROLE_HARNESS,
    ROLE_MONITOR,
    ROLE_PATHS,
    PortClaims,
    build_io_bundle,
)
from .checker import InputContractError, WbDataPathChecker
from .coverage_sampler import WbDataPathCoverage
from .driver import WbDataPathDriver
from .monitor import build_monitor
from .transactions import (
    idle_requests,
    normalize_requests,
    request_payload,
    single_lane_request,
)

class WbDataPathEnv:
    """Real-DUT environment with a single driver, monitor, checker and clock."""

    def __init__(self, dut, *, enable_formal_coverage=True):
        self.dut = dut
        self.io = build_io_bundle(dut)
        self.claims = PortClaims()
        self.claims.declare_contract()
        self.claims.claim(ROLE_HARNESS, ROLE_PATHS[ROLE_HARNESS])
        self.claims.claim(ROLE_DRIVER, ROLE_PATHS[ROLE_DRIVER])
        self.claims.claim(ROLE_MONITOR, ROLE_PATHS[ROLE_MONITOR])

        self.clock = self.io["clock"]
        self.reset_pin = self.io["reset"]
        self.backend = XCommClockBackend(dut.GetXClock())
        self.driver = WbDataPathDriver(self.clock, self.io["wb_req"])
        self.monitor = build_monitor(self.io)
        self.checker = WbDataPathChecker()
        # Formal groups are process-wide singletons with a stable instance name,
        # so bins hit by different test cases aggregate into one group instead
        # of producing one partially-covered copy per environment.
        self.coverage = WbDataPathCoverage(enable_formal=enable_formal_coverage)
        self.execution = None
        self._entered = False
        self._closed = False
        self._last_emitted = None

    async def __aenter__(self):
        if self._entered:
            raise RuntimeError("environment entered twice")
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        try:
            await self.execution.__aenter__()
        except BaseException:
            self.execution = None
            raise
        self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        try:
            if self.execution is not None:
                await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            self.execution = None
            self._entered = False
            try:
                self.backend.close()
            except BaseException:
                if exc_type is None:
                    raise
            self._closed = True

    @property
    def last_emitted(self):
        """The most recently emitted validated all-lane request tuple."""

        return self._last_emitted

    def emit(self, requests) -> tuple:
        """Write one validated all-lane request to the ports (no clock edge).

        This is request *emission* only: it does not advance the clock, so the
        DUT has not accepted anything yet.  Illegal request domains, including
        ``wen=1`` while reset is asserted, are rejected here before any pin is
        driven.
        """

        if not self._entered:
            raise RuntimeError("environment is not active")
        normalized = normalize_requests(requests)
        if int(self.reset_pin.value) and any(request.wen for request in normalized):
            raise InputContractError(
                "R-INPUT-CONTRACT violation: wen=1 emitted while reset is asserted"
            )
        self.driver.drive(request_payload(normalized))
        self._last_emitted = normalized
        return normalized

    async def step(self, *, check=True):
        """Advance exactly one rising edge and return the post-edge snapshot.

        The driver holds the previously emitted payload across the edge.  With
        ``wen=1`` that edge is the DUT accept point and the returned snapshot is
        the ``wb0`` response; ``wb1`` follows on the next edge.
        """

        if not self._entered:
            raise RuntimeError("environment is not active")
        await ClockCycles(self.clock, 1)
        self.monitor.capture(phase="posedge")
        snapshot = await self.monitor.recv()
        if check:
            expected = self.checker.check_cycle(snapshot)
            self.coverage.sample_cycle(snapshot, expected)
        return snapshot

    async def cycle(self, requests, *, check=True):
        """Emit one all-lane request tuple and advance one edge.

        This is the standard single-edge transaction entry: emission, DUT
        acceptance (for lanes with ``wen=1``) and the ``wb0`` response all line
        up with this one edge.  ``wb1`` data is visible on the following edge.
        """

        self.emit(requests)
        return await self.step(check=check)

    async def write(self, lane, pdest, data, *, wen=1, check=True):
        """Single-lane convenience entry over :meth:`cycle`.

        The selected lane carries ``wen``/``pdest``/``data``; the other six lanes
        are idle.  ``pdest`` and ``data`` are ignored by the DUT when ``wen=0``
        but are still validated to the legal domain.
        """

        requests = single_lane_request(lane, pdest=pdest, data=data, wen=wen)
        return await self.cycle(requests, check=check)

    async def idle(self, cycles=1, *, check=True):
        """Drive legal all-idle input for a bounded number of edges."""

        if isinstance(cycles, bool) or not isinstance(cycles, int):
            raise ValueError(f"cycles must be an integer, got {type(cycles).__name__}")
        if cycles < 0:
            raise ValueError("cycles must be non-negative")
        snapshot = None
        for _ in range(cycles):
            snapshot = await self.cycle(idle_requests(), check=check)
        return snapshot

    async def reset(self, *, hold_cycles=1, phase="before_edge"):
        """Asynchronously assert reset, observe immediately, hold, then release.

        The assertion is observed without waiting for a clock edge.  ``phase``
        records the assertion position relative to the sampled edges for the
        reset-wen cover point (``after_edge`` right after acceptance,
        ``before_edge`` later in the inter-edge window).  Reset cancels the
        in-flight ``wb0`` write enables and any still-pending ``wb1`` obligations
        in the checker; releasing it lets the next edge resume normal sampling.
        """

        if not self._entered:
            raise RuntimeError("environment is not active")
        if isinstance(hold_cycles, bool) or not isinstance(hold_cycles, int):
            raise ValueError(
                f"hold_cycles must be an integer, got {type(hold_cycles).__name__}"
            )
        if hold_cycles < 1:
            raise ValueError("hold_cycles must be at least 1 full cycle")
        self.emit(idle_requests())
        self.reset_pin.ImmSet(1)
        self.backend.refresh_comb()
        self.monitor.capture(phase="reset_assert")
        snapshot = await self.monitor.recv()
        self.checker.check_reset_assert(snapshot)
        self.coverage.sample_reset(snapshot, phase=phase)
        await self.idle(hold_cycles)
        self.reset_pin.ImmSet(0)
        self.backend.refresh_comb()
        self.checker.model.release_reset()
        return snapshot

    async def assert_reset_immediate(self, *, drive_idle=True, phase="before_edge"):
        """Assert the asynchronous reset and observe it immediately, no clock edge.

        This is the phased complement of :meth:`reset`: it splits the assertion
        from the hold/release so a scenario can pick the assertion point inside
        the inter-edge window (for example immediately after an acceptance edge
        or after the producer has withdrawn the request) without advancing the
        clock.  ``phase`` records that point for the reset-wen cover point:
        ``after_edge`` immediately after acceptance, ``before_edge`` in the later
        part of the window before the next sampled edge.  ``R-INPUT-CONTRACT``
        requires ``wen=0`` while reset is high, so by default the legal all-idle
        request is driven before the assertion; pass ``drive_idle=False`` only
        when the caller already withdrew the request without an edge.  Returns
        the immediate post-assertion snapshot and records the asynchronous-reset
        coverage point.
        """

        if not self._entered:
            raise RuntimeError("environment is not active")
        if int(self.reset_pin.value):
            raise RuntimeError("reset is already asserted")
        if drive_idle:
            self.emit(idle_requests())
        self.reset_pin.ImmSet(1)
        self.backend.refresh_comb()
        self.monitor.capture(phase="reset_assert")
        snapshot = await self.monitor.recv()
        self.checker.check_reset_assert(snapshot)
        self.coverage.sample_reset(snapshot, phase=phase)
        return snapshot

    async def hold_reset(self, cycles=1):
        """Advance ``cycles`` rising edges while ``reset`` stays asserted.

        All-idle input is driven before every edge so the producer-silence part
        of ``R-INPUT-CONTRACT`` holds, and the per-edge checker compares the
        cleared ``wb0`` enables and preserved payloads on each edge.  Returns
        the final held-edge snapshot.
        """

        if not self._entered:
            raise RuntimeError("environment is not active")
        if int(self.reset_pin.value) != 1:
            raise RuntimeError("reset is not asserted")
        return await self.idle(cycles)

    def release_reset(self):
        """Release the asynchronous reset; the next edge resumes input sampling."""

        if not self._entered:
            raise RuntimeError("environment is not active")
        if int(self.reset_pin.value) != 1:
            raise RuntimeError("reset is not asserted")
        self.reset_pin.ImmSet(0)
        self.backend.refresh_comb()
        self.checker.model.release_reset()

    async def finish(self, *, timeout_cycles=40, observe_cycles=2):
        """Drain the wb1 tail, then assert all inject/compare obligations settled."""

        if not self._entered:
            raise RuntimeError("environment is not active")
        if isinstance(timeout_cycles, bool) or not isinstance(timeout_cycles, int):
            raise ValueError("timeout_cycles must be an integer")
        if timeout_cycles < 0:
            raise ValueError("timeout_cycles must be non-negative")
        if isinstance(observe_cycles, bool) or not isinstance(observe_cycles, int):
            raise ValueError("observe_cycles must be an integer")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        drained = 0
        while self.checker.model.outstanding() and drained < timeout_cycles:
            await self.idle(1)
            drained += 1
        if self.checker.model.outstanding():
            raise AssertionError(
                f"wb1 drain timed out after {timeout_cycles} cycles; "
                f"outstanding={self.checker.model.outstanding()}"
            )
        await self.idle(observe_cycles)
        self.checker.finish()
        return self.checker.stats()

    def stats(self):
        return self.checker.stats()
