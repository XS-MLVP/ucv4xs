"""MF-* hand-calculated controls from docs/spec/verification/txdat.md.

These are known-bit, inferred local samples, not native DUT or protocol tests.
The synthetic observations use only drive plans and fixed phase/beat tables.
Predictions and UID obligations come from the production checker, never from
these tables; the tables in turn never read the checker to build an observation.
"""

from dataclasses import asdict, dataclass, replace

import pytest

import suites.cache.l2.testbenches.txdat.env.checker as oracle_path
from suites.cache.l2.testbenches.txdat.coverage import Dat, Snapshot, Status, Terminal
from suites.cache.l2.testbenches.txdat.env.transactions import DrivePlan, Offer
from suites.cache.l2.testbenches.txdat.model import format_beat, hints


pytestmark = [pytest.mark.selftest, pytest.mark.modelcheck]

# MF-DIRECT: R-TXDAT-INGRESS/LOAD/BEAT/HEADER/DATA and the base API fixed answer.
_FIELDS = dict(off=0x20, corrupt=0, tgtID=0x421, txnID=0xB19, homeNID=0x335,
               dbID=0x817, chiOpcode=0x03, resp=1, fwdState=5, traceTag=1)
_BLOCK = (1 << 511) | 1
_LOW = Dat(tgtID=0x421, txnID=0xB19, homeNID=0x335, opcode=3, respErr=0,
           resp=1, dataSource=5, dbID=0x817, ccID=2, dataID=0, traceTag=1,
           be=0xffffffff, data=1, dataCheck=0xfffffffe, poison=0)
_HIGH = replace(_LOW, dataID=2, data=1 << 255, dataCheck=0x7fffffff)
_IDLE = DrivePlan()
_SERVICE = DrivePlan(ready=True)

# MF-FULL/RESET: parity for literal blocks 1..18 (only byte 0 is nonzero).
# 0 means byte 0 already has odd parity; 1 means it needs the check bit.
_CHECK_BIT_0 = (0, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1, 0, 0, 1, 0, 1, 1)

# For the scheduled histories with NO_STATUS only, indexed by prescribed Q.
_Q_CONTROLS = ((True, (False, False)),) * 14 + ((True, (True, False)),) * 2 + (
    (False, (True, True)),
)

# MF-HINT: Z has the same qualifying class bits as H but valid is low.
_H = Status(1, 1, 0, 4)
_Z = Status(0, 1, 0, 4)
_NONE = (_Z, _Z, _Z, _Z)
_ONE = (_H, _Z, _Z, _Z)
_TWO = (_H, _H, _Z, _Z)
_THREE = (_H, _H, _H, _Z)
_FOUR = (_H,) * 4
_LANE_MATCH_CODES = ({2, 3, 5, 7}, {2, 3, 5, 7}, {3, 5, 7}, {3, 5, 7})


@dataclass(frozen=True)
class Pins:
    ready: bool = True
    dat: Dat | None = None
    hints: tuple[bool, bool] = (False, False)

    def sample(self, key, plan):
        return Snapshot(key=key, reset=plan.reset, in_valid=plan.offer is not None,
                        in_ready=self.ready, out_ready=plan.ready,
                        out_valid=self.dat is not None, ingress=plan.ingress,
                        dat=self.dat, status=plan.status, mshr_hint=self.hints[0],
                        sinkb_hint=self.hints[1])


_VACANT = Pins()


def _q_pins(q, dat=None):
    ready, expected_hints = _Q_CONTROLS[q]
    return Pins(ready, dat, expected_hints)


def _offer(i):
    return Offer.local(f'T{i}', i + 1, **dict(_FIELDS, dbID=i))


def _small_beats(i):
    return (replace(_LOW, dbID=i, data=i + 1,
                    dataCheck=0xfffffffe | _CHECK_BIT_0[i]),
            replace(_HIGH, dbID=i, data=0, dataCheck=0xffffffff))


class Timeline:
    """Submit prescribed stable phases to the real comparison and ledger path."""

    def __init__(self, checker):
        self.checker = checker
        self.tick = 0

    def edge(self, label, plan, before, after, af):
        c = self.checker
        c.validate_plan(plan)
        self.tick += 2
        c.edge(before.sample(f'{label}:N-', plan), after.sample(f'{label}:N+', plan),
               plan, self.tick)
        record = c.edges[-1]
        assert (record.a, record.f) == af
        assert (record.prediction.a, record.prediction.f) == af
        return record

    def quiet(self, prefix):
        for i in range(2):
            self.edge(f'{prefix}-{i}', _SERVICE, _VACANT, _VACANT, (0, 0))

    def reset(self, label, previous, pins, status=_IDLE.status):
        c = self.checker
        before = pins.sample(f'{label}:before', previous)
        c.observe_previous(before, previous)
        plan = DrivePlan(reset=True, status=status)
        key = f'{label}:reset-high'
        c.assert_reset(before, _VACANT.sample(key, plan), plan)
        return key, plan


