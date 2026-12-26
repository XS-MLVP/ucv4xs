"""Constrained-random real-DUT scenario tests for LoadUnitDataPath.

Each test derives a reproducible `random.Random` stream from the managed
runner seed (`--toffee-ut-seed`, also passed to the native Verilator
constructor by the root fixture).  Random stimulus is used only where it
expands the input, history or combination space of a declared
verification-spec scenario; expected values still come from the independent
`model.py` functions and are checked on every shadow S3 valid beat by the
environment checker.

No test reads DUT internals or drives raw pins.  All design requirements stay
inferred/open because no independent owner contract was provided at task
start; a PASS here means agreement with the candidate model, not confirmed ISA
correctness.
"""

from __future__ import annotations

import hashlib
import random

import pytest

from model import (
    EXT_PASS64,
    EXT_SIGN8,
    EXT_ZERO8,
    EXT_ZERO16,
    EXT_ZERO32,
    extend_data,
    extension_class,
    merge_data,
    shift_right,
    tail_merge,
)
from transactions import MASK64, ForwardResponse, S1Meta, S2Response

MASK128 = (1 << 128) - 1

# Encoded fuOpType values covered by the candidate 9-class table.
ENCODED_OPS = (
    0x00,
    0x40,
    0x10,
    0x50,
    0x12,
    0x52,
    0x72,
    0x14,
    0x54,
    0x74,
    0x06,
    0x46,
    0x02,
    0x04,
    0x42,
    0x44,
)
FPWEN_SENSITIVE_OPS = (0x02, 0x04, 0x42, 0x44)
BOUNDARY_OFFSETS = (0, 1, 8, 15)
REPLAY_COMBOS = ((False, False), (True, False), (False, True), (True, True))
EXT_WIDTH = {
    "zero8": 8,
    "zero16": 16,
    "zero32": 32,
    "pass64": 64,
    "sign8": 8,
    "sign16": 16,
    "sign32": 32,
    "nanbox16": 16,
    "nanbox32": 32,
}
LEGAL_EXT_COMBOS = tuple(
    [(op, False) for op in (*sorted(EXT_ZERO8), *sorted(EXT_ZERO16), *sorted(EXT_ZERO32), *sorted(EXT_PASS64), *sorted(EXT_SIGN8))]
    + [
        (0x02, False),
        (0x02, True),
        (0x04, False),
        (0x04, True),
        (0x42, False),
        (0x42, True),
        (0x44, False),
        (0x44, True),
    ]
)


