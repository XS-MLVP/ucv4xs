"""Local TXDAT ingress, selection, and hold histories.

Use the registered ``txdat_env`` fixture and the single driver/monitor. Start each
history with an explicit reset. Unless stated otherwise use zero pipe status,
known-width local offers (all ten retained fields explicit), unique UIDs, and
asymmetric half-block sentinels. See docs/spec/verification/txdat.md (O-*):
``inferred`` below means a local RTL2Spec-derived rule. Expected values come
from the planned ingress, the reference accept/service history and fixed
mapping tables, never from actual DAT, DUT IDs or internal queue state.
Normal drain means at most 3*U service edges then two quiet service edges.
"""

import pytest

from suites.cache.l2.testbenches.txdat.transactions import invalid_payload
from suites.cache.l2.testbenches.txdat.tests.txdat_vectors import (beat, check_comb, check_edge, drain_checked, enqueue,
                           match_subset, release_full, serve_first, vector, wait_full)


@pytest.mark.scenario("SC-TXDAT-INGRESS")
async def test_ingress_invalid_then_atomic_accept(txdat_env):
    """CK-INGRESS; O-FIFO/O-FMT (P-INGRESS/LOAD/BEAT/HEADER/DATA, inferred).

    From empty, present two different known task+64 B snapshots with valid=0,
    then two consecutive valid offers with the same txnID but different tgtID,
    dbID and half-block markers, always ready=1. Invalid nonzero payload needs
    a checked no-offer drive-plan path in the single driver; idle defaults
    alone do not exercise it (no valid Offer or out-of-band pin writes).
    Compare actual N-/N+ ingress, ready/valid, hints and every valid DAT field.
    The invalid pair has no A/F or ledger identity. The valid pair each A once;
    first A has F=0 and presents low at N+, second A coincides with first low
    F. This contrast rejects phantom acceptance and same-txnID/half mixups.
    Require 2 A, 4 compared F in UID order and the bounded drain/quiet tail.
    """
    async with txdat_env:
        await txdat_env.reset()
        for index in (2, 3):
            payload = invalid_payload(vector(index).block, tgtID=0x600+index, dbID=index,
                                      chiOpcode=7, corrupt=index % 2)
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
        await drain_checked(txdat_env, (first, second))


@pytest.mark.scenario("SC-TXDAT-SOURCE-ACCEPT")
async def test_source_full_wait_first_accept(txdat_env):
    """CK-SOURCE; stable source is a harness premise, timing/data use
    O-FIFO/O-FMT (P-INGRESS/LOAD/BEAT/HEADER/DATA, inferred).

    Accept T0..T16 with ready=0 (low held, Q=16); present T17 unchanged for
    two blocked edges, then hold it through continuous service. Check all
    98 actual task fields and 64 B at each N- through acceptance. Full waiting
    has no A. T0 low/high F occur on the first two service edges; after high F
    at H, H+1 still has A/F=0/0 and only presents T1 low at N+ with ready=1.
    H+2 must accept T17 once while consuming T1 low; T17 completes last.
    Compare all valid DAT; distinguish premature acceptance from late ready.
    The paired reset withdrawal lives under SOURCE-CANCEL. Separately use
    facility controls for changed payload and dropped valid on the first
    offending edge; neither is a legal DUT negative. Require 18 A, 36 F,
    acceptance by the fourth service edge, then bounded drain/quiet tail.
    """
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, 16)
        candidate = vector(17)
        waits = await wait_full(txdat_env, items[0], candidate)
        service = await release_full(txdat_env, items, candidate, waits)
        assert [e.a for e in (*waits, *service)] == [False]*5 + [True]
        assert all(e.before.ingress == waits[0].before.ingress == candidate.ingress
                   for e in (*waits, *service))
        terminals = await drain_checked(txdat_env, (*items, candidate), pending=17)
        assert terminals[-1] == txdat_env.transaction(candidate.uid).terminal


