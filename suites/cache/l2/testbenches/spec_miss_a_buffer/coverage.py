"""Functional reachability for the spec_miss_a_buffer leaf.

Group and point goals use Toffee's 100% defaults. Each point describes the
legal entry, real observation and independent check that must accompany it.
A hit records an observed class. It does not record a comparison verdict or
close a UID, an OPEN item, or a matrix cell requiring integration evidence.

Formal groups are fresh per DUT case. The environment will call the manual
sampling path from its one Monitor consumer, after collecting the immutable
all-channel snapshot and before the cycle ledger loses its pre-edge state.
The same consumer owns independent comparisons and reports actual completion
separately. No signal binding or second process samples these groups.
Per-point bins use one hit, positive default weight and no ignore rules.
The owner/ready and head/tail crosses list only legal class combinations
and use the same 100% target as every other positive-weight point.
"""

from dataclasses import dataclass

from toffee import Bin, CoverGroupDef, CoverPointDef, Iff

# The immutable sample types are defined in transactions and remain available
# here for existing coverage clients.
from suites.cache.l2.testbenches.spec_miss_a_buffer.transactions import (
    Accepted, CycleSample, Enqueue, Payload, Reservation, ResetSample, Resolve, RoutedCandidate,
)


@dataclass(frozen=True)
class Point:
    name: str
    bins: tuple[str, ...]
    checkpoints: tuple[str, ...]
    trace: str

    def definition(self):
        return CoverPointDef(
            self.name,
            {label: Bin.values(code) for code, label in enumerate(self.bins)},
            iff=Iff(f"present_{self.name}"),
            description=f"{' '.join(self.checkpoints)} | {self.trace}",
        )


