"""TXDAT format contracts; all vectors are local known-bit samples.

Use the registered txdat_env from reset, zero status and Offer.local with all ten
retained fields. For stored samples accept a distinct blocker first and
accept the test UID while its low beat is held, then serve in order. Direct
samples start with empty slot/Q. Observe actual N-/N+ and both F; compare
all 15 valid fields and control/hints via the existing checker and the
specified fixed controls. O-* and P-* below are from the verification spec
and the provided RTL2Spec; ``inferred`` is not protocol confirmation.
Expected comes from the input plan and byte/field tables, not DUT readback.
Unless further constrained, finish with two F per accepted UID (including
any blocker), 3*U service-edge drain bound, and two quiet service edges.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.txdat.coverage import PAIR_FIELDS, PairSide
from suites.cache.l2.testbenches.txdat.env.bundle import TASK_WIDTHS
from suites.cache.l2.testbenches.txdat.transactions import LOCAL_REQUIRED_FIELDS
from suites.cache.l2.testbenches.txdat.tests.txdat_vectors import beat, check_edge, drain_checked, serve_first, vector


_ALL = 0xFFFFFFFF
# Little-endian byte coordinates from the CK-DATA fixed sample. The extra
# 0x03/0xff bytes have even popcount; low lane 0 and high lane 31 are odd.
_LO = 0x01 | (0xFF << 16) | (0x03 << 48)
_HI = (0x80 << 248) | (0x03 << 24) | (0xFF << 96)
_MIXED = _LO | (_HI << 256)
_MASKED = (0, 0, _ALL)
_MIXED_EXPECTED = ((_ALL, _LO, 0xFFFFFFFE), (_ALL, _HI, 0x7FFFFFFF))


async def _format_sample(txdat_env, item, path, *, sequence, epoch=1, blocker=None):
    start = len(txdat_env.evidence.edges)
    if path == 'stored':
        assert blocker is not None
        load = await txdat_env.cycle(blocker)
        check_edge(load, (True, False), after=beat(blocker), offer=blocker, out_ready=False)
        accept = await txdat_env.cycle(item)
        check_edge(accept, (True, False), before=beat(blocker), after=beat(blocker),
                   offer=item, out_ready=False)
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
    assert trace.accepted is accept.before and trace.first_presentation is first.after
    low, high = await serve_first(txdat_env, item)
    assert (low.tick, high.tick) == (first.tick + 2, first.tick + 4)
    await drain_checked(txdat_env, items, start=start, seq_start=sequence, epoch=epoch, pending=0)
    # Each result: first presentation of that position, and actual N− F.
    return ((first.after.dat, low.before.dat), (low.after.dat, high.before.dat))


def _check_bytes(positions, expected, *, label):
    for pos, samples, want in zip((0, 2), positions, expected, strict=True):
        for dat in samples:
            assert (dat.dataID, dat.be, dat.data, dat.dataCheck) == (pos, *want), (label, pos)


@pytest.mark.scenario("SC-TXDAT-HEADER")
@pytest.mark.parametrize("path", ["direct", "stored"])
async def test_header_maps_accepted_fields_by_path(txdat_env, path):
    """CK-HEADER; O-FMT/O-FIFO (P-HEADER/DATA/LOAD/BEAT, inferred).

    On each selected path, use off[5:4]=0..3 with dissimilar low bits,
    fwdState=0/7 and traceTag=0/1, and assert the high bit in each of tgtID,
    txnID, homeNID and dbID in the field suite. Make ordinary opcode differ
    from chiOpcode; compare 0x02 vs 0x12 at resp=0 and 0x07 vs 0x17 at resp=1
    with the same distinctly marked 64 B. N+ presentation and both actual
    F must map the accepted six direct fields, ccID=off[5:4], zero-extended
    dataSource, and opcode=chiOpcode[3:0]; narrow aliases keep the same
    opcode but give different BE/data. Compare the entire DAT, not just
    header, to catch a waiting header substitution, off/dataID confusion
    or truncating before masking. Complete both F per sample and blocker
    under the bounded drain and quiet-tail contract; aliases are local only.
    """
    async with txdat_env:
        await txdat_env.reset()
        for i, (op, resp, masked) in enumerate(((2, 0, True), (0x12, 0, False),
                                                (7, 1, True), (0x17, 1, False))):
            off = 16*i + (9, 3, 12, 6)[i]
            fwd, tag = (0, 7, 0, 7)[i], i % 2
            item = vector(i, block=_MIXED, off=off, fwdState=fwd, traceTag=tag,
                          chiOpcode=op, opcode=0xD, resp=resp, homeNID=0x435+i)
            positions = await _format_sample(txdat_env, item, path, blocker=vector(i, prefix='blocker-'),
                                             sequence=1 + i*(2 if path == 'stored' else 1))
            _check_bytes(positions, (_MASKED, _MASKED) if masked else _MIXED_EXPECTED,
                         label=(path, op, resp))
            for pair in positions:
                for dat in pair:
                    assert (dat.tgtID, dat.txnID, dat.homeNID, dat.dbID, dat.resp, dat.traceTag,
                            dat.opcode, dat.ccID, dat.dataSource) == (
                                0x420+i, 0xB19, 0x435+i, 0x810+i, resp, tag, op % 16, i, fwd)


@pytest.mark.scenario("SC-TXDAT-HEADER")
@pytest.mark.parametrize("path", ["direct", "stored"])
async def test_header_id_bit_boundaries(txdat_env, path):
    """P-HEADER: copy each accepted ID, including bits skipped by small ID pools.

    A/B/A uses the established unmasked 0x03/resp=1 class. The alternate
    vector differs in each ID family; its swapped halves catch a header
    from one UID paired with the data of another. The stored leg must not
    replace the held blocker, and may present the target only on load.
    This checks local ID transport, not CHI ownership or allocation rules.
    """
    cells = (
        ((0x423, 0x919, 0x435, 0x031), _MIXED, _MIXED_EXPECTED),
        ((0x5A3, 0xD39, 0x4B5, 0x7F1), _HI | (_LO << 256), _MIXED_EXPECTED[::-1]),
    )
    async with txdat_env:
        await txdat_env.reset()
        for i, cell in enumerate((0, 1, 0)):
            ids, block, expected_bytes = cells[cell]
            tgt, txn, home, db = ids
            item = vector(i, prefix='id-', block=block, tgtID=tgt, txnID=txn,
                          homeNID=home, dbID=db, chiOpcode=0x03, resp=1)
            positions = await _format_sample(
                txdat_env, item, path, sequence=1 + i * (2 if path == 'stored' else 1),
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
    """CK-DAMAGE; O-FMT/O-FIFO (P-HEADER/DATA/BEAT, inferred).

    One empty-path request with resp=1, distinguishable low/high data and
    a nonzero odd byte in each half; serve continuously. On N+ presentation
    and the N- of each real F compare resp=1, (respErr,poison)=(0,0) or
    (2,15) by corrupt, while mask is solely the selected opcode. Masked
    beats have BE/data=0 and all-one check; unmasked retain all bytes and
    use the odd-total check. The four cells separate mask-vs-damage gating,
    swapped error encoding and poison set for only one position. Require
    one A and two consecutive checked F (0 then 2), no cancel/replay or
    additional event, then the quiet tail. No system error semantics.
    """
    async with txdat_env:
        await txdat_env.reset()
        item = vector(0, block=_MIXED, chiOpcode=opcode, resp=1, corrupt=corrupt)
        positions = await _format_sample(txdat_env, item, 'direct', sequence=1)
        _check_bytes(positions, (_MASKED, _MASKED) if opcode == 7 else _MIXED_EXPECTED,
                     label=(opcode, corrupt))
        for pair in positions:
            for dat in pair:
                assert (dat.resp, dat.respErr, dat.poison) == ((1, 0, 0), (1, 2, 15))[corrupt]


@pytest.mark.scenario("SC-TXDAT-DATA")
@pytest.mark.parametrize("path", ["direct", "stored"])
async def test_data_mask_uses_full_opcode_and_resp(txdat_env, path):
    """CK-DATA/HEADER; O-FMT/O-FIFO (P-DATA/HEADER/LOAD/BEAT, inferred).

    Direct samples: 0x02 and 0x07 each at resp=0,1,7; plus 0x12/0,
    0x17/1 and ordinary 0x03/0. Stored samples: 0x02/0 vs 0x12/0 and
    0x07/1 vs 0x17/1. Both paths use identical mixed data for controls:
    low lane 0=0x01, high lane 31=0x80, and distinguishable 0x00/ff/03
    lanes. At N+ and each F compare all fields, especially narrow opcode
    plus BE/data/check by the full seven-bit mask table. Masked => zero
    BE/data and all-one check; unmasked => full BE and per-byte odd total.
    Check all 32 bits per beat also against actual byte odd-total property.
    Resp controls reject unconditional 0x02 mask or resp-gated 0x07 mask;
    aliases reject narrow mask, pinned odd bytes reject pre-mask parity.
    Require both compared F per sample and blocker, bounded drain and quiet.
    """
    aliases = ((2, 0, True), (0x12, 0, False), (7, 1, True), (0x17, 1, False))
    cells = aliases if path == 'stored' else aliases + (
        (2, 1, False), (2, 7, False), (7, 0, True), (7, 7, True), (3, 0, False))
    async with txdat_env:
        await txdat_env.reset()
        for i, (op, resp, masked) in enumerate(cells):
            item = vector(i, block=_MIXED, chiOpcode=op, resp=resp)
            positions = await _format_sample(txdat_env, item, path, blocker=vector(i, prefix='blocker-'),
                                             sequence=1 + i*(2 if path == 'stored' else 1))
            _check_bytes(positions, (_MASKED, _MASKED) if masked else _MIXED_EXPECTED,
                         label=(path, op, resp))
            for pair in positions:
                for dat in pair:
                    assert (dat.opcode, dat.resp) == (op % 16, resp)


@pytest.mark.scenario("SC-TXDAT-DATA")
@pytest.mark.parametrize("pattern", ["zero", "all-ones"])
async def test_uniform_data_keeps_all_bytes_enabled(txdat_env, pattern):
    """CK-DATA; O-FMT/O-FIFO (P-DATA/BEAT, inferred).

    From empty use unmasked 0x03/0 with all 64 bytes 0x00 or all 0xff.
    At N+ and each F require expected half data, BE=0xffffffff, and
    check=0xffffffff for each position (each byte has even popcount).
    A masked output in the mask test has the same all-zero data/all-one
    check as the zero leg but zero BE; distinguish valid zero bytes from
    disabled lanes. Both samples have two real checked F and a quiet tail,
    with one A and no early termination for zero data.
    """
    half = 0 if pattern == 'zero' else (1 << 256) - 1
    async with txdat_env:
        await txdat_env.reset()
        item = vector(0, block=half | (half << 256), resp=0)
        positions = await _format_sample(txdat_env, item, 'direct', sequence=1)
        _check_bytes(positions, ((_ALL, half, _ALL),) * 2, label=pattern)


@pytest.mark.scenario("SC-TXDAT-DATA")
@pytest.mark.parametrize("position", [0, 2], ids=["low-lanes", "high-lanes"])
async def test_single_bit_byte_indexes_one_check_lane(txdat_env, position):
    """CK-DATA; O-FMT/O-FIFO and fixed byte-lane answers (P-DATA/BEAT, inferred).

    On the direct 0x03/0 path, enumerate each byte j=0..31 of the selected
    half in an otherwise-zero block, with exactly one bit set in that
    byte. Low half offset is 0, high 32; cover byte starts at bit numbers
    0/248/256/504. Compare N+ and actual F: full BE and only the target
    half's check bit j clear, companion half all one; also compare data
    location and actual byte odd-total. Uniform zero is the no-clear
    control. Report byte index/position at first difference (lane reversal,
    broadcast, even check, or cross-half). Each sample completes one A and
    both positions distinctly with continuous service and quiet tail.
    """
    async with txdat_env:
        await txdat_env.reset()
        for lane in range(32):
            bit = 1 << (8*lane + lane % 8)
            item = vector(lane, block=bit << (256 if position == 2 else 0), resp=0)
            positions = await _format_sample(txdat_env, item, 'direct', sequence=lane + 1)
            zero, single = (_ALL, 0, _ALL), (_ALL, bit, _ALL ^ (1 << lane))
            _check_bytes(positions, (single, zero) if position == 0 else (zero, single),
                         label=(position, lane))


@pytest.mark.scenario("SC-TXDAT-UNUSED")
@pytest.mark.parametrize("path", ["direct", "stored"])
async def test_single_field_perturbation_pairs(txdat_env, path):
    """CK-UNUSED; O-PAIR/O-FIFO/O-FMT/O-HINT (P-INGRESS/HEADER and local
    reader analysis, inferred). No claim about other consumers.

    For each of the 88 unretained fields in the design list and off[3:0],
    run two matched reset/offer/service/status histories on the selected
    path. Keep the 64 B block and all other fields fixed; flip only that
    field from zero to width-limited all ones (preserve off[5:4]). Verify
    the actual input difference. Compare aligned N-/N+ and stable status
    traces by acceptance order: A/F, gaps, ready/valid, both hints and all
    valid DAT fields must match, and each leg must independently pass the
    stated FIFO, mapping and hint rules. Repeat for the retained traceTag
    as a positive control (only the target UID's traceTag changes at its
    two beats). Track each field/path key; both legs and any blocker must
    meet 3*U, per-UID two-F completion and quiet tails.
    """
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
            lo, hi = (0x20, 0x2F) if name == 'off' else (0, (1 << TASK_WIDTHS[name])-1)
            label = (path, field)
            legs = []
            for side, value in enumerate((lo, hi)):
                prefix = f'{field}:{side}:'
                item = vector(0, prefix=prefix+'target-', block=_MIXED,
                              **({'traceTag': 0} | {name: value}))
                blocker = vector(1, prefix=prefix+'blocker-') if stored else None
                epoch += 1
                legs.append(await _pair_leg(txdat_env, item, path, sequence, epoch, blocker))
                sequence += 2 if stored else 1
            left, right = legs
            _compare_pair(left, right, name, lo, hi, label)
            links = txdat_env.compare_pair(left, right)
            assert len(links) == 1 and links[0].point == 'unread_pair_path', label
            assert links[0].obligations == tuple((leg.terminal.epoch, leg.terminal.uid) for leg in legs), label


async def _pair_leg(txdat_env, item, path, sequence, epoch, blocker):
    checker = txdat_env.evidence
    start, first_obs = len(checker.edges), len(checker.observations)
    tick = txdat_env.half_tick
    await txdat_env.reset()
    assert txdat_env.half_tick == tick
    await _format_sample(txdat_env, item, path, sequence=sequence, epoch=epoch, blocker=blocker)
    edges = checker.edges[start:]
    stored = path == 'stored'
    schedule = ([(True, False), (True, False), (False, True), (False, True), (False, False)]
                if stored else [(True, False)]) + [(False, True)]*2 + [(False, False)]*2
    assert [(e.a, e.f) for e in edges] == schedule
    assert [e.tick-tick for e in edges] == list(range(2, 2*len(edges)+1, 2))
    trace = txdat_env.transaction(item.uid)
    first, low, high = edges[-5:-2]
    # Select by scheduled load and compared F/UID, never by DAT identity fields.
    assert trace.first_presentation is first.after
    assert low.previous_uid == high.previous_uid == item.uid
    assert trace.deliveries == (low.before, high.before)
    snapshots = tuple(checker.observations.values())[first_obs:]
    index = {snap.key: i for i, snap in enumerate(snapshots)}
    selected = (first.after, low.before, low.after, high.before)
    return PairSide(snapshots, index[trace.accepted.key], tuple(index[s.key] for s in selected),
                    stored, trace.terminal)


def _compare_pair(left, right, name, lo, hi, label):
    assert left.acceptance_index == right.acceptance_index, label
    assert left.presented_indices == right.presented_indices, label
    assert len(left.presented_indices) == 4, label
    a, b = (leg.snapshots[leg.acceptance_index].ingress for leg in (left, right))
    raw_a, raw_b = dict(a.task), dict(b.task)
    assert (raw_a[name], raw_b[name]) == (lo, hi), label
    assert raw_b == raw_a | {name: hi} and a.data == b.data == _MIXED, label
    for i, (x, y) in enumerate(zip(left.snapshots, right.snapshots, strict=True)):
        where = (*label, i, x.key, y.key)
        assert x.key.rsplit(':', 1)[-1] == y.key.rsplit(':', 1)[-1], where
        assert (x.reset, x.status, x.in_valid, x.in_ready, x.out_ready, x.out_valid, x.hints) == (
            y.reset, y.status, y.in_valid, y.in_ready, y.out_ready, y.out_valid, y.hints), where
        assert x.ingress.data == y.ingress.data, where
        is_target = x.ingress.uid == a.uid
        assert is_target == (y.ingress.uid == b.uid), where
        assert dict(y.ingress.task) == (dict(x.ingress.task) | ({name: hi} if is_target else {})), where
        if name == 'traceTag' and i in left.presented_indices:
            assert x.dat.traceTag == 0 and y.dat == replace(x.dat, traceTag=1), where
        else:
            assert x.dat == y.dat, where
