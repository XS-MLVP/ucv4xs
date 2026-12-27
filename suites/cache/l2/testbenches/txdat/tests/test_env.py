"""Real root-fixture controls. These selftests carry no DUT scenario credit."""

import os

from dataclasses import asdict, replace

import pytest

from suites.cache.l2.testbenches.txdat.coverage import Status
from suites.cache.l2.testbenches.txdat.env.bundle import TASK_WIDTHS
from suites.cache.l2.testbenches.txdat.env.transactions import NO_STATUS, Offer


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _offer(uid, dbid, *, opcode=0x12, block=(1 << 511) | 1):
    return Offer.known_bits(uid, block, chiOpcode=opcode, txnID=19, dbID=dbid,
                            tgtID=41, homeNID=73, off=0x31, fwdState=5,
                            corrupt=1, traceTag=1)


def _assert_release(txdat_env, tick):
    assert txdat_env.clock.GetHalfTick() == tick
    assert not txdat_env.clock.IsControlled()


async def test_env_pipeline(request, monkeypatch, record_property):
    from suites.cache.l2.dut.txdat import libUT_TxdatDut

    native_constructor = libUT_TxdatDut._UT_TxdatDut.new_DutUnifiedBase
    calls = []

    def observe_constructor(argv):
        calls.append(tuple(argv))
        return native_constructor(argv)

    with monkeypatch.context() as patch:
        patch.setattr(libUT_TxdatDut._UT_TxdatDut, 'new_DutUnifiedBase', observe_constructor)
        txdat_env = request.getfixturevalue('txdat_env')

    seed = int(request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1"))) or 1)
    assert calls == [('txdat', f'+verilator+seed+{seed}')]
    record_property('txdat_constructor_argv', calls[0])
    alpha = _offer('alpha', 1)
    beta = _offer('beta', 2, opcode=0x02)
    gamma = _offer('gamma', 3, block=0x35)
    # Exercise every task pin, including locally unused fields, in CK-SOURCE.
    task = dict(alpha.task)
    alpha = replace(alpha, task=tuple((name, task[name] or (1 << width) - 1)
                                      if name != 'resp' else (name, 0)
                                      for name, width in TASK_WIDTHS.items()))
    lanes = (Status(1, 0, 3, 1), Status(1, 0, 2, 7),
             Status(1, 1, 0, 5), Status(0, 1, 7, 6))
    async with txdat_env:
        assert not txdat_env.capture
        first = await txdat_env.cycle(alpha, ready=True, status=lanes)
        assert (first.a, first.f, first.before.out_valid, first.after.out_valid) == (1, 0, 0, 1)
        assert first.before.key.endswith(':N-') and first.after.key.endswith(':N+')
        assert first.before.ingress == alpha.ingress and len(first.before.ingress.task) == 98
        assert first.before.ingress.data.bit_length() == 512
        assert first.before.status == first.after.status == lanes
        assert asdict(first.after.dat) == dict(
            tgtID=41, txnID=19, homeNID=73, opcode=2, respErr=2, resp=0,
            dataSource=5, dbID=1, ccID=3, dataID=0, traceTag=1, be=0xffffffff,
            data=1, dataCheck=0xfffffffe, poison=15,
        )
        held = await txdat_env.cycle()
        assert not held.f and held.after.dat == first.after.dat
        low = await txdat_env.cycle(beta, ready=True)
        assert low.a and low.f and low.previous_uid == 'alpha'
        assert low.before.dat.dataID == 0 and low.after.dat.dataID == 2
        assert low.after.dat.data == 1 << 255
        high = await txdat_env.cycle(ready=True)
        assert high.f and high.previous_uid == 'alpha' and not high.after.out_valid
        load = await txdat_env.cycle(gamma, ready=True)
        assert load.a and not load.f and load.history.head.uid == 'beta'
        assert load.after.dat.dbID == 2 and load.after.dat.txnID == first.after.dat.txnID
        assert (load.after.dat.opcode, load.after.dat.be, load.after.dat.data,
                load.after.dat.dataCheck) == (2, 0, 0, 0xffffffff)
        assert [first.tick, held.tick, low.tick, high.tick, load.tick] == list(
            range(first.tick, first.tick + 10, 2))
        # Last two accepted UIDs need at most 3*2 service edges, then two quiet edges.
        terminals = await txdat_env.drain()
        assert len(txdat_env.checker.edges) <= 5 + 6 + 2
        assert [(term.uid, term.consumed) for term in terminals] == [
            ('alpha', (0, 2)), ('beta', (0, 2)), ('gamma', (0, 2))]
        checked = set(txdat_env.checker.comparisons)
        for uid, obligation in txdat_env.checker.ledger.items():
            for pos, key in obligation.consumed:
                assert (key, 'O-FMT DAT', (0, uid, pos), True) in checked
        assert len(txdat_env.checker.quiet) == 2
        tick = txdat_env.clock.GetHalfTick()
        plan = txdat_env.plan
        assert txdat_env.finish(min_accepted=3) == terminals
        assert txdat_env.clock.GetHalfTick() == tick and txdat_env.plan is plan
        record_property('txdat_first_dat', (first.after.key, first.tick, 'alpha', 0))
    _assert_release(txdat_env, tick)


async def test_env_reset_and_hints(txdat_env, record_property):
    async with txdat_env:
        initial = [_offer(f'before-{i}', i, block=1 + 2 * i) for i in range(17)]
        for offer in initial[:14]:
            assert (await txdat_env.cycle(offer)).a
        assert txdat_env.checker.history.q == 13
        hit = Status(1, 1, 0, 4)
        three = (hit, hit, hit, NO_STATUS[3])
        tick = txdat_env.clock.GetHalfTick()
        assert (await txdat_env.status(three)).hints == 3
        # Current baseline sums four active matches as 4; historical 4->0 is open.
        assert (await txdat_env.status((hit,) * 4)).hints == 3
        assert (await txdat_env.status(three)).hints == 3
        assert txdat_env.clock.GetHalfTick() == tick
        for offer in initial[14:]:
            assert (await txdat_env.cycle(offer)).a
        waiting = _offer('withdrawn', 99)
        blocked = await txdat_env.cycle(waiting)
        consumed = await txdat_env.cycle(waiting, ready=True)
        assert not blocked.a and not blocked.f and not consumed.a and consumed.f
        assert blocked.before.ingress == consumed.before.ingress == waiting.ingress
        assert consumed.previous_uid == 'before-0' and consumed.before.dat.dataID == 0
        tick = txdat_env.clock.GetHalfTick()
        asserted = await txdat_env.reset()
        assert txdat_env.clock.GetHalfTick() == tick
        assert (asserted.out_valid, asserted.in_ready, asserted.hints) == (0, 1, 0)
        ledger = txdat_env.checker.terminals
        assert ledger['before-0'].consumed == (0,) and ledger['before-0'].cancelled == (2,)
        assert all(ledger[offer.uid].consumed == () and ledger[offer.uid].cancelled == (0, 2)
                   for offer in initial[1:])
        assert ledger['withdrawn'].withdrawn and ledger['withdrawn'].accepted_at is None
        assert ledger['withdrawn'].cancelled == ledger['withdrawn'].consumed == ()
        assert {term.reset_at for term in ledger.values()} == {asserted.key}
        await txdat_env.drain()  # Two explicit quiet edges after release.
        new = await txdat_env.cycle(_offer('after-reset', 55, block=0x5a), ready=True)
        assert new.a and not new.f and new.after.dat.txnID == consumed.before.dat.txnID
        assert (new.after.dat.data, new.after.dat.dbID, new.history.epoch) == (0x5a, 55, 1)
        await txdat_env.drain()
        tick = txdat_env.clock.GetHalfTick()
        assert len(txdat_env.finish(min_accepted=18)) == 19
        assert ledger['after-reset'].epoch == 1 and ledger['after-reset'].consumed == (0, 2)
        record_property('txdat_reset', (asserted.key, 'before-0 high cancelled', 'offer withdrawn'))
    _assert_release(txdat_env, tick)


@pytest.mark.parametrize('fault', ['none', 'field', 'identity', 'missing', 'duplicate', 'narrow-mask'])
async def test_env_comparison(txdat_env, fault, monkeypatch, record_property):
    import suites.cache.l2.testbenches.txdat.env.checker as checker_module

    first_offer, second_offer = _offer('first', 11), _offer('second', 22, block=0x80)
    target_edge = {'none': 0, 'field': 1, 'identity': 4, 'missing': 1,
                   'duplicate': 3, 'narrow-mask': 1}[fault]
    check = 'O-FIFO ready/valid' if fault in ('missing', 'duplicate') else 'O-FMT DAT'
    victim, position = ('second', 0) if fault == 'identity' else ('first', 0)
    injections = []

    async def exercise():
        async with txdat_env:
            if fault == 'narrow-mask':
                # Freeze the wrong algorithm on the expected side. The real monitor is untouched.
                original_format = checker_module.format_beat

                def narrow_format(ingress, data_id):
                    task = dict(ingress.task)
                    narrow = task['chiOpcode'] & 15
                    mutated = replace(ingress, task=tuple(
                        (name, narrow if name == 'chiOpcode' else value)
                        for name, value in ingress.task))
                    expected = original_format(mutated, data_id)
                    if narrow != task['chiOpcode']:
                        injections.append(data_id)
                    return expected

                monkeypatch.setattr(checker_module, 'format_beat', narrow_format)
            elif fault != 'none':
                # Change the immutable observed N+ after reading real pins. No new pin writes.
                original_snapshot = txdat_env._snapshot

                def snapshot(phase):
                    observation = original_snapshot(phase)
                    if phase != 'N+' or len(txdat_env.checker.edges) + 1 != target_edge:
                        return observation
                    injections.append(observation)
                    if fault == 'field':
                        return replace(observation, dat=replace(observation.dat, traceTag=0))
                    if fault == 'identity':
                        return replace(observation, dat=replace(observation.dat, dbID=11))
                    if fault == 'missing':
                        return replace(observation, out_valid=False, dat=None)
                    old = txdat_env.checker.edges[0].after.dat
                    return replace(observation, out_valid=True, dat=old)

                monkeypatch.setattr(txdat_env, '_snapshot', snapshot)
            first = await txdat_env.cycle(first_offer, ready=True)
            assert first.a and not first.f
            low = await txdat_env.cycle(second_offer, ready=True)
            assert low.a and low.f and low.previous_uid == 'first'
            high = await txdat_env.cycle(ready=True)
            assert high.f and not high.after.out_valid
            loaded = await txdat_env.cycle(ready=True)
            assert loaded.after.dat.dbID == 22 and loaded.after.dat.txnID == first.after.dat.txnID
            assert [(term.uid, term.consumed) for term in await txdat_env.drain()] == [
                ('first', (0, 2)), ('second', (0, 2))]
            txdat_env.finish(min_accepted=2)

    if fault == 'none':
        await exercise()
        assert not injections
        _assert_release(txdat_env, txdat_env.checker.edges[-1].tick)
        return
    with pytest.raises(AssertionError) as exc:
        await exercise()
    assert type(exc.value).__module__.startswith('toffee.')
    assert txdat_env._first_error is exc.value
    assert len(injections) == 1 and len(txdat_env.checker.edges) == target_edge
    edge = txdat_env.checker.edges[-1]
    key = edge.after.key
    failure = (key, check, None if fault == 'duplicate' else
               (0, victim) if fault == 'missing' else (0, victim, position), False)
    assert [row for row in txdat_env.checker.comparisons if not row[-1]] == [failure]
    assert txdat_env.checker.comparisons[-1] == failure and key.endswith(':N+')
    assert any(f'TXDAT {key} {check}' in note for note in exc.value.__notes__)
    if fault == 'narrow-mask':
        assert injections == [0]
        assert (edge.after.dat.be, edge.after.dat.data, edge.after.dat.dataCheck) == (
            0xffffffff, 1, 0xfffffffe)
    else:
        original = injections[0]
        if fault == 'field':
            assert original.dat.traceTag == 1 and 'traceTag' in str(exc.value)
        if fault == 'identity':
            assert original.dat.dbID == 22 and 'dbID' in str(exc.value)
        if fault in ('missing', 'duplicate'):
            assert original.out_valid == (fault == 'missing')
    _assert_release(txdat_env, edge.tick)
    record_property('txdat_comparison_rejected', (fault, target_edge, failure, str(exc.value)))


@pytest.mark.parametrize('mode', ['idle', 'zero-accepted', 'incomplete'])
async def test_env_finish_obligation(txdat_env, mode, record_property):
    tick = None
    if mode == 'idle':
        async with txdat_env:
            await txdat_env.drain()
            tick = txdat_env.clock.GetHalfTick()
            assert txdat_env.finish() == ()
    else:
        diagnostic = ('zero/missing acceptance' if mode == 'zero-accepted' else
                      r'incomplete UID=debt epoch=0 .*missing positions=\(2,\)')
        with pytest.raises(AssertionError, match=diagnostic) as exc:
            async with txdat_env:
                if mode == 'zero-accepted':
                    await txdat_env.drain()
                else:
                    assert (await txdat_env.cycle(_offer('debt', 23), ready=True)).a
                    assert (await txdat_env.cycle(ready=True)).f
                    assert txdat_env.checker.ledger['debt'].pending == (2,)
                tick = txdat_env.clock.GetHalfTick()
                txdat_env.finish(min_accepted=1)
        assert exc.value is txdat_env._first_error
        record_property('txdat_finish_rejected', (mode, tick, str(exc.value)))
    _assert_release(txdat_env, tick)


async def test_env_independent_cleanup_error(txdat_env, record_property):
    # Inject one error from the checker and a second from released-stack cleanup.
    def cleanup_fault():
        raise RuntimeError('selftest independent cleanup error')

    with pytest.raises(ExceptionGroup, match='TXDAT first failure and independent cleanup failure') as exc:
        async with txdat_env:
            txdat_env._stack.callback(cleanup_fault)
            edge = await txdat_env.cycle(_offer('cleanup-debt', 1), ready=True)
            txdat_env.finish(min_accepted=1)
    first, cleanup = exc.value.exceptions
    assert first is txdat_env._first_error and 'incomplete UID=cleanup-debt' in str(first)
    assert type(cleanup) is RuntimeError and str(cleanup) == 'selftest independent cleanup error'
    _assert_release(txdat_env, edge.tick)
    record_property('txdat_grouped_errors', (str(first), str(cleanup)))
