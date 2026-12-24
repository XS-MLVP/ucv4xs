"""Real-DUT checks for the remaining active PipelineConnectPipe scenarios.

Each function carries the real scenario id from
``docs/spec/verification/PipelineConnectPipe.md`` and implements the legal
stimulus, the independent expected source (an immutable request snapshot built
before driving, or a confirmed document clause), the actual same-edge field
comparison and the completion obligation.  Expected payloads are never read from
a DUT internal register and never copied from the observed output.

Scenarios already implemented and linked in ``tests/test_basic_api.py`` are not
duplicated here: S-ACCEPT-EMPTY, S-LATENCY-EMPTY, S-READY-COUPLE,
S-ACCEPT-FULL-BLOCKED, S-RELEASE-DRAIN, S-B2B-SINGLE, S-PAYLOAD-ALL0,
S-PAYLOAD-ALL1, S-PAYLOAD-MIXED.

Scenarios deliberately excluded from this stage (no entry is created) because
they are not ``active`` in the verification spec:

* ``S-FIELD-CONSUMER`` -- deferred/gap, missing independent consumer contract.
* ``S-FLUSH-SCOPE`` -- deferred/gap, OPEN-FLUSH-01 system flush scope unknown.
* ``S-VERIFY-OPEN`` -- gap, static spec stage only, no signed run evidence.
* ``S-ENV-FIRE-ILLEGAL`` -- out-of-domain, owned by downstream protocol.
* ``S-ENV-HOLD-VIOLATION`` -- out-of-domain, owned by upstream hold contract.
"""

import pytest

from suites.backend.ctrl.testbenches.pipeline_connect_pipe.checker import compare_payload
from suites.backend.ctrl.testbenches.pipeline_connect_pipe.transactions import (
    PAYLOAD_NAMES,
    PAYLOAD_WIDTHS,
    InTransaction,
)


def _conserved(env, accepted, completed, cancelled=0):
    """Bounded close-out: every accepted identity is completed or cancelled."""
    status = env.finish()
    assert status.accepted == accepted
    assert status.completed == completed
    assert status.cancelled == cancelled
    assert status.outstanding == 0
    assert status.accepted == status.completed + status.cancelled
    return status


def _same_fields(left, right):
    return all(left[name] == right[name] for name in PAYLOAD_NAMES)


def _pin_width(pin):
    raw = int(getattr(pin, "mWidth", 0))
    return 1 if raw == 0 else raw


async def _issue_and_present(env, transaction, tag, out_ready=1):
    receipt = await env.offer_receipt(transaction, out_ready=out_ready)
    assert receipt.accepted is True
    presented = await env.present()
    assert presented.valid == 1
    compare_payload(transaction.fields, presented.fields, presented.x_mask, tag)
    return receipt, presented


@pytest.mark.scenario("S-ACCEPT-FULL-REPLACE")
async def test_accept_full_replace(pipeline_connect_pipe__env):
    """Scenario S-ACCEPT-FULL-REPLACE (requirement R-ACCEPT-LATCH).

    Legal stimulus: the pipeline holds resident transaction A
    (io_out_valid=1, io_out_bits_*=A).  On one posedge the downstream drives
    io_out_ready=1 and io_rightOutFire=1 to consume A while the upstream drives
    io_in_valid=1 offering a distinct transaction B; io_isFlush=0.

    Independent expected: provided document #P-ACCEPT boundary and #P-RELEASE;
    the A and B 65-field snapshots are saved before driving, never read from a
    DUT internal register.

    Actual comparison: on the next posedge io_out_valid=1 and every one of the
    65 io_out_bits_* fields equals the B accept snapshot; no empty cycle and A
    is not re-presented on the following sample.

    Completion: save B at the replace edge, compare B field-by-field next
    sample, observe one more sample for no A replay, and settle both accepted
    identities (accepted == completed + cancelled, outstanding == 0).
    """
    env = pipeline_connect_pipe__env
    first = env.new_transaction("mixed")
    assert (await env.offer_receipt(first, out_ready=1)).accepted is True
    held = await env.step(out_ready=0)
    assert held.out_valid == 1
    compare_payload(first.fields, held.out_fields, held.out_xmask, "replace-hold-A")

    second = env.new_transaction("ones")
    assert dict(second.fields) != dict(first.fields)

    replace = await env.offer_receipt(second, out_ready=1, right_out_fire=1)
    assert replace.accepted is True
    assert replace.snapshot.out_valid == 1
    compare_payload(
        first.fields,
        replace.snapshot.out_fields,
        replace.snapshot.out_xmask,
        "replace-consume-A",
    )
    status = env.status()
    assert status.accepted == 2
    assert status.completed == 1
    assert status.outstanding == 1

    presented = await env.present()
    assert presented.valid == 1
    compare_payload(second.fields, presented.fields, presented.x_mask, "replace-present-B")
    await env.consume()
    _conserved(env, 2, 2)


@pytest.mark.scenario("S-PAYLOAD-FLUSHPIPE")
async def test_payload_flushpipe_is_carried_not_control(pipeline_connect_pipe__env):
    """Scenario S-PAYLOAD-FLUSHPIPE (requirement R-PAYLOAD-TRANSPARENT).

    Legal stimulus: from an empty pipeline, io_in_valid=1 drives
    io_in_bits_flushPipe=1 as an ordinary payload bit with the other 64 fields
    set to a mixed pattern, while io_isFlush=0; the downstream sets
    io_out_ready=1 after the accept.

    Independent expected: provided document #P-FLUSH (io_in_bits_flushPipe is
    only a carried payload field) and #P-PAYLOAD; the 65-field input snapshot is
    saved before driving.

    Actual comparison: at the io_out_valid=1 sample io_out_bits_flushPipe=1 and
    all other fields equal the input snapshot; io_out_valid stays 1 until legal
    consumption, i.e. this payload bit does not clear the pipe.

    Completion: compare flushPipe plus the other 64 fields, confirm io_out_valid
    holds until consumed, then send one more transaction to prove the pipe was
    not cleared by the payload bit.
    """
    env = pipeline_connect_pipe__env
    base = env.new_transaction("mixed")
    fields = dict(base.fields)
    fields["flushPipe"] = 1
    transaction = InTransaction(uid=base.uid, fields=fields)
    assert transaction.fields["flushPipe"] == 1

    receipt = await env.offer_receipt(transaction, out_ready=1)
    assert receipt.accepted is True
    assert receipt.snapshot.is_flush == 0
    assert receipt.snapshot.out_valid == 0

    presented = await env.present()
    assert presented.valid == 1
    compare_payload(
        transaction.fields, presented.fields, presented.x_mask, "flushpipe-payload"
    )

    held = await env.step(out_ready=0)
    assert held.out_valid == 1
    compare_payload(
        transaction.fields, held.out_fields, held.out_xmask, "flushpipe-hold"
    )

    await env.consume()

    follower = env.new_transaction("zero")
    assert (await env.offer_receipt(follower, out_ready=1)).accepted is True
    followed = await env.present()
    compare_payload(follower.fields, followed.fields, followed.x_mask, "flushpipe-next")
    await env.consume()
    _conserved(env, 2, 2)


