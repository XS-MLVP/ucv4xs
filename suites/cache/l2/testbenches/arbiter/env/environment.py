"""Assemble one checked drive/settle/observe path for the clockless leaf."""

from collections.abc import Mapping

from toffee import CombStable

from suites.cache.l2.testbenches.arbiter.checker import ArbiterChecker
from suites.cache.l2.testbenches.arbiter.coverage import ArbiterCoverage, CheckedSample, FieldProbe, SampleKind
from suites.cache.l2.testbenches.arbiter.transactions import UID, InputFrame


class ArbiterEnvironment:
    """Scenario API for a bounded sequence of settled two-state samples."""

    def __init__(self, driver, monitor, *, sample_budget: int, capture: bool):
        self._driver = driver
        self._monitor = monitor
        self._checker = ArbiterChecker(sample_budget=sample_budget)
        self._coverage = ArbiterCoverage(capture=capture)
        self._busy = False
        self._failed = False
        self._closed = False

    async def evaluate(self, frame: InputFrame, *, kind: SampleKind = SampleKind.SNAPSHOT,
                       offers: Mapping[int, UID] | None = None, series: int = 0,
                       field_probe: FieldProbe | None = None) -> CheckedSample:
        """Drive once and compare the first full native settled sample.

        In HISTORY, ``offers`` maps every valid lane to its occurrence UID (use
        {} for idle). The first drive presents a new offer; hold the same UID and
        payload on an unaccepted lane. A visible stalled offer is not accepted.
        ``accepted_uid`` identifies a checked simultaneous ingress/egress handoff,
        not a later response. Independent probes carry no UIDs or deliveries.

        Invalid intent is rejected before driving or consuming a sample slot.
        A drive/settle/compare failure after admission makes the environment unusable.
        """
        if self._closed or self._busy or self._failed:
            raise RuntimeError("arbiter environment unavailable for evaluation")
        prepared = self._checker.prepare(frame, kind=kind, offers=offers, series=series,
                                         field_probe=field_probe)
        self._busy = True
        try:
            self._monitor.select_series(prepared.series)
            await self._driver.send(prepared.frame)
            await CombStable()
            captured = await self._monitor.recv()
            checked = self._checker.check_prepared(prepared, captured.value)
            self._coverage.sample_checked(checked)
            return checked
        except BaseException:
            self._failed = True
            raise
        finally:
            self._busy = False

    def finish(self) -> None:
        """Check completion only; the fixture also calls this on normal exit.

        Histories must have empty ledgers and two already checked ready-high
        idle samples at the end. No new evaluation or delivery occurs here.
        """
        if self._busy or self._closed or self._failed:
            raise RuntimeError("arbiter environment cannot complete")
        self._checker.finish()

    def close(self):
        self._closed = True
