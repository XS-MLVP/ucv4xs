"""Fixed-answer and wrong-rule checks for the inferred Queue reference model."""

from dataclasses import replace
import re

import pytest

from suites.cache.l2.testbenches.queue.checker import QueueChecker, QueueMismatch
from suites.cache.l2.testbenches.queue.coverage import EXTRA_FIELDS, EXTRA_WIDTHS, PAYLOAD_WIDTHS
from suites.cache.l2.testbenches.queue.model import CAPACITY, CONFIG, PAYLOAD_BITS, TOP, ExpectedEdge, QueueModel
from suites.cache.l2.testbenches.queue.transactions import Offer, QueueSnapshot, ZERO_EXTRAS


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

A = Offer(10, (0x101, 0x21, 1, 0x41, 0x801), ZERO_EXTRAS)
B = Offer(11, (0x102, 0x22, 0, 0x42, 0x802), ZERO_EXTRAS)
C = Offer(
    12,
    (0x80000103, 0x203, 1, 0x83, 0x80000000803),
    ZERO_EXTRAS,
)
D = Offer(13, (0x104, 0x24, 0, 0x44, 0x804), ZERO_EXTRAS)
X = Offer(14, (0x105, 0x25, 1, 0x45, 0x805), ZERO_EXTRAS)
N = Offer(19, (0x10D, 0x2D, 1, 0x4D, 0x80D), ZERO_EXTRAS)
ZERO_PAYLOAD = (0, 0, 0, 0, 0)
EMPTY = ExpectedEdge(None, None, None, None, None, 0)


def snapshot(head, *, offer=None, ready=False, reset=False):
    """Build a coherent observation from an independently declared expected head."""
    return QueueSnapshot(
        reset=reset,
        ready=ready,
        enq=offer.payload if offer is not None else None,
        extras=offer.extras if offer is not None else None,
        head=head.payload if head is not None else None,
        raw_enq=offer.payload if offer is not None else ZERO_PAYLOAD,
    )


def logical(edge):
    """Project an edge onto the logical five-field queue state, ignoring extras."""
    return (
        edge.before.payload if edge.before is not None else None,
        edge.after.payload if edge.after is not None else None,
        edge.accepted.payload if edge.accepted is not None else None,
        edge.rejected.payload if edge.rejected is not None else None,
        edge.completed.payload if edge.completed is not None else None,
        edge.occupancy,
    )


def step(oracle, cycle, fixed, outstanding, *, offer=None, ready=False, reset=False):
    """Compare one model prediction and its coherent snapshots to a fixed answer."""
    model, checker = oracle
    checker.require_fresh(offer)
    prediction = model.predict(offer, ready=ready)
    checker.compare(
        f"cycle {cycle} fixed prediction", expected=fixed, actual=prediction
    )
    before = snapshot(fixed.before, offer=offer, ready=ready, reset=reset)
    after = snapshot(fixed.after, offer=offer, ready=ready, reset=reset)
    checker.check_edge(cycle, offer, ready, reset, before, after, prediction)
    model.commit(prediction)
    assert model.head == fixed.after
    assert model.outstanding == outstanding
    assert model.occupancy == len(outstanding)


def reject(checker, rule, *, fixed, wrong):
    """Require one deliberately wrong rule to fail at its named comparison point."""
    with pytest.raises(QueueMismatch, match=rf"^{re.escape(rule)}: expected"):
        checker.compare(rule, expected=fixed, actual=wrong)


def fill(oracle, *records):
    """Submit records without consuming, using hand-written expected edges."""
    assert records
    first = records[0]
    step(
        oracle,
        1,
        ExpectedEdge(None, first, first, None, None, 0),
        (first.uid,),
        offer=first,
    )
    append(oracle, 2, records[:1], records[1:])


