"""Bounded, replayable TXDAT histories supplement (never replace) directed cases."""

from collections import Counter
from random import Random

import pytest

from suites.cache.l2.testbenches.txdat.coverage import Status
from suites.cache.l2.testbenches.txdat.transactions import NO_STATUS, Offer
from suites.cache.l2.testbenches.txdat.tests.txdat_vectors import beat, check_edge, drain_checked




def _offers(rng, count, prefix):
    """Known-bit operands; sample the established local opcode/resp classes only."""
    items = []
    for _ in range(0, count, 4):
        cells = [(mask, corrupt) for mask in (False, True) for corrupt in (0, 1)]
        rng.shuffle(cells)
        for mask, corrupt in cells:
            i = len(items)
            if i == count:
                return tuple(items)
            opcode = rng.choice((0x02, 0x07) if mask else (0x02, 0x03, 0x12, 0x17))
            resp = 0 if mask and opcode == 0x02 else rng.randrange(
                1 if opcode == 0x02 else 0, 8)
            # A tiny visible txnID pool deliberately collides. Independent dbID
            # and opposite byte sentinels distinguish storage neighbors/halves.
            block = (rng.getrandbits(248) << 8) | i
            block |= ((rng.getrandbits(248) << 8) | (0xff - i)) << 256
            items.append(Offer.local(f'{prefix}{i}', block, off=rng.getrandbits(6),
                                     corrupt=corrupt, tgtID=rng.getrandbits(11),
                                     txnID=0xB18 + rng.randrange(2), homeNID=rng.getrandbits(11),
                                     dbID=0x810 + i, chiOpcode=opcode, resp=resp,
                                     fwdState=rng.getrandbits(3), traceTag=rng.getrandbits(1)))
    return tuple(items)


def _status(rng):
    # Bias some lanes toward the existing 101 match to sample hint thresholds
    # under live traffic. This is not a claim about producer concurrency.
    return tuple(Status(1, 1, 0, 4) if rng.randrange(2) else
                 Status(rng.getrandbits(1), rng.getrandbits(1), rng.getrandbits(3),
                        rng.getrandbits(3)) for _ in range(4))


async def _stream(txdat_env, rng, items, *, reset_cut=False):
    """Saturate once, then interleave independently bounded offer/service choices.

    Freeze a candidate across every unsuccessful actual handshake. The normal
    stream has a quiet-on-ingress interval (except any outstanding candidate)
    to sample interior occupancy rather than only the full boundary.
    """
    await txdat_env.reset()
    for i, item in enumerate(items[:17]):
        edge = await txdat_env.cycle(item, ready=bool(rng.getrandbits(1)) if i == 0 else False)
        assert (edge.a, edge.f) == (True, False), edge.before.key

    index, pending, no_ready, no_offer = 17, None, 0, 0
    pause, waited, overlaps = None, 0, set()
    for _ in range(20 * len(items)):
        if index == len(items):
            break
        if pause is None and index >= 32:
            pause = rng.randint(21, 27)
        if pending is None and not pause and (no_offer >= 4 or rng.randrange(4) != 0):
            pending = items[index]
        ready = no_ready >= 5 or rng.randrange(10) < 6
        edge = await txdat_env.cycle(pending, ready=ready, status=_status(rng))
        no_ready = 0 if ready else no_ready + 1
        no_offer = no_offer + 1 if pending is None else 0
        if pause:
            pause -= 1
        if edge.a:
            assert pending is items[index] and edge.before.ingress == pending.ingress
            if edge.f:
                overlaps.add(edge.before.dat.dataID)
            index += 1
            pending, waited = None, 0
        elif pending is not None:
            assert not edge.before.in_ready and edge.before.ingress == pending.ingress
            waited += 1
            if reset_cut and index >= 36 and waited >= 2 and overlaps == {0, 2}:
                previous = txdat_env.evidence.edges[-2]
                # Stop at a live full/high hold *after* substantial checked
                # traffic. Use checked public observations, not RTL pointers.
                if (edge.before.dat is not None and edge.before.dat.dataID == 2
                        and not (edge.f or previous.a or previous.f)
                        and previous.before.ingress == pending.ingress
                        and previous.before.dat == edge.before.dat and not ready):
                    return items[:index], pending
    assert not reset_cut and index == len(items) and pending is None, (
        f'bounded stream: accepted={index}/{len(items)}, pending={pending and pending.uid}')
    return items, None


