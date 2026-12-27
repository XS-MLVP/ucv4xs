"""Native TXDAT ingress, selection, capacity, and hold scenarios.

Every history starts from reset, drives legal public pins through one
transaction API, and compares actual DAT/control observations against the
immutable accepted-input oracle and per-UID completion ledger.
"""

import pytest

from suites.cache.l2.testbenches.txdat.env.transactions import invalid_payload
from .txdat_vectors import (
    beat,
    check_comb,
    check_edge,
    drain_checked,
    enqueue,
    match_subset,
    release_full,
    serve_first,
    vector,
    wait_full,
)


@pytest.mark.scenario("SC-TXDAT-INGRESS")
async def test_ingress_invalid_then_atomic_accept(txdat_env):
    """Invalid snapshots create no identity; two A events own four ordered F."""
    async with txdat_env:
        await txdat_env.reset()
        for index in (2, 3):
            payload = invalid_payload(vector(index).block, tgtID=0x600 + index,
                                      dbID=index, chiOpcode=7, corrupt=index % 2)
            edge = await txdat_env.cycle(ready=True, inactive=payload)
            check_edge(edge, (False, False), hints=(0, 0))
            assert edge.before.ingress == edge.after.ingress == payload
        assert txdat_env.finish(min_accepted=0) == ()
        first, second = vector(0), vector(1)
        load = await txdat_env.cycle(first, ready=True)
        check_edge(load, (True, False), after=beat(first), offer=first, hints=(0, 0))
        accept = await txdat_env.cycle(second, ready=True)
        check_edge(accept, (True, True), before=beat(first), after=beat(first, 2),
                   offer=second, hints=(0, 0))
        assert txdat_env.transaction(second.uid).first_presentation is None
        terminals = await drain_checked(txdat_env, (first, second))
        assert [len(txdat_env.transaction(item.uid).deliveries) for item in (first, second)] == [2, 2]
        assert len(terminals) == 2


@pytest.mark.scenario("SC-TXDAT-SOURCE-ACCEPT")
async def test_source_full_wait_first_accept(txdat_env):
    """A stable eighteenth offer is accepted only after the load-only edge."""
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, 16)
        candidate = vector(17)
        waits = await wait_full(txdat_env, items[0], candidate)
        service = await release_full(txdat_env, items, candidate, waits)
        assert [edge.a for edge in (*waits, *service)] == [False] * 5 + [True]
        assert all(edge.before.ingress == waits[0].before.ingress == candidate.ingress
                   for edge in (*waits, *service))
        terminals = await drain_checked(txdat_env, (*items, candidate), pending=17)
        assert terminals[-1] == txdat_env.transaction(candidate.uid).terminal


@pytest.mark.scenario("SC-TXDAT-CAP-BUSY-EMPTY")
async def test_busy_slot_stores_at_q0(txdat_env):
    """A successor accepted while the slot is busy enters Q instead of bypassing."""
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, 1)
        _, high = await serve_first(txdat_env, items[0])
        gap = await txdat_env.cycle(ready=True)
        check_edge(gap, (False, False), after=beat(items[1]), hints=(0, 0))
        assert txdat_env.transaction(items[1].uid).first_presentation is gap.after
        await drain_checked(txdat_env, items, pending=1)
        assert txdat_env.transaction(items[1].uid).deliveries[-1] is txdat_env.checker.edges[-3].before
        assert txdat_env.checker.edges[-3].tick == high.tick + 6


@pytest.mark.scenario("SC-TXDAT-CAP-REPLACE")
@pytest.mark.parametrize("q", [1, 15], ids=["q1", "q15"])
async def test_nonfull_load_replaces_with_new_tail(txdat_env, q):
    """At Q=1/15, A and L coincide and the old head wins over the new tail."""
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, q)
        _, high = await serve_first(txdat_env, items[0])
        tail = vector(q + 1)
        gap = await txdat_env.cycle(tail, ready=True)
        hint = 2 if q == 15 else 0
        check_edge(gap, (True, False), after=beat(items[1]), offer=tail,
                   hints=(hint, hint))
        assert gap.tick == high.tick + 2
        assert txdat_env.transaction(items[1].uid).first_presentation is gap.after
        assert txdat_env.transaction(tail.uid).accepted is gap.before
        assert txdat_env.transaction(tail.uid).first_presentation is None
        await drain_checked(txdat_env, (*items, tail), pending=q + 1)


@pytest.mark.scenario("SC-TXDAT-CAP-FULL")
async def test_full_load_does_not_borrow_ready(txdat_env):
    """Q=16 cannot combine acceptance with the high-beat release/load edge."""
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, 16)
        tail = vector(17)
        waits = await wait_full(txdat_env, items[0], tail)
        await release_full(txdat_env, items, tail, waits)
        await drain_checked(txdat_env, (*items, tail), pending=17)


@pytest.mark.scenario("SC-TXDAT-CAP-WRAP")
async def test_storage_reuse_preserves_order_and_halves(txdat_env):
    """Two drained rounds cross the 16-entry logical storage boundary."""
    async with txdat_env:
        await txdat_env.reset()
        totals = ()
        for q, seq in ((15, 1), (16, 17)):
            start = len(txdat_env.checker.edges)
            items = await enqueue(txdat_env, q, start=seq - 1)
            assert txdat_env.checker.edges[-1].after.in_ready is (q == 15)
            terminals = await drain_checked(txdat_env, items, start=start, seq_start=seq)
            assert terminals[:len(totals)] == totals
            totals = terminals
        assert len(totals) == 33