def append(oracle, cycle, existing, records):
    """Append to a declared prefix without reading the model as the answer."""
    head = existing[0]
    uids = tuple(item.uid for item in existing)
    for index, item in enumerate(records, start=cycle):
        fixed = ExpectedEdge(head, head, item, None, None, len(uids))
        uids += (item.uid,)
        step(oracle, index, fixed, uids, offer=item)


def drain(oracle, cycle, *records):
    """Deliver a declared sequence, observe one empty edge, then settle UIDs."""
    for offset, head in enumerate(records):
        remaining = records[offset + 1 :]
        next_head = remaining[0] if remaining else None
        fixed = ExpectedEdge(
            head, next_head, None, None, head, 1 + len(remaining)
        )
        step(
            oracle,
            cycle + offset,
            fixed,
            tuple(item.uid for item in remaining),
            ready=True,
        )
    step(oracle, cycle + len(records), EMPTY, (), ready=True)
    model, checker = oracle
    checker.finish(model.outstanding)


def test_empty_has_no_bypass_and_waits_under_backpressure(queue_oracle):
    assert (CONFIG, TOP, CAPACITY, PAYLOAD_BITS) == (
        "DefaultConfig",
        "Queue4_PrefetchTrain",
        4,
        95,
    )
    assert sum(PAYLOAD_WIDTHS) == PAYLOAD_BITS
    model, checker = queue_oracle

    launch = ExpectedEdge(None, A, A, None, None, 0)
    step(queue_oracle, 1, launch, (10,), offer=A, ready=True)
    reject(
        checker,
        "empty bypass",
        fixed=launch,
        wrong=replace(launch, completed=A),
    )

    wait_one = ExpectedEdge(A, A, None, None, None, 1)
    step(queue_oracle, 2, wait_one, (10,))
    wait_two = ExpectedEdge(A, A, None, None, None, 1)
    step(queue_oracle, 3, wait_two, (10,))
    reject(
        checker,
        "consume while stalled",
        fixed=wait_two,
        wrong=replace(wait_two, after=None, completed=A),
    )

    drain(queue_oracle, 4, A)
    assert checker.delivered == [10]
    assert model.offered == (10,)
    assert model.accepted == (10,)
    assert model.rejected == ()
    assert model.completed == (10,)
    assert model.cancelled == ()
    assert model.outstanding == ()


@pytest.mark.parametrize(
    'prefix,offer,tail',
    [
        pytest.param((A,), B, (B,), id="one-old-entry"),
        pytest.param((A, B), C, (B, C), id="two-old-entries"),
        pytest.param((A, B, C), D, (B, C, D), id="three-old-entries"),
    ],
)
def test_same_edge_delivers_old_head_and_appends_new_tail(
    queue_oracle, prefix, offer, tail
):
    fill(queue_oracle, *prefix)
    fixed = ExpectedEdge(A, B, offer, None, A, len(prefix))
    step(
        queue_oracle,
        len(prefix) + 1,
        fixed,
        tuple(item.uid for item in tail),
        offer=offer,
        ready=True,
    )

    checker = queue_oracle[1]
    reject(
        checker,
        "consume new proposal",
        fixed=fixed,
        wrong=replace(fixed, completed=offer),
    )
    reject(
        checker,
        "keep old head",
        fixed=fixed,
        wrong=replace(fixed, after=A),
    )
    if len(prefix) > 1:
        reject(
            checker,
            "insert before old tail",
            fixed=fixed,
            wrong=replace(fixed, after=offer),
        )

    drain(queue_oracle, len(prefix) + 2, *tail)
    expected_uids = [item.uid for item in prefix] + [offer.uid]
    assert checker.delivered == expected_uids
    assert queue_oracle[0].completed == tuple(expected_uids)