@pytest.fixture
def timeline(txdat_reference_model):
    c = txdat_reference_model
    assert (c.epoch, c.history.q, c.history.slot, c.offered,
            c.accepted_count) == (0, 0, None, None, 0)
    assert not any((c.ledger, c.outstanding, c.terminals, c.edges,
                    c.comparisons, c.observations, c.quiet, c.links))
    return Timeline(c)


def _rejected_at(t, action, key, check, identity, *, field=None):
    # Catch only the designated comparison. A setup error or an earlier
    # mismatch must not validate the deliberately wrong oracle candidate.
    with pytest.raises(AssertionError) as exc:
        action()
    assert type(exc.value).__module__.startswith('toffee.')
    assert [row for row in t.checker.comparisons if not row[-1]] == [
        (key, check, identity, False)]
    assert t.checker.comparisons[-1] == (key, check, identity, False)
    assert any(f'TXDAT {key} {check} ' in note for note in exc.value.__notes__)
    if field:
        assert field in str(exc.value)


def _first(t, label, offer, low, ready):
    return t.edge(label, DrivePlan(offer, ready), _VACANT, Pins(dat=low), (1, 0))


def _deliver_direct(t, label, uid, low, high, *, epoch, sequence):
    first = t.edge(f'{label}-low', _SERVICE, Pins(dat=low), Pins(dat=high), (0, 1))
    second = t.edge(f'{label}-high', _SERVICE, Pins(dat=high), _VACANT, (0, 1))
    trace = t.checker.transaction(uid)
    assert first.previous_uid == second.previous_uid == uid
    assert second.tick == first.tick + 2
    assert (trace.epoch, trace.uid, trace.sequence) == (epoch, uid, sequence)
    assert trace.offered.key == trace.accepted.key == f'{label}:N-'
    assert trace.first_presentation.key == f'{label}:N+'
    assert tuple(obs.key for obs in trace.deliveries) == (
        f'{label}-low:N-', f'{label}-high:N-')
    assert trace.terminal == Terminal(
        epoch, uid, f'{label}-high:N-', f'{label}:N-', (0, 2), ())
    for key, pos in ((f'{label}:N+', 0), (f'{label}-low:N-', 0),
                     (f'{label}-low:N+', 2), (f'{label}-high:N-', 2)):
        assert (key, 'O-FMT DAT', (epoch, uid, pos), True) in t.checker.comparisons
    t.quiet(f'{label}-quiet')
    return trace.terminal


@pytest.mark.parametrize(('q', 'status', 'expected'), [
    (0, _FOUR, (False, False)),
    (10, _THREE, (False, False)),
    (10, _FOUR, (True, False)),
    (13, _THREE, (True, True)),
    (13, _FOUR, (True, True)),
    (14, _NONE, (True, False)),
    (15, _ONE, (True, True)),
    (16, _NONE, (True, True)),
], ids=['q0-c4', 'q10-c3', 'q10-c4', 'q13-c3', 'q13-c4', 'q14-c0',
        'q15-c1', 'q16-c0'])
def test_mf_hint_fixed_table(q, status, expected):
    assert hints(q, status) == expected


@pytest.mark.parametrize('lane', range(4))
@pytest.mark.parametrize('code', range(8))
def test_mf_hint_lane_truth_table(lane, code):
    mshr, channel_bit, tx_bit = (code >> 2) & 1, (code >> 1) & 1, code & 1
    active = tuple(
        Status(1, mshr, channel_bit << 1, tx_bit << 2) if i == lane else _NONE[i]
        for i in range(4)
    )
    invalid = tuple(
        Status(0, mshr, channel_bit << 1, tx_bit << 2) if i == lane else _NONE[i]
        for i in range(4)
    )
    matched = code in _LANE_MATCH_CODES[lane]
    assert hints(13, active) == (matched, False)
    assert hints(13, invalid) == (False, False)


