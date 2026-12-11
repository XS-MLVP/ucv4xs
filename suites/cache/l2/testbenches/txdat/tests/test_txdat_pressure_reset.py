"""TXDAT combinational pressure and reset histories.

Each history uses the registered ``txdat_env``, explicit baseline reset, known-bit
local offers and acceptance/history-defined Q (waiting only, not the slot).
Plan distinct UIDs and asymmetric header/data markers. Sources are the O-*
tables in docs/spec/verification/txdat.md and the named P-* clauses in the
provided RTL2Spec (local inferred criteria, not confirmed system rules).
Expected is independent of actual DUT responses and internal state.
Use one driver/monitor. For any drain, service for at most 3*U edges and
ensure two final quiet service edges. At stable observations compare
controls, both hints and full valid DAT; invalid payload is not compared.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.txdat.coverage import Status
from suites.cache.l2.testbenches.txdat.transactions import NO_STATUS
from suites.cache.l2.testbenches.txdat.tests.txdat_vectors import (beat, check_comb, check_edge, drain_checked, enqueue,
                           match_subset, release_full, serve_first, vector, wait_full)


@pytest.mark.scenario("SC-TXDAT-CLASSIFY")
@pytest.mark.parametrize("lane", [1, 2, 3, 4], ids=["lane1", "lane2", "lane3", "lane4"])
async def test_status_lane_table_valid_transition_and_unread_bits(txdat_env, lane):
    """CK-CLASSIFY; O-HINT/O-FIFO/O-FMT (P-PRESSURE/BEAT/HEADER/DATA, inferred).

    Hold T0 low with Q=13 from accepted history, ready=0/no current offer.
    In txdat_env.status comb windows exhaust valid=0/1 and all eight (m,c1,t2)
    tuples on the selected lane; all other lanes disabled. Valid=1 sets
    MSHR only for 010/011/101/111 on lanes 1/2, 011/101/111 on lanes 3/4.
    SinkB is always 0. Contrast 010 across groups and 101 vs 001/110.
    Toggle valid both ways holding 101 fixed; independently flip c[2],
    c[0], t[1], t[0] on a matching lane, with no hint change for those bits.
    For every sample read actual status and two hints before the next edge;
    ready=1, no A/F or tick advance, and full T0 low DAT held. This rejects
    ignoring valid, merging lane groups, extra-bit dependencies or flopped
    hints. Drain all 14 accepted UIDs under the bound, then quiet tail.
    """
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, 13)
        low = beat(items[0])
        matching = (2, 3, 5, 7) if lane <= 2 else (3, 5, 7)
        checker = txdat_env.evidence
        history = checker.history
        identity = (checker.epoch, items[0].uid)
        assert (history.q, history.slot.identity, history.slot.position) == (13, identity, 0)
        tick, edges = txdat_env.half_tick, len(checker.edges)
        debts = tuple(txdat_env.transaction(item.uid) for item in items)

        async def probe(status, hint, label):
            lanes = list(NO_STATUS)
            lanes[lane - 1] = status
            return await check_comb(txdat_env, tuple(lanes), hint, dat=low, label=(lane, label))

        for valid in (0, 1):
            for code in range(8):
                inp = Status(valid, code >> 2, code & 2, (code & 1) << 2)
                await probe(inp, 2 if valid and code in matching else 0, (valid, code))
        hit = Status(1, 1, 0, 4)
        for valid in (0, 1, 0, 1):
            baseline = await probe(replace(hit, valid=valid), 2 * valid, ('valid transition', valid))

        expected_links, evidence = [], []
        for field, bit, suffix in (('channel', 2, 4), ('channel', 0, 3),
                                   ('tx_channel', 1, 2), ('tx_channel', 0, 0)):
            toggle = {field: getattr(hit, field) ^ (1 << bit)}
            changed = await probe(replace(hit, **toggle), 2, (field, bit))
            restored = await probe(hit, 2, 'baseline restored')
            assert restored.status == baseline.status
            for left, right in ((baseline, changed), (changed, restored)):
                expected_status = list(left.status)
                active = expected_status[lane - 1]
                expected_status[lane - 1] = replace(active, **{field: getattr(active, field) ^ (1 << bit)})
                assert right.status == tuple(expected_status)
                assert (left.ingress, left.in_ready, left.hints, left.dat) == (
                    right.ingress, right.in_ready, right.hints, right.dat)
                # Stable bin value packs lane index, suffix and hint as bytes.
                value = ((lane - 1) << 16) | (suffix << 8) | 2
                expected_links.append((value, (left.key, right.key), (identity,)))
            evidence.append((f'bit{suffix}', field, bit, baseline.key, changed.key, restored.key))
            baseline = restored

        links = [link for link in checker.links if link.point == 'lane_unread_bit']
        assert all(link.group == 'G-TXDAT-PRESSURE' for link in links)
        assert [(link.value, link.observations, link.obligations) for link in links] == expected_links
        passed_comparisons = {(key, check, uid) for key, check, uid, passed in checker.comparisons if passed}
        for _, keys, _ in expected_links:
            for key in keys:
                assert {(key, 'CK-SOURCE drive', None), (key, 'O-HINT hints', None),
                        (key, 'O-FIFO ready/valid', identity), (key, 'O-FMT DAT', (*identity, 0)),
                        (key, 'O-FMT odd parity', (*identity, 0))} <= passed_comparisons
        assert (txdat_env.half_tick, len(checker.edges), checker.history) == (tick, edges, history)
        assert tuple(txdat_env.transaction(item.uid) for item in items) == debts
        terminals = await drain_checked(txdat_env, items)
        print(f'TXDAT checked unread pairs: lane={lane} identity={identity} half_tick={tick} '
              f'controls={(baseline.in_valid, baseline.in_ready, baseline.out_ready, baseline.out_valid)} '
              f'hints={baseline.hints:02b} DAT={baseline.dat!r} pairs={evidence!r} '
              f'A={len(items)} F={sum(len(term.consumed) for term in terminals)} quiet=2')


@pytest.mark.scenario("SC-TXDAT-CLASSIFY")
@pytest.mark.parametrize("q", [13, 14], ids=["q13-modulo", "q14-same-and-cross-group"])
async def test_status_subsets_and_modulo_roundtrip(txdat_env, q):
    """CK-CLASSIFY/HINTS; O-HINT/O-FIFO/O-FMT (P-PRESSURE/BEAT/HEADER/DATA,
    inferred). Distinct four-lane status sources, not task.mshrTask.

    Hold a low DAT with fixed Q=q after 1+q A, ready=0 and no input.
    At Q=13 apply all 16 masks of matching valid=1 (tuple 101), others
    invalid with matching tuple. Compare n=0/1/2/3/4 to hint pairs 00/10/
    10/11/00. Explicitly apply 3->4->3 in the same inter-edge window
    (11->00->11). At Q=14 use every singleton (10) and every two-lane
    subset (11), including same and cross group. Compare actual status,
    immediate hints, ready=1 and all 15 held fields with no A/F. One-vs-two
    rejects lane OR collapse, three-vs-four rejects saturation or treating
    four as a wider sum. Compare then drain all 1+q UIDs plus quiet tail.
    Four-way match is local port characterization only.
    """
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, q)
        low = beat(items[0])
        cells = ((mask, (0, 2, 2, 3, 0)[mask.bit_count()]) for mask in range(16)) if q == 13 else (
            (mask, 2 if mask.bit_count() == 1 else 3)
            for mask in range(16) if mask.bit_count() in (1, 2))
        for mask, hint in cells:
            await check_comb(txdat_env, match_subset(mask), hint, dat=low, label=(q, f'{mask:04b}'))
        if q == 13:
            for mask, hint in ((7, 3), (15, 0), (7, 3)):
                await check_comb(txdat_env, match_subset(mask), hint, dat=low, label=('roundtrip', mask))
        await drain_checked(txdat_env, items)


@pytest.mark.scenario("SC-TXDAT-HINTS")
async def test_hint_thresholds_exclude_presenting_slot(txdat_env):
    """CK-HINTS; O-HINT/O-FIFO/O-FMT (P-PRESSURE/INGRESS/BEAT/HEADER/DATA,
    inferred). Use separate bounded histories for the high-F and fill legs.

    Use zero contributions from reset: sample Q=0 empty and Q=0 with
    only T0 presenting, then grow Q through 13/14/15/16 without serving.
    At fixed Q=13 compare 0/1/2/3 matches giving S=13/14/15/16 and
    00/10/10/11. Zero matches at Q=0/13/14/15/16 give 00/00/10/10/11,
    with ready=1 except Q=16; compare Q=16 plus three matches (still 11).
    In the Q=13 zero-status leg consume T0 low then high F, compare N-/N+
    hints 00 at the high F as slot goes valid->invalid. Compare all valid
    DAT and actual status, including stable comb samples; contrasts catch
    counting slot or moving thresholds. Bounded drain all accepted UIDs in
    each leg and require two quiet edges.
    """
    async with txdat_env:
        await txdat_env.reset()
        await check_comb(txdat_env, NO_STATUS, 0)
        items = await enqueue(txdat_env, 13)
        low = beat(items[0])
        for n, hint in enumerate((0, 2, 2, 3)):
            await check_comb(txdat_env, match_subset((1 << n)-1), hint, dat=low, label=('Q13', n))
        await check_comb(txdat_env, NO_STATUS, 0, dat=low)
        _, high = await serve_first(txdat_env, items[0])
        assert (high.before.hints, high.after.hints) == (0, 0)
        await drain_checked(txdat_env, items, pending=13)

        await txdat_env.reset()
        start = len(txdat_env.evidence.edges)
        fill = tuple(vector(i, prefix='fill-') for i in range(17))
        for i, item in enumerate(fill):
            edge = await txdat_env.cycle(item)
            check_edge(edge, (True, False), before=beat(fill[0]) if i else None,
                       after=beat(fill[0]), in_ready=(True, i < 16), out_ready=False, offer=item)
            if i in (0, 13, 14, 15, 16):
                await check_comb(txdat_env, NO_STATUS, {0: 0, 13: 0, 14: 2, 15: 2, 16: 3}[i],
                                 dat=beat(fill[0]), in_ready=(i < 16), label=('fill Q', i))
        await check_comb(txdat_env, match_subset(7), 3, dat=beat(fill[0]), in_ready=False)
        await drain_checked(txdat_env, fill, start=start, seq_start=15, epoch=2)


@pytest.mark.scenario("SC-TXDAT-HINTS")
@pytest.mark.parametrize("q", [13, 16], ids=["nonfull-three-matches", "full-no-matches"])
async def test_same_asserted_hints_distinguish_local_admission(txdat_env, q):
    """CK-HINTS/CAPACITY; O-HINT/O-FIFO/O-FMT (P-PRESSURE/INGRESS/LOAD/BEAT/
    HEADER/DATA, inferred). Hints are not grant/credit or F qualification.

    Hold T0 and construct Q=13 with three matches, or Q=16 with zero
    matches. Compare actual stable hints 11 in both cases and present a
    distinct candidate with the same consumer ready (low) in both legs.
    At N- ready/A are 1/1 in nonfull and 0/0 in full; compare held DAT.
    Full leg must keep the candidate unchanged through at least two blocked
    edges and service release (H+1 load-only, H+2 first A). Once ready=1 at
    the consumer, compare F independently of hints in both legs, old slot
    first. Require nonfull immediate A vs full A by service edge four,
    two checked F per accepted UID in order, bounded drain and quiet tail.
    """
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, q)
        status = match_subset(7) if q == 13 else NO_STATUS
        first, candidate = items[0], vector(q + 1)
        await check_comb(txdat_env, status, 3, dat=beat(first), in_ready=(q == 13))
        if q == 13:
            accept = await txdat_env.cycle(candidate)
            check_edge(accept, (True, False), before=beat(first), after=beat(first),
                       out_ready=False, offer=candidate, hints=(3, 3))
            low, high = await serve_first(txdat_env, first)
            assert (low.before.hints, high.before.hints) == (3, 3)
            pending = q + 1
        else:
            waits = await wait_full(txdat_env, first, candidate)
            low, high, gap, accept = await release_full(txdat_env, items, candidate, waits)
            assert (low.before.hints, high.before.hints, gap.before.hints, accept.before.hints) == (3, 3, 3, 2)
            pending = 17
        assert txdat_env.transaction(candidate.uid).accepted is accept.before
        await drain_checked(txdat_env, (*items, candidate), pending=pending)


@pytest.mark.scenario("SC-TXDAT-SOURCE-CANCEL")
async def test_full_wait_withdraws_offer_only_on_reset(txdat_env):
    """CK-SOURCE/RESET; O-RST/O-FIFO/O-FMT/O-HINT (P-RESET/INGRESS/LOAD/BEAT/
    HEADER/DATA/PRESSURE, inferred); holding is a local source premise.

    Accept T0..T16 with ready=0, hold T17 unchanged for at least two
    blocked N- samples; check all 98 task fields and 64 B, A=F=0 and T0 low
    DAT held. Unlike SOURCE-ACCEPT, never release service before reset.
    Assert between rising edges via txdat_env.reset(hold_cycle=True); before any
    next rise check output invalid, input ready, zero hints, then zero
    A/F at reset-high edge. At the same reset boundary all 17 accepted
    UIDs cancel both positions, but T17 has withdrawal only, no A/F or
    cancel response. After release give two quiet service edges, then
    exactly one new A (new UID and markers), two checked F on consecutive
    service edges, and two final quiet edges. Check no old replay, automatic
    resubmission or debt; this does not assert parent source behavior.
    """
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, 16)
        candidate = vector(17)
        waits = await wait_full(txdat_env, items[0], candidate)
        pre, asserted = await _reset_window(txdat_env, NO_STATUS, old_epoch=1)
        _check_full_cancellation(txdat_env, items, candidate, waits, pre, asserted)
        new = vector(18)
        assert new.task != items[0].task and new.block != items[0].block
        await _fresh_epoch(txdat_env, new, sequence=18)


async def _reset_window(txdat_env, status, *, old_epoch):
    """Compare settled assertion before the only authorized reset-high edge."""
    checker = txdat_env.evidence
    start, tick = len(checker.edges), txdat_env.half_tick
    samples = len(checker.observations)
    assert checker.epoch == old_epoch
    asserted = await txdat_env.reset(status=status, hold_cycle=True)
    assert len(checker.edges) == start + 1 and checker.epoch == old_epoch + 1
    edge = checker.edges[start]
    pre, first, nminus, nplus, released = tuple(checker.observations.values())[samples:]
    assert (first, nminus, nplus) == (asserted, edge.before, edge.after)
    assert [snap.key.rsplit(':', 1)[-1] for snap in (pre, first, nminus, nplus, released)] == [
        'before-reset', 'reset-high', 'N-', 'N+', 'reset-release']
    assert edge.tick == txdat_env.half_tick == tick + 2
    check_edge(edge, (False, False), out_ready=False, hints=(0, 0))
    assert not pre.reset and not released.reset
    for sample in (first, nminus, nplus, released):
        assert sample.reset is (sample is not released)
        assert sample.status == status
        assert sample.in_ready and not (sample.in_valid or sample.out_valid or sample.out_ready)
        assert sample.hints == 0 and sample.dat is None
    return pre, asserted


def _check_full_cancellation(txdat_env, items, candidate, waits, pre, asserted):
    assert not (pre.in_ready or pre.out_ready)
    assert pre.in_valid and pre.out_valid and pre.hints == 3
    assert pre.ingress == waits[0].before.ingress == candidate.ingress
    assert pre.dat == beat(items[0])
    assert sum(e.a for e in txdat_env.evidence.edges) == len(items)
    assert not any(e.f for e in txdat_env.evidence.edges)
    for uid, is_accepted in [(item.uid, True) for item in items] + [(candidate.uid, False)]:
        trace = txdat_env.transaction(uid)
        assert (trace.accepted is not None) is is_accepted
        assert not trace.deliveries
        terminal = trace.terminal
        assert (terminal.epoch, terminal.uid, terminal.key, terminal.reset_at) == (
            1, uid, asserted.key, asserted.key)
        assert (terminal.accepted_at, terminal.consumed, terminal.cancelled, terminal.withdrawn) == (
            trace.accepted.key if is_accepted else None, (), (0, 2) if is_accepted else (), not is_accepted)
    waiting = txdat_env.transaction(candidate.uid)
    assert waiting.offered is waits[0].before and waiting.first_presentation is None
    assert waiting.sequence is None


async def _fresh_epoch(txdat_env, new, *, sequence):
    old = dict(txdat_env.evidence.terminals)
    start = len(txdat_env.evidence.edges)
    for _ in range(2):
        quiet = await txdat_env.cycle(ready=True)
        check_edge(quiet, (False, False), hints=(0, 0))
    load = await txdat_env.cycle(new, ready=True)
    check_edge(load, (True, False), after=beat(new), offer=new, hints=(0, 0))
    low, high = await serve_first(txdat_env, new)
    assert (low.tick, high.tick) == (load.tick + 2, load.tick + 4)
    terminals = await drain_checked(txdat_env, (new,), start=start, seq_start=sequence, epoch=2, pending=0)
    assert set(txdat_env.evidence.terminals) == {*old, new.uid}
    assert all(txdat_env.transaction(uid).terminal is terminal for uid, terminal in old.items())
    assert len(terminals) == len(old) + 1


@pytest.mark.scenario("SC-TXDAT-RESET")
async def test_async_reset_idle_then_new_epoch(txdat_env):
    """CK-RESET; O-RST/O-FIFO/O-FMT/O-HINT (P-RESET/INGRESS/LOAD/BEAT/HEADER/
    DATA/PRESSURE, inferred). A targeted idle reset is not fixture setup.

    Complete an old UID and give it a quiet tail to establish idle slot/Q
    with no offer or debt. Later reuse its visible txnID but change UID and
    header/data markers. Assert between rising edges and inspect reset-high
    controls before the next rise (ready=1, valid=0, hints=00), hold for one
    edge (A/F=0/0), then release. Compare the empty cancellation set and
    unchanged completed old record against the full-reset cancellation control.
    Check two quiet service edges *before* new A and next-edge low F plus
    following high F from new-epoch input data, all 15 fields. Require no
    replay or synthetic reset/empty completion; finish with two quiet edges.
    """
    async with txdat_env:
        await txdat_env.reset()
        old = vector(0)
        load = await txdat_env.cycle(old, ready=True)
        check_edge(load, (True, False), after=beat(old), offer=old, hints=(0, 0))
        await serve_first(txdat_env, old)
        await drain_checked(txdat_env, (old,), pending=0)
        done = txdat_env.transaction(old.uid)
        pre, _ = await _reset_window(txdat_env, NO_STATUS, old_epoch=1)
        assert pre.in_ready and pre.out_ready and not (pre.in_valid or pre.out_valid)
        assert pre.hints == 0 and pre.dat is None and pre.status == NO_STATUS
        assert txdat_env.transaction(old.uid) == done
        assert txdat_env.evidence.terminals == {old.uid: done.terminal}
        new = vector(1)
        assert new.uid != old.uid and new.block != old.block and new.task != old.task
        assert dict(new.task)['txnID'] == dict(old.task)['txnID']
        await _fresh_epoch(txdat_env, new, sequence=2)


@pytest.mark.scenario("SC-TXDAT-RESET")
async def test_async_reset_full_low_stalled_with_active_status(txdat_env):
    """CK-RESET/SOURCE; O-RST/O-HINT/O-FIFO/O-FMT (P-RESET/PRESSURE/INGRESS/
    LOAD/BEAT/HEADER/DATA, inferred). Compare RESET partial-high API history.

    Build Q=16 with T0 low held and T1..T16 queued. Drive unchanged T17
    twice with ready=0, with nonzero matching status retained into reset.
    Compare actual pre-reset full/held DAT and hints 11, then obtain settled
    ready=1/valid=0/hints=00 and actual active status before the next edge
    (no tick advance at assertion); check one reset-high edge with no A/F
    or extra epoch advance. For each old accepted UID cancel (0,2), consume
    none; T17 is only withdrawn. All old records link to the same reset
    sample. Sync-only reset or treating T17 as accepted fails this window.
    After two quiet service edges accept one new UID with an old txnID and
    different header/halves; next two service edges check its full DAT and
    terminate only that new UID in the new epoch. Check old records remain,
    no reset ACK or replay, and two final quiet edges. No RAM/CDC claim.
    """
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, 16)
        first, candidate = items[0], vector(17)
        status = match_subset(1)
        await check_comb(txdat_env, status, 3, dat=beat(first), in_ready=False)
        waits = await wait_full(txdat_env, first, candidate)
        for edge in waits:
            assert edge.before.status == edge.after.status == status
        pre, asserted = await _reset_window(txdat_env, status, old_epoch=1)
        assert pre.status == asserted.status == status
        _check_full_cancellation(txdat_env, items, candidate, waits, pre, asserted)
        assert set(txdat_env.evidence.terminals) == {item.uid for item in (*items, candidate)}
        new = vector(18)
        assert dict(new.task)['txnID'] == dict(first.task)['txnID']
        assert dict(new.task)['tgtID'] != dict(first.task)['tgtID']
        assert dict(new.task)['dbID'] != dict(first.task)['dbID']
        assert new.block & ((1 << 256) - 1) != first.block & ((1 << 256) - 1)
        assert new.block >> 256 != first.block >> 256
        await _fresh_epoch(txdat_env, new, sequence=18)