# Aligned with the design behavior groups. Multiple observations can support a
# checkpoint, while a checkpoint requiring a different layer has no leaf bin.
POINTS = {
    "G-ADMISSION": (
        Point(
            "acceptance", ("candidate", "ordinary", "blocked"),
            ("C-CANDIDATE-ACCEPT", "C-WINNER"),
            "S-CANDIDATE-ACCEPT S-WINNER | "
            "Legal candidate or ordinary arbitration input, plus a two-accept "
            "backpressure prehistory. At N observe enq valid/ready; decode actual "
            "winner metadata only on fire. Compare against independent packaging "
            "and routing plan. Ordinary fire alone cannot identify a losing candidate.",
        ),
        Point(
            "winner_owner", ("owner_0", "owner_1", "owner_2", "ordinary"),
            ("C-WINNER",),
            "S-WINNER | On N fire compare address and the four winner "
            "metadata fields to the producer case and track the accepted identity.",
        ),
        Point(
            "enqueue_history",
            ("empty_accept", "occupied_accept", "blocked", "resumed_same_payload"),
            ("C-ENQUEUE", "C-WAIT-LOCAL"),
            "S-ENQUEUE | Use actual prior accepts with "
            "target stopped. Compare enq/deq handshakes, ensure blocked offers "
            "create no UID, and drain each real accept. Exact ready policy is OPEN.",
        ),
        Point(
            "input_hold", ("adjacent_blocked_payload_equal",),
            ("C-INPUT-STABILITY",),
            "S-INPUT-STABILITY | Keep one offered payload "
            "under the declared sustained-drive mode. Compare all ten fields on "
            "adjacent blocked edges and at resumed fire. Deliberate corruption "
            "belongs to checker selftest. Winner is unspecified when blocked.",
        ),
    ),
    "G-PAYLOAD": (
        Point(
            "candidate_delivery", ("no_observed_stall", "after_observed_stall"),
            ("C-CANDIDATE-PAYLOAD",),
            "S-CANDIDATE-PAYLOAD | Offer legal, distinguishable "
            "Grow/alias/vaddr/hint/address samples. Compare all ten fields at N "
            "and every valid deq with independent producer packing. Classify "
            "candidate target fire from its actual preceding stall history.",
        ),
        Point(
            "reservation_and_source", ("distinct_full_source",),
            ("C-IDENTITY",),
            "S-IDENTITY | Use identical numeric IDs with different "
            "owners in separate legal histories and nonzero source prefix. At "
            "real target fire retain eight source bits and compare them separately "
            "from the four-bit ID used to associate N+1 resolve. Source/owner "
            "wrong controls exercise the checker independently.",
        ),
        Point(
            "separate_owner_histories", ("same_id_different_owner",),
            ("C-IDENTITY",),
            "S-IDENTITY | Observe actual accepted and authorized deliveries "
            "with the same reservation number and distinct owners across a "
            "controlled local reset. Start an independent producer history on "
            "each side. Compare the three decision-cycle bits and actual full "
            "source in each history. System retirement/reuse still requires "
            "integration evidence.",
        ),
    ),
    "G-RESOLUTION": (
        Point(
            "next_edge",
            ("local_grant", "local_cancel",
             "blocked_without_decision", "ordinary_won_without_decision"),
            ("C-PRODUCER-RESOLVE", "C-RESOLVE"),
            "S-PRODUCER-RESOLVE S-RESOLVE "
            "S-CANDIDATE-ACCEPT | From N local enq fire find the active same "
            "owner/id slot at N+1. Compare decisions to independent S2 conditions "
            "and actual prior accept, then compare the full notification vector "
            "and target effects. For the blocked contrast, check the absence of "
            "that decision; other legal decisions remain allowed.",
        ),
        Point(
            "cancel_with_new_accept", ("distinct_new_accept",),
            ("C-RESOLVE",),
            "S-RESOLVE | Run a legal cancel with a distinct accepted new offer. "
            "Use pre-edge history and actual enq fire. Check absence of canceled "
            "delivery and eventual distinct delivery of the new UID.",
        ),
        Point(
            "invalid_resolve", ("inactive_nonzero",),
            ("C-RESOLVE",),
            "S-RESOLVE | Drive invalid resolve slots carrying nonzero data. "
            "Record the invalid slot bits and check the real local eligibility "
            "and notice against independently accepted and canceled identities.",
        ),
    ),
    "G-DISTRIBUTION": (
        Point(
            "decision_history", ("local_grant", "remote_grant", "local_and_remote"),
            ("C-CROSS-SLICE", "C-RESOLVE"),
            "S-CROSS-SLICE | At N+1 associate valid "
            "slots with prior accepted reservation keys, separately for this "
            "leaf and a different slice. Require an independent remote acceptance "
            "record with N, route and key. Compare actual three-bit notice and "
            "local delivery effects for both decisions. Global matching stays OPEN.",
        ),
    ),
    "G-DELIVERY": (
        Point(
            "no_selection", ("empty", "canceling_head"),
            ("C-HEAD", "C-WAIT-LOCAL"),
            "S-HEAD S-RESOLVE | Establish empty or actual "
            "N acceptance plus legal N+1 cancellation. Observe ready high and "
            "valid low, and check no deq at the edge and no canceled UID later.",
        ),
        Point(
            "eligible_output", ("ordinary_fire", "authorized_fire", "target_stall"),
            ("C-HEAD", "C-WAIT-LOCAL"),
            "S-HEAD S-COMMIT-BACKPRESSURE | Use distinguishable "
            "actual payloads from ordinary or authorized enqueue history. Sample "
            "deq valid/ready and all ten valid fields. Check independently "
            "eligible payload and ledger balance after the true target handshake.",
        ),
        Point(
            "authorization_delivery", ("ready_through_grant", "resumed_after_stall"),
            ("C-COMMIT-BYPASS", "C-WAIT-LOCAL"),
            "S-COMMIT-BACKPRESSURE | Use one actual "
            "accepted head, one-cycle grant and ready-high or multi-edge ready-low "
            "consumer. Associate by UID and actual valid snapshots until target "
            "fire. Compare full data and exactly-once delivery after removing "
            "the decision. Immediate-valid and exact holding rules remain OPEN.",
        ),
    ),
    "G-NOTICE": (
        Point(
            "owner_grant_ready",
            ("owner_0_ready", "owner_0_stopped", "owner_1_ready", "owner_1_stopped",
             "owner_2_ready", "owner_2_stopped"),
            ("C-COMMIT-NOTIFY", "C-IDENTITY"),
            "S-COMMIT-NOTIFY S-IDENTITY | Legal local "
            "N+1 grant crosses owner with actual target ready. Observe valid "
            "resolve, the full three-bit notice and deq handshake; compare notice "
            "to same-key history regardless of target ready. Notice never retires UID.",
        ),
        Point(
            "no_notice", ("local_cancel", "remote_grant", "after_decision"),
            ("C-COMMIT-NOTIFY", "C-CROSS-SLICE"),
            "S-COMMIT-NOTIFY S-CROSS-SLICE | "
            "At cancellation, legal remote grant or after withdrawal, observe "
            "notice and expected unrelated local effects from independent history. "
            "Check all three bits including delayed and extra notice.",
        ),
    ),
    "G-COMPACTION": (
        Point(
            "old_head_and_tail",
            ("head_fire_tail_grant", "head_fire_tail_cancel",
             "head_stall_tail_grant", "head_stall_tail_cancel"),
            ("C-COMPACT",),
            "S-COMPACT | With older authorized head and actual last-edge "
            "candidate tail, cross observed head fire/stall with tail resolve "
            "grant/cancel. Compare output identity, full notice and all survivor "
            "deliveries using the independent ledger after the simultaneous edge.",
        ),
        Point(
            "replace_single_head", ("deq_and_distinct_enq",),
            ("C-COMPACT", "C-ENQUEUE"),
            "S-COMPACT | Start with one older eligible "
            "identity. Require both real handshakes at N and distinct observed "
            "payloads. Check older retirement and new UID's later separate delivery.",
        ),
    ),
    "G-RESET": (
        Point(
            "asserted_history", ("empty", "authorized_stall", "head_and_pending"),
            ("C-RESET",),
            "S-RESET-LOCAL | Sample a settled high reset point between "
            "edges with ports isolated; classify the actual pre-reset acceptance "
            "and stall history. Compare ready, deq valid and all three notice "
            "bits separately under the candidate local reset rule.",
        ),
        Point(
            "recovery", ("first_new_accept", "new_delivery"),
            ("C-RESET",),
            "S-RESET-LOCAL | After an observed controlled reset, sample "
            "new first actual ingress and subsequent target fire. Compare new "
            "payload and absence of stale responses using the pre-reset/new UID "
            "distinction. Cross-interface reset obligations stay OPEN.",
        ),
    ),
    "G-RETURN": (),
}