def test_mf_parity_literals():
    pattern = bytes((0x00, 0x01, 0x03, 0x7F, 0x80, 0xFF, 0x55, 0xAA))
    block = int.from_bytes(pattern + bytes(24) + pattern + bytes(24), 'little')
    offer = Offer.local('parity', block, **dict(_FIELDS, chiOpcode=0x12, resp=0))
    for position, offset in ((0, 0), (2, 32)):
        beat = format_beat(offer.ingress, position)
        lanes = beat.data.to_bytes(32, 'little')
        assert beat.dataID == position
        assert beat.dataCheck == 0xffffffe5
        assert lanes[:8] == pattern
        assert lanes[8:] == bytes(24)
        assert all(((byte.bit_count() + ((beat.dataCheck >> lane) & 1)) % 2) == 1
                   for lane, byte in enumerate(lanes))


@pytest.mark.parametrize(('ready', 'fault'), [
    (True, None), (False, None), (True, 'same-edge-F'),
    (False, 'ready-gated-load'),
], ids=['ready', 'paused', 'same-edge-F', 'ready-gated-load'])
def test_mf_direct(timeline, monkeypatch, ready, fault):
    t = timeline
    t.reset('initial', _IDLE, _VACANT)
    assert t.checker.epoch == 1
    offer = Offer.local('api-direct', _BLOCK, **_FIELDS)
    if fault:
        original = oracle_path.predict_edge

        def wrong_edge(state, plan):
            correct = original(state, plan)
            if fault == 'same-edge-F':
                return replace(correct, f=True)
            return replace(correct, after=state)

        with monkeypatch.context() as patch:
            patch.setattr(oracle_path, 'predict_edge', wrong_edge)
            same_edge = fault == 'same-edge-F'
            _rejected_at(
                t,
                lambda: _first(t, 'N', offer, _LOW, ready),
                'N:N-' if same_edge else 'N:N+',
                'O-FIFO actual A/F' if same_edge else 'O-FIFO ready/valid',
                None,
            )
        return

    initial = _first(t, 'N', offer, _LOW, ready)
    assert initial.previous_uid is None
    assert t.checker.history.slot.identity == (1, offer.uid)
    assert t.checker.ledger[offer.uid].consumed == []
    terminal = _deliver_direct(
        t, 'N', offer.uid, _LOW, _HIGH, epoch=1, sequence=1)
    tick = t.tick
    assert t.checker.finish(min_accepted=1) == (terminal,)
    assert t.tick == tick and len(t.checker.edges) == 5


def _fill(t, waiting):
    """Fixed MF-FULL prefix: accept T0, then T1..T<waiting>, no F."""
    low, _ = _small_beats(0)
    _first(t, 'accept-T0', _offer(0), low, False)
    for i in range(1, waiting + 1):
        t.edge(f'accept-T{i}', DrivePlan(_offer(i)), _q_pins(i - 1, low),
               _q_pins(i, low), (1, 0))
    assert t.checker.history.q == waiting


