"""Replayable constrained-random real-DUT scenarios for PMPChecker_9.

Each test reads the managed task seed, derives every random input from
``random.Random(seed)``, drives legal transactions through the public env API,
compares all four response bits against the independent model in
``ut_project/model.py``, and settles every offered request through
``env.finish()``.
"""

import random

import pytest

from suites.memblock.mmu.testbenches.pmp_checker_memblock.env.ucagent import PMPCheckerRequest
from suites.memblock.mmu.testbenches.pmp_checker_memblock.model import (
    MASK48,
    PMAEntry,
    PMPEntry,
    make_pma_table,
    make_pmp_table,
)


def _pma_allow_all():
    return make_pma_table(
        {
            0: PMAEntry(
                cfg_a=2,
                cfg_c=1,
                cfg_atomic=1,
                cfg_x=1,
                cfg_w=1,
                cfg_r=1,
                mask=MASK48,
            )
        }
    )


def _seed(request):
    return request.config.getoption("toffee_ut_seed")


def _random_pmp_entry(rng, *, cfg_a=None, mask=None, addr46=None):
    return PMPEntry(
        cfg_l=rng.getrandbits(1),
        cfg_a=rng.randrange(4) if cfg_a is None else cfg_a,
        cfg_x=rng.getrandbits(1),
        cfg_w=rng.getrandbits(1),
        cfg_r=rng.getrandbits(1),
        addr=rng.getrandbits(46) if addr46 is None else addr46,
        mask=rng.getrandbits(48) if mask is None else mask,
    )


def _random_pma_entry(rng, *, cfg_a=None, mask=None, addr46=None):
    return PMAEntry(
        cfg_c=rng.getrandbits(1),
        cfg_atomic=rng.getrandbits(1),
        cfg_a=rng.randrange(4) if cfg_a is None else cfg_a,
        cfg_x=rng.getrandbits(1),
        cfg_w=rng.getrandbits(1),
        cfg_r=rng.getrandbits(1),
        addr=rng.getrandbits(46) if addr46 is None else addr46,
        mask=rng.getrandbits(48) if mask is None else mask,
    )


def _matching_entry(rng, addr, *, hit):
    """Build a mask-mode PMP entry guaranteed to hit or miss ``addr``."""
    if hit:
        high_mask = rng.getrandbits(36) << 12
        mask = high_mask | 0xFFF
        addr46 = (addr >> 2) & ((1 << 46) - 1)
    else:
        mask = 0
        addr46 = ((addr >> 2) ^ (1 << 10)) & ((1 << 46) - 1)
    return _random_pmp_entry(rng, cfg_a=rng.choice([2, 3]), mask=mask, addr46=addr46)


@pytest.mark.random
@pytest.mark.scenario("SC-MATCH-MASK")
@pytest.mark.asyncio
async def test_random_masked_matching_and_alignment(uca_pmp_checker_memblock_env, request):
    env = uca_pmp_checker_memblock_env
    seed = _seed(request)
    rng = random.Random(seed)
    print(f"seed={seed} scenario=SC-MATCH-MASK")
    await env.reset()
    pma = _pma_allow_all()
    sent = 0
    for _ in range(40):
        mask = rng.choice([0, MASK48, rng.getrandbits(48), rng.getrandbits(48) | 0xFFF])
        cfg_a = rng.choice([2, 3])
        addr46 = rng.getrandbits(46)
        entry = _random_pmp_entry(rng, cfg_a=cfg_a, mask=mask, addr46=addr46)
        pmp = make_pmp_table({0: entry})
        if rng.getrandbits(1):
            addr = rng.getrandbits(48)
        else:
            bound = ((addr46 >> 10) << 12) & MASK48
            unmasked = (~mask) & MASK48
            addr = (bound & mask) | (rng.getrandbits(48) & unmasked)
        matrix_id = "M-MATCH-ALIGN" if (addr46 & 0x3FF) != 0 else "M-MATCH-MASK"
        await env.send(
            PMPCheckerRequest(
                addr=addr,
                cmd=rng.randrange(8),
                mode=rng.randrange(4),
                debug=rng.getrandbits(1),
                pmp=pmp,
                pma=pma,
            ),
            matrix_id=matrix_id,
        )
        sent += 1
    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (
        sent,
        sent,
        sent,
    )