@pytest.mark.parametrize(
    'prefix,fixed,tail',
    [
        pytest.param(
            (A, B, C),
            ExpectedEdge(A, B, X, None, A, 3),
            (B, C, X),
            id="not-full",
        ),
        pytest.param(
            (A, B, C, D),
            ExpectedEdge(A, B, None, X, A, 4),
            (B, C, D),
            id="full",
        ),
    ],
)
def test_pre_edge_capacity_and_next_edge_release(queue_oracle, prefix, fixed, tail):
    fill(queue_oracle, *prefix)
    step(
        queue_oracle,
        len(prefix) + 1,
        fixed,
        tuple(item.uid for item in tail),
        offer=X,
        ready=True,
    )

    checker = queue_oracle[1]
    after_free_rule = replace(fixed, accepted=X, rejected=None)
    if len(prefix) == CAPACITY:
        reject(
            checker,
            "borrow same edge slot",
            fixed=fixed,
            wrong=after_free_rule,
        )
        extra_delivery = ExpectedEdge(X, None, None, None, X, 1)
        reject(
            checker,
            "rejected proposal leaks after drain",
            fixed=EMPTY,
            wrong=extra_delivery,
        )

        next_accept = ExpectedEdge(B, C, N, None, B, 3)
        step(
            queue_oracle,
            len(prefix) + 2,
            next_accept,
            (C.uid, D.uid, N.uid),
            offer=N,
            ready=True,
        )
        drain(queue_oracle, len(prefix) + 3, C, D, N)
        assert checker.delivered == [A.uid, B.uid, C.uid, D.uid, N.uid]
        assert checker.rejected == {X.uid}
        assert queue_oracle[0].accepted == (A.uid, B.uid, C.uid, D.uid, N.uid)
        assert queue_oracle[0].rejected == (X.uid,)
    else:
        checker.compare("slot was already free", expected=fixed, actual=after_free_rule)
        drain(queue_oracle, len(prefix) + 2, *tail)
        assert checker.delivered == [A.uid, B.uid, C.uid, X.uid]
        assert checker.rejected == set()


@pytest.mark.parametrize(
    "uids",
    [
        pytest.param((10, 11, 12, 13, 14, 19), id="original-uids"),
        pytest.param((90, 3, 70, 4, 60, 1), id="renamed-uids"),
    ],
)
def test_wrap_uses_submission_order_not_slot_or_uid_order(queue_oracle, uids):
    a, b, c, d, x, n = (
        replace(item, uid=uid)
        for item, uid in zip((A, B, C, D, X, N), uids, strict=True)
    )
    fill(queue_oracle, a, b, c, d)
    step(
        queue_oracle,
        5,
        ExpectedEdge(a, b, None, None, a, 4),
        (b.uid, c.uid, d.uid),
        ready=True,
    )
    step(
        queue_oracle,
        6,
        ExpectedEdge(b, c, None, None, b, 3),
        (c.uid, d.uid),
        ready=True,
    )
    append(queue_oracle, 7, (c, d), (x, n))
    drain(queue_oracle, 9, c, d, x, n)

    checker = queue_oracle[1]
    checker.compare(
        "submission order after reuse",
        expected=list(uids),
        actual=checker.delivered,
    )
    reject(
        checker,
        "physical slot age",
        fixed=uids[2:],
        wrong=(x.uid, n.uid, c.uid, d.uid),
    )
    if uids == (90, 3, 70, 4, 60, 1):
        reject(
            checker,
            "numeric UID age",
            fixed=uids,
            wrong=tuple(sorted(uids)),
        )
    assert queue_oracle[0].completed == uids


