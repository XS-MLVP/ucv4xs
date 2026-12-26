"""Constrained-random real DUT scenario tests for LoadUnitS0.

Randomness expands only the input/history/combination spaces that the
verification specification leaves to constrained random (section 4): the
50/64-bit ldin address arithmetic, the 12-bit ldin opcode/mask space, wide
per-lane payload fields with multi-lane competition, the 7-bit ring-age
ordering space, and multi-cycle pipeline/backpressure/reset history.  Finite
control truth tables stay covered by the directed scenario tests.

All payloads stay inside the exported candidate-legal port widths (basis:
inferred; R-LEGAL-DOMAIN is not confirmed).  Every rising-edge snapshot is
compared against the independent reference_oracle.py model by the shared
snapshot consumer; each test also calls check_snapshots/check_perf and
finish_clean completion accounting.  The Python stimulus RNG is derived from
the requested pytest seed (toffee_ut_seed) so a targeted run and the full run
use the same seed.
"""

from __future__ import annotations

import asyncio
import random

import pytest

from env.monitor import snapshot_value
from reference_oracle import check_perf, check_snapshots, ring_greater, sext12
from scenario_support import (
    active_lanes,
    assert_all_offered_accepted,
    concurrent_offers,
    finish_clean,
    offer_payload,
    payload,
    reset_env,
)
from transactions import LANE_FIELD_WIDTHS, LANE_NAMES, SOURCES

LOW50_MASK = (1 << 50) - 1
MASK64 = (1 << 64) - 1
CANDIDATE_INSTR_TYPE = (0, 1, 4)
CANDIDATE_PFT_TYPE = (0, 1, 2)


def _seed(pytestconfig) -> int:
    return int(pytestconfig.getoption("toffee_ut_seed"))


def _rng(seed: int, tag: int) -> random.Random:
    return random.Random((seed << 12) ^ tag)


def _biased_bits(rng: random.Random, width: int, boundaries: tuple[int, ...]) -> int:
    if rng.random() < 0.45:
        return rng.choice(boundaries) & ((1 << width) - 1)
    return rng.getrandbits(width)


def _random_lane_payload(lane: str, rng: random.Random) -> dict[str, int]:
    """Build a complete random candidate-legal payload for one lane."""
    widths = LANE_FIELD_WIDTHS[lane]
    data: dict[str, int] = {}
    for name, width in widths.items():
        if name == "accessType_instrType":
            data[name] = rng.choice(CANDIDATE_INSTR_TYPE)
        elif name == "accessType_pftType":
            data[name] = rng.choice(CANDIDATE_PFT_TYPE)
        elif name == "fuOpType":
            low = rng.choice((0x0, 0x1, 0x2, 0x5, rng.randrange(16)))
            high = rng.getrandbits(width - 4) << 4
            data[name] = (high | low) & ((1 << width) - 1)
        else:
            data[name] = rng.getrandbits(width)
    return payload(lane, **data)


async def _offer_with_optional_backpressure(
    env,
    rng: random.Random,
    items: list[tuple[str, dict[str, int]]],
    *,
    force_backpressure: bool = False,
):
    """Offer one request batch, sometimes held under ready=0 then released."""
    use_backpressure = force_backpressure or rng.random() < 0.4
    if not use_backpressure:
        handles = await concurrent_offers(env, items)
        assert all(handle.accepted for handle in handles)
        return handles, False

    await env.set_dcache_req_ready(0)
    tasks = [
        env.submit(lane, data, uid=index)
        for index, (lane, data) in enumerate(items)
    ]
    await env.advance_cycles(rng.randint(1, 2))
    for task in tasks:
        assert not task.done(), "request must not be accepted while dcacheReq_ready=0"
    blocked = env.last_snapshot
    assert blocked is not None
    assert snapshot_value(blocked, "inputs.dcache_req_ready") == 0
    assert snapshot_value(blocked, "outputs.pipe_out.valid") == 0
    await env.set_dcache_req_ready(1)
    handles = await asyncio.gather(*tasks)
    assert all(handle.accepted for handle in handles)
    return handles, True