def _rng(seed: int, name: str) -> random.Random:
    digest = hashlib.sha256(f"LoadUnitDataPath:{name}:{seed}".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _rand128(rng: random.Random, *, nonzero: bool = False) -> int:
    value = rng.getrandbits(128)
    if nonzero and value == 0:
        value = 1
    return value & MASK128


def _rand_meta(
    rng: random.Random,
    scenario: str,
    *,
    bank_offset: int | None = None,
    is_unalign_head: bool = False,
) -> S1Meta:
    op = rng.choice(ENCODED_OPS)
    fp_wen = rng.choice((False, True)) if op in FPWEN_SENSITIVE_OPS else False
    return S1Meta(
        bank_offset=rng.randrange(16) if bank_offset is None else bank_offset,
        fu_op_type=op,
        fp_wen=fp_wen,
        is_nc_replay=rng.choice((False, True)),
        is_mmio_replay=rng.choice((False, True)),
        is_unalign_head=is_unalign_head,
        scenario=scenario,
    )


def _rand_response(rng: random.Random) -> S2Response:
    return S2Response(
        sq=ForwardResponse(mask=rng.getrandbits(16), data=_rand128(rng)),
        sbuffer=ForwardResponse(mask=rng.getrandbits(16), data=_rand128(rng)),
        uncache=ForwardResponse(mask=rng.getrandbits(16), data=_rand128(rng)),
        mshr=ForwardResponse(mask=rng.getrandbits(16), data=_rand128(rng)),
        tld_valid=rng.choice((False, True)),
        tld_data=_rand128(rng),
        uncache_bypass=_rand128(rng),
        dcache=_rand128(rng),
    )


def _expected_non_tail(meta: S1Meta, response: S2Response) -> tuple[int, int]:
    shifted = shift_right(merge_data(meta, response), meta.bank_offset)
    return shifted, extend_data(shifted, meta.fu_op_type, meta.fp_wen)


def _ext_scenario(op: int, fp_wen: bool) -> str:
    kind = extension_class(op, fp_wen)
    if kind in ("zero8", "zero16", "zero32"):
        return "S-EXT-ZERO"
    if kind in ("sign8", "sign16", "sign32"):
        return "S-EXT-SIGN"
    if kind == "pass64":
        return "S-EXT-PASS64"
    if kind in ("nanbox16", "nanbox32"):
        return "S-EXT-NANBOX"
    raise AssertionError(f"unexpected encoded extension class {kind!r} for 0x{op:02X}/{fp_wen}")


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


def _assert_non_tail_records(env, txns) -> None:
    records = list(env.checker.history)
    assert len(records) == len(txns)
    for (meta, response), record in zip(txns, records):
        assert record.tick == record.accepted_tick + 4
        assert record.is_tail is False
        assert record.meta.bank_offset == meta.bank_offset
        assert record.meta.fu_op_type == meta.fu_op_type
        assert record.meta.fp_wen == meta.fp_wen
        assert record.meta.is_nc_replay == meta.is_nc_replay
        assert record.meta.is_mmio_replay == meta.is_mmio_replay
        assert record.response == response
        expected_shift, expected_ext = _expected_non_tail(meta, response)
        assert record.expected.shift_data == expected_shift
        assert record.expected.shift_and_ext_data == expected_ext
        assert record.actual.shift_data == expected_shift
        assert record.actual.shift_and_ext_data == expected_ext
        assert (record.actual.shift_and_ext_data >> 64) == 0


@pytest.mark.random
@pytest.mark.scenario("S-PIPE-B2B")
async def test_random_pipe_b2b_varied_sequences(env, requested_seed):
    """Random back-to-back legal transactions keep identity, latency and outputs."""
    scenario = "S-PIPE-B2B"
    rng = _rng(requested_seed, "pipe-b2b")
    count = 24
    txns = [(_rand_meta(rng, scenario), _rand_response(rng)) for _ in range(count)]
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=count)
    _assert_settled(env, accepted=count, compared=count, passed=count)
    _assert_non_tail_records(env, txns)


@pytest.mark.random
@pytest.mark.scenario("S-PIPE-BUBBLE")
async def test_random_pipe_bubble_gaps(env, requested_seed):
    """Random single/multi bubbles preserve identity and add no valid beats."""
    scenario = "S-PIPE-BUBBLE"
    rng = _rng(requested_seed, "pipe-bubble")
    count = 16
    gaps = [rng.choice((1, 2, 3)) for _ in range(count - 1)]
    gaps[0] = 1
    gaps[1] = 2
    txns = [(_rand_meta(rng, scenario), _rand_response(rng)) for _ in range(count)]
    await env.reset()
    await env.run_transactions(txns, gaps=gaps)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=count)
    _assert_settled(env, accepted=count, compared=count, passed=count)
    _assert_non_tail_records(env, txns)