@pytest.mark.parametrize(
    'index,bit',
    [
        pytest.param(0, 31, id="tag-31"),
        pytest.param(1, 9, id="set-9"),
        pytest.param(2, 0, id="needT-0"),
        pytest.param(3, 7, id="source-7"),
        pytest.param(4, 43, id="vaddr-43"),
    ],
)
def test_each_payload_high_bit_survives_wait_and_delivery(
    queue_oracle, index, bit
):
    fill(queue_oracle, C)
    wait = ExpectedEdge(C, C, None, None, None, 1)
    step(queue_oracle, 2, wait, (C.uid,))

    truncated_bits = list(C.payload)
    assert truncated_bits[index] & (1 << bit)
    truncated_bits[index] &= ~(1 << bit)
    truncated = replace(C, payload=tuple(truncated_bits))

    model, checker = queue_oracle
    reject(
        checker,
        "truncate waiting head",
        fixed=wait,
        wrong=replace(wait, after=truncated),
    )
    delivery = ExpectedEdge(C, None, None, None, C, 1)
    reject(
        checker,
        "truncate completed payload",
        fixed=delivery,
        wrong=replace(delivery, completed=truncated),
    )

    with pytest.raises(QueueMismatch, match=r"^cycle 3 pre-edge head: expected"):
        checker.check_edge(
            3,
            None,
            True,
            False,
            snapshot(truncated, ready=True),
            snapshot(None, ready=True),
            delivery,
        )
    assert checker.actual_transfers == 0

    drain(queue_oracle, 3, C)
    assert checker.delivered == [C.uid]
    assert model.completed == (C.uid,)


@pytest.mark.parametrize(
    'index,width',
    list(zip(range(len(EXTRA_FIELDS)), EXTRA_WIDTHS, strict=True)),
    ids=EXTRA_FIELDS,
)
def test_extra_input_field_is_isolated_from_logical_queue(
    queue_oracle, index, width
):
    extras = list(ZERO_EXTRAS)
    extras[index] = (1 << width) - 1
    extras = tuple(extras)
    perturbed = replace(C, extras=extras)

    baseline_model = QueueModel()
    perturbed_model = QueueModel()
    baseline = baseline_model.predict(C, ready=False)
    altered = perturbed_model.predict(perturbed, ready=False)
    assert logical(baseline) == logical(altered)
    baseline_model.commit(baseline)
    perturbed_model.commit(altered)
    assert baseline_model.outstanding == perturbed_model.outstanding == (C.uid,)

    model, checker = queue_oracle
    launch = ExpectedEdge(None, perturbed, perturbed, None, None, 0)
    step(queue_oracle, 1, launch, (C.uid,), offer=perturbed)
    checker.compare(
        "retained five-field payload",
        expected=C.payload,
        actual=model.head.payload,
    )
    wait = ExpectedEdge(perturbed, perturbed, None, None, None, 1)
    step(queue_oracle, 2, wait, (C.uid,))
    drain(queue_oracle, 3, perturbed)
    assert checker.delivered == [C.uid]
    assert model.outstanding == ()


def test_reset_cancels_only_pending_uids_and_isolates_held_offer(queue_oracle):
    model, checker = queue_oracle
    fill(queue_oracle, A, B)
    step(
        queue_oracle,
        3,
        ExpectedEdge(A, B, None, None, A, 2),
        (B.uid,),
        ready=True,
    )
    assert (model.reset, model.epoch) == (False, 0)

    cancelled = model.set_reset(True)
    fixed_state = (cancelled, model.head, model.occupancy, model.epoch)
    checker.compare(
        "state immediately after reset assertion",
        expected=((B.uid,), None, 0, 1),
        actual=fixed_state,
    )
    checker.check_reset(
        snapshot(B),
        snapshot(None, reset=True),
        asserted=True,
        head=B,
    )
    reject(
        checker,
        "delay logical clear",
        fixed=((B.uid,), None, 0, 1),
        wrong=((), A, 2, 0),
    )
    with pytest.raises(QueueMismatch, match=r"^reset cancellation UIDs: expected"):
        checker.cancel((A.uid, B.uid))
    checker.cancel(cancelled)
    assert model.cancelled == (B.uid,)

    held = ExpectedEdge(None, None, None, X, None, 0)
    step(
        queue_oracle,
        4,
        held,
        (),
        offer=X,
        ready=True,
        reset=True,
    )
    reject(
        checker,
        "retain held proposal",
        fixed=held,
        wrong=replace(held, after=X, accepted=X, rejected=None),
    )
    assert model.rejected == (X.uid,)
    assert model.epoch == 1

    release = (model.set_reset(False), model.epoch)
    checker.compare("reset release", expected=((), 1), actual=release)
    checker.check_reset(
        snapshot(None, reset=True),
        snapshot(None),
        asserted=False,
        head=None,
    )
    reject(
        checker,
        "count held edge as new epoch",
        fixed=((), 1),
        wrong=((), 2),
    )

    step(queue_oracle, 5, EMPTY, (), ready=True)
    reject(
        checker,
        "restore old head after release",
        fixed=EMPTY,
        wrong=ExpectedEdge(A, B, None, None, A, 2),
    )
    step(
        queue_oracle,
        6,
        ExpectedEdge(None, N, N, None, None, 0),
        (N.uid,),
        offer=N,
        ready=True,
    )
    drain(queue_oracle, 7, N)

    assert checker.delivered == [A.uid, N.uid]
    assert checker.cancelled == {B.uid}
    assert checker.rejected == {X.uid}
    assert model.accepted == (A.uid, B.uid, N.uid)
    assert model.completed == (A.uid, N.uid)
    assert model.cancelled == (B.uid,)
    assert model.rejected == (X.uid,)
    assert model.outstanding == ()