@pytest.mark.random
@pytest.mark.scenario("S-LANE-LDIN-ADDR")
async def test_random_ldin_address_arithmetic(env, pytestconfig):
    """Random full-width src_0/imm arithmetic with boundary-biased values."""
    rng = _rng(_seed(pytestconfig), 0xA11CE)
    start = await reset_env(env)
    src_boundaries = (
        0, 1, LOW50_MASK - 1, LOW50_MASK, 1 << 50,
        (3 << 50) | 0x1234, 1 << 63, MASK64,
    )
    imm_boundaries = (
        0, 1, 0x7FF, 0x800, 0xFFF, 0x1000,
        0xFFFF_FFFF_FFFF_F000, 0x8000_0000_0000_0000, MASK64,
    )
    cases = []
    for idx in range(24):
        src_0 = _biased_bits(rng, 64, src_boundaries)
        imm = _biased_bits(rng, 64, imm_boundaries)
        fu = rng.choice((0x2, 0x3, 0x4, 0x5, rng.randrange(16)))
        cases.append((src_0, imm, fu))

    count = 0
    for idx, (src_0, imm, fu) in enumerate(cases):
        if idx == 7:
            await env.set_lrq_alloc_index(rng.randrange(64))
        data = payload(
            "ldin", src_0=src_0, imm=imm, fuOpType=fu,
            robIdx_value=(0x20 + idx) & 0xFF,
            pdest=(idx * 7) & 0xFF,
            lqIdx_flag=idx & 1,
            lqIdx_value=(idx * 13) & 0x7F,
            rfWen=idx & 1,
            fpWen=(idx >> 1) & 1,
        )
        if idx in (5, 16):
            handles, _ = await _offer_with_optional_backpressure(
                env, rng, [("ldin", data)], force_backpressure=True
            )
            handle = handles[0]
        else:
            handle = await offer_payload(env, "ldin", data)
        assert handle.accepted and handle.source == "ldin"
        response = await env.receive(handle)
        assert response.valid == 1 and response.tick == handle.tick
        count += 1

    snaps = assert_all_offered_accepted(env, start, count)
    models = check_snapshots(snaps, ("pipe_out",))
    accepted = [m for m in models if m.pipe_in_valid and m.arb_source == "ldin"]
    assert len(accepted) == count
    # Non-vacuity: random inputs reach high-bit truncation, sign extension and wrap.
    assert any(m.state.lanes["ldin"].bits["src_0"] >> 50 for m in accepted)
    assert any(m.state.lanes["ldin"].bits["imm"] & 0x800 for m in accepted)
    assert any(m.state.lanes["ldin"].bits["imm"] >> 12 for m in accepted)
    assert any(
        ((m.state.lanes["ldin"].bits["src_0"] & LOW50_MASK)
         + sext12(m.state.lanes["ldin"].bits["imm"])) < 0
        or ((m.state.lanes["ldin"].bits["src_0"] & LOW50_MASK)
            + sext12(m.state.lanes["ldin"].bits["imm"])) >= (1 << 50)
        for m in accepted
    ), "random address cases did not exercise a 50-bit carry/wrap"
    assert any(
        m.state.dcache_req_ready == 0 and m.pipe_in_valid == 0 for m in models
    )
    await finish_clean(env)