@pytest.mark.random
@pytest.mark.scenario("S-MERGE-PRIO")
async def test_random_merge_priority_combinations(env, requested_seed):
    """Random overlapping masks/data across all six merge priority sources."""
    scenario = "S-MERGE-PRIO"
    rng = _rng(requested_seed, "merge-prio")
    count = 24
    txns = []
    overlap_seen = False
    for index in range(count):
        if index == 0:
            masks = [0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF]
        else:
            masks = [rng.getrandbits(16) for _ in range(4)]
            if not any(masks):
                masks[rng.randrange(4)] = 1 << rng.randrange(16)
        if any(masks[a] & masks[b] for a in range(4) for b in range(a + 1, 4)):
            overlap_seen = True
        response = S2Response(
            sq=ForwardResponse(mask=masks[0], data=_rand128(rng)),
            sbuffer=ForwardResponse(mask=masks[1], data=_rand128(rng)),
            uncache=ForwardResponse(mask=masks[2], data=_rand128(rng)),
            mshr=ForwardResponse(mask=masks[3], data=_rand128(rng)),
            tld_valid=rng.choice((False, True)),
            tld_data=_rand128(rng),
            dcache=_rand128(rng),
            uncache_bypass=_rand128(rng),
        )
        meta = S1Meta(
            bank_offset=0,
            fu_op_type=0x06,
            is_nc_replay=True,
            is_mmio_replay=False,
            scenario=scenario,
        )
        txns.append((meta, response))
    assert overlap_seen
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=count)
    _assert_settled(env, accepted=count, compared=count, passed=count)
    _assert_non_tail_records(env, txns)


@pytest.mark.random
@pytest.mark.scenario("S-MERGE-NC-MMIO")
async def test_random_merge_nc_mmio_pairs(env, requested_seed):
    """Random uncache masks with paired NC/MMIO replay controls."""
    scenario = "S-MERGE-NC-MMIO"
    rng = _rng(requested_seed, "merge-nc-mmio")
    groups = 4
    txns = []
    group_starts = []
    for _ in range(groups):
        byte_index = rng.randrange(16)
        mask = 1 << byte_index
        uncache_bypass = _rand128(rng, nonzero=True)
        dcache = _rand128(rng, nonzero=True)
        if dcache == uncache_bypass:
            dcache ^= 1
        uncache_data = _rand128(rng)
        shift = 8 * byte_index
        replacement = (((uncache_bypass >> shift) & 0xFF) ^ 0xFF) << shift
        uncache_data = (uncache_data & ~(0xFF << shift)) | replacement
        response = S2Response(
            uncache=ForwardResponse(mask=mask, data=uncache_data),
            uncache_bypass=uncache_bypass,
            dcache=dcache,
        )
        group_starts.append(len(txns))
        for nc_replay, mmio_replay in ((True, False), (False, True), (False, False)):
            meta = S1Meta(
                bank_offset=0,
                fu_op_type=0x06,
                is_nc_replay=nc_replay,
                is_mmio_replay=mmio_replay,
                scenario=scenario,
            )
            txns.append((meta, response))
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=len(txns))
    _assert_settled(env, accepted=len(txns), compared=len(txns), passed=len(txns))
    _assert_non_tail_records(env, txns)
    records = list(env.checker.history)
    for start in group_starts:
        meta_nc, response = txns[start]
        meta_mmio, _ = txns[start + 1]
        meta_dcache, _ = txns[start + 2]
        expected_nc = merge_data(meta_nc, response)
        expected_mmio = merge_data(meta_mmio, response)
        expected_dcache = merge_data(meta_dcache, response)
        assert expected_mmio == response.uncache_bypass
        assert expected_dcache == response.dcache
        assert expected_nc != expected_mmio
        assert records[start].actual.shift_data == expected_nc
        assert records[start + 1].actual.shift_data == expected_mmio
        assert records[start + 2].actual.shift_data == expected_dcache


