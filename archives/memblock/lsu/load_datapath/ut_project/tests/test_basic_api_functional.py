"""Basic transaction API functional tests on the real LoadUnitDataPath DUT.

Every test drives only the transaction-level environment API
(reset / offer / run_transactions / run_schedule / finish), associates an
existing verification-spec scenario, and checks actual acceptance, the first
contract response phase, independent comparison and bounded completion.
No test reads DUT internal signals or drives raw pins.
"""

import pytest

from model import extend_data, merge_data, shift_right
from transactions import CycleInput, ForwardResponse, S1Meta, S2Response

MASK128 = (1 << 128) - 1
MASK64 = (1 << 64) - 1


def _bytes(*values: int) -> int:
    return int.from_bytes(bytes(values), "little")


def _repeat(byte: int) -> int:
    return int.from_bytes(bytes([byte]) * 16, "little")


def _sext(value: int, bits: int) -> int:
    value &= (1 << bits) - 1
    if value & (1 << (bits - 1)):
        return (value - (1 << bits)) & MASK64
    return value


def _assert_settled(env, *, accepted: int, compared: int, passed: int, cancelled: int = 0) -> None:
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


def _assert_output(record, shift_data: int, shift_and_ext_data: int | None = None) -> None:
    if shift_and_ext_data is None:
        shift_and_ext_data = shift_data & MASK64
    assert record.expected.shift_data == shift_data
    assert record.actual.shift_data == shift_data
    assert record.expected.shift_and_ext_data == shift_and_ext_data
    assert record.actual.shift_and_ext_data == shift_and_ext_data


@pytest.mark.api
@pytest.mark.scenario("S-PIPE-B2B")
async def test_api_pipe_b2b_accepts_and_checks_first_response_phase(env):
    """Back-to-back offers are accepted, compared at edge+2 and fully settled."""
    scenario = "S-PIPE-B2B"
    data1 = _bytes(*range(0x10, 0x20))
    data2 = _bytes(*range(0x20, 0x30))
    data3 = _bytes(*range(0x30, 0x40))
    txns = [
        (S1Meta(bank_offset=0, fu_op_type=0x06, scenario=scenario), S2Response(dcache=data1)),
        (S1Meta(bank_offset=4, fu_op_type=0x12, scenario=scenario), S2Response(dcache=data2)),
        (
            S1Meta(bank_offset=9, fu_op_type=0x02, fp_wen=True, scenario=scenario),
            S2Response(dcache=data3),
        ),
    ]
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=3)
    _assert_settled(env, accepted=3, compared=3, passed=3)
    records = list(env.checker.history)
    assert len(records) == 3
    # First contract response: the first accepted transaction compares at +2 edges.
    assert records[0].tick == records[0].accepted_tick + 4  # two rising edges
    assert records[0].meta.bank_offset == 0
    assert records[0].expected.shift_data == data1
    assert records[0].actual.shift_data == data1
    assert records[0].expected.shift_and_ext_data == (data1 & MASK64)
    assert records[0].actual.shift_and_ext_data == (data1 & MASK64)
    shift2 = data2 >> 32
    assert records[1].expected.shift_data == shift2
    _assert_output(records[1], shift2, shift2 & 0xFFFF)
    shift3 = data3 >> 72
    expected3 = (0xFFFFFFFFFFFF << 16) | (shift3 & 0xFFFF)
    assert records[2].expected.shift_data == shift3
    assert records[2].expected.shift_and_ext_data == expected3
    _assert_output(records[2], shift3, expected3)
    assert all(r.tick == r.accepted_tick + 4 for r in records)