@pytest.mark.random
@pytest.mark.scenario("S-LANE-LDIN-OP")
async def test_random_ldin_opcode_and_mask(env, pytestconfig):
    """Random 12-bit fuOpType, offsets and lrq index across the mask/opcode table."""
    rng = _rng(_seed(pytestconfig), 0x0F0C)
    start = await reset_env(env)
    cases: list[int] = []
    # Two random upper-bit opcodes per size, covering both prefetch parities.
    for size in range(8):
        for parity in (0, 1):
            upper = rng.getrandbits(8) << 4
            cases.append((upper | (size << 1) | parity) & 0xFFF)
    # Fully random 12-bit opcodes expand beyond the directed 0..15 table.
    cases.extend(rng.randrange(1 << 12) for _ in range(12))
    rng.shuffle(cases)

    count = 0
    for idx, fu in enumerate(cases):
        if idx % 3 == 0:
            await env.set_lrq_alloc_index(rng.randrange(64))
        src_0 = rng.getrandbits(64) if rng.random() < 0.6 else (
            rng.randrange(0x10000) + rng.choice((0, 1, 7, 15))
        )
        imm = rng.choice((0, 1, 0x7FF, 0x800, 0xFFF, rng.getrandbits(64)))
        data = payload(
            "ldin", fuOpType=fu, src_0=src_0, imm=imm,
            robIdx_value=(0x10 + idx) & 0xFF,
            pdest=(0x80 + idx) & 0xFF,
            lqIdx_flag=idx & 1,
            lqIdx_value=(idx * 5) & 0x7F,
            rfWen=(idx >> 1) & 1,
            fpWen=idx & 1,
        )
        if idx in (9, 20):
            handles, _ = await _offer_with_optional_backpressure(
                env, rng, [("ldin", data)], force_backpressure=True
            )
            handle = handles[0]
        else:
            handle = await offer_payload(env, "ldin", data)
        assert handle.accepted and handle.source == "ldin"
        response = await env.receive(handle)
        assert response.valid == 1 and response.tick == handle.tick
        count += 1

    snaps = assert_all_offered_accepted(env, start, count)
    models = check_snapshots(snaps, ("pipe_out",))
    accepted = [m for m in models if m.pipe_in_valid and m.arb_source == "ldin"]
    assert len(accepted) == count
    fu_values = {m.state.lanes["ldin"].bits["fuOpType"] for m in accepted}
    assert {((fu >> 1) & 0x7) for fu in fu_values} == set(range(8))
    assert any(fu >= 16 for fu in fu_values), "random fuOpType did not expand past 0..15"
    assert any(fu & 1 for fu in fu_values) and any((fu & 1) == 0 for fu in fu_values)
    assert {m.expected["pipe_out.bits.mask"] == 0 for m in accepted} == {True, False}
    assert any(
        ((m.state.lanes["ldin"].bits["fuOpType"] & 1) == 0)
        and m.expected["pipe_out.bits.size"] >= 2
        and (m.expected["pipe_out.bits.vaddr"] & 0xF) != 0
        for m in accepted
    ), "random cases did not exercise a shifted/truncated size>=2 mask"
    assert any(m.state.lrq_alloc_index == 0 for m in accepted)
    assert any(m.state.lrq_alloc_index != 0 for m in accepted)
    assert any(
        m.state.dcache_req_ready == 0 and m.pipe_in_valid == 0 for m in models
    )
    await finish_clean(env)


@pytest.mark.random
@pytest.mark.scenario("S-LANE-FIELDS")
async def test_random_lane_fields_and_multi_lane_competition(env, pytestconfig):
    """Random wide payloads across single-lane and multi-lane competitions."""
    rng = _rng(_seed(pytestconfig), 0x1A4E)
    start = await reset_env(env)
    rounds: list[list[tuple[str, dict[str, int]]]] = []

    for lane in ("unalign_tail", "fast_replay", "ldin"):
        rounds.append([(lane, _random_lane_payload(lane, rng))])
    for entrance in (0x02, 0x00):
        data = _random_lane_payload("replay", rng)
        data["entrance"] = (data["entrance"] & 0xFD) | entrance
        rounds.append([("replay", data)])

    subsets = (
        ("unalign_tail", "replay", "fast_replay", "ldin"),
        ("replay", "fast_replay", "ldin"),
        ("fast_replay", "ldin"),
        ("unalign_tail", "ldin"),
        ("replay", "ldin"),
        ("unalign_tail", "replay"),
    )
    for subset in subsets:
        rounds.append([(lane, _random_lane_payload(lane, rng)) for lane in subset])
    rng.shuffle(rounds)

    total = 0
    backpressure_rounds = 0
    for items in rounds:
        handles, used_bp = await _offer_with_optional_backpressure(env, rng, items)
        total += len(items)
        backpressure_rounds += int(used_bp)
    assert backpressure_rounds >= 1

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(snaps)
    accepted = [m for m in models if m.pipe_in_valid]
    assert {m.arb_source for m in accepted} == set(SOURCES)
    assert any(len(active_lanes(s)) >= 2 for s in snaps)
    assert any(
        m.state.dcache_req_ready == 0 and m.pipe_in_valid == 0 for m in models
    )
    await finish_clean(env)


