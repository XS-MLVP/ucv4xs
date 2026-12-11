"""Directional controls for API admission and the shared transaction evidence."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.txdat.transactions import NO_STATUS, DrivePlan, Offer


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


_FIELDS = dict(off=0, corrupt=0, tgtID=6, txnID=7, homeNID=8, dbID=9,
               chiOpcode=3, resp=0, fwdState=0, traceTag=1)


def _fields(index):
    return dict(_FIELDS, dbID=index)


async def test_local_offer_admission(txdat_env):
    fields = _fields(1)
    block = 1 << 511
    explicit = Offer.local('control', block, **fields)
    assert explicit.ingress.field('size') == 0
    assert Offer.known_bits('probe', block).ingress.field('chiOpcode') == 0
    with pytest.raises(ValueError, match='no new offer is permitted in reset'):
        DrivePlan(offer=explicit, reset=True)
    with pytest.raises(ValueError, match='txChannel.*3-bit'):
        DrivePlan(status=(replace(NO_STATUS[0], tx_channel=8), *NO_STATUS[1:]))

    async with txdat_env:
        plan = txdat_env.plan
        tick = txdat_env.clock.GetHalfTick()
        for name in fields:
            missing = {key: value for key, value in fields.items() if key != name}
            with pytest.raises(ValueError, match=f'missing required TXDAT task fields.*{name}'):
                await txdat_env.offer('probe', block, **missing)
        with pytest.raises(ValueError, match='unknown TXDAT task fields.*txnid'):
            await txdat_env.offer('probe', block, txnid=7, **fields)
        with pytest.raises(ValueError, match='chiOpcode.*7-bit'):
            await txdat_env.offer('probe', block, **dict(fields, chiOpcode=0x80))
        with pytest.raises(ValueError, match='size.*3-bit'):
            await txdat_env.offer('probe', block, size=8, **fields)
        with pytest.raises(ValueError, match='block.*512-bit'):
            await txdat_env.offer('probe', block << 1, **fields)
        with pytest.raises(KeyError):
            txdat_env.transaction('probe')
        assert txdat_env.clock.GetHalfTick() == tick and txdat_env.plan is plan
        edge = await txdat_env.offer('control', block, **fields)
        assert edge.a and not edge.f and edge.before.ingress == explicit.ingress
        assert (await txdat_env.drain())[0].consumed == (0, 2)


async def test_local_offer_trace(txdat_env):
    async with txdat_env:
        empty = await txdat_env.reset()
        assert (empty.in_ready, empty.out_valid, empty.hints) == (True, False, 0)
        # Hold the slot and fill the FIFO through real acceptances. All tasks
        # share txnID, so an implementation keyed by that field would conflate them.
        first = await txdat_env.offer('first', 1, ready=True, **_fields(0))
        for i in range(16):
            assert (await txdat_env.offer(f'queued-{i}', i + 2, **_fields(i + 1))).a
        blocked = await txdat_env.offer('wait', 99, **_fields(17))
        low = await txdat_env.offer('wait', 99, ready=True, **_fields(17))
        assert (first.a, first.f, blocked.a, blocked.f, low.a, low.f) == (
            True, False, False, False, False, True)
        trace = txdat_env.transaction('first')
        assert (trace.epoch, trace.uid, trace.sequence) == (1, 'first', 1)
        assert trace.offered is trace.accepted is first.before
        assert trace.first_presentation is first.after and first.after.dat.dataID == 0
        assert trace.deliveries == (low.before,) and trace.terminal is None
        assert low.before.ingress.uid == 'wait' and low.previous_uid == trace.uid
        assert txdat_env.transaction('wait').offered is blocked.before
        assert txdat_env.transaction('wait').accepted is None
        queued = txdat_env.transaction('queued-0')
        assert queued.sequence == 2 and queued.first_presentation is None

        reset = await txdat_env.reset()
        cancelled = txdat_env.transaction('first')
        assert cancelled.terminal.consumed == (0,) and cancelled.terminal.cancelled == (2,)
        assert cancelled.terminal.reset_at == reset.key and cancelled.deliveries == (low.before,)
        withdrawn = txdat_env.transaction('wait').terminal
        assert withdrawn.withdrawn and withdrawn.accepted_at is None and withdrawn.cancelled == ()

        new = await txdat_env.offer('new', 0x80, ready=True, **_fields(0))
        f0 = await txdat_env.cycle(ready=True)
        f2 = await txdat_env.cycle(ready=True)
        assert (new.a, new.f, f0.f, f2.f) == (True, False, True, True)
        done = txdat_env.transaction('new')
        assert (done.epoch, done.uid, done.sequence) == (2, 'new', 18)
        assert done.first_presentation is new.after
        assert done.deliveries[0] is f0.before and done.deliveries[1] is f2.before
        assert done.terminal.consumed == (0, 2) and done.terminal.cancelled == ()
        assert done.terminal.key == f2.before.key
        assert tuple(edge.tick for edge in (f0, f2)) == (new.tick + 2, new.tick + 4)
        # Explicit quiet service. finish() cannot supply it or create an event.
        q0, q1 = await txdat_env.cycle(ready=True), await txdat_env.cycle(ready=True)
        for edge in (q0, q1):
            assert not (edge.a or edge.f or edge.before.out_valid or edge.after.out_valid)
        tick = txdat_env.clock.GetHalfTick()
        terminals = txdat_env.finish(min_accepted=18)
        assert len(terminals) == 19 and done.terminal in terminals and withdrawn in terminals
        assert txdat_env.clock.GetHalfTick() == tick
    assert txdat_env.transaction('new') == done


@pytest.mark.parametrize('violation', ['change-while-blocked', 'drop-valid-while-blocked',
                                      'reuse-after-accept'])
async def test_offer_history_rejected_before_drive(txdat_env, violation):
    blocked = violation != 'reuse-after-accept'
    reason = 'must stay stable' if blocked else 'reused offer UID control'
    with pytest.raises(ValueError, match=f'CK-SOURCE: .*{reason}'):
        async with txdat_env:
            fields = _fields(0)
            if blocked:
                for i in range(17):
                    assert (await txdat_env.offer(f'fill-{i}', i, **_fields(i))).a
                wait = await txdat_env.offer('control', 1, **fields)
                assert not (wait.a or wait.f or wait.before.in_ready)
                assert wait.before.in_valid
            else:
                assert (await txdat_env.offer('control', 1, **fields)).a
            tick, plan = txdat_env.clock.GetHalfTick(), txdat_env.plan
            edge_count = len(txdat_env.checker.edges)
            if violation == 'drop-valid-while-blocked':
                await txdat_env.cycle(ready=True)
            else:
                await txdat_env.offer('control', 2 if blocked else 1, **fields)
    assert txdat_env.clock.GetHalfTick() == tick and txdat_env.plan is plan
    assert len(txdat_env.checker.edges) == edge_count
