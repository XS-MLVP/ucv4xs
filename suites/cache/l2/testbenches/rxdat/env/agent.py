"""Clockless transaction agent for the registered RXDAT native DUT."""

from contextlib import AsyncExitStack

from toffee import CombStable, Execution
from toffee.backend import MemoryBackend

from suites.cache.l2.testbenches.rxdat.checker import RxdatChecker
from suites.cache.l2.testbenches.rxdat.coverage import CoverageSelection, ProtocolApplicability, RxdatCoverage
from suites.cache.l2.testbenches.rxdat.transactions import DatBeat, WindowKey, WindowObservation

from .bundle import RxdatBundle
from .driver import RxdatDriver
from .monitor import RxdatMonitor


class RxdatAgent:
    """Present a complete DAT vector and check one settled, paired observation."""

    def __init__(self, dut, *, capture_coverage: bool):
        self._dut = dut
        self._capture_coverage = capture_coverage
        self._stack = AsyncExitStack()
        self._checker = RxdatChecker()
        self._active = False
        self._finished = False
        self.last_coverage = None

    async def __aenter__(self):
        async with AsyncExitStack() as setup:
            bundle = RxdatBundle(self._dut)
            setup.callback(bundle.close)
            self._port_audit = bundle.port_audit
            self._driver = RxdatDriver(bundle)
            self._monitor = RxdatMonitor(bundle)
            self._coverage = RxdatCoverage(capture=self._capture_coverage)
            # Picker's native trigger-result iterator aborts in this toolchain.
            # The clockless backend delegates each stable request to the real RTL.
            backend = MemoryBackend(on_comb=self._dut.RefreshComb)
            setup.callback(backend.close)
            self._execution = Execution(backend)
            await setup.enter_async_context(self._execution)
            self._active = True
            setup.callback(self._deactivate)
            await self.exchange(DatBeat.idle(), source_id="initial-idle")
            self._stack = setup.pop_all()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return await self._stack.__aexit__(exc_type, exc, tb)

    def _deactivate(self):
        self._active = False

    async def exchange(
        self,
        beat: DatBeat,
        *,
        source_id: str | None = None,
        coverage: CoverageSelection | None = None,
        structural: bool = False,
    ) -> WindowObservation:
        """Present one vector and return both checked observations at first stability.

        Use structural=True for explicit leaf diagnostics outside the supported
        normal subset. The returned observation accounts for this local window.
        Producer permission, parent acceptance and consumption need their own evidence.
        """
        if not self._active or self._finished:
            raise RuntimeError("RXDAT agent does not have an active presentation session")
        if not isinstance(beat, DatBeat):
            raise TypeError("beat must be a complete DatBeat")
        if source_id is not None and not isinstance(source_id, str):
            raise TypeError("source_id must be a string or None")
        if source_id is not None and not source_id.strip():
            raise ValueError("source_id must be non-empty")
        if not isinstance(structural, bool):
            raise TypeError("structural must be a bool")
        if coverage is not None and not isinstance(coverage, CoverageSelection):
            raise TypeError("coverage must be a CoverageSelection or None")
        if structural:
            if coverage is not None and coverage.applicability != ProtocolApplicability():
                raise ValueError("structural diagnostics cannot claim protocol applicability")
        else:
            beat.require_normal_presentation()

        ordinal = self._checker.windows
        source = source_id if source_id is not None else f"window-{ordinal}"
        key = WindowKey(ordinal, source, beat.txn_id)
        if coverage is not None and not structural:
            self._coverage.prepare(beat, f"{source}:{ordinal}", coverage)

        # Offer before driving so association and expected values cannot depend on actual.
        self._checker.expect(key, beat)
        self._driver.drive(beat)
        await CombStable()
        # There is no edge, handshake, or unsolicited stream. Capture both lanes
        # synchronously at this trigger; an edge monitor or polling loop could miss it.
        observation = self._monitor.capture(key)
        differences = self._checker.observe(observation)
        self.last_coverage = None
        try:
            if coverage is not None:
                self.last_coverage = self._coverage.observe(beat, observation, coverage, matched=not differences)
        finally:
            # Preserve a comparison failure as the leading error if sampling also fails.
            self._checker.require_match(key, differences)
        return observation

    @property
    def port_audit(self):
        """Return the immutable shape audit of the active native binding."""
        if not self._active:
            raise RuntimeError("RXDAT agent does not have an active presentation session")
        return self._port_audit

    async def idle(self) -> WindowObservation:
        """Explicitly withdraw valid and verify the resulting no-output window."""
        return await self.exchange(DatBeat.idle(), source_id="idle")

    def finish(self) -> None:
        """Check local completion without driving or advancing the DUT."""
        if not self._active:
            raise RuntimeError("RXDAT agent does not have an active presentation session")
        self._checker.finish()
        self._finished = True
