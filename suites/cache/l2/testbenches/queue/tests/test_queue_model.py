"""Exercise the stage 10 fixed answers for the inferred four-entry leaf rules."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from suites.cache.l2.testbenches.queue.checker import QueueChecker, QueueMismatch
from suites.cache.l2.testbenches.queue.env import DEQUEUE_PAYLOAD, ENQUEUE_PAYLOAD, QueueMonitor
from suites.cache.l2.testbenches.queue.model import ExpectedEdge
from suites.cache.l2.testbenches.queue.transactions import Offer, QueueSnapshot


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# Verification spec, "Fixed answers and single wrong rules". These records and
# expected orders are input constants. Physical addresses never enter the oracle.
A = Offer(10, (0x101, 0x21, 1, 0x41, 0x801))
B = Offer(11, (0x102, 0x22, 0, 0x42, 0x802))
C = Offer(12, (0x80000103, 0x203, 1, 0x83, 0x80000000803))
D = Offer(13, (0x104, 0x24, 0, 0x44, 0x804))
X = Offer(14, (0x105, 0x25, 1, 0x45, 0x805))
N = Offer(19, (0x10D, 0x2D, 1, 0x4D, 0x80D))
ZERO = (0, 0, 0, 0, 0)
EMPTY = ExpectedEdge(None, None, None, None, None, 0)


def snapshot(head, *, offer=None, ready=False, reset=False):
    return QueueSnapshot(
        reset=reset,
        ready=ready,
        enq=offer.payload if offer else None,
        extras=offer.extras if offer else None,
        head=head.payload if head else None,
        raw_enq=offer.payload if offer else ZERO,
    )


def step(oracle, cycle, fixed, outstanding, *, offer=None, ready=False, reset=False):
    model, checker = oracle
    checker.require_fresh(offer)
    prediction = model.predict(offer, ready=ready)
    checker.compare(f"cycle {cycle} fixed prediction", expected=fixed, actual=prediction)
    before = snapshot(fixed.before, offer=offer, ready=ready, reset=reset)
    after = snapshot(fixed.after, offer=offer, ready=ready, reset=reset)
    checker.check_edge(cycle, offer, ready, reset, before, after, prediction)
    model.commit(prediction)
    assert (model.head, model.outstanding, model.occupancy) == (
        fixed.after, outstanding, len(outstanding),
    )


def reject(oracle, rule, *, fixed, wrong):
    _, checker = oracle
    with pytest.raises(QueueMismatch, match=rf"^{rule}: expected"):
        checker.compare(rule, expected=fixed, actual=wrong)


def fill(oracle, *records):
    first = records[0]
    step(oracle, 1, ExpectedEdge(None, first, first, None, None, 0), (first.uid,), offer=first)
    append(oracle, 2, records[:1], records[1:])


def append(oracle, cycle, existing, records):
    # The prefix is declared by the test history and never read back from the model.
    head = existing[0]
    uids = tuple(item.uid for item in existing)
    for index, item in enumerate(records, start=cycle):
        fixed = ExpectedEdge(head, head, item, None, None, len(uids))
        uids += (item.uid,)
        step(oracle, index, fixed, uids, offer=item)


def drain(oracle, cycle, *records):
    for offset, head in enumerate(records):
        remaining = records[offset + 1:]
        next_head = remaining[0] if remaining else None
        fixed = ExpectedEdge(head, next_head, None, None, head, 1 + len(remaining))
        step(oracle, cycle + offset, fixed, tuple(item.uid for item in remaining), ready=True)
    step(oracle, cycle + len(records), EMPTY, (), ready=True)
    model, checker = oracle
    checker.finish(model.outstanding)


def test_empty_wait_and_first_delivery(queue_oracle):
    launch = ExpectedEdge(None, A, A, None, None, 0)
    step(queue_oracle, 1, launch, (10,), offer=A, ready=True)
    reject(queue_oracle, "empty bypass", fixed=launch, wrong=replace(launch, completed=A))

    wait = ExpectedEdge(A, A, None, None, None, 1)
    step(queue_oracle, 2, wait, (10,))
    reject(
        queue_oracle, "consume while stalled", fixed=wait,
        wrong=replace(wait, after=None, completed=A),
    )
    drain(queue_oracle, 3, A)
    assert queue_oracle[1].delivered == [10]


@pytest.mark.parametrize("prefix, offer, tail", [
    pytest.param((A,), B, (B,), id="one-old-entry"),
    pytest.param((A, B), C, (B, C), id="two-old-entries"),
])
def test_simultaneous_transfer_uses_old_head(queue_oracle, prefix, offer, tail):
    fill(queue_oracle, *prefix)
    fixed = ExpectedEdge(A, B, offer, None, A, len(prefix))
    step(queue_oracle, len(prefix) + 1, fixed, tuple(item.uid for item in tail),
         offer=offer, ready=True)
    reject(queue_oracle, "consume new proposal", fixed=fixed, wrong=replace(fixed, completed=offer))
    if len(prefix) == 2:
        reject(queue_oracle, "insert before old tail", fixed=fixed, wrong=replace(fixed, after=offer))
    drain(queue_oracle, len(prefix) + 2, *tail)
    assert queue_oracle[1].delivered == [10, *(item.uid for item in tail)]


@pytest.mark.parametrize("prefix, fixed, tail", [
    pytest.param((A, B, C), ExpectedEdge(A, B, X, None, A, 3), (B, C, X), id="not-full"),
    pytest.param((A, B, C, D), ExpectedEdge(A, B, None, X, A, 4), (B, C, D), id="full"),
])
def test_acceptance_uses_pre_edge_capacity(queue_oracle, prefix, fixed, tail):
    fill(queue_oracle, *prefix)
    step(queue_oracle, len(prefix) + 1, fixed, tuple(item.uid for item in tail),
         offer=X, ready=True)
    after_free_rule = replace(fixed, accepted=X, rejected=None)
    drain(queue_oracle, len(prefix) + 2, *tail)
    _, checker = queue_oracle
    if len(prefix) == 4:
        reject(queue_oracle, "borrow same edge slot", fixed=fixed, wrong=after_free_rule)
        extra_delivery = ExpectedEdge(X, None, None, None, X, 1)
        reject(queue_oracle, "rejected proposal leaks after drain", fixed=EMPTY, wrong=extra_delivery)
        assert checker.rejected == {14}
    else:
        checker.compare("slot was already free", expected=fixed, actual=after_free_rule)
        assert checker.rejected == set()
    assert checker.delivered == [10, *(item.uid for item in tail)]


@pytest.mark.parametrize("uids", [
    pytest.param((10, 11, 12, 13, 14, 19), id="original-uids"),
    pytest.param((90, 3, 70, 4, 60, 1), id="renamed-uids"),
])
def test_reuse_keeps_submission_order(queue_oracle, uids):
    a, b, c, d, x, n = (
        replace(item, uid=uid) for item, uid in zip((A, B, C, D, X, N), uids, strict=True)
    )
    fill(queue_oracle, a, b, c, d)
    step(queue_oracle, 5, ExpectedEdge(a, b, None, None, a, 4), uids[1:4], ready=True)
    step(queue_oracle, 6, ExpectedEdge(b, c, None, None, b, 3), uids[2:4], ready=True)
    append(queue_oracle, 7, (c, d), (x, n))
    drain(queue_oracle, 9, c, d, x, n)
    _, checker = queue_oracle
    checker.compare("submission order after reuse", expected=list(uids), actual=checker.delivered)
    reject(queue_oracle, "physical slot age", fixed=uids[2:], wrong=(x.uid, n.uid, c.uid, d.uid))
    if uids == (90, 3, 70, 4, 60, 1):
        reject(queue_oracle, "numeric UID age", fixed=uids, wrong=tuple(sorted(uids)))


@pytest.mark.parametrize("index, bit", [
    pytest.param(0, 31, id="tag-31"),
    pytest.param(1, 9, id="set-9"),
    pytest.param(2, 0, id="needT-0"),
    pytest.param(3, 7, id="source-7"),
    pytest.param(4, 43, id="vaddr-43"),
])
def test_payload_preserves_each_field_high_bit(queue_oracle, index, bit):
    fill(queue_oracle, C)
    wait = ExpectedEdge(C, C, None, None, None, 1)
    step(queue_oracle, 2, wait, (12,))
    truncated = list(C.payload)
    assert truncated[index] & (1 << bit)
    truncated[index] &= ~(1 << bit)
    wrong = replace(C, payload=tuple(truncated))
    reject(queue_oracle, "truncate waiting head", fixed=wait, wrong=replace(wait, after=wrong))
    delivery = ExpectedEdge(C, None, None, None, C, 1)
    reject(queue_oracle, "truncate completed payload", fixed=delivery,
           wrong=replace(delivery, completed=wrong))
    drain(queue_oracle, 3, C)


def test_invalid_payload_is_outside_comparison(queue_oracle):
    model, checker = queue_oracle
    fixed = model.predict(None, ready=True)
    checker.compare("fixed empty prediction", expected=EMPTY, actual=fixed)
    # Only valid differs in the bad sample; the backing bits are still C.
    signals = {"reset": 0, "io_enq_valid": 0, "io_deq_ready": 1, "io_deq_valid": 0}
    signals.update(zip(ENQUEUE_PAYLOAD, ZERO, strict=True))
    signals.update(zip(DEQUEUE_PAYLOAD, C.payload, strict=True))
    monitor = QueueMonitor(SimpleNamespace(read=signals.__getitem__))
    invalid = monitor.capture()
    checker.check_edge(1, None, True, False, invalid, invalid, fixed)

    signals["io_deq_valid"] = 1
    bad = monitor.capture()
    assert bad.head == C.payload
    bad_checker = QueueChecker()
    with pytest.raises(QueueMismatch, match="cycle 1 pre-edge head"):
        bad_checker.check_edge(1, None, True, False, bad, invalid, fixed)
    model.commit(fixed)
    checker.finish(model.outstanding)


@pytest.mark.parametrize("hit", [pytest.param(0, id="hit-low"), pytest.param(1, id="hit-high")])
def test_extra_input_leaves_logical_payload_unchanged(queue_oracle, hit):
    offer = replace(C, extras=(hit,) + C.extras[1:])
    launch = ExpectedEdge(None, offer, offer, None, None, 0)
    step(queue_oracle, 1, launch, (12,), offer=offer)
    model, checker = queue_oracle
    checker.compare("retained five-field payload", expected=C.payload, actual=model.head.payload)
    drain(queue_oracle, 2, offer)
    assert checker.delivered == [12]


def test_reset_isolates_held_offers_and_old_epoch(queue_oracle):
    model, checker = queue_oracle
    fill(queue_oracle, A, B)
    assert (model.reset, model.epoch) == (False, 0)

    cancelled = model.set_reset(True)
    fixed = ((10, 11), None, 0, 1)
    state = (cancelled, model.head, model.occupancy, model.epoch)
    checker.compare("state immediately after reset assertion", expected=fixed, actual=state)
    checker.check_reset(snapshot(A), snapshot(None, reset=True), asserted=True, head=A)
    reject(queue_oracle, "delay logical clear", fixed=fixed, wrong=((), A, 2, 0))
    with pytest.raises(QueueMismatch, match="^reset cancellation UIDs: expected"):
        checker.cancel((10,))
    checker.cancel(cancelled)

    held = ExpectedEdge(None, None, None, X, None, 0)
    step(queue_oracle, 3, held, (), offer=X, ready=True, reset=True)
    reject(queue_oracle, "retain held proposal", fixed=held,
           wrong=replace(held, after=X, accepted=X, rejected=None))
    release = (model.set_reset(False), model.epoch)
    checker.compare("reset release", expected=((), 1), actual=release)
    checker.check_reset(snapshot(None, reset=True), snapshot(None), asserted=False, head=None)
    reject(queue_oracle, "count held edge as new epoch", fixed=((), 1), wrong=((), 2))

    step(queue_oracle, 4, EMPTY, (), ready=True)
    reject(queue_oracle, "restore old head after release", fixed=EMPTY,
           wrong=ExpectedEdge(A, B, None, None, A, 2))
    step(queue_oracle, 5, ExpectedEdge(None, N, N, None, None, 0), (19,), offer=N, ready=True)
    drain(queue_oracle, 6, N)
    assert checker.cancelled == {10, 11}
    assert checker.rejected == {14}
    assert checker.delivered == [19]


def test_reset_cancels_only_still_pending_uid(queue_oracle):
    model, checker = queue_oracle
    fill(queue_oracle, A, B)
    step(queue_oracle, 3, ExpectedEdge(A, B, None, None, A, 2), (11,), ready=True)
    cancelled = model.set_reset(True)
    assert (cancelled, model.head, model.outstanding, model.occupancy) == ((11,), None, (), 0)
    with pytest.raises(QueueMismatch, match="^reset cancellation UIDs: expected"):
        checker.cancel((10, 11))
    checker.cancel(cancelled)
    checker.finish(model.outstanding)
    assert checker.delivered == [10]
    assert checker.cancelled == {11}