@pytest.mark.api
@pytest.mark.scenario("S-PIPE-BUBBLE")
async def test_api_pipe_bubble_keeps_transaction_identity_and_settles(env):
    """Idle bubbles do not add comparisons or corrupt later transactions."""
    scenario = "S-PIPE-BUBBLE"
    data1 = _bytes(*range(0x40, 0x50))
    data2 = _bytes(*range(0x50, 0x60))
    data3 = _bytes(*range(0x60, 0x70))
    txns = [
        (S1Meta(bank_offset=0, fu_op_type=0x06, scenario=scenario), S2Response(dcache=data1)),
        (S1Meta(bank_offset=1, fu_op_type=0x06, scenario=scenario), S2Response(dcache=data2)),
        (S1Meta(bank_offset=2, fu_op_type=0x06, scenario=scenario), S2Response(dcache=data3)),
    ]
    await env.reset()
    await env.run_transactions(txns, gaps=[1, 2])
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=3)
    _assert_settled(env, accepted=3, compared=3, passed=3)
    records = list(env.checker.history)
    assert [r.meta.bank_offset for r in records] == [0, 1, 2]
    for record, data, offset in zip(records, (data1, data2, data3), (0, 1, 2)):
        expected = data >> (8 * offset)
        _assert_output(record, expected)
        assert record.tick == record.accepted_tick + 4


@pytest.mark.api
@pytest.mark.scenario("S-SHIFT-OFFSETS")
async def test_api_shift_offsets_all_16_compare_128_bits(env):
    """All bankOffset values 0..15 are accepted and compared bit-exactly."""
    scenario = "S-SHIFT-OFFSETS"
    data = _bytes(*range(16))
    txns = [
        (S1Meta(bank_offset=offset, fu_op_type=0x06, scenario=scenario), S2Response(dcache=data))
        for offset in range(16)
    ]
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=16)
    _assert_settled(env, accepted=16, compared=16, passed=16)
    records = list(env.checker.history)
    assert len(records) == 16
    for offset, record in enumerate(records):
        expected_shift = data >> (8 * offset)
        assert record.meta.bank_offset == offset
        assert record.expected.shift_data == expected_shift
        assert record.expected.shift_and_ext_data == (expected_shift & MASK64)
        assert record.actual.shift_data == expected_shift
        assert record.actual.shift_and_ext_data == (expected_shift & MASK64)
        assert record.tick == record.accepted_tick + 4


@pytest.mark.api
@pytest.mark.scenario("S-MERGE-PRIO")
async def test_api_merge_priority_overlaps_and_all_16_bytes(env):
    """Overlapping source masks resolve by the six-level priority per byte."""
    scenario = "S-MERGE-PRIO"
    sq_data = _bytes(0x11, *([0x00] * 15))
    uncache_data = _bytes(0x22, *([0x00] * 14), 0xEE)
    sbuffer_data = _bytes(0x33, 0, 0, 0, 0, 0, 0, 0x77, 0, 0, 0, 0, 0, 0, 0, 0xFF)
    mshr_data = _bytes(0, 0, 0, 0, 0, 0, 0, 0x44, 0x88, 0, 0, 0, 0, 0, 0, 0)
    tld_data = _repeat(0x55)
    dcache = _repeat(0xAA)
    uncache_bypass = _repeat(0xBB)
    resp1 = S2Response(
        sq=ForwardResponse(mask=0x0001, data=sq_data),
        uncache=ForwardResponse(mask=0x8001, data=uncache_data),
        sbuffer=ForwardResponse(mask=0x8081, data=sbuffer_data),
        mshr=ForwardResponse(mask=0x0180, data=mshr_data),
        tld_valid=True,
        tld_data=tld_data,
        dcache=dcache,
        uncache_bypass=uncache_bypass,
    )
    meta1 = S1Meta(bank_offset=0, fu_op_type=0x06, is_nc_replay=True, scenario=scenario)
    expected1_bytes = [0x55] * 16
    expected1_bytes[0] = 0x11   # sq beats nc at byte 0
    expected1_bytes[15] = 0xEE  # nc (isNCReplay gated) beats sbuffer at byte 15
    expected1_bytes[7] = 0x77   # sbuffer beats mshr at byte 7
    expected1_bytes[8] = 0x88   # mshr beats TLD at byte 8
    expected1 = int.from_bytes(bytes(expected1_bytes), "little")

    sq2 = _bytes(*[0x01 + index for index in range(16)])
    resp2 = S2Response(
        sq=ForwardResponse(mask=0xFFFF, data=sq2),
        uncache=ForwardResponse(mask=0xFFFF, data=_repeat(0xCC)),
        sbuffer=ForwardResponse(mask=0xFFFF, data=_repeat(0xDD)),
        mshr=ForwardResponse(mask=0xFFFF, data=_repeat(0xEE)),
        tld_valid=True,
        tld_data=_repeat(0x55),
        dcache=_repeat(0xAA),
        uncache_bypass=_repeat(0xBB),
    )
    meta2 = S1Meta(bank_offset=0, fu_op_type=0x06, is_nc_replay=True, scenario=scenario)

    await env.reset()
    await env.run_transactions([(meta1, resp1), (meta2, resp2)])
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=2)
    _assert_settled(env, accepted=2, compared=2, passed=2)
    records = list(env.checker.history)
    assert records[0].expected.shift_data == expected1
    assert records[0].actual.shift_data == expected1
    assert records[0].expected.shift_and_ext_data == (expected1 & MASK64)
    _assert_output(records[1], sq2)