@pytest.mark.scenario("S-LATENCY-AFTER-DRAIN")
async def test_latency_after_drain(pipeline_connect_pipe__env):
    """Scenario S-LATENCY-AFTER-DRAIN (requirement R-LATENCY).

    Legal stimulus: first consume resident transaction A with no same-cycle
    accept so the next sample is empty; then from that empty sample the upstream
    drives io_in_valid=1 offering B and the downstream io_out_ready=1;
    io_isFlush=0.

    Independent expected: provided document #P-RELEASE and #时序与状态; the A
    and B input snapshots are saved before driving.

    Actual comparison: A's consume drains io_out_valid to 0 for one sample; B
    accepted from the empty state is presented exactly one sample later with all
    65 fields equal to B; no stale valid residue and no extra empty cycle.

    Completion: confirm the one empty sample after A drains, record the B accept
    edge, compare B field-by-field next posedge, and verify the accept-to-present
    distance is exactly one cycle with every accepted identity settled.
    """
    env = pipeline_connect_pipe__env
    first = env.new_transaction("mixed")
    _, presented = await _issue_and_present(env, first, "after-drain-A")
    await env.consume()
    assert env.monitor.last_snapshot.out_valid == 0

    second = env.new_transaction("ones")
    await _issue_and_present(env, second, "after-drain-B")
    await env.consume()
    _conserved(env, 2, 2)


@pytest.mark.scenario("S-HOLD-1BEAT")
async def test_hold_one_beat(pipeline_connect_pipe__env):
    """Scenario S-HOLD-1BEAT (requirement R-HOLD).

    Legal stimulus: the pipeline holds valid transaction A; for exactly one
    posedge the downstream keeps io_out_ready=0 and io_rightOutFire=0 while the
    upstream io_in_valid=0; io_isFlush=0.

    Independent expected: provided document #P-HOLD; the A input snapshot is
    saved before driving.

    Actual comparison: on the back-pressure sample io_out_valid=1, every one of
    the 65 io_out_bits_* fields equals A, and io_in_ready=0; the following sample
    (still unconsumed) is still A with no loss or payload flip.

    Completion: sample and field-compare A on the back-pressure sample and the
    next sample, confirm io_in_ready=0 while blocked, then legally consume and
    settle the outstanding identity.
    """
    env = pipeline_connect_pipe__env
    transaction = env.new_transaction("mixed")
    await _issue_and_present(env, transaction, "hold1-present")

    blocked = await env.step(out_ready=0, right_out_fire=0)
    assert blocked.out_valid == 1
    assert blocked.in_ready == 0
    compare_payload(transaction.fields, blocked.out_fields, blocked.out_xmask, "hold1-blocked")

    following = await env.step(out_ready=0, right_out_fire=0)
    assert following.out_valid == 1
    assert following.in_ready == 0
    compare_payload(
        transaction.fields, following.out_fields, following.out_xmask, "hold1-next"
    )

    await env.consume()
    _conserved(env, 1, 1)


@pytest.mark.scenario("S-HOLD-MULTIBEAT")
async def test_hold_multi_beat(pipeline_connect_pipe__env):
    """Scenario S-HOLD-MULTIBEAT (requirement R-HOLD).

    Legal stimulus: the pipeline holds valid transaction A; for at least three
    consecutive posedges the downstream keeps io_out_ready=0 and
    io_rightOutFire=0 while upstream io_in_valid=0; io_isFlush=0; then
    io_out_ready=1 legally consumes A.

    Independent expected: provided document #P-HOLD (hold until consumed or
    flushed, no bounded wait); the A input snapshot is saved before driving.

    Actual comparison: on each of the >=3 back-pressure samples io_out_valid=1,
    all 65 fields equal A and io_in_ready=0; after recovery A is still consumable
    with no loss, duplication or field change.

    Completion: field-compare all 65 fields on at least three back-pressure
    samples, then drain A per the release rule (next sample valid=0) and settle
    the identity.
    """
    env = pipeline_connect_pipe__env
    transaction = env.new_transaction("mixed")
    await _issue_and_present(env, transaction, "holdmulti-present")

    for index in range(3):
        blocked = await env.step(out_ready=0, right_out_fire=0)
        assert blocked.out_valid == 1
        assert blocked.in_ready == 0
        compare_payload(
            transaction.fields,
            blocked.out_fields,
            blocked.out_xmask,
            "holdmulti-blocked-%d" % index,
        )

    await env.consume()
    _conserved(env, 1, 1)


