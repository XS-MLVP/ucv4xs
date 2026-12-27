"""Native TXDAT classification, hint-threshold, cancellation, and reset scenarios."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.txdat.coverage import Status
from suites.cache.l2.testbenches.txdat.env.transactions import NO_STATUS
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


@pytest.mark.scenario("SC-TXDAT-CLASSIFY")
@pytest.mark.parametrize("lane", [1, 2, 3, 4], ids=["lane1", "lane2", "lane3", "lane4"])
async def test_status_lane_table_valid_transition_and_unread_bits(txdat_env, lane):
    """Each lane exhausts its truth table, valid gating, and four unread bits."""
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, 13)
        low = beat(items[0])
        matching = (2, 3, 5, 7) if lane <= 2 else (3, 5, 7)
        checker = txdat_env.checker
        history = checker.history
        identity = (checker.epoch, items[0].uid)
        assert (history.q, history.slot.identity, history.slot.position) == (
            13, identity, 0)
        tick, edges = txdat_env.clock.GetHalfTick(), len(checker.edges)
        debts = tuple(txdat_env.transaction(item.uid) for item in items)

        async def probe(status, hint, label):
            lanes = list(NO_STATUS)
            lanes[lane - 1] = status
            return await check_comb(txdat_env, tuple(lanes), hint, dat=low,
                                    label=(lane, label))

        for valid in (0, 1):
            for code in range(8):
                inp = Status(valid, code >> 2, code & 2, (code & 1) << 2)
                await probe(inp, 2 if valid and code in matching else 0,
                            (valid, code))
        hit = Status(1, 1, 0, 4)
        for valid in (0, 1, 0, 1):
            baseline = await probe(replace(hit, valid=valid), 2 * valid,
                                   ('valid transition', valid))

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
                expected_status[lane - 1] = replace(
                    active, **{field: getattr(active, field) ^ (1 << bit)})
                assert right.status == tuple(expected_status)
                assert (left.ingress, left.in_ready, left.hints, left.dat) == (
                    right.ingress, right.in_ready, right.hints, right.dat)
                value = ((lane - 1) << 16) | (suffix << 8) | 2
                expected_links.append(
                    (value, (left.key, right.key), (identity,)))
            evidence.append(
                (f'bit{suffix}', field, bit, baseline.key, changed.key,
                 restored.key))
            baseline = restored

        links = [link for link in checker.links if link.point == 'lane_unread_bit']
        assert all(link.group == 'G-TXDAT-PRESSURE' for link in links)
        assert [(link.value, link.observations, link.obligations)
                for link in links] == expected_links
        passed = {(key, check, uid)
                  for key, check, uid, passed_flag in checker.comparisons
                  if passed_flag}
        for _, keys, _ in expected_links:
            for key in keys:
                assert {
                    (key, 'CK-SOURCE drive', None),
                    (key, 'O-HINT hints', None),
                    (key, 'O-FIFO ready/valid', identity),
                    (key, 'O-FMT DAT', (*identity, 0)),
                    (key, 'O-FMT odd parity', (*identity, 0)),
                } <= passed
        assert (txdat_env.clock.GetHalfTick(), len(checker.edges), checker.history) == (
            tick, edges, history)
        assert tuple(txdat_env.transaction(item.uid) for item in items) == debts
        terminals = await drain_checked(txdat_env, items)
        print(f'TXDAT lane={lane} identity={identity} half_tick={tick} '
              f'hints={baseline.hints:02b} pairs={evidence!r} '
              f'A={len(items)} F={sum(len(term.consumed) for term in terminals)} quiet=2')


@pytest.mark.scenario("SC-TXDAT-CLASSIFY")
@pytest.mark.parametrize("q", [13, 14], ids=["q13-ordinary-sum", "q14-same-and-cross-group"])
async def test_status_subsets_and_ordinary_sum(txdat_env, q):
    """All subset masks use ordinary integer lane sum 0..4 without wrap."""
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, q)
        low = beat(items[0])
        cells = (
            ((mask, (0, 2, 2, 3, 3)[mask.bit_count()]) for mask in range(16))
            if q == 13 else (
                (mask, 2 if mask.bit_count() == 1 else 3)
                for mask in range(16) if mask.bit_count() in (1, 2)
            )
        )
        for mask, hint in cells:
            await check_comb(txdat_env, match_subset(mask), hint, dat=low,
                             label=(q, f'{mask:04b}'))
        if q == 13:
            for mask, hint in ((7, 3), (15, 3), (7, 3)):
                await check_comb(txdat_env, match_subset(mask), hint, dat=low,
                                 label=('ordinary-sum', mask))
        await drain_checked(txdat_env, items)


@pytest.mark.scenario("SC-TXDAT-HINTS")
async def test_hint_thresholds_exclude_presenting_slot(txdat_env):
    """Thresholds use Q plus C only; a presenting slot never increments S."""
    async with txdat_env:
        await txdat_env.reset()
        await check_comb(txdat_env, NO_STATUS, 0)
        items = await enqueue(txdat_env, 13)
        low = beat(items[0])
        for n, hint in enumerate((0, 2, 2, 3)):
            await check_comb(txdat_env, match_subset((1 << n) - 1), hint, dat=low,
                             label=('Q13', n))
        await check_comb(txdat_env, NO_STATUS, 0, dat=low)
        _, high = await serve_first(txdat_env, items[0])
        assert (high.before.hints, high.after.hints) == (0, 0)
        await drain_checked(txdat_env, items, pending=13)

        await txdat_env.reset()
        start = len(txdat_env.checker.edges)
        fill = tuple(vector(i, prefix='fill-') for i in range(17))
        for i, item in enumerate(fill):
            edge = await txdat_env.cycle(item)
            check_edge(edge, (True, False),
                       before=beat(fill[0]) if i else None,
                       after=beat(fill[0]), in_ready=(True, i < 16),
                       out_ready=False, offer=item)
            if i in (0, 13, 14, 15, 16):
                await check_comb(
                    txdat_env, NO_STATUS,
                    {0: 0, 13: 0, 14: 2, 15: 2, 16: 3}[i],
                    dat=beat(fill[0]), in_ready=(i < 16),
                    label=('fill Q', i),
                )
        await check_comb(txdat_env, match_subset(7), 3, dat=beat(fill[0]),
                         in_ready=False)
        await drain_checked(txdat_env, fill, start=start, seq_start=15, epoch=2)


@pytest.mark.scenario("SC-TXDAT-HINTS")
@pytest.mark.parametrize("q", [13, 16], ids=["nonfull-three-matches", "full-no-matches"])
async def test_same_asserted_hints_distinguish_local_admission(txdat_env, q):
    """The same asserted hints admit at Q=13 but reject at Q=16."""
    async with txdat_env:
        await txdat_env.reset()
        items = await enqueue(txdat_env, q)
        status = match_subset(7) if q == 13 else NO_STATUS
        first, candidate = items[0], vector(q + 1)
        await check_comb(txdat_env, status, 3, dat=beat(first),
                         in_ready=(q == 13))
        if q == 13:
            accept = await txdat_env.cycle(candidate)
            check_edge(accept, (True, False), before=beat(first),
                       after=beat(first), out_ready=False, offer=candidate,
                       hints=(3, 3))
            low, high = await serve_first(txdat_env, first)
            assert (low.before.hints, high.before.hints) == (3, 3)
            pending = q + 1
        else:
            waits = await wait_full(txdat_env, first, candidate)
            low, high, gap, accept = await release_full(txdat_env, items, candidate,
                                                        waits)
            assert (low.before.hints, high.before.hints, gap.before.hints,
                    accept.before.hints) == (3, 3, 3, 2)
            pending = 17
        assert txdat_env.transaction(candidate.uid).accepted is accept.before
        await drain_checked(txdat_env, (*items, candidate), pending=pending)


@pytest.mark.scenario("SC-TXDAT-SOURCE-CANCEL")
async def test_full_wait_withdraws_offer_only_on_reset(txdat_env):
    """Reset withdraws an unaccepted candidate and cancels all accepted debt."""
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
    """Compare settled asynchronous assertion and the one reset-high edge."""
    checker = txdat_env.checker
    start, tick = len(checker.edges), txdat_env.clock.GetHalfTick()
    samples = len(checker.observations)
    assert checker.epoch == old_epoch
    asserted = await txdat_env.reset(status=status, hold_cycle=True)
    assert len(checker.edges) == start + 1 and checker.epoch == old_epoch + 1
    edge = checker.edges[start]
    pre, first, nminus, nplus, released = tuple(
        checker.observations.values())[samples:]
    assert (first, nminus, nplus) == (asserted, edge.before, edge.after)
    assert [snap.key.rsplit(':', 1)[-1]
            for snap in (pre, first, nminus, nplus, released)] == [
        'before-reset', 'reset-high', 'N-', 'N+', 'reset-release']
    assert edge.tick == txdat_env.clock.GetHalfTick() == tick + 2
    check_edge(edge, (False, False), out_ready=False, hints=(0, 0))
    assert not pre.reset and not released.reset
    for sample in (first, nminus, nplus, released):
        assert sample.reset is (sample is not released)
        assert sample.status == status
        assert sample.in_ready and not (
            sample.in_valid or sample.out_valid or sample.out_ready)
        assert sample.hints == 0 and sample.dat is None
    return pre, asserted


def _check_full_cancellation(txdat_env, items, candidate, waits, pre, asserted):
    assert not (pre.in_ready or pre.out_ready)
    assert pre.in_valid and pre.out_valid and pre.hints == 3
    assert pre.ingress == waits[0].before.ingress == candidate.ingress
    assert pre.dat == beat(items[0])
    assert sum(edge.a for edge in txdat_env.checker.edges) == len(items)
    assert not any(edge.f for edge in txdat_env.checker.edges)
    for uid, is_accepted in (
        [(item.uid, True) for item in items] + [(candidate.uid, False)]
    ):
        trace = txdat_env.transaction(uid)
        assert (trace.accepted is not None) is is_accepted
        assert not trace.deliveries
        terminal = trace.terminal
        assert (terminal.epoch, terminal.uid, terminal.key,
                terminal.reset_at) == (1, uid, asserted.key, asserted.key)
        assert (terminal.accepted_at, terminal.consumed, terminal.cancelled,
                terminal.withdrawn) == (
            trace.accepted.key if is_accepted else None, (),
            (0, 2) if is_accepted else (), not is_accepted)
    waiting = txdat_env.transaction(candidate.uid)
    assert waiting.offered is waits[0].before
    assert waiting.first_presentation is None
    assert waiting.sequence is None


async def _fresh_epoch(txdat_env, new, *, sequence):
    old = dict(txdat_env.checker.terminals)
    start = len(txdat_env.checker.edges)
    for _ in range(2):
        quiet = await txdat_env.cycle(ready=True)
        check_edge(quiet, (False, False), hints=(0, 0))
    load = await txdat_env.cycle(new, ready=True)
    check_edge(load, (True, False), after=beat(new), offer=new, hints=(0, 0))
    low, high = await serve_first(txdat_env, new)
    assert (low.tick, high.tick) == (load.tick + 2, load.tick + 4)
    terminals = await drain_checked(txdat_env, (new,), start=start,
                                    seq_start=sequence, epoch=2, pending=0)
    assert set(txdat_env.checker.terminals) == {*old, new.uid}
    assert all(txdat_env.transaction(uid).terminal is terminal
               for uid, terminal in old.items())
    assert len(terminals) == len(old) + 1


@pytest.mark.scenario("SC-TXDAT-RESET")
async def test_async_reset_idle_then_new_epoch(txdat_env):
    """Idle reset preserves completed history and admits only the new epoch."""
    async with txdat_env:
        await txdat_env.reset()
        old = vector(0)
        load = await txdat_env.cycle(old, ready=True)
        check_edge(load, (True, False), after=beat(old), offer=old,
                   hints=(0, 0))
        await serve_first(txdat_env, old)
        await drain_checked(txdat_env, (old,), pending=0)
        done = txdat_env.transaction(old.uid)
        pre, _ = await _reset_window(txdat_env, NO_STATUS, old_epoch=1)
        assert pre.in_ready and pre.out_ready
        assert not (pre.in_valid or pre.out_valid)
        assert pre.hints == 0 and pre.dat is None and pre.status == NO_STATUS
        assert txdat_env.transaction(old.uid) == done
        assert txdat_env.checker.terminals == {old.uid: done.terminal}
        new = vector(1)
        assert new.uid != old.uid and new.block != old.block
        assert new.task != old.task
        assert dict(new.task)['txnID'] == dict(old.task)['txnID']
        await _fresh_epoch(txdat_env, new, sequence=2)


@pytest.mark.scenario("SC-TXDAT-RESET")
async def test_async_reset_full_low_stalled_with_active_status(txdat_env):
    """Full low-stalled reset cancels 17 accepted UIDs and withdraws T17."""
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
        assert set(txdat_env.checker.terminals) == {
            item.uid for item in (*items, candidate)}
        new = vector(18)
        assert dict(new.task)['txnID'] == dict(first.task)['txnID']
        assert dict(new.task)['tgtID'] != dict(first.task)['tgtID']
        assert dict(new.task)['dbID'] != dict(first.task)['dbID']
        assert new.block & ((1 << 256) - 1) != first.block & ((1 << 256) - 1)
        assert new.block >> 256 != first.block >> 256
        await _fresh_epoch(txdat_env, new, sequence=18)
