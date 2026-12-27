"""The public transaction path from a registered history to checked snapshots."""

import asyncio

from toffee import Agent

from suites.cache.l2.testbenches.sink_a.checker import SinkACheckError, SinkAChecker
from suites.cache.l2.testbenches.sink_a.coverage import create_coverage_execution, sample_checked_sequence

from .driver import SinkADriver
from .monitor import SinkAMonitor


class SinkAEnvironment:
    """Execute one finite history per native fixture and return immutable samples."""

    def __init__(self, bundle, backend, *, capture_coverage):
        driver = SinkADriver(bundle)
        self._monitor = SinkAMonitor(bundle)
        self._agent = Agent("sink_a", driver=driver, monitors={"window": self._monitor})
        self._checker = SinkAChecker()
        self.execution, self._groups = create_coverage_execution(
            backend, agents=(self._agent,), capture=capture_coverage,
        )

    async def run(self, windows):
        """Run one complete finite history through stable samples and settlement.

        A Window is a leaf-level structural stimulus. Its construction and its
        observed handshake do not establish that an upstream producer can create
        the A or prefetch value. Producer claims need separately bound evidence.
        """
        windows = self._checker.register(windows)
        for number, window in enumerate(windows, 1):
            try:
                async with asyncio.timeout(5):
                    await self._agent.send(window)
                    transfer = await self._agent.recv("window")
            except TimeoutError as error:
                raise SinkACheckError(f"window {number}: no stable-window delivery from the monitor") from error
            self._checker.observe(transfer.value)
        checked = self._checker.finish()
        if self._monitor.captured_windows != len(checked):
            raise SinkACheckError(
                f"captured {self._monitor.captured_windows} stable windows, compared {len(checked)}"
            )
        if self._groups:
            sample_checked_sequence(self._groups, checked)
        return tuple(record.sample for record in checked)