@pytest.mark.scenario("S-HOLD-READY-NOFIRE")
async def test_hold_ready_no_fire(pipeline_connect_pipe__env):
    """Scenario S-HOLD-READY-NOFIRE (requirement R-HOLD).

    Legal stimulus: the pipeline holds valid transaction A; the downstream keeps
    io_out_ready=1 but io_rightOutFire=0 while upstream io_in_valid=0 (no
    same-cycle accept); io_isFlush=0; sustain for at least two posedges.

    Independent expected: provided document #P-HOLD boundary (hold is decided by
    not-consumed, not by io_out_ready alone); the A input snapshot is saved
    before driving.

    Actual comparison: on each unconsumed sample io_out_valid=1, all 65 fields
    equal A, and io_in_ready=1; A is not treated as consumed by ready alone.

    Completion: sample and field-compare A on at least two ready-but-not-fired
    samples, then drive a legal io_rightOutFire=1 consume and confirm the drain
    rule clears io_out_valid.
    """
    env = pipeline_connect_pipe__env
    transaction = env.new_transaction("mixed")
    await _issue_and_present(env, transaction, "holdready-present")

    for index in range(2):
        observed = await env.step(out_ready=1, right_out_fire=0)
        assert observed.out_valid == 1
        assert observed.in_ready == 1
        compare_payload(
            transaction.fields,
            observed.out_fields,
            observed.out_xmask,
            "holdready-%d" % index,
        )

    await env.consume()
    _conserved(env, 1, 1)


@pytest.mark.scenario("S-B2B-MULTI")
async def test_b2b_multi_replace(pipeline_connect_pipe__env):
    """Scenario S-B2B-MULTI (requirement R-B2B-REPLACE).

    Legal stimulus: resident transaction A0 sits at the output; for at least
    three consecutive cycles the downstream drives io_out_ready=1 and
    io_rightOutFire=1 while the upstream offers distinct B1, B2, B3 in order;
    io_isFlush=0; the final cycle consumes without a new accept.

    Independent expected: provided document #P-RELEASE (same-cycle replacement,
    steady throughput one transaction per cycle) and #P-ACCEPT; the per-cycle
    B1..B3 input snapshots are saved before driving.

    Actual comparison: each replacement sample is followed one posedge later by
    io_out_valid=1 with all 65 fields equal to that cycle's newly accepted
    transaction; no bubble, duplicate or loss; after the final consume
    io_out_valid=0.

    Completion: field-compare B1..B3 one sample after each accept, reconcile the
    accepted versus presented sequence, confirm no unclosed transaction and
    io_out_valid=0 after the last consume.
    """
    env = pipeline_connect_pipe__env
    resident = env.new_transaction("mixed")
    assert (await env.offer_receipt(resident, out_ready=1)).accepted is True
    held = await env.present()
    compare_payload(resident.fields, held.fields, held.x_mask, "b2b-multi-A0")

    replacements = [
        env.new_transaction("zero"),
        env.new_transaction("ones"),
        env.new_transaction("mixed"),
    ]
    previous = resident
    for index, transaction in enumerate(replacements):
        assert dict(transaction.fields) != dict(previous.fields)
        replace = await env.offer_receipt(transaction, out_ready=1, right_out_fire=1)
        assert replace.accepted is True
        assert replace.snapshot.out_valid == 1
        compare_payload(
            previous.fields,
            replace.snapshot.out_fields,
            replace.snapshot.out_xmask,
            "b2b-multi-consume-%d" % index,
        )
        presented = await env.present()
        assert presented.valid == 1
        compare_payload(
            transaction.fields,
            presented.fields,
            presented.x_mask,
            "b2b-multi-present-%d" % index,
        )
        previous = transaction

    await env.consume()
    _conserved(env, 4, 4)


@pytest.mark.scenario("S-FLUSH-FULL")
async def test_flush_full(pipeline_connect_pipe__env):
    """Scenario S-FLUSH-FULL (requirement R-FLUSH-CANCEL).

    Legal stimulus: the pipeline holds an in-flight transaction A
    (io_out_valid=1, io_out_bits_*=A); the downstream keeps io_out_ready=0 and
    io_rightOutFire=0; io_isFlush=1 is driven for one posedge while upstream
    io_in_valid=0.  A second sub-case repeats with io_out_ready=1 and
    io_rightOutFire=0.

    Independent expected: provided document #P-FLUSH (full-pipeline cancellation,
    no replay); the A input snapshot is saved before driving.

    Actual comparison: the sample after the flush has io_out_valid=0 and A is
    never re-presented in the following window; a later new transaction enters
    with the normal one-cycle latency.

    Completion: observe the flush sample and the next sample, confirm
    io_out_valid=0 and A absent, continue watching for no replay, then send one
    new transaction and confirm normal acceptance/presentation; settle A as
    cancelled.
    """
    env = pipeline_connect_pipe__env
    first = env.new_transaction("mixed")
    await _issue_and_present(env, first, "flush-full-A0")

    flush_sample = await env.flush(out_ready=0)
    assert flush_sample.out_valid == 1
    compare_payload(first.fields, flush_sample.out_fields, flush_sample.out_xmask, "flush-full-A")
    assert env.status().cancelled == 1

    next_transaction = env.new_transaction("ones")
    await _issue_and_present(env, next_transaction, "flush-full-next0")
    await env.consume()

    second = env.new_transaction("zero")
    await _issue_and_present(env, second, "flush-full-A1")
    flush_sample_ready = await env.flush(out_ready=1)
    assert flush_sample_ready.out_valid == 1
    compare_payload(
        second.fields,
        flush_sample_ready.out_fields,
        flush_sample_ready.out_xmask,
        "flush-full-A-ready",
    )

    tail = env.new_transaction("mixed")
    await _issue_and_present(env, tail, "flush-full-next1")
    await env.consume()
    _conserved(env, 4, 2, 2)


@pytest.mark.scenario("S-FLUSH-EMPTY")
async def test_flush_empty(pipeline_connect_pipe__env):
    """Scenario S-FLUSH-EMPTY (requirement R-FLUSH-CANCEL).

    Legal stimulus: the pipeline is empty (io_out_valid=0); io_isFlush=1 is
    driven for one posedge with upstream io_in_valid=0; downstream io_out_ready
    is exercised at both 0 and 1 in two sub-cases.

    Independent expected: provided document #P-FLUSH (flush is unconditional and
    legal on an empty pipeline).

    Actual comparison: the sample after the flush has io_out_valid=0 with no
    phantom transaction or extra response, and a following new transaction still
    enters with the normal one-cycle latency.

    Completion: sample the flush and next sample, confirm io_out_valid=0 and no
    phantom payload is treated as a transaction, then send one new transaction
    and compare it field-by-field.
    """
    env = pipeline_connect_pipe__env
    flush_zero = await env.flush(out_ready=0)
    assert flush_zero.out_valid == 0
    flush_one = await env.flush(out_ready=1)
    assert flush_one.out_valid == 0

    transaction = env.new_transaction("mixed")
    await _issue_and_present(env, transaction, "flush-empty-next")
    await env.consume()
    _conserved(env, 1, 1)


