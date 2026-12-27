"""Real DUT trajectories for the remaining active Queue scenarios.

The expected values below come from fixed input histories and the candidate
leaf rules in ``docs/spec/verification/queue.md``.  The synthetic payloads and
extra-field patterns are leaf-port pressure only; they do not claim producer
reachability, and the inferred/open boundaries remain open.
"""

import pytest

from suites.cache.l2.testbenches.queue.coverage import EXTRA_FIELDS, ResetTrial
from suites.cache.l2.testbenches.queue.transactions import Offer, ZERO_EXTRAS


A = Offer(10, (0x101, 0x21, 1, 0x41, 0x801), ZERO_EXTRAS)
B = Offer(11, (0x102, 0x22, 0, 0x42, 0x802), ZERO_EXTRAS)
C = Offer(
    12,
    (0x80000103, 0x203, 1, 0x83, 0x80000000803),
    ZERO_EXTRAS,
)
D = Offer(13, (0x104, 0x24, 0, 0x44, 0x804), ZERO_EXTRAS)
P = Offer(17, (0x108, 0x28, 0, 0x48, 0x808), ZERO_EXTRAS)
N = Offer(19, (0x10D, 0x2D, 1, 0x4D, 0x80D), ZERO_EXTRAS)
FIRST_ROUND = (A, B, C, D)
SECOND_ROUND = (
    Offer(20, (0x201, 0x121, 0, 0x51, 0x901), ZERO_EXTRAS),
    Offer(21, (0x202, 0x122, 1, 0x52, 0x902), ZERO_EXTRAS),
    Offer(22, (0x203, 0x123, 0, 0x53, 0x903), ZERO_EXTRAS),
    Offer(23, (0x204, 0x124, 1, 0x54, 0x904), ZERO_EXTRAS),
)



def _assert_edge(
    edge,
    *,
    occupancy,
    ready,
    offer=None,
    accepted=None,
    before=None,
    after=None,
    transferred=None,
    reset=False,
):
    """Compare one observed edge with a fixed input-history expectation."""
    assert (edge.reset, edge.ready, edge.occupancy) == (
        reset,
        ready,
        occupancy,
    )
    if offer is None:
        assert accepted is None
        assert (edge.enq, edge.extras, edge.offered_uid) == (None, None, None)
        assert (
            edge.expected_accepted_uid,
            edge.expected_rejected_uid,
        ) == (None, None)
    else:
        assert type(accepted) is bool
        assert (
            edge.enq,
            edge.extras,
            edge.offered_uid,
        ) == (offer.payload, offer.extras, offer.uid)
        predicted = (offer.uid, None) if accepted else (None, offer.uid)
        assert (
            edge.expected_accepted_uid,
            edge.expected_rejected_uid,
        ) == predicted

    delivery = (
        (transferred.payload, transferred.uid)
        if transferred is not None
        else (None, None)
    )
    assert (
        edge.before,
        edge.after,
        edge.transfer,
        edge.delivered_uid,
    ) == (
        before.payload if before is not None else None,
        after.payload if after is not None else None,
        *delivery,
    )


async def _fill(queue_env, items):
    """Append a fixed sequence from empty without asserting output ready."""
    assert 1 <= len(items) <= 4
    head = items[0]
    before = None
    edges = []
    for occupancy, item in enumerate(items):
        edge = await queue_env.step(item, ready=False)
        _assert_edge(
            edge,
            occupancy=occupancy,
            ready=False,
            offer=item,
            accepted=True,
            before=before,
            after=head,
        )
        before = head
        edges.append(edge)
    return tuple(edges)


async def _drain(queue_env, items):
    """Consume a declared pending sequence in order without new proposals."""
    assert items
    edges = await queue_env.drain(limit=len(items))
    assert len(edges) == len(items)
    for index, edge in enumerate(edges):
        next_head = items[index + 1] if index + 1 < len(items) else None
        _assert_edge(
            edge,
            occupancy=len(items) - index,
            ready=True,
            before=items[index],
            after=next_head,
            transferred=items[index],
        )
    return edges


async def _empty_ready(queue_env):
    edge = await queue_env.step(ready=True)
    _assert_edge(edge, occupancy=0, ready=True)
    return edge


async def _ready_recovery(queue_env, item):
    """Observe idle, no-bypass offer, unique transfer, and trailing idle."""
    idle = await _empty_ready(queue_env)
    launch = await queue_env.step(item, ready=True)
    _assert_edge(
        launch,
        occupancy=0,
        ready=True,
        offer=item,
        accepted=True,
        before=None,
        after=item,
    )
    received, = await _drain(queue_env, (item,))
    tail = await _empty_ready(queue_env)
    return idle, launch, received, tail


