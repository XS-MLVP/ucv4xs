"""Root transaction environment for ``DummyDPICWrapper_PhyFpRegState``.

One :class:`PhyFpRegEnvironment` owns one native DUT instance for the duration
of an ``async with`` block:

* the bundle maps the real 259 input pins;
* the driver exclusively owns reset/values/coreid;
* the monitor captures all 256 values, coreid and reset in a single immutable
  snapshot at every ``clock`` rising edge;
* a single Toffee ``Execution`` over ``XCommClockBackend(dut.GetXClock())`` is
  the only time advancer (no direct ``Step`` calls);
* the checker compares each observed edge with the offered history and settles
  the offered/observed ledger in ``finish`` without resetting or injecting.

The DPI call boundary is not observable in the registered build (no
``DIFFTEST`` call body, Q-CONFIG/Q-ENV), so call-boundary results are
``INCOMPLETE`` and no DPI coverage record is fabricated.  Functional coverage
only samples the observable rising-edge stimulus classes (acceptance, reset
history, 256-value pattern, 8-bit coreid pattern) after the checker's same-edge
identity comparison passes; it is not DPI-forwarding proof.
"""

from __future__ import annotations

from toffee import Execution, XCommClockBackend

from .bundle import CLOCK_PIN, PhyFpRegBundle, PortOwnership, build_bundle
from .checker import PASS, EdgeResult, PhyFpRegChecker, RunSummary
from .driver import PhyFpRegDriver
from .monitor import DpiBoundaryMonitor, DpiCallRecorder, PhyFpRegMonitor
from .transactions import Acceptance, DpiBoundaryObservation, Emission, Stimulus


class EnvironmentError(RuntimeError):
    """The environment lifecycle was used incorrectly."""