def test_stale_and_duplicate_edges_are_rejected_before_mutation(queue_oracle):
    model, checker = queue_oracle
    fill(queue_oracle, A)
    wait = ExpectedEdge(A, A, None, None, None, 1)

    with pytest.raises(ValueError, match="stale occupancy"):
        model.commit(replace(wait, occupancy=0))

    stale_head = replace(A, extras=(1,) + A.extras[1:])
    with pytest.raises(ValueError, match="stale pre-edge head"):
        model.commit(replace(wait, before=stale_head))

    duplicate_accept = ExpectedEdge(A, A, A, None, None, 1)
    with pytest.raises(ValueError, match="proposal UID already committed: 10"):
        model.commit(duplicate_accept)
    with pytest.raises(ValueError, match="Queue proposal UID already used: 10"):
        checker.require_fresh(A)

    with pytest.raises(QueueMismatch, match="^stale expected occupancy:"):
        checker.check_edge(
            2,
            None,
            False,
            False,
            snapshot(A),
            snapshot(A),
            replace(wait, occupancy=0),
        )
    assert checker.actual_transfers == 0

    step(queue_oracle, 2, wait, (A.uid,))
    drain(queue_oracle, 3, A)


def test_checker_rejects_wrong_order_duplicate_and_missing_completion(queue_oracle):
    model, checker = queue_oracle
    fill(queue_oracle, A, B)

    wrong_order = ExpectedEdge(A, A, None, None, B, 2)
    with pytest.raises(QueueMismatch, match=r"^cycle 3 dequeue: expected"):
        checker.check_edge(
            3,
            None,
            True,
            False,
            snapshot(A, ready=True),
            snapshot(A, ready=True),
            wrong_order,
        )
    assert checker.actual_transfers == 0
    drain(queue_oracle, 3, A, B)

    duplicate_completion = ExpectedEdge(A, None, None, None, A, 0)
    with pytest.raises(
        QueueMismatch, match="unexpected or duplicate Queue completion"
    ):
        checker.check_edge(
            5,
            None,
            True,
            False,
            snapshot(A, ready=True),
            snapshot(None, ready=True),
            duplicate_completion,
        )
    assert checker.actual_transfers == 2
    checker.finish(model.outstanding)

    missing_model = QueueModel()
    missing_checker = QueueChecker()
    missing_offer = replace(A, uid=77)
    missing_edge = missing_model.predict(missing_offer, ready=False)
    missing_checker.check_edge(
        1,
        missing_offer,
        False,
        False,
        snapshot(None, offer=missing_offer),
        snapshot(missing_offer, offer=missing_offer),
        missing_edge,
    )
    missing_model.commit(missing_edge)
    with pytest.raises(QueueMismatch, match=r"^unsettled Queue UIDs: \[77\]"):
        missing_checker.finish(missing_model.outstanding)