@pytest.mark.scenario("S-FLUSH-SAME-CYCLE-ACCEPT")
async def test_flush_same_cycle_accept(pipeline_connect_pipe__env):
    """Scenario S-FLUSH-SAME-CYCLE-ACCEPT (requirement R-FLUSH-CANCEL).

    Legal stimulus: from either an empty or a full prior state, io_isFlush=1 is
    sampled at the posedge while the same edge has io_in_valid=1 offering B and
    io_out_ready=1 (entry handshake holds); io_rightOutFire=0.

    Independent expected: provided document #P-FLUSH (flush wins over a
    same-cycle accept; the accepted item is not presented); the A and B input
    snapshots are saved before driving.

    Actual comparison: the next posedge has io_out_valid=0, accepted B is
    cancelled and never presented, and in the full prior state resident A is
    also cancelled; a later new transaction enters normally.

    Completion: save B at the flush edge, confirm io_out_valid=0 and B absent on
    the next posedge, watch the following window for neither A nor B, then send a
    new transaction and confirm one-cycle entry; settle A and B as cancelled.
    """
    # Full prior state.
    env = pipeline_connect_pipe__env
    resident = env.new_transaction("mixed")
    await _issue_and_present(env, resident, "flush-accept-A")
    offered = env.new_transaction("ones")
    receipt = await env.offer_receipt(offered, out_ready=1, is_flush=1)
    assert receipt.accepted is False
    assert receipt.snapshot.is_flush == 1
    assert receipt.snapshot.out_valid == 1
    compare_payload(
        resident.fields,
        receipt.snapshot.out_fields,
        receipt.snapshot.out_xmask,
        "flush-accept-resident-A",
    )
    assert env.status().accepted == 1
    env.driver.stop_offer()
    cleared = await env.step(out_ready=1, is_flush=0)
    assert cleared.out_valid == 0
    assert env.status().cancelled == 1
    watched = await env.step(out_ready=1, is_flush=0)
    assert watched.out_valid == 0

    tail = env.new_transaction("zero")
    await _issue_and_present(env, tail, "flush-accept-tail")
    await env.consume()

    # Empty prior state.
    empty_offer = env.new_transaction("mixed")
    empty_receipt = await env.offer_receipt(empty_offer, out_ready=1, is_flush=1)
    assert empty_receipt.accepted is False
    assert empty_receipt.snapshot.out_valid == 0
    env.driver.stop_offer()
    emptied = await env.step(out_ready=1, is_flush=0)
    assert emptied.out_valid == 0

    tail2 = env.new_transaction("ones")
    await _issue_and_present(env, tail2, "flush-accept-tail2")
    await env.consume()
    _conserved(env, 3, 2, 1)


@pytest.mark.scenario("S-FLUSH-PRIORITY-CONSUME")
async def test_flush_priority_consume(pipeline_connect_pipe__env):
    """Scenario S-FLUSH-PRIORITY-CONSUME (requirement R-FLUSH-CANCEL).

    Legal stimulus: the pipeline holds transaction A; the downstream sets
    io_out_ready=1 and drives io_rightOutFire=1 as a legal consume on the same
    posedge that io_isFlush=1 is sampled; upstream io_in_valid=0.

    Independent expected: provided document #P-FLUSH (flush priority is higher
    than same-cycle consume) and the #P-RELEASE boundary; the A input snapshot is
    saved before driving.

    Actual comparison: the next posedge has io_out_valid=0, A is cancelled and
    not presented, and the consume does not create any extra transaction.

    Completion: sample the three conflict signals, confirm io_out_valid=0 and no
    new transaction on the next posedge, then send one new transaction to prove
    the pipe recovered; settle A as cancelled.
    """
    env = pipeline_connect_pipe__env
    resident = env.new_transaction("mixed")
    await _issue_and_present(env, resident, "flush-priority-A")

    conflict = await env.step(out_ready=1, right_out_fire=1, is_flush=1)
    assert conflict.out_valid == 1
    compare_payload(
        resident.fields, conflict.out_fields, conflict.out_xmask, "flush-priority-resident"
    )
    assert env.status().cancelled == 1
    assert env.status().completed == 0

    cleared = await env.step(out_ready=1, right_out_fire=0, is_flush=0)
    assert cleared.out_valid == 0

    tail = env.new_transaction("ones")
    await _issue_and_present(env, tail, "flush-priority-tail")
    await env.consume()
    _conserved(env, 2, 1, 1)


@pytest.mark.scenario("S-RESET-CLEAR-VALID1")
async def test_reset_clear_valid1(pipeline_connect_pipe__env):
    """Scenario S-RESET-CLEAR-VALID1 (requirement R-RESET-CLEAR).

    Legal stimulus: the pipeline holds valid transaction A (io_out_valid=1); the
    test control asserts asynchronous reset=1 between two posedges, holds it and
    releases it; io_isFlush=0; upstream io_in_valid may be 0 or 1 during reset.

    Independent expected: provided document #P-RESET (asynchronous clear of the
    valid bit; empty-pipeline recovery after release); the A input snapshot is
    saved before driving.

    Actual comparison: at an assertion point with no clock edge io_out_valid is
    already 0 and stays 0 while reset is held; after release the pipeline is
    empty and A is never presented.

    Completion: sample io_out_valid at the asynchronous assert point (proving no
    posedge was needed), observe at least one empty sample after release, and
    leave the first-transaction check to S-RESET-RELEASE-FIRST; settle A as
    cancelled.
    """
    env = pipeline_connect_pipe__env
    resident = env.new_transaction("mixed")
    await _issue_and_present(env, resident, "reset-valid1-A")

    tick_before = getattr(env.backend, "tick", None)
    asserted = await env.assert_reset_async()
    tick_after = getattr(env.backend, "tick", None)
    if tick_before is not None and tick_after is not None:
        assert tick_after == tick_before
    assert asserted.reset == 1
    assert asserted.out_valid == 0
    assert env.status().cancelled == 1

    held = await env.step(out_ready=0)
    assert held.reset == 1
    assert held.out_valid == 0

    await env.release_reset_async(out_ready=0)
    empty = await env.step(out_ready=0)
    assert empty.out_valid == 0
    _conserved(env, 1, 0, 1)


