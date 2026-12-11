"""Fixed candidate leaf-contract trajectories on the registered Queue RTL."""

import pytest

from suites.cache.l2.testbenches.queue.coverage import EXTRA_FIELDS, ResetTrial
from suites.cache.l2.testbenches.queue.transactions import Offer


A = Offer(10, (0x101, 0x21, 1, 0x41, 0x801))
B = Offer(11, (0x102, 0x22, 0, 0x42, 0x802))
C = Offer(12, (0x80000103, 0x203, 1, 0x83, 0x80000000803))
D = Offer(13, (0x104, 0x24, 0, 0x44, 0x804))
X = Offer(14, (0x105, 0x25, 1, 0x45, 0x805))
Y = Offer(15, (0x106, 0x26, 0, 0x46, 0x806))
Z = Offer(16, (0x107, 0x27, 1, 0x47, 0x807))
P = Offer(17, (0x108, 0x28, 0, 0x48, 0x808))
N = Offer(19, (0x10D, 0x2D, 1, 0x4D, 0x80D))
FIRST_ROUND = (A, B, C, D)
SECOND_ROUND = (
    Offer(20, (0x201, 0x121, 0, 0x51, 0x901)),
    Offer(21, (0x202, 0x122, 1, 0x52, 0x902)),
    Offer(22, (0x203, 0x123, 0, 0x53, 0x903)),
    Offer(23, (0x204, 0x124, 1, 0x54, 0x904)),
)


def _check_edge(edge, *, ready, before=None, after=None, transferred=None,
                offer=None, rejected=False, reset=False):
    """Compare a monitor result with the case's fixed input-history answer."""
    assert (edge.reset, edge.ready) == (reset, ready)
    if offer is None:
        assert (edge.enq, edge.extras, edge.offered_uid) == (None, None, None)
        assert (edge.expected_accepted_uid, edge.expected_rejected_uid) == (None, None)
    else:
        assert (edge.enq, edge.extras, edge.offered_uid) == (offer.payload, offer.extras, offer.uid)
        predicted = (None, offer.uid) if rejected else (offer.uid, None)
        assert (edge.expected_accepted_uid, edge.expected_rejected_uid) == predicted
    assert edge.before == (before.payload if before is not None else None), "pre-edge head"
    assert edge.after == (after.payload if after is not None else None), "settled post-edge head"
    delivery = (transferred.payload, transferred.uid) if transferred is not None else (None, None)
    assert (edge.transfer, edge.delivered_uid) == delivery


async def _fill(queue_env, items):
    edges = []
    for index, item in enumerate(items):
        edge = await queue_env.step(item)
        _check_edge(edge, ready=False, offer=item, before=items[0] if index else None,
                    after=items[0])
        edges.append(edge)
    return tuple(edges)


async def _drain(queue_env, items):
    edges = await queue_env.drain(limit=len(items))
    for index, (edge, item) in enumerate(zip(edges, items, strict=True)):
        next_head = items[index + 1] if index + 1 < len(items) else None
        _check_edge(edge, ready=True, before=item, after=next_head, transferred=item)
    return edges


async def _empty_ready(queue_env):
    edge = await queue_env.step(ready=True)
    _check_edge(edge, ready=True)
    return edge


async def _ready_recovery(queue_env, item):
    idle = await _empty_ready(queue_env)
    launch = await queue_env.step(item, ready=True)
    _check_edge(launch, ready=True, offer=item, after=item)
    received, = await _drain(queue_env, (item,))
    tail = await _empty_ready(queue_env)
    queue_env.finish()
    return idle, launch, received, tail


def _public_trajectory(edges):
    return [(edge.ready, edge.reset, edge.before, edge.after, edge.transfer) for edge in edges]


