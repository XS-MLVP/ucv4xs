"""Producer-backed transaction model for public-292ba8ef6 / DefaultConfig.

The contract and its inferred/OPEN boundaries are in the design spec, sections
2–4. In the locked upstream inputs, SpecMissReservation.scala:102–130 and
MissQueue.scala:1316–1342,1640–1669 define candidate.fire, the N+1 handoff and
accurate S2 allocation. CustomL1L2Fabric.scala:137–159,175–218 binds the routed
winner and broadcasts decisions. The generated parent fixes the full TL source
and route encoding, which the transaction types preserve separately from the
four-bit reservation ID. S2 compares 64-byte physical blocks, including for
byte-offset requests. The test UID distinguishes generations and is never
inferred from the reservation key.

A single ledger tracks local UIDs. Only a checked enqueue handshake starts a
local accepted generation. Explicit remote accepts can explain a broadcast but
never confer local eligibility. A committed UID can remain eligible under
backpressure until a checked output handshake. The model gives the checker a
set of allowed outputs. It leaves capacity, FIFO selection, exact release
timing, cross-interface reset behavior, and end-to-end service OPEN.
"""

from dataclasses import dataclass

from suites.cache.l2.testbenches.spec_miss_a_buffer.transactions import (
    Accepted, Offer, Payload, RemoteAccept, Resolve, RoutedCandidate, S2Allocation,
    candidate_channel, candidate_slice, candidate_source,
)


_OUTSTANDING_STATES = ("offered", "pending", "eligible")


class StimulusError(ValueError):
    """A supplied history or drive falls outside the declared test contract."""


class CompletionError(AssertionError):
    """An offered or accepted UID remains unsettled at case completion."""


@dataclass
class _Entry:
    offer: Offer
    accepted: Accepted | None = None
    state: str = "offered"
    attempted: RoutedCandidate | None = None


@dataclass(frozen=True)
class EdgeExpectation:
    """Allowed effects for one normal edge, derived from the planned inputs."""

    notice: tuple[bool, bool, bool]
    deliverable: dict[str, Payload]
    cancelled: str | None


