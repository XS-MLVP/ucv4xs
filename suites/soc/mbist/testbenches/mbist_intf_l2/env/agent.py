"""Execute logical leaf transactions with a single combinational evaluation path."""

from collections.abc import Iterable
from itertools import count
from time import monotonic

from suites.soc.mbist.testbenches.mbist_intf_l2.checker import WindowChecker
from suites.soc.mbist.testbenches.mbist_intf_l2.coverage import CheckedWindowCoverage
from suites.soc.mbist.testbenches.mbist_intf_l2.transactions import MbistLevels, PlannedWindow, StableSnapshot

from .bundle import MbistPortBundle
from .driver import WindowDriver
from .monitor import StableWindowMonitor


class MbistAgent:
    def __init__(self, dut, *, capture_coverage=True):
        bundle = MbistPortBundle(dut)
        self._driver = WindowDriver(bundle)
        self._monitor = StableWindowMonitor(bundle)
        self._refresh = dut.RefreshComb
        self._coverage = CheckedWindowCoverage(capture=capture_coverage)
        self._window_ids = count(1)

    def execute(self, vectors: Iterable[MbistLevels]) -> tuple[StableSnapshot, ...]:
        """Return one settled, checked snapshot per leaf window in input order.

        Validate the entire batch before claiming ports or allocating window IDs.
        Input readback confirms the drive reached the leaf. Its req and ack
        are observed levels. The return marks settlement of the comparison ledger.
        """
        vectors = tuple(vectors)
        if not vectors:
            raise ValueError("execute requires one or more MbistLevels")
        for index, vector in enumerate(vectors, start=1):
            if type(vector) is not MbistLevels:
                raise ValueError(
                    f"execute requires one or more MbistLevels; "
                    f"vector {index} has type {type(vector).__name__}"
                )
        windows = tuple(PlannedWindow(next(self._window_ids), vector) for vector in vectors)
        checker = WindowChecker(windows)
        checked = []
        with self._driver.claim() as inputs:
            for window in windows:
                self._driver.drive(inputs, window.levels)
                started = monotonic()
                # One native evaluation establishes the sampling point for this clockless leaf.
                # RunToffee's process budget bounds native hangs.
                self._refresh()
                snapshot = self._monitor.capture(window.window_id)
                if monotonic() - started > 2.0:
                    raise TimeoutError(f"window {window.window_id} did not settle and sample within 2 s")
                compared = checker.observe(window.window_id, snapshot)
                self._coverage.sample(snapshot.inputs, compared)
                checked.append(snapshot)
            checker.finish()
        return tuple(checked)
