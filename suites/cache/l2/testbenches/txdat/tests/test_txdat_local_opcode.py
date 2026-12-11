"""Fixed P-HEADER/P-DATA contrasts for the width-valid Offer.local profile."""

import pytest

from suites.cache.l2.testbenches.txdat.coverage import Dat
from suites.cache.l2.testbenches.txdat.transactions import Offer
from suites.cache.l2.testbenches.txdat.tests.txdat_vectors import check_edge, drain_checked




# The fixed P-DATA answer uses little-endian lanes. Low: lane 0=01,
# lane 2=ff; high: lane 3=03, lane 12=ff, lane 31=80. All others
# are zero. The only odd input lanes are low 0 and high 31.
_LOW = 0xFF0001
_HIGH = (0x80 << 248) | (0xFF << 96) | (0x03 << 24)
_BLOCK = _LOW | (_HIGH << 256)
_MASKED_BYTES = ((0, 0, 0xFFFFFFFF), (0, 0, 0xFFFFFFFF))
_OPEN_BYTES = ((0xFFFFFFFF, _LOW, 0xFFFFFFFE),
               (0xFFFFFFFF, _HIGH, 0x7FFFFFFF))


def expected_target(opcode, resp, resp_err, poison, lanes):
    """Build the fixed answers for all 15 public fields before driving."""
    return tuple(
        Dat(tgtID=0x5A3, txnID=0xD39, homeNID=0x4B5, opcode=opcode,
            respErr=resp_err, resp=resp, dataSource=6, dbID=0x7F1,
            ccID=3, dataID=position, traceTag=1, be=be, data=data,
            dataCheck=parity, poison=poison)
        for position, (be, data, parity) in zip((0, 2), lanes, strict=True)
    )


def blocker_sample(uid):
    """Distinct header and unequal halves identify the earlier UID in both F."""
    offer = Offer.local(uid, 0x80 | (0x01 << 504), off=0x10, corrupt=0,
                        tgtID=0x241, txnID=0x815, homeNID=0x225, dbID=0x110,
                        chiOpcode=0x03, resp=3, fwdState=1, traceTag=0)
    expected = tuple(
        Dat(tgtID=0x241, txnID=0x815, homeNID=0x225, opcode=3,
            respErr=0, resp=3, dataSource=1, dbID=0x110, ccID=1,
            dataID=position, traceTag=0, be=0xFFFFFFFF, data=data,
            dataCheck=parity, poison=0)
        for position, data, parity in
        ((0, 0x80, 0xFFFFFFFE), (2, 0x01 << 248, 0x7FFFFFFF))
    )
    return offer, expected


async def check_path(txdat_env, item, expected, path, sequence):
    start = len(txdat_env.evidence.edges)
    low, high = expected
    if path == 'stored':
        blocker, (blocker_low, blocker_high) = blocker_sample(f'{item.uid}-blocker')
        load = await txdat_env.cycle(blocker)
        check_edge(load, (True, False), after=blocker_low, out_ready=False, offer=blocker)
        accept = await txdat_env.cycle(item)
        check_edge(accept, (True, False), before=blocker_low, after=blocker_low,
                   out_ready=False, offer=item)
        assert txdat_env.transaction(item.uid).first_presentation is None

        held = await txdat_env.cycle()
        check_edge(held, (False, False), before=blocker_low, after=blocker_low, out_ready=False)
        old_low = await txdat_env.cycle(ready=True)
        check_edge(old_low, (False, True), before=blocker_low, after=blocker_high)
        old_high = await txdat_env.cycle(ready=True)
        check_edge(old_high, (False, True), before=blocker_high)
        assert txdat_env.transaction(item.uid).first_presentation is None
        first = await txdat_env.cycle(ready=True)
        check_edge(first, (False, False), after=low)
        items = (blocker, item)
    else:
        first = accept = await txdat_env.cycle(item, ready=True)
        check_edge(first, (True, False), after=low, offer=item)
        items = (item,)

    trace = txdat_env.transaction(item.uid)
    assert trace.accepted is accept.before and trace.first_presentation is first.after
    low_hold = await txdat_env.cycle()
    check_edge(low_hold, (False, False), before=low, after=low, out_ready=False)
    low_fire = await txdat_env.cycle(ready=True)
    check_edge(low_fire, (False, True), before=low, after=high)
    high_hold = await txdat_env.cycle()
    check_edge(high_hold, (False, False), before=high, after=high, out_ready=False)
    high_fire = await txdat_env.cycle(ready=True)
    check_edge(high_fire, (False, True), before=high)
    assert txdat_env.transaction(item.uid).deliveries == (low_fire.before, high_fire.before)
    await drain_checked(txdat_env, items, start=start, seq_start=sequence, pending=0)
    return accept.before.ingress


@pytest.mark.scenario("SC-TXDAT-DATA")
@pytest.mark.parametrize("bit, variant_copyback, variant_cancel, dat_copyback, dat_cancel", [
    pytest.param(3, 0x0A, 0x0F, 0xA, 0xF, id="bit3"),
    pytest.param(5, 0x22, 0x27, 0x2, 0x7, id="bit5"),
    pytest.param(6, 0x42, 0x47, 0x2, 0x7, id="bit6"),
])
@pytest.mark.parametrize("path", ["direct", "stored"])
async def test_local_opcode_aba(txdat_seeded_env, path, bit, variant_copyback, variant_cancel,
                                dat_copyback, dat_cancel):
    """Compare the inferred local format on direct load and stored-old-head load."""
    txdat_env = txdat_seeded_env
    cases = (
        (0x02, variant_copyback, dat_copyback, 0, 1, 2, 15),
        (0x07, variant_cancel, dat_cancel, 1, 0, 0, 0),
    )
    sequence = 1
    async with txdat_env:
        await txdat_env.reset()
        for base, variant, dat_variant, resp, corrupt, resp_err, poison in cases:
            expected_a = expected_target(base, resp, resp_err, poison, _MASKED_BYTES)
            expected_b = expected_target(dat_variant, resp, resp_err, poison, _OPEN_BYTES)
            accepted = []
            for leg, (opcode, expected) in enumerate((
                (base, expected_a), (variant, expected_b), (base, expected_a)
            )):
                item = Offer.local(f'{base:02x}-{leg}', _BLOCK, off=0x37, corrupt=corrupt,
                                   tgtID=0x5A3, txnID=0xD39, homeNID=0x4B5, dbID=0x7F1,
                                   chiOpcode=opcode, resp=resp, fwdState=6, traceTag=1)
                accepted.append(await check_path(txdat_env, item, expected, path, sequence))
                sequence += 2 if path == 'stored' else 1

            a, b, again = accepted
            assert a.data == b.data == again.data == _BLOCK
            a_fields, b_fields, repeat_fields = (dict(sample.task) for sample in accepted)
            assert a_fields == repeat_fields
            assert a_fields.pop('chiOpcode') == base
            assert b_fields.pop('chiOpcode') == variant
            assert base ^ variant == 1 << bit
            assert a_fields == b_fields