class ReferenceModel:
    """Predict from the producer plan and prior checked handshakes."""

    def __init__(self, slice_id: int):
        if type(slice_id) is not int or not 0 <= slice_id < 4:
            raise StimulusError("slice_id must be an integer from 0 to 3")
        self.slice_id = slice_id
        self.edge = 0
        self._entries: dict[str, _Entry] = {}
        self._pending: str | None = None
        self._remote: tuple[RemoteAccept, ...] = ()
        self._attempt: RoutedCandidate | None = None
        self._hold: tuple[str, Payload] | None = None

    @property
    def held_offer(self):
        return self._hold

    @property
    def remote_routes(self):
        return tuple(item.route for item in self._remote)

    @property
    def unaccepted_attempt(self):
        return self._attempt

    def check_offer(self, offer: Offer | None, attempt: RoutedCandidate | None):
        """Check producer metadata and UID reuse after the hold comparison."""
        if offer is None:
            return
        entry = self._entries.get(offer.uid)
        enq = offer.enq
        if entry is not None:
            if entry.state != "offered" or entry.offer.enq.payload != enq.payload:
                raise StimulusError(f"{offer.uid}: UID reused or offered payload changed")
            if entry.attempted is None:
                if entry.offer.enq != enq:
                    raise StimulusError(f"{offer.uid}: changed metadata without a blocked candidate history")
            else:
                key = enq.reservation if enq.speculative else None
                if attempt is not None and attempt.address == enq.payload.address:
                    key = attempt.reservation
                if key != entry.attempted.reservation:
                    raise StimulusError(f"{offer.uid}: blocked candidate retry changed its reservation")
        if enq.speculative:
            payload = enq.payload
            channel = candidate_channel(payload.address)
            source = candidate_source(channel, enq.reservation.reservation_id)
            if self.slice_id != candidate_slice(channel, payload.address) or payload.source != source:
                raise StimulusError(f"{offer.uid}: candidate source/address does not bind to this slice")

    def _reservation_history(self):
        history = {
            item.route.reservation.owner: (item.route.reservation, item.route.address, item.alias)
            for item in self._remote
        }
        if self._pending is not None:
            enq = self._entries[self._pending].offer.enq
            history[enq.reservation.owner] = (enq.reservation, enq.payload.address, enq.payload.alias)
        return history

    def resolve_slots(self, allocations, inactive):
        """Compute the planned N+1 broadcast from N's independently known accepts."""
        if (not isinstance(allocations, (tuple, list)) or len(allocations) != 3
                or not isinstance(inactive, (tuple, list)) or len(inactive) != 3
                or any(not isinstance(slot, Resolve) or slot.valid for slot in inactive)):
            raise StimulusError("resolve requires three owner slots and invalid Resolve values")
        history = self._reservation_history()
        slots = list(inactive)
        for owner, allocation in enumerate(allocations):
            if (owner in history) != (allocation is not None):
                raise StimulusError(
                    f"edge {self.edge + 1} owner {owner}: S2 evidence must match a prior-edge accept"
                )
            if allocation is not None:
                if not isinstance(allocation, S2Allocation) or allocation.reservation.owner != owner:
                    raise StimulusError(f"owner {owner}: expected S2Allocation for this owner slot")
                key, address, alias = history[owner]
                # A wrong S2 ID, block or alias cancels the original reservation.
                commit = allocation.authorizes(key, address, alias)
                slots[owner] = Resolve(True, key.reservation_id, commit)
        return tuple(slots)

    def check_routes(self, offer, remote_accepts, attempt):
        """Check supplied upstream history before any leaf drive or clock advance."""
        if not isinstance(remote_accepts, (tuple, list)):
            raise StimulusError("remote_accepts must be a sequence of RemoteAccept records")
        edge = self.edge + 1
        candidates = []
        channels = []
        if offer is not None and offer.enq.speculative:
            enq = offer.enq
            candidates.append((enq.reservation, enq.payload.address))
            channels.append(self.slice_id % 2)
        for item in remote_accepts:
            if not isinstance(item, RemoteAccept):
                raise StimulusError("remote_accepts requires RemoteAccept records")
            route = item.route
            if not route.has_bound_route() or route.edge != edge or route.slice_id == self.slice_id:
                raise StimulusError("remote decision history requires a distinct routed acceptance at N")
            candidates.append((route.reservation, route.address))
            channels.append(route.channel)
        if len(set(channels)) != len(channels):
            raise StimulusError("only one accepted candidate per producer channel per edge")

        expected_acceptance = True if offer is not None and offer.enq.speculative else None
        if attempt is not None:
            if (
                not attempt.has_bound_route()
                or attempt.edge != edge or attempt.slice_id != self.slice_id
                or offer is None or offer.enq.speculative
            ):
                raise StimulusError("attempt witness requires a local route at N and a no-winner offer")
            candidates.append((attempt.reservation, attempt.address))
            payload = offer.enq.payload
            expected_acceptance = payload.address != attempt.address
            if not expected_acceptance:
                try:
                    payload.check_candidate_encoding()
                except ValueError as error:
                    raise StimulusError(str(error)) from error
                if payload.source != candidate_source(attempt.channel, attempt.reservation.reservation_id):
                    raise StimulusError("blocked candidate source does not bind to its attempt")

        if offer is not None and not offer.enq.speculative:
            prefix = offer.enq.payload.source >> 6
            if prefix in (0, 1) and 1 - prefix in channels:
                raise StimulusError("ordinary DCache offer conflicts with a remote acceptance on its channel")

        keys = [key for key, _ in candidates]
        blocks = [address for _, address in candidates]
        if len({key.owner for key in keys}) != len(keys) or len(
            {key.reservation_id for key in keys}
        ) != len(keys):
            raise StimulusError("concurrent producer reservations require distinct owners and IDs")
        if len(set(blocks)) != len(blocks):
            raise StimulusError("concurrent producer candidates require distinct blocks")
        for key, address, _ in self._reservation_history().values():
            if address in blocks or any(new.reservation_id == key.reservation_id for new in keys):
                raise StimulusError("candidate reused the block or ID of a reservation still due")
        return expected_acceptance

    def predict(self, resolve: tuple[Resolve, Resolve, Resolve]) -> EdgeExpectation:
        """Project local effects before taking any current-edge observation."""
        if len(resolve) != 3:
            raise StimulusError("planned resolve requires three owner slots")
        history = self._reservation_history()
        for owner, slot in enumerate(resolve):
            prior = history.get(owner)
            expected_id = None if prior is None else prior[0].reservation_id
            planned_id = slot.reservation_id if slot.valid else None
            if planned_id != expected_id:
                raise StimulusError(
                    f"edge {self.edge + 1} owner {owner}: planned resolve must bind to the prior-edge accept"
                )

        notice = [False] * 3
        deliverable = {
            uid: entry.offer.enq.payload
            for uid, entry in self._entries.items()
            if entry.state == "eligible"
        }
        cancelled = None
        if self._pending is not None:
            enq = self._entries[self._pending].offer.enq
            owner = enq.reservation.owner
            if resolve[owner].commit:
                notice[owner] = True
                deliverable[self._pending] = enq.payload
            else:
                cancelled = self._pending
        return EdgeExpectation(tuple(notice), deliverable, cancelled)

    def check_payload_reuse(self, offer, resolve, ready, must_accept):
        if ready or must_accept is not True:
            return
        if offer.enq.payload in self.predict(resolve).deliverable.values():
            raise StimulusError("duplicate live payload would make the outgoing UID ambiguous")

    def live_accepts(self):
        return tuple(
            entry.accepted for entry in self._entries.values()
            if entry.state in ("pending", "eligible")
        )

    def record_edge(
        self, offer: Offer | None, expected: EdgeExpectation, *, enq_fire: bool,
        delivered: str | None, sustained: bool, remote_accepts: tuple[RemoteAccept, ...],
        attempt: RoutedCandidate | None,
    ) -> str | None:
        """Apply the projected effects and record only handshakes the checker verified."""
        if self._pending is not None:
            entry = self._entries[self._pending]
            entry.state = "cancelled" if expected.cancelled == self._pending else "eligible"
        if delivered is not None:
            self._entries[delivered].state = "delivered"

        self.edge += 1
        self._pending = None
        was_held = self._hold is not None
        self._hold = None
        self._remote = remote_accepts
        self._attempt = attempt
        if offer is None:
            return None

        entry = self._entries.setdefault(offer.uid, _Entry(offer))
        if enq_fire:
            entry.offer = offer
            entry.accepted = Accepted(self.edge, offer.enq)
            entry.state = "pending" if offer.enq.speculative else "eligible"
            self._pending = offer.uid if offer.enq.speculative else None
            return offer.uid

        if attempt is not None and attempt.address == offer.enq.payload.address:
            entry.attempted = attempt
        if sustained or was_held:
            self._hold = (offer.uid, offer.enq.payload)
        return None

    def record_reset(self):
        """End the isolated local test history at a checked reset assertion."""
        for entry in self._entries.values():
            if entry.state in _OUTSTANDING_STATES:
                entry.state = "reset-discarded"
        self._pending = self._attempt = self._hold = None
        self._remote = ()
        self.edge += 1

    def withdraw(self, uid):
        if not isinstance(uid, str) or uid not in self._entries or self._entries[uid].state != "offered":
            raise StimulusError(f"{uid}: no withdrawable offer")
        if self._hold is not None and self._hold[0] == uid:
            raise StimulusError(f"{uid}: a sustained offer must be held until acceptance or reset")
        self._entries[uid].state = "withdrawn"

    @property
    def obligations(self):
        return {uid: entry.state for uid, entry in self._entries.items()
                if entry.state in _OUTSTANDING_STATES}

    @property
    def resolutions_due(self):
        return self._pending is not None or bool(self._remote)

    def check_complete(self):
        outstanding = self.obligations
        if outstanding or self.resolutions_due:
            raise CompletionError(f"unsettled UIDs: {outstanding}; resolve due: {self.resolutions_due}")

    def status(self, uid):
        return self._entries[uid].state