def _public_trajectory(edges):
    return tuple(
        (
            edge.reset,
            edge.ready,
            edge.occupancy,
            edge.before,
            edge.after,
            edge.transfer,
        )
        for edge in edges
    )



async def _isolation_trace(queue_env, item):
    """Build one reset-released empty history and return its four-edge window."""
    assertion = await queue_env.set_reset(True)
    assert assertion.before_cycle == assertion.after_cycle
    assert (assertion.reset_before, assertion.reset_after) == (False, True)
    assert (assertion.occupancy, assertion.before, assertion.after) == (
        0,
        None,
        None,
    )
    assert assertion.cancelled_uids == ()

    held = await queue_env.step(ready=False)
    _assert_edge(held, occupancy=0, ready=False, reset=True)
    assert held.epoch == assertion.epoch + 1

    release = await queue_env.set_reset(False)
    assert release.before_cycle == release.after_cycle == held.cycle
    assert release.epoch == held.epoch
    assert (release.reset_before, release.reset_after) == (True, False)
    assert (release.occupancy, release.before, release.after) == (0, None, None)
    assert release.cancelled_uids == ()

    launch = await queue_env.step(item, ready=False)
    _assert_edge(
        launch,
        occupancy=0,
        ready=False,
        offer=item,
        accepted=True,
        before=None,
        after=item,
    )
    wait = await queue_env.step(ready=False)
    _assert_edge(
        wait,
        occupancy=1,
        ready=False,
        before=item,
        after=item,
    )
    received, = await _drain(queue_env, (item,))
    tail = await _empty_ready(queue_env)
    return launch, wait, received, tail


async def _reset_trial(queue_env, old, new, *, held_offer=None):
    """Build an occupied history, cancel it asynchronously, and recover."""
    await _fill(queue_env, old)
    assertion = await queue_env.set_reset(True)
    assert assertion.before_cycle == assertion.after_cycle
    assert (assertion.reset_before, assertion.reset_after) == (False, True)
    assert assertion.occupancy == len(old)
    assert assertion.before == old[0].payload
    assert assertion.after is None
    assert assertion.cancelled_uids == tuple(item.uid for item in old)

    held = await queue_env.step(held_offer, ready=False)
    _assert_edge(
        held,
        occupancy=0,
        ready=False,
        offer=held_offer,
        accepted=False if held_offer is not None else None,
        reset=True,
    )
    assert held.epoch == assertion.epoch + 1

    release = await queue_env.set_reset(False)
    assert release.before_cycle == release.after_cycle == held.cycle
    assert release.epoch == held.epoch
    assert (release.reset_before, release.reset_after) == (True, False)
    assert (release.occupancy, release.before, release.after) == (0, None, None)
    assert release.cancelled_uids == ()

    recovery = await _ready_recovery(queue_env, new)
    return ResetTrial(
        assertion=assertion,
        held=held,
        release=release,
        recovery=recovery,
    )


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
        pytest.param(
            (0xA5C35A81, 0x2D3, 1, 0x96, 0xA123456789B),
            id="mixed",
        ),
    ],
)
async def test_fields_bit_patterns_roundtrip_all_95_bits(queue_env, payload):
    """Preserve synthetic 95-bit payloads through offer, wait, and transfer."""
    item = Offer(10, payload, ZERO_EXTRAS)
    async with queue_env:
        await _fill(queue_env, (item,))
        wait = await queue_env.step(ready=False)
        _assert_edge(
            wait,
            occupancy=1,
            ready=False,
            before=item,
            after=item,
        )
        await _drain(queue_env, (item,))
        await _empty_ready(queue_env)
        queue_env.finish()
        assert queue_env.checker.completed == (item.uid,)
        assert queue_env.checker.rejected == set()
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == 1


@pytest.mark.scenario("S-Q-FIELDS")
async def test_fields_high_then_zero_roundtrip_toggles_each_selected_bit(queue_env):
    """Drive a fixed high pattern followed by zero in one DUT lifetime."""
    high = Offer(
        40,
        (
            1 << 15,
            1 << 8,
            0,
            0,
            (1 << 21) | (1 << 25) | (1 << 38) | (1 << 39),
        ),
        ZERO_EXTRAS,
    )
    clear = Offer(41, (0, 0, 0, 0, 0), ZERO_EXTRAS)

    async with queue_env:
        await _fill(queue_env, (high, clear))
        await _drain(queue_env, (high, clear))
        await _empty_ready(queue_env)
        queue_env.finish()
        assert queue_env.checker.completed == (high.uid, clear.uid)
        assert queue_env.checker.rejected == set()
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == 2