@pytest.mark.parametrize(('waiting', 'fault'), [
    (16, None), (15, None), (16, 'borrow-ready'), (15, 'replace-head'),
], ids=['full', 'nonfull', 'borrow-ready', 'replace-head'])
def test_mf_full(timeline, monkeypatch, waiting, fault):
    t, full = timeline, waiting == 16
    _fill(t, waiting)
    low0, high0 = _small_beats(0)
    t.edge('T0-low', _SERVICE, _q_pins(waiting, low0),
           _q_pins(waiting, high0), (0, 1))
    t.edge('H', _SERVICE, _q_pins(waiting, high0), _q_pins(waiting), (0, 1))
    assert t.checker.history.slot is None
    offer = _offer(17)
    plan = DrivePlan(offer, True)
    low1, high1 = _small_beats(1)

    def load_old_head():
        return t.edge(
            'H+1', plan, _q_pins(waiting), _q_pins(15, low1), (not full, 0))

    if fault:
        original = oracle_path.predict_edge

        def wrong_load(state, edge_plan):
            correct = original(state, edge_plan)
            if fault == 'borrow-ready':
                return replace(correct, a=True)
            slot = replace(correct.after.slot, accepted=edge_plan.ingress)
            return replace(correct, after=replace(correct.after, slot=slot))

        with monkeypatch.context() as patch:
            patch.setattr(oracle_path, 'predict_edge', wrong_load)
            if fault == 'borrow-ready':
                _rejected_at(
                    t, load_old_head, 'H+1:N-', 'O-FIFO actual A/F', None)
            else:
                _rejected_at(
                    t, load_old_head, 'H+1:N+', 'O-FMT DAT',
                    (0, 'T17', 0), field='dbID')
        return

    loaded = load_old_head()
    assert loaded.history.q == waiting
    assert (t.checker.history.q, t.checker.history.slot.identity,
            t.checker.history.slot.position) == (15, (0, 'T1'), 0)
    assert (t.checker.offered is not None) == full
    queued = 16 if full else 15
    edge = t.edge(
        'H+2', plan if full else _SERVICE, _q_pins(15, low1),
        _q_pins(queued, high1), (full, 1))
    assert edge.previous_uid == 'T1'
    assert (edge.before.dat.dbID, edge.before.dat.data,
            edge.before.dat.txnID) == (1, 2, 0xB19)
    assert t.checker.transaction('T17').accepted.key == (
        'H+2:N-' if full else 'H+1:N-')
    t.edge('T1-high', _SERVICE, _q_pins(queued, high1),
           _q_pins(queued), (0, 1))

    tail = (*range(2, waiting + 1), 17)
    for q, i in zip(range(queued, 0, -1), tail, strict=True):
        low, high = _small_beats(i)
        t.edge(f'load-T{i}', _SERVICE, _q_pins(q),
               _q_pins(q - 1, low), (0, 0))
        a = t.edge(f'T{i}-low', _SERVICE, _q_pins(q - 1, low),
                   _q_pins(q - 1, high), (0, 1))
        b = t.edge(f'T{i}-high', _SERVICE, _q_pins(q - 1, high),
                   _q_pins(q - 1), (0, 1))
        assert a.previous_uid == b.previous_uid == f'T{i}'
    t.quiet('drained')
    terminals = t.checker.finish(min_accepted=waiting + 2)
    assert [(term.uid, term.consumed, term.cancelled) for term in terminals] == [
        (f'T{i}', (0, 2), ()) for i in (0, 1, *tail)
    ]


# MF-MASK: R-TXDAT-HEADER/DATA, fixed 32-byte-lane outcomes for one block.
@pytest.mark.parametrize(('opcode', 'resp', 'be', 'lo', 'hi', 'fault'), [
    (0x12, 0, 0xffffffff, (1, 0xfffffffe), (1 << 255, 0x7fffffff), None),
    (0x02, 0, 0, (0, 0xffffffff), (0, 0xffffffff), None),
    (0x02, 1, 0xffffffff, (1, 0xfffffffe), (1 << 255, 0x7fffffff), None),
    (0x12, 0, 0xffffffff, (1, 0xfffffffe), (1 << 255, 0x7fffffff), 'narrow'),
    (0x02, 1, 0xffffffff, (1, 0xfffffffe), (1 << 255, 0x7fffffff),
     'ignore-resp'),
    (0x02, 0, 0, (0, 0xffffffff), (0, 0xffffffff), 'pre-mask-low'),
    (0x02, 0, 0, (0, 0xffffffff), (0, 0xffffffff), 'pre-mask-high'),
], ids=['alias', 'masked', 'resp-control', 'narrow-opcode', 'ignore-resp',
        'pre-mask-lane0', 'pre-mask-lane31'])
def test_mf_mask(timeline, monkeypatch, opcode, resp, be, lo, hi, fault):
    t = timeline
    t.reset('initial', _IDLE, _VACANT)
    offer = Offer.local(
        'mask', _BLOCK,
        **dict(_FIELDS, chiOpcode=opcode, resp=resp, corrupt=1))
    low = replace(_LOW, opcode=2, resp=resp, respErr=2, poison=15,
                  be=be, data=lo[0], dataCheck=lo[1])
    high = replace(low, dataID=2, data=hi[0], dataCheck=hi[1])
    if not fault:
        _first(t, 'N', offer, low, True)
        terminal = _deliver_direct(
            t, 'N', offer.uid, low, high, epoch=1, sequence=1)
        assert t.checker.finish(min_accepted=1) == (terminal,)
        return

    original = oracle_path.format_beat
    bad_high = fault == 'pre-mask-high'
    if bad_high:
        _first(t, 'N', offer, low, True)

    def wrong_format(ingress, pos):
        result = original(ingress, pos)
        if fault in ('narrow', 'ignore-resp'):
            return replace(result, be=0, data=0, dataCheck=0xffffffff)
        if pos == (2 if bad_high else 0):
            return replace(
                result, dataCheck=0x7fffffff if bad_high else 0xfffffffe)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(oracle_path, 'format_beat', wrong_format)
        if bad_high:
            _rejected_at(
                t,
                lambda: t.edge(
                    'N-low', _SERVICE, Pins(dat=low), Pins(dat=high), (0, 1)),
                'N-low:N+', 'O-FMT DAT', (1, 'mask', 2), field='dataCheck')
        else:
            _rejected_at(
                t,
                lambda: _first(t, 'N', offer, low, True),
                'N:N+', 'O-FMT DAT', (1, 'mask', 0),
                field='dataCheck' if fault == 'pre-mask-low' else 'be')


