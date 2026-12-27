"""Native acceptance of the local TXDAT transaction API on public-9b0eeb0a5."""

import os

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.txdat.coverage import Dat, Terminal
from suites.cache.l2.testbenches.txdat.env.transactions import IDLE, NO_STATUS, Offer


# Verification spec: fixed answers for SC-TXDAT-LOAD-DIRECT.
# 0x03 leaves both halves enabled. The only odd bytes are 0x01 at low
# lane 0 and 0x80 at high lane 31, so each clears just its check bit.
_DIRECT_FIELDS = dict(off=0x20, corrupt=0, tgtID=0x421, txnID=0xB19, homeNID=0x335,
                      dbID=0x817, chiOpcode=0x03, resp=1, fwdState=5, traceTag=1)
_DIRECT_BLOCK = (1 << 511) | 1
_LOW = Dat(tgtID=0x421, txnID=0xB19, homeNID=0x335, opcode=3, respErr=0,
           resp=1, dataSource=5, dbID=0x817, ccID=2, dataID=0, traceTag=1,
           be=0xFFFFFFFF, data=1, dataCheck=0xFFFFFFFE, poison=0)
_HIGH = replace(_LOW, dataID=2, data=1 << 255, dataCheck=0x7FFFFFFF)

# Two further local offers share txnID but have different DBIDs and halves.
# Odd-byte lanes are (low 0, high 1) and (low 1, high 2), respectively.
_SECOND = Offer.local('api-second', (1 << 264) | 0x80, **dict(_DIRECT_FIELDS, dbID=0x818))
_SECOND_LOW = replace(_LOW, dbID=0x818, data=0x80, dataCheck=0xFFFFFFFE)
_SECOND_HIGH = replace(_HIGH, dbID=0x818, data=0x100, dataCheck=0xFFFFFFFD)
_THIRD = Offer.local('api-third', (1 << 272) | 0x100, **dict(_DIRECT_FIELDS, dbID=0x819))
_THIRD_LOW = replace(_LOW, dbID=0x819, data=0x100, dataCheck=0xFFFFFFFD)
_THIRD_HIGH = replace(_HIGH, dbID=0x819, data=0x10000, dataCheck=0xFFFFFFFB)




def _check_reset(observation):
    assert observation.key.endswith(':reset-high')
    assert (observation.reset, observation.in_valid, observation.in_ready,
            observation.out_ready, observation.out_valid) == (True, False, True, False, False)
    assert observation.hints == 0 and observation.status == NO_STATUS
    assert observation.dat is None and observation.ingress == IDLE


def _check_edge(edge, af, *, before, after, offer=None, previous_uid=None, ready=True):
    assert (edge.a, edge.f) == af, edge.before.key
    assert edge.previous_uid == previous_uid
    ingress = IDLE if offer is None else offer.ingress
    for phase, observation, expected in (('N-', edge.before, before), ('N+', edge.after, after)):
        assert observation.key.endswith(f':{phase}')
        assert (observation.reset, observation.in_valid, observation.in_ready,
                observation.out_ready, observation.out_valid) == (
                    False, offer is not None, True, ready, expected is not None
                ), observation.key
        assert observation.status == NO_STATUS and observation.hints == 0
        assert len(observation.ingress.task) == 98 and observation.ingress == ingress
        assert observation.dat == expected, observation.key


async def _quiet_tail(txdat_env):
    first = await txdat_env.cycle(ready=True)
    _check_edge(first, (False, False), before=None, after=None)
    second = await txdat_env.cycle(ready=True)
    _check_edge(second, (False, False), before=None, after=None)
    return first, second


def _completed_trace(txdat_env, offer, *, epoch, sequence, accepted, presented, low_f, high_f):
    trace = txdat_env.transaction(offer.uid)
    assert (trace.epoch, trace.uid, trace.sequence) == (epoch, offer.uid, sequence)
    assert trace.offered is trace.accepted is accepted
    assert trace.first_presentation is presented
    assert trace.deliveries == (low_f, high_f)
    assert trace.deliveries[0] is low_f and trace.deliveries[1] is high_f
    expected = Terminal(epoch=epoch, uid=offer.uid, key=high_f.key, accepted_at=accepted.key,
                        consumed=(0, 2), cancelled=())
    assert trace.terminal == expected
    print(f'TXDAT {offer.uid} epoch={trace.epoch} sequence={trace.sequence} A={accepted.key} '
          f'first={presented.key} F=({low_f.key}, {high_f.key}) terminal={trace.terminal}')
    return trace.terminal


