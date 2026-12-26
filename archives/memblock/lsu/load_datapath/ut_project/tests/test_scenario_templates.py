"""Real per-scenario tests for active LoadUnitDataPath scenarios.

Stage 13 fixed one entry point per active verification-spec scenario in this
module for the nine active scenarios that did not already have a test in
`test_basic_api_functional.py`.  Each test now drives the real native DUT
through the transaction environment, compares both 128-bit S3 outputs on the
shadow S3 valid beat against the independent reference functions in
`model.py`, checks bounded completion, and removes the stage-13 placeholder
guard.

No test reads DUT internal signals or drives raw pins.  All requirements remain
inferred/open in the design spec because no independent owner contract was
provided at task start; passing these cases shows agreement with the candidate
model, not independently confirmed ISA semantics.
"""

from __future__ import annotations

import pytest

from model import extend_data, merge_data, shift_right
from transactions import MASK64, ForwardResponse, S1Meta, S2Response


def _bytes(*values: int) -> int:
    return int.from_bytes(bytes(values), "little")


def _repeat(byte: int) -> int:
    return int.from_bytes(bytes([byte]) * 16, "little")


def _assert_settled(
    env, *, accepted: int, compared: int, passed: int, cancelled: int = 0
) -> None:
    assert env.checker.accepted == accepted
    assert env.checker.compared == compared
    assert env.checker.passed == passed
    assert env.checker.failed == 0
    assert env.checker.cancelled == cancelled
    assert env.checker.outstanding == 0
    assert env.checker.first_failure is None
    assert env.checker.ok
    assert env.checker.s2_valid is False
    assert env.checker.s3_valid is False


def _assert_output(record, shift_data: int, shift_and_ext_data: int) -> None:
    assert record.expected.shift_data == shift_data
    assert record.actual.shift_data == shift_data
    assert record.expected.shift_and_ext_data == shift_and_ext_data
    assert record.actual.shift_and_ext_data == shift_and_ext_data


@pytest.mark.api
@pytest.mark.scenario("S-MERGE-NC-MMIO")
async def test_template_merge_nc_mmio_paired_controls(env):
    """S-MERGE-NC-MMIO: paired NC/MMIO replay controls on the same uncache mask.

    Legal stimulus: non-tail, bankOffset=0, fuOpType=0x06; one nonzero
    uncacheForward mask and byte-distinguishable uncache data with paired
    (isNCReplay, isMMIOReplay) = (1,0), (0,1), (0,0); other forward masks 0,
    TLD valid=0, and distinct uncacheBypass vs dcache rawData.

    Independent expected: isNCReplay=1 enables the uncache mask and selects
    uncacheBypass; isNCReplay=0 with isMMIOReplay=1 ignores the uncache mask
    but still selects uncacheBypass; both zero selects dcache.

    Oracle: independent byte-wise model.merge_data and extend_data; no DUT
    internal signals.  Completion: each of the three paired controls compares
    at least one valid S3 beat byte-exactly, confirms MMIO does not enable the
    nc mask, and accepted equals compared.
    """
    scenario = "S-MERGE-NC-MMIO"
    uncache_data = _bytes(*[0x40 + index for index in range(16)])
    response = S2Response(
        uncache=ForwardResponse(mask=0x00FF, data=uncache_data),
        uncache_bypass=_repeat(0xBB),
        dcache=_repeat(0xAA),
    )
    pairs = (
        (True, False),
        (False, True),
        (False, False),
    )
    txns = [
        (
            S1Meta(
                bank_offset=0,
                fu_op_type=0x06,
                is_nc_replay=nc_replay,
                is_mmio_replay=mmio_replay,
                scenario=scenario,
            ),
            response,
        )
        for nc_replay, mmio_replay in pairs
    ]
    expected = [
        (
            meta.bank_offset,
            merge_data(meta, resp),
            extend_data(
                shift_right(merge_data(meta, resp), meta.bank_offset),
                meta.fu_op_type,
                meta.fp_wen,
            ),
        )
        for meta, resp in txns
    ]
    # The three paired controls must yield distinct expected outputs so a
    # wrong NC/MMIO gate is distinguishable.
    assert len({shift for _, shift, _ in expected}) == len(pairs)
    assert all((ext >> 64) == 0 for _, _, ext in expected)

    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=3)
    _assert_settled(env, accepted=3, compared=3, passed=3)
    records = list(env.checker.history)
    assert len(records) == 3
    for record, (meta, _resp), (_offset, shift, ext) in zip(records, txns, expected):
        assert record.meta.is_nc_replay is meta.is_nc_replay
        assert record.meta.is_mmio_replay is meta.is_mmio_replay
        assert record.tick == record.accepted_tick + 4
        _assert_output(record, shift, ext)
    # NC replay enables the uncache mask; MMIO replay must not enable it.
    assert records[0].actual.shift_data != records[1].actual.shift_data
    assert records[1].actual.shift_data == _repeat(0xBB)
    assert records[2].actual.shift_data == _repeat(0xAA)
    for index in range(8):
        assert ((records[0].actual.shift_data >> (8 * index)) & 0xFF) == 0x40 + index
    for index in range(8, 16):
        assert ((records[0].actual.shift_data >> (8 * index)) & 0xFF) == 0xBB


