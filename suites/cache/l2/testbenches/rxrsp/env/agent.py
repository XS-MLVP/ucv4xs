"""Public transaction interface and assembly for the RXRSP leaf."""

from asyncio import Lock

from suites.cache.l2.testbenches.rxrsp.checker import RxrspLedger
from suites.cache.l2.testbenches.rxrsp.transactions import RxrspRequest, RxrspResponse, RxrspSnapshot

from .driver import IDLE_REQUEST


class RxrspAgent:
    """Apply width-legal levels and compare the first stable native snapshot.

    The driver commits each input vector as a group. The monitor then waits
    for the active Execution's combinational stable phase and delivers one
    observation. Candidate answers are sealed before either operation.
    """

    def __init__(self, driver, monitor, checker, coverage):
        self._driver = driver
        self._monitor = monitor
        self._checker = checker
        self._coverage = coverage
        self._failure = None
        self._closed = False
        self._initialized = False
        self._exchange_lock = Lock()
        self._pending_exchanges = 0

    def _require_open(self):
        if self._closed:
            raise RuntimeError("RXRSP agent is closed")
        if self._failure is not None:
            raise RuntimeError("RXRSP transaction path stopped at its first failure") from self._failure

    def _require_quiescent(self):
        if self._pending_exchanges or self._exchange_lock.locked():
            raise RuntimeError("RXRSP transaction work is active or queued")

    async def initialize(self):
        """Evaluate the fixture's one idle position before transactions."""
        async with self._exchange_lock:
            self._require_open()
            if self._initialized:
                raise RuntimeError("RXRSP agent is already initialized")
            await self._exchange(IDLE_REQUEST, None, idle=True)
            self._initialized = True

    async def _exchange(self, request, expected, *, idle=False):
        drive = self._checker.plan(request, expected, idle=idle)
        try:
            position = self._driver.drive(drive, idle=idle)
            snapshot = await self._monitor.capture(position)
            self._checker.consume(snapshot)
            return snapshot
        except BaseException as error:
            self._failure = error
            raise

    async def transact(self, request: RxrspRequest, *, expected: RxrspResponse) -> RxrspResponse:
        """Return the complete checked stable response for a leaf request.

        Use the entered environment and supply a complete expectation fixed
        before driving. Response valid is a level on this clockless leaf.
        """
        return (await self.exchange(request, expected=expected)).response

    async def exchange(self, request: RxrspRequest, *, expected: RxrspResponse) -> RxrspSnapshot:
        """Drive and check one vector, keeping pin readbacks for diagnostics.

        Calls in the same event loop serialize in lock arrival order. A call
        canceled while waiting leaves no plan, write, or observation.
        """
        self._pending_exchanges += 1
        try:
            async with self._exchange_lock:
                self._require_open()
                if not self._initialized:
                    raise RuntimeError("RXRSP agent is not initialized")
                if not isinstance(request, RxrspRequest):
                    raise TypeError("RXRSP exchange requires RxrspRequest")
                return await self._exchange(request, expected)
        finally:
            self._pending_exchanges -= 1

    def start_history(self):
        """Break coverage adjacency between completed transaction histories."""
        self._require_quiescent()
        self._require_open()
        self._coverage.start_history()

    def coverage_report(self):
        """Inspect the same coverage sampler that consumes checked snapshots."""
        return self._coverage.report()

    def finish(self) -> RxrspLedger:
        """Reconcile software positions at rest, without any native activity.

        A reconciled ledger can include response failures. Use the failure
        count and the exchange result when deciding if the comparison passed.
        """
        self._require_quiescent()
        return self._checker.finish(self._driver.positions, self._monitor.positions)

    def close(self):
        """Release the input claim while preserving any earlier comparison error."""
        if self._closed:
            return
        self._require_quiescent()
        try:
            if self._failure is None:
                self.finish()
        finally:
            self._driver.close()
            self._closed = True