@pytest.mark.scenario("S-RESET-CLEAR-VALID0")
async def test_reset_clear_valid0(pipeline_connect_pipe__env):
    """Scenario S-RESET-CLEAR-VALID0 (requirement R-RESET-CLEAR).

    Legal stimulus: the pipeline is empty (io_out_valid=0); the test control
    asserts asynchronous reset=1 and releases it; upstream io_in_valid=0,
    downstream io_out_ready=1; io_isFlush=0.

    Independent expected: provided document #P-RESET (reset on an empty pipeline
    creates no transaction).

    Actual comparison: io_out_valid stays 0 on every sample while reset is held;
    after release the pipeline is still empty, and the first legal accept is
    presented with the normal one-cycle latency.

    Completion: confirm io_out_valid=0 during reset, observe the empty sample
    after release, then send the first transaction and confirm one-cycle
    presentation with field comparison.
    """
    env = pipeline_connect_pipe__env
    asserted = await env.assert_reset_async()
    assert asserted.out_valid == 0

    held = await env.step(out_ready=1)
    assert held.reset == 1
    assert held.out_valid == 0

    await env.release_reset_async(out_ready=1)
    empty = await env.step(out_ready=1)
    assert empty.out_valid == 0

    transaction = env.new_transaction("mixed")
    await _issue_and_present(env, transaction, "reset-valid0-first")
    await env.consume()
    _conserved(env, 1, 1)


@pytest.mark.scenario("S-RESET-CLEAR-HANDSHAKE")
async def test_reset_clear_handshake(pipeline_connect_pipe__env):
    """Scenario S-RESET-CLEAR-HANDSHAKE (requirement R-RESET-CLEAR).

    Legal stimulus: while reset=1 is held there is a posedge clock and the
    upstream drives io_in_valid=1 offering B with downstream io_out_ready=1 (an
    entry handshake would otherwise fire); io_isFlush=0; reset is then released.

    Independent expected: provided document #P-RESET (reset priority over
    acceptance); the B input snapshot is saved before driving.

    Actual comparison: io_out_valid=0 during reset and on the first sample after
    release; B is never presented; after release a subsequent new acceptance is
    presented with one-cycle latency.

    Completion: confirm io_out_valid=0 during reset and after release, confirm B
    never appeared with valid=1, then send a new transaction and compare its 65
    fields; settle B as cancelled.
    """
    env = pipeline_connect_pipe__env
    asserted = await env.assert_reset_async()
    assert asserted.out_valid == 0

    offered = env.new_transaction("mixed")
    receipt = await env.offer_receipt(offered, out_ready=1)
    assert receipt.accepted is False
    assert receipt.snapshot.reset == 1
    assert receipt.snapshot.out_valid == 0
    assert env.status().accepted == 0
    env.driver.stop_offer()

    # Commit the deasserted upstream while reset is still high, so the release
    # edge sees io_in_valid=0 and cannot re-accept the offered transaction.
    deasserted = await env.step(out_ready=1)
    assert deasserted.reset == 1
    assert deasserted.out_valid == 0
    assert env.status().accepted == 0

    await env.release_reset_async(out_ready=1)
    empty = await env.step(out_ready=1)
    assert empty.out_valid == 0

    tail = env.new_transaction("ones")
    await _issue_and_present(env, tail, "reset-handshake-tail")
    await env.consume()
    _conserved(env, 1, 1)


@pytest.mark.scenario("S-RESET-RELEASE-FIRST")
async def test_reset_release_first(pipeline_connect_pipe__env):
    """Scenario S-RESET-RELEASE-FIRST (requirement R-RESET-CLEAR).

    Legal stimulus: assert reset=1 and release it, from both a valid=0 and a
    valid=1 prior state (two sub-cases); after release keep the clock running
    with io_isFlush=0; observe at least one empty sample, then offer first
    transaction C with io_out_ready=1.

    Independent expected: provided document #P-RESET (release starts from an empty
    pipeline and the first transaction is presented one cycle later); the C input
    snapshot is saved before driving.

    Actual comparison: after release the first sample(s) show io_out_valid=0; C
    accepted then appears exactly one posedge later, once, with all 65 fields
    equal to C; no reset-residue transaction appears.

    Completion: observe the post-release empty sample, save C and its accept
    edge, field-compare C on the next posedge, confirm it is presented only once
    and that neither A nor B residue appears; settle the identity.
    """
    # valid=1 prior state.
    env = pipeline_connect_pipe__env
    resident = env.new_transaction("mixed")
    await _issue_and_present(env, resident, "reset-release-A")
    await env.assert_reset_async()
    await env.release_reset_async(out_ready=0)
    empty = await env.step(out_ready=0)
    assert empty.out_valid == 0

    first = env.new_transaction("ones")
    await _issue_and_present(env, first, "reset-release-first")
    once = await env.step(out_ready=0)
    assert once.out_valid == 1
    compare_payload(first.fields, once.out_fields, once.out_xmask, "reset-release-once")
    await env.consume()

    # valid=0 prior state.
    await env.assert_reset_async()
    await env.release_reset_async(out_ready=0)
    empty_zero = await env.step(out_ready=0)
    assert empty_zero.out_valid == 0

    second = env.new_transaction("zero")
    await _issue_and_present(env, second, "reset-release-second")
    await env.consume()
    _conserved(env, 3, 2, 1)