@pytest.mark.scenario("SC-TXDAT-CAP-BUSY-EMPTY")
async def test_busy_slot_stores_at_q0(txdat_env):
    """CK-CAPACITY; O-FIFO/O-FMT (P-INGRESS/LOAD/BEAT/HEADER/DATA, inferred).

    Accept T0 from empty with ready=0. While T0 low is held and Q=0, send T1
    with contrasting header and both halves, still ready=0. Compare N-/N+
    ready/valid, A/F=1/0 and full T0 low unchanged; history implies Q goes
    0->1 and no load. Unlike the empty-slot LOAD-DIRECT case, the accepted
    T1 must not present at once. On release consume T0 low/high then check
    the no-A/no-F load edge presenting T1 low at N+ and both T1 F. All four
    F must compare in five service edges, then two quiet edges and no debt.
    """
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, 1)
        _, high = await serve_first(txdat_env, items[0])
        gap = await txdat_env.cycle(ready=True)
        check_edge(gap, (False, False), after=beat(items[1]), hints=(0, 0))
        assert txdat_env.transaction(items[1].uid).first_presentation is gap.after
        await drain_checked(txdat_env, items, pending=1)
        assert txdat_env.transaction(items[1].uid).deliveries[-1] is txdat_env.evidence.edges[-3].before
        assert txdat_env.evidence.edges[-3].tick == high.tick + 6


@pytest.mark.scenario("SC-TXDAT-CAP-REPLACE")
@pytest.mark.parametrize("q", [1, 15], ids=["q1", "q15"])
async def test_nonfull_load_replaces_with_new_tail(txdat_env, q):
    """CK-CAPACITY; O-FIFO/O-FMT (P-INGRESS/LOAD/BEAT/HEADER/DATA, inferred).

    Hold T0 low and accept q waiting items, then consume T0's two beats.
    On the next load edge H+1 send a distinguishable new tail with ready=1.
    For both q values the actual N- has ready=1/valid=0 and A/F=1/0;
    N+ has ready=1 and the old head's full low beat. Reference L and A
    balance Q. Contrast CAP-FULL, where the same edge cannot accept, and
    compare distinct old/new DAT to reject a new-tail bypass. Check old
    items then new tail in order, two F each, bounded drain and quiet tail.
    """
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, q)
        _, high = await serve_first(txdat_env, items[0])
        tail = vector(q + 1)
        gap = await txdat_env.cycle(tail, ready=True)
        hint = 2 if q == 15 else 0
        check_edge(gap, (True, False), after=beat(items[1]), offer=tail, hints=(hint, hint))
        assert gap.tick == high.tick + 2
        assert txdat_env.transaction(items[1].uid).first_presentation is gap.after
        assert txdat_env.transaction(tail.uid).accepted is gap.before
        assert txdat_env.transaction(tail.uid).first_presentation is None
        await drain_checked(txdat_env, (*items, tail), pending=q + 1)


@pytest.mark.scenario("SC-TXDAT-CAP-FULL")
async def test_full_load_does_not_borrow_ready(txdat_env):
    """CK-CAPACITY/WAIT-COVER; O-FIFO/O-FMT (P-INGRESS/LOAD/BEAT/HEADER/DATA,
    inferred), MF-FULL's full edge contrasted with its nonfull control.

    Accept 17 UIDs with ready=0 and hold the 18th bit-for-bit unchanged for
    at least two blocked edges and on release up to its first A. Measure
    ready=0/A=0 while busy at Q=16 (including T0 low/high F). At H+1 after
    T0 high F, N- still has ready=0, valid=0 and A/F=0/0. At N+ require
    ready=1 and the full T1 low beat (Q=15 by history). H+2 has A/F=1/1 and
    replenishes Q=16. Unlike CAP-REPLACE do not borrow ready on L. Check 18 A
    (last by release edge 4), 36 compared F in order, then the quiet tail
    within the common drain bound. No internal occupancy is read.
    """
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, 16)
        tail = vector(17)
        waits = await wait_full(txdat_env, items[0], tail)
        await release_full(txdat_env, items, tail, waits)
        await drain_checked(txdat_env, (*items, tail), pending=17)


@pytest.mark.scenario("SC-TXDAT-CAP-WRAP")
async def test_storage_reuse_preserves_order_and_halves(txdat_env):
    """CK-CAPACITY; O-FIFO/O-FMT (P-INGRESS/LOAD/BEAT/HEADER/DATA, inferred).

    In a single epoch, hold one direct item in the slot and accept 15 stored
    items with ready=0; drain. Repeat with a fresh direct item and 16 stored
    items, with every UID/header/half marker distinct across both rounds.
    Contrast N+ ready=1 at Q=15 and ready=0 at Q=16; observe controls and
    compare N-/N+ DAT at each load/service. The 31 stores/31 loads inferred
    from accepted/served history cross a logical wrap. Compare neighboring
    items and both halves against input sentinels, not physical pointers or
    RAM contents, to detect stale slots or misaligned task/data arrays.
    Require 33 A, 66 compared F and independent 3*16/3*17 drain bounds and
    quiet tails, with no intervening reset.
    """
    async with txdat_env:
        await txdat_env.reset()
        totals = ()
        for q, seq in ((15, 1), (16, 17)):
            start = len(txdat_env.evidence.edges)
            items = await enqueue(txdat_env, q, start=seq - 1)
            assert txdat_env.evidence.edges[-1].after.in_ready is (q == 15)
            terminals = await drain_checked(txdat_env, items, start=start, seq_start=seq)
            assert terminals[:len(totals)] == totals
            totals = terminals
        assert len(totals) == 33