@pytest.mark.api
@pytest.mark.scenario("S-MERGE-PRIO")
async def test_api_merge_priority_adjacent_overlaps_and_byte_boundaries(env):
    """Each adjacent priority pair overlaps on a distinct boundary byte."""
    scenario = "S-MERGE-PRIO"
    sq_data = _bytes(*[0x10 + i for i in range(16)])
    uncache_data = _bytes(*[0x40 + i for i in range(16)])
    sbuffer_data = _bytes(*[0x70 + i for i in range(16)])
    mshr_data = _bytes(*[0x90 + i for i in range(16)])
    tld_data = _bytes(*[0xB0 + i for i in range(16)])
    dcache = _bytes(*[0xD0 + i for i in range(16)])
    uncache_bypass = _bytes(*[0xE0 + i for i in range(16)])

    def _resp(**kwargs):
        base = {"dcache": dcache, "uncache_bypass": uncache_bypass}
        base.update(kwargs)
        return S2Response(**base)

    cases = [
        (
            "sq_over_nc_byte0",
            {"bank_offset": 0, "fu_op_type": 0x06, "is_nc_replay": True, "scenario": scenario},
            _resp(
                sq=ForwardResponse(mask=0x0001, data=sq_data),
                uncache=ForwardResponse(mask=0x0001, data=uncache_data),
            ),
        ),
        (
            "nc_over_sbuffer_byte7",
            {"bank_offset": 0, "fu_op_type": 0x06, "is_nc_replay": True, "scenario": scenario},
            _resp(
                uncache=ForwardResponse(mask=0x0080, data=uncache_data),
                sbuffer=ForwardResponse(mask=0x0080, data=sbuffer_data),
            ),
        ),
        (
            "sbuffer_over_mshr_byte8",
            {"bank_offset": 0, "fu_op_type": 0x06, "scenario": scenario},
            _resp(
                sbuffer=ForwardResponse(mask=0x0100, data=sbuffer_data),
                mshr=ForwardResponse(mask=0x0100, data=mshr_data),
            ),
        ),
        (
            "mshr_over_tld_byte15",
            {"bank_offset": 0, "fu_op_type": 0x06, "scenario": scenario},
            _resp(
                mshr=ForwardResponse(mask=0x8000, data=mshr_data),
                tld_valid=True,
                tld_data=tld_data,
            ),
        ),
        (
            "tld_over_rawdata",
            {"bank_offset": 0, "fu_op_type": 0x06, "scenario": scenario},
            _resp(tld_valid=True, tld_data=tld_data),
        ),
        (
            "sq_over_nc_all16",
            {"bank_offset": 0, "fu_op_type": 0x06, "is_nc_replay": True, "scenario": scenario},
            _resp(
                sq=ForwardResponse(mask=0xFFFF, data=sq_data),
                uncache=ForwardResponse(mask=0xFFFF, data=uncache_data),
            ),
        ),
    ]
    txns = []
    expected = []
    for _label, meta_kwargs, response in cases:
        meta = S1Meta(**meta_kwargs)
        txns.append((meta, response))
        merged = merge_data(meta, response)
        shifted = shift_right(merged, meta.bank_offset)
        expected.append(
            (shifted, extend_data(shifted, meta.fu_op_type, meta.fp_wen))
        )

    def _byte(value: int, index: int) -> int:
        return (value >> (8 * index)) & 0xFF

    # Independent source-identity controls: each overlapping byte must come
    # from the higher-priority source, not the lower one or rawData.
    assert _byte(expected[0][0], 0) == _byte(sq_data, 0)
    assert _byte(expected[1][0], 7) == _byte(uncache_data, 7)
    assert _byte(expected[2][0], 8) == _byte(sbuffer_data, 8)
    assert _byte(expected[3][0], 15) == _byte(mshr_data, 15)
    assert expected[4][0] == tld_data
    assert expected[5][0] == sq_data

    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=6)
    _assert_settled(env, accepted=6, compared=6, passed=6)
    records = list(env.checker.history)
    assert len(records) == 6
    for record, (shift, ext) in zip(records, expected):
        assert record.tick == record.accepted_tick + 4
        _assert_output(record, shift, ext)
    assert _byte(records[0].actual.shift_data, 0) == _byte(sq_data, 0)
    assert _byte(records[1].actual.shift_data, 7) == _byte(uncache_data, 7)
    assert _byte(records[2].actual.shift_data, 8) == _byte(sbuffer_data, 8)
    assert _byte(records[3].actual.shift_data, 15) == _byte(mshr_data, 15)
    assert records[4].actual.shift_data == tld_data
    assert records[5].actual.shift_data == sq_data


