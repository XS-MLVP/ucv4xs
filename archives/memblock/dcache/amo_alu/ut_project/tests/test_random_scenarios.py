"""Constrained-random real-DUT scenario tests for AMOALU.

These tests supplement the directed boundary and cross-product tests in
`tests/test_scenarios.py`.  Every applicable active verification scenario
uses a deterministic stimulus stream derived from the requested ToffeeUT seed
(`ut_seed`, declared through the root fixture and passed to `XSeed` before
constructing the native DUT), applies only inputs from that scenario's
declared domain, compares the full 64-bit `io_out` against both the candidate
reference model and a local scenario-semantics calculation, and settles every
offered/observed/checked/sampled obligation through `env.finish()`.

Deferred or unobservable scenarios (S-ADD-NARROW-MISALIGNED,
S-CMP-NARROW-NONCONTIG, S-UNMASKED) are intentionally not sampled here; their
status and reasons are recorded in the stage evidence random strategies.
"""

from __future__ import annotations

import random

import pytest
from toffee import XEventKind, XPhase

from checker import reference_amoalu
from transactions import AmoaluRequest

MASK64 = (1 << 64) - 1
BYTE_MASKS = tuple(1 << i for i in range(8))
HALFWORD_MASKS = (0x03, 0x0C, 0x30, 0xC0)
CMP_CMDS = (0xC, 0xD, 0xE, 0xF)
ALL_CMDS = (0x8, 0x9, 0xA, 0xB, 0xC, 0xD, 0xE, 0xF, 0x3)
IFACE_CMDS = (0x8, 0x9, 0xA, 0xB, 0xC, 0xD, 0xE, 0xF, 0x3)
LOGIC_MASKS = (0x00, 0xFF, 0x01, 0x03, 0x5A)
ODD_MASKS = (0x00, 0x07, 0x38, 0xE0)
MASK_MERGE_MASKS = (
    0x00,
    0xFF,
    *BYTE_MASKS,
    0x03,
    0x0C,
    0x30,
    0xC0,
    0x0F,
    0xF0,
    0x5A,
    0xA5,
    0x33,
    0xCC,
)
IFACE_MASKS = MASK_MERGE_MASKS

WIDE_MASK3 = {
    0: tuple(m for m in range(256) if m.bit_count() >= 4 and not (m & 0x08)),
    1: tuple(m for m in range(256) if m.bit_count() >= 4 and (m & 0x08)),
}
WIDE_CMP64_MASKS = tuple(
    m for m in range(256) if m.bit_count() >= 4 and (m & 0x10)
)
WIDE_CMP32_MASKS_BY_MASK2 = {
    m2: tuple(
        m
        for m in range(256)
        if m.bit_count() >= 4 and not (m & 0x10) and ((m >> 2) & 1) == m2
    )
    for m2 in (0, 1)
}


def _merge_bytes(lhs: int, result: int, mask: int) -> int:
    out = 0
    for lane in range(8):
        shift = 8 * lane
        source = result if (mask >> lane) & 1 else lhs
        out |= ((source >> shift) & 0xFF) << shift
    return out


def _signed_value(value: int, width: int) -> int:
    sign = 1 << (width - 1)
    return value - (1 << width) if value & sign else value


def _less_than(a: int, b: int, width: int, signed: bool) -> bool:
    if signed:
        return _signed_value(a, width) < _signed_value(b, width)
    return a < b


def _add_result(mask: int, lhs: int, rhs: int) -> int:
    popcount = mask.bit_count()
    if popcount == 1:
        result = 0
        for lane in range(8):
            shift = 8 * lane
            lane_sum = (
                ((lhs >> shift) & 0xFF) + ((rhs >> shift) & 0xFF)
            ) & 0xFF
            result |= lane_sum << shift
        return result
    if popcount == 2:
        result = 0
        for lane in range(4):
            shift = 16 * lane
            lane_sum = (
                ((lhs >> shift) & 0xFFFF) + ((rhs >> shift) & 0xFFFF)
            ) & 0xFFFF
            result |= lane_sum << shift
        return result
    if popcount >= 4:
        operand_mask = MASK64 if (mask & 0x08) else (MASK64 ^ (1 << 31))
        return ((lhs & operand_mask) + (rhs & operand_mask)) & MASK64
    return 0