@pytest.mark.random
@pytest.mark.scenario("S-ORDER-SPLIT", "S-ORDER-YOUNG")
async def test_random_order_ring_age_and_younger_drop(env, pytestconfig):
    """Random 7-bit lqIdx/flag ring-age pairs with replay hi/lo and ldin."""
    rng = _rng(_seed(pytestconfig), 0x0A9E)
    start = await reset_env(env)
    boundary_values = (0, 1, 2, 3, 63, 64, 125, 126, 127)

    def pick_val() -> int:
        return rng.choice(boundary_values) if rng.random() < 0.5 else rng.randrange(128)

    rounds: list[list[tuple[str, dict[str, int]]]] = []
    for idx in range(12):
        if idx == 0:
            # Guaranteed younger low-priority replay (flag=0, 5 > 4).
            entrance, r_flag, r_val, l_flag, l_val = 0x00, 0, 5, 0, 4
        elif idx == 1:
            # Guaranteed non-younger low-priority replay (flag=0, 3 <= 5).
            entrance, r_flag, r_val, l_flag, l_val = 0x00, 0, 3, 0, 5
        elif idx == 2:
            # Guaranteed replayHi with ring boundary wrap values.
            entrance, r_flag, r_val, l_flag, l_val = 0x02, 0, 127, 1, 0
        else:
            entrance = 0x02 if rng.random() < 0.5 else 0x00
            r_flag = rng.randrange(2)
            r_val = pick_val()
            l_flag = rng.randrange(2)
            l_val = pick_val()
        replay_data = payload(
            "replay", entrance=entrance,
            accessType_instrType=rng.choice(CANDIDATE_INSTR_TYPE),
            uop_robIdx_value=(0x10 + idx) & 0xFF,
            uop_lqIdx_flag=r_flag, uop_lqIdx_value=r_val,
            vaddr=rng.getrandbits(50), fullva=rng.getrandbits(64),
            size=rng.randrange(8), mask=rng.getrandbits(16),
            uncacheReplay=rng.randrange(2), ncReplay=rng.randrange(2),
            forwardDChannel=rng.randrange(2),
            uop_rfWen=rng.randrange(2), uop_fpWen=rng.randrange(2),
            uop_pdest=rng.randrange(256),
        )
        ldin_data = payload(
            "ldin", fuOpType=rng.getrandbits(12), src_0=rng.getrandbits(64),
            imm=rng.getrandbits(64), robIdx_value=(0x80 + idx) & 0xFF,
            lqIdx_flag=l_flag, lqIdx_value=l_val,
            rfWen=rng.randrange(2), fpWen=rng.randrange(2),
            pdest=rng.randrange(256),
        )
        items = [("replay", replay_data)]
        if idx < 9:
            items.append(("ldin", ldin_data))
        rounds.append(items)

    total = 0
    for items in rounds:
        handles, _ = await _offer_with_optional_backpressure(env, rng, items)
        total += len(items)

    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(snaps)
    saw_younger = False
    saw_not_younger = False
    saw_hi = False
    saw_lo = False
    for m in models:
        replay_valid = m.state.lanes["replay"].valid
        if not replay_valid:
            continue
        entrance_bit1 = (m.state.lanes["replay"].bits["entrance"] >> 1) & 1
        if entrance_bit1:
            saw_hi = True
        else:
            saw_lo = True
        if not m.state.lanes["ldin"].valid:
            continue
        expected_ring = ring_greater(
            m.state.lanes["replay"].bits["uop_lqIdx_flag"],
            m.state.lanes["replay"].bits["uop_lqIdx_value"],
            m.state.lanes["ldin"].bits["lqIdx_flag"],
            m.state.lanes["ldin"].bits["lqIdx_value"],
        )
        assert m.ring_is_younger == expected_ring
        if expected_ring:
            saw_younger = True
            if not entrance_bit1:
                assert m.expected["ready.replay"] == 0
                assert m.arb_source == "ldin"
        else:
            saw_not_younger = True
            if not entrance_bit1:
                assert m.replay_lo_valid == 1
                assert m.arb_source == "replay_lo"
    assert saw_younger and saw_not_younger
    assert saw_hi and saw_lo
    assert any(
        m.state.dcache_req_ready == 0
        and m.state.lanes["replay"].valid == 1
        and m.pipe_in_valid == 0
        for m in models
    )
    await finish_clean(env)