@pytest.mark.scenario("SC-TXDAT-LOAD-IDLE")
async def test_no_candidate_in_empty_slot(txdat_env):
    """CK-LOAD/WAIT-COVER; O-FIFO/O-HINT (P-LOAD/PRESSURE, inferred).

    Keep valid=0 at Q=0 with no current UID. Give two ready=1 edges and two
    ready=0 edges, with changing known invalid task/data through a checked
    no-offer drive plan (see INGRESS; no raw side driver). Compare controls
    at N- and N+: input ready=1, output valid=0 and hints=(0,0). Changing
    payload/ready without valid cannot create the presentation seen in
    LOAD-DIRECT. No comparison on invalid DAT and no A/F or new debt in any
    of the four edges. Give two more quiet service edges; cancelling an
    accepted item in this history is NA, not a second active result.
    """
    async with txdat_env:
        await txdat_env.reset()
        for index, ready in enumerate((True, True, False, False), start=1):
            payload = invalid_payload(vector(index).block, tgtID=index, chiOpcode=index+3)
            edge = await txdat_env.cycle(ready=ready, inactive=payload)
            check_edge(edge, (False, False), out_ready=ready, hints=(0, 0))
            assert edge.before.ingress == edge.after.ingress == payload
        assert await drain_checked(txdat_env, (), pending=0) == ()


@pytest.mark.scenario("SC-TXDAT-LOAD-QUEUED")
@pytest.mark.parametrize("q", [1, 15], ids=["q1", "q15"])
@pytest.mark.parametrize("ready_at_load", [False, True], ids=["r0", "r1"])
@pytest.mark.parametrize("with_offer", [False, True], ids=["no-offer", "offer"])
async def test_queued_load_old_head_on_gap(txdat_env, q, ready_at_load, with_offer):
    """CK-LOAD/WAIT-COVER; O-FIFO/O-FMT/O-HINT (P-LOAD/BEAT/HEADER/DATA/
    PRESSURE, inferred). Compare all 8 Q x ready x candidate cells.

    Hold T0 while accepting q distinguishable waiting items; use zero status
    (Q=1 hints clear, Q=15 MSHR high). Consume T0's two beats. At H+1 after
    high F, take the selected ready and optionally offer a distinct new
    tail. Compare H N+ and H+1 N- invalid, H+1 N- ready=1 and F=0, A iff
    offered, and H+1 N+ full low DAT of the *old* head. Read both hints and
    compare against history; ready or a high hint cannot gate loading, and a
    new tail cannot win selection. From H+2 service in order, two F per UID,
    within 3*U and then two quiet service edges.
    """
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, q)
        _, high = await serve_first(txdat_env, items[0])
        tail = vector(q + 1) if with_offer else None
        gap = await txdat_env.cycle(tail, ready=ready_at_load)
        hint = 2 if q == 15 else 0
        assert gap.tick == high.tick + 2 and not high.after.out_valid
        check_edge(gap, (with_offer, False), after=beat(items[1]), out_ready=ready_at_load,
                   offer=tail, hints=(hint, hint))
        assert txdat_env.transaction(items[1].uid).first_presentation is gap.after
        if tail is not None:
            trace = txdat_env.transaction(tail.uid)
            assert trace.accepted is gap.before and trace.first_presentation is None
            items = (*items, tail)
        await drain_checked(txdat_env, items, pending=len(items)-1)


