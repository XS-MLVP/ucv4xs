"""Independent ordered-arrival oracle for AgeDetector_36.

The model keeps only the public arrival order of alive entry IDs: a beat removes
dequeued IDs and appends enqueued IDs in port order 0 -> 1 -> 2 (delete wins on
the same ID).  The expected io_out is the one-hot oldest alive ID inside the
ready subset, or zero for an empty subset.

It deliberately does NOT copy the RTL 66-bit age matrix and never reads any
internal `age_*` register.  Requirement basis remains inferred/open from the
design/verification specifications until an independent confirmed document is
provided; this module is an executable candidate oracle for that contract.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from coverage import ALL_SLOTS_MASK
from transactions import BeatRequest, IllegalStimulusError


@dataclass(frozen=True)
class BeatPlan:
    """Immutable pre/post expectation derived from the model state."""

    reset: bool
    pre_alive: int
    pre_order: Tuple[int, ...]
    pre_expected: int
    post_alive: int
    post_order: Tuple[int, ...]
    post_expected: Optional[int]
    post_legal: bool
    ever_enqueued_before: int
    appended_ids: Tuple[int, ...]


class AgeModel:
    """Independent arrival-order model of the public AgeDetector contract."""

    def __init__(self) -> None:
        self.order: List[int] = []
        self.ever_enqueued: int = 0

    def reset_state(self) -> None:
        self.order.clear()
        self.ever_enqueued = 0

    def alive_mask(self) -> int:
        mask = 0
        for uid in self.order:
            mask |= 1 << uid
        return mask

    def snapshot(self) -> Tuple[int, Tuple[int, ...]]:
        return self.alive_mask(), tuple(self.order)

    @staticmethod
    def expected_output(ready: int, order: Tuple[int, ...]) -> int:
        """Oldest alive entry inside ready as one-hot, or 0 for empty subset."""
        ready = int(ready)
        for uid in order:
            if ready & (1 << uid):
                return 1 << uid
        return 0

    def validate_request(self, request: BeatRequest) -> None:
        """Validate history-aware legal input domain against current state."""
        request.validate_static()
        if request.reset:
            return
        alive = self.alive_mask()
        for uid in request.enq_ids():
            if (alive & (1 << uid)) and not (request.deq & (1 << uid)):
                raise IllegalStimulusError(
                    f"illegal duplicate enqueue of alive entry {uid} without "
                    f"same-cycle dequeue: enq={request.enq_ports}, deq={request.deq:#x}"
                )
        illegal_ready = request.ready & ~alive & ALL_SLOTS_MASK
        if illegal_ready:
            raise IllegalStimulusError(
                f"io_ready {request.ready:#x} is not a subset of alive mask "
                f"{alive:#x}; non-alive bits={illegal_ready:#x}"
            )

    def evaluate(self, request: BeatRequest) -> BeatPlan:
        """Compute pre/post expectations without mutating model state."""
        self.validate_request(request)
        pre_alive, pre_order = self.snapshot()
        pre_expected = self.expected_output(request.ready, pre_order)
        ever_before = self.ever_enqueued

        if request.reset:
            return BeatPlan(
                reset=True,
                pre_alive=pre_alive,
                pre_order=pre_order,
                pre_expected=pre_expected,
                post_alive=0,
                post_order=(),
                post_expected=0,
                post_legal=True,
                ever_enqueued_before=ever_before,
                appended_ids=(),
            )

        deq = request.deq
        remaining = [uid for uid in pre_order if not (deq & (1 << uid))]
        appended: List[int] = []
        for uid in request.enq_ids():
            if deq & (1 << uid):
                continue  # same-cycle same-ID delete priority
            if uid in remaining:
                raise IllegalStimulusError(
                    f"entry {uid} is still alive after dequeue and cannot be re-enqueued"
                )
            remaining.append(uid)
            appended.append(uid)
        post_order = tuple(remaining)
        post_alive = 0
        for uid in post_order:
            post_alive |= 1 << uid
        post_legal = (request.ready & ~post_alive & ALL_SLOTS_MASK) == 0
        post_expected = (
            self.expected_output(request.ready, post_order) if post_legal else None
        )
        return BeatPlan(
            reset=False,
            pre_alive=pre_alive,
            pre_order=pre_order,
            pre_expected=pre_expected,
            post_alive=post_alive,
            post_order=post_order,
            post_expected=post_expected,
            post_legal=post_legal,
            ever_enqueued_before=ever_before,
            appended_ids=tuple(appended),
        )

    def commit(self, plan: BeatPlan) -> None:
        """Apply a validated plan to the model state after comparison."""
        self.order = list(plan.post_order)
        if plan.reset:
            self.ever_enqueued = 0
        else:
            for uid in plan.appended_ids:
                self.ever_enqueued |= 1 << uid