@pytest.mark.scenario("SC-TXDAT-LOAD-IDLE")
async def test_no_candidate_in_empty_slot(txdat_env):
    """Changing invalid payload and ready levels never create a beat."""
    async with txdat_env:
        await txdat_env.reset()
        for index, ready in enumerate((True, True, False, False), start=1):
            payload = invalid_payload(vector(index).block, tgtID=index,
                                      chiOpcode=index + 3)
            edge = await txdat_env.cycle(ready=ready, inactive=payload)
            check_edge(edge, (False, False), out_ready=ready, hints=(0, 0))
            assert edge.before.ingress == edge.after.ingress == payload
        assert await drain_checked(txdat_env, (), pending=0) == ()


@pytest.mark.scenario("SC-TXDAT-LOAD-QUEUED")
@pytest.mark.parametrize("q", [1, 15], ids=["q1", "q15"])
@pytest.mark.parametrize("ready_at_load", [False, True], ids=["r0", "r1"])
@pytest.mark.parametrize("with_offer", [False, True], ids=["no-offer", "offer"])
async def test_queued_load_old_head_on_gap(txdat_env, q, ready_at_load, with_offer):
    """Every Q x ready x offer cell loads the old head on H+1 with F=0."""
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, q)
        _, high = await serve_first(txdat_env, items[0])
        tail = vector(q + 1) if with_offer else None
        gap = await txdat_env.cycle(tail, ready=ready_at_load)
        hint = 2 if q == 15 else 0
        assert gap.tick == high.tick + 2 and not high.after.out_valid
        check_edge(gap, (with_offer, False), after=beat(items[1]),
                   out_ready=ready_at_load, offer=tail, hints=(hint, hint))
        assert txdat_env.transaction(items[1].uid).first_presentation is gap.after
        if tail is not None:
            trace = txdat_env.transaction(tail.uid)
            assert trace.accepted is gap.before
            assert trace.first_presentation is None
            items = (*items, tail)
        await drain_checked(txdat_env, items, pending=len(items) - 1)


@pytest.mark.scenario("SC-TXDAT-STALL")
@pytest.mark.parametrize("position", [0, 2], ids=["low", "high"])
@pytest.mark.parametrize(
    "pause",
    ["continuous", "one", "two-with-accept", "two-with-status-change"],
)
async def test_pause_position_and_activity(txdat_env, position, pause):
    """Low/high held beats keep all 15 DAT fields across each pause class."""
    async with txdat_env:
        await txdat_env.reset()
        first = vector(0)
        load = await txdat_env.cycle(first, ready=True)
        check_edge(load, (True, False), after=beat(first), offer=first,
                   hints=(0, 0))
        prev = load
        if position == 2:
            prev = await txdat_env.cycle(ready=True)
            check_edge(prev, (False, True), before=beat(first),
                       after=beat(first, 2), hints=(0, 0))
            assert prev.previous_uid == first.uid
        held = beat(first, position)
        items = (first,)
        if pause != 'continuous':
            edge = await txdat_env.cycle()
            check_edge(edge, (False, False), before=held, after=held,
                       out_ready=False, hints=(0, 0))
            assert edge.tick == prev.tick + 2
            prev = edge
        if pause.startswith('two-'):
            successor = vector(1) if pause == 'two-with-accept' else None
            status = match_subset(1) if successor is None else None
            if status is not None:
                assert prev.after.status != status
                await check_comb(txdat_env, status, 0, dat=held,
                                 label=(position, pause))
            edge = await txdat_env.cycle(successor, status=status)
            check_edge(edge, (successor is not None, False), before=held,
                       after=held, out_ready=False, offer=successor,
                       hints=(0, 0))
            assert edge.tick == prev.tick + 2
            if successor is not None:
                trace = txdat_env.transaction(successor.uid)
                assert trace.accepted is edge.before
                assert trace.first_presentation is None
                items += (successor,)
            else:
                assert edge.before.status == edge.after.status == status
            prev = edge
        release = await txdat_env.cycle(ready=True)
        check_edge(release, (False, True), before=held,
                   after=beat(first, 2) if position == 0 else None,
                   hints=(0, 0))
        assert release.tick == prev.tick + 2 and release.previous_uid == first.uid
        await drain_checked(txdat_env, items, pending=len(items) - (position == 2))


@pytest.mark.scenario("SC-TXDAT-STALL")
async def test_high_hold_survives_q13_mshr_hint_toggle(txdat_env):
    """A held high beat is unchanged while a real Q=13 hint transition occurs."""
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, 13)
        first = items[0]
        held = beat(first, 2)
        low = await txdat_env.cycle(ready=True)
        check_edge(low, (False, True), before=beat(first), after=held,
                   hints=(0, 0))
        hold = await txdat_env.cycle()
        check_edge(hold, (False, False), before=held, after=held,
                   out_ready=False, hints=(0, 0))
        for mask, hint in ((0, 0), (1, 2), (0, 0)):
            await check_comb(txdat_env, match_subset(mask), hint, dat=held,
                             label=('high Q13', mask))
        release = await txdat_env.cycle(ready=True)
        check_edge(release, (False, True), before=held, hints=(0, 0))
        assert (hold.tick, release.tick) == (low.tick + 2, low.tick + 4)
        assert release.previous_uid == first.uid
        await drain_checked(txdat_env, items, pending=13)