async def _reset_trial(queue_env, old, new, held_offer=None):
    await _fill(queue_env, old)
    old_head = old[0] if old else None
    quiet = await queue_env.step()
    _check_edge(quiet, ready=False, before=old_head, after=old_head)
    assertion = await queue_env.set_reset(True)
    assert assertion.before_cycle == assertion.after_cycle == quiet.cycle
    assert (assertion.reset_before, assertion.reset_after) == (False, True)
    assert (assertion.before, assertion.after) == (old_head.payload if old_head else None, None)
    assert assertion.cancelled_uids == tuple(item.uid for item in old)

    held = await queue_env.step(held_offer)
    _check_edge(held, ready=False, reset=True, offer=held_offer, rejected=held_offer is not None)
    release = await queue_env.set_reset(False)
    assert release.before_cycle == release.after_cycle == held.cycle
    assert (release.reset_before, release.reset_after) == (True, False)
    assert (release.before, release.after, release.cancelled_uids) == (None, None, ())
    return ResetTrial(assertion=assertion, held=held, release=release,
                      recovery=await _ready_recovery(queue_env, new))


@pytest.mark.scenario("S-Q-FIELDS")
@pytest.mark.parametrize(
    "payload",
    [
        pytest.param((0, 0, 0, 0, 0), id="zero"),
        pytest.param((1, 0, 0, 0, 0), id="tag-low"),
        pytest.param((0, 1, 0, 0, 0), id="set-low"),
        pytest.param((0, 0, 1, 0, 0), id="needT"),
        pytest.param((0, 0, 0, 1, 0), id="source-low"),
        pytest.param((0, 0, 0, 0, 1), id="vaddr-low"),
        pytest.param((1 << 31, 0, 0, 0, 0), id="tag-high"),
        pytest.param((0, 1 << 9, 0, 0, 0), id="set-high"),
        pytest.param((0, 0, 0, 1 << 7, 0), id="source-high"),
        pytest.param((0, 0, 0, 0, 1 << 43), id="vaddr-high"),
        pytest.param((0xA5C35A81, 0x2D3, 1, 0x96, 0xA123456789B), id="mixed"),
    ],
)
async def test_payload_fields_preserve_bits(queue_env, payload):
    """From reset-empty, offer payload once with R=0 and zero extras.

    Treat the synthetic values as leaf-port pressure pending producer encoding
    evidence. Compare the driven input vector and EV on the offer edge. The
    fixed answer from C-FIELDS is V=0/no transfer before that edge, then V=1
    with all five original fields at the first stable post-edge sample. On
    the next EV=0, R=1 edge, compare the same fields and settle one UID.
    Observe one extra ready edge with V=0 and no transfer, then finish.
    """
    async with queue_env:
        item = Offer(10, payload)
        await _fill(queue_env, (item,))
        await _drain(queue_env, (item,))
        await _empty_ready(queue_env)
        assert queue_env.checker.delivered == [item.uid]
        queue_env.finish()


@pytest.mark.scenario("S-Q-ISOLATION")
@pytest.mark.parametrize(
    "field,value",
    [
        pytest.param("hit", 1, id="hit"),
        pytest.param("prefetched", 1, id="prefetched"),
        pytest.param("cdp_vpn_train_valid", 1, id="cdp_vpn_train_valid"),
        pytest.param("cdp_filter_train_hit", 1, id="cdp_filter_train_hit"),
        pytest.param("cdp_filter_train_evict", 1, id="cdp_filter_train_evict"),
        pytest.param("is_cdp_train", 1, id="is_cdp_train"),
        pytest.param("is_other_train", 1, id="is_other_train"),
        pytest.param("pfsource", 0xF, id="pfsource"),
        pytest.param("reqsource", 0x1F, id="reqsource"),
        pytest.param("evict_tag", 0xFFFFFFFF, id="evict_tag"),
        pytest.param("evict_set", 0x3FF, id="evict_set"),
    ],
)
async def test_extra_field_has_no_leaf_effect(queue_env, field, value):
    """Pair two reset-empty histories; offer A with all extras zero or field=value.

    This single-field change is leaf-port pressure. Use the monitored
    inputs to confirm just the selected extra differs. Keep R=0 on the
    offer edge and one EV=0 wait edge. For C-ISOLATION compare each run to
    the fixed A trajectory: empty before the offer, A at the first stable
    post-edge sample and both wait samples, zero transfers until R=1.
    Align pre-edge and stable post-edge snapshots by relative edge and
    compare V, all valid fields and handshakes across the pair. Each run
    delivers A once on the first ready edge, then checks one ready empty
    edge and finishes with its own UID settled.
    """
    control = A
    variant = Offer(20, A.payload, tuple(value if name == field else 0 for name in EXTRA_FIELDS))
    async with queue_env:
        traces = []
        for item in (control, variant):
            assertion = await queue_env.set_reset(True)
            assert assertion.before == assertion.after is None
            assert assertion.cancelled_uids == ()
            held = await queue_env.step()
            _check_edge(held, ready=False, reset=True)
            release = await queue_env.set_reset(False)
            assert release.before == release.after is None

            launch, = await _fill(queue_env, (item,))
            wait = await queue_env.step()
            _check_edge(wait, ready=False, before=item, after=item)
            received, = await _drain(queue_env, (item,))
            traces.append((launch, wait, received, await _empty_ready(queue_env)))
            queue_env.finish()

        baseline, perturbed = traces
        assert _public_trajectory(baseline) == _public_trajectory(perturbed)
        changed = [(name, before, after) for name, before, after in
                   zip(EXTRA_FIELDS, baseline[0].extras, perturbed[0].extras, strict=True)
                   if before != after]
        assert changed == [(field, 0, value)]
        assert queue_env.checker.delivered == [control.uid, variant.uid]
        assert queue_env.coverage.sample_isolation(baseline, perturbed) == field