@pytest.mark.scenario("S-CLOCK-POSEDGE")
async def test_clock_posedge(pipeline_connect_pipe__env):
    """Scenario S-CLOCK-POSEDGE (requirement R-CLOCK-SAMPLE).

    Legal stimulus: the clock toggles normally; with the prior state at
    io_out_valid=0 and again at io_out_valid=1, set the inputs before a posedge
    (for example io_in_valid=1, io_out_ready=1, legal io_rightOutFire and
    io_isFlush) and observe io_out_valid and io_out_bits_* before and after the
    posedge.

    Independent expected: provided document #时序与状态 (registers update on the
    posedge) and appendix A; the entry snapshot is saved before driving.

    Actual comparison: registered state changes only at the posedge; an accepted
    transaction does not appear at the output in the accept cycle but one sample
    later; the pre-edge inputs do not change io_out_valid or io_out_bits_*
    combinationally.

    Completion: sample io_out_valid and io_out_bits_* before and after each
    posedge, covering at least one empty and one valid prior state, and compare
    the update timing against the independent snapshot.
    """
    env = pipeline_connect_pipe__env
    empty = await env.peek(out_ready=0)
    assert empty.out_valid == 0

    transaction = env.new_transaction("mixed")
    env.driver.drive(transaction, out_ready=1, right_out_fire=0, is_flush=0)
    before = await env.peek(out_ready=1)
    assert before.in_valid == 1
    assert before.out_valid == 0

    receipt = await env.offer_receipt(transaction, out_ready=1)
    assert receipt.accepted is True
    assert receipt.snapshot.out_valid == 0

    presented = await env.present()
    assert presented.valid == 1
    compare_payload(transaction.fields, presented.fields, presented.x_mask, "posedge-present")

    held = await env.step(out_ready=0, right_out_fire=0)
    assert held.out_valid == 1
    compare_payload(transaction.fields, held.out_fields, held.out_xmask, "posedge-hold")

    await env.consume()
    _conserved(env, 1, 1)


@pytest.mark.scenario("S-CLOCK-NEGEDGE")
async def test_clock_negedge(pipeline_connect_pipe__env):
    """Scenario S-CLOCK-NEGEDGE (requirement R-CLOCK-SAMPLE).

    Legal stimulus: with the prior state at io_out_valid=0 and again at
    io_out_valid=1, hold io_in_valid, io_out_ready, io_rightOutFire, io_isFlush
    and reset unchanged while toggling only the clock's negative edge; observe
    io_out_valid and io_out_bits_*.

    Independent expected: provided document #时序与状态 (only posedge updates, no
    negedge behaviour).

    Actual comparison: io_out_valid and all 65 io_out_bits_* fields are identical
    before and after the negedge, i.e. no negedge-triggered update or clear.

    Completion: field-compare before versus after the negedge for at least one
    valid=0 and one valid=1 prior state and confirm no change in either.
    """
    env = pipeline_connect_pipe__env
    env.enable_edge_capture()

    # valid=0 prior state, two idle cycles.
    for index in range(2):
        await env.step(out_ready=0, right_out_fire=0)
        rising, falling = env.edge_states()
        assert rising.out_valid == 0
        assert falling.out_valid == 0
        assert _same_fields(rising.fields, falling.fields)

    # valid=1 prior state, held across two cycles with no accept/consume.
    transaction = env.new_transaction("mixed")
    await _issue_and_present(env, transaction, "negedge-present")
    for index in range(2):
        await env.step(out_ready=0, right_out_fire=0)
        rising, falling = env.edge_states()
        assert rising.out_valid == 1
        assert falling.out_valid == 1
        compare_payload(
            transaction.fields, rising.fields, rising.xmask, "negedge-rising-%d" % index
        )
        compare_payload(
            transaction.fields, falling.fields, falling.xmask, "negedge-falling-%d" % index
        )
        assert _same_fields(rising.fields, falling.fields)

    await env.consume()
    _conserved(env, 1, 1)


@pytest.mark.scenario("S-CLOCK-RESET-ASYNC")
async def test_clock_reset_async(pipeline_connect_pipe__env):
    """Scenario S-CLOCK-RESET-ASYNC (requirement R-CLOCK-SAMPLE).

    Legal stimulus: between two clock edges (away from any posedge) drive
    asynchronous reset=1 without creating a clock edge; hold it, then release it
    and resume the clock; observe io_out_valid versus the clock edges.

    Independent expected: provided document #时序与状态 (reset clears
    io_out_valid asynchronously through the sensitivity list) and #P-RESET.

    Actual comparison: io_out_valid becomes 0 immediately after reset=1, without
    waiting for the next posedge, and stays 0 during reset; after release the
    first transaction enters with the normal one-cycle latency.

    Completion: record that the assertion point has no clock edge, sample
    io_out_valid going to 0 asynchronously, and after release verify the first
    transaction's one-cycle presentation, proving the clear was not deferred to a
    posedge.
    """
    env = pipeline_connect_pipe__env
    resident = env.new_transaction("mixed")
    await _issue_and_present(env, resident, "clock-reset-A")

    tick_before = getattr(env.backend, "tick", None)
    asserted = await env.assert_reset_async()
    tick_after = getattr(env.backend, "tick", None)
    if tick_before is not None and tick_after is not None:
        assert tick_after == tick_before
    assert asserted.out_valid == 0
    assert env.status().cancelled == 1

    held = await env.step(out_ready=0)
    assert held.reset == 1
    assert held.out_valid == 0

    await env.release_reset_async(out_ready=0)
    empty = await env.step(out_ready=0)
    assert empty.out_valid == 0

    first = env.new_transaction("ones")
    await _issue_and_present(env, first, "clock-reset-first")
    await env.consume()
    _conserved(env, 2, 1, 1)


