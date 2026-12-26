"""Real-DUT per-scenario functional tests for AMOALU.

Each active verification scenario in `ut_project/docs/spec/verification/AMOALU.md`
is exercised here with real stimulus, independent expected values from the
candidate oracle `checker.reference_amoalu` (and direct hand-computed checks
where the scenario rule is simple), full same-phase 64-bit comparison through
the transaction API, and a bounded `env.finish()` conservation check.
`S-IFACE-COMBO` is exercised here for multi-family repeat/single-input response
and in `tests/test_basic_api.py` for the minimal fixed-answer API cases.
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
LOGIC_OPERATIONS = {
    0x9: lambda a, b: a ^ b,
    0xA: lambda a, b: a | b,
    0xB: lambda a, b: a & b,
}
LOGIC_PATTERNS = (
    ("zero", 0x0000000000000000, 0x0000000000000000),
    ("all_ones", MASK64, MASK64),
    ("alternating", 0x5555555555555555, 0xAAAAAAAAAAAAAAAA),
    ("single_bit", 0x0000000000000001, 0xFFFFFFFFFFFFFFFE),
    ("other", 0x1122334455667788, 0x8877665544332211),
)
LOGIC_MASKS = (0x00, 0xFF, 0x01, 0x03, 0x07, 0x5A)


def _put_byte(value: int, lane: int, byte: int) -> int:
    shift = 8 * lane
    return (value & ~(0xFF << shift)) | ((byte & 0xFF) << shift)


def _put_halfword(value: int, lane: int, halfword: int) -> int:
    shift = 16 * lane
    return (value & ~(0xFFFF << shift)) | ((halfword & 0xFFFF) << shift)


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


async def _check_transaction(env, request: AmoaluRequest, *, expected_out: int | None = None):
    expected = (
        expected_out
        if expected_out is not None
        else reference_amoalu(request.mask, request.cmd, request.lhs, request.rhs)
    )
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
    result = env.complete(request, observation, expected_out=expected_out)
    assert result.expected_out == expected
    assert result.actual_out == observation.io_out
    if expected_out is None:
        assert result.expected_source == "reference_amoalu"
    else:
        assert result.expected_source == "fixed_independent_answer"
    return observation


def _assert_finish(summary: dict, count: int) -> None:
    assert summary == {
        "offered": count,
        "drive_completed": count,
        "observed": count,
        "checked": count,
        "sampled": count,
        "pending": 0,
    }


@pytest.mark.scenario("S-IFACE-COMBO")
async def test_scenario_iface_combo(env):
    """Pure combinational response: stable repeats and single-input changes."""
    await env.reset()
    base_vectors = (
        (0x8, 0xFF, 0x1122334455667788, 0x0102030405060708),
        (0x9, 0x5A, 0x0F0F0F0F0F0F0F0F, 0xF0F0F0F0F0F0F0F0),
        (0xA, 0x0F, 0x1122334455667788, 0x8877665544332211),
        (0xB, 0xF0, 0xF0F0F0F0F0F0F0F0, 0xAAAAAAAAAAAAAAAA),
        (0xC, 0x01, 0x0000000000000080, 0x000000000000007F),
        (0xD, 0x0C, 0x0000000000007F00, 0x0000000000008000),
        (0xE, 0x30, 0x0000000080000000, 0x000000007FFF0000),
        (0xF, 0xC0, 0x0000000100000001, 0x0000000080000000),
        (0x3, 0xF0, 0x1122334455667788, 0x99AABBCCDDEEFF00),
    )
    seen_cmds = set()
    seen_masks = set()
    changed_observed = 0
    count = 0
    for cmd, mask, lhs, rhs in base_vectors:
        base_request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
        first = await _check_transaction(env, base_request)
        second = await _check_transaction(env, base_request)
        assert first.io_out == second.io_out
        count += 2
        for changed_request in (
            AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs ^ 0xFF),
            AmoaluRequest(mask=mask ^ 0x01, cmd=cmd, lhs=lhs, rhs=rhs),
            AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs ^ 0xFF, rhs=rhs),
        ):
            expected = reference_amoalu(
                changed_request.mask,
                changed_request.cmd,
                changed_request.lhs,
                changed_request.rhs,
            )
            observation = await _check_transaction(env, changed_request)
            count += 1
            assert observation.io_out == expected
            if observation.io_out != first.io_out:
                changed_observed += 1
        seen_cmds.add(cmd)
        seen_masks.add(mask)
    assert seen_cmds == {0x8, 0x9, 0xA, 0xB, 0xC, 0xD, 0xE, 0xF, 0x3}
    assert len(seen_masks) >= 5
    assert changed_observed > 0
    summary = await env.finish()
    _assert_finish(summary, count)


@pytest.mark.scenario("S-MASK-MERGE")
async def test_scenario_mask_merge(env):
    """Byte-mask merge across all eight byte lanes and command families."""
    await env.reset()
    masks = [0x00, 0xFF, *BYTE_MASKS, 0x5A, 0xA5, 0x0F, 0xF0, 0x33, 0xCC]
    cmds = [0x8, 0x9, 0xA, 0xB, 0xC, 0xD, 0xE, 0xF, 0x3]
    lhs_logic = 0x1122334455667788
    operand_pairs = {
        0x8: (lhs_logic, 0x0101010101010101),
        0x9: (lhs_logic, MASK64 ^ lhs_logic),
        0xA: (lhs_logic, 0xAAAAAAAAAAAAAAAA),
        0xB: (lhs_logic, 0xF0F0F0F0F0F0F0F0),
        0xC: (0x7F7F7F7F7F7F7F7F, 0x0101010101010101),
        0xD: (0x0101010101010101, 0x7F7F7F7F7F7F7F7F),
        0xE: (0x7F7F7F7F7F7F7F7F, 0x0101010101010101),
        0xF: (0x0101010101010101, 0x7F7F7F7F7F7F7F7F),
        0x3: (lhs_logic, 0x99AABBCCDDEEFF00),
    }
    seen_cmds = set()
    seen_masks = set()
    merge_sources = {lane: set() for lane in range(8)}
    count = 0
    for cmd in cmds:
        lhs, rhs = operand_pairs[cmd]
        for mask in masks:
            request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
            observation = await _check_transaction(env, request)
            count += 1
            seen_cmds.add(cmd)
            seen_masks.add(mask)
            op_result = reference_amoalu(0xFF, cmd, lhs, rhs)
            for lane in range(8):
                shift = 8 * lane
                if (mask >> lane) & 1:
                    merge_sources[lane].add("op")
                    assert ((lhs >> shift) & 0xFF) != ((op_result >> shift) & 0xFF)
                else:
                    merge_sources[lane].add("lhs")
                    assert ((observation.io_out >> shift) & 0xFF) == ((lhs >> shift) & 0xFF)
            assert observation.io_out == _merge_bytes(lhs, op_result, mask)
    assert seen_cmds == set(cmds)
    assert seen_masks == set(masks)
    for lane in range(8):
        assert merge_sources[lane] == {"lhs", "op"}
    summary = await env.finish()
    _assert_finish(summary, count)


@pytest.mark.scenario("S-ADD-NARROW-P1")
async def test_scenario_add_narrow_p1(env):
    """popcount=1 8-bit lane addition across all eight byte lanes."""
    await env.reset()
    rng = random.Random(0xA00A01)
    lane_carries = {lane: set() for lane in range(8)}
    seen_masks = set()
    count = 0
    for lane, mask in enumerate(BYTE_MASKS):
        shift = 8 * lane
        cases = [
            (0x1010101010101010, 0x0101010101010101),
            (MASK64, 0x0101010101010101),
            (_put_byte(0x1020304050607080, lane, 0x7F), _put_byte(0, lane, 0x01)),
            (_put_byte(0x1122334455667788, lane, 0x00), _put_byte(0x8877665544332211, lane, 0x00)),
            (rng.getrandbits(64), rng.getrandbits(64)),
        ]
        for lhs, rhs in cases:
            request = AmoaluRequest(mask=mask, cmd=0x8, lhs=lhs, rhs=rhs)
            observation = await _check_transaction(env, request)
            count += 1
            seen_masks.add(mask)
            a = (lhs >> shift) & 0xFF
            b = (rhs >> shift) & 0xFF
            lane_carries[lane].add("lane_wrap_carry" if a + b >= 256 else "no_carry")
            assert ((observation.io_out >> shift) & 0xFF) == ((a + b) & 0xFF)
            for other in range(8):
                if other != lane:
                    other_shift = 8 * other
                    assert ((observation.io_out >> other_shift) & 0xFF) == ((lhs >> other_shift) & 0xFF)
    for mask, lhs, rhs in (
        (0x01, 0, 0),
        (0x01, MASK64, MASK64),
        (0x01, 1, 0),
    ):
        request = AmoaluRequest(mask=mask, cmd=0x8, lhs=lhs, rhs=rhs)
        await _check_transaction(env, request)
        count += 1
    assert seen_masks == set(BYTE_MASKS)
    for lane in range(8):
        assert lane_carries[lane] == {"no_carry", "lane_wrap_carry"}
    summary = await env.finish()
    _assert_finish(summary, count)


@pytest.mark.scenario("S-ADD-NARROW-P2")
async def test_scenario_add_narrow_p2(env):
    """popcount=2 16-bit lane addition across all four halfword lanes."""
    await env.reset()
    rng = random.Random(0xA00A02)
    lane_carries = {lane: set() for lane in range(4)}
    seen_masks = set()
    count = 0
    for lane, mask in enumerate(HALFWORD_MASKS):
        shift = 16 * lane
        cases = [
            (0x0001000100010001, 0x0001000100010001),
            (0x00FF00FF00FF00FF, 0x0001000100010001),
            (MASK64, 0x0001000100010001),
            (0x7FFF7FFF7FFF7FFF, 0x0001000100010001),
            (rng.getrandbits(64), rng.getrandbits(64)),
        ]
        for lhs, rhs in cases:
            request = AmoaluRequest(mask=mask, cmd=0x8, lhs=lhs, rhs=rhs)
            observation = await _check_transaction(env, request)
            count += 1
            seen_masks.add(mask)
            a = (lhs >> shift) & 0xFFFF
            b = (rhs >> shift) & 0xFFFF
            total = a + b
            if total >= 0x10000:
                carry = "lane_wrap_carry"
            elif (a & 0xFF) + (b & 0xFF) >= 0x100:
                carry = "internal_byte_carry"
            else:
                carry = "no_carry"
            lane_carries[lane].add(carry)
            assert ((observation.io_out >> shift) & 0xFFFF) == (total & 0xFFFF)
            for other in range(4):
                if other != lane:
                    other_shift = 16 * other
                    assert ((observation.io_out >> other_shift) & 0xFFFF) == ((lhs >> other_shift) & 0xFFFF)
    assert seen_masks == set(HALFWORD_MASKS)
    for lane in range(4):
        assert lane_carries[lane] == {"no_carry", "internal_byte_carry", "lane_wrap_carry"}
    summary = await env.finish()
    _assert_finish(summary, count)


@pytest.mark.scenario("S-ADD-WIDE-CARRY")
async def test_scenario_add_wide_carry(env):
    """Wide addition bit31/bit32/bit63 carry partition by mask[3]."""
    await env.reset()
    rng = random.Random(0xA00A03)
    masks = (0xFF, 0x3F, 0x8F, 0xF7, 0x37, 0x87)
    boundary_pairs = (
        (0x00000000FFFFFFFF, 0x0000000000000001),
        (0xFFFFFFFFFFFFFFFF, 0x0000000000000001),
        (0xFFFFFFFF00000000, 0xFFFFFFFFFFFFFFFF),
        (0x0000000080000000, 0x0000000080000000),
        (0x0000000100000001, 0x0000000000000001),
    )
    seen_mask3 = set()
    seen_popcounts = set()
    seen_carry_classes = set()
    count = 0
    for mask in masks:
        seen_mask3.add((mask >> 3) & 1)
        seen_popcounts.add(mask.bit_count())
        for lhs, rhs in (*boundary_pairs, (rng.getrandbits(64), rng.getrandbits(64))):
            request = AmoaluRequest(mask=mask, cmd=0x8, lhs=lhs, rhs=rhs)
            await _check_transaction(env, request)
            count += 1
            low32_carry = ((lhs & 0xFFFFFFFF) + (rhs & 0xFFFFFFFF)) >= (1 << 32)
            bit63_carry = (lhs + rhs) >= (1 << 64)
            if (mask >> 3) & 1:
                if bit63_carry:
                    cls = "bit63_carry_propagated_mask3_1"
                elif low32_carry:
                    cls = "bit31_carry_propagated_mask3_1"
                else:
                    cls = "mask3_1_no_carry"
            else:
                cls = "bit31_carry_cut_mask3_0" if low32_carry else "mask3_0_no_carry"
            seen_carry_classes.add(cls)
    cut_request = AmoaluRequest(mask=0xF7, cmd=0x8, lhs=0x00000000FFFFFFFF, rhs=1)
    assert reference_amoalu(cut_request.mask, cut_request.cmd, cut_request.lhs, cut_request.rhs) == 0x00000000FF000000
    cut_obs = await _check_transaction(env, cut_request, expected_out=0x00000000FF000000)
    count += 1
    assert cut_obs.io_out == 0x00000000FF000000
    full_request = AmoaluRequest(mask=0xFF, cmd=0x8, lhs=0x00000000FFFFFFFF, rhs=1)
    assert reference_amoalu(full_request.mask, full_request.cmd, full_request.lhs, full_request.rhs) == 0x0000000100000000
    full_obs = await _check_transaction(env, full_request, expected_out=0x0000000100000000)
    count += 1
    assert full_obs.io_out == 0x0000000100000000
    assert seen_mask3 == {0, 1}
    assert seen_popcounts == {4, 5, 6, 7, 8}
    assert seen_carry_classes == {
        "bit31_carry_cut_mask3_0",
        "mask3_0_no_carry",
        "bit31_carry_propagated_mask3_1",
        "bit63_carry_propagated_mask3_1",
        "mask3_1_no_carry",
    }
    summary = await env.finish()
    _assert_finish(summary, count)


@pytest.mark.scenario("S-ADD-ODD")
async def test_scenario_add_odd(env):
    """popcount=3 and popcount=0 addition paths (inferred open domain)."""
    await env.reset()
    rng = random.Random(0xA00A04)
    masks = (0x00, 0x07, 0x38, 0xE0)
    pairs = (
        (0x1122334455667788, 0x0102030405060708),
        (0x99AABBCCDDEEFF00, 0x0F0E0D0C0B0A0908),
    )
    seen_popcounts = set()
    seen_masks = set()
    count = 0
    for mask in masks:
        seen_popcounts.add(mask.bit_count())
        seen_masks.add(mask)
        for lhs, rhs in (*pairs, (rng.getrandbits(64), rng.getrandbits(64))):
            request = AmoaluRequest(mask=mask, cmd=0x8, lhs=lhs, rhs=rhs)
            observation = await _check_transaction(env, request)
            count += 1
            expected = lhs if mask == 0 else _merge_bytes(lhs, 0, mask)
            assert observation.io_out == expected
            for lane in range(8):
                shift = 8 * lane
                if (mask >> lane) & 1:
                    assert ((observation.io_out >> shift) & 0xFF) == 0
                else:
                    assert ((observation.io_out >> shift) & 0xFF) == ((lhs >> shift) & 0xFF)
    p3_request = AmoaluRequest(mask=0x07, cmd=0x8, lhs=0x1122334455667788, rhs=1)
    assert reference_amoalu(p3_request.mask, p3_request.cmd, p3_request.lhs, p3_request.rhs) == 0x1122334455000000
    p3_obs = await _check_transaction(env, p3_request, expected_out=0x1122334455000000)
    count += 1
    assert p3_obs.io_out == 0x1122334455000000
    p0_request = AmoaluRequest(mask=0x00, cmd=0x8, lhs=0x0123456789ABCDEF, rhs=MASK64)
    assert reference_amoalu(p0_request.mask, p0_request.cmd, p0_request.lhs, p0_request.rhs) == 0x0123456789ABCDEF
    p0_obs = await _check_transaction(env, p0_request, expected_out=0x0123456789ABCDEF)
    count += 1
    assert p0_obs.io_out == 0x0123456789ABCDEF
    assert seen_masks == set(masks)
    assert seen_popcounts == {0, 3}
    summary = await env.finish()
    _assert_finish(summary, count)


def _logic_requests(cmd: int):
    rng = random.Random(0xA00A10 + cmd)
    requests = []
    for pattern, lhs, rhs in LOGIC_PATTERNS:
        for mask in LOGIC_MASKS:
            requests.append((pattern, mask, AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)))
    for _ in range(2):
        lhs = rng.getrandbits(64)
        rhs = rng.getrandbits(64)
        requests.append(("random", 0x5A, AmoaluRequest(mask=0x5A, cmd=cmd, lhs=lhs, rhs=rhs)))
    return requests


@pytest.mark.scenario("S-LOGIC-AND")
async def test_scenario_logic_and(env):
    """Bitwise AND with byte-mask merge across boundary operands and masks."""
    await env.reset()
    seen_patterns = set()
    seen_masks = set()
    seen_popcounts = set()
    count = 0
    for pattern, mask, request in _logic_requests(0xB):
        observation = await _check_transaction(env, request)
        count += 1
        if pattern != "random":
            seen_patterns.add(pattern)
        seen_masks.add(mask)
        seen_popcounts.add(mask.bit_count())
        op_result = LOGIC_OPERATIONS[0xB](request.lhs, request.rhs)
        assert observation.io_out == _merge_bytes(request.lhs, op_result, mask)
        for lane in range(8):
            shift = 8 * lane
            expected_byte = ((op_result >> shift) & 0xFF) if (mask >> lane) & 1 else ((request.lhs >> shift) & 0xFF)
            assert ((observation.io_out >> shift) & 0xFF) == expected_byte
    assert seen_patterns == {"zero", "all_ones", "alternating", "single_bit", "other"}
    assert seen_masks == set(LOGIC_MASKS)
    assert seen_popcounts == {0, 1, 2, 3, 4, 8}
    summary = await env.finish()
    _assert_finish(summary, count)


@pytest.mark.scenario("S-LOGIC-XOR")
async def test_scenario_logic_xor(env):
    """Bitwise XOR with byte-mask merge across boundary operands and masks."""
    await env.reset()
    seen_patterns = set()
    seen_masks = set()
    seen_popcounts = set()
    count = 0
    for pattern, mask, request in _logic_requests(0x9):
        observation = await _check_transaction(env, request)
        count += 1
        if pattern != "random":
            seen_patterns.add(pattern)
        seen_masks.add(mask)
        seen_popcounts.add(mask.bit_count())
        op_result = LOGIC_OPERATIONS[0x9](request.lhs, request.rhs)
        assert observation.io_out == _merge_bytes(request.lhs, op_result, mask)
        for lane in range(8):
            shift = 8 * lane
            expected_byte = ((op_result >> shift) & 0xFF) if (mask >> lane) & 1 else ((request.lhs >> shift) & 0xFF)
            assert ((observation.io_out >> shift) & 0xFF) == expected_byte
    assert seen_patterns == {"zero", "all_ones", "alternating", "single_bit", "other"}
    assert seen_masks == set(LOGIC_MASKS)
    assert seen_popcounts == {0, 1, 2, 3, 4, 8}
    summary = await env.finish()
    _assert_finish(summary, count)


@pytest.mark.scenario("S-LOGIC-OR")
async def test_scenario_logic_or(env):
    """Bitwise OR with byte-mask merge across boundary operands and masks."""
    await env.reset()
    seen_patterns = set()
    seen_masks = set()
    seen_popcounts = set()
    count = 0
    for pattern, mask, request in _logic_requests(0xA):
        observation = await _check_transaction(env, request)
        count += 1
        if pattern != "random":
            seen_patterns.add(pattern)
        seen_masks.add(mask)
        seen_popcounts.add(mask.bit_count())
        op_result = LOGIC_OPERATIONS[0xA](request.lhs, request.rhs)
        assert observation.io_out == _merge_bytes(request.lhs, op_result, mask)
        for lane in range(8):
            shift = 8 * lane
            expected_byte = ((op_result >> shift) & 0xFF) if (mask >> lane) & 1 else ((request.lhs >> shift) & 0xFF)
            assert ((observation.io_out >> shift) & 0xFF) == expected_byte
    assert seen_patterns == {"zero", "all_ones", "alternating", "single_bit", "other"}
    assert seen_masks == set(LOGIC_MASKS)
    assert seen_popcounts == {0, 1, 2, 3, 4, 8}
    summary = await env.finish()
    _assert_finish(summary, count)


@pytest.mark.scenario("S-CMP-NARROW-P1")
async def test_scenario_cmp_narrow_p1(env):
    """popcount=1 8-bit lane compare/minmax across all eight byte lanes."""
    await env.reset()
    base_lhs = 0x1122334455667788
    base_rhs = 0x8877665544332211
    pairs = (
        (0x01, 0x02),
        (0x55, 0x55),
        (0x10, 0x05),
        (0x80, 0x7F),
        (0x7F, 0x80),
    )
    seen_cmd_lanes = set()
    seen_cmd_relations = set()
    seen_cmd_selections = set()
    seen_sign_boundary = set()
    count = 0
    for cmd in CMP_CMDS:
        signed = cmd in (0xC, 0xD)
        is_min = cmd in (0xC, 0xE)
        for lane, mask in enumerate(BYTE_MASKS):
            shift = 8 * lane
            for a, b in pairs:
                lhs = _put_byte(base_lhs, lane, a)
                rhs = _put_byte(base_rhs, lane, b)
                request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
                observation = await _check_transaction(env, request)
                count += 1
                seen_cmd_lanes.add((cmd, lane))
                less = _less_than(a, b, 8, signed)
                selected_is_lhs = (is_min and less) or ((not is_min) and (not less))
                selected_byte = a if selected_is_lhs else b
                assert ((observation.io_out >> shift) & 0xFF) == selected_byte
                for other in range(8):
                    if other != lane:
                        other_shift = 8 * other
                        assert ((observation.io_out >> other_shift) & 0xFF) == ((lhs >> other_shift) & 0xFF)
                seen_cmd_selections.add((cmd, "lhs" if selected_is_lhs else "rhs"))
                if less:
                    relation = "lhs_lt_rhs"
                elif a == b:
                    relation = "lhs_eq_rhs"
                else:
                    relation = "lhs_gt_rhs"
                seen_cmd_relations.add((cmd, relation))
                if (a, b) in ((0x80, 0x7F), (0x7F, 0x80)):
                    seen_sign_boundary.add(cmd)
    assert seen_cmd_lanes == {(cmd, lane) for cmd in CMP_CMDS for lane in range(8)}
    assert seen_cmd_relations == {
        (cmd, rel) for cmd in CMP_CMDS for rel in ("lhs_lt_rhs", "lhs_eq_rhs", "lhs_gt_rhs")
    }
    assert seen_cmd_selections == {(cmd, sel) for cmd in CMP_CMDS for sel in ("lhs", "rhs")}
    assert seen_sign_boundary == set(CMP_CMDS)
    summary = await env.finish()
    _assert_finish(summary, count)


@pytest.mark.scenario("S-CMP-NARROW-P2")
async def test_scenario_cmp_narrow_p2(env):
    """popcount=2 16-bit lane compare/minmax across all four halfword lanes."""
    await env.reset()
    base_lhs = 0x1122334455667788
    base_rhs = 0x8877665544332211
    pairs = (
        (0x0001, 0x0002),
        (0x1234, 0x1234),
        (0x0010, 0x0005),
        (0x8000, 0x7FFF),
        (0x7FFF, 0x8000),
    )
    seen_cmd_lanes = set()
    seen_cmd_relations = set()
    seen_cmd_selections = set()
    seen_sign_boundary = set()
    count = 0
    for cmd in CMP_CMDS:
        signed = cmd in (0xC, 0xD)
        is_min = cmd in (0xC, 0xE)
        for lane, mask in enumerate(HALFWORD_MASKS):
            shift = 16 * lane
            for a, b in pairs:
                lhs = _put_halfword(base_lhs, lane, a)
                rhs = _put_halfword(base_rhs, lane, b)
                request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
                observation = await _check_transaction(env, request)
                count += 1
                seen_cmd_lanes.add((cmd, lane))
                less = _less_than(a, b, 16, signed)
                selected_is_lhs = (is_min and less) or ((not is_min) and (not less))
                selected_value = a if selected_is_lhs else b
                assert ((observation.io_out >> shift) & 0xFFFF) == selected_value
                for other in range(4):
                    if other != lane:
                        other_shift = 16 * other
                        assert ((observation.io_out >> other_shift) & 0xFFFF) == ((lhs >> other_shift) & 0xFFFF)
                seen_cmd_selections.add((cmd, "lhs" if selected_is_lhs else "rhs"))
                if less:
                    relation = "lhs_lt_rhs"
                elif a == b:
                    relation = "lhs_eq_rhs"
                else:
                    relation = "lhs_gt_rhs"
                seen_cmd_relations.add((cmd, relation))
                if (a, b) in ((0x8000, 0x7FFF), (0x7FFF, 0x8000)):
                    seen_sign_boundary.add(cmd)
    assert seen_cmd_lanes == {(cmd, lane) for cmd in CMP_CMDS for lane in range(4)}
    assert seen_cmd_relations == {
        (cmd, rel) for cmd in CMP_CMDS for rel in ("lhs_lt_rhs", "lhs_eq_rhs", "lhs_gt_rhs")
    }
    assert seen_cmd_selections == {(cmd, sel) for cmd in CMP_CMDS for sel in ("lhs", "rhs")}
    assert seen_sign_boundary == set(CMP_CMDS)
    summary = await env.finish()
    _assert_finish(summary, count)


@pytest.mark.scenario("S-CMP-WIDE-64")
async def test_scenario_cmp_wide_64(env):
    """64-bit compare/minmax when popcount>=4 and mask[4]=1."""
    await env.reset()
    masks = (0xF0, 0xFF, 0x1F)
    pairs = (
        (0x0000000000000001, 0x0000000000000002),
        (0x1122334455667788, 0x1122334455667788),
        (0x0000000000000010, 0x0000000000000005),
        (0x8000000000000000, 0x7FFFFFFFFFFFFFFF),
        (0x7FFFFFFFFFFFFFFF, 0x8000000000000000),
        (0x0000000100000001, 0x0000000100000002),
        (0x0000000200000000, 0x0000000100000000),
    )
    seen_relations = set()
    seen_selections = set()
    seen_sign_boundary = set()
    count = 0
    for cmd in CMP_CMDS:
        signed = cmd in (0xC, 0xD)
        is_min = cmd in (0xC, 0xE)
        for mask in masks:
            assert (mask & 0x10) != 0 and mask.bit_count() >= 4
            for lhs, rhs in pairs:
                request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
                observation = await _check_transaction(env, request)
                count += 1
                less = _less_than(lhs, rhs, 64, signed)
                selected_is_lhs = (is_min and less) or ((not is_min) and (not less))
                selected = lhs if selected_is_lhs else rhs
                assert observation.io_out == _merge_bytes(lhs, selected, mask)
                for lane in range(8):
                    shift = 8 * lane
                    expected_byte = ((selected >> shift) & 0xFF) if (mask >> lane) & 1 else ((lhs >> shift) & 0xFF)
                    assert ((observation.io_out >> shift) & 0xFF) == expected_byte
                if less:
                    relation = "lhs_lt_rhs"
                elif lhs == rhs:
                    relation = "lhs_eq_rhs"
                else:
                    relation = "lhs_gt_rhs"
                seen_relations.add((cmd, relation))
                seen_selections.add((cmd, "lhs" if selected_is_lhs else "rhs"))
                if (lhs, rhs) in (
                    (0x8000000000000000, 0x7FFFFFFFFFFFFFFF),
                    (0x7FFFFFFFFFFFFFFF, 0x8000000000000000),
                ):
                    seen_sign_boundary.add(cmd)
    assert seen_relations == {
        (cmd, rel) for cmd in CMP_CMDS for rel in ("lhs_lt_rhs", "lhs_eq_rhs", "lhs_gt_rhs")
    }
    assert seen_selections == {(cmd, sel) for cmd in CMP_CMDS for sel in ("lhs", "rhs")}
    assert seen_sign_boundary == set(CMP_CMDS)
    summary = await env.finish()
    _assert_finish(summary, count)


@pytest.mark.scenario("S-CMP-WIDE-32")
async def test_scenario_cmp_wide_32(env):
    """Low-32-bit compare/minmax when popcount>=4 and mask[4]=0."""
    await env.reset()
    masks = (0x0F, 0x2F, 0xC3, 0x4F, 0x4B)
    pairs = (
        ("lt_u_dist", 0xFFFFFFFF00000001, 0x0000000000000002),
        ("lt_s_dist", 0x0000000000000001, 0xFFFFFFFF00000002),
        ("eq_high_diff", 0x12345678ABCDEF01, 0x9ABCDEF0ABCDEF01),
        ("gt_dist", 0x0000000000000005, 0x7FFFFFFF00000001),
        ("sign_hi", 0x0000000080000000, 0x000000007FFFFFFF),
        ("sign_lo", 0x000000007FFFFFFF, 0x0000000080000000),
    )
    seen_relations = set()
    seen_selections = set()
    seen_wide_select = set()
    seen_sign_boundary = set()
    obs_by_key = {}
    count = 0
    for cmd in CMP_CMDS:
        signed = cmd in (0xC, 0xD)
        is_min = cmd in (0xC, 0xE)
        for mask in masks:
            assert (mask & 0x10) == 0 and mask.bit_count() >= 4
            mask2 = (mask >> 2) & 1
            for pair_name, lhs, rhs in pairs:
                request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
                observation = await _check_transaction(env, request)
                count += 1
                a32 = lhs & 0xFFFFFFFF
                b32 = rhs & 0xFFFFFFFF
                less = _less_than(a32, b32, 32, signed)
                selected_is_lhs = (is_min and less) or ((not is_min) and (not less))
                selected = lhs if selected_is_lhs else rhs
                assert observation.io_out == _merge_bytes(lhs, selected, mask)
                for lane in range(8):
                    shift = 8 * lane
                    expected_byte = ((selected >> shift) & 0xFF) if (mask >> lane) & 1 else ((lhs >> shift) & 0xFF)
                    assert ((observation.io_out >> shift) & 0xFF) == expected_byte
                if less:
                    relation = "lhs_lt_rhs"
                elif a32 == b32:
                    relation = "lhs_eq_rhs"
                else:
                    relation = "lhs_gt_rhs"
                seen_relations.add((cmd, relation))
                seen_selections.add((cmd, "lhs" if selected_is_lhs else "rhs"))
                seen_wide_select.add((cmd, mask2))
                if (a32, b32) in ((0x80000000, 0x7FFFFFFF), (0x7FFFFFFF, 0x80000000)):
                    seen_sign_boundary.add(cmd)
                obs_by_key[(cmd, pair_name, mask)] = observation
    for cmd in CMP_CMDS:
        for pair_name, _, _ in pairs:
            obs_4f = obs_by_key[(cmd, pair_name, 0x4F)]
            obs_4b = obs_by_key[(cmd, pair_name, 0x4B)]
            assert (obs_4f.io_out & ~(0xFF << 16)) == (obs_4b.io_out & ~(0xFF << 16))
    assert seen_relations == {
        (cmd, rel) for cmd in CMP_CMDS for rel in ("lhs_lt_rhs", "lhs_eq_rhs", "lhs_gt_rhs")
    }
    assert seen_selections == {(cmd, sel) for cmd in CMP_CMDS for sel in ("lhs", "rhs")}
    assert seen_wide_select == {(cmd, m2) for cmd in CMP_CMDS for m2 in (0, 1)}
    assert seen_sign_boundary == set(CMP_CMDS)
    summary = await env.finish()
    _assert_finish(summary, count)


@pytest.mark.scenario("S-CMP-ODD")
async def test_scenario_cmp_odd(env):
    """popcount=0/3 compare less=0 path (inferred open domain)."""
    await env.reset()
    rng = random.Random(0xA00A13)
    masks = (0x00, 0x07, 0x38, 0xE0)
    pairs = (
        (0x1122334455667788, 0x99AABBCCDDEEFF00),
        (0x99AABBCCDDEEFF00, 0x1122334455667788),
    )
    seen_cmd_popcounts = set()
    seen_selections = set()
    count = 0
    for cmd in CMP_CMDS:
        is_min = cmd in (0xC, 0xE)
        for mask in masks:
            pc = mask.bit_count()
            assert pc in (0, 3)
            for lhs, rhs in (*pairs, (rng.getrandbits(64), rng.getrandbits(64))):
                request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
                observation = await _check_transaction(env, request)
                count += 1
                selected = rhs if is_min else lhs
                assert observation.io_out == _merge_bytes(lhs, selected, mask)
                for lane in range(8):
                    shift = 8 * lane
                    expected_byte = ((selected >> shift) & 0xFF) if (mask >> lane) & 1 else ((lhs >> shift) & 0xFF)
                    assert ((observation.io_out >> shift) & 0xFF) == expected_byte
                seen_cmd_popcounts.add((cmd, pc))
                seen_selections.add((cmd, "rhs" if is_min else "lhs"))
    p3_request = AmoaluRequest(mask=0x07, cmd=0xC, lhs=0x1122334455667788, rhs=0x99AABBCCDDEEFF00)
    assert reference_amoalu(p3_request.mask, p3_request.cmd, p3_request.lhs, p3_request.rhs) == 0x1122334455EEFF00
    p3_obs = await _check_transaction(env, p3_request, expected_out=0x1122334455EEFF00)
    count += 1
    assert p3_obs.io_out == 0x1122334455EEFF00
    p0_request = AmoaluRequest(mask=0x00, cmd=0xD, lhs=0x0123456789ABCDEF, rhs=0)
    assert reference_amoalu(p0_request.mask, p0_request.cmd, p0_request.lhs, p0_request.rhs) == 0x0123456789ABCDEF
    p0_obs = await _check_transaction(env, p0_request, expected_out=0x0123456789ABCDEF)
    count += 1
    assert p0_obs.io_out == 0x0123456789ABCDEF
    assert seen_cmd_popcounts == {(cmd, pc) for cmd in CMP_CMDS for pc in (0, 3)}
    assert seen_selections == {
        (cmd, "rhs" if cmd in (0xC, 0xE) else "lhs") for cmd in CMP_CMDS
    }
    summary = await env.finish()
    _assert_finish(summary, count)


@pytest.mark.scenario("S-CMD-DEFAULT")
async def test_scenario_cmd_default(env):
    """Default command fallback 0x0..0x7 returns rhs with byte-mask merge."""
    await env.reset()
    mask_modes = (0x00, 0xFF, 0x01, 0x5A)
    lhs = 0x1122334455667788
    rhs = 0x99AABBCCDDEEFF00
    seen_cmd_masks = set()
    seen_distinct = set()
    count = 0
    for cmd in range(8):
        for mask in mask_modes:
            request = AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
            observation = await _check_transaction(env, request)
            count += 1
            assert observation.io_out == _merge_bytes(lhs, rhs, mask)
            for lane in range(8):
                shift = 8 * lane
                expected_byte = ((rhs >> shift) & 0xFF) if (mask >> lane) & 1 else ((lhs >> shift) & 0xFF)
                assert ((observation.io_out >> shift) & 0xFF) == expected_byte
            seen_cmd_masks.add((cmd, mask))
            seen_distinct.add("lhs_ne_rhs")
        same_lhs = 0xA5A5A5A5A5A5A5A5
        same_request = AmoaluRequest(mask=0xF0, cmd=cmd, lhs=same_lhs, rhs=same_lhs)
        same_observation = await _check_transaction(env, same_request)
        count += 1
        assert same_observation.io_out == same_lhs
        seen_distinct.add("lhs_eq_rhs")
    assert seen_cmd_masks == {(cmd, mask) for cmd in range(8) for mask in mask_modes}
    assert seen_distinct == {"lhs_ne_rhs", "lhs_eq_rhs"}
    summary = await env.finish()
    _assert_finish(summary, count)