def _finish(txdat_env, terminals):
    tick = txdat_env.clock.GetHalfTick()
    assert txdat_env.finish(min_accepted=len(terminals)) == terminals
    assert txdat_env.clock.GetHalfTick() == tick


@pytest.mark.api
@pytest.mark.scenario('SC-TXDAT-LOAD-DIRECT')
@pytest.mark.parametrize('ready_at_load', [True, False], ids=['ready-at-load', 'paused-at-load'])
async def test_api_load_direct(txdat_api_env, ready_at_load):
    """An empty slot presents low at the accepting edge even without DAT ready."""
    txdat_env = txdat_api_env
    offer = Offer.local('api-direct', _DIRECT_BLOCK, **_DIRECT_FIELDS)
    async with txdat_env:
        _check_reset(await txdat_env.reset())
        load = await txdat_env.offer(offer.uid, _DIRECT_BLOCK, ready=ready_at_load, **_DIRECT_FIELDS)
        _check_edge(load, (True, False), before=None, after=_LOW, offer=offer, ready=ready_at_load)
        trace = txdat_env.transaction(offer.uid)
        assert (trace.epoch, trace.sequence) == (1, 1)
        assert trace.offered is trace.accepted is load.before
        assert trace.first_presentation is load.after
        assert trace.deliveries == () and trace.terminal is None

        low = await txdat_env.cycle(ready=True)
        _check_edge(low, (False, True), before=_LOW, after=_HIGH, previous_uid=offer.uid)
        trace = txdat_env.transaction(offer.uid)
        assert trace.deliveries == (low.before,) and trace.terminal is None
        high = await txdat_env.cycle(ready=True)
        _check_edge(high, (False, True), before=_HIGH, after=None, previous_uid=offer.uid)
        terminal = _completed_trace(txdat_env, offer, epoch=1, sequence=1, accepted=load.before,
                                    presented=load.after, low_f=low.before, high_f=high.before)

        quiet = await _quiet_tail(txdat_env)
        # Exactly two service edges (within 3*1) before the two quiet edges.
        assert [edge.tick for edge in (low, high, *quiet)] == list(range(load.tick + 2, load.tick + 10, 2))
        _finish(txdat_env, (terminal,))
        print(f'TXDAT direct ready={ready_at_load} A_tick={load.tick} '
              f'F_ticks=({low.tick}, {high.tick}) quiet_ticks={tuple(e.tick for e in quiet)}')


@pytest.mark.api
@pytest.mark.scenario('SC-TXDAT-BEATS')
async def test_api_concurrent_accept_and_deliver(txdat_api_env):
    """Each F belongs to the old UID, even with a same-txnID A on both F edges."""
    txdat_env = txdat_api_env
    first = Offer.local('api-first', _DIRECT_BLOCK, **_DIRECT_FIELDS)
    async with txdat_env:
        _check_reset(await txdat_env.reset())
        load = await txdat_env.offer(first.uid, _DIRECT_BLOCK, ready=True, **_DIRECT_FIELDS)
        _check_edge(load, (True, False), before=None, after=_LOW, offer=first)
        low = await txdat_env.cycle(_SECOND, ready=True)
        _check_edge(low, (True, True), before=_LOW, after=_HIGH, offer=_SECOND, previous_uid=first.uid)
        high = await txdat_env.cycle(_THIRD, ready=True)
        _check_edge(high, (True, True), before=_HIGH, after=None, offer=_THIRD, previous_uid=first.uid)
        assert (low.tick, high.tick) == (load.tick + 2, load.tick + 4)
        terminals = [_completed_trace(txdat_env, first, epoch=1, sequence=1, accepted=load.before,
                                      presented=load.after, low_f=low.before, high_f=high.before)]
        last_tick = high.tick
        for sequence, (offer, accepted, low_dat, high_dat) in enumerate((
            (_SECOND, low.before, _SECOND_LOW, _SECOND_HIGH),
            (_THIRD, high.before, _THIRD_LOW, _THIRD_HIGH),
        ), start=2):
            queued = txdat_env.transaction(offer.uid)
            assert queued.accepted is accepted and queued.first_presentation is None
            assert queued.deliveries == () and queued.terminal is None
            gap = await txdat_env.cycle(ready=True)
            _check_edge(gap, (False, False), before=None, after=low_dat)
            send_low = await txdat_env.cycle(ready=True)
            _check_edge(send_low, (False, True), before=low_dat, after=high_dat, previous_uid=offer.uid)
            send_high = await txdat_env.cycle(ready=True)
            _check_edge(send_high, (False, True), before=high_dat, after=None, previous_uid=offer.uid)
            assert (gap.tick, send_low.tick, send_high.tick) == (last_tick + 2, last_tick + 4, last_tick + 6)
            terminals.append(_completed_trace(txdat_env, offer, epoch=1, sequence=sequence, accepted=accepted,
                                              presented=gap.after, low_f=send_low.before, high_f=send_high.before))
            last_tick = send_high.tick

        quiet = await _quiet_tail(txdat_env)
        assert last_tick == high.tick + 2 * (3 * 2)
        assert tuple(e.tick for e in quiet) == (last_tick + 2, last_tick + 4)
        _finish(txdat_env, tuple(terminals))
        print(f'TXDAT concurrent A/F ticks=({low.tick}, {high.tick}) '
              f'last_F_tick={last_tick} quiet_ticks={tuple(e.tick for e in quiet)}')