@pytest.mark.random
@pytest.mark.scenario("S-MERGE-RAW-SEL")
async def test_random_merge_raw_selection(env, requested_seed):
    """Random rawData words across all four replay selection combinations."""
    scenario = "S-MERGE-RAW-SEL"
    rng = _rng(requested_seed, "merge-raw-sel")
    groups = 4
    txns = []
    for _ in range(groups):
        dcache = _rand128(rng, nonzero=True)
        uncache_bypass = _rand128(rng, nonzero=True)
        if dcache == uncache_bypass:
            uncache_bypass ^= 1
        response = S2Response(dcache=dcache, uncache_bypass=uncache_bypass)
        for nc_replay, mmio_replay in REPLAY_COMBOS:
            meta = S1Meta(
                bank_offset=0,
                fu_op_type=0x06,
                is_nc_replay=nc_replay,
                is_mmio_replay=mmio_replay,
                scenario=scenario,
            )
            txns.append((meta, response))
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=len(txns))
    _assert_settled(env, accepted=len(txns), compared=len(txns), passed=len(txns))
    _assert_non_tail_records(env, txns)
    records = list(env.checker.history)
    for index, (meta, response) in enumerate(txns):
        selected = (
            response.uncache_bypass
            if (meta.is_nc_replay or meta.is_mmio_replay)
            else response.dcache
        )
        assert records[index].actual.shift_data == selected


@pytest.mark.random
@pytest.mark.scenario("S-MERGE-TLD")
async def test_random_merge_tld_partial_and_gate(env, requested_seed):
    """Random TLD/forward data with forced partial/whole and valid=0 controls."""
    scenario = "S-MERGE-TLD"
    rng = _rng(requested_seed, "merge-tld")
    txns = []
    partial_flags = []
    for index in range(8):
        if index == 0:
            masks = [0x00FF, 0, 0, 0]
        elif index == 1:
            masks = [0, 0, 0, 0]
        else:
            masks = [rng.getrandbits(16) for _ in range(4)]
        union = masks[0] | masks[1] | masks[2] | masks[3]
        partial_flags.append(0 < union < 0xFFFF)
        response = S2Response(
            sq=ForwardResponse(mask=masks[0], data=_rand128(rng)),
            sbuffer=ForwardResponse(mask=masks[1], data=_rand128(rng)),
            uncache=ForwardResponse(mask=masks[2], data=_rand128(rng)),
            mshr=ForwardResponse(mask=masks[3], data=_rand128(rng)),
            tld_valid=True,
            tld_data=_rand128(rng),
            dcache=_rand128(rng),
            uncache_bypass=_rand128(rng),
        )
        meta = S1Meta(
            bank_offset=0,
            fu_op_type=0x06,
            is_nc_replay=True,
            is_mmio_replay=False,
            scenario=scenario,
        )
        txns.append((meta, response))
    assert any(partial_flags)
    negative_start = len(txns)
    for _ in range(4):
        tld_data = _rand128(rng, nonzero=True)
        dcache = _rand128(rng, nonzero=True)
        if dcache == tld_data:
            dcache ^= 1
        meta = S1Meta(bank_offset=0, fu_op_type=0x06, scenario=scenario)
        response = S2Response(tld_valid=False, tld_data=tld_data, dcache=dcache)
        txns.append((meta, response))
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=len(txns))
    _assert_settled(env, accepted=len(txns), compared=len(txns), passed=len(txns))
    _assert_non_tail_records(env, txns)
    records = list(env.checker.history)
    for index in range(negative_start, len(txns)):
        _, response = txns[index]
        assert records[index].actual.shift_data == response.dcache
        assert records[index].actual.shift_data != response.tld_data


