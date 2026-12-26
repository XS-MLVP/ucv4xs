"""Independent cycle model and checker for EnterSbufferQueue.

Expected values come from the design-spec requirements and a software FIFO
ledger keyed by environment UID; they never read DUT internal registers such
as allocated_*, entries_*, enqPtrVec_* or deqPtrVec_*.  Comparison uses a Toffee
Scoreboard on immutable per-cycle expectations/observations.

Relevant checkpoints: C-RESET, C-ADMIT, C-ADMIT-ACCEPT, C-ORDER, C-COMPACT,
C-NO-BYPASS, C-EMPTY, C-HOLD, C-REUSE, C-REUSE-FULL, C-CREDIT,
C-CREDIT-SPLIT, C-CREDIT-SAME-CYCLE, C-PAYLOAD, C-IDLE, C-CONCURRENT,
C-THROUGHPUT.  The single CycleSnapshot produced by the environment monitor is
the only observation path and is also the snapshot future coverage sampling
must consume.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from toffee import Scoreboard

from coverage import EnterSbufferCoverageSampler
from transactions import (
    CompletedTransfer,
    CycleSnapshot,
    EnvironmentProtocolError,
    InputOffer,
    LegalDomainError,
    Payload,
    Request,
)


@dataclass(frozen=True)
class CheckedCycle:
    """Comparable DUT outputs for one pre-edge cycle."""

    reset: int
    in_ready: tuple[int, int]
    out_valid: tuple[int, int]
    out_payload: tuple[Payload | None, Payload | None]
    deq_ptr_move: tuple[int, int]
    empty: int


class EnterSbufferReferenceModel:
    """Independent two-entry ordered request queue and credit ledger."""

    def __init__(self) -> None:
        self.queue: list[Request] = []
        self.offered: dict[int, Request] = {}
        self.accepted: dict[int, Request] = {}
        self.completed: dict[int, CompletedTransfer] = {}
        self.cancelled: dict[int, Request] = {}
        self.reset_events: int = 0
        self.cycles_checked: int = 0

    def set_offer(self, offer: InputOffer | None) -> None:
        if offer is None:
            return
        uids = [request.uid for _, request in offer.lanes]
        if len(uids) != len(set(uids)):
            raise EnvironmentProtocolError(f"duplicate UID in one offer: {uids}")
        for _, request in offer.lanes:
            previous = self.offered.get(request.uid)
            if previous is not None and previous != request:
                raise EnvironmentProtocolError(
                    f"UID {request.uid} reused with different request data"
                )
            if request.uid in self.accepted or request.uid in self.completed:
                raise EnvironmentProtocolError(
                    f"UID {request.uid} already entered the accepted ledger"
                )
            self.offered.setdefault(request.uid, request)

    def _expected_for_reset(self, snapshot: CycleSnapshot) -> CheckedCycle:
        actual = self._actual_view(snapshot)
        return CheckedCycle(
            reset=1,
            in_ready=(1, 1),
            out_valid=(0, 0),
            out_payload=(None, None),
            deq_ptr_move=(0, 0),
            empty=1,
        )

    def _expected_for_normal(self, snapshot: CycleSnapshot) -> CheckedCycle:
        n = len(self.queue)
        expected_valid = (1 if n >= 1 else 0, 1 if n >= 2 else 0)
        out_ready = snapshot.out_ready
        d = sum(1 for lane in (0, 1) if expected_valid[lane] and out_ready[lane])
        capacity = 2 - n + d
        expected_ready = (
            1 if capacity >= 1 else 0,
            1 if capacity >= 2 else 0,
        )
        expected_payload: list[Payload | None] = [None, None]
        if n >= 1:
            expected_payload[0] = self.queue[0].payload
        if n >= 2:
            expected_payload[1] = self.queue[1].payload
        expected_dpm = tuple(
            1
            if expected_valid[lane] and out_ready[lane] and self.queue[lane].credit
            else 0
            for lane in (0, 1)
        )
        return CheckedCycle(
            reset=0,
            in_ready=expected_ready,
            out_valid=expected_valid,
            out_payload=(expected_payload[0], expected_payload[1]),
            deq_ptr_move=expected_dpm,
            empty=1 if n == 0 else 0,
        )

    @staticmethod
    def _actual_view(snapshot: CycleSnapshot) -> CheckedCycle:
        actual_payload: list[Payload | None] = [None, None]
        for lane in (0, 1):
            if snapshot.out_valid[lane]:
                actual_payload[lane] = snapshot.out_payload[lane]
        return CheckedCycle(
            reset=snapshot.reset,
            in_ready=snapshot.in_ready,
            out_valid=snapshot.out_valid,
            out_payload=(actual_payload[0], actual_payload[1]),
            deq_ptr_move=snapshot.deq_ptr_move,
            empty=snapshot.empty,
        )

    def expected(self, snapshot: CycleSnapshot) -> CheckedCycle:
        if snapshot.reset:
            return self._expected_for_reset(snapshot)
        if snapshot.in_valid[1] and not snapshot.in_valid[0]:
            raise LegalDomainError(
                "illegal input valid prefix observed: lane1 valid without lane0 valid"
            )
        return self._expected_for_normal(snapshot)

    def _apply_reset(self) -> list[int]:
        aborted = [request.uid for request in self.queue]
        for request in self.queue:
            self.cancelled[request.uid] = request
        self.queue.clear()
        self.reset_events += 1
        return aborted

    def _validate_offer_matches_snapshot(
        self, snapshot: CycleSnapshot, offer: InputOffer | None
    ) -> None:
        for lane in (0, 1):
            request = None if offer is None else offer.request_for_lane(lane)
            expected_valid = 0 if request is None else 1
            if snapshot.in_valid[lane] != expected_valid:
                raise EnvironmentProtocolError(
                    f"tick {snapshot.tick} lane {lane} input valid "
                    f"{snapshot.in_valid[lane]} does not match driver offer "
                    f"{expected_valid}"
                )
            if request is None:
                continue
            if snapshot.in_payload[lane] != request.payload:
                raise EnvironmentProtocolError(
                    f"tick {snapshot.tick} lane {lane} input payload "
                    f"{snapshot.in_payload[lane]} does not match offered "
                    f"{request.payload}"
                )
            if lane == 0:
                if snapshot.in_credit[0] != int(request.credit):
                    raise EnvironmentProtocolError(
                        f"tick {snapshot.tick} lane 0 credit "
                        f"{snapshot.in_credit[0]} != offered {int(request.credit)}"
                    )
            elif snapshot.in_credit[1] != 1:
                raise EnvironmentProtocolError(
                    "lane 1 credit must be observed as fixed true"
                )

    def step(self, snapshot: CycleSnapshot, offer: InputOffer | None) -> CheckedCycle:
        expected = self.expected(snapshot)
        if snapshot.reset:
            self._apply_reset()
            self.cycles_checked += 1
            return expected

        self._validate_offer_matches_snapshot(snapshot, offer)

        # Update the ledger only after all checks for this cycle are complete.
        # Simultaneous output fires consume old entries from the front first,
        # then newly accepted inputs append in lane order.
        output_fire = [
            lane
            for lane in (0, 1)
            if snapshot.out_valid[lane] and snapshot.out_ready[lane]
        ]
        if 1 in output_fire and 0 not in output_fire:
            raise LegalDomainError(
                "output lane1 fired without output lane0 firing"
            )
        for lane in output_fire:
            if not self.queue:
                raise EnvironmentProtocolError(
                    f"tick {snapshot.tick} output lane {lane} fired with empty ledger"
                )
            request = self.queue.pop(0)
            transfer = CompletedTransfer(
                tick=snapshot.tick,
                lane=lane,
                request=request,
                payload=snapshot.out_payload[lane],
            )
            if request.uid in self.completed:
                raise EnvironmentProtocolError(
                    f"UID {request.uid} completed more than once"
                )
            self.completed[request.uid] = transfer

        accepted_requests: list[Request] = []
        for lane in (0, 1):
            if snapshot.in_valid[lane] and snapshot.in_ready[lane]:
                request = None if offer is None else offer.request_for_lane(lane)
                if request is None:
                    raise EnvironmentProtocolError(
                        f"tick {snapshot.tick} lane {lane} accepted without offer"
                    )
                accepted_requests.append(request)
        for request in accepted_requests:
            if request.uid in self.accepted or request.uid in self.completed:
                raise EnvironmentProtocolError(
                    f"UID {request.uid} accepted more than once"
                )
            self.accepted[request.uid] = request
            self.queue.append(request)
        if len(self.queue) > 2:
            raise EnvironmentProtocolError(
                f"model queue capacity exceeded: {[r.uid for r in self.queue]}"
            )
        self.cycles_checked += 1
        return expected


class EnterSbufferChecker:
    """Compare model-expected outputs against the immutable cycle snapshot."""

    def __init__(self, *, coverage: Any | None = None) -> None:
        self.model = EnterSbufferReferenceModel()
        self.scoreboard = Scoreboard("entersbufferqueue_cycle")
        self.coverage = coverage
        self.coverage_sampler = (
            EnterSbufferCoverageSampler(coverage)
            if coverage is not None
            else None
        )
        self._active_offer: InputOffer | None = None
        self.first_error: BaseException | None = None
        self.snapshots: list[CycleSnapshot] = []

    @property
    def completed(self) -> tuple[CompletedTransfer, ...]:
        return tuple(self.model.completed.values())

    @property
    def queue_uids(self) -> tuple[int, ...]:
        return tuple(request.uid for request in self.model.queue)

    @property
    def offered_uids(self) -> tuple[int, ...]:
        return tuple(self.model.offered)

    @property
    def accepted_uids(self) -> tuple[int, ...]:
        return tuple(self.model.accepted)

    @property
    def completed_uids(self) -> tuple[int, ...]:
        return tuple(self.model.completed)

    @property
    def cancelled_uids(self) -> tuple[int, ...]:
        return tuple(self.model.cancelled)

    def set_active_offer(self, offer: InputOffer | None) -> None:
        self.model.set_offer(offer)
        self._active_offer = offer

    def record_reset_phase(self, assert_phase: str, release_phase: str) -> None:
        if self.coverage_sampler is not None:
            self.coverage_sampler.record_reset_phase(assert_phase, release_phase)

    def record_domain_event(self, event: str) -> None:
        if self.coverage_sampler is not None:
            self.coverage_sampler.on_domain_event(event)

    def observe(self, snapshot: CycleSnapshot) -> None:
        if self.first_error is not None:
            return
        try:
            pre_queue = tuple(self.model.queue)
            expected = self.model.expected(snapshot)
            actual = self.model._actual_view(snapshot)
            self.scoreboard.check(expected=expected, actual=actual)
            self.model.step(snapshot, self._active_offer)
            if self.coverage_sampler is not None:
                self.coverage_sampler.on_cycle(
                    snapshot, pre_queue, self._active_offer, self.model
                )
            self.snapshots.append(snapshot)
            if len(self.snapshots) > 8:
                del self.snapshots[:-8]
        except BaseException as error:
            self.first_error = error
            raise

    def assert_drained(self) -> None:
        if self.first_error is not None:
            raise AssertionError(
                f"checker recorded an earlier failure: {self.first_error}"
            ) from self.first_error
        if self._active_offer is not None and self._active_offer.lanes:
            raise AssertionError(
                "input offer is still active at finish; driver must withdraw it"
            )
        if self.model.queue:
            detail = ", ".join(
                f"UID {request.uid}" for request in self.model.queue
            )
            raise AssertionError(
                f"accepted requests still outstanding at finish: {detail}"
            )
        resolved = set(self.model.completed) | set(self.model.cancelled)
        missing = sorted(set(self.model.accepted) - resolved)
        if missing:
            raise AssertionError(f"accepted UIDs never completed: {missing}")

    def ledger(self) -> dict[str, Any]:
        return {
            "offered": len(self.model.offered),
            "accepted": len(self.model.accepted),
            "completed": len(self.model.completed),
            "cancelled": len(self.model.cancelled),
            "outstanding": len(self.model.queue),
            "cycles_checked": self.model.cycles_checked,
            "checks": self.scoreboard.status.checked,
            "passed": self.scoreboard.status.passed,
        }

    def reset_model(self) -> None:
        self.model = EnterSbufferReferenceModel()
        self._active_offer = None
        self.first_error = None
        self.snapshots.clear()
        if self.coverage is not None:
            self.coverage_sampler = EnterSbufferCoverageSampler(self.coverage)
