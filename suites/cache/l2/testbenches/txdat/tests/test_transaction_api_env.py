"""TXDAT transaction API admission and lifecycle selfchecks.

These controls use only the public environment API. They deliberately carry
``selftest`` and ``envcheck`` markers, so they establish API behavior without
claiming scenario-level DUT verification credit.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.txdat.coverage import Dat, Terminal
from suites.cache.l2.testbenches.txdat.env.transactions import (
    IDLE,
    LOCAL_REQUIRED_FIELDS,
    NO_STATUS,
    DrivePlan,
    Offer,
    TransactionPhase,
    invalid_payload,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

_FIELDS = dict(off=0x20, corrupt=0, tgtID=0x421, txnID=0xB19, homeNID=0x335,
               dbID=0x817, chiOpcode=0x03, resp=1, fwdState=5, traceTag=1)
_DIRECT_BLOCK = (1 << 511) | 1
_DIRECT_LOW = Dat(tgtID=0x421, txnID=0xB19, homeNID=0x335, opcode=3, respErr=0,
                  resp=1, dataSource=5, dbID=0x817, ccID=2, dataID=0, traceTag=1,
                  be=0xFFFFFFFF, data=1, dataCheck=0xFFFFFFFE, poison=0)
_DIRECT_HIGH = replace(_DIRECT_LOW, dataID=2, data=1 << 255,
                       dataCheck=0x7FFFFFFF)


def _fields(index):
    return dict(_FIELDS, dbID=index)


def test_api_request_validation_without_drive():
    """Validation is local and complete: missing, unknown and wide inputs fail."""
    request = Offer.local('valid', _DIRECT_BLOCK, **_FIELDS)
    task = dict(request.task)
    assert all(task[name] == value for name, value in _FIELDS.items())
    assert task['size'] == 0

    for name in sorted(LOCAL_REQUIRED_FIELDS):
        missing = {key: value for key, value in _FIELDS.items() if key != name}
        with pytest.raises(ValueError, match=f'missing required TXDAT task fields.*{name}'):
            Offer.local('missing', _DIRECT_BLOCK, **missing)

    with pytest.raises(ValueError, match='unknown TXDAT task fields.*txnid'):
        Offer.local('unknown', _DIRECT_BLOCK, txnid=7, **_FIELDS)
    with pytest.raises(ValueError, match='chiOpcode.*7-bit'):
        Offer.local('wide-retained', _DIRECT_BLOCK, **dict(_FIELDS, chiOpcode=0x80))
    with pytest.raises(ValueError, match='size.*3-bit'):
        Offer.local('wide-optional', _DIRECT_BLOCK, **dict(_FIELDS, size=8))
    with pytest.raises(ValueError, match='block.*512-bit'):
        Offer.local('wide-block', _DIRECT_BLOCK << 1, **_FIELDS)
    with pytest.raises(ValueError, match='nonempty UID'):
        Offer.local('', _DIRECT_BLOCK, **_FIELDS)
    with pytest.raises(ValueError, match='nonempty UID'):
        Offer.local(7, _DIRECT_BLOCK, **_FIELDS)

    inactive = invalid_payload(0xA5)
    assert inactive.uid is None
    assert DrivePlan(inactive=inactive).ingress == inactive
    with pytest.raises(ValueError, match='unknown TXDAT task fields.*bogus'):
        invalid_payload(0, bogus=1)
    with pytest.raises(ValueError, match='block.*512-bit'):
        invalid_payload(1 << 512)

    with pytest.raises(ValueError, match='ready and reset require booleans'):
        DrivePlan(request, ready=1)
    with pytest.raises(ValueError, match='ready and reset require booleans'):
        DrivePlan(reset=1)
    with pytest.raises(ValueError, match='no new offer is permitted in reset'):
        DrivePlan(request, reset=True)
    with pytest.raises(ValueError, match='four full status lanes are required'):
        DrivePlan(status=NO_STATUS[:3])
    with pytest.raises(ValueError, match='txChannel.*3-bit'):
        DrivePlan(status=(replace(NO_STATUS[0], tx_channel=8), *NO_STATUS[1:]))
    with pytest.raises(ValueError, match='inactive payload requires no offer'):
        DrivePlan(request, inactive=inactive)
    with pytest.raises(ValueError, match='inactive payload requires no offer'):
        DrivePlan(reset=True, inactive=inactive)
    with pytest.raises(ValueError, match='inactive payload requires no offer'):
        DrivePlan(inactive=request.ingress)


async def test_api_rejections_do_not_drive_or_advance(txdat_env, record_property):
    """Bad API inputs fail before a command, and inactive payload creates no offer."""
    block = _DIRECT_BLOCK
    async with txdat_env:
        await txdat_env.reset()
        tick = txdat_env.clock.GetHalfTick()
        plan = txdat_env.plan
        missing = {key: value for key, value in _FIELDS.items() if key != 'off'}
        with pytest.raises(ValueError, match='missing required TXDAT task fields.*off'):
            await txdat_env.offer('bad-missing', block, **missing)
        with pytest.raises(ValueError, match='unknown TXDAT task fields.*badsize'):
            await txdat_env.offer('bad-unknown', block, badsize=1, **_FIELDS)
        with pytest.raises(ValueError, match='chiOpcode.*7-bit'):
            await txdat_env.offer('bad-width', block, **dict(_FIELDS, chiOpcode=0x80))
        with pytest.raises(ValueError, match='block.*512-bit'):
            await txdat_env.offer('bad-block', block << 1, **_FIELDS)
        with pytest.raises(ValueError, match='txChannel.*3-bit'):
            await txdat_env.status((replace(NO_STATUS[0], tx_channel=8), *NO_STATUS[1:]))
        with pytest.raises(KeyError):
            txdat_env.transaction('never-emitted')
        assert txdat_env.clock.GetHalfTick() == tick
        assert txdat_env.plan is plan
        assert txdat_env.transactions == ()
        assert txdat_env.outstanding == ()

        probe = invalid_payload(0xA5, tgtID=1, txnID=2)
        edge = await txdat_env.cycle(inactive=probe)
        assert not (edge.a or edge.f)
        assert edge.tick == tick + 2
        assert edge.before.ingress == edge.after.ingress == probe
        assert txdat_env.transactions == () and txdat_env.outstanding == ()

        accepted = await txdat_env.offer('control', block, **_FIELDS)
        assert accepted.a and not accepted.f
        assert txdat_env.outstanding == ('control',)
        terminals = await txdat_env.drain()
        done = txdat_env.transaction('control')
        assert done.completed and done.completion is not None
        assert done.terminal == Terminal(1, 'control', done.completion.key,
                                         accepted.before.key, (0, 2), ())
        assert terminals == (done.terminal,)
        record_property('txdat_api_validation', (tick, edge.tick, done.terminal))


async def test_api_minimum_fixed_answer(txdat_env, record_property):
    """One legal offer has a literal two-beat answer and explicit lifecycle."""
    request = Offer.local('api-direct', _DIRECT_BLOCK, **_FIELDS)
    async with txdat_env:
        reset = await txdat_env.reset()
        assert reset.key.endswith(':reset-high')
        assert (reset.reset, reset.in_valid, reset.in_ready, reset.out_ready,
                reset.out_valid, reset.hints) == (True, False, True, False, False, 0)
        assert reset.ingress == IDLE and reset.dat is None
        assert txdat_env.checker.epoch == 1

        load = await txdat_env.offer('api-direct', _DIRECT_BLOCK, ready=True, **_FIELDS)
        assert (load.a, load.f, load.before.out_valid, load.after.out_valid) == (
            True, False, False, True)
        assert load.before.dat is None and load.after.dat == _DIRECT_LOW

        trace = txdat_env.transaction('api-direct')
        assert trace.emitted == request and trace.request is trace.emitted
        assert trace.offered is load.before
        assert trace.accepted is load.before
        assert (trace.epoch, trace.uid, trace.sequence) == (1, 'api-direct', 1)
        assert trace.first_presentation is load.after
        assert trace.phase is TransactionPhase.PRESENTED
        assert trace.outstanding == (0, 2) and not trace.completed
        assert trace.completion is None and trace.cancelled == ()
        assert not trace.withdrawn and trace.reset is None and trace.reset_at is None
        assert txdat_env.transactions == (trace,)
        assert txdat_env.outstanding == ('api-direct',)

        low = await txdat_env.cycle(ready=True)
        assert low.f and low.previous_uid == 'api-direct'
        assert low.before.dat == _DIRECT_LOW and low.after.dat == _DIRECT_HIGH
        partial = txdat_env.transaction('api-direct')
        assert partial.phase is TransactionPhase.PARTIAL
        assert partial.deliveries == (low.before,)
        assert partial.outstanding == (2,) and not partial.completed

        high = await txdat_env.cycle(ready=True)
        assert high.f and high.previous_uid == 'api-direct'
        assert high.before.dat == _DIRECT_HIGH and high.after.dat is None
        done = txdat_env.transaction('api-direct')
        assert done.phase is TransactionPhase.COMPLETED
        assert done.completed and done.completion is high.before
        assert done.deliveries == (low.before, high.before)
        assert done.outstanding == () and txdat_env.outstanding == ()
        assert done.terminal == Terminal(1, 'api-direct', high.before.key,
                                         load.before.key, (0, 2), ())
        assert done.cancelled == () and not done.withdrawn and done.reset is None

        terminals = await txdat_env.drain()
        assert terminals == (done.terminal,)
        assert txdat_env.finish(min_accepted=1) == terminals
        record_property('txdat_api_fixed_answer', (
            trace.phase.value, low.before.key, high.before.key, done.terminal))


async def test_api_reset_cancellation_and_new_epoch(txdat_env, record_property):
    """Offered, accepted, partial, completed and reset-cancelled events differ."""
    async with txdat_env:
        reset = await txdat_env.reset()
        first = await txdat_env.offer('first', 1, ready=True, **_fields(0))
        assert first.a and not first.f
        for index in range(16):
            assert (await txdat_env.offer(f'queued-{index}', index + 2,
                                    **_fields(index + 1))).a

        waiting = Offer.local('wait', 99, **_fields(17))
        blocked = await txdat_env.offer('wait', 99, **_fields(17))
        low = await txdat_env.offer('wait', 99, ready=True, **_fields(17))
        assert not blocked.a and not blocked.f
        assert not low.a and low.f and low.previous_uid == 'first'

        offered = txdat_env.transaction('wait')
        assert offered.emitted == waiting
        assert offered.offered is blocked.before
        assert offered.accepted is None and offered.sequence is None
        assert offered.phase is TransactionPhase.OFFERED
        assert offered.outstanding == () and offered.terminal is None
        assert txdat_env.outstanding == ('first', *(f'queued-{i}' for i in range(16)))

        partial = txdat_env.transaction('first')
        assert partial.phase is TransactionPhase.PARTIAL
        assert partial.deliveries == (low.before,)
        assert partial.outstanding == (2,)
        queued = txdat_env.transaction('queued-0')
        assert queued.phase is TransactionPhase.ACCEPTED
        assert queued.first_presentation is None
        assert queued.outstanding == (0, 2)

        asserted = await txdat_env.reset()
        assert (asserted.reset, asserted.in_valid, asserted.in_ready,
                asserted.out_valid, asserted.hints) == (True, False, True, False, 0)

        cancelled = txdat_env.transaction('first')
        assert cancelled.phase is TransactionPhase.CANCELLED
        assert cancelled.completed is False and cancelled.completion is None
        assert cancelled.cancelled == (2,) and cancelled.outstanding == ()
        assert cancelled.reset is asserted and cancelled.reset_at == asserted.key
        assert cancelled.terminal == Terminal(1, 'first', asserted.key,
                                              first.before.key, (0,), (2,),
                                              reset_at=asserted.key)
        for index in range(16):
            trace = txdat_env.transaction(f'queued-{index}')
            assert trace.phase is TransactionPhase.CANCELLED
            assert trace.cancelled == (0, 2) and trace.reset is asserted
            assert trace.outstanding == ()

        withdrawn = txdat_env.transaction('wait')
        assert withdrawn.phase is TransactionPhase.WITHDRAWN
        assert withdrawn.emitted == waiting and withdrawn.offered is blocked.before
        assert withdrawn.accepted is None and withdrawn.outstanding == ()
        assert withdrawn.withdrawn and withdrawn.cancelled == ()
        assert withdrawn.reset is asserted
        assert withdrawn.terminal == Terminal(1, 'wait', asserted.key, None,
                                              (), (), withdrawn=True,
                                              reset_at=asserted.key)
        old_terminals = await txdat_env.drain()
        assert len(old_terminals) == 18 and txdat_env.outstanding == ()

        new = await txdat_env.offer('new', 0x80, ready=True, **_fields(0))
        low_f = await txdat_env.cycle(ready=True)
        high_f = await txdat_env.cycle(ready=True)
        assert (new.a, new.f, low_f.f, high_f.f) == (True, False, True, True)
        done = txdat_env.transaction('new')
        assert (done.epoch, done.sequence) == (2, 18)
        assert done.phase is TransactionPhase.COMPLETED and done.completed
        assert done.completion is high_f.before and done.reset is None
        assert done.deliveries[0] is low_f.before and done.deliveries[1] is high_f.before
        terminals = await txdat_env.drain()
        assert len(terminals) == 19 and done.terminal in terminals
        assert txdat_env.finish(min_accepted=18) == terminals
        record_property('txdat_api_reset_lifecycle', (
            reset.key, asserted.key, cancelled.terminal, withdrawn.terminal,
            done.terminal))


@pytest.mark.parametrize('violation', ['change-while-blocked', 'drop-valid-while-blocked',
                                      'reuse-after-accept'])
async def test_api_history_rejected_before_drive(txdat_env, violation, record_property):
    """Source stability and UID uniqueness are checked before any new edge."""
    blocked = violation != 'reuse-after-accept'
    reason = 'must stay stable' if blocked else 'reused offer UID control'
    with pytest.raises(ValueError, match=f'CK-SOURCE: .*{reason}') as exc:
        async with txdat_env:
            if blocked:
                for index in range(17):
                    assert (await txdat_env.offer(f'fill-{index}', index,
                                            **_fields(index))).a
                wait = await txdat_env.offer('control', 1, **_FIELDS)
                assert not (wait.a or wait.f or wait.before.in_ready)
                assert wait.before.in_valid
            else:
                assert (await txdat_env.offer('control', 1, **_FIELDS)).a
            tick, plan = txdat_env.clock.GetHalfTick(), txdat_env.plan
            if violation == 'drop-valid-while-blocked':
                await txdat_env.cycle(ready=True)
            else:
                await txdat_env.offer('control', 2 if blocked else 1, **_FIELDS)
    assert txdat_env.clock.GetHalfTick() == tick
    assert txdat_env.plan is plan
    record_property('txdat_api_history_reject', (violation, str(exc.value)))