@pytest.mark.api
@pytest.mark.scenario('SC-TXDAT-RESET')
async def test_api_reset_after_low_delivery(txdat_api_env):
    """Check the partial-delivery reset variant with one queued UID and a new epoch."""
    txdat_env = txdat_api_env
    first = Offer.local('api-old', _DIRECT_BLOCK, **_DIRECT_FIELDS)
    async with txdat_env:
        _check_reset(await txdat_env.reset())
        load = await txdat_env.offer(first.uid, _DIRECT_BLOCK, ready=True, **_DIRECT_FIELDS)
        _check_edge(load, (True, False), before=None, after=_LOW, offer=first)
        low = await txdat_env.cycle(_SECOND, ready=True)
        _check_edge(low, (True, True), before=_LOW, after=_HIGH, offer=_SECOND, previous_uid=first.uid)
        hold = await txdat_env.cycle(ready=False)
        _check_edge(hold, (False, False), before=_HIGH, after=_HIGH, previous_uid=first.uid, ready=False)
        assert (low.tick, hold.tick) == (load.tick + 2, load.tick + 4)
        assert txdat_env.transaction(first.uid).deliveries == (low.before,)
        assert txdat_env.transaction(_SECOND.uid).first_presentation is None

        asserted = await txdat_env.reset(hold_cycle=True)
        _check_reset(asserted)
        assert txdat_env.clock.GetHalfTick() == hold.tick + 2
        old = txdat_env.transaction(first.uid)
        queued = txdat_env.transaction(_SECOND.uid)
        assert old.accepted is load.before and old.first_presentation is load.after
        assert old.deliveries == (low.before,) and old.deliveries[0] is low.before
        assert queued.accepted is low.before and queued.first_presentation is None and queued.deliveries == ()
        assert (old.sequence, queued.sequence) == (1, 2)
        assert old.terminal == Terminal(1, first.uid, asserted.key, load.before.key, (0,), (2,),
                                        reset_at=asserted.key)
        assert queued.terminal == Terminal(1, _SECOND.uid, asserted.key, low.before.key, (), (0, 2),
                                           reset_at=asserted.key)

        quiet = await _quiet_tail(txdat_env)
        assert tuple(e.tick for e in quiet) == (hold.tick + 4, hold.tick + 6)
        new = await txdat_env.cycle(_THIRD, ready=True)
        _check_edge(new, (True, False), before=None, after=_THIRD_LOW, offer=_THIRD)
        assert new.tick == quiet[-1].tick + 2
        assert txdat_env.transaction(_THIRD.uid).deliveries == ()

        terminals = await txdat_env.drain()
        # Two service edges for the new UID and two quiet service edges.
        assert txdat_env.clock.GetHalfTick() == new.tick + 8
        low_f, high_f = txdat_env.transaction(_THIRD.uid).deliveries
        assert low_f.key != high_f.key
        for sample, expected in ((low_f, _THIRD_LOW), (high_f, _THIRD_HIGH)):
            assert sample.key.endswith(':N-') and sample.out_valid and sample.out_ready
            assert not sample.reset and not sample.in_valid and sample.ingress == IDLE
            assert sample.dat == expected
        done = _completed_trace(txdat_env, _THIRD, epoch=2, sequence=3, accepted=new.before,
                                presented=new.after, low_f=low_f, high_f=high_f)
        assert terminals == (old.terminal, queued.terminal, done)
        assert txdat_env.transaction(first.uid) == old and txdat_env.transaction(_SECOND.uid) == queued
        _finish(txdat_env, terminals)
        print(f'TXDAT partial reset {asserted.key} cancelled={old.terminal, queued.terminal} '
              f'post_reset_quiet={tuple(e.tick for e in quiet)} new_A_tick={new.tick} '
              f'drain_end_tick={txdat_env.clock.GetHalfTick()}')