@pytest.mark.scenario("SC-TXDAT-STALL")
@pytest.mark.parametrize("position", [0, 2], ids=["low", "high"])
@pytest.mark.parametrize("pause", ["continuous", "one", "two-with-accept", "two-with-status-change"])
async def test_pause_position_and_activity(txdat_env, position, pause):
    """CK-STALL/BEATS; O-FIFO/O-FMT/O-HINT (P-BEAT/HEADER/DATA/PRESSURE,
    inferred). Exercise all 8 position x pause/activity cells.

    Load a split-marked UID from empty. At high start just after actual low
    F; at low start just after load. Compare the same UID's continuous
    service, one silent hold, two holds with a distinct accepted successor,
    and two holds with different status on hold edge 2 vs 1 (no successor
    in that leg). Keep ready low on holds. Capture each hold N-/N+, status
    stable point if changed, and first release N-. Check valid=1, F=0 and
    all 15 fields held independently
    of change; distinguish wrong position, phase advance and stale/changed
    DAT with the same dataID. First allowed edge must F on that held UID and
    position; account for both its beats and the successor, if any, in the
    bounded drain and quiet tail.
    """
    async with txdat_env:
        await txdat_env.reset()
        first = vector(0)
        load = await txdat_env.cycle(first, ready=True)
        check_edge(load, (True, False), after=beat(first), offer=first, hints=(0, 0))
        prev = load
        if position == 2:
            prev = await txdat_env.cycle(ready=True)
            check_edge(prev, (False, True), before=beat(first), after=beat(first, 2), hints=(0, 0))
            assert prev.previous_uid == first.uid
        held = beat(first, position)
        items = (first,)
        if pause != 'continuous':
            edge = await txdat_env.cycle()
            check_edge(edge, (False, False), before=held, after=held, out_ready=False, hints=(0, 0))
            assert edge.tick == prev.tick + 2
            prev = edge
        if pause.startswith('two-'):
            successor = vector(1) if pause == 'two-with-accept' else None
            status = match_subset(1) if successor is None else None
            if status is not None:
                assert prev.after.status != status
                await check_comb(txdat_env, status, 0, dat=held, label=(position, pause))
            edge = await txdat_env.cycle(successor, status=status)
            check_edge(edge, (successor is not None, False), before=held, after=held,
                       out_ready=False, offer=successor, hints=(0, 0))
            assert edge.tick == prev.tick + 2
            if successor is not None:
                trace = txdat_env.transaction(successor.uid)
                assert trace.accepted is edge.before and trace.first_presentation is None
                items += (successor,)
            else:
                assert edge.before.status == edge.after.status == status
            prev = edge
        release = await txdat_env.cycle(ready=True)
        check_edge(release, (False, True), before=held,
                   after=beat(first, 2) if position == 0 else None, hints=(0, 0))
        assert release.tick == prev.tick + 2 and release.previous_uid == first.uid
        await drain_checked(txdat_env, items, pending=len(items) - (position == 2))


@pytest.mark.scenario("SC-TXDAT-STALL")
async def test_high_hold_survives_q13_mshr_hint_toggle(txdat_env):
    """CK-STALL/HINTS; O-FIFO/O-FMT/O-HINT (P-BEAT/HEADER/DATA/PRESSURE, inferred).

    With T0 held low, accept 13 pending UIDs with zero status. Consume only
    T0 low, then pause its high. With ready=0/no offer, toggle one matching
    lane's valid at fixed Q=13. At stable inter-edge samples compare hints
    (0,0)->(1,0)->(0,0), ready=1 and unchanged full T0 high DAT. Cross-check
    N-/N+ of the hold, then first F on release is T0 high. This contrasts an
    actual hint transition with unchanged DAT/phase and rules out gated or
    partially corrupted high beat. Drain all 14 accepted UIDs in order,
    retaining the initial low F in the ledger, plus the two quiet edges.
    """
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, 13)
        first = items[0]
        held = beat(first, 2)
        low = await txdat_env.cycle(ready=True)
        check_edge(low, (False, True), before=beat(first), after=held, hints=(0, 0))
        hold = await txdat_env.cycle()
        check_edge(hold, (False, False), before=held, after=held, out_ready=False, hints=(0, 0))
        for mask, hint in ((0, 0), (1, 2), (0, 0)):
            await check_comb(txdat_env, match_subset(mask), hint, dat=held, label=('high Q13', mask))
        release = await txdat_env.cycle(ready=True)
        check_edge(release, (False, True), before=held, hints=(0, 0))
        assert (hold.tick, release.tick) == (low.tick + 2, low.tick + 4)
        assert release.previous_uid == first.uid
        await drain_checked(txdat_env, items, pending=13)