@pytest.mark.scenario("S-Q-ISOLATION")
@pytest.mark.parametrize(
    "field,value",
    [
        pytest.param("hit", 1, id="hit"),
        pytest.param("prefetched", 1, id="prefetched"),
        pytest.param("pfsource", 0xF, id="pfsource"),
        pytest.param("reqsource", 0x1F, id="reqsource"),
        pytest.param("evict_tag", 0xFFFFFFFF, id="evict_tag"),
        pytest.param("evict_set", 0x3FF, id="evict_set"),
        pytest.param(
            "cdp_vpn_train_valid", 1, id="cdp_vpn_train_valid"
        ),
        pytest.param(
            "cdp_filter_train_hit", 1, id="cdp_filter_train_hit"
        ),
        pytest.param(
            "cdp_filter_train_evict", 1, id="cdp_filter_train_evict"
        ),
        pytest.param("is_cdp_train", 1, id="is_cdp_train"),
        pytest.param("is_other_train", 1, id="is_other_train"),
    ],
)
async def test_extra_input_fields_do_not_change_leaf_trajectory(queue_env, field, value):
    """Change one extra field at a time and compare aligned leaf observations."""
    control = Offer(20, A.payload, ZERO_EXTRAS)
    variant = Offer(
        21,
        A.payload,
        tuple(value if name == field else 0 for name in EXTRA_FIELDS),
    )
    async with queue_env:
        baseline = await _isolation_trace(queue_env, control)
        perturbed = await _isolation_trace(queue_env, variant)

        assert baseline[0].enq == perturbed[0].enq == control.payload
        assert baseline[0].extras == ZERO_EXTRAS
        actual_changes = [
            (name, before, after)
            for name, before, after in zip(
                EXTRA_FIELDS,
                baseline[0].extras,
                perturbed[0].extras,
                strict=True,
            )
            if before != after
        ]
        assert actual_changes == [(field, 0, value)]
        assert _public_trajectory(baseline) == _public_trajectory(perturbed)
        assert queue_env.coverage.sample_isolation(baseline, perturbed) == field

        queue_env.finish()
        assert queue_env.checker.completed == (control.uid, variant.uid)
        assert queue_env.checker.rejected == set()
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == 2


@pytest.mark.scenario("S-Q-MIDDLE")
async def test_middle_occupancy_two_exchange_preserves_old_head(queue_env):
    """Exchange at occupancy two: deliver A, retain B, and append C."""
    async with queue_env:
        await _fill(queue_env, (A, B))
        exchange = await queue_env.step(C, ready=True)
        _assert_edge(
            exchange,
            occupancy=2,
            ready=True,
            offer=C,
            accepted=True,
            before=A,
            after=B,
            transferred=A,
        )
        await _drain(queue_env, (B, C))
        await _empty_ready(queue_env)
        queue_env.finish()
        assert queue_env.checker.completed == (A.uid, B.uid, C.uid)
        assert queue_env.checker.rejected == set()
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == 3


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
async def test_bounded_ready_low_stalls_preserve_head_and_ordering(
    queue_env, wait_edges, append
):
    """Hold ready low for one or two edges with and without appending to full."""
    initial_count = len(FIRST_ROUND) - wait_edges if append else 1
    items = FIRST_ROUND if append else (A,)
    additions = (
        items[initial_count:]
        if append
        else (None,) * wait_edges
    )
    async with queue_env:
        await _fill(queue_env, items[:initial_count])
        waits = []
        occupancy = initial_count
        for offer in additions:
            edge = await queue_env.step(offer, ready=False)
            _assert_edge(
                edge,
                occupancy=occupancy,
                ready=False,
                offer=offer,
                accepted=True if offer is not None else None,
                before=A,
                after=A,
            )
            waits.append(edge)
            if offer is not None:
                occupancy += 1

        received = await _drain(queue_env, items)
        duration = "one" if wait_edges == 1 else "many"
        suffix = "to_full" if append else "no_append"
        assert (
            queue_env.coverage.sample_stall((*waits, received[0]))
            == f"{duration}_{suffix}"
        )
        await _empty_ready(queue_env)
        queue_env.finish()
        assert queue_env.checker.completed == tuple(item.uid for item in items)
        assert queue_env.checker.rejected == set()
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == len(items)


