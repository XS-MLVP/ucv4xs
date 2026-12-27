"""Native TXDAT format, corruption, byte-parity, and field-isolation scenarios."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.txdat.coverage import PAIR_FIELDS, PairSide
from suites.cache.l2.testbenches.txdat.env.bundle import TASK_WIDTHS
from suites.cache.l2.testbenches.txdat.env.transactions import LOCAL_REQUIRED_FIELDS
from .txdat_vectors import (
    beat,
    check_edge,
    drain_checked,
    serve_first,
    vector,
)


_ALL = 0xFFFFFFFF
# Odd bytes are low lane 0 and high lane 31; the remaining selected bytes
# have even popcount so the expected check word is a fixed independent answer.
_LO = 0x01 | (0xFF << 16) | (0x03 << 48)
_HI = (0x80 << 248) | (0x03 << 24) | (0xFF << 96)
_MIXED = _LO | (_HI << 256)
_MASKED = (0, 0, _ALL)
_MIXED_EXPECTED = ((_ALL, _LO, 0xFFFFFFFE), (_ALL, _HI, 0x7FFFFFFF))
_DATA_TRANSITION_BITS = sum(1 << bit for bit in (9, 10, 11, 12, 13, 26, 28, 30, 60))


async def _format_sample(txdat_env, item, path, *, sequence, epoch=1, blocker=None):
    start = len(txdat_env.checker.edges)
    if path == 'stored':
        assert blocker is not None
        load = await txdat_env.cycle(blocker)
        check_edge(load, (True, False), after=beat(blocker), offer=blocker,
                   out_ready=False)
        accept = await txdat_env.cycle(item)
        check_edge(accept, (True, False), before=beat(blocker),
                   after=beat(blocker), offer=item, out_ready=False)
        assert txdat_env.transaction(item.uid).first_presentation is None
        await serve_first(txdat_env, blocker)
        first = await txdat_env.cycle(ready=True)
        check_edge(first, (False, False), after=beat(item))
        items = (blocker, item)
    else:
        first = accept = await txdat_env.cycle(item, ready=True)
        check_edge(first, (True, False), after=beat(item), offer=item)
        items = (item,)
    trace = txdat_env.transaction(item.uid)
    assert trace.accepted is accept.before
    assert trace.first_presentation is first.after
    low, high = await serve_first(txdat_env, item)
    assert (low.tick, high.tick) == (first.tick + 2, first.tick + 4)
    await drain_checked(txdat_env, items, start=start, seq_start=sequence,
                        epoch=epoch, pending=0)
    return ((first.after.dat, low.before.dat),
            (low.after.dat, high.before.dat))


def _check_bytes(positions, expected, *, label):
    for pos, samples, want in zip((0, 2), positions, expected, strict=True):
        for dat in samples:
            assert (dat.dataID, dat.be, dat.data, dat.dataCheck) == (pos, *want), (label, pos)


def _data_check(half):
    return sum(1 << lane for lane, byte in enumerate(half.to_bytes(32, 'little'))
               if byte.bit_count() % 2 == 0)


@pytest.mark.scenario("SC-TXDAT-HEADER")
async def test_required_header_bits_toggle_through_queue(txdat_env):
    """Complementary IDs and full opcodes exercise every retained header bit."""
    cells = ((0x000, 0x00), (0xFFF, 0x0B), (0x000, 0x02), (0xFFF, 0x00))
    async with txdat_env:
        await txdat_env.reset()
        for i, (txn, opcode) in enumerate(cells):
            item = vector(i, prefix=f'bit-item-{i}-', block=_MIXED, txnID=txn,
                          chiOpcode=opcode, resp=1)
            blocker = vector(i, prefix=f'bit-blocker-{i}-', block=0,
                             txnID=txn ^ 0xFFF, chiOpcode=txn & 0x7F, resp=1)
            positions = await _format_sample(
                txdat_env, item, 'stored', blocker=blocker, sequence=1 + 2 * i)
            for pair in positions:
                for dat in pair:
                    assert (dat.txnID, dat.opcode) == (txn, opcode & 0xF), (i, opcode)


@pytest.mark.scenario("SC-TXDAT-DATA")
async def test_required_data_bits_toggle_through_queue(txdat_env):
    """Set and clear retained data bits through the stored queue and DAT output."""
    blocks = (_DATA_TRANSITION_BITS, 0)
    async with txdat_env:
        await txdat_env.reset()
        for i, block in enumerate(blocks):
            item = vector(i, prefix=f'data-bit-item-{i}-', block=block,
                          chiOpcode=3, resp=1)
            blocker = vector(i, prefix=f'data-bit-blocker-{i}-', block=0,
                             chiOpcode=3, resp=1)
            positions = await _format_sample(
                txdat_env, item, 'stored', blocker=blocker, sequence=1 + 2 * i)
            expected = (
                (_ALL, block, _data_check(block)),
                (_ALL, 0, _ALL),
            )
            _check_bytes(positions, expected, label=('data-bits', i))


@pytest.mark.scenario("SC-TXDAT-HEADER")
@pytest.mark.parametrize("path", ["direct", "stored"])
async def test_header_maps_accepted_fields_by_path(txdat_env, path):
    """Direct and stored paths preserve headers and full-width mask aliases."""
    async with txdat_env:
        await txdat_env.reset()
        for i, (op, resp, masked) in enumerate(((2, 0, True), (0x12, 0, False),
                                                (7, 1, True), (0x17, 1, False))):
            off = 16 * i + (9, 3, 12, 6)[i]
            fwd, tag = (0, 7, 0, 7)[i], i % 2
            item = vector(i, block=_MIXED, off=off, fwdState=fwd,
                          traceTag=tag, chiOpcode=op, opcode=0xD, resp=resp,
                          homeNID=0x435 + i)
            positions = await _format_sample(
                txdat_env, item, path,
                blocker=vector(i, prefix='blocker-'),
                sequence=1 + i * (2 if path == 'stored' else 1),
            )
            _check_bytes(positions,
                         (_MASKED, _MASKED) if masked else _MIXED_EXPECTED,
                         label=(path, op, resp))
            for pair in positions:
                for dat in pair:
                    assert (dat.tgtID, dat.txnID, dat.homeNID, dat.dbID,
                            dat.resp, dat.traceTag, dat.opcode, dat.ccID,
                            dat.dataSource) == (
                        0x420 + i, 0xB19, 0x435 + i, 0x810 + i, resp, tag,
                        op % 16, i, fwd)


@pytest.mark.scenario("SC-TXDAT-HEADER")
@pytest.mark.parametrize("path", ["direct", "stored"])
async def test_header_id_bit_boundaries(txdat_env, path):
    """High ID bits and swapped half markers catch cross-UID field pairing."""
    cells = (
        ((0x423, 0x919, 0x435, 0x031), _MIXED, _MIXED_EXPECTED),
        ((0x5A3, 0xD39, 0x4B5, 0x7F1), _HI | (_LO << 256),
         _MIXED_EXPECTED[::-1]),
    )
    async with txdat_env:
        await txdat_env.reset()
        for i, cell in enumerate((0, 1, 0)):
            ids, block, expected_bytes = cells[cell]
            tgt, txn, home, db = ids
            item = vector(i, prefix='id-', block=block, tgtID=tgt, txnID=txn,
                          homeNID=home, dbID=db, chiOpcode=0x03, resp=1)
            positions = await _format_sample(
                txdat_env, item, path,
                sequence=1 + i * (2 if path == 'stored' else 1),
                blocker=vector(i, prefix='id-blocker-'),
            )
            label = (path, i, ids)
            _check_bytes(positions, expected_bytes, label=label)
            for samples in positions:
                for dat in samples:
                    assert (dat.tgtID, dat.txnID, dat.homeNID, dat.dbID) == ids, label


@pytest.mark.scenario("SC-TXDAT-DAMAGE")
@pytest.mark.parametrize("corrupt", [0, 1], ids=["clean", "corrupt"])
@pytest.mark.parametrize("opcode", [0x07, 0x03], ids=["masked", "unmasked"])
async def test_damage_independent_of_byte_mask(txdat_env, opcode, corrupt):
    """corrupt changes error encoding only; mask and beat count stay independent."""
    async with txdat_env:
        await txdat_env.reset()
        item = vector(0, block=_MIXED, chiOpcode=opcode, resp=1,
                      corrupt=corrupt)
        positions = await _format_sample(txdat_env, item, 'direct', sequence=1)
        _check_bytes(
            positions,
            (_MASKED, _MASKED) if opcode == 7 else _MIXED_EXPECTED,
            label=(opcode, corrupt),
        )
        for pair in positions:
            for dat in pair:
                assert (dat.resp, dat.respErr, dat.poison) == (
                    (1, 0, 0), (1, 2, 15))[corrupt]


@pytest.mark.scenario("SC-TXDAT-DATA")
@pytest.mark.parametrize("path", ["direct", "stored"])
async def test_data_mask_uses_full_opcode_and_resp(txdat_env, path):
    """All opcode/resp mask cells use full-width predicate and exact parity."""
    aliases = ((2, 0, True), (0x12, 0, False), (7, 1, True), (0x17, 1, False))
    cells = aliases if path == 'stored' else aliases + (
        (2, 1, False), (2, 7, False), (7, 0, True), (7, 7, True), (3, 0, False))
    async with txdat_env:
        await txdat_env.reset()
        for i, (op, resp, masked) in enumerate(cells):
            item = vector(i, block=_MIXED, chiOpcode=op, resp=resp)
            positions = await _format_sample(
                txdat_env, item, path,
                blocker=vector(i, prefix='blocker-'),
                sequence=1 + i * (2 if path == 'stored' else 1),
            )
            _check_bytes(positions,
                         (_MASKED, _MASKED) if masked else _MIXED_EXPECTED,
                         label=(path, op, resp))
            for pair in positions:
                for dat in pair:
                    assert (dat.opcode, dat.resp) == (op % 16, resp)


@pytest.mark.scenario("SC-TXDAT-DATA")
@pytest.mark.parametrize("pattern", ["zero", "all-ones"])
async def test_uniform_data_keeps_all_bytes_enabled(txdat_env, pattern):
    """Unmasked all-zero and all-one halves retain BE and odd-total check."""
    half = 0 if pattern == 'zero' else (1 << 256) - 1
    async with txdat_env:
        await txdat_env.reset()
        item = vector(0, block=half | (half << 256), resp=0)
        positions = await _format_sample(txdat_env, item, 'direct', sequence=1)
        _check_bytes(positions, ((_ALL, half, _ALL),) * 2, label=pattern)


@pytest.mark.scenario("SC-TXDAT-DATA")
@pytest.mark.parametrize("position", [0, 2], ids=["low-lanes", "high-lanes"])
async def test_single_bit_byte_indexes_one_check_lane(txdat_env, position):
    """Each of 32 byte lanes clears exactly its corresponding check bit."""
    async with txdat_env:
        await txdat_env.reset()
        for lane in range(32):
            bit = 1 << (8 * lane + lane % 8)
            item = vector(lane, block=bit << (256 if position == 2 else 0),
                          resp=0)
            positions = await _format_sample(txdat_env, item, 'direct',
                                             sequence=lane + 1)
            zero, single = (_ALL, 0, _ALL), (_ALL, bit, _ALL ^ (1 << lane))
            _check_bytes(
                positions,
                (single, zero) if position == 0 else (zero, single),
                label=(position, lane),
            )


@pytest.mark.scenario("SC-TXDAT-UNUSED")
@pytest.mark.parametrize("path", ["direct", "stored"])
async def test_single_field_perturbation_pairs(txdat_env, path):
    """All 88 unretained fields plus off[3:0] are paired; traceTag is control."""
    unread = set(TASK_WIDTHS) - LOCAL_REQUIRED_FIELDS
    assert len(unread) == 88 and len(PAIR_FIELDS) == 90
    assert set(PAIR_FIELDS) == unread | {'off[3:0]', 'traceTag'}
    stored = path == 'stored'
    sequence, epoch = 1, 1
    async with txdat_env:
        await txdat_env.reset()
        await drain_checked(txdat_env, (), pending=0)
        for field in PAIR_FIELDS:
            name = 'off' if field == 'off[3:0]' else field
            lo, hi = (0x20, 0x2F) if name == 'off' else (
                0, (1 << TASK_WIDTHS[name]) - 1)
            label = (path, field)
            legs = []
            for side, value in enumerate((lo, hi)):
                prefix = f'{field}:{side}:'
                item = vector(0, prefix=prefix + 'target-', block=_MIXED,
                              **({'traceTag': 0} | {name: value}))
                blocker = vector(1, prefix=prefix + 'blocker-') if stored else None
                epoch += 1
                legs.append(await _pair_leg(txdat_env, item, path, sequence, epoch,
                                            blocker))
                sequence += 2 if stored else 1
            left, right = legs
            _compare_pair(left, right, name, lo, hi, label)
            links = txdat_env.checker.coverage.sample_pair(left, right)
            assert len(links) == 1 and links[0].point == 'unread_pair_path', label
            assert links[0].obligations == tuple(
                (leg.terminal.epoch, leg.terminal.uid) for leg in legs), label
            txdat_env.checker.links.extend(links)


async def _pair_leg(txdat_env, item, path, sequence, epoch, blocker):
    checker = txdat_env.checker
    start, first_obs = len(checker.edges), len(checker.observations)
    tick = txdat_env.clock.GetHalfTick()
    await txdat_env.reset()
    assert txdat_env.clock.GetHalfTick() == tick
    await _format_sample(txdat_env, item, path, sequence=sequence, epoch=epoch,
                         blocker=blocker)
    edges = checker.edges[start:]
    stored = path == 'stored'
    schedule = (
        [(True, False), (True, False), (False, True), (False, True), (False, False)]
        if stored else [(True, False)]
    ) + [(False, True)] * 2 + [(False, False)] * 2
    assert [(edge.a, edge.f) for edge in edges] == schedule
    assert [edge.tick - tick for edge in edges] == list(
        range(2, 2 * len(edges) + 1, 2))
    trace = txdat_env.transaction(item.uid)
    first, low, high = edges[-5:-2]
    assert trace.first_presentation is first.after
    assert low.previous_uid == high.previous_uid == item.uid
    assert trace.deliveries == (low.before, high.before)
    snapshots = tuple(checker.observations.values())[first_obs:]
    index = {snapshot.key: i for i, snapshot in enumerate(snapshots)}
    selected = (first.after, low.before, low.after, high.before)
    return PairSide(snapshots, index[trace.accepted.key],
                    tuple(index[sample.key] for sample in selected), stored,
                    trace.terminal)


def _compare_pair(left, right, name, lo, hi, label):
    assert left.acceptance_index == right.acceptance_index, label
    assert left.presented_indices == right.presented_indices, label
    assert len(left.presented_indices) == 4, label
    a, b = (leg.snapshots[leg.acceptance_index].ingress for leg in (left, right))
    raw_a, raw_b = dict(a.task), dict(b.task)
    assert (raw_a[name], raw_b[name]) == (lo, hi), label
    assert raw_b == raw_a | {name: hi}
    assert a.data == b.data == _MIXED, label
    for i, (x, y) in enumerate(zip(left.snapshots, right.snapshots, strict=True)):
        where = (*label, i, x.key, y.key)
        assert x.key.rsplit(':', 1)[-1] == y.key.rsplit(':', 1)[-1], where
        assert (x.reset, x.status, x.in_valid, x.in_ready, x.out_ready,
                x.out_valid, x.hints) == (
            y.reset, y.status, y.in_valid, y.in_ready, y.out_ready,
            y.out_valid, y.hints), where
        assert x.ingress.data == y.ingress.data, where
        is_target = x.ingress.uid == a.uid
        assert is_target == (y.ingress.uid == b.uid), where
        assert dict(y.ingress.task) == (
            dict(x.ingress.task) | ({name: hi} if is_target else {})), where
        if name == 'traceTag' and i in left.presented_indices:
            assert x.dat.traceTag == 0
            assert y.dat == replace(x.dat, traceTag=1), where
        else:
            assert x.dat == y.dat, where