@pytest.mark.scenario("S-Q-EMPTY")
@pytest.mark.parametrize("origin", ["reset-release", "drained"])
async def test_empty_origin_with_continuous_ready(queue_env, origin):
    """Use reset-empty or offer B at R=0 and drain B at R=1 to prove empty.

    Hold R=1 throughout the measured sequence: idle, offer A, then stop
    offering. The C-EMPTY fixed timeline requires no handshake and V=0
    at the idle and offer edges, and V=1 with A's five fields at the first
    stable sample after the offer. The next edge delivers A exactly once
    and returns to empty. Check one additional ready edge without a
    transfer and finish, including B in the UID ledger for the drained case.
    """
    async with queue_env:
        if origin == "drained":
            await _fill(queue_env, (B,))
            await _drain(queue_env, (B,))
        edges = await _ready_recovery(queue_env, A)
        label = "after_drain" if origin == "drained" else "after_reset"
        expected_uids = [B.uid, A.uid] if origin == "drained" else [A.uid]
        assert queue_env.checker.delivered == expected_uids
        assert queue_env.coverage.sample_empty(edges, origin=label) == label


@pytest.mark.scenario("S-Q-FULL")
async def test_full_pressure_and_next_edge_reuse(queue_env):
    """Fill with A/B/C/D on four R=0 edges from reset-empty.

    Apply leaf-port pressure by offering X with R=0 and Y with R=1 on the
    next two edges. Monitor actual offers and keep X/Y unique. From the
    fixed C-FULL pre-edge capacity rule, X leaves A stable before and after
    its edge without transfer. Y transfers A, exposes B after settling and
    is also rejected. Offer Z at R=1 on the next edge. It transfers B,
    exposes C after settling and accepts Z into the slot available before
    that edge. Compare five fields per effective observation and require
    X/Y absent throughout the valid trajectory. Drain C/D/Z on exactly
    three ready edges, observe one extra empty edge and settle all offer
    UIDs, including the two predicted rejections.
    """
    async with queue_env:
        await _fill(queue_env, FIRST_ROUND)
        blocked = await queue_env.step(X)
        _check_edge(blocked, ready=False, offer=X, rejected=True, before=A, after=A)
        full_pop = await queue_env.step(Y, ready=True)
        _check_edge(full_pop, ready=True, offer=Y, rejected=True, before=A, after=B, transferred=A)
        reuse = await queue_env.step(Z, ready=True)
        _check_edge(reuse, ready=True, offer=Z, before=B, after=C, transferred=B)

        await _drain(queue_env, (C, D, Z))
        await _empty_ready(queue_env)
        assert queue_env.checker.rejected == {X.uid, Y.uid}
        assert queue_env.checker.delivered == [A.uid, B.uid, C.uid, D.uid, Z.uid]
        queue_env.finish()