@pytest.mark.api
@pytest.mark.scenario("S-EXT-FPWEN-PAIR")
async def test_api_ext_fpwen_pairs_compare_nanbox_and_sign_rules(env):
    """0x02/0x04 vs 0x42/0x44 with fpWen=0/1 are paired on one data word."""
    scenario = "S-EXT-FPWEN-PAIR"
    data = 0x0123456789ABCDEFFEDCBA9870007001
    expected_map = {
        (0x02, False): _sext(data & 0xFFFF, 16),
        (0x02, True): (0xFFFFFFFFFFFF << 16) | (data & 0xFFFF),
        (0x04, False): _sext(data & 0xFFFFFFFF, 32),
        (0x04, True): (0xFFFFFFFF << 32) | (data & 0xFFFFFFFF),
        (0x42, False): _sext(data & 0xFFFF, 16),
        (0x42, True): _sext(data & 0xFFFF, 16),
        (0x44, False): _sext(data & 0xFFFFFFFF, 32),
        (0x44, True): _sext(data & 0xFFFFFFFF, 32),
    }
    pairs = [
        (0x02, False),
        (0x02, True),
        (0x04, False),
        (0x04, True),
        (0x42, False),
        (0x42, True),
        (0x44, False),
        (0x44, True),
    ]
    txns = [
        (
            S1Meta(bank_offset=0, fu_op_type=op, fp_wen=fp_wen, scenario=scenario),
            S2Response(dcache=data),
        )
        for op, fp_wen in pairs
    ]
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=8)
    _assert_settled(env, accepted=8, compared=8, passed=8)
    records = list(env.checker.history)
    assert len(records) == 8
    for record, pair in zip(records, pairs):
        expected_ext = expected_map[pair]
        assert record.expected.shift_data == data
        assert record.expected.shift_and_ext_data == expected_ext
        assert record.actual.shift_data == data
        assert record.actual.shift_and_ext_data == expected_ext