@pytest.mark.api
@pytest.mark.scenario("S-MERGE-RAW-SEL")
async def test_template_merge_raw_data_selection(env):
    """S-MERGE-RAW-SEL: rawData selection across all replay flag combinations.

    Legal stimulus: non-tail, bankOffset=0, fuOpType=0x06; all forward masks
    0 and TLD valid=0; distinct byte-wise dcache and uncacheBypass rawData;
    (isNCReplay, isMMIOReplay) over (0,0), (1,0), (0,1), (1,1).

    Independent expected: rawData selection only, using
    (isNCReplay or isMMIOReplay) ? uncacheBypass : dcache, byte j at
    [8j+7:8j], with no forward byte residue.

    Oracle: independent byte-wise model.merge_data and extend_data.
    Completion: each of the four replay combinations compares at least one
    valid S3 beat bit-exactly and accepted equals compared.
    """
    scenario = "S-MERGE-RAW-SEL"
    dcache = _bytes(*[0x20 + index for index in range(16)])
    uncache_bypass = _bytes(*[0xA0 + index for index in range(16)])
    response = S2Response(dcache=dcache, uncache_bypass=uncache_bypass)
    combos = (
        (False, False),
        (True, False),
        (False, True),
        (True, True),
    )
    txns = [
        (
            S1Meta(
                bank_offset=0,
                fu_op_type=0x06,
                is_nc_replay=nc_replay,
                is_mmio_replay=mmio_replay,
                scenario=scenario,
            ),
            response,
        )
        for nc_replay, mmio_replay in combos
    ]
    expected_shifts = [merge_data(meta, resp) for meta, resp in txns]
    assert expected_shifts[0] == dcache
    assert expected_shifts[1] == uncache_bypass
    assert expected_shifts[2] == uncache_bypass
    assert expected_shifts[3] == uncache_bypass
    assert dcache != uncache_bypass
    assert all(
        extend_data(shift, 0x06, False) == (shift & MASK64)
        for shift in expected_shifts
    )

    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=4)
    _assert_settled(env, accepted=4, compared=4, passed=4)
    records = list(env.checker.history)
    assert len(records) == 4
    for record, shift in zip(records, expected_shifts):
        assert record.tick == record.accepted_tick + 4
        _assert_output(record, shift, extend_data(shift, 0x06, False))
    assert [record.actual.shift_data for record in records] == [
        dcache,
        uncache_bypass,
        uncache_bypass,
        uncache_bypass,
    ]