# These links preserve scope without creating fake observations or lowering
# the groups' targets. Sources, closure conditions and the 65 matrix cells
# live in the accepted design and verification specifications.
OUTSIDE_FORMAL_POINTS = {
    "C-OPEN-CONTRACT-01": ("S-OPEN-CONTRACT", "Interface owner: field and anomaly contract"),
    "C-OPEN-INTENT-01": ("S-OPEN-INTENT", "Design owner: precise timing and ordering"),
    "C-OPEN-PARENT-01": ("S-OPEN-PARENT", "Integration: global matching and ID generations"),
    "C-OPEN-NOTICE-01": ("S-OPEN-NOTICE", "Integration: OR and requester-side A fire"),
    "C-OPEN-RESPONSE-01": ("S-OPEN-RESPONSE", "G-RETURN: downstream service and return path"),
    "C-OPEN-WAIT-01": ("S-OPEN-WAIT", "Consumer and fabric: bounded service and fairness"),
    "C-OPEN-RESET-01": ("S-OPEN-RESET", "Reset/integration: cross-interface generations"),
    "C-RESOLVE-DIAGNOSTIC": (
        "S-RESOLVE-DIAGNOSTIC S-WAIT-TAIL-DIAGNOSTIC",
        "Isolated diagnostic stimuli, no normal-traffic coverage",
    ),
}

GROUP_DEFS = {
    group: CoverGroupDef(group, tuple(point.definition() for point in points))
    for group, points in POINTS.items()
    if points
}


def instantiate_groups(*, capture=True):
    """Return fresh runtime groups for a test case, or isolated selftest groups."""
    return {
        group: definition.instantiate(f"spec_miss_a_buffer.{group}", capture=capture)
        for group, definition in GROUP_DEFS.items()
    }


def _next_decision(sample, accepted_edge, key):
    if not (sample.edge == accepted_edge + 1 and 0 <= key.owner < 3):
        return None
    decision = sample.resolve[key.owner]
    if decision.valid and decision.reservation_id == key.reservation_id:
        return decision
    return None