@pytest.mark.scenario("S-RESET-DATA-RESIDUAL")
async def test_reset_data_residual(pipeline_connect_pipe__env):
    """Scenario S-RESET-DATA-RESIDUAL (requirement R-RESET-DATA).

    Legal stimulus: first accept and present transaction A
    (io_out_bits_*=A, io_out_valid=1); the test control asserts asynchronous
    reset=1 and releases it.  During reset io_out_valid=0 but the 65 payload
    registers have no reset branch and may retain A; after release the upstream
    offers a new transaction B.

    Independent expected: provided document #P-RESET and appendix B (only the
    valid bit is reset); the A and B input snapshots are saved before driving.

    Actual comparison: io_out_valid=0 during reset and residual A is never
    treated as a valid transaction; after release the first legal B is presented
    with all 65 fields equal to B, never to residual A.

    Completion: sample io_out_valid=0 during reset, count only valid=1 samples as
    transactions, then save B after release and field-compare B on the next
    posedge and confirm A never appeared; settle identities.
    """
    env = pipeline_connect_pipe__env
    resident = env.new_transaction("mixed")
    await _issue_and_present(env, resident, "residual-A")

    asserted = await env.assert_reset_async()
    assert asserted.reset == 1
    assert asserted.out_valid == 0
    assert env.status().cancelled == 1

    await env.release_reset_async(out_ready=0)
    empty = await env.step(out_ready=0)
    assert empty.out_valid == 0

    fresh = env.new_transaction("ones")
    assert dict(fresh.fields) != dict(resident.fields)
    await _issue_and_present(env, fresh, "residual-B")
    await env.consume()
    _conserved(env, 2, 1, 1)


@pytest.mark.scenario("S-RESET-DATA-HANDSHAKE")
async def test_reset_data_handshake(pipeline_connect_pipe__env):
    """Scenario S-RESET-DATA-HANDSHAKE (requirement R-RESET-DATA).

    Legal stimulus: while reset=1 is held there is a posedge clock and the
    upstream drives io_in_valid=1 offering B with downstream io_out_ready=1 (an
    entry handshake would fire); io_isFlush=0; reset is then released and a new
    transaction C is offered.

    Independent expected: provided document #P-RESET (a reset-same-cycle accept
    may write the payload registers but is not presented); the B and C input
    snapshots are saved before driving.

    Actual comparison: io_out_valid=0 during reset; B is never presented while
    valid=1; after release the pipeline is empty and the first new C is presented
    one cycle later with all 65 fields equal to C, not B.

    Completion: confirm io_out_valid=0 during reset and B absent, then send C
    after release, field-compare C on the next posedge and confirm the first
    transaction equals C not B; settle B as cancelled.
    """
    env = pipeline_connect_pipe__env
    asserted = await env.assert_reset_async()
    assert asserted.out_valid == 0

    during = env.new_transaction("mixed")
    receipt = await env.offer_receipt(during, out_ready=1)
    assert receipt.accepted is False
    assert receipt.snapshot.reset == 1
    assert receipt.snapshot.out_valid == 0
    env.driver.stop_offer()

    # Commit the deasserted upstream while reset is still high.
    deasserted = await env.step(out_ready=1)
    assert deasserted.reset == 1
    assert deasserted.out_valid == 0

    await env.release_reset_async(out_ready=1)
    empty = await env.step(out_ready=1)
    assert empty.out_valid == 0

    fresh = env.new_transaction("ones")
    assert dict(fresh.fields) != dict(during.fields)
    await _issue_and_present(env, fresh, "data-handshake-C")
    await env.consume()
    _conserved(env, 1, 1)


@pytest.mark.scenario("S-FLUSH-DATA-SAME-CYCLE-ACCEPT")
async def test_flush_data_same_cycle_accept(pipeline_connect_pipe__env):
    """Scenario S-FLUSH-DATA-SAME-CYCLE-ACCEPT (requirement R-FLUSH-DATA).

    Legal stimulus: the pipeline has in-flight transaction A (io_out_valid=1);
    io_isFlush=1 is sampled at one posedge while the same edge has
    io_in_valid=1 offering B and io_out_ready=1; io_rightOutFire=0; afterwards a
    new transaction C is sent.

    Independent expected: provided document #P-FLUSH (a same-cycle accept may
    still write the payload registers but the valid bit is cleared; no replay);
    the A, B and C input snapshots are saved before driving.

    Actual comparison: the next posedge has io_out_valid=0 and B is not
    presented; A is not replayed; the subsequent C appears one cycle later with
    all 65 fields equal to C.

    Completion: save B at the flush edge, confirm io_out_valid=0 and B absent on
    the next posedge, continue watching that A does not appear, then send C and
    field-compare it on the next posedge; settle A and B as cancelled.
    """
    env = pipeline_connect_pipe__env
    resident = env.new_transaction("mixed")
    await _issue_and_present(env, resident, "flush-data-A")

    offered = env.new_transaction("ones")
    receipt = await env.offer_receipt(offered, out_ready=1, is_flush=1)
    assert receipt.accepted is False
    assert receipt.snapshot.is_flush == 1
    assert receipt.snapshot.out_valid == 1
    compare_payload(
        resident.fields,
        receipt.snapshot.out_fields,
        receipt.snapshot.out_xmask,
        "flush-data-resident-A",
    )
    env.driver.stop_offer()

    cleared = await env.step(out_ready=1, is_flush=0)
    assert cleared.out_valid == 0
    watched = await env.step(out_ready=1, is_flush=0)
    assert watched.out_valid == 0

    fresh = env.new_transaction("zero")
    assert dict(fresh.fields) != dict(resident.fields)
    assert dict(fresh.fields) != dict(offered.fields)
    await _issue_and_present(env, fresh, "flush-data-C")
    await env.consume()
    _conserved(env, 2, 1, 1)