@pytest.mark.random
@pytest.mark.scenario("S-REG-PIPEOUT", "S-PERF", "S-CLK-RESET", "S-HANDSHAKE")
async def test_random_pipeline_backpressure_reset_history(env, pytestconfig):
    """Random multi-cycle idle/request/backpressure/reset history."""
    rng = _rng(_seed(pytestconfig), 0x51A7)
    start = await reset_env(env)
    # Let the two-flop perf history become known after the initial reset.
    await env.advance_cycles(3)

    total = 0
    reset_edges = 0
    backpressure_rounds = 0
    accepted_sources: set[str] = set()

    for round_idx in range(10):
        if round_idx in (4, 8):
            action = "reset"
        elif round_idx == 1:
            action = "single"
        elif round_idx == 6:
            action = "multi"
        else:
            action = rng.choice(("idle", "single", "multi", "multi", "lrq"))

        if action == "idle":
            await env.advance_cycles(rng.randint(1, 3))
        elif action == "lrq":
            await env.set_lrq_alloc_index(rng.randrange(64))
            await env.advance_cycles(1)
        elif action == "single":
            lane = rng.choice(LANE_NAMES)
            data = _random_lane_payload(lane, rng)
            if lane == "replay":
                data["entrance"] = (data["entrance"] & 0xFD) | rng.choice((0x00, 0x02))
            handles, used_bp = await _offer_with_optional_backpressure(
                env, rng, [(lane, data)], force_backpressure=(round_idx == 1)
            )
            total += 1
            backpressure_rounds += int(used_bp)
            accepted_sources.update(handle.source for handle in handles)
        elif action == "multi":
            lanes = rng.sample(list(LANE_NAMES), rng.randint(2, len(LANE_NAMES)))
            items = [(lane, _random_lane_payload(lane, rng)) for lane in lanes]
            handles, used_bp = await _offer_with_optional_backpressure(
                env, rng, items, force_backpressure=(round_idx == 6)
            )
            total += len(items)
            backpressure_rounds += int(used_bp)
            accepted_sources.update(handle.source for handle in handles)
        else:
            hold = rng.randint(1, 2)
            ready = rng.randrange(2)
            lrq = rng.randrange(64)
            await env.reset(
                hold_cycles=hold, dcache_req_ready=ready, lrq_alloc_index=lrq
            )
            reset_edges += hold
            reset_snap = env.last_snapshot
            assert reset_snap is not None
            assert snapshot_value(reset_snap, "inputs.reset") == 1
            assert snapshot_value(reset_snap, "outputs.pipe_out.valid") == 0
            if ready == 0:
                await env.advance_cycles(rng.randint(1, 2))
                await env.set_dcache_req_ready(1)
            post_reset_cycles = rng.randint(0, 2)
            if post_reset_cycles:
                await env.advance_cycles(post_reset_cycles)

    await env.set_dcache_req_ready(1)
    snaps = assert_all_offered_accepted(env, start, total)
    models = check_snapshots(snaps, ("pipe_out", "ready.", "is128_req"))
    check_perf(snaps)

    assert reset_edges >= 2
    assert any(m.state.reset == 1 for m in models)
    assert backpressure_rounds >= 2
    assert any(
        m.state.dcache_req_ready == 0 and m.pipe_in_valid == 0 for m in models
    )
    assert any(snapshot_value(s, "outputs.perf.perf_0") == 1 for s in snaps)
    assert any(snapshot_value(s, "outputs.perf.perf_1") == 1 for s in snaps)
    assert accepted_sources
    await finish_clean(env, observe_cycles=2)