@pytest.mark.api
@pytest.mark.scenario("S-MERGE-TLD")
async def test_template_merge_tld_valid_and_override(env):
    """S-MERGE-TLD: whole-beat TLD valid against higher-priority byte masks.

    Legal stimulus: non-tail, bankOffset=0, fuOpType=0x06; TLD valid=1 with
    distinct 16-byte TLD data while partial sq/uncache(isNCReplay=1)/sbuffer/
    mshr masks override some bytes; plus a TLD valid=0 negative control that
    keeps nonzero TLD forwardData with all other masks 0.

    Independent expected: TLD valid=1 supplies every byte not overridden by a
    higher-priority mask; higher-priority mask bytes override TLD; TLD
    valid=0 ignores nonzero TLD forwardData and falls back to rawData.

    Oracle: independent byte-wise model.merge_data with TLD whole-beat enable.
    Completion: valid=1 whole/partial-override beats and the valid=0 negative
    control all compare byte-exactly and accepted equals compared.
    """
    scenario = "S-MERGE-TLD"
    sq_data = _bytes(*[0x10 + index for index in range(16)])
    uncache_data = _bytes(*[0x20 + index for index in range(16)])
    sbuffer_data = _bytes(*[0x30 + index for index in range(16)])
    mshr_data = _bytes(*[0x40 + index for index in range(16)])
    tld_data = _bytes(*[0x50 + index for index in range(16)])
    dcache = _repeat(0xAA)
    uncache_bypass = _repeat(0xBB)
    response_tld_on = S2Response(
        sq=ForwardResponse(mask=0x0003, data=sq_data),
        uncache=ForwardResponse(mask=0x000C, data=uncache_data),
        sbuffer=ForwardResponse(mask=0x0030, data=sbuffer_data),
        mshr=ForwardResponse(mask=0x00C0, data=mshr_data),
        tld_valid=True,
        tld_data=tld_data,
        dcache=dcache,
        uncache_bypass=uncache_bypass,
    )
    response_tld_off = S2Response(
        tld_valid=False,
        tld_data=tld_data,
        dcache=dcache,
        uncache_bypass=uncache_bypass,
    )
    response_tld_whole = S2Response(
        tld_valid=True,
        tld_data=tld_data,
        dcache=dcache,
        uncache_bypass=uncache_bypass,
    )
    response_single_sq = S2Response(
        sq=ForwardResponse(mask=0x0003, data=sq_data),
        tld_valid=False,
        dcache=dcache,
        uncache_bypass=uncache_bypass,
    )
    txns = [
        (
            S1Meta(
                bank_offset=0,
                fu_op_type=0x06,
                is_nc_replay=True,
                scenario=scenario,
            ),
            response_tld_on,
        ),
        (
            S1Meta(
                bank_offset=0,
                fu_op_type=0x06,
                is_nc_replay=False,
                scenario=scenario,
            ),
            response_tld_off,
        ),
        (
            S1Meta(
                bank_offset=0,
                fu_op_type=0x06,
                is_nc_replay=False,
                scenario=scenario,
            ),
            response_tld_whole,
        ),
        (
            S1Meta(
                bank_offset=0,
                fu_op_type=0x06,
                is_nc_replay=False,
                scenario=scenario,
            ),
            response_single_sq,
        ),
    ]
    expected_shifts = [merge_data(meta, response) for meta, response in txns]
    expected_on_bytes = [
        (expected_shifts[0] >> (8 * index)) & 0xFF for index in range(16)
    ]
    assert expected_on_bytes == [
        0x10, 0x11, 0x22, 0x23, 0x34, 0x35, 0x46, 0x47,
        0x58, 0x59, 0x5A, 0x5B, 0x5C, 0x5D, 0x5E, 0x5F,
    ]
    assert expected_shifts[1] == dcache
    assert expected_shifts[2] == tld_data
    assert expected_shifts[0] != expected_shifts[1]
    assert expected_shifts[2] != expected_shifts[1]
    assert [
        (expected_shifts[3] >> (8 * index)) & 0xFF for index in range(16)
    ] == [
        *[(sq_data >> (8 * index)) & 0xFF for index in range(2)],
        *[(dcache >> (8 * index)) & 0xFF for index in range(2, 16)],
    ]

    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=4)
    _assert_settled(env, accepted=4, compared=4, passed=4)
    records = list(env.checker.history)
    assert len(records) == 4
    for record, shift in zip(records, expected_shifts):
        assert record.tick == record.accepted_tick + 4
        _assert_output(record, shift, extend_data(shift, 0x06, False))
    assert [
        (records[0].actual.shift_data >> (8 * index)) & 0xFF
        for index in range(16)
    ] == expected_on_bytes
    assert records[1].actual.shift_data == dcache
    assert records[2].actual.shift_data == tld_data
    assert records[3].actual.shift_data == expected_shifts[3]


