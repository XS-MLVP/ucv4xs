"""Independent reference model for the IssuePipeVstd environment.

Scope of this model (recorded so it is not over-claimed):

* It models the *normal* forwarding behaviour only: every offered, valid
  ``issue.request`` UID appears once at ``ex0.uop`` in offer order with the
  fields forwarded per P-EX0-OUTPUT.  The expected value is built from the
  software-side request history, never by reading the DUT outputs or copying an
  RTL expression.
* Flush cancellation, entry-failure suppression and the bypass/writeback data
  path are separate behaviours; they are recorded as open coverage targets in
  ``docs/spec/verification/IssuePipeVstd.md`` and are added by later test
  stages.  ``ReferenceModel`` therefore only owns the ``offered -> ex0``
  identity/order obligation used to exercise the env comparison chain now.

Source: ``IssuePipeVstd_RTL/IssuePipeVstd.md#P-EX0-OUTPUT`` /
``docs/spec/design/IssuePipeVstd.md`` R-EX0 (confirmed forwarding), plus the
software request history created by the test itself.
"""

from collections import deque
from dataclasses import dataclass
from typing import Callable, Deque, List, Optional

from suites.backend.vec_region.testbenches.pipe_vstd.transactions import Ex0Uop, IssueRequest

__all__ = ["ReferenceModel", "ModelState"]


@dataclass
class ModelState:
    offered: int = 0
    delivered: int = 0

    @property
    def outstanding(self) -> int:
        return self.offered - self.delivered


class ReferenceModel:
    """FIFO of expected execution-level uops built from offered requests."""

    def __init__(self) -> None:
        self._expected: Deque[tuple[int, Ex0Uop]] = deque()
        self._offered: List[int] = []
        self._delivered: List[int] = []
        self._cancelled: List[int] = []
        self.state = ModelState()

    def offer(self, request: IssueRequest, raw_data: int = 0) -> None:
        if not request.valid:
            raise ValueError("only valid requests are offered to the model")
        self._expected.append((request.uid, Ex0Uop.forwarded_from(request, raw_data)))
        self._offered.append(request.uid)
        self.state.offered += 1

    @property
    def outstanding(self) -> int:
        return len(self._expected)

    def peek(self) -> Optional[tuple[int, Ex0Uop]]:
        return self._expected[0] if self._expected else None

    def retire(self) -> tuple[int, Ex0Uop]:
        uid, expected = self._expected.popleft()
        self._delivered.append(uid)
        self.state.delivered += 1
        return uid, expected

    def cancel_where(self, predicate: Callable[[int, Ex0Uop], bool]) -> tuple[int, ...]:
        """Legitimately cancel accepted obligations matched by ``predicate``.

        Used only by the independent flush-cancel function: a matched in-flight
        transaction no longer owes an ``ex0`` delivery.  The predicate is
        evaluated against the independent expected value, never a DUT output.
        """
        kept: Deque[tuple[int, Ex0Uop]] = deque()
        removed: List[int] = []
        for uid, expected in self._expected:
            if predicate(uid, expected):
                removed.append(uid)
            else:
                kept.append((uid, expected))
        self._expected = kept
        self._cancelled.extend(removed)
        return tuple(removed)

    def tamper_head(self, field: str, value: int) -> int:
        """Deliberately corrupt the head expected value (env self-check only).

        Used only by the ``@pytest.mark.envcheck`` negative control to prove the
        comparison chain rejects a single wrong field at the ex0 checkpoint.  It
        must never be used by functional scenarios to chase a passing result.
        """
        if not self._expected:
            raise RuntimeError("tamper_head requires an outstanding expected uop")
        uid, expected = self._expected[0]
        if not hasattr(expected, field):
            raise KeyError(f"unknown expected ex0 field {field!r}")
        setattr(expected, field, int(value))
        return uid

    @property
    def offered_uids(self) -> tuple[int, ...]:
        return tuple(self._offered)

    @property
    def delivered_uids(self) -> tuple[int, ...]:
        return tuple(self._delivered)

    @property
    def cancelled_uids(self) -> tuple[int, ...]:
        return tuple(self._cancelled)