@pytest.mark.api
@pytest.mark.scenario("S-TAIL-PAIR")
async def test_api_tail_pair_merges_head_and_tail_beats(env):
    """Back-to-back head/tail pairs compare both beats and merge at tail."""
    scenario = "S-TAIL-PAIR"
    offsets = tuple(range(16))
    txns = []
    expected_head = []
    expected_tail = []
    for index, head_offset in enumerate(offsets):
        head_data = _bytes(*[(0x10 + index + i) & 0xFF for i in range(16)])
        tail_data = _bytes(*[(0x80 + index + i) & 0xFF for i in range(16)])
        txns.append(
            (
                S1Meta(
                    bank_offset=head_offset,
                    fu_op_type=0x06,
                    is_unalign_head=True,
                    scenario=scenario,
                ),
                S2Response(dcache=head_data),
            )
        )
        txns.append(
            (
                S1Meta(
                    bank_offset=0,
                    fu_op_type=0x06,
                    is_unalign_head=False,
                    scenario=scenario,
                ),
                S2Response(dcache=tail_data),
            )
        )
        head_shifted = head_data >> (8 * head_offset)
        expected_head.append(head_shifted)
        if head_offset == 0:
            expected_tail.append(head_shifted)
        else:
            shifted_tail = (tail_data << (8 * (16 - head_offset))) & MASK128
            expected_tail.append((head_shifted | shifted_tail) & MASK128)
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=32)
    _assert_settled(env, accepted=32, compared=32, passed=32)
    records = list(env.checker.history)
    assert len(records) == 32
    tail_records = [record for record in records if record.is_tail]
    assert len(tail_records) == 16
    assert [record.head_offset for record in tail_records] == list(offsets)
    for index, head_offset in enumerate(offsets):
        head_record = records[2 * index]
        tail_record = records[2 * index + 1]
        assert head_record.is_tail is False
        assert head_record.meta.bank_offset == head_offset
        assert head_record.expected.shift_data == expected_head[index]
        assert head_record.actual.shift_data == expected_head[index]
        assert tail_record.is_tail is True
        assert tail_record.head_offset == head_offset
        assert tail_record.expected.shift_data == expected_tail[index]
        assert tail_record.actual.shift_data == expected_tail[index]
        _assert_output(tail_record, expected_tail[index])


@pytest.mark.api
@pytest.mark.scenario("S-RST-INFLIGHT")
async def test_api_reset_inflight_cancels_and_recovers(env):
    """Reset cancels an accepted in-flight transaction and new work compares."""
    scenario = "S-RST-INFLIGHT"
    meta1 = S1Meta(bank_offset=0, fu_op_type=0x06, scenario=scenario)
    resp1 = S2Response(dcache=_bytes(*range(0x10, 0x20)))
    meta2 = S1Meta(bank_offset=3, fu_op_type=0x06, scenario=scenario)
    meta3 = S1Meta(bank_offset=2, fu_op_type=0x06, scenario=scenario)
    resp3 = S2Response(dcache=_bytes(*range(0x60, 0x70)))
    # Baseline setup reset carries no scenario tag; the scenario-tagged reset
    # is the later in-flight reset so the pre-reset valid beat is distinguishable.
    await env.reset()
    assert env.checker.reset_events >= 1
    assert env.checker.last_reset_context == "empty_idle"
    # One pre-reset valid beat must be compared.
    await env.offer(meta1, resp1)
    assert env.checker.accepted == 1
    assert env.checker.compared == 1
    assert env.checker.passed == 1
    # Accept a second transaction and assert reset while it is in flight (S2).
    await env.run_schedule(
        [
            CycleInput(s1_meta=meta2),
            CycleInput(reset=True, s1_meta=S1Meta.idle().with_scenario(scenario)),
            CycleInput(reset=False),
        ]
    )
    assert env.checker.accepted == 2
    assert env.checker.compared == 1
    assert env.checker.cancelled == 1
    assert env.checker.inflight_reset_events == 1
    assert env.checker.last_reset_context == "inflight"
    assert env.checker.outstanding == 0
    # A post-reset transaction must compare normally.
    await env.offer(meta3, resp3, scenario=scenario)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=3)
    _assert_settled(env, accepted=3, compared=2, passed=2, cancelled=1)
    records = list(env.checker.history)
    assert [record.meta.bank_offset for record in records] == [0, 2]
    assert records[0].actual.shift_data == resp1.dcache
    assert records[1].actual.shift_data == (resp3.dcache >> 16)