@pytest.mark.parametrize('fault', [None, 'foldback'], ids=['ordinary-sum', 'reject-foldback'])
def test_mf_hint_four_way(timeline, monkeypatch, fault):
    t = timeline
    _fill(t, 13)
    c = t.checker
    before = c.state
    edge_count = len(c.edges)
    low0, _ = _small_beats(0)
    if fault == 'foldback':
        def historical_foldback(q, lanes):
            matches = sum(
                lane.valid and lane.code in codes
                for lane, codes in zip(lanes, _LANE_MATCH_CODES, strict=True)
            )
            total = q + (0, 1, 2, 3, 0)[matches]
            return total >= 14, total >= 16

        monkeypatch.setattr(oracle_path, 'hints', historical_foldback)

    for i, (status, expected_hints) in enumerate(
            ((_THREE, (True, True)), (_FOUR, (True, True)))):
        plan = DrivePlan(status=status)
        sample = Pins(dat=low0, hints=expected_hints).sample(
            f'Q13-comb-{i}', plan)
        if fault == 'foldback' and i == 1:
            _rejected_at(
                t, lambda: c.observe(sample, plan), sample.key,
                'O-HINT hints', None)
            return
        c.validate_plan(plan)
        c.observe(sample, plan)
        assert (sample.key, 'O-HINT hints', None, True) in c.comparisons
        assert (sample.key, 'O-FMT DAT', (0, 'T0', 0), True) in c.comparisons
        assert c.state is before and len(c.edges) == edge_count
    assert c.accepted_count == 14 and list(c.outstanding) == [
        f'T{i}' for i in range(14)]
    assert not c.terminals and all(
        not debt.consumed for debt in c.outstanding.values())


@pytest.mark.parametrize('fault', [None, 'ignore-valid'], ids=['valid-gated', 'reject-ignore-valid'])
def test_mf_hint_valid_gating(timeline, monkeypatch, fault):
    t = timeline
    _fill(t, 10)
    c = t.checker
    before = c.state
    edge_count = len(c.edges)
    low0, _ = _small_beats(0)
    if fault == 'ignore-valid':
        def ignore_valid(q, lanes):
            matches = sum(
                lane.code in codes
                for lane, codes in zip(lanes, _LANE_MATCH_CODES, strict=True)
            )
            total = q + matches
            return total >= 14, total >= 16

        monkeypatch.setattr(oracle_path, 'hints', ignore_valid)

    for i, (status, expected_hints) in enumerate(
            ((_THREE, (False, False)), (_FOUR, (True, False)))):
        plan = DrivePlan(status=status)
        sample = Pins(dat=low0, hints=expected_hints).sample(
            f'Q10-comb-{i}', plan)
        if fault == 'ignore-valid' and i == 0:
            _rejected_at(
                t, lambda: c.observe(sample, plan), sample.key,
                'O-HINT hints', None)
            return
        c.validate_plan(plan)
        c.observe(sample, plan)
        assert (sample.key, 'O-HINT hints', None, True) in c.comparisons
        assert (sample.key, 'O-FMT DAT', (0, 'T0', 0), True) in c.comparisons
        assert c.state is before and len(c.edges) == edge_count


def test_mf_wrong_dat_identity(timeline):
    t = timeline
    t.reset('initial', _IDLE, _VACANT)
    offer = Offer.local('identity', _BLOCK, **_FIELDS)
    wrong = replace(_LOW, dbID=0x999)
    _rejected_at(
        t, lambda: _first(t, 'N', offer, wrong, True),
        'N:N+', 'O-FMT DAT', (1, 'identity', 0), field='dbID')