def _unique_output(sample, live_before):
    """Associate only unambiguous actual data; illegal or mismatched data can fail the checker."""
    if sample.deq is None:
        return None
    matches = tuple(item for item in live_before if item.enq.payload == sample.deq)
    return matches[0] if len(matches) == 1 else None


class FunctionalCoverage:
    """Manual Toffee sample sink for the sole monitor consumer.

    Use one instance per case. Pass the immutable cycle and the independent
    consumer's pre-edge observed acceptance history before ledger updates.
    History contains outstanding local accepts in age order, with no offered,
    canceled, retired or predicted item. Only a source with an independently
    established other-slice accept may populate remote_accepts. A local
    attempted candidate can be supplied to show a blocked or losing offer
    independently of metadata, which has no winner meaning while stalled.

    Enforce independent legality/packaging, all-channel output comparison and
    UID completion in that same consumer/checker. The sampler classifies raw
    snapshot reachability. It cannot supply expected values or check finish.
    For diagnostics/selftests create the sink with capture=False.
    """

    def __init__(self, slice_id: int, *, capture=True):
        if slice_id not in range(4):
            raise ValueError("coverage slice_id must identify one of the four L2 slices")
        self.slice_id = slice_id
        self.groups = instantiate_groups(capture=capture)
        self._codes = {
            (group, point.name, label): code
            for group, points in POINTS.items()
            for point in points
            for code, label in enumerate(point.bins)
        }
        self._previous = None
        self._last_edge = None
        self._grant_ready = {}
        self._stalled = set()
        self._recovering = False
        self._first_after_reset = None
        self._reset_generation = 0
        self._delivered_owners = {}

    def _sample_groups(self, observations):
        values = {}
        for group, point, label in observations:
            value = self._codes[group, point, label]
            fields = values.setdefault(group, {})
            if point in fields:
                raise ValueError(f"duplicate coverpoint sample: {group}/{point}")
            fields[point] = value
        for group, fields in values.items():
            sample = {f"present_{point.name}": point.name in fields for point in POINTS[group]}
            sample.update(fields)
            self.groups[group].sample(sample)

    def sample(
        self,
        current: CycleSample,
        live_before: tuple[Accepted, ...],
        *,
        remote_accepts: tuple[RoutedCandidate, ...] = (),
        unaccepted_candidate: RoutedCandidate | None = None,
        sustained_drive: bool = False,
    ):
        """Sample one normal rising edge, using pre-update observed history.

        sustained_drive only enables the controlled hold observation. It never
        establishes blocked/accepted state or replaces the observed fields.
        """
        if self._last_edge is not None and current.edge <= self._last_edge:
            raise ValueError("duplicate or out-of-order monitor edge in coverage")
        self._last_edge = current.edge
        live_edges = {item.edge for item in live_before}
        self._stalled.intersection_update(live_edges)
        self._grant_ready = {
            edge: ready and current.deq_ready
            for edge, ready in self._grant_ready.items() if edge in live_edges
        }

        previous = self._previous
        local_due = next(
            (item for item in live_before if item.edge + 1 == current.edge
             and item.enq.speculative and not item.enq.committed),
            None,
        )
        local = self._local_decision(current, local_due)
        remote = self._remote_grants(current, remote_accepts, local_due)
        output = _unique_output(current, live_before)
        observations = []
        self._observe_admission(current, previous, live_before, sustained_drive, observations)
        self._observe_resolution(
            current, previous, local, remote, unaccepted_candidate, observations,
        )
        self._observe_delivery(current, live_before, local, output, observations)
        self._observe_compaction(current, live_before, local, output, observations)
        self._observe_recovery(current, output, observations)
        self._sample_groups(observations)
        self._previous = current

    @staticmethod
    def _local_decision(current, due):
        if due is not None:
            decision = _next_decision(current, due.edge, due.enq.reservation)
            if decision is not None:
                return due, decision
        return None

    def _remote_grants(self, current, remote_accepts, local_due):
        owners = set()
        ids = set()
        if local_due is not None:
            owners.add(local_due.enq.reservation.owner)
            ids.add(local_due.enq.reservation.reservation_id)
        grants = []
        for entry in remote_accepts:
            key = entry.reservation
            if (
                entry.edge + 1 != current.edge or entry.slice_id == self.slice_id
                or not entry.has_bound_route()
            ):
                raise ValueError("remote witness must identify a routed other-slice accept at N")
            if key.owner in owners or key.reservation_id in ids:
                raise ValueError("concurrent reservations must have distinct owners and IDs")
            owners.add(key.owner)
            ids.add(key.reservation_id)
            decision = _next_decision(current, entry.edge, key)
            if decision is not None and decision.commit:
                grants.append(key.owner)
        return tuple(grants)

    @staticmethod
    def _observe_admission(current, previous, live_before, sustained_drive, observations):
        if current.enq is None:
            return
        blocked_before = (
            previous is not None and previous.edge + 1 == current.edge
            and previous.enq is not None and not previous.enq_ready
            and previous.enq.payload == current.enq.payload
        )
        if not current.enq_ready:
            observations.extend((
                ("G-ADMISSION", "acceptance", "blocked"),
                ("G-ADMISSION", "enqueue_history", "blocked"),
            ))
            if sustained_drive and blocked_before:
                observations.append(
                    ("G-ADMISSION", "input_hold", "adjacent_blocked_payload_equal")
                )
            return
        entry = current.enq
        key = entry.reservation
        if entry.speculative and not entry.committed and 0 <= key.owner < 3:
            observations.extend((
                ("G-ADMISSION", "acceptance", "candidate"),
                ("G-ADMISSION", "winner_owner", f"owner_{key.owner}"),
            ))
        elif not entry.speculative and entry.committed and key == Reservation(0, 0):
            observations.extend((
                ("G-ADMISSION", "acceptance", "ordinary"),
                ("G-ADMISSION", "winner_owner", "ordinary"),
            ))
        history = "occupied_accept" if live_before else "empty_accept"
        if blocked_before:
            history = "resumed_same_payload"
        observations.append(("G-ADMISSION", "enqueue_history", history))

    def _observe_resolution(
        self, current, previous, local, remote, unaccepted_candidate, observations,
    ):
        if any(not slot.valid and (slot.reservation_id or slot.commit) for slot in current.resolve):
            observations.append(("G-RESOLUTION", "invalid_resolve", "inactive_nonzero"))
        if (
            local is not None and not local[1].commit and current.enq_fire
            and current.enq.payload != local[0].enq.payload
        ):
            observations.append(("G-RESOLUTION", "cancel_with_new_accept", "distinct_new_accept"))
        local_grant = local is not None and local[1].commit
        if local is not None:
            item = local[0]
            kind = "local_grant" if local_grant else "local_cancel"
            observations.append(("G-RESOLUTION", "next_edge", kind))
            if local_grant:
                self._grant_ready[item.edge] = current.deq_ready
                owner = item.enq.reservation.owner
                notice = tuple(i == owner for i in range(3))
                if current.notice == notice:
                    ready = "ready" if current.deq_ready else "stopped"
                    observations.append(("G-NOTICE", "owner_grant_ready", f"owner_{owner}_{ready}"))
        else:
            absence = self._unaccepted_result(current, previous, unaccepted_candidate)
            if absence is not None:
                observations.append(("G-RESOLUTION", "next_edge", absence))

        if local_grant or remote:
            route = (
                "local_and_remote" if local is not None and remote
                else "local_grant" if local_grant else "remote_grant"
            )
            observations.append(("G-DISTRIBUTION", "decision_history", route))
        if not any(current.notice):
            if local is not None and not local_grant:
                observations.append(("G-NOTICE", "no_notice", "local_cancel"))
            elif remote and not local_grant:
                observations.append(("G-NOTICE", "no_notice", "remote_grant"))
            elif (
                previous is not None and previous.edge + 1 == current.edge
                and any(previous.notice) and not any(slot.valid for slot in current.resolve)
            ):
                observations.append(("G-NOTICE", "no_notice", "after_decision"))

    def _unaccepted_result(self, current, previous, witness):
        if witness is None:
            return None
        if not witness.has_bound_route() or witness.slice_id != self.slice_id:
            raise ValueError("unaccepted candidate witness must identify a legal local route")
        if (
            previous is None or previous.edge != witness.edge
            or current.edge != witness.edge + 1 or previous.enq is None
            or _next_decision(current, witness.edge, witness.reservation) is not None
        ):
            return None
        offered = previous.enq
        if not previous.enq_ready and offered.payload.address == witness.address:
            return "blocked_without_decision"
        if (
            previous.enq_fire and not offered.speculative and offered.committed
            and offered.reservation == Reservation(0, 0)
            and offered.payload.address != witness.address
        ):
            return "ordinary_won_without_decision"
        return None

    def _observe_delivery(self, current, live_before, local, output, observations):
        if current.deq is None:
            if current.deq_ready and not live_before:
                observations.append(("G-DELIVERY", "no_selection", "empty"))
            elif current.deq_ready and local is not None and (
                local[0] == live_before[0] and not local[1].commit
            ):
                observations.append(("G-DELIVERY", "no_selection", "canceling_head"))
            return
        if not current.deq_ready:
            observations.append(("G-DELIVERY", "eligible_output", "target_stall"))
            if output is not None:
                self._stalled.add(output.edge)
            return
        if output is None:
            return
        if not output.enq.speculative:
            observations.append(("G-DELIVERY", "eligible_output", "ordinary_fire"))
            return
        if output.edge not in self._grant_ready:
            return

        observations.append(("G-DELIVERY", "eligible_output", "authorized_fire"))
        stalled = output.edge in self._stalled
        history = "after_observed_stall" if stalled else "no_observed_stall"
        observations.append(("G-PAYLOAD", "candidate_delivery", history))
        key = output.enq.reservation
        if current.deq.source > 0xF:
            observations.append(("G-PAYLOAD", "reservation_and_source", "distinct_full_source"))
        owners = self._delivered_owners.setdefault(key.reservation_id, {})
        if any(
            owner != key.owner and generation < self._reset_generation
            for owner, generation in owners.items()
        ):
            observations.append(("G-PAYLOAD", "separate_owner_histories", "same_id_different_owner"))
        owners.setdefault(key.owner, self._reset_generation)
        if stalled and (local is None or local[0] != output):
            observations.append(("G-DELIVERY", "authorization_delivery", "resumed_after_stall"))
        elif self._grant_ready[output.edge]:
            observations.append(("G-DELIVERY", "authorization_delivery", "ready_through_grant"))

    def _observe_compaction(self, current, live_before, local, output, observations):
        if not live_before or output != live_before[0]:
            return
        if output.enq.speculative and output.edge not in self._grant_ready:
            return
        if len(live_before) == 2 and local is not None and local[0] == live_before[1]:
            head = "fire" if current.deq_fire else "stall"
            tail = "grant" if local[1].commit else "cancel"
            observations.append(("G-COMPACTION", "old_head_and_tail", f"head_{head}_tail_{tail}"))
        elif len(live_before) == 1 and current.deq_fire and current.enq_fire:
            if current.enq.payload != current.deq:
                observations.append(("G-COMPACTION", "replace_single_head", "deq_and_distinct_enq"))

    def sample_reset(self, current: ResetSample, live_before: tuple[Accepted, ...]):
        """Record the one assertion snapshot per reset episode from the same consumer."""
        if not current.reset or current.enq_valid or current.deq_ready or any(current.resolve_valid):
            raise ValueError("reset coverage requires a settled, isolated asserted snapshot")
        if not live_before:
            label = "empty"
        elif len(live_before) == 1:
            head = live_before[0]
            if (head.edge in self._stalled
                    and (not head.enq.speculative or head.edge in self._grant_ready)):
                label = "authorized_stall"
            else:
                label = None
        elif (
            len(live_before) == 2 and live_before[1].edge == self._last_edge
            and live_before[1].enq.speculative and not live_before[1].enq.committed
            and live_before[1].edge not in self._grant_ready
        ):
            label = "head_and_pending"
        else:
            label = None
        if label is not None:
            self._sample_groups([("G-RESET", "asserted_history", label)])
        self._grant_ready.clear()
        self._stalled.clear()
        self._previous = None
        self._reset_generation += 1
        self._recovering = True
        self._first_after_reset = None

    def _observe_recovery(self, current, output, observations):
        if not self._recovering:
            return
        if self._first_after_reset is None and current.enq_fire:
            self._first_after_reset = current.edge
            observations.append(("G-RESET", "recovery", "first_new_accept"))
        if current.deq_fire and output is not None and output.edge == self._first_after_reset:
            observations.append(("G-RESET", "recovery", "new_delivery"))
            self._recovering = False