@pytest.mark.api
@pytest.mark.scenario("S-MERGE-NO-RESP")
async def test_template_merge_no_forward_response(env):
    """S-MERGE-NO-RESP: no forward response, residual data must not leak.

    Legal stimulus: non-tail, bankOffset=0, fuOpType=0x06; every
    sq/sbuffer/uncache/MSHR forward mask 0 and TLD valid=0, nonzero residual
    forwardData/TLD data retained, and nonzero rawData presented for both
    dcache and uncacheBypass selection.

    Independent expected: every result byte comes from the selected rawData
    (dcache when replay flags are clear, uncacheBypass when isNCReplay is set);
    residual forwardData and TLD data never affect any byte.

    Oracle: independent model.merge_data with mask=0 and TLD valid=0.
    Completion: both rawData selections compare byte-exactly on valid beats and
    accepted equals compared.
    """
    scenario = "S-MERGE-NO-RESP"
    dcache = _bytes(*[0x20 + index for index in range(16)])
    uncache_bypass = _bytes(*[0xA0 + index for index in range(16)])
    response = S2Response(
        sq=ForwardResponse(mask=0, data=_repeat(0x11)),
        sbuffer=ForwardResponse(mask=0, data=_repeat(0x22)),
        uncache=ForwardResponse(mask=0, data=_repeat(0x33)),
        mshr=ForwardResponse(mask=0, data=_repeat(0x44)),
        tld_valid=False,
        tld_data=_repeat(0x55),
        dcache=dcache,
        uncache_bypass=uncache_bypass,
    )
    txns = [
        (
            S1Meta(bank_offset=0, fu_op_type=0x06, scenario=scenario),
            response,
        ),
        (
            S1Meta(
                bank_offset=0,
                fu_op_type=0x06,
                is_nc_replay=True,
                scenario=scenario,
            ),
            response,
        ),
    ]
    expected_shifts = [merge_data(meta, resp) for meta, resp in txns]
    assert expected_shifts[0] == dcache
    assert expected_shifts[1] == uncache_bypass
    assert dcache != uncache_bypass

    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=2)
    _assert_settled(env, accepted=2, compared=2, passed=2)
    records = list(env.checker.history)
    assert len(records) == 2
    for record, shift in zip(records, expected_shifts):
        assert record.tick == record.accepted_tick + 4
        _assert_output(record, shift, extend_data(shift, 0x06, False))
    assert records[0].actual.shift_data == dcache
    assert records[1].actual.shift_data == uncache_bypass
    for record, raw in ((records[0], dcache), (records[1], uncache_bypass)):
        for index in range(16):
            assert ((record.actual.shift_data >> (8 * index)) & 0xFF) == (
                (raw >> (8 * index)) & 0xFF
            )


