"""Independent comparison and completion accounting for the environment.

Contract split for this DUT:

* **Pin echo (facility only)**: the monitor's immutable rising-edge snapshot is
  compared with the stimulus the driver offered (256 values by channel index,
  8-bit core id, reset level).  This proves the driver/monitor/comparator chain
  is wired correctly; it is *not* evidence that the DUT forwards anything,
  because the sampled pins are the same input pins the driver wrote.
* **DPI call boundary**: when an approved endpoint recorder exists, call count
  and actual arguments are compared with the edge history (one call per
  ``enable=~reset=1`` edge, zero otherwise).  With no endpoint (current build),
  the boundary status is ``INCOMPLETE`` — never a fabricated PASS or zero.

Completion: every offered edge must be observed exactly once.  ``finish``
never resets, injects responses or fills missing observations to clear debt.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .transactions import (
    DpiBoundaryObservation,
    PinSnapshot,
    Stimulus,
)

PASS = "PASS"
FAIL = "FAIL"
INCOMPLETE = "INCOMPLETE"


class CheckerError(RuntimeError):
    """Base class for checker contract violations."""


class CheckerIncompleteError(CheckerError):
    """An offered edge has no observation when the run is finished."""


class CheckerMismatchError(CheckerError):
    """At least one compared edge failed."""


class CheckerProtocolError(CheckerError):
    """An observation arrived without a matching offer."""


@dataclass(frozen=True)
class EdgeResult:
    sequence: int
    tick: int
    expected: Stimulus
    observed: PinSnapshot
    boundary: DpiBoundaryObservation
    pin_echo_status: str
    call_boundary_status: str
    mismatches: tuple[str, ...]

    @property
    def status(self) -> str:
        if self.pin_echo_status == FAIL or self.call_boundary_status == FAIL:
            return FAIL
        if self.call_boundary_status == INCOMPLETE:
            return INCOMPLETE
        return PASS


@dataclass(frozen=True)
class RunSummary:
    offered: int
    observed: int
    pin_echo_pass: int
    pin_echo_fail: int
    call_boundary_incomplete: int
    call_boundary_pass: int
    endpoint_present: bool
    boundary_reason: str

    @property
    def status(self) -> str:
        if self.pin_echo_fail:
            return FAIL
        if self.call_boundary_incomplete:
            return INCOMPLETE
        return PASS


class PhyFpRegChecker:
    """Per-edge comparison with an offered-edge ledger and bounded finish."""

    def __init__(self) -> None:
        self._pending: deque[Stimulus] = deque()
        self._results: list[EdgeResult] = []

    @property
    def results(self) -> tuple[EdgeResult, ...]:
        return tuple(self._results)

    @property
    def pending(self) -> int:
        return len(self._pending)

    def expect(self, stimulus: Stimulus) -> None:
        """Record the independently known meaning of the next offered edge."""

        self._pending.append(stimulus)

    def observe(
        self,
        snapshot: PinSnapshot,
        boundary: DpiBoundaryObservation,
    ) -> EdgeResult:
        if not self._pending:
            raise CheckerProtocolError(
                f"edge {snapshot.sequence} was observed without an offered stimulus"
            )
        expected = self._pending.popleft()
        mismatches: list[str] = []

        if int(snapshot.reset) != int(expected.reset):
            mismatches.append(
                f"reset: expected {expected.reset}, observed {snapshot.reset}"
            )
        if len(snapshot.values) != len(expected.values):
            mismatches.append(
                f"value count: expected {len(expected.values)}, "
                f"observed {len(snapshot.values)}"
            )
        else:
            for index, (actual, wanted) in enumerate(
                zip(snapshot.values, expected.values)
            ):
                if int(actual) != int(wanted):
                    mismatches.append(
                        f"values[{index}]: expected 0x{wanted:016x}, "
                        f"observed 0x{int(actual):016x}"
                    )
        if int(snapshot.coreid) != int(expected.coreid):
            mismatches.append(
                f"coreid: expected 0x{expected.coreid:02x}, "
                f"observed 0x{int(snapshot.coreid):02x}"
            )
        pin_echo_status = FAIL if mismatches else PASS

        call_boundary_status = self._compare_call_boundary(expected, boundary)

        result = EdgeResult(
            sequence=snapshot.sequence,
            tick=snapshot.tick,
            expected=expected,
            observed=snapshot,
            boundary=boundary,
            pin_echo_status=pin_echo_status,
            call_boundary_status=call_boundary_status,
            mismatches=tuple(mismatches),
        )
        self._results.append(result)
        return result

    def _compare_call_boundary(
        self,
        expected: Stimulus,
        boundary: DpiBoundaryObservation,
    ) -> str:
        if not boundary.present or boundary.calls is None:
            return INCOMPLETE

        wanted_calls = 1 if expected.enable else 0
        actual_calls = len(boundary.calls)
        if actual_calls != wanted_calls:
            return FAIL
        for call in boundary.calls:
            if int(call.coreid) != int(expected.coreid):
                return FAIL
            if tuple(int(value) for value in call.values) != expected.values:
                return FAIL
        return PASS

    def assert_facility_ok(self) -> None:
        """Require every pin-echo comparison to pass (facility self-check)."""

        failures = [result for result in self._results if result.pin_echo_status == FAIL]
        if failures:
            first = failures[0]
            raise CheckerMismatchError(
                f"{len(failures)} pin-echo edge(s) failed; first edge "
                f"{first.sequence}: {'; '.join(first.mismatches[:4])}"
            )

    def finish(self) -> RunSummary:
        """Settle the ledger without inventing observations or responses."""

        if self._pending:
            raise CheckerIncompleteError(
                f"{len(self._pending)} offered edge(s) were never observed; "
                "finish does not fabricate observations or reset to clear debt"
            )
        pin_pass = sum(1 for r in self._results if r.pin_echo_status == PASS)
        pin_fail = sum(1 for r in self._results if r.pin_echo_status == FAIL)
        call_incomplete = sum(
            1 for r in self._results if r.call_boundary_status == INCOMPLETE
        )
        call_pass = sum(1 for r in self._results if r.call_boundary_status == PASS)
        endpoint = any(r.boundary.present for r in self._results)
        reason = self._results[-1].boundary.reason if self._results else ""
        summary = RunSummary(
            offered=len(self._results),
            observed=len(self._results),
            pin_echo_pass=pin_pass,
            pin_echo_fail=pin_fail,
            call_boundary_incomplete=call_incomplete,
            call_boundary_pass=call_pass,
            endpoint_present=endpoint,
            boundary_reason=reason,
        )
        if summary.status == FAIL:
            raise CheckerMismatchError(
                f"pin-echo failures: {summary.pin_echo_fail}"
            )
        return summary