def _cmp_result(mask: int, cmd: int, lhs: int, rhs: int) -> int:
    signed = cmd in (0xC, 0xD)
    is_min = cmd in (0xC, 0xE)
    popcount = mask.bit_count()
    if popcount == 1:
        lane = (mask & -mask).bit_length() - 1
        shift = 8 * lane
        less = _less_than(
            (lhs >> shift) & 0xFF,
            (rhs >> shift) & 0xFF,
            8,
            signed,
        )
    elif popcount == 2:
        less = False
        for lane in range(4):
            if (mask >> (2 * lane)) & 1:
                shift = 16 * lane
                less = less or _less_than(
                    (lhs >> shift) & 0xFFFF,
                    (rhs >> shift) & 0xFFFF,
                    16,
                    signed,
                )
    elif popcount >= 4:
        if mask & 0x10:
            less = _less_than(lhs, rhs, 64, signed)
        else:
            less = _less_than(lhs & 0xFFFFFFFF, rhs & 0xFFFFFFFF, 32, signed)
    else:
        less = False
    return lhs if less == is_min else rhs


def _direct_expected(mask: int, cmd: int, lhs: int, rhs: int) -> int:
    if cmd == 0x8:
        result = _add_result(mask, lhs, rhs)
    elif cmd == 0x9:
        result = lhs ^ rhs
    elif cmd == 0xA:
        result = lhs | rhs
    elif cmd == 0xB:
        result = lhs & rhs
    elif cmd in CMP_CMDS:
        result = _cmp_result(mask, cmd, lhs, rhs)
    else:
        result = rhs
    return _merge_bytes(lhs, result, mask)


async def _check(env, request: AmoaluRequest, direct_expected: int):
    reference_expected = reference_amoalu(
        request.mask, request.cmd, request.lhs, request.rhs
    )
    assert reference_expected == direct_expected
    offer = await env.offer(request)
    assert offer.emitted is True
    assert offer.accepted is True
    assert offer.accept_event.kind is XEventKind.COMB_STABLE
    observation = await env.respond(offer)
    assert observation.io_mask == request.mask
    assert observation.io_cmd == request.cmd
    assert observation.io_lhs == request.lhs
    assert observation.io_rhs == request.rhs
    assert observation.phase is XPhase.COMB_STABLE
    assert observation.kind is XEventKind.COMB_STABLE
    result = env.complete(request, observation)
    assert result.expected_out == direct_expected
    assert result.actual_out == observation.io_out == direct_expected
    assert result.expected_source == "reference_amoalu"
    return observation


async def _finish(env, count: int) -> None:
    assert await env.finish() == {
        "offered": count,
        "drive_completed": count,
        "observed": count,
        "checked": count,
        "sampled": count,
        "pending": 0,
    }


@pytest.mark.random
@pytest.mark.scenario("S-IFACE-COMBO")
async def test_random_scenario_iface_combo(env, ut_seed):
    """Random input vectors plus same-vector repeat and single-byte changes."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0x1FACE)
    count = 0
    changed_observed = 0
    for index in range(12):
        cmd = IFACE_CMDS[index % len(IFACE_CMDS)]
        mask = rng.choice(IFACE_MASKS)
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
        first = await _check(
            env, request, _direct_expected(mask, cmd, lhs, rhs)
        )
        count += 1
        second = await _check(
            env, request, _direct_expected(mask, cmd, lhs, rhs)
        )
        count += 1
        assert first.io_out == second.io_out
        lane = rng.randrange(8)
        shift = 8 * lane
        if rng.randrange(2) == 0:
            changed = AmoaluRequest(
                mask=mask, cmd=cmd, lhs=lhs ^ (0xFF << shift), rhs=rhs
            )
        else:
            changed = AmoaluRequest(
                mask=mask, cmd=cmd, lhs=lhs, rhs=rhs ^ (0xFF << shift)
            )
        changed_obs = await _check(
            env,
            changed,
            _direct_expected(changed.mask, changed.cmd, changed.lhs, changed.rhs),
        )
        count += 1
        if changed_obs.io_out != first.io_out:
            changed_observed += 1
    assert changed_observed > 0
    await _finish(env, count)


@pytest.mark.random
@pytest.mark.scenario("S-MASK-MERGE")
async def test_random_scenario_mask_merge(env, ut_seed):
    """Random operands and declared mask modes across all command families."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0x2FACE)
    count = 0
    for index in range(32):
        cmd = ALL_CMDS[index % len(ALL_CMDS)]
        mask = rng.choice(MASK_MERGE_MASKS)
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, cmd, lhs, rhs))
        count += 1
    await _finish(env, count)