@pytest.mark.api
@pytest.mark.scenario("S-RST-EMPTY")
async def test_api_reset_empty_has_no_spurious_valid_and_new_txn_compares(env):
    """Reset during idle cycles creates no spurious compare before new work."""
    scenario = "S-RST-EMPTY"
    await env.reset(cycles=2, scenario=scenario)
    await env.run_schedule([CycleInput(), CycleInput()])
    assert env.checker.reset_events == 2
    assert env.checker.inflight_reset_events == 0
    assert env.checker.last_reset_context == "empty_idle"
    assert env.checker.accepted == 0
    assert env.checker.compared == 0
    data = _bytes(*range(0x20, 0x30))
    meta = S1Meta(bank_offset=1, fu_op_type=0x06, scenario=scenario)
    await env.offer(meta, S2Response(dcache=data), scenario=scenario)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=1)
    _assert_settled(env, accepted=1, compared=1, passed=1)
    record = env.checker.history[-1]
    assert record.expected.shift_data == (data >> 8)
    assert record.actual.shift_data == (data >> 8)


@pytest.mark.api
@pytest.mark.scenario("S-DOMAIN-LEGAL")
async def test_api_domain_legal_mixed_and_raw_only_transactions(env):
    """Legal public-port mixed and rawData-only transactions compare."""
    scenario = "S-DOMAIN-LEGAL"
    sq_data = _bytes(*[0x10 + i for i in range(16)])
    uncache_data = _bytes(*[0x40 + i for i in range(16)])
    sbuffer_data = _bytes(*[0x70 + i for i in range(16)])
    mshr_data = _bytes(*[0x90 + i for i in range(16)])
    tld_data = _bytes(*[0xB0 + i for i in range(16)])
    dcache = _bytes(*[0xD0 + i for i in range(16)])
    uncache_bypass = _bytes(*[0xE0 + i for i in range(16)])
    mixed = (
        S1Meta(bank_offset=0, fu_op_type=0x06, is_nc_replay=True, scenario=scenario),
        S2Response(
            sq=ForwardResponse(mask=0x00FF, data=sq_data),
            uncache=ForwardResponse(mask=0x0F00, data=uncache_data),
            sbuffer=ForwardResponse(mask=0x3000, data=sbuffer_data),
            mshr=ForwardResponse(mask=0x4000, data=mshr_data),
            tld_valid=True,
            tld_data=tld_data,
            dcache=dcache,
            uncache_bypass=uncache_bypass,
        ),
    )
    raw_only = (
        S1Meta(bank_offset=0, fu_op_type=0x06, scenario=scenario),
        S2Response(dcache=dcache),
    )
    expected_mixed_bytes = [0x00] * 16
    for index in range(8):
        expected_mixed_bytes[index] = (sq_data >> (8 * index)) & 0xFF
    for index in range(8, 12):
        expected_mixed_bytes[index] = (uncache_data >> (8 * index)) & 0xFF
    for index in range(12, 14):
        expected_mixed_bytes[index] = (sbuffer_data >> (8 * index)) & 0xFF
    expected_mixed_bytes[14] = (mshr_data >> (8 * 14)) & 0xFF
    expected_mixed_bytes[15] = (tld_data >> (8 * 15)) & 0xFF
    expected_mixed = int.from_bytes(bytes(expected_mixed_bytes), "little")
    await env.reset()
    await env.run_transactions([mixed, raw_only])
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=2)
    _assert_settled(env, accepted=2, compared=2, passed=2)
    records = list(env.checker.history)
    assert records[0].expected.shift_data == expected_mixed
    assert records[0].actual.shift_data == expected_mixed
    assert records[1].expected.shift_data == dcache
    assert records[1].actual.shift_data == dcache


@pytest.mark.api
@pytest.mark.scenario("S-UNKNOWN-OBS")
async def test_api_unknown_fu_op_type_observation_matches_candidate_model(env):
    """Unencoded fuOpType values observe zero extension with independent shift."""
    scenario = "S-UNKNOWN-OBS"
    data = _bytes(*range(0x30, 0x40))
    txns = [
        (S1Meta(bank_offset=0, fu_op_type=op, scenario=scenario), S2Response(dcache=data))
        for op in (0x0A, 0xFF, 0x7FF, 0xFFF)
    ]
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=4)
    _assert_settled(env, accepted=4, compared=4, passed=4)
    for record in env.checker.history:
        assert record.expected.shift_data == data
        assert record.expected.shift_and_ext_data == 0
        assert record.actual.shift_data == data
        assert record.actual.shift_and_ext_data == 0
