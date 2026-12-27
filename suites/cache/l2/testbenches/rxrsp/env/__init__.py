"""Registered RXRSP environment and component lifecycle."""

from contextlib import AsyncExitStack

from toffee import Execution, Scoreboard

from suites.cache.l2.testbenches.rxrsp.checker import RxrspChecker
from suites.cache.l2.testbenches.rxrsp.coverage import RxrspCoverage

from .agent import RxrspAgent
from .backend import RxrspClockBackend
from .bundle import RxrspBundle
from .driver import Driver, reset_to_idle
from .monitor import Monitor

__all__ = ["RxrspEnv", "reset_to_idle"]


class RxrspEnv(RxrspAgent):
    """Assemble the one RXRSP agent around a native DUT instance."""

    def __init__(self, dut, *, capture=True):
        bundle = RxrspBundle(dut)
        coverage = RxrspCoverage(capture=capture)
        checker = RxrspChecker(coverage, Scoreboard("rxrsp"))

        # The wrapper's XClock owns the simulator binding for CombStable.
        # RXRSP has only data pins, so the backend has no clock to register.
        self.execution = Execution(RxrspClockBackend(dut.GetXClock()))
        monitor = Monitor(bundle)
        driver = Driver(bundle)
        super().__init__(driver, monitor, checker, coverage)
        self._exit_stack = AsyncExitStack()
        self._entered = False

    async def __aenter__(self):
        if self._entered or self._closed:
            raise RuntimeError("RXRSP environment is single-use")
        self._entered = True
        # LIFO: stop Execution before checking conservation and releasing
        # the driver's input claim, including when initialization fails.
        self._exit_stack.callback(self.close)
        try:
            await self._exit_stack.enter_async_context(self.execution)
            await self.initialize()
        except BaseException as error:
            await self.__aexit__(type(error), error, error.__traceback__)
            raise
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        try:
            await self._exit_stack.__aexit__(exc_type, exc, traceback)
        except BaseException as cleanup_error:
            if exc is None:
                raise
            if cleanup_error is not exc:
                exc.add_note(f"RXRSP cleanup also failed: {cleanup_error!r}")
        # Preserve the original failure even if Execution suppresses it.
        return False