@pytest.mark.api
@pytest.mark.scenario("S-SHIFT-PATTERNS")
async def test_template_shift_boundary_offsets_and_patterns(env):
    """S-SHIFT-PATTERNS: boundary offsets crossed with discriminating patterns.

    Legal stimulus: non-tail, fuOpType=0x06; boundary bankOffset 0/1/8/15
    crossed with alternating 0xAA/0x55 bytes, top-bit-one, top-bit-zero and
    per-byte-unique data patterns, with rawData as the only S3 source.

    Independent expected: io_s3ShiftData equals logical right shift
    data >> (8*bankOffset) with zero fill, never left/bit/half-byte/sign
    shift; io_s3ShiftAndExtData is the low 64-bit pass-through with high 64
    bits zero.

    Oracle: independent shift_right, merge_data and extend_data formulas.
    Completion: each boundary offset and data pattern compares bit-exactly on
    valid beats and accepted equals compared.
    """
    scenario = "S-SHIFT-PATTERNS"
    patterns = {
        "alternating_aa": _repeat(0xAA),
        "alternating_55": _repeat(0x55),
        "msb_set": 0x80000000000000000000000000000000,
        "msb_clear": 0x7F000000000000000000000000000000,
        "unique_bytes": _bytes(*range(16)),
    }
    offsets = (0, 1, 8, 15)
    txns = []
    keys = []
    expected = {}
    for offset in offsets:
        for name, data in patterns.items():
            meta = S1Meta(bank_offset=offset, fu_op_type=0x06, scenario=scenario)
            response = S2Response(dcache=data)
            txns.append((meta, response))
            keys.append((offset, name))
            shift = merge_data(meta, response)
            shifted = shift_right(shift, offset)
            expected[(offset, name)] = (
                shifted,
                extend_data(shifted, meta.fu_op_type, meta.fp_wen),
            )
    for offset in offsets:
        assert len(
            {expected[(offset, name)][0] for name in patterns}
        ) == len(patterns)
    assert expected[(15, "msb_set")][0] == 0x80
    assert expected[(15, "msb_clear")][0] == 0x7F
    assert all((ext >> 64) == 0 for _, ext in expected.values())

    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=20)
    _assert_settled(env, accepted=20, compared=20, passed=20)
    records = list(env.checker.history)
    assert len(records) == 20
    for record, key in zip(records, keys):
        offset, name = key
        shift, ext = expected[key]
        assert record.meta.bank_offset == offset
        assert record.response.dcache == patterns[name]
        assert record.tick == record.accepted_tick + 4
        _assert_output(record, shift, ext)
        assert (ext >> 64) == 0
    by_key = {
        (record.meta.bank_offset, record.response.dcache): record.actual.shift_data
        for record in records
    }
    assert by_key[(15, patterns["msb_set"])] == 0x80
    assert by_key[(15, patterns["msb_clear"])] == 0x7F
    assert by_key[(0, patterns["alternating_aa"])] == patterns["alternating_aa"]
    assert by_key[(0, patterns["alternating_55"])] == patterns["alternating_55"]
    assert by_key[(0, patterns["unique_bytes"])] == patterns["unique_bytes"]
    assert by_key[(8, patterns["unique_bytes"])] == patterns["unique_bytes"] >> 64


