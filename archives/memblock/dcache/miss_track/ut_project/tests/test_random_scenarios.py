"""Constrained-random scenario tests against the real MissTrack DUT.

Each test is marked `random` and linked to one declared verification scenario.
The real native DUT is compared on every cycle by the independent reference
model in checker.py; the requested run seed is declared by the root fixture
and drives the local `random.Random` stream for reproducible stimulus.
"""

import random

import pytest

from transactions import CycleInput, dcache_idx, source_vline


def spec(lane: int, miss: int) -> tuple[int, int, int]:
    bits = [0, 0, 0]
    bits[lane] = miss
    return tuple(bits)


def onehot_way(rng: random.Random) -> int:
    return 1 << rng.randrange(4)


def make_slot_addr(idx: int, salt: int = 0, offset: int = 0) -> int:
    """Build a 50-bit vaddr whose independent dcache_idx equals idx."""
    assert 0 <= idx < 256
    assert 0 <= salt < 4
    assert 0 <= offset < 64
    vaddr = (offset & 0x3F) | ((idx & 0x3F) << 6) | (((idx >> 6) & 0x3) << 12) | (salt << 48)
    assert dcache_idx(vaddr) == idx
    return vaddr


def same_line_variant(rng: random.Random, vaddr: int) -> int:
    """Change only [5:0] so source_vline is unchanged."""
    return (vaddr & ~0x3F) | rng.randrange(64)


def different_line_variant(rng: random.Random, vaddr: int) -> int:
    """Toggle a bit in [49:6] so source_vline differs."""
    while True:
        bit = rng.randrange(6, 50)
        candidate = vaddr ^ (1 << bit)
        if source_vline(candidate) != source_vline(vaddr):
            return candidate


def fresh_unique_addr(rng: random.Random, used_lines: set[int]) -> int:
    while True:
        vaddr = make_slot_addr(rng.randrange(256), rng.randrange(4), rng.randrange(64))
        line = source_vline(vaddr)
        if line not in used_lines:
            used_lines.add(line)
            return vaddr


async def expect_query(env, lane: int, vaddr: int, miss: int):
    accepted = await env.query(lane, vaddr)
    assert accepted.accepted == accepted.offered
    assert accepted.accepted_query_lanes == (lane,)
    assert accepted.settled_lanes == ()
    observed = await env.receive(expect_lanes=(lane,))
    assert observed.settled_lanes == (lane,)
    assert observed.response == spec(lane, miss)
    return observed


async def finish(env, *, min_completed: int = 1):
    summary = await env.finish(timeout_cycles=200, observe_cycles=0)
    assert summary["pending_queries"] == ()
    assert summary["completed_queries"] >= min_completed
    return summary


@pytest.mark.random
@pytest.mark.scenario("MT-SC-001")
async def test_random_mt_sc_001_address_fields_ways_and_lanes(env, requested_seed):
    rng = random.Random(requested_seed)
    await env.reset()
    for _ in range(30):
        way = onehot_way(rng)
        vaddr = rng.getrandbits(50)
        lane = rng.randrange(3)
        await env.clear()
        await env.idle(1)
        await env.install(vaddr, way)
        # Same src_vline with a random block offset hits on a random lane.
        await expect_query(env, lane, same_line_variant(rng, vaddr), 0)
        # A different src_vline misses.
        await expect_query(env, rng.randrange(3), different_line_variant(rng, vaddr), 1)
        # Invalidate targets by 8-bit idx and 4-bit way mask.
        idx = dcache_idx(vaddr)
        await env.invalidate(idx ^ rng.randrange(1, 256), rng.randrange(16))
        await expect_query(env, rng.randrange(3), vaddr, 0)
        await env.invalidate(idx, rng.randrange(16) & ~way)
        await expect_query(env, rng.randrange(3), vaddr, 0)
        await env.invalidate(idx, way | rng.randrange(16))
        await expect_query(env, rng.randrange(3), vaddr, 1)
    await finish(env, min_completed=150)


