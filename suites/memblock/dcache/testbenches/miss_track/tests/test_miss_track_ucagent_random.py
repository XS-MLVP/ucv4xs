"""Reproducible constrained-random tests on the real MissTrack DUT."""
from __future__ import annotations

import random

import pytest

from suites.memblock.dcache.testbenches.miss_track.model.ucagent import index_of
from suites.memblock.dcache.testbenches.miss_track.transactions.ucagent import CycleRequest, Install, Invalidate, LaneInput

_POOL = [0x0000, 0x0040, 0x0080, 0x00C0, 0x1000, 0x1040, 0x1080, 0x10C0,
         0x4000, 0x4040, 0x4080, 0x40C0, 0x5000, 0x5040, 0x5080, 0x50C0]


def _seed(rng: random.Random) -> int:
    """Small index-style vaddr used to exercise full table replacement."""
    return rng.randrange(0, 20) << 6


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-EVENT-MERGE")
async def test_random_event_merge(uca_miss_track_env, ut_check, request):
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed ^ 0x4D54_4D45)
    print(f"seed={seed} scenario=S-EVENT-MERGE")
    await uca_miss_track_env.install_event(0x6000, way=0x1, context="random merge seed lastGrant")
    prev_s0 = [False, False, False]
    for cycle in range(80):
        inst = Install()
        if rng.random() < 0.35:
            inst = Install(valid=True, vaddr=rng.choice(_POOL),
                           way=rng.choice([0x1, 0x2, 0x4, 0x8, 0x3, 0xF]))
        lanes = []
        next_s0 = []
        for lane in range(3):
            s0_valid = rng.random() < 0.5
            s0_vaddr = rng.choice(_POOL) if s0_valid else 0
            next_s0.append(s0_valid)
            s2_valid = prev_s0[lane] and rng.random() < 0.5
            lanes.append(LaneInput(
                s0_valid=s0_valid, s0_vaddr=s0_vaddr,
                s2_valid=s2_valid,
                s2_vaddr=rng.choice(_POOL) if s2_valid else 0,
                s2_way=rng.choice([0x1, 0x2, 0x4, 0x8, 0x3, 0xF]) if s2_valid else 0,
            ))
        prev_s0 = next_s0
        inv = Invalidate()
        if rng.random() < 0.2:
            inv = Invalidate(valid=True, idx=rng.randrange(0, 256), way=rng.randrange(0, 16))
        clear = rng.random() < 0.05
        outcome = await uca_miss_track_env.cycle(
            CycleRequest(lanes=tuple(lanes), install=inst, invalidate=inv, clear=clear),
            context=f"random merge cycle {cycle}",
        )
        uca_miss_track_env.check(["M-MERGE-SAMEKEY", "M-MERGE-EXISTING-UPDATE"],
                  expected=outcome.expected, actual=outcome.actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-EVENT-ARB")
async def test_random_event_arbitration(uca_miss_track_env, ut_check, request):
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed ^ 0x4152_4249)
    print(f"seed={seed} scenario=S-EVENT-ARB")
    await uca_miss_track_env.install_event(0x6200, way=0x1, context="random arb seed lastGrant")
    prev_s0 = [False, False, False]
    for cycle in range(60):
        inst = Install()
        if rng.random() < 0.5:
            inst = Install(valid=True, vaddr=_seed(rng) ^ 0x6000, way=0x1)
        lanes = []
        next_s0 = []
        for lane in range(3):
            s0_valid = rng.random() < 0.6
            s0_vaddr = _seed(rng)
            next_s0.append(s0_valid)
            s2_valid = prev_s0[lane] and rng.random() < 0.5
            lanes.append(LaneInput(
                s0_valid=s0_valid, s0_vaddr=s0_vaddr,
                s2_valid=s2_valid,
                s2_vaddr=0x7000 | (rng.randrange(0, 16) << 6) if s2_valid else 0,
                s2_way=0x1 if s2_valid else 0,
            ))
        prev_s0 = next_s0
        outcome = await uca_miss_track_env.cycle(CycleRequest(lanes=tuple(lanes), install=inst),
                                  context=f"random arb cycle {cycle}")
        uca_miss_track_env.check(["M-ARB-ONEINSERT", "M-ARB-DROP"],
                  expected=outcome.expected, actual=outcome.actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-REPLACE")
async def test_random_replace(uca_miss_track_env, ut_check, request):
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed ^ 0x5245_504C)
    print(f"seed={seed} scenario=S-REPLACE")
    await uca_miss_track_env.install_event(0x6400, way=0x1, context="random replace seed lastGrant")
    for cycle in range(100):
        inst = Install()
        if rng.random() < 0.5:
            inst = Install(valid=True, vaddr=_seed(rng),
                           way=rng.choice([0x1, 0x2, 0x4, 0x8]))
        inv = Invalidate()
        if rng.random() < 0.25:
            inv = Invalidate(valid=True, idx=rng.randrange(0, 20),
                             way=rng.randrange(0, 16))
        clear = rng.random() < 0.05
        lanes = [LaneInput() for _ in range(3)]
        if rng.random() < 0.4:
            lane = rng.randrange(3)
            lanes[lane] = LaneInput(s0_valid=True, s0_vaddr=_seed(rng))
        outcome = await uca_miss_track_env.cycle(
            CycleRequest(lanes=tuple(lanes), install=inst, invalidate=inv, clear=clear),
            context=f"random replace cycle {cycle}",
        )
        uca_miss_track_env.check(["M-REPLACE-EMPTY", "M-REPLACE-FULL", "M-REPLACE-PTR-RESET"],
                  expected=outcome.expected, actual=outcome.actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-LANES")
async def test_random_lanes(uca_miss_track_env, ut_check, request):
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed ^ 0x4C41_4E45)
    print(f"seed={seed} scenario=S-LANES")
    await uca_miss_track_env.install_event(0x6600, way=0x1, context="random lanes seed lastGrant")
    prev_s0 = [False, False, False]
    for cycle in range(80):
        inst = Install()
        if rng.random() < 0.2:
            inst = Install(valid=True, vaddr=rng.choice(_POOL),
                           way=rng.choice([0x1, 0x2, 0x4, 0x8]))
        lanes = []
        next_s0 = []
        for lane in range(3):
            s0_valid = rng.random() < 0.5
            next_s0.append(s0_valid)
            s2_valid = prev_s0[lane] and rng.random() < 0.5
            lanes.append(LaneInput(
                s0_valid=s0_valid, s0_vaddr=rng.choice(_POOL) if s0_valid else 0,
                s2_valid=s2_valid,
                s2_vaddr=rng.choice(_POOL) if s2_valid else 0,
                s2_way=rng.choice([0x1, 0x2, 0x4, 0x8, 0x3]) if s2_valid else 0,
            ))
        prev_s0 = next_s0
        inv = Invalidate()
        if rng.random() < 0.1:
            inv = Invalidate(valid=True, idx=rng.choice([index_of(v) for v in _POOL]),
                             way=rng.randrange(1, 16))
        clear = rng.random() < 0.03
        outcome = await uca_miss_track_env.cycle(
            CycleRequest(lanes=tuple(lanes), install=inst, invalidate=inv, clear=clear),
            context=f"random lanes cycle {cycle}",
        )
        uca_miss_track_env.check(["M-LANES-OUT", "M-LANES-SHARED"],
                  expected=outcome.expected, actual=outcome.actual)
