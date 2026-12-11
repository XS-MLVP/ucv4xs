"""Input-only RTL2Spec characterization of the settled Arbiter16_CHIDAT leaf.

See docs/spec/verification/arbiter.md for clause provenance, scope and fixed
controls. The history accounts for producer offers under provisional ENV-001
and ENV-002. The leaf prediction itself has no state.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from suites.cache.l2.testbenches.arbiter.transactions import InputFrame, LANES, Payload, SampleKind, Transfer, UID, lanes_in


@dataclass(frozen=True, slots=True)
class LeafExpectation:
    winner: int | None
    ready_lanes: tuple[int, ...]
    out_payload: Payload
    ingress_accepts: tuple[int, ...]
    egress_accept: bool

    @property
    def out_valid(self) -> int:
        return int(self.winner is not None)


def predict_leaf(frame: InputFrame) -> LeafExpectation:
    """Predict raw leaf pins and both accept predicates from one complete frame."""
    if type(frame) is not InputFrame:
        raise TypeError("evaluate requires an InputFrame")
    winner = min(lanes_in(frame.valid_mask), default=None)
    raw_lane = LANES[-1] if winner is None else winner
    ready_lanes = tuple(range(raw_lane + 1)) if frame.ready else ()
    ingress_accepts = (winner,) if frame.ready and winner is not None else ()
    return LeafExpectation(winner, ready_lanes, frame.lane_payloads[raw_lane],
                           ingress_accepts, bool(ingress_accepts))


@dataclass(frozen=True, slots=True)
class PlannedSample:
    sequence: int
    frame: InputFrame
    kind: SampleKind
    leaf: LeafExpectation
    offers: tuple[Transfer, ...]
    transfers: tuple[Transfer, ...]
    _owner: object = field(repr=False, compare=False)


class ArbiterModel:
    """Predict from authored intent and advance a bounded producer history.

    ``prepare`` freezes the next expected sample without advancing. ``commit``
    takes that plan from this model and consumes one slot. A model-only caller
    can commit successive authored plans directly. The live checker commits
    only once its comparisons succeed.
    """

    def __init__(self, *, sample_budget: int):
        if type(sample_budget) is not int or sample_budget <= 0:
            raise ValueError("sample_budget must be a positive integer")
        self._budget = sample_budget
        self._owner = object()
        self._sequence = 0
        self._history = None
        self._pending: dict[int, Transfer] = {}
        self._issued: set[UID] = set()
        self._completed: set[UID] = set()
        self._idle_tail = 0
        self._finished = False

    @property
    def issued_uids(self) -> frozenset[UID]:
        return frozenset(self._issued)

    @property
    def finished(self) -> bool:
        return self._finished

    def require_sample_slot(self) -> None:
        if self._finished or self._sequence >= self._budget:
            raise AssertionError("CK-API sample budget exhausted or checker finished")

    def prepare(self, frame: InputFrame, *, kind: SampleKind = SampleKind.SNAPSHOT,
                offers: Mapping[int, UID] | None = None) -> PlannedSample:
        self.require_sample_slot()
        if type(frame) is not InputFrame:
            raise TypeError("evaluate requires an InputFrame")
        if not isinstance(kind, SampleKind):
            raise TypeError("kind must be a SampleKind")
        history = kind is SampleKind.HISTORY
        if self._history is not None and self._history != history:
            raise ValueError("history and independent probes require separate checkers")
        if not history and offers is not None:
            raise ValueError("independent probes do not carry UIDs")
        plan = self._plan_offers(frame, offers) if history else {}
        leaf = predict_leaf(frame)
        transfers = tuple(plan[lane] for lane in leaf.ingress_accepts) if history else ()
        return PlannedSample(self._sequence, frame, kind, leaf, tuple(plan.values()),
                             transfers, self._owner)

    def _plan_offers(self, frame, offers):
        if not isinstance(offers, Mapping):
            raise TypeError("CK-API history requires an offers mapping (empty for idle)")
        offers = dict(offers)
        requested = lanes_in(frame.valid_mask)
        if any(type(lane) is not int or lane not in LANES for lane in offers):
            raise ValueError("CK-API offer lane must be an integer in 0..15")
        if set(offers) != set(requested):
            raise ValueError("CK-API history requires exactly one UID for every valid lane")
        if any(type(uid) not in (int, str) for uid in offers.values()):
            raise ValueError("CK-API UID must be an integer or string")
        if len(set(offers.values())) != len(offers):
            raise AssertionError("CK-API duplicate UID on active lanes")
        plan = {lane: Transfer(lane, offers[lane], frame.lane_payloads[lane]) for lane in requested}
        for lane, offer in self._pending.items():
            if lane not in plan:
                raise AssertionError(f"CK-API pending offer withdrawn on lane {lane}")
            if plan[lane] != offer:
                raise AssertionError(f"CK-API pending offer changed on lane {lane}")
        for lane, offer in plan.items():
            if lane not in self._pending and offer.uid in self._issued:
                raise AssertionError(f"CK-API previously issued UID {offer.uid!r} reused")
        return plan

    def require_current(self, sample: PlannedSample) -> None:
        self.require_sample_slot()
        if sample._owner is not self._owner or sample.sequence != self._sequence:
            raise AssertionError("CK-API stale or foreign prepared sample")

    def commit(self, sample: PlannedSample) -> None:
        """Advance using the plan alone. Call with the current result of prepare."""
        self.require_current(sample)
        history = sample.kind is SampleKind.HISTORY
        if history:
            self._issued.update(offer.uid for offer in sample.offers)
            self._pending = {offer.lane: offer for offer in sample.offers
                             if offer.lane not in sample.leaf.ingress_accepts}
            self._completed.update(event.uid for event in sample.transfers)
            self._idle_tail = self._idle_tail + 1 if not sample.offers and sample.frame.ready else 0
        self._history = history
        self._sequence += 1

    def finish(self) -> None:
        """Check model obligations without advancing or clearing the history."""
        if not self._sequence:
            raise AssertionError("CK-API no checked samples")
        if self._history:
            if self._pending or self._issued != self._completed:
                raise AssertionError("CK-API incomplete UID ledger at finish")
            if self._idle_tail < 2:
                raise AssertionError("CK-API two checked ready-high idle tail samples required")
        self._finished = True