@pytest.mark.random
@pytest.mark.scenario("MT-SC-002")
async def test_random_mt_sc_002_mixed_history_against_independent_model(env, requested_seed):
    rng = random.Random(requested_seed)
    await env.reset()
    # A single-channel new-slot install fixes the open RR lastGrant state.
    await env.install(make_slot_addr(0, 0, 0), 0b0001)
    assert len(env.model.states) == 1
    pool = [make_slot_addr(rng.randrange(256), rng.randrange(4), rng.randrange(64)) for _ in range(10)]
    counts = {"install": 0, "train": 0, "query": 0, "invalidate": 0, "clear": 0, "reset": 0}
    for step in range(120):
        reset = 1 if step in (37, 91) else 0
        clear = 1 if step in (19, 73) else (1 if rng.random() < 0.03 else 0)
        install_valid = 1 if rng.random() < 0.45 else 0
        install_vaddr = rng.choice(pool) if rng.random() < 0.6 else rng.getrandbits(50)
        install_way = onehot_way(rng)
        s2_valid, s2_vaddr, s2_way = [], [], []
        for _lane in range(3):
            if rng.random() < 0.25:
                s2_valid.append(1)
                s2_vaddr.append(rng.choice(pool) if rng.random() < 0.6 else rng.getrandbits(50))
                s2_way.append(onehot_way(rng))
            else:
                s2_valid.append(0)
                s2_vaddr.append(0)
                s2_way.append(0)
        inv_valid = 1 if rng.random() < 0.25 else 0
        if inv_valid:
            inv_idx = dcache_idx(rng.choice(pool)) if rng.random() < 0.7 else rng.randrange(256)
            inv_way = rng.randrange(16)
        else:
            inv_idx = 0
            inv_way = 0
        s0_valid, s0_vaddr = [], []
        for _lane in range(3):
            if rng.random() < 0.35:
                s0_valid.append(1)
                if rng.random() < 0.5:
                    s0_vaddr.append(same_line_variant(rng, rng.choice(pool)))
                else:
                    s0_vaddr.append(rng.getrandbits(50))
            else:
                s0_valid.append(0)
                s0_vaddr.append(0)
        cycle_input = CycleInput(
            reset=reset,
            clear=clear,
            s0_valid=tuple(s0_valid),
            s0_vaddr=tuple(s0_vaddr),
            s2_valid=tuple(s2_valid),
            s2_vaddr=tuple(s2_vaddr),
            s2_way=tuple(s2_way),
            install_valid=install_valid,
            install_vaddr=install_vaddr if install_valid else 0,
            install_way=install_way if install_valid else 0,
            invalidate_valid=inv_valid,
            invalidate_idx=inv_idx,
            invalidate_way=inv_way,
        )
        result = await env.step(cycle_input)
        assert result.accepted == result.offered
        if result.accepted_query_lanes:
            observed = await env.receive(expect_lanes=result.accepted_query_lanes)
            assert observed.settled_lanes == result.accepted_query_lanes
            assert len(observed.expected) == 1
            assert observed.response == observed.expected[0]
            counts["query"] += len(result.accepted_query_lanes)
        if install_valid:
            counts["install"] += 1
        counts["train"] += sum(s2_valid)
        if inv_valid:
            counts["invalidate"] += 1
        if clear:
            counts["clear"] += 1
        if reset:
            counts["reset"] += 1
    summary = await finish(env, min_completed=20)
    assert all(counts[key] > 0 for key in ("install", "train", "query", "invalidate", "clear", "reset"))
    assert summary["checked_cycles"] > 120


@pytest.mark.random
@pytest.mark.scenario("MT-SC-012")
async def test_random_mt_sc_012_victim_and_next_victim_history(env, requested_seed):
    rng = random.Random(requested_seed)
    await env.reset()
    first = make_slot_addr(0, 0, rng.randrange(64))
    await env.install(first, 0b0001)
    assert len(env.model.states) == 1
    known = [first]
    used_slots = {(dcache_idx(first), 0)}
    # Fill all 16 slots to reach the full-table nextVictim rotation domain.
    while len(used_slots) < 16:
        idx = rng.randrange(256)
        wi = rng.randrange(4)
        if (idx, wi) in used_slots:
            continue
        used_slots.add((idx, wi))
        vaddr = make_slot_addr(idx, rng.randrange(4), rng.randrange(64))
        await env.install(vaddr, 1 << wi)
        known.append(vaddr)
    for _ in range(60):
        op = rng.random()
        if op < 0.45:
            idx = rng.randrange(256)
            wi = rng.randrange(4)
            vaddr = make_slot_addr(idx, rng.randrange(4), rng.randrange(64))
            await env.install(vaddr, 1 << wi)
            known.append(vaddr)
        elif op < 0.65:
            target = rng.choice(known) if rng.random() < 0.7 else None
            idx = dcache_idx(target) if target is not None else rng.randrange(256)
            await env.invalidate(idx, rng.randrange(16))
        elif op < 0.75:
            await env.clear()
            await env.idle(1)
        lane = rng.randrange(3)
        if rng.random() < 0.8:
            vq = rng.choice(known)
            if rng.random() < 0.3:
                vq = same_line_variant(rng, vq)
        else:
            vq = rng.getrandbits(50)
        accepted = await env.query(lane, vq)
        assert accepted.accepted_query_lanes == (lane,)
        observed = await env.receive(expect_lanes=(lane,))
        assert observed.settled_lanes == (lane,)
        assert len(observed.expected) == 1
        assert observed.response == observed.expected[0]
    await finish(env, min_completed=60)


