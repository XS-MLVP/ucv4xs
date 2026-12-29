"""Fixed-answer controls for the reference model used by CycleChecker.

The producer-side samples use the locked operator inputs for public-292ba8ef6
DefaultConfig: SpecMissReservation.scala:102–130, MissQueue.scala:1316–1342 and
1640–1669, and CustomL1L2Fabric.scala:137–218. The parent route and source
prefix come from CustomL1L2Fabric.sv:715–726 and 777–786. See design spec
sections 2–4 for source status and OPEN requirements.

These cases fix N, N+1 and the local eligibility/UID consequences. They leave
exact output selection and release cycle, capacity, reset-crossing behavior and
system completion to the contracts and observations required by the design spec.
Remote accepts in these tests are declared producer history.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.spec_miss_a_buffer.model import CompletionError, StimulusError
from suites.cache.l2.testbenches.spec_miss_a_buffer.transactions import (
    NO_ALLOCATIONS, NO_RESOLVES, Enqueue, Offer, Payload, RemoteAccept, Reservation,
    Resolve, RoutedCandidate, S2Allocation,
)


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

LOCAL_PAYLOAD = Payload(
    opcode=6, param=1, size=6, source=0x43, address=0x80000100,
    req_source=2, alias=0, vaddr=4, need_hint=True, corrupt=False,
)
LOCAL = Offer("local", Enqueue(LOCAL_PAYLOAD, True, False, Reservation(1, 3)))
REMOTE = RemoteAccept(
    RoutedCandidate(
        edge=1, reservation=Reservation(2, 7), channel=1, address=0x800002C0,
        slice_id=3, evidence="Fixed producer history: distinct channel-1 candidate accepted at N",
    ),
    alias=0,
)
LOCAL_S2 = S2Allocation(
    reservation=Reservation(1, 3), address=0x80000118, alias=0, valid=True,
    speculative=True, target_available=True, rejected=False, existing_or_merge=False,
    conflict_winner=True, wbq_blocked=False, cancelled=False, wfi=False,
)
REMOTE_S2 = replace(LOCAL_S2, reservation=Reservation(2, 7), address=0x800002D8)

QUIET = (False, False, False)
LOCAL_NOTICE = (False, True, False)
IDLE = Resolve(False, 0, False)
LOCAL_GRANT = Resolve(True, 3, True)
LOCAL_CANCEL = Resolve(True, 3, False)
REMOTE_GRANT = Resolve(True, 7, True)
# These bits share the local ID and request a commit while valid is low.
POISON = Resolve(False, 3, True)
INACTIVE = (POISON, IDLE, IDLE)


def assert_projection(result, *, notice=QUIET, deliverable=None, cancelled=None):
    assert result.notice == notice
    assert result.deliverable == ({} if deliverable is None else deliverable)
    assert result.cancelled == cancelled


def record(model, projection, *, offer=None, enq_fire=False, delivered=None,
           remote_accepts=(), attempt=None):
    """Apply explicitly supplied handshake facts at the model boundary."""
    return model.record_edge(
        offer, projection, enq_fire=enq_fire, delivered=delivered,
        sustained=False, remote_accepts=remote_accepts, attempt=attempt,
    )


def capture_local(model, *, remote_accepts=()):
    """N has an actual local handshake and an independently supplied peer if used."""
    assert model.edge == 0
    assert not model.resolutions_due
    assert model.obligations == {}
    model.check_offer(LOCAL, None)
    assert model.check_routes(LOCAL, remote_accepts, None) is True
    slots = model.resolve_slots(NO_ALLOCATIONS, INACTIVE)
    assert slots == (POISON, IDLE, IDLE)
    projection = model.predict(slots)
    assert_projection(projection)
    assert record(
        model, projection, offer=LOCAL, enq_fire=True, remote_accepts=remote_accepts,
    ) == "local"
    assert model.edge == 1
    assert model.obligations == {"local": "pending"}
    assert model.resolutions_due


def settle_local(model):
    """Keep the authorized UID eligible until an explicitly supplied handshake."""
    held = {"local": LOCAL_PAYLOAD}
    for _ in range(2):
        projection = model.predict(NO_RESOLVES)
        assert_projection(projection, deliverable=held)
        assert projection.deliverable["local"].source == 0x43
        record(model, projection)
    assert model.obligations == {"local": "eligible"}
    with pytest.raises(CompletionError, match=r"unsettled UIDs: .*local.*eligible"):
        model.check_complete()

    projection = model.predict(NO_RESOLVES)
    assert_projection(projection, deliverable=held)
    record(model, projection, delivered="local")
    assert model.status("local") == "delivered"
    assert_projection(model.predict(NO_RESOLVES))
    model.check_complete()


@pytest.mark.parametrize(
    ("local_s2", "decision", "notice", "deliverable", "cancelled"),
    [
        pytest.param(LOCAL_S2, LOCAL_GRANT, LOCAL_NOTICE, {"local": LOCAL_PAYLOAD}, None,
                     id="same-block-byte-offset-grants"),
        pytest.param(replace(LOCAL_S2, reservation=Reservation(1, 4)), LOCAL_CANCEL,
                     QUIET, {}, "local", id="different-s2-id"),
        pytest.param(replace(LOCAL_S2, address=0x80000140), LOCAL_CANCEL,
                     QUIET, {}, "local", id="next-physical-block"),
        pytest.param(replace(LOCAL_S2, alias=1), LOCAL_CANCEL,
                     QUIET, {}, "local", id="different-alias"),
        *[
            pytest.param(replace(LOCAL_S2, **{field: value}), LOCAL_CANCEL,
                         QUIET, {}, "local", id=label)
            for field, value, label in [
                ("valid", False, "invalid-s2"),
                ("speculative", False, "ordinary-s2"),
                ("target_available", False, "target-unavailable"),
                ("rejected", True, "rejected"),
                ("existing_or_merge", True, "existing-or-merge"),
                ("conflict_winner", False, "conflict-loser"),
                ("wbq_blocked", True, "wbq-blocked"),
                ("cancelled", True, "cancelled"),
                ("wfi", True, "wfi"),
            ]
        ],
    ],
)
def test_s2_decision_after_two_slice_accepts(
    spec_miss_a_buffer_reference_model, local_s2, decision, notice, deliverable, cancelled,
):
    model = spec_miss_a_buffer_reference_model
    capture_local(model, remote_accepts=(REMOTE,))

    slots = model.resolve_slots((None, local_s2, REMOTE_S2), INACTIVE)
    assert slots == (POISON, decision, REMOTE_GRANT)
    projection = model.predict(slots)
    assert_projection(projection, notice=notice, deliverable=deliverable, cancelled=cancelled)
    record(model, projection)
    assert model.edge == 2
    assert not model.resolutions_due

    if cancelled is None:
        settle_local(model)
    else:
        assert model.status("local") == "cancelled"
        for _ in range(2):
            after_cancel = model.predict(NO_RESOLVES)
            assert_projection(after_cancel)
            record(model, after_cancel)
        model.check_complete()


def test_requires_prior_edge_and_rejects_extra_or_late_resolve(spec_miss_a_buffer_reference_model):
    model = spec_miss_a_buffer_reference_model
    with pytest.raises(StimulusError, match=r"edge 1 owner 1: S2 evidence must match a prior-edge accept"):
        model.resolve_slots((None, LOCAL_S2, None), NO_RESOLVES)
    with pytest.raises(StimulusError, match=r"edge 1 owner 1: planned resolve must bind"):
        model.predict((IDLE, LOCAL_GRANT, IDLE))
    assert model.edge == 0
    capture_local(model)

    with pytest.raises(CompletionError, match=r"unsettled UIDs: .*local.*pending"):
        # A missing response and an omitted due decision are distinct debts.
        model.check_complete()
    with pytest.raises(StimulusError, match=r"edge 2 owner 1: S2 evidence must match a prior-edge accept"):
        model.resolve_slots(NO_ALLOCATIONS, NO_RESOLVES)
    with pytest.raises(StimulusError, match=r"owner 1: expected S2Allocation for this owner slot"):
        model.resolve_slots((None, replace(LOCAL_S2, reservation=Reservation(2, 3)), None), NO_RESOLVES)
    with pytest.raises(StimulusError, match=r"edge 2 owner 0: planned resolve must bind"):
        model.predict((LOCAL_GRANT, IDLE, IDLE))
    with pytest.raises(StimulusError, match=r"edge 2 owner 1: planned resolve must bind"):
        model.predict((IDLE, Resolve(True, 4, True), IDLE))
    assert model.edge == 1
    assert model.obligations == {"local": "pending"}

    slots = model.resolve_slots((None, LOCAL_S2, None), NO_RESOLVES)
    assert slots == (IDLE, LOCAL_GRANT, IDLE)
    projection = model.predict(slots)
    assert_projection(projection, notice=LOCAL_NOTICE, deliverable={"local": LOCAL_PAYLOAD})
    record(model, projection)
    with pytest.raises(StimulusError, match=r"edge 3 owner 1: S2 evidence must match a prior-edge accept"):
        model.resolve_slots((None, LOCAL_S2, None), NO_RESOLVES)
    with pytest.raises(StimulusError, match=r"edge 3 owner 1: planned resolve must bind"):
        model.predict((IDLE, LOCAL_GRANT, IDLE))
    settle_local(model)


def ordinary_offer(uid, *, source, address, vaddr):
    payload = replace(LOCAL_PAYLOAD, source=source, address=address, vaddr=vaddr)
    return Offer(uid, Enqueue(payload, False, True, Reservation(0, 0)))


def test_remote_grant_leaves_ordinary_uid_eligible(spec_miss_a_buffer_reference_model):
    model = spec_miss_a_buffer_reference_model
    ordinary = ordinary_offer("ordinary", source=0x45, address=0x80000200, vaddr=8)
    model.check_offer(ordinary, None)
    assert model.check_routes(ordinary, (REMOTE,), None) is None
    before = model.predict(NO_RESOLVES)
    assert_projection(before)
    assert record(model, before, offer=ordinary, enq_fire=True, remote_accepts=(REMOTE,)) == "ordinary"

    slots = model.resolve_slots((None, None, REMOTE_S2), NO_RESOLVES)
    assert slots == (IDLE, IDLE, REMOTE_GRANT)
    projection = model.predict(slots)
    assert_projection(projection, deliverable={"ordinary": ordinary.enq.payload})
    record(model, projection, delivered="ordinary")
    assert model.status("ordinary") == "delivered"
    assert_projection(model.predict(NO_RESOLVES))
    model.check_complete()


def attempt_at(edge):
    return RoutedCandidate(
        edge=edge, reservation=Reservation(1, 3), channel=0, address=0x80000100,
        slice_id=0, evidence="Fixed producer history: local candidate valid without candidate.fire",
    )


def test_ordinary_winner_does_not_reserve_for_candidate(spec_miss_a_buffer_reference_model):
    model = spec_miss_a_buffer_reference_model
    ordinary = ordinary_offer("ordinary", source=0x45, address=0x80000200, vaddr=8)
    attempt = attempt_at(1)
    model.check_offer(ordinary, attempt)
    assert model.check_routes(ordinary, (), attempt) is True
    before = model.predict(NO_RESOLVES)
    assert_projection(before)
    assert record(model, before, offer=ordinary, enq_fire=True, attempt=attempt) == "ordinary"
    assert model.obligations == {"ordinary": "eligible"}
    assert not model.resolutions_due

    with pytest.raises(StimulusError, match=r"edge 2 owner 1: S2 evidence must match a prior-edge accept"):
        model.resolve_slots((None, LOCAL_S2, None), NO_RESOLVES)
    assert model.resolve_slots(NO_ALLOCATIONS, NO_RESOLVES) == (IDLE, IDLE, IDLE)
    projection = model.predict(NO_RESOLVES)
    assert_projection(projection, deliverable={"ordinary": ordinary.enq.payload})
    record(model, projection, delivered="ordinary")
    model.check_complete()


def test_blocked_candidate_needs_a_new_handshake(spec_miss_a_buffer_reference_model):
    model = spec_miss_a_buffer_reference_model
    first = ordinary_offer("first", source=0x45, address=0x80000200, vaddr=8)
    second = ordinary_offer("second", source=0x46, address=0x80000300, vaddr=12)
    record(model, model.predict(NO_RESOLVES), offer=first, enq_fire=True)
    record(model, model.predict(NO_RESOLVES), offer=second, enq_fire=True)

    attempt = attempt_at(3)
    blocked = Offer("local", Enqueue(LOCAL_PAYLOAD, False, True, Reservation(0, 0)))
    model.check_offer(blocked, attempt)
    assert model.check_routes(blocked, (), attempt) is False
    projection = model.predict(NO_RESOLVES)
    live = {"first": first.enq.payload, "second": second.enq.payload}
    assert_projection(projection, deliverable=live)
    assert record(model, projection, offer=blocked, attempt=attempt) is None
    assert model.status("local") == "offered"
    assert not model.resolutions_due
    with pytest.raises(StimulusError, match=r"edge 4 owner 1: S2 evidence must match a prior-edge accept"):
        model.resolve_slots((None, LOCAL_S2, None), NO_RESOLVES)

    projection = model.predict(NO_RESOLVES)
    assert_projection(projection, deliverable=live)
    record(model, projection, delivered="first")

    model.check_offer(LOCAL, None)
    assert model.check_routes(LOCAL, (), None) is True
    projection = model.predict(NO_RESOLVES)
    assert_projection(projection, deliverable={"second": second.enq.payload})
    assert record(model, projection, offer=LOCAL, enq_fire=True, delivered="second") == "local"
    assert model.edge == 5 and model.status("local") == "pending"

    slots = model.resolve_slots((None, LOCAL_S2, None), NO_RESOLVES)
    assert slots == (IDLE, LOCAL_GRANT, IDLE)
    projection = model.predict(slots)
    assert_projection(projection, notice=LOCAL_NOTICE, deliverable={"local": LOCAL_PAYLOAD})
    record(model, projection)
    settle_local(model)


@pytest.mark.parametrize("fault", ["none", "lost", "duplicate", "after-cancel"])
async def test_checker_settles_only_one_authorized_delivery(spec_miss_a_buffer_env, fault):
    """Observe the positive path before injecting one defect into a snapshot."""
    assert (await spec_miss_a_buffer_env.cycle(offer=LOCAL, must_accept=True)).accepted == "local"
    s2 = replace(LOCAL_S2, cancelled=True) if fault == "after-cancel" else LOCAL_S2
    result = await spec_miss_a_buffer_env.cycle(allocations=(None, s2, None))
    if fault == "after-cancel":
        assert result.sample.resolve == (IDLE, LOCAL_CANCEL, IDLE)
        assert result.sample.notice == QUIET
        assert result.cancelled == "local" and result.delivered is None
        assert spec_miss_a_buffer_env.status("local") == "cancelled"
    else:
        assert result.sample.resolve == (IDLE, LOCAL_GRANT, IDLE)
        assert result.sample.notice == LOCAL_NOTICE
        assert result.cancelled is None and result.delivered is None

    if fault == "lost":
        def drop_delivery(capture):
            assert capture.cycle.deq_fire and capture.cycle.deq == LOCAL_PAYLOAD
            return replace(capture, cycle=replace(capture.cycle, deq=None))

        spec_miss_a_buffer_env.inject_capture_for_selftest(drop_delivery)
        with pytest.raises(CompletionError, match=r"unsettled UIDs: .*local.*eligible"):
            await spec_miss_a_buffer_env.finish(timeout_cycles=1)
        assert spec_miss_a_buffer_env.status("local") == "eligible"
        return

    if fault != "after-cancel":
        delivered = await spec_miss_a_buffer_env.cycle(ready=True)
        assert delivered.delivered == "local" and delivered.sample.deq == LOCAL_PAYLOAD
    if fault == "none":
        await spec_miss_a_buffer_env.finish()
        assert spec_miss_a_buffer_env.status("local") == "delivered"
        return

    def extra_delivery(capture):
        assert capture.cycle.deq is None
        return replace(capture, cycle=replace(capture.cycle, deq=LOCAL_PAYLOAD))

    spec_miss_a_buffer_env.inject_capture_for_selftest(extra_delivery)
    with pytest.raises(AssertionError, match=r"spec_miss_a_buffer\.delivery"):
        await spec_miss_a_buffer_env.finish()