@pytest.mark.scenario("S-Q-MIDDLE")
@pytest.mark.parametrize("occupancy", [1, 2, 3])
@pytest.mark.parametrize("operation", ["enqueue", "dequeue", "exchange"])
async def test_middle_occupancy_and_operation(queue_env, occupancy, operation):
    """Rebuild the first occupancy entries of A/B/C with R=0.

    On the target edge offer Z at R=0 for enqueue, use EV=0 and R=1 for
    dequeue, or offer Z at R=1 for exchange. Check monitored EV/R and the
    old head A before the edge. Based on C-MIDDLE and fixed input order,
    enqueue has no transfer and retains A. Dequeue transfers A and leaves
    B or empty. Exchange transfers A and leaves B if an old entry remains,
    otherwise Z. Compare V and valid five fields at the stable post-edge
    sample. The respective drain budgets are n+1, n-1 and n, with old
    survivors ordered before Z if present. Check each transfer and UID,
    then check one extra ready empty edge and finish.
    """
    old = FIRST_ROUND[:occupancy]
    async with queue_env:
        await _fill(queue_env, old)
        if operation == "enqueue":
            edge = await queue_env.step(Z)
            _check_edge(edge, ready=False, offer=Z, before=A, after=A)
            remainder = (*old, Z)
        else:
            offer = Z if operation == "exchange" else None
            remainder = (*old[1:], Z) if offer is not None else old[1:]
            after = remainder[0] if remainder else None
            edge = await queue_env.step(offer, ready=True)
            _check_edge(edge, ready=True, offer=offer, before=A, after=after, transferred=A)

        await _drain(queue_env, remainder)
        await _empty_ready(queue_env)
        expected = old if operation == "dequeue" else (*old, Z)
        assert queue_env.checker.delivered == [item.uid for item in expected]
        queue_env.finish()


@pytest.mark.scenario("S-Q-STALL")
@pytest.mark.parametrize(
    "wait_edges,append",
    [
        pytest.param(1, False, id="one-no-append"),
        pytest.param(2, False, id="two-no-append"),
        pytest.param(1, True, id="one-append-to-full"),
        pytest.param(2, True, id="two-append-to-full"),
    ],
)
async def test_stall_duration_and_append(queue_env, wait_edges, append):
    """With R=0, preload A when idle, A/B/C for one append or A/B for two.

    Keep R=0 and EV=0 on the selected non-append waits. In the append cases
    offer D alone or C then D during the waits, filling the queue. Fixed
    C-STALL expectations are V=1, A's five fields and no transfer at each
    wait, with the head compared before the edge and after settling.
    Stop offering and restore R=1. The first ready edge delivers A, then
    only the full cases deliver B/C/D. Bound the ready drain to one or
    four edges, check an extra ready edge with no transfer and finish.
    """
    initial_count = len(FIRST_ROUND) - wait_edges if append else 1
    items = FIRST_ROUND if append else (A,)
    additions = items[initial_count:] if append else (None,) * wait_edges
    async with queue_env:
        await _fill(queue_env, items[:initial_count])
        waits = []
        for offer in additions:
            edge = await queue_env.step(offer)
            _check_edge(edge, ready=False, offer=offer, before=A, after=A)
            waits.append(edge)

        received = await _drain(queue_env, items)
        await _empty_ready(queue_env)
        assert queue_env.checker.delivered == [item.uid for item in items]
        queue_env.finish()
        duration = "one" if wait_edges == 1 else "many"
        suffix = "to_full" if append else "no_append"
        assert queue_env.coverage.sample_stall((*waits, received[0])) == f"{duration}_{suffix}"