@pytest.mark.random
@pytest.mark.scenario("MT-SC-013")
async def test_random_mt_sc_013_invalidate_masks_and_training_suppression(env, requested_seed):
    rng = random.Random(requested_seed)
    await env.reset()
    base = make_slot_addr(rng.randrange(256), 0, rng.randrange(64))
    await env.install(base, 0b0001)
    assert len(env.model.states) == 1
    idxs = [rng.randrange(256) for _ in range(3)]
    entries = {}
    for idx in idxs:
        for wi in range(4):
            if rng.random() < 0.75 or (idx == idxs[0] and wi < 2):
                vaddr = make_slot_addr(idx, rng.randrange(4), rng.randrange(64))
                await env.install(vaddr, 1 << wi)
                entries[(idx, wi)] = vaddr
    known = list(entries.values())
    for _ in range(40):
        target_idx = rng.choice(idxs) if rng.random() < 0.8 else rng.randrange(256)
        mask = rng.randrange(16)
        s2_valid, s2_vaddr, s2_way = [0, 0, 0], [0, 0, 0], [0, 0, 0]
        if rng.random() < 0.5 and known:
            lane = rng.randrange(3)
            s2_valid[lane] = 1
            s2_vaddr[lane] = rng.choice(known)
            s2_way[lane] = onehot_way(rng)
        await env.step(
            CycleInput(
                s2_valid=tuple(s2_valid),
                s2_vaddr=tuple(s2_vaddr),
                s2_way=tuple(s2_way),
                invalidate_valid=1,
                invalidate_idx=target_idx,
                invalidate_way=mask,
            )
        )
        # Next-cycle training probes the previousInvalidate suppression window.
        s2b_valid, s2b_vaddr, s2b_way = [0, 0, 0], [0, 0, 0], [0, 0, 0]
        if rng.random() < 0.6:
            lane = rng.randrange(3)
            if rng.random() < 0.7:
                vaddr = make_slot_addr(target_idx, rng.randrange(4), rng.randrange(64))
            else:
                vaddr = rng.choice(known) if known else make_slot_addr(0, 0, 0)
            s2b_valid[lane] = 1
            s2b_vaddr[lane] = vaddr
            s2b_way[lane] = onehot_way(rng)
        await env.step(
            CycleInput(
                s2_valid=tuple(s2b_valid),
                s2_vaddr=tuple(s2b_vaddr),
                s2_way=tuple(s2b_way),
            )
        )
        for _ in range(2):
            if known and rng.random() < 0.8:
                vq = rng.choice(known)
                if rng.random() < 0.3:
                    vq = same_line_variant(rng, vq)
            else:
                vq = make_slot_addr(rng.choice(idxs), rng.randrange(4), rng.randrange(64))
            lane = rng.randrange(3)
            accepted = await env.query(lane, vq)
            assert accepted.accepted_query_lanes == (lane,)
            observed = await env.receive(expect_lanes=(lane,))
            assert observed.settled_lanes == (lane,)
            assert len(observed.expected) == 1
            assert observed.response == observed.expected[0]
    await finish(env, min_completed=80)


@pytest.mark.random
@pytest.mark.scenario("MT-SC-016")
async def test_random_mt_sc_016_round_robin_request_subsets(env, requested_seed):
    rng = random.Random(requested_seed)
    await env.reset()
    # Fix lastGrant to a random channel with one single-channel new-slot request.
    start_channel = rng.randrange(4)
    v0 = make_slot_addr(rng.randrange(256), rng.randrange(4), rng.randrange(64))
    if start_channel == 0:
        await env.install(v0, 1 << start_channel)
    else:
        await env.train(start_channel - 1, v0, 1 << start_channel)
    assert len(env.model.states) == 1
    last_grant = start_channel
    for round_index in range(25):
        await env.clear()
        await env.idle(1)
        subset = rng.randrange(1, 16) if rng.random() < 0.9 else 0
        channels = [ch for ch in range(4) if subset & (1 << ch)]
        used_lines: set[int] = set()
        cand = {ch: fresh_unique_addr(rng, used_lines) for ch in channels}
        controls = {ch: fresh_unique_addr(rng, used_lines) for ch in range(4) if ch not in cand}
        install_valid = 1 if 0 in cand else 0
        s2_valid = tuple(1 if ch in cand else 0 for ch in range(1, 4))
        s2_vaddr = tuple(cand.get(ch, 0) for ch in range(1, 4))
        s2_way = tuple((1 << ch) if ch in cand else 0 for ch in range(1, 4))
        await env.step(
            CycleInput(
                install_valid=install_valid,
                install_vaddr=cand.get(0, 0),
                install_way=(1 << 0) if install_valid else 0,
                s2_valid=s2_valid,
                s2_vaddr=s2_vaddr,
                s2_way=s2_way,
            )
        )
        winner = None
        if channels:
            for offset in range(1, 5):
                ch = (last_grant + offset) % 4
                if ch in cand:
                    winner = ch
                    break
            assert winner is not None
            last_grant = winner
        for ch in range(4):
            lane = (ch + round_index) % 3
            if ch in cand:
                await expect_query(env, lane, cand[ch], 0 if ch == winner else 1)
            else:
                await expect_query(env, lane, controls[ch], 1)
    await finish(env, min_completed=100)