@pytest.mark.random
@pytest.mark.scenario("S-MERGE-NO-RESP")
async def test_random_merge_no_response_raw_only(env, requested_seed):
    """Random rawData with mask=0/TLD valid=0 and nonzero residual forwardData."""
    scenario = "S-MERGE-NO-RESP"
    rng = _rng(requested_seed, "merge-no-resp")
    count = 12
    txns = []
    for _ in range(count):
        nc_replay = rng.choice((False, True))
        mmio_replay = rng.choice((False, True))
        dcache = _rand128(rng, nonzero=True)
        uncache_bypass = _rand128(rng, nonzero=True)
        if dcache == uncache_bypass:
            uncache_bypass ^= 1
        response = S2Response(
            sq=ForwardResponse(mask=0, data=_rand128(rng, nonzero=True)),
            sbuffer=ForwardResponse(mask=0, data=_rand128(rng, nonzero=True)),
            uncache=ForwardResponse(mask=0, data=_rand128(rng, nonzero=True)),
            mshr=ForwardResponse(mask=0, data=_rand128(rng, nonzero=True)),
            tld_valid=False,
            tld_data=_rand128(rng, nonzero=True),
            dcache=dcache,
            uncache_bypass=uncache_bypass,
        )
        meta = S1Meta(
            bank_offset=0,
            fu_op_type=0x06,
            is_nc_replay=nc_replay,
            is_mmio_replay=mmio_replay,
            scenario=scenario,
        )
        txns.append((meta, response))
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=count)
    _assert_settled(env, accepted=count, compared=count, passed=count)
    _assert_non_tail_records(env, txns)
    records = list(env.checker.history)
    for index, (meta, response) in enumerate(txns):
        selected = (
            response.uncache_bypass
            if (meta.is_nc_replay or meta.is_mmio_replay)
            else response.dcache
        )
        assert records[index].actual.shift_data == selected


@pytest.mark.random
@pytest.mark.scenario("S-SHIFT-PATTERNS")
async def test_random_shift_patterns_boundary_offsets(env, requested_seed):
    """Random 128-bit data words across boundary offsets with independent shift."""
    scenario = "S-SHIFT-PATTERNS"
    rng = _rng(requested_seed, "shift-patterns")
    count = 16
    txns = []
    for index in range(count):
        offset = BOUNDARY_OFFSETS[index % len(BOUNDARY_OFFSETS)]
        data = _rand128(rng)
        if index % 8 == 0:
            data |= 1 << 127
        elif index % 8 == 1:
            data &= ~(1 << 127)
        meta = S1Meta(bank_offset=offset, fu_op_type=0x06, scenario=scenario)
        txns.append((meta, S2Response(dcache=data)))
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=count)
    _assert_settled(env, accepted=count, compared=count, passed=count)
    _assert_non_tail_records(env, txns)
    records = list(env.checker.history)
    for index, (meta, response) in enumerate(txns):
        expected_shift = shift_right(response.dcache, meta.bank_offset)
        assert records[index].expected.shift_data == expected_shift
        assert records[index].actual.shift_data == expected_shift
        assert records[index].actual.shift_and_ext_data == (expected_shift & MASK64)


@pytest.mark.random
@pytest.mark.scenario("S-TAIL-PAIR")
async def test_random_tail_pairs(env, requested_seed):
    """Random head/tail data and offsets with candidate tail-merge model."""
    scenario = "S-TAIL-PAIR"
    rng = _rng(requested_seed, "tail-pair")
    pairs = 16
    txns = []
    expected = []
    for _ in range(pairs):
        head_offset = rng.randrange(16)
        tail_offset = rng.randrange(16)
        head_data = _rand128(rng)
        tail_data = _rand128(rng)
        head_meta = S1Meta(
            bank_offset=head_offset,
            fu_op_type=0x06,
            is_unalign_head=True,
            scenario=scenario,
        )
        tail_meta = S1Meta(
            bank_offset=tail_offset,
            fu_op_type=0x06,
            is_unalign_head=False,
            scenario=scenario,
        )
        txns.append((head_meta, S2Response(dcache=head_data)))
        txns.append((tail_meta, S2Response(dcache=tail_data)))
        head_shifted = shift_right(head_data, head_offset)
        tail_shifted = tail_merge(head_shifted, tail_data, head_offset)
        expected.append((head_offset, tail_offset, head_shifted, tail_shifted))
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=len(txns))
    _assert_settled(env, accepted=len(txns), compared=len(txns), passed=len(txns))
    records = list(env.checker.history)
    assert len(records) == len(txns)
    for index, (head_offset, tail_offset, head_shifted, tail_shifted) in enumerate(expected):
        head_record = records[2 * index]
        tail_record = records[2 * index + 1]
        assert head_record.tick == head_record.accepted_tick + 4
        assert tail_record.tick == tail_record.accepted_tick + 4
        assert head_record.is_tail is False
        assert head_record.meta.bank_offset == head_offset
        assert head_record.expected.shift_data == head_shifted
        assert head_record.actual.shift_data == head_shifted
        assert head_record.actual.shift_and_ext_data == (head_shifted & MASK64)
        assert tail_record.is_tail is True
        assert tail_record.head_offset == head_offset
        assert tail_record.meta.bank_offset == tail_offset
        assert tail_record.expected.shift_data == tail_shifted
        assert tail_record.actual.shift_data == tail_shifted
        assert tail_record.actual.shift_and_ext_data == (tail_shifted & MASK64)
        assert (tail_record.actual.shift_and_ext_data >> 64) == 0