def _traffic_evidence(edges):
    """Measure only completed comparisons; Q/L are logical history coordinates."""
    result, simultaneous, hold, longest, replacement, hints = (
        Counter(), Counter(), Counter(), Counter(), Counter(), Counter())
    waiting = Counter()
    recovered = []
    max_wait = 0
    interior_ready = set()
    for e in edges:
        q, pre, post = e.history.q, e.before, e.after
        uid = pre.ingress.uid
        stored_load = q > 0 and not pre.out_valid and post.out_valid
        if e.a:
            result['stored A' if q or pre.out_valid else 'direct A'] += 1
            if uid in waiting:
                max_wait = max(max_wait, waiting.pop(uid))
                recovered.append(uid)
        elif pre.in_valid:
            assert not pre.in_ready and pre.ingress == e.plan.offer.ingress, pre.key
            waiting[uid] += 1
            result['blocked offer edges'] += 1
        if stored_load:
            assert not e.f and post.dat.dataID == 0, pre.key
            result['stored L'] += 1
            if q == 16:
                assert not pre.in_ready and post.in_ready and not e.a, pre.key
                result['full L'] += 1
            elif 1 < q < 15:
                interior_ready.add(pre.out_ready)
                replacement[(q, e.a)] += 1
        if pre.out_valid:
            pos = pre.dat.dataID
            if e.f:
                simultaneous[pos] += int(e.a)
                ident = (e.previous_uid, pos)
                longest[pos] = max(longest[pos], hold.pop(ident, 0))
            else:
                assert not pre.out_ready and pre.dat == post.dat, pre.key
                hold[(e.previous_uid, pos)] += 1
        if pre.hints != post.hints:
            hints[(pre.hints, post.hints)] += 1
        if pre.hints == 3:
            result['11 with A'] += int(e.a)
            result['11 with F'] += int(e.f)
            result['11 with blocked offer'] += int(pre.in_valid and not e.a)
    print(f'TXDAT checked traffic edges={len(edges)} ({dict(result)}); '
          f'A+F by position={dict(simultaneous)}; released hold max={dict(longest)}; '
          f'recovered offers={len(recovered)} max blocked edges={max_wait}; '
          f'interior loads (Q,A)={dict(sorted(replacement.items()))} ready={sorted(interior_ready)}; '
          f'hint transitions={dict(sorted(hints.items()))}; unaccepted={dict(waiting)}')
    return result, simultaneous, longest, recovered, replacement, hints


def _compare_evidence(txdat_env):
    checker = txdat_env.evidence
    passes = {(key, check, identity) for key, check, identity, passed in checker.comparisons if passed}
    dat_ids = {key: ident for key, check, ident in passes if check == 'O-FMT DAT'}
    data_samples = {key for key, obs in checker.observations.items() if obs.out_valid}
    assert dat_ids.keys() == data_samples
    for key, ident in dat_ids.items():
        assert (key, 'O-FMT odd parity', ident) in passes, key
    for e in checker.edges:
        ident = e.history.slot.identity if e.history.slot else None
        assert (e.before.key, 'O-FIFO actual A/F', ident) in passes, e.before.key
    counts = Counter(check for _, check, _, passed in checker.comparisons if passed)
    assert counts['O-FMT DAT'] == counts['O-FMT odd parity'] == len(data_samples)
    assert sum(counts.values()) == len(checker.comparisons)
    return counts


@pytest.mark.random
@pytest.mark.scenario('SC-TXDAT-SOURCE-ACCEPT', 'SC-TXDAT-CAP-REPLACE', 'SC-TXDAT-CAP-FULL',
                      'SC-TXDAT-CAP-WRAP', 'SC-TXDAT-LOAD-QUEUED', 'SC-TXDAT-BEATS',
                      'SC-TXDAT-STALL', 'SC-TXDAT-HEADER', 'SC-TXDAT-DAMAGE',
                      'SC-TXDAT-DATA', 'SC-TXDAT-HINTS')
async def test_seeded_queue_service_overlap(txdat_random_env):
    txdat_env, rng = txdat_random_env
    items = _offers(rng, 64, 'stream-')
    print(f'TXDAT traffic plan: offers={len(items)}, edge cap={17 + 20 * len(items)}', flush=True)
    async with txdat_env:
        await _stream(txdat_env, rng, items)
        split = len(txdat_env.evidence.edges)
        pending = len(txdat_env.evidence.outstanding)
        terminals = await drain_checked(txdat_env, items, pending=pending)
        stats, overlaps, holds, recovered, interior, hints = _traffic_evidence(txdat_env.evidence.edges[:split])
        assert stats['stored A'] >= 32 and stats['stored L'] >= 32 and stats['full L'] > 1
        assert len(recovered) > 1 and all(overlaps[p] > 0 and holds[p] > 2 for p in (0, 2))
        assert any(a for _, a in interior) and any(not a for _, a in interior)
        assert all(stats[k] for k in ('11 with A', '11 with F', '11 with blocked offer'))
        assert any(0 in pair for pair in hints) and any(3 in pair for pair in hints)
        # Observe the actual mask/damage/position cells and distinguish nonzero
        # parity words on unmasked halves, not just the planned random values.
        fires = [e.before.dat for e in txdat_env.evidence.edges if e.f]
        stored_dbids = {dict(e.before.ingress.task)['dbID'] for e in txdat_env.evidence.edges
                        if e.a and (e.history.q or e.before.out_valid)}
        stored = [d for d in fires if d.dbID in stored_dbids]
        cells = {(d.be == 0, d.poison != 0, d.dataID) for d in stored}
        assert cells == {(mask, corrupt, pos) for mask in (False, True)
                         for corrupt in (False, True) for pos in (0, 2)}
        parity = {p: len({d.dataCheck for d in stored if d.be and d.dataID == p}) for p in (0, 2)}
        assert min(parity.values()) >= 8
        assert len({(d.tgtID, d.homeNID, d.ccID, d.dataSource, d.traceTag) for d in stored}) >= 32
        counts = _compare_evidence(txdat_env)
        assert len(terminals) == len(items) and len(fires) == 2 * len(items)
        print(f'TXDAT stored F cells={sorted(cells)} parity variants={parity}; '
              f'comparisons={dict(counts)}; A={len(items)} F={len(fires)} '
              f'done={len(terminals)} cancel=0 withdrawn=0; drain={len(txdat_env.evidence.edges) - split} '
              f'edges (bound={3 * pending} + 2 quiet)')