@pytest.mark.scenario("S-Q-FIFO")
async def test_single_epoch_two_wraps_deliver_eight_unique_items_in_order(queue_env):
    """Fill and drain two four-item rounds in one epoch without a reset."""
    async with queue_env:
        first_fill = await _fill(queue_env, FIRST_ROUND)
        first_receive = await _drain(queue_env, FIRST_ROUND)
        gap = await _empty_ready(queue_env)
        second_fill = await _fill(queue_env, SECOND_ROUND)
        second_receive = await _drain(queue_env, SECOND_ROUND)
        tail = await _empty_ready(queue_env)

        trace = (
            *first_fill,
            *first_receive,
            gap,
            *second_fill,
            *second_receive,
            tail,
        )
        assert queue_env.coverage.sample_fifo(trace) == (
            "first_round",
            "wrap_boundary",
            "second_round",
        )
        queue_env.finish()
        expected_uids = tuple(
            item.uid for item in (*FIRST_ROUND, *SECOND_ROUND)
        )
        assert queue_env.checker.completed == expected_uids
        assert queue_env.checker.rejected == set()
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == 8


@pytest.mark.scenario("S-Q-RESET")
async def test_async_reset_from_full_cancels_items_and_recovers(queue_env):
    """Assert reset from occupancy four, then release and deliver only N."""
    old = FIRST_ROUND
    async with queue_env:
        await _fill(queue_env, old)
        assertion = await queue_env.set_reset(True)
        assert assertion.before_cycle == assertion.after_cycle
        assert (assertion.reset_before, assertion.reset_after) == (False, True)
        assert (assertion.occupancy, assertion.before, assertion.after) == (
            4,
            A.payload,
            None,
        )
        assert assertion.cancelled_uids == tuple(item.uid for item in old)

        held = await queue_env.step(ready=False)
        _assert_edge(held, occupancy=0, ready=False, reset=True)
        assert held.epoch == assertion.epoch + 1

        release = await queue_env.set_reset(False)
        assert release.before_cycle == release.after_cycle == held.cycle
        assert release.epoch == held.epoch
        assert (release.reset_before, release.reset_after) == (True, False)
        assert (release.occupancy, release.before, release.after) == (
            0,
            None,
            None,
        )
        assert release.cancelled_uids == ()

        await _ready_recovery(queue_env, N)
        queue_env.finish()
        assert queue_env.checker.cancelled == {item.uid for item in old}
        assert queue_env.checker.rejected == set()
        assert queue_env.checker.completed == (N.uid,)
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == 1


@pytest.mark.scenario("S-Q-RESET-HELD")
async def test_reset_held_silent_and_proposed_pairs_recover_identically(queue_env):
    """Pair quiet and proposed reset holds, then settle independent new items."""
    pressure_old = (
        Offer(30, A.payload, ZERO_EXTRAS),
        Offer(31, B.payload, ZERO_EXTRAS),
    )
    pressure_new = Offer(39, N.payload, ZERO_EXTRAS)
    assert len({A.payload, B.payload, P.payload, N.payload}) == 4

    async with queue_env:
        quiet = await _reset_trial(queue_env, (A, B), N)
        pressure = await _reset_trial(
            queue_env,
            pressure_old,
            pressure_new,
            held_offer=P,
        )

        assert quiet.held.enq is None
        assert (
            pressure.held.enq,
            pressure.held.extras,
            pressure.held.offered_uid,
        ) == (P.payload, P.extras, P.uid)
        assert quiet.assertion.occupancy == pressure.assertion.occupancy == 2
        assert quiet.assertion.before == pressure.assertion.before == A.payload
        assert pressure.held.enq != pressure.assertion.before
        assert quiet.recovery[1].enq == N.payload
        assert pressure.recovery[1].enq == pressure_new.payload == N.payload
        assert quiet.recovery[1].enq == pressure.recovery[1].enq
        for trial in (quiet, pressure):
            assert trial.held.cycle == trial.assertion.after_cycle + 1
            assert trial.release.before_cycle == trial.release.after_cycle
            assert trial.release.before_cycle == trial.held.cycle
            assert trial.recovery[0].cycle == trial.release.after_cycle + 1
            assert trial.recovery[0].epoch == trial.held.epoch
            assert trial.recovery[1].enq != trial.assertion.before
            assert trial.recovery[1].enq != trial.held.enq
        assert _public_trajectory(
            (quiet.held, *quiet.recovery)
        ) == _public_trajectory(
            (pressure.held, *pressure.recovery)
        )
        assert (
            queue_env.coverage.sample_reset_recovery(quiet)
            == "new_epoch_transfer"
        )
        assert queue_env.coverage.sample_held_offers(quiet, pressure) == (
            "quiet",
            "proposal",
        )

        queue_env.finish()
        assert queue_env.checker.cancelled == {
            A.uid,
            B.uid,
            pressure_old[0].uid,
            pressure_old[1].uid,
        }
        assert queue_env.checker.rejected == {P.uid}
        assert queue_env.checker.completed == (N.uid, pressure_new.uid)
        assert queue_env.checker.outstanding == frozenset()
        assert queue_env.checker.actual_transfers == 2