@pytest.mark.random
@pytest.mark.scenario("S-EXT-ZERO", "S-EXT-SIGN", "S-EXT-PASS64", "S-EXT-NANBOX")
async def test_random_ext_encoded_classes(env, requested_seed):
    """Random data and sign boundaries across all encoded extension classes."""
    rng = _rng(requested_seed, "ext-encoded")
    count = 32
    txns = []
    for index in range(count):
        op, fp_wen = LEGAL_EXT_COMBOS[index % len(LEGAL_EXT_COMBOS)]
        kind = extension_class(op, fp_wen)
        width = EXT_WIDTH[kind]
        data = _rand128(rng)
        sign_mask = 1 << (width - 1)
        if index % 2:
            data |= sign_mask
        else:
            data &= ~sign_mask
        scenario = _ext_scenario(op, fp_wen)
        meta = S1Meta(
            bank_offset=0,
            fu_op_type=op,
            fp_wen=fp_wen,
            scenario=scenario,
        )
        txns.append((meta, S2Response(dcache=data)))
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=count)
    _assert_settled(env, accepted=count, compared=count, passed=count)
    _assert_non_tail_records(env, txns)
    records = list(env.checker.history)
    for index, (meta, response) in enumerate(txns):
        kind = extension_class(meta.fu_op_type, meta.fp_wen)
        actual_ext = records[index].actual.shift_and_ext_data
        assert actual_ext == extend_data(response.dcache, meta.fu_op_type, meta.fp_wen)
        assert (actual_ext >> 64) == 0
        width = EXT_WIDTH[kind]
        low = response.dcache & ((1 << width) - 1)
        if kind.startswith("zero"):
            assert actual_ext == low
        elif kind == "pass64":
            assert actual_ext == (response.dcache & MASK64)
        elif kind.startswith("nanbox"):
            high_ones = ((1 << 64) - 1) ^ ((1 << width) - 1)
            assert actual_ext == (high_ones | low)
        else:
            sign = low >> (width - 1)
            expected_sign = (((MASK64 << width) & MASK64) | low) if sign else low
            assert actual_ext == expected_sign