class PhyFpRegEnvironment:
    """Transaction-level environment and single Execution owner."""

    def __init__(
        self,
        dut,
        *,
        coverage_model=None,
        dpi_recorder: DpiCallRecorder | None = None,
    ) -> None:
        self._dut = dut
        self._bundle = build_bundle(dut)
        self._ownership = PortOwnership()
        self._ownership.claim("env.clock", ("clock",))
        self._driver = PhyFpRegDriver(self._bundle, self._ownership)
        self._ownership.assert_complete()
        self._monitor = PhyFpRegMonitor(self._bundle)
        self._boundary = DpiBoundaryMonitor(dpi_recorder)
        self._checker = PhyFpRegChecker()
        self._coverage = coverage_model
        self._execution: Execution | None = None
        self._backend: XCommClockBackend | None = None
        self._entered = False
        self._closed = False
        self._busy = False
        self._emitted: Emission | None = None
        self._acceptance: Acceptance | None = None
        self._edge_index = 0
        self._coverage_skipped = 0
        self._previous_reset: int | None = None

    # -- lifecycle ---------------------------------------------------------
    async def __aenter__(self) -> "PhyFpRegEnvironment":
        if self._entered or self._closed:
            raise EnvironmentError("environment can only be entered once")
        clock = self._dut.GetXClock()
        if not clock.HasClockPin(self._bundle.pins[CLOCK_PIN]):
            self._dut.InitClock(CLOCK_PIN)
        if not clock.HasClockPin(self._bundle.pins[CLOCK_PIN]):
            raise EnvironmentError(
                "the native clock pin is not registered with XClock; "
                "cannot build a rising-edge execution"
            )
        self._backend = XCommClockBackend(clock)
        self._execution = Execution(
            self._backend,
            monitors=[self._monitor.sampling_monitor],
        )
        await self._execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> bool:
        self._closed = True
        try:
            if self._execution is not None:
                await self._execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._execution = None
            self._driver.release()
        return False

    # -- transaction API ---------------------------------------------------
    def _require_open(self) -> None:
        if not self._entered or self._closed:
            raise EnvironmentError("environment is not open")
        if self._busy:
            raise EnvironmentError(
                "another edge is in flight; the Execution has one consumer"
            )

    def _require_emission(self, emission: Emission | None) -> Emission:
        if self._emitted is None:
            raise EnvironmentError("no request has been emitted on this environment")
        if emission is not None and emission != self._emitted:
            raise EnvironmentError(
                "the supplied emission does not match the outstanding request"
            )
        return self._emitted

    def _require_acceptance(self, acceptance: Acceptance | None) -> Acceptance:
        if self._acceptance is None:
            raise EnvironmentError(
                "no acceptance is outstanding; accept the emitted request first"
            )
        if acceptance is not None and acceptance != self._acceptance:
            raise EnvironmentError(
                "the supplied acceptance does not match the outstanding edge"
            )
        return self._acceptance

    def emit(self, values, coreid: int, *, reset: int = 0) -> Emission:
        """Emit one complete request; no time advance and no response read.

        This is the request/emit phase: the driver writes all 256 values,
        coreid and reset, and the checker records the independently known
        expected input.  Emission does not mean acceptance or response.
        """

        self._require_open()
        if self._emitted is not None:
            raise EnvironmentError(
                "a request is already outstanding; conclude it before emitting again"
            )
        stimulus = Stimulus(reset=reset, values=values, coreid=coreid)
        self._driver.offer(stimulus)
        self._checker.expect(stimulus)
        self._edge_index += 1
        self._emitted = Emission(sequence=self._edge_index, request=stimulus)
        return self._emitted

    def request(self, values, coreid: int, *, reset: int = 0) -> Emission:
        """Alias of :meth:`emit` for callers that name the request phase."""

        return self.emit(values, coreid, reset=reset)

    async def accept(self, emission: Emission | None = None) -> Acceptance:
        """Wait for the next rising edge and report its accept/suppress state.

        The single Toffee ``Execution`` advances time; this method never calls
        ``Step``.  ``Acceptance.accepted`` is the contract edge decision
        (``~reset``), not the DPI response.
        """

        self._require_open()
        outstanding = self._require_emission(emission)
        if self._acceptance is not None:
            raise EnvironmentError(
                "the outstanding request already has an acceptance; respond/conclude it"
            )
        self._busy = True
        try:
            snapshot = await self._monitor.next_edge()
        finally:
            self._busy = False
        acceptance = Acceptance(emission=outstanding, snapshot=snapshot)
        self._acceptance = acceptance
        return acceptance

    def respond(self, acceptance: Acceptance | None = None) -> DpiBoundaryObservation:
        """Read the DPI-boundary response for an accepted edge.

        The response domain is separate from acceptance: with no endpoint
        recorder in this build the result is ``present=False`` (unknown), never
        a fabricated call or a fabricated zero.
        """

        current = self._require_acceptance(acceptance)
        return self._boundary.observe(current.snapshot.tick)

    def conclude(
        self,
        acceptance: Acceptance | None = None,
        response: DpiBoundaryObservation | None = None,
    ) -> EdgeResult:
        """Compare one accepted edge and close its ledger entry."""

        current = self._require_acceptance(acceptance)
        boundary = response if response is not None else self.respond(current)
        try:
            result = self._checker.observe(current.snapshot, boundary)
        finally:
            self._emitted = None
            self._acceptance = None
        self._sample_coverage(result)
        return result

    async def run_edge(self, values, coreid: int, *, reset: int = 0) -> EdgeResult:
        """Emit, accept, respond and conclude one edge through the stable API."""

        emission = self.emit(values, coreid, reset=reset)
        acceptance = await self.accept(emission)
        response = self.respond(acceptance)
        return self.conclude(acceptance, response)

    async def offer(self, values, coreid: int) -> EdgeResult:
        """Offer one ``reset=0`` payload and observe the next rising edge."""

        return await self.run_edge(values, coreid, reset=0)

    async def hold_reset(
        self,
        cycles: int,
        values,
        coreid: int,
    ) -> tuple[EdgeResult, ...]:
        """Offer ``cycles`` complete payloads with ``reset=1`` held."""

        if not isinstance(cycles, int) or cycles < 1:
            raise EnvironmentError(f"cycles must be a positive integer, got {cycles!r}")
        results = []
        for _ in range(cycles):
            results.append(await self.run_edge(values, coreid, reset=1))
        return tuple(results)

    def _sample_coverage(self, result: EdgeResult) -> None:
        """Sample observable, comparison-backed edge classes on the real path.

        Only the rising-edge stimulus/edge history is sampled here.  The sample
        is credited only when the checker's same-edge comparison of the observed
        snapshot against the independently offered stimulus passed; a failed
        identity check credits nothing instead of fabricating a class.  DPI call
        count, DPI argument equality and endpoint linkage are unobservable in
        this build and are never turned into coverage here (Q-CONFIG/Q-ENV gaps).
        """

        if self._coverage is None:
            return
        if result.pin_echo_status != PASS:
            # The observed edge did not carry the offered stimulus; do not credit.
            self._coverage_skipped += 1
            self._previous_reset = int(result.expected.reset)
            return
        import suites.backend.fp_region.testbenches.dummy_dpic_wrapper.coverage as coverage_model_module

        reset = int(result.expected.reset)
        if reset:
            recover_phase = coverage_model_module.RECOVER_SUPPRESSED_WINDOW
        elif self._previous_reset == 1:
            recover_phase = coverage_model_module.RECOVER_FIRST_AFTER_RELEASE
        else:
            recover_phase = coverage_model_module.RECOVER_LATER
        sample = coverage_model_module.EdgeSample(
            cycle=self._edge_index,
            reset=reset,
            enable=1 - reset,
            value_pattern=coverage_model_module.classify_value_pattern(
                result.expected.values
            ),
            coreid=int(result.expected.coreid),
            recover_phase=recover_phase,
        )
        self._coverage.sample_edge(sample)
        self._previous_reset = reset

    async def finish(self) -> RunSummary:
        """Settle all offered edges; never resets or fabricates observations."""

        self._require_open()
        return self._checker.finish()

    @property
    def checker(self) -> PhyFpRegChecker:
        return self._checker

    @property
    def driver(self) -> PhyFpRegDriver:
        return self._driver

    @property
    def bundle(self) -> PhyFpRegBundle:
        return self._bundle

    @property
    def coverage_skipped(self) -> int:
        return self._coverage_skipped

    @property
    def dpi_boundary_present(self) -> bool:
        return self._boundary.present