@pytest.mark.random
@pytest.mark.scenario('SC-TXDAT-RESET', 'SC-TXDAT-SOURCE-CANCEL')
async def test_seeded_reset_after_service_overlap(txdat_random_env):
    txdat_env, rng = txdat_random_env
    pool = _offers(rng, 64, 'old-')
    fresh, = _offers(rng, 1, 'new-')
    print(f'TXDAT reset plan: old offer pool={len(pool)}, fresh=1, '
          f'old edge cap={17 + 20 * len(pool)}', flush=True)
    async with txdat_env:
        items, held = await _stream(txdat_env, rng, pool, reset_cut=True)
        checker = txdat_env.evidence
        edges = tuple(checker.edges)
        stats, overlaps, _, recovered, _, _ = _traffic_evidence(edges)
        accepts = [e.before for e in edges if e.a]
        fires = [(e.previous_uid, e.before) for e in edges if e.f]
        whole, partial = divmod(len(fires), 2)
        assert stats['stored L'] > 16 and overlaps[0] and overlaps[2] and recovered
        assert partial == 1 and 0 < whole < len(items) - 1
        assert [o.ingress for o in accepts] == [item.ingress for item in items]
        assert [(uid, o.dat) for uid, o in fires] == [
            (item.uid, beat(item, pos)) for item in items for pos in (0, 2)][:len(fires)]
        assert len(items) - whole == 17  # full + live high, excluding the held offer
        assert held is not None and edges[-1].before.ingress == held.ingress
        blocked = [e.before for e in edges if e.before.ingress.uid == held.uid]
        assert len(blocked) >= 2 and all(o.ingress == held.ingress and not o.in_ready for o in blocked)
        already_done = tuple(txdat_env.transaction(item.uid).terminal for item in items[:whole])
        asserted = await txdat_env.reset(status=edges[-1].after.status, hold_cycle=True)
        assert asserted.key.endswith(':reset-high')
        assert (asserted.reset, asserted.in_ready, asserted.out_valid, asserted.hints) == (True, True, False, 0)
        high = checker.edges[-1]
        assert len(checker.edges) == len(edges) + 1 and high.before.reset and high.after.reset
        check_edge(high, (False, False), out_ready=False, hints=(0, 0))
        for i, item in enumerate(items):
            trace = txdat_env.transaction(item.uid)
            term = trace.terminal
            assert trace.accepted is accepts[i] and (trace.epoch, trace.sequence) == (1, i + 1)
            assert trace.deliveries == tuple(o for uid, o in fires if uid == item.uid)
            assert not term.withdrawn and term.accepted_at == accepts[i].key
            if i < whole:
                assert term is already_done[i] and term.consumed == (0, 2)
                assert not term.cancelled and term.reset_at is None
            else:
                assert term.key == term.reset_at == asserted.key
                assert (term.consumed, term.cancelled) == (((0,), (2,)) if i == whole else ((), (0, 2)))
        trace = txdat_env.transaction(held.uid)
        assert trace.offered is blocked[0] and trace.epoch == 1
        assert trace.accepted is trace.sequence is trace.first_presentation is None and not trace.deliveries
        term = trace.terminal
        assert term.withdrawn and term.key == term.reset_at == asserted.key
        assert term.accepted_at is None and term.cancelled == term.consumed == ()
        old = dict(checker.terminals)
        for _ in range(2):
            check_edge(await txdat_env.cycle(ready=True, status=NO_STATUS), (False, False), hints=(0, 0))
        start = len(checker.edges)
        load = await txdat_env.cycle(fresh, ready=True)
        check_edge(load, (True, False), after=beat(fresh), offer=fresh, hints=(0, 0))
        terminals = await drain_checked(txdat_env, (fresh,), start=start, seq_start=len(items) + 1, epoch=2)
        assert len(terminals) == len(items) + 2
        assert all(checker.terminals[uid] is terminal for uid, terminal in old.items())
        counts = _compare_evidence(txdat_env)
        print(f'TXDAT reset cut={asserted.key} held={held.uid} blocked={len(blocked)}; '
              f'old A={len(items)} F={len(fires)} done={whole} '
              f'cancelled=17 (33 positions) withdrawn=1; new A=1 F=2 done=1; '
              f'drain={len(checker.edges) - start - 1} edges (bound=3 + 2 quiet), '
              f'pre-new quiet=2; comparisons={dict(counts)}')