@pytest.mark.random
@pytest.mark.scenario("S-EXT-FPWEN-PAIR")
async def test_random_ext_fpwen_pairs(env, requested_seed):
    """Random data words with paired 0x02/0x04 and 0x42/0x44 fpWen controls."""
    scenario = "S-EXT-FPWEN-PAIR"
    rng = _rng(requested_seed, "ext-fpwen-pairs")
    words = []
    for index in range(4):
        data = _rand128(rng)
        if index % 2 == 0:
            data &= ~(1 << 15)
            data &= ~(1 << 31)
        else:
            data |= (1 << 15) | (1 << 31)
        words.append(data)
    pairs = (
        (0x02, False),
        (0x02, True),
        (0x04, False),
        (0x04, True),
        (0x42, False),
        (0x42, True),
        (0x44, False),
        (0x44, True),
    )
    txns = []
    for data in words:
        for op, fp_wen in pairs:
            meta = S1Meta(
                bank_offset=0,
                fu_op_type=op,
                fp_wen=fp_wen,
                scenario=scenario,
            )
            txns.append((meta, S2Response(dcache=data)))
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=len(txns))
    _assert_settled(env, accepted=len(txns), compared=len(txns), passed=len(txns))
    _assert_non_tail_records(env, txns)
    records = list(env.checker.history)
    stride = len(pairs)
    for word_index in range(len(words)):
        base = word_index * stride
        assert (
            records[base + 4].actual.shift_and_ext_data
            == records[base + 5].actual.shift_and_ext_data
        )
        assert (
            records[base + 6].actual.shift_and_ext_data
            == records[base + 7].actual.shift_and_ext_data
        )
        if word_index % 2 == 0:
            assert (
                records[base + 0].actual.shift_and_ext_data
                != records[base + 1].actual.shift_and_ext_data
            )
            assert (
                records[base + 2].actual.shift_and_ext_data
                != records[base + 3].actual.shift_and_ext_data
            )
        else:
            assert (
                records[base + 0].actual.shift_and_ext_data
                == records[base + 1].actual.shift_and_ext_data
            )
            assert (
                records[base + 2].actual.shift_and_ext_data
                == records[base + 3].actual.shift_and_ext_data
            )


@pytest.mark.random
@pytest.mark.scenario("S-DOMAIN-LEGAL")
async def test_random_domain_legal_mixed_and_raw_only(env, requested_seed):
    """Random legal public-port mixed-response and rawData-only transactions."""
    scenario = "S-DOMAIN-LEGAL"
    rng = _rng(requested_seed, "domain-legal")
    txns = []
    mixed_target = 8
    raw_target = 8
    for _ in range(mixed_target):
        meta = _rand_meta(rng, scenario)
        response = _rand_response(rng)
        has_forward = (
            response.sq.mask
            or response.sbuffer.mask
            or response.uncache.mask
            or response.mshr.mask
            or response.tld_valid
        )
        if not has_forward:
            response = S2Response(
                sq=ForwardResponse(
                    mask=1 << rng.randrange(16), data=_rand128(rng)
                ),
                sbuffer=response.sbuffer,
                uncache=response.uncache,
                mshr=response.mshr,
                tld_valid=response.tld_valid,
                tld_data=response.tld_data,
                dcache=response.dcache,
                uncache_bypass=response.uncache_bypass,
            )
        txns.append((meta, response))
    for _ in range(raw_target):
        meta = _rand_meta(rng, scenario)
        response = S2Response(
            dcache=_rand128(rng),
            uncache_bypass=_rand128(rng),
        )
        txns.append((meta, response))
    await env.reset()
    await env.run_transactions(txns)
    await env.finish(timeout_cycles=4, observe_cycles=2, min_accepted=len(txns))
    _assert_settled(env, accepted=len(txns), compared=len(txns), passed=len(txns))
    _assert_non_tail_records(env, txns)
    records = list(env.checker.history)
    mixed = 0
    raw_only = 0
    for index, (meta, response) in enumerate(txns):
        has_forward = (
            response.sq.mask
            or response.sbuffer.mask
            or response.uncache.mask
            or response.mshr.mask
            or response.tld_valid
        )
        if has_forward:
            mixed += 1
        else:
            raw_only += 1
            selected = (
                response.uncache_bypass
                if (meta.is_nc_replay or meta.is_mmio_replay)
                else response.dcache
            )
            assert records[index].actual.shift_data == shift_right(
                selected, meta.bank_offset
            )
    assert mixed >= mixed_target
    assert raw_only >= raw_target