@pytest.mark.api
@pytest.mark.scenario("S-EXT-ZERO")
async def test_template_ext_zero_classes(env):
    """S-EXT-ZERO: zero-extension encoding classes with sign-bit 0/1 data.

    Legal stimulus: non-tail, bankOffset=0; zero-extension encodings 0x10/0x50
    (8-bit), 0x12/0x52/0x72 (16-bit), 0x14/0x54/0x74 (32-bit); each encoding
    paired with low-width sign bit 0 and 1 data supplied through rawData.

    Independent expected: high 64 bits are always zero; low 64 bits zero-extend
    [7:0]/[15:0]/[31:0] respectively even when the source sign bit is 1.

    Oracle: independent extend_data reference function for the zero-extension
    encoding set.  Completion: 8/16/32-bit classes with positive and negative
    sign samples compare bit-exactly and accepted equals compared.
    """
    scenario = "S-EXT-ZERO"
    zero_encodings = {
        8: (0x10, 0x50),
        16: (0x12, 0x52, 0x72),
        32: (0x14, 0x54, 0x74),
    }
    high64 = 0x0123456789ABCDEF
    data_pos = (high64 << 64) | 0x112233447F7F7F7F
    data_neg = (high64 << 64) | 0x1122334480008080
    datasets = {"nonnegative_sign": data_pos, "negative_sign": data_neg}
    txns = []
    keys = []
    expected = {}
    for width, ops in zero_encodings.items():
        for op in ops:
            for label, data in datasets.items():
                meta = S1Meta(
                    bank_offset=0,
                    fu_op_type=op,
                    fp_wen=False,
                    scenario=scenario,
                )
                response = S2Response(dcache=data)
                txns.append((meta, response))
                keys.append((width, op, label))
                shift = merge_data(meta, response)
                expected[(width, op, label)] = extend_data(
                    shift, op, meta.fp_wen
                )
    for (width, _op, _label), ext in expected.items():
        assert (ext >> 64) == 0
        assert ext < (1 << width)
    for width, ops in zero_encodings.items():
        for label in datasets:
            assert len({expected[(width, op, label)] for op in ops}) == 1
    assert expected[(8, 0x10, "nonnegative_sign")] == 0x7F
    assert expected[(8, 0x10, "negative_sign")] == 0x80
    assert expected[(16, 0x12, "nonnegative_sign")] == 0x7F7F
    assert expected[(16, 0x12, "negative_sign")] == 0x8080
    assert expected[(32, 0x14, "nonnegative_sign")] == 0x7F7F7F7F
    assert expected[(32, 0x14, "negative_sign")] == 0x80008080

    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=16)
    _assert_settled(env, accepted=16, compared=16, passed=16)
    records = list(env.checker.history)
    assert len(records) == 16
    for record, key in zip(records, keys):
        width, op, label = key
        data = datasets[label]
        ext = expected[key]
        assert record.meta.fu_op_type == op
        assert record.tick == record.accepted_tick + 4
        _assert_output(record, data, ext)
        assert (ext >> 64) == 0
        assert ext < (1 << width)
    for width, ops in zero_encodings.items():
        for label in datasets:
            actual_exts = {
                record.actual.shift_and_ext_data
                for record, key in zip(records, keys)
                if key[0] == width and key[2] == label
            }
            assert actual_exts == {expected[(width, ops[0], label)]}