@pytest.mark.random
@pytest.mark.scenario("S-ADD-NARROW-P1")
async def test_random_scenario_add_narrow_p1(env, ut_seed):
    """popcount=1 8-bit lane addition with random operands and byte masks."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0x3FACE)
    count = 0
    for _ in range(32):
        mask = rng.choice(BYTE_MASKS)
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=0x8, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, 0x8, lhs, rhs))
        count += 1
    await _finish(env, count)


@pytest.mark.random
@pytest.mark.scenario("S-ADD-NARROW-P2")
async def test_random_scenario_add_narrow_p2(env, ut_seed):
    """popcount=2 aligned 16-bit lane addition with random operands and masks."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0x4FACE)
    count = 0
    for _ in range(32):
        mask = rng.choice(HALFWORD_MASKS)
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=0x8, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, 0x8, lhs, rhs))
        count += 1
    await _finish(env, count)


@pytest.mark.random
@pytest.mark.scenario("S-ADD-WIDE-CARRY")
async def test_random_scenario_add_wide_carry(env, ut_seed):
    """popcount>=4 wide addition covering mask[3]=0 and mask[3]=1."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0x5FACE)
    count = 0
    seen_mask3 = set()
    seen_popcounts = set()
    for index in range(32):
        mask3 = index & 1
        mask = rng.choice(WIDE_MASK3[mask3])
        assert mask.bit_count() >= 4 and ((mask >> 3) & 1) == mask3
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=0x8, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, 0x8, lhs, rhs))
        count += 1
        seen_mask3.add(mask3)
        seen_popcounts.add(mask.bit_count())
    assert seen_mask3 == {0, 1}
    assert seen_popcounts <= {4, 5, 6, 7, 8}
    await _finish(env, count)


@pytest.mark.scenario("S-ADD-ODD")
@pytest.mark.random
async def test_random_scenario_add_odd(env, ut_seed):
    """Random operands under the declared popcount=0/3 representative masks."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0x6FACE)
    count = 0
    seen_popcounts = set()
    for _ in range(24):
        mask = rng.choice(ODD_MASKS)
        seen_popcounts.add(mask.bit_count())
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=0x8, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, 0x8, lhs, rhs))
        count += 1
    assert seen_popcounts == {0, 3}
    await _finish(env, count)


@pytest.mark.random
@pytest.mark.scenario("S-LOGIC-AND")
async def test_random_scenario_logic_and(env, ut_seed):
    """Random operands and declared mask modes for bitwise AND."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0x7FACE)
    count = 0
    for _ in range(24):
        mask = rng.choice(LOGIC_MASKS)
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=0xB, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, 0xB, lhs, rhs))
        count += 1
    await _finish(env, count)


@pytest.mark.random
@pytest.mark.scenario("S-LOGIC-XOR")
async def test_random_scenario_logic_xor(env, ut_seed):
    """Random operands and declared mask modes for bitwise XOR."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0x8FACE)
    count = 0
    for _ in range(24):
        mask = rng.choice(LOGIC_MASKS)
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=0x9, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, 0x9, lhs, rhs))
        count += 1
    await _finish(env, count)