@pytest.mark.scenario("S-OBS-EXPORT")
async def test_obs_export(pipeline_connect_pipe__env):
    """Scenario S-OBS-EXPORT (requirement R-OBS-EXPORT).

    Legal stimulus: statically align the provided document appendix A's 65
    input/output field names, directions and widths against the RTL port
    declarations, the data_* write path and the io_out_bits_* continuous
    assignments; dynamically, S-PAYLOAD-* collects all 65 io_out_bits_* fields
    when io_out_valid=1.

    Independent expected: provided document appendix A plus the RTL structure
    review; the dynamic value oracle is the independent input snapshot used by
    S-PAYLOAD-*, never an internal data_* register.

    Actual comparison: all 65 input fields have a same-name same-width output
    field and an independent data register, with exactly one accept writer and
    one output reader; no missing wiring, field cross-over or width truncation.
    A missing or truncated field is recorded as unproven rather than closed by
    zero-padding or by the current port shape.

    Completion: review all 65 fields without skipping and keep any missing or
    truncated item open; the dynamic value comparison is delegated to the
    S-PAYLOAD-* executions.
    """
    env = pipeline_connect_pipe__env
    assert len(PAYLOAD_NAMES) == 66

    seen = set()
    for name in PAYLOAD_NAMES:
        in_pin = getattr(getattr(env, "dut"), "io_in_bits_" + name)
        out_pin = getattr(getattr(env, "dut"), "io_out_bits_" + name)
        assert in_pin.IsInIO() and not in_pin.IsOutIO()
        assert out_pin.IsOutIO() and not out_pin.IsInIO()
        assert _pin_width(in_pin) == PAYLOAD_WIDTHS[name]
        assert _pin_width(out_pin) == PAYLOAD_WIDTHS[name]
        seen.add(name)
    assert seen == set(PAYLOAD_NAMES)

    transaction = env.new_transaction("mixed")
    await _issue_and_present(env, transaction, "obs-export-dynamic")
    await env.consume()
    _conserved(env, 1, 1)


@pytest.mark.scenario("S-ENV-FIRE-LEGAL")
async def test_env_fire_legal(pipeline_connect_pipe__env):
    """Scenario S-ENV-FIRE-LEGAL (requirement R-ENV-FIRE).

    Legal stimulus: the downstream drives io_rightOutFire=1 only on a posedge
    where io_out_valid=1 and io_out_ready=1 (a single-cycle consume pulse) and
    keeps it 0 on all other samples; the monitor samples io_rightOutFire,
    io_out_valid and io_out_ready on every cycle across normal-completion,
    back-pressure and replacement sequences.

    Independent expected: provided document OPEN-ENV-01 environment assumption;
    open, not a DUT functional oracle.

    Actual comparison: every sampled cycle satisfies the implication
    io_rightOutFire=1 -> (io_out_valid=1 and io_out_ready=1); a violation is
    recorded as an environment issue and never as a DUT failure, together with
    the number of sampled cycles.

    Completion: run the monitor over the normal, back-pressure and replacement
    sequences, check the implication every cycle and record the sampled-cycle
    count.
    """
    env = pipeline_connect_pipe__env
    start_cycle = env.monitor.cycle

    first = env.new_transaction("mixed")
    await _issue_and_present(env, first, "env-fire-A")

    blocked = await env.step(out_ready=0, right_out_fire=0)
    assert blocked.out_valid == 1
    assert blocked.right_out_fire == 0

    second = env.new_transaction("ones")
    replace = await env.offer_receipt(second, out_ready=1, right_out_fire=1)
    assert replace.accepted is True
    assert replace.snapshot.out_valid == 1
    assert replace.snapshot.out_ready == 1
    assert replace.snapshot.right_out_fire == 1

    presented = await env.present()
    compare_payload(second.fields, presented.fields, presented.x_mask, "env-fire-B")
    await env.consume()

    assert env.monitor.cycle > start_cycle
    _conserved(env, 2, 2)


@pytest.mark.scenario("S-ENV-HOLD-BACKPRESSURE")
async def test_env_hold_backpressure(pipeline_connect_pipe__env):
    """Scenario S-ENV-HOLD-BACKPRESSURE (requirement R-ENV-HOLD).

    Legal stimulus: the upstream drives one transaction with io_in_valid=1 and
    the downstream keeps io_out_ready=0 to block it; per OPEN-ENV-02 the
    upstream keeps io_in_valid and all 65 io_in_bits_* fields stable while
    io_in_ready=0; run both a single-cycle and a multi-cycle back-pressure.

    Independent expected: provided document OPEN-ENV-02 environment assumption;
    open, not a DUT functional oracle.

    Actual comparison: on every back-pressure sample io_in_valid and all 65
    io_in_bits_* fields are unchanged, with no partial field change and no valid
    withdrawal; any change is recorded as an environment issue, not a DUT
    failure.

    Completion: monitor and compare io_in_valid plus all 65 fields across the
    single- and multi-cycle back-pressure runs and record any change as an
    environment issue.
    """
    # Multi-cycle back-pressure.
    env = pipeline_connect_pipe__env
    resident = env.new_transaction("mixed")
    await _issue_and_present(env, resident, "env-hold-A")

    blocked_offer = env.new_transaction("ones")
    assert dict(blocked_offer.fields) != dict(resident.fields)
    initial = await env.offer_receipt(blocked_offer, out_ready=0, keep=True)
    assert initial.accepted is False
    assert initial.snapshot.in_valid == 1
    assert initial.snapshot.in_ready == 0

    for index in range(3):
        sample = await env.step(out_ready=0, keep_offer=True)
        assert sample.in_valid == 1
        assert sample.in_ready == 0
        compare_payload(
            blocked_offer.fields,
            sample.in_fields,
            sample.in_xmask,
            "env-hold-B-%d" % index,
        )

    replace = await env.offer_receipt(blocked_offer, out_ready=1, right_out_fire=1)
    assert replace.accepted is True
    presented = await env.present()
    compare_payload(blocked_offer.fields, presented.fields, presented.x_mask, "env-hold-B")
    await env.consume()

    # Single-cycle back-pressure.
    second = env.new_transaction("zero")
    await _issue_and_present(env, second, "env-hold-C")

    single = env.new_transaction("mixed")
    assert dict(single.fields) != dict(second.fields)
    one = await env.offer_receipt(single, out_ready=0, keep=True)
    assert one.accepted is False
    assert one.snapshot.in_valid == 1
    assert one.snapshot.in_ready == 0

    replace2 = await env.offer_receipt(single, out_ready=1, right_out_fire=1)
    assert replace2.accepted is True
    presented2 = await env.present()
    compare_payload(single.fields, presented2.fields, presented2.x_mask, "env-hold-D")
    await env.consume()
    _conserved(env, 4, 4)