@pytest.mark.api
@pytest.mark.scenario("S-EXT-SIGN")
async def test_template_ext_sign_classes(env):
    """S-EXT-SIGN: sign-extension encoding classes with sign-bit 0/1 data.

    Legal stimulus: non-tail, bankOffset=0; sign-extension encodings 0x00/0x40
    (8-bit), 0x02(fpWen=0)/0x42 (16-bit), 0x04(fpWen=0)/0x44 (32-bit); each
    encoding paired with sign bit 0 and sign bit 1 data supplied via rawData.

    Independent expected: high 64 bits are always zero; low 64 bits
    sign-extend [7:0]/[15:0]/[31:0], with high bits all 1 for sign bit 1 and
    all 0 for sign bit 0.

    Oracle: independent extend_data reference function for the sign-extension
    encoding set.  Completion: 8/16/32-bit classes with positive and negative
    sign samples compare bit-exactly and accepted equals compared.
    """
    scenario = "S-EXT-SIGN"
    sign_encodings = {
        8: (0x00, 0x40),
        16: (0x02, 0x42),
        32: (0x04, 0x44),
    }
    high64 = 0x0123456789ABCDEF
    data_pos = (high64 << 64) | 0x112233447F7F7F7F
    data_neg = (high64 << 64) | 0x1122334480008080
    datasets = {"nonnegative_sign": data_pos, "negative_sign": data_neg}
    txns = []
    keys = []
    expected = {}
    for width, ops in sign_encodings.items():
        for op in ops:
            for label, data in datasets.items():
                meta = S1Meta(
                    bank_offset=0,
                    fu_op_type=op,
                    fp_wen=False,
                    scenario=scenario,
                )
                response = S2Response(dcache=data)
                txns.append((meta, response))
                keys.append((width, op, label))
                shift = merge_data(meta, response)
                expected[(width, op, label)] = extend_data(
                    shift, op, meta.fp_wen
                )
    for (width, _op, label), ext in expected.items():
        assert (ext >> 64) == 0
        if label == "nonnegative_sign":
            assert ext < (1 << width)
    for width, ops in sign_encodings.items():
        for label in datasets:
            assert len({expected[(width, op, label)] for op in ops}) == 1
    assert expected[(8, 0x00, "nonnegative_sign")] == 0x7F
    assert expected[(8, 0x00, "negative_sign")] == 0xFFFFFFFFFFFFFF80
    assert expected[(16, 0x02, "nonnegative_sign")] == 0x7F7F
    assert expected[(16, 0x02, "negative_sign")] == 0xFFFFFFFFFFFF8080
    assert expected[(32, 0x04, "nonnegative_sign")] == 0x7F7F7F7F
    assert expected[(32, 0x04, "negative_sign")] == 0xFFFFFFFF80008080

    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=12)
    _assert_settled(env, accepted=12, compared=12, passed=12)
    records = list(env.checker.history)
    assert len(records) == 12
    for record, key in zip(records, keys):
        width, op, label = key
        data = datasets[label]
        ext = expected[key]
        assert record.meta.fu_op_type == op
        assert record.tick == record.accepted_tick + 4
        _assert_output(record, data, ext)
        assert (ext >> 64) == 0
        if label == "nonnegative_sign":
            assert ext < (1 << width)
        else:
            assert ext >= (MASK64 ^ ((1 << width) - 1))
    for width, ops in sign_encodings.items():
        for label in datasets:
            actual_exts = {
                record.actual.shift_and_ext_data
                for record, key in zip(records, keys)
                if key[0] == width and key[2] == label
            }
            assert actual_exts == {expected[(width, ops[0], label)]}


@pytest.mark.api
@pytest.mark.scenario("S-EXT-PASS64")
async def test_template_ext_pass64_classes(env):
    """S-EXT-PASS64: 64-bit pass-through encodings 0x06 and 0x46.

    Legal stimulus: non-tail, bankOffset=0; 64-bit pass-through encodings 0x06
    and 0x46 with 128-bit data whose high bytes are nonzero, supplied via
    rawData without forward responses.

    Independent expected: io_s3ShiftAndExtData[63:0] equals the low 64 bits of
    the merged shift result unchanged, and [127:64] is always zero;
    io_s3ShiftData remains the independent merge/shift result.

    Oracle: independent extend_data pass64 class and shift_right model.
    Completion: both 0x06 and 0x46 compare 128 bits bit-exactly on valid beats
    and accepted equals compared.
    """
    scenario = "S-EXT-PASS64"
    data = _bytes(*[0x10 + index for index in range(16)])
    txns = []
    expected = {}
    for op in (0x06, 0x46):
        meta = S1Meta(bank_offset=0, fu_op_type=op, scenario=scenario)
        response = S2Response(dcache=data)
        txns.append((meta, response))
        shift = merge_data(meta, response)
        expected[op] = (shift, extend_data(shift, op, meta.fp_wen))
    for op in (0x06, 0x46):
        shift, ext = expected[op]
        assert shift == data
        assert ext == (data & MASK64)
        assert (ext >> 64) == 0
    assert expected[0x06] == expected[0x46]

    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=2)
    _assert_settled(env, accepted=2, compared=2, passed=2)
    records = list(env.checker.history)
    assert len(records) == 2
    for record, op in zip(records, (0x06, 0x46)):
        shift, ext = expected[op]
        assert record.meta.fu_op_type == op
        assert record.tick == record.accepted_tick + 4
        _assert_output(record, shift, ext)
        assert (record.actual.shift_and_ext_data >> 64) == 0
    assert records[0].actual.shift_data == records[1].actual.shift_data == data
    assert records[0].actual.shift_and_ext_data == records[1].actual.shift_and_ext_data