@pytest.mark.parametrize('mode', ['missing', 'duplicate'])
def test_mf_missing_or_duplicate_response(timeline, mode):
    t = timeline
    t.reset('initial', _IDLE, _VACANT)
    offer = Offer.local('response', _BLOCK, **_FIELDS)
    _first(t, 'N', offer, _LOW, True)
    t.edge('low', _SERVICE, Pins(dat=_LOW), Pins(dat=_HIGH), (0, 1))
    if mode == 'missing':
        _rejected_at(
            t,
            lambda: t.edge('missing', _SERVICE, _VACANT, _VACANT, (0, 0)),
            'missing:N-', 'O-FIFO actual A/F', (1, 'response'))
    else:
        t.edge('high', _SERVICE, Pins(dat=_HIGH), _VACANT, (0, 1))
        _rejected_at(
            t,
            lambda: t.edge(
                'duplicate', _SERVICE, Pins(dat=_HIGH), _VACANT, (0, 1)),
            'duplicate:N-', 'O-FIFO actual A/F', None)


def _reset_terms(c, key):
    """Compare literal MF-RESET terminal classes, including their evidence keys."""
    expected = {
        f'T{i}': Terminal(
            1, f'T{i}', key, f'accept-T{i}:N-',
            (0,) if i == 0 else (),
            (2,) if i == 0 else (0, 2),
            reset_at=key,
        )
        for i in range(17)
    }
    expected['T17'] = Terminal(
        1, 'T17', key, None, (), (), withdrawn=True, reset_at=key)
    c.scoreboard.check(
        expected={uid: asdict(term) for uid, term in expected.items()},
        actual={uid: asdict(term) for uid, term in c.terminals.items()},
    )
    return expected


@pytest.mark.parametrize('mode', ['pause', 'reset', 'cancel-consumed'])
def test_mf_reset(timeline, monkeypatch, mode):
    t, c = timeline, timeline.checker
    t.reset('initial', _IDLE, _VACANT)
    _fill(t, 16)
    low0, high0 = _small_beats(0)
    offer = _offer(17)
    held = DrivePlan(offer)
    t.edge('partial', DrivePlan(offer, True), _q_pins(16, low0),
           _q_pins(16, high0), (0, 1))
    t.edge('held', held, _q_pins(16, high0), _q_pins(16, high0), (0, 0))
    assert c.epoch == 1 and c.offered == offer.ingress
    if mode == 'pause':
        t.edge('paused', held, _q_pins(16, high0), _q_pins(16, high0), (0, 0))
        assert (c.epoch, c.history.q, c.history.slot.identity,
                c.history.slot.position) == (1, 16, (1, 'T0'), 2)
        assert c.ledger['T0'].consumed == [(0, 'partial:N-')]
        assert c.ledger['T17'].accepted_at is None and not c.terminals
        return

    if mode == 'cancel-consumed':
        pending = oracle_path.Obligation.pending.fget
        with monkeypatch.context() as patch:
            patch.setattr(
                oracle_path.Obligation, 'pending',
                property(lambda debt: (0, 2)
                         if debt.uid == 'T0' else pending(debt)),
            )
            key, _ = t.reset(
                'partial-reset', held, _q_pins(16, high0), _THREE)
        with pytest.raises(AssertionError) as exc:
            _reset_terms(c, key)
        assert type(exc.value).__module__.startswith('toffee.')
        assert 'T0' in str(exc.value) and 'cancelled' in str(exc.value)
        assert c.terminals['T0'].consumed == (0,)
        assert c.terminals['T0'].cancelled == (0, 2)
        return

    key, high = t.reset(
        'partial-reset', held, _q_pins(16, high0), _THREE)
    assert (key, 'O-RST/O-HINT hints', None, True) in c.comparisons
    assert (key, 'O-FIFO ready/valid', None, True) in c.comparisons
    assert (c.epoch, c.history.q, c.history.slot, c.offered) == (
        2, 0, None, None)
    assert not c.outstanding
    old = _reset_terms(c, key)
    t.edge('reset-high-edge', high, _VACANT, _VACANT, (0, 0))
    assert c.epoch == 2 and c.terminals == old
    for i in range(2):
        t.edge(f'release-{i}', DrivePlan(ready=True, status=_THREE),
               _VACANT, _VACANT, (0, 0))
    fresh = Offer.local('T-new', _BLOCK, **_FIELDS)
    assert c.transaction('T0').deliveries[0].dat.txnID == 0xB19
    _first(t, 'new', fresh, _LOW, True)
    terminal = _deliver_direct(
        t, 'new', fresh.uid, _LOW, _HIGH, epoch=2, sequence=18)
    assert c.finish(min_accepted=18) == (*old.values(), terminal)
    assert c.transaction('T0').terminal == old['T0']