@pytest.mark.scenario("S-Q-FIFO")
async def test_fifo_two_rounds_in_one_epoch(queue_env):
    """Fill A/B/C/D with R=0, then stop offering and drain on four R=1 edges.

    Establish empty with one quiet ready edge. Without reset repeat with
    E/F/G/H. C-FIFO fixes the eight deliveries in the submitted order
    using distinct input vectors and UIDs. At each ready edge compare
    the valid old head and transfer, and check the settled new head.
    Compare D, the empty interval and E explicitly to detect stale slots
    at the round boundary. The final extra ready edge has V=0 and no
    transfer. Finish with eight matched deliveries and all UIDs settled.
    """
    async with queue_env:
        first_fill = await _fill(queue_env, FIRST_ROUND)
        first_receive = await _drain(queue_env, FIRST_ROUND)
        gap = await _empty_ready(queue_env)
        second_fill = await _fill(queue_env, SECOND_ROUND)
        second_receive = await _drain(queue_env, SECOND_ROUND)
        tail = await _empty_ready(queue_env)
        assert queue_env.checker.delivered == [item.uid for item in (*FIRST_ROUND, *SECOND_ROUND)]
        queue_env.finish()
        trace = (*first_fill, *first_receive, gap, *second_fill, *second_receive, tail)
        assert queue_env.coverage.sample_fifo(trace) == ("first_round", "wrap_boundary", "second_round")


@pytest.mark.scenario("S-Q-RESET")
@pytest.mark.parametrize(
    "occupancy",
    [
        pytest.param(0, id="empty"),
        pytest.param(2, id="partial"),
        pytest.param(4, id="full"),
    ],
)
async def test_async_reset_from_each_occupancy(queue_env, occupancy):
    """Build the selected prefix of A/B/C/D from reset-empty with R=0.

    With EV=R=0, assert reset between rising edges and sample both stable
    sides before the next rising edge. The fixed C-RESET answer is the
    pre-assertion A for nonempty cases, empty immediately afterward and
    cancellation of precisely the old in-flight UIDs. Empty cancels none.
    Hold reset across one quiet edge, release between edges and check one
    EV=0, R=1 idle edge. With R=1 offer new-epoch N once. Check no transfer
    on the offer edge and all five fields of N at the settled post-edge
    sample. The next ready edge delivers only N. Check an extra ready
    empty edge and finish with no old-epoch delivery after assertion.
    """
    old = FIRST_ROUND[:occupancy]
    async with queue_env:
        trial = await _reset_trial(queue_env, old, N)
        assert queue_env.checker.cancelled == {item.uid for item in old}
        assert queue_env.checker.delivered == [N.uid]
        assert queue_env.coverage.sample_reset_recovery(trial) == "new_epoch_transfer"


@pytest.mark.scenario("S-Q-RESET-HELD")
async def test_offer_during_held_reset_and_quiet_control(queue_env):
    """Pair two A/B histories with reset asserted between edges at EV=R=0.

    Sample before and after assertion ahead of the next rising edge and
    require both old UIDs cancelled. Compare a quiet held edge with an
    edge at stable RST=1, R=0 offering unique P as leaf-port pressure.
    Monitor actual EV and all five P fields across that edge and check
    V=0 and no transfer. Withdraw EV before releasing reset between edges.
    C-RESET predicts both histories have no effective head during hold
    and no old item or P after release. Check the first ready idle edge,
    then offer N with R=1. Check empty before its offer edge and N's five
    fields at the first stable post-edge sample. Deliver only N on the
    next ready edge, check one extra empty ready edge and finish both
    ledgers. Compare the paired public trajectories for logical isolation.
    """
    second_old = (Offer(30, A.payload), Offer(31, B.payload))
    second_new = Offer(39, N.payload)
    async with queue_env:
        quiet = await _reset_trial(queue_env, (A, B), N)
        pressure = await _reset_trial(queue_env, second_old, second_new, held_offer=P)
        assert _public_trajectory((quiet.held, *quiet.recovery)) == _public_trajectory(
            (pressure.held, *pressure.recovery)
        )
        assert queue_env.checker.cancelled == {A.uid, B.uid, *(item.uid for item in second_old)}
        assert queue_env.checker.rejected == {P.uid}
        assert queue_env.checker.delivered == [N.uid, second_new.uid]
        assert queue_env.coverage.sample_held_offers(quiet, pressure) == ("quiet", "proposal")