@pytest.mark.api
@pytest.mark.scenario("S-EXT-NANBOX")
async def test_template_ext_nanbox_classes(env):
    """S-EXT-NANBOX: 16-bit and 32-bit NaN box with fpWen=1.

    Legal stimulus: non-tail, bankOffset=0; 0x02 with fpWen=1 (16-bit NaN box)
    and 0x04 with fpWen=1 (32-bit NaN box), each paired with low-16/low-32
    sign bit 0 and 1 data supplied via rawData.

    Independent expected: high 64 bits stay zero; 0x02+fpWen=1 fills low-64
    bits [63:16] with all ones above the low 16 bits; 0x04+fpWen=1 fills
    [63:32] with all ones above the low 32 bits.

    Oracle: independent extend_data NaN-box reference function.
    Completion: 16-bit and 32-bit NaN box positive/negative samples compare 128
    bits bit-exactly and accepted equals compared.
    """
    scenario = "S-EXT-NANBOX"
    high64 = 0x0123456789ABCDEF
    data_pos = (high64 << 64) | 0x112233447F7F7F7F
    data_neg = (high64 << 64) | 0x1122334480008080
    datasets = {"nonnegative_sign": data_pos, "negative_sign": data_neg}
    txns = []
    keys = []
    expected = {}
    for op in (0x02, 0x04):
        for label, data in datasets.items():
            meta = S1Meta(
                bank_offset=0,
                fu_op_type=op,
                fp_wen=True,
                scenario=scenario,
            )
            response = S2Response(dcache=data)
            txns.append((meta, response))
            keys.append((op, label))
            shift = merge_data(meta, response)
            expected[(op, label)] = extend_data(shift, op, meta.fp_wen)
    for (op, label), ext in expected.items():
        assert (ext >> 64) == 0
        if op == 0x02:
            assert (ext >> 16) == 0xFFFFFFFFFFFF
            assert (ext & 0xFFFF) == (datasets[label] & 0xFFFF)
        else:
            assert (ext >> 32) == 0xFFFFFFFF
            assert (ext & 0xFFFFFFFF) == (datasets[label] & 0xFFFFFFFF)
    assert expected[(0x02, "nonnegative_sign")] == 0xFFFFFFFFFFFF7F7F
    assert expected[(0x02, "negative_sign")] == 0xFFFFFFFFFFFF8080
    assert expected[(0x04, "nonnegative_sign")] == 0xFFFFFFFF7F7F7F7F
    assert expected[(0x04, "negative_sign")] == 0xFFFFFFFF80008080

    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=4)
    _assert_settled(env, accepted=4, compared=4, passed=4)
    records = list(env.checker.history)
    assert len(records) == 4
    for record, key in zip(records, keys):
        op, label = key
        data = datasets[label]
        ext = expected[key]
        assert record.meta.fu_op_type == op
        assert record.meta.fp_wen is True
        assert record.tick == record.accepted_tick + 4
        _assert_output(record, data, ext)
        assert (ext >> 64) == 0
        if op == 0x02:
            assert (record.actual.shift_and_ext_data >> 16) == 0xFFFFFFFFFFFF
            assert (record.actual.shift_and_ext_data & 0xFFFF) == (data & 0xFFFF)
        else:
            assert (record.actual.shift_and_ext_data >> 32) == 0xFFFFFFFF
            assert (record.actual.shift_and_ext_data & 0xFFFFFFFF) == (
                data & 0xFFFFFFFF
            )