@pytest.mark.random
@pytest.mark.scenario("SC-MATCH-RANGE")
@pytest.mark.asyncio
async def test_random_range_boundaries(uca_pmp_checker_memblock_env, request):
    env = uca_pmp_checker_memblock_env
    seed = _seed(request)
    rng = random.Random(seed)
    print(f"seed={seed} scenario=SC-MATCH-RANGE")
    await env.reset()
    pma = _pma_allow_all()
    sent = 0
    for _ in range(30):
        boundaries = [(rng.getrandbits(36) << 12) & MASK48 for _ in range(4)]
        if rng.getrandbits(1):
            boundaries.sort()
        overrides = {}
        for idx in range(3):
            cfg_a = 0 if rng.randrange(4) == 0 else 1
            overrides[idx] = _random_pmp_entry(
                rng, cfg_a=cfg_a, addr46=boundaries[idx] >> 2
            )
        overrides[3] = _random_pmp_entry(rng, cfg_a=1, addr46=boundaries[3] >> 2)
        pmp = make_pmp_table(overrides)
        has_empty = any(
            boundaries[i - 1] >= boundaries[i] for i in range(1, 4)
        )
        matrix_id = "M-MATCH-RANGE-EMPTY" if has_empty else "M-MATCH-RANGE-LOWER"
        candidates = [
            max(0, boundaries[0] - 1),
            boundaries[0],
            boundaries[1],
            boundaries[2],
            boundaries[3],
            min(MASK48, boundaries[3] + 0x1000),
            rng.getrandbits(48),
        ]
        for _ in range(3):
            addr = rng.choice(candidates)
            await env.send(
                PMPCheckerRequest(
                    addr=addr,
                    cmd=rng.randrange(8),
                    mode=rng.randrange(4),
                    debug=rng.getrandbits(1),
                    pmp=pmp,
                    pma=pma,
                ),
                matrix_id=matrix_id,
            )
            sent += 1
    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (
        sent,
        sent,
        sent,
    )


@pytest.mark.random
@pytest.mark.scenario("SC-MATCH-PRIORITY")
@pytest.mark.asyncio
async def test_random_priority_overlap_and_locked_hits(uca_pmp_checker_memblock_env, request):
    env = uca_pmp_checker_memblock_env
    seed = _seed(request)
    rng = random.Random(seed)
    print(f"seed={seed} scenario=SC-MATCH-PRIORITY")
    await env.reset()
    sent = 0
    for iteration in range(40):
        overrides = {}
        if iteration % 2 == 0:
            low, high = sorted(rng.sample(range(32), 2))
            overrides[low] = _random_pmp_entry(rng, cfg_a=2, mask=MASK48)
            overrides[high] = _random_pmp_entry(rng, cfg_a=3, mask=MASK48)
        else:
            for idx in rng.sample(range(32), rng.randint(2, 5)):
                overrides[idx] = _random_pmp_entry(rng)
        pmp = make_pmp_table(overrides)
        pma_overrides = {}
        for idx in rng.sample(range(32), rng.randint(1, 3)):
            pma_overrides[idx] = _random_pma_entry(rng)
        pma = make_pma_table(pma_overrides)
        has_lock = any(entry.cfg_l for entry in overrides.values())
        matrix_id = "M-MATCH-LOCKHIT" if has_lock else "M-MATCH-PRIORITY"
        await env.send(
            PMPCheckerRequest(
                addr=rng.getrandbits(48),
                cmd=rng.randrange(8),
                mode=rng.randrange(4),
                debug=rng.getrandbits(1),
                pmp=pmp,
                pma=pma,
            ),
            matrix_id=matrix_id,
        )
        sent += 1
    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (
        sent,
        sent,
        sent,
    )


@pytest.mark.random
@pytest.mark.scenario("SC-PROMOTE-MODE-LOCK")
@pytest.mark.scenario("SC-PROMOTE-NOBYPASS")
@pytest.mark.asyncio
async def test_random_promotion_lock_and_pma_bypass(uca_pmp_checker_memblock_env, request):
    env = uca_pmp_checker_memblock_env
    seed = _seed(request)
    rng = random.Random(seed)
    print(f"seed={seed} scenario=SC-PROMOTE-MODE-LOCK/SC-PROMOTE-NOBYPASS")
    await env.reset()
    sent = 0
    for _ in range(60):
        mode = rng.randrange(4)
        locked = rng.getrandbits(1)
        pmp = make_pmp_table(
            {
                0: PMPEntry(
                    cfg_l=locked,
                    cfg_a=2,
                    cfg_x=rng.getrandbits(1),
                    cfg_w=rng.getrandbits(1),
                    cfg_r=rng.getrandbits(1),
                    addr=rng.getrandbits(46),
                    mask=MASK48,
                )
            }
        )
        pma_limited = rng.getrandbits(1)
        pma = make_pma_table(
            {
                0: PMAEntry(
                    cfg_c=rng.getrandbits(1),
                    cfg_atomic=rng.getrandbits(1),
                    cfg_a=2,
                    cfg_x=1 if not pma_limited else rng.getrandbits(1),
                    cfg_w=1 if not pma_limited else rng.getrandbits(1),
                    cfg_r=1 if not pma_limited else rng.getrandbits(1),
                    addr=rng.getrandbits(46),
                    mask=MASK48,
                )
            }
        )
        cmd = rng.choice([0, 1, 2])
        if pma_limited:
            matrix_id = "M-PROMOTE-NOBYPASS"
        elif locked:
            matrix_id = "M-PROMOTE-LOCKED"
        elif (mode >> 1) & 1:
            matrix_id = "M-PROMOTE-MODE1-UNLOCK"
        else:
            matrix_id = "M-PROMOTE-MODE1-ZERO"
        await env.send(
            PMPCheckerRequest(
                addr=rng.getrandbits(48),
                cmd=cmd,
                mode=mode,
                debug=rng.getrandbits(1),
                pmp=pmp,
                pma=pma,
            ),
            matrix_id=matrix_id,
        )
        sent += 1
    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (
        sent,
        sent,
        sent,
    )