@pytest.mark.random
@pytest.mark.scenario("S-LOGIC-OR")
async def test_random_scenario_logic_or(env, ut_seed):
    """Random operands and declared mask modes for bitwise OR."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0x9FACE)
    count = 0
    for _ in range(24):
        mask = rng.choice(LOGIC_MASKS)
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=0xA, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, 0xA, lhs, rhs))
        count += 1
    await _finish(env, count)


@pytest.mark.random
@pytest.mark.scenario("S-CMP-NARROW-P1")
async def test_random_scenario_cmp_narrow_p1(env, ut_seed):
    """Random 8-bit lane compare/minmax across byte masks and commands."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0xAFACE)
    count = 0
    for index in range(32):
        cmd = CMP_CMDS[index % len(CMP_CMDS)]
        mask = rng.choice(BYTE_MASKS)
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, cmd, lhs, rhs))
        count += 1
    await _finish(env, count)


@pytest.mark.random
@pytest.mark.scenario("S-CMP-NARROW-P2")
async def test_random_scenario_cmp_narrow_p2(env, ut_seed):
    """Random 16-bit lane compare/minmax across aligned halfword masks."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0xBFACE)
    count = 0
    for index in range(32):
        cmd = CMP_CMDS[index % len(CMP_CMDS)]
        mask = rng.choice(HALFWORD_MASKS)
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, cmd, lhs, rhs))
        count += 1
    await _finish(env, count)


@pytest.mark.random
@pytest.mark.scenario("S-CMP-WIDE-64")
async def test_random_scenario_cmp_wide_64(env, ut_seed):
    """Random 64-bit compare/minmax for popcount>=4 masks with mask[4]=1."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0xCFACE)
    count = 0
    for index in range(32):
        cmd = CMP_CMDS[index % len(CMP_CMDS)]
        mask = rng.choice(WIDE_CMP64_MASKS)
        assert mask.bit_count() >= 4 and (mask & 0x10)
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, cmd, lhs, rhs))
        count += 1
    await _finish(env, count)


@pytest.mark.random
@pytest.mark.scenario("S-CMP-WIDE-32")
async def test_random_scenario_cmp_wide_32(env, ut_seed):
    """Random low-32-bit compare/minmax with mask[4]=0 and mask[2]=0/1."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0xDFACE)
    count = 0
    seen_mask2 = set()
    for index in range(32):
        cmd = CMP_CMDS[index % len(CMP_CMDS)]
        mask2 = index & 1
        mask = rng.choice(WIDE_CMP32_MASKS_BY_MASK2[mask2])
        assert mask.bit_count() >= 4 and not (mask & 0x10)
        assert ((mask >> 2) & 1) == mask2
        seen_mask2.add(mask2)
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, cmd, lhs, rhs))
        count += 1
    assert seen_mask2 == {0, 1}
    await _finish(env, count)


@pytest.mark.random
@pytest.mark.scenario("S-CMP-ODD")
async def test_random_scenario_cmp_odd(env, ut_seed):
    """Random operands under popcount=0/3 representative compare masks."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0xEFACE)
    count = 0
    seen_popcounts = set()
    for index in range(24):
        cmd = CMP_CMDS[index % len(CMP_CMDS)]
        mask = rng.choice(ODD_MASKS)
        seen_popcounts.add(mask.bit_count())
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, cmd, lhs, rhs))
        count += 1
    assert seen_popcounts == {0, 3}
    await _finish(env, count)


@pytest.mark.random
@pytest.mark.scenario("S-CMD-DEFAULT")
async def test_random_scenario_cmd_default(env, ut_seed):
    """Random operands and declared mask modes across default commands 0..7."""
    await env.reset()
    rng = random.Random(ut_seed ^ 0xFFACE)
    count = 0
    for index in range(24):
        cmd = index % 8
        mode = rng.randrange(4)
        if mode == 0:
            mask = 0x00
        elif mode == 1:
            mask = 0xFF
        elif mode == 2:
            mask = rng.choice(BYTE_MASKS)
        else:
            mask = rng.choice((0x0F, 0xF0, 0x5A, 0xA5, 0x33, 0xCC))
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
        await _check(env, request, _direct_expected(mask, cmd, lhs, rhs))
        count += 1
    await _finish(env, count)