@pytest.mark.random
@pytest.mark.scenario("SC-DECODE-TABLES")
@pytest.mark.asyncio
async def test_random_decode_table_hit_and_miss_combinations(uca_pmp_checker_memblock_env, request):
    env = uca_pmp_checker_memblock_env
    seed = _seed(request)
    rng = random.Random(seed)
    print(f"seed={seed} scenario=SC-DECODE-TABLES")
    await env.reset()
    sent = 0
    for _ in range(60):
        addr = rng.getrandbits(48)
        pmp_overrides = {}
        for idx in rng.sample(range(32), rng.randint(0, 2)):
            if rng.randrange(3) == 0:
                pmp_overrides[idx] = _random_pmp_entry(rng, cfg_a=0)
            else:
                pmp_overrides[idx] = _matching_entry(
                    rng, addr, hit=bool(rng.getrandbits(1))
                )
        pma_overrides = {}
        for idx in rng.sample(range(32), rng.randint(0, 2)):
            if rng.randrange(3) == 0:
                pma_overrides[idx] = _random_pma_entry(rng, cfg_a=0)
            else:
                entry = _matching_entry(rng, addr, hit=bool(rng.getrandbits(1)))
                pma_overrides[idx] = PMAEntry(
                    cfg_c=rng.getrandbits(1),
                    cfg_atomic=rng.getrandbits(1),
                    cfg_a=entry.cfg_a,
                    cfg_x=rng.getrandbits(1),
                    cfg_w=rng.getrandbits(1),
                    cfg_r=rng.getrandbits(1),
                    addr=entry.addr,
                    mask=entry.mask,
                )
        await env.send(
            PMPCheckerRequest(
                addr=addr,
                cmd=rng.randrange(8),
                mode=rng.randrange(4),
                debug=rng.getrandbits(1),
                pmp=make_pmp_table(pmp_overrides),
                pma=make_pma_table(pma_overrides),
            ),
            matrix_id="M-DECODE-TABLES",
        )
        sent += 1
    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (
        sent,
        sent,
        sent,
    )


@pytest.mark.random
@pytest.mark.scenario("SC-SAMPLE-ACCEPT")
@pytest.mark.scenario("SC-SAMPLE-HOLD")
@pytest.mark.asyncio
async def test_random_accept_hold_and_policy_flips(uca_pmp_checker_memblock_env, request):
    env = uca_pmp_checker_memblock_env
    seed = _seed(request)
    rng = random.Random(seed)
    print(f"seed={seed} scenario=SC-SAMPLE-ACCEPT/SC-SAMPLE-HOLD")
    await env.reset()
    sent = 0

    def random_fields():
        return {
            "addr": rng.getrandbits(48),
            "cmd": rng.randrange(8),
            "mode": rng.randrange(4),
            "debug": rng.getrandbits(1),
            "pmp": make_pmp_table(
                {
                    idx: _random_pmp_entry(rng)
                    for idx in rng.sample(range(32), rng.randint(0, 2))
                }
            ),
            "pma": make_pma_table(
                {
                    idx: _random_pma_entry(rng)
                    for idx in rng.sample(range(32), rng.randint(0, 2))
                }
            ),
        }

    first = random_fields()
    await env.send(
        PMPCheckerRequest(**first),
        matrix_id="M-SAMPLE-ACCEPT",
    )
    sent += 1
    last_valid = True
    for _ in range(40):
        fields = random_fields()
        if rng.getrandbits(1):
            matrix_id = "M-SAMPLE-HOLD-SEQ" if last_valid else "M-SAMPLE-HOLD-NORETRO"
            await env.send(
                PMPCheckerRequest(**fields),
                matrix_id=matrix_id,
            )
            last_valid = True
            sent += 1
        else:
            matrix_id = "M-SAMPLE-HOLD-IDLE" if rng.getrandbits(1) else "M-SAMPLE-HOLD-NORETRO"
            await env.idle(matrix_id=matrix_id, **fields)
            last_valid = False
    summary = await env.finish()
    assert summary.outstanding == 0
    assert (summary.offered, summary.accepted, summary.responded) == (
        sent,
        sent,
        sent,
    )
