"""Replayable constrained-random real-DUT tests for PMPChecker.

Each node reads the task seed from ``request.config.getoption("toffee_ut_seed")``
(the same seed the root native fixture passes to the Verilator constructor) and
seeds an independent ``random.Random`` stream for the configuration and request
choices.  Every stable input group is driven through the public environment and
all five response bits are compared against the independent linear-scan model in
``ut_project/model.py`` (derived from ``PMPChecker/component_spec.md``
P-MATCH/P-RESP) via ``ut_check``.
"""

import random

import pytest

from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent import PMAEntry, PMPEntry, build_config

MASK48 = (1 << 48) - 1
WINDOW_LOW = 0x38020000
WINDOW_HIGH = 0x38021000


def _field(base):
    return (base >> 12) << 10


def _rand_base(rng):
    page = rng.randrange(1, 1 << 20)
    base = page << 12
    if WINDOW_LOW <= base < WINDOW_HIGH:
        base += 0x10000
    return base


def _rand_pmp(
    rng, cfg_a, addr, mask, cfg_r=None, cfg_w=None, cfg_x=None, cfg_l=None
):
    return PMPEntry(
        cfg_l=rng.getrandbits(1) if cfg_l is None else cfg_l,
        cfg_a=cfg_a,
        cfg_r=rng.getrandbits(1) if cfg_r is None else cfg_r,
        cfg_w=rng.getrandbits(1) if cfg_w is None else cfg_w,
        cfg_x=rng.getrandbits(1) if cfg_x is None else cfg_x,
        addr=addr,
        mask=mask,
    )


def _rand_pma(
    rng,
    cfg_a,
    addr,
    mask,
    cfg_r=None,
    cfg_w=None,
    cfg_x=None,
    cfg_c=None,
    cfg_atomic=None,
):
    return PMAEntry(
        cfg_c=rng.getrandbits(1) if cfg_c is None else cfg_c,
        cfg_atomic=rng.getrandbits(1) if cfg_atomic is None else cfg_atomic,
        cfg_a=cfg_a,
        cfg_r=rng.getrandbits(1) if cfg_r is None else cfg_r,
        cfg_w=rng.getrandbits(1) if cfg_w is None else cfg_w,
        cfg_x=rng.getrandbits(1) if cfg_x is None else cfg_x,
        addr=addr,
        mask=mask,
    )


def _nonmatching_pmp(rng, addr):
    style = rng.choice((0, 0, 0, 0, 1, 2, 3))
    if style == 0:
        return _rand_pmp(rng, 0, rng.getrandbits(46), rng.getrandbits(48))
    if style == 1:
        page = rng.randrange(0, (addr >> 12) + 1)
        return _rand_pmp(rng, 1, page << 10, rng.getrandbits(48))
    for _ in range(16):
        mask = rng.getrandbits(48)
        if all((mask >> b) & 1 for b in range(12, 48)):
            mask &= ~(1 << rng.randrange(12, 48))
        base = _rand_base(rng)
        compared = MASK48 ^ mask
        if (addr & compared) != (base & compared):
            return _rand_pmp(rng, style, _field(base), mask)
    bit = rng.randrange(12, 48)
    mask = rng.getrandbits(48) & ~(1 << bit)
    return _rand_pmp(rng, style, _field(addr ^ (1 << bit)), mask)


def _nonmatching_pma(rng, addr):
    style = rng.choice((0, 0, 0, 0, 1, 2, 3))
    if style == 0:
        return _rand_pma(rng, 0, rng.getrandbits(46), rng.getrandbits(48))
    if style == 1:
        page = rng.randrange(0, (addr >> 12) + 1)
        return _rand_pma(rng, 1, page << 10, rng.getrandbits(48))
    for _ in range(16):
        mask = rng.getrandbits(48)
        if all((mask >> b) & 1 for b in range(12, 48)):
            mask &= ~(1 << rng.randrange(12, 48))
        base = _rand_base(rng)
        compared = MASK48 ^ mask
        if (addr & compared) != (base & compared):
            return _rand_pma(rng, style, _field(base), mask)
    bit = rng.randrange(12, 48)
    mask = rng.getrandbits(48) & ~(1 << bit)
    return _rand_pma(rng, style, _field(addr ^ (1 << bit)), mask)


@pytest.mark.random
@pytest.mark.scenario("S-PRIORITY-FIRSTHIT")
async def test_random_priority_firsthit_overlaps(uca_pmp_checker_env, ut_check, request):
    """S-PRIORITY-FIRSTHIT / M-PRIORITY-MININDEX random 32-entry overlaps.

    Every trial overlays a locked low/high index pair in each table on random
    background entries, with opposite permissions/attributes so a wrong index
    choice or cross-entry merge changes the five response bits.
    """
    env = uca_pmp_checker_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed + 1701)
    print(f"seed={seed} node=test_random_priority_firsthit_overlaps trials=30")
    for _ in range(30):
        addr = _rand_base(rng)
        field = _field(addr)
        pmp = {}
        pma = {}
        for k in rng.sample(range(32), 8):
            pmp[k] = _rand_pmp(
                rng,
                rng.choice((0, 1, 2, 3)),
                rng.getrandbits(46),
                rng.getrandbits(48),
            )
            pma[k] = _rand_pma(
                rng,
                rng.choice((0, 1, 2, 3)),
                rng.getrandbits(46),
                rng.getrandbits(48),
            )
        i = rng.randrange(0, 31)
        j = rng.randrange(i + 1, 32)
        first_allowed = rng.choice((False, True))
        pmp[i] = _rand_pmp(
            rng,
            2,
            field,
            0,
            cfg_r=int(first_allowed),
            cfg_w=int(first_allowed),
            cfg_x=int(first_allowed),
            cfg_l=1,
        )
        pmp[j] = _rand_pmp(
            rng,
            2,
            field,
            0,
            cfg_r=int(not first_allowed),
            cfg_w=int(not first_allowed),
            cfg_x=int(not first_allowed),
            cfg_l=1,
        )
        m = rng.randrange(0, 31)
        n = rng.randrange(m + 1, 32)
        first_allowed = rng.choice((False, True))
        pma[m] = _rand_pma(
            rng,
            2,
            field,
            0,
            cfg_r=int(first_allowed),
            cfg_w=int(first_allowed),
            cfg_x=int(first_allowed),
            cfg_c=int(first_allowed),
            cfg_atomic=int(first_allowed),
        )
        pma[n] = _rand_pma(
            rng,
            2,
            field,
            0,
            cfg_r=int(not first_allowed),
            cfg_w=int(not first_allowed),
            cfg_x=int(not first_allowed),
            cfg_c=int(not first_allowed),
            cfg_atomic=int(not first_allowed),
        )
        config = build_config(
            mode=rng.randrange(4),
            debug=rng.getrandbits(1),
            pmp_overrides=pmp,
            pma_overrides=pma,
        )
        await env.check(
            addr=addr,
            cmd=rng.randrange(8),
            config=config,
            matrix_ids=["M-PRIORITY-MININDEX"],
        )


@pytest.mark.random
@pytest.mark.scenario("S-PRIORITY-CROSS")
async def test_random_priority_cross_indices(uca_pmp_checker_env, ut_check, request):
    """S-PRIORITY-CROSS / M-PRIORITY-CROSS random independent table indices."""
    env = uca_pmp_checker_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed + 1702)
    print(f"seed={seed} node=test_random_priority_cross_indices trials=30")
    for _ in range(30):
        addr = _rand_base(rng)
        field = _field(addr)
        i = rng.randrange(0, 32)
        j = rng.randrange(0, 32)
        if j == i:
            j = (j + 1) % 32
        config = build_config(
            mode=rng.randrange(4),
            debug=0,
            pmp_overrides={
                i: _rand_pmp(rng, rng.choice((2, 3)), field, 0)
            },
            pma_overrides={
                j: _rand_pma(rng, rng.choice((2, 3)), field, 0)
            },
        )
        await env.check(
            addr=addr,
            cmd=rng.randrange(8),
            config=config,
            matrix_ids=["M-PRIORITY-CROSS"],
        )


@pytest.mark.random
@pytest.mark.scenario("S-DISABLE-SHADOW")
async def test_random_disabled_shadow(uca_pmp_checker_env, ut_check, request):
    """S-DISABLE-SHADOW random disabled-index shadowing and disabled-only miss."""
    env = uca_pmp_checker_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed + 1703)
    print(f"seed={seed} node=test_random_disabled_shadow trials=24")
    for _ in range(24):
        addr = _rand_base(rng)
        field = _field(addr)
        i = rng.randrange(0, 31)
        j = rng.randrange(i + 1, 32)
        disabled_pmp = _rand_pmp(rng, 0, field, rng.getrandbits(48))
        disabled_pma = _rand_pma(rng, 0, field, rng.getrandbits(48))
        if rng.choice((1, 2)) == 1:
            upper = _field(addr + 0x1000)
            enabled_pmp = _rand_pmp(rng, 1, upper, rng.getrandbits(48))
            enabled_pma = _rand_pma(rng, 1, upper, rng.getrandbits(48))
        else:
            enabled_pmp = _rand_pmp(rng, rng.choice((2, 3)), field, 0)
            enabled_pma = _rand_pma(rng, rng.choice((2, 3)), field, 0)
        config = build_config(
            mode=rng.randrange(4),
            debug=0,
            pmp_overrides={i: disabled_pmp, j: enabled_pmp},
            pma_overrides={i: disabled_pma, j: enabled_pma},
        )
        await env.check(
            addr=addr,
            cmd=rng.randrange(8),
            config=config,
            matrix_ids=[
                "M-DISABLE-SHADOW-NOTSELECT",
                "M-DISABLE-SHADOW-FIELDS",
            ],
        )
        disabled_only = build_config(
            mode=rng.randrange(4),
            debug=0,
            pmp_overrides={i: disabled_pmp},
            pma_overrides={i: disabled_pma},
        )
        await env.check(
            addr=addr,
            cmd=rng.randrange(8),
            config=disabled_only,
            matrix_ids=[
                "M-DISABLE-SHADOW-NOTSELECT",
                "M-DISABLE-SHADOW-FIELDS",
            ],
        )


@pytest.mark.random
@pytest.mark.scenario("S-DISABLE-LOWER")
@pytest.mark.scenario("S-RANGE-DISABLED-LOWER")
async def test_random_disabled_predecessor_lower_bound(uca_pmp_checker_env, ut_check, request):
    """S-DISABLE-LOWER and S-RANGE-DISABLED-LOWER random predecessor bounds."""
    env = uca_pmp_checker_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed + 1704)
    print(
        f"seed={seed} node=test_random_disabled_predecessor_lower_bound "
        "trials=25"
    )
    for _ in range(25):
        i = rng.randrange(1, 32)
        bprev = _rand_base(rng)
        bcur = bprev + (rng.randrange(1, 0x100) << 12)
        if bcur >= (1 << 48):
            bcur = bprev + 0x1000
        pmp = {
            i - 1: _rand_pmp(rng, 0, _field(bprev), rng.getrandbits(48)),
            i: _rand_pmp(rng, 1, _field(bcur), rng.getrandbits(48)),
        }
        pma = {
            i - 1: _rand_pma(rng, 0, _field(bprev), rng.getrandbits(48)),
            i: _rand_pma(rng, 1, _field(bcur), rng.getrandbits(48)),
        }
        config = build_config(
            mode=rng.randrange(4),
            debug=0,
            pmp_overrides=pmp,
            pma_overrides=pma,
        )
        for addr in (bprev - 1, bprev, bcur - 1, bcur):
            ids = ["M-DISABLE-LOWER-BOUND"]
            if addr in (bprev - 1, bprev):
                ids.append("M-RANGE-DISABLED-LOWER")
            await env.check(
                addr=addr,
                cmd=rng.randrange(8),
                config=config,
                matrix_ids=ids,
            )


@pytest.mark.random
@pytest.mark.scenario("S-RANGE-BOUNDS")
async def test_random_range_bounds(uca_pmp_checker_env, ut_check, request):
    """S-RANGE-BOUNDS random first-zero and later-index endpoint samples."""
    env = uca_pmp_checker_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed + 1705)
    print(f"seed={seed} node=test_random_range_bounds trials=20")
    for _ in range(20):
        b0 = rng.randrange(2, 1 << 16) << 12
        cfg0 = build_config(
            mode=rng.randrange(4),
            debug=0,
            pmp_overrides={
                0: _rand_pmp(rng, 1, _field(b0), rng.getrandbits(48))
            },
            pma_overrides={
                0: _rand_pma(rng, 1, _field(b0), rng.getrandbits(48))
            },
        )
        await env.check(
            addr=0,
            cmd=rng.randrange(8),
            config=cfg0,
            matrix_ids=["M-RANGE-FIRST-ZERO", "M-RANGE-ENDPOINT-LOW"],
        )
        await env.check(
            addr=b0 - 1,
            cmd=rng.randrange(8),
            config=cfg0,
            matrix_ids=["M-RANGE-ENDPOINT-LOW"],
        )
        await env.check(
            addr=b0,
            cmd=rng.randrange(8),
            config=cfg0,
            matrix_ids=["M-RANGE-ENDPOINT-HIGH"],
        )

        i = rng.randrange(1, 32)
        bprev = rng.randrange(1, 1 << 16) << 12
        bcur = bprev + (rng.randrange(1, 0x100) << 12)
        pmp = {
            i - 1: _rand_pmp(
                rng,
                rng.choice((0, 1)),
                _field(bprev),
                rng.getrandbits(48),
            ),
            i: _rand_pmp(rng, 1, _field(bcur), rng.getrandbits(48)),
        }
        pma = {
            i - 1: _rand_pma(
                rng,
                rng.choice((0, 1)),
                _field(bprev),
                rng.getrandbits(48),
            ),
            i: _rand_pma(rng, 1, _field(bcur), rng.getrandbits(48)),
        }
        config = build_config(
            mode=rng.randrange(4),
            debug=0,
            pmp_overrides=pmp,
            pma_overrides=pma,
        )
        for addr, ids in (
            (bprev, ["M-RANGE-ENDPOINT-LOW"]),
            (bcur - 1, ["M-RANGE-ENDPOINT-LOW"]),
            (bcur, ["M-RANGE-ENDPOINT-HIGH"]),
            (bcur + 1, ["M-RANGE-ENDPOINT-HIGH"]),
        ):
            await env.check(
                addr=addr,
                cmd=rng.randrange(8),
                config=config,
                matrix_ids=ids,
            )


@pytest.mark.random
@pytest.mark.scenario("S-RANGE-EMPTY")
async def test_random_range_empty(uca_pmp_checker_env, ut_check, request):
    """S-RANGE-EMPTY random inverted/equal range bounds never hit."""
    env = uca_pmp_checker_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed + 1706)
    print(f"seed={seed} node=test_random_range_empty trials=20")
    for _ in range(20):
        i = rng.randrange(1, 32)
        bprev = rng.randrange(2, 1 << 16) << 12
        if rng.choice((True, False)):
            bcur = bprev
        else:
            steps = rng.randrange(1, min(0x100, bprev >> 12))
            bcur = bprev - (steps << 12)
        pmp = {
            i - 1: _rand_pmp(rng, 0, _field(bprev), rng.getrandbits(48)),
            i: _rand_pmp(rng, 1, _field(bcur), rng.getrandbits(48)),
        }
        pma = {
            i - 1: _rand_pma(rng, 0, _field(bprev), rng.getrandbits(48)),
            i: _rand_pma(rng, 1, _field(bcur), rng.getrandbits(48)),
        }
        config = build_config(
            mode=rng.randrange(4),
            debug=0,
            pmp_overrides=pmp,
            pma_overrides=pma,
        )
        probes = {bprev, bcur, bprev + 1, bcur - 1}
        for addr in probes:
            ev = await env.check(
                addr=addr,
                cmd=rng.randrange(8),
                config=config,
                matrix_ids=["M-RANGE-EMPTY"],
            )
            assert i not in ev.state["pmp_hits"]
            assert i not in ev.state["pma_hits"]


@pytest.mark.random
@pytest.mark.scenario("S-MASK-PARTIAL")
@pytest.mark.scenario("S-MASK-ADDR-LOW")
async def test_random_mask_partial_and_low_bits(uca_pmp_checker_env, ut_check, request):
    """Random partial masks, cfg_a 2/3 equivalence and low-address-bit bits."""
    env = uca_pmp_checker_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed + 1707)
    print(
        f"seed={seed} node=test_random_mask_partial_and_low_bits trials=18"
    )
    for _ in range(18):
        base = _rand_base(rng)
        item_low10 = rng.randrange(1, 1 << 10)
        addr_field = _field(base) | item_low10
        low_mask = rng.choice((rng.getrandbits(12), 0, 0xFFF))
        mask = ((rng.getrandbits(36) << 12) | low_mask) & MASK48
        if mask == MASK48:
            mask &= ~(1 << 12)
        if mask == MASK48:
            mask = 0
        compared = MASK48 ^ mask
        mode = rng.randrange(4)
        cmd = rng.randrange(8)
        pmp_r = rng.getrandbits(1)
        pmp_w = rng.getrandbits(1)
        pmp_x = rng.getrandbits(1)
        pma_r = rng.getrandbits(1)
        pma_w = rng.getrandbits(1)
        pma_x = rng.getrandbits(1)
        pma_c = rng.getrandbits(1)
        pma_t = rng.getrandbits(1)

        def _config(cfg_a):
            return build_config(
                mode=mode,
                debug=1,
                pmp_overrides={
                    0: PMPEntry(
                        cfg_l=1,
                        cfg_a=cfg_a,
                        cfg_r=pmp_r,
                        cfg_w=pmp_w,
                        cfg_x=pmp_x,
                        addr=addr_field,
                        mask=mask,
                    )
                },
                pma_overrides={
                    0: PMAEntry(
                        cfg_c=pma_c,
                        cfg_atomic=pma_t,
                        cfg_a=cfg_a,
                        cfg_r=pma_r,
                        cfg_w=pma_w,
                        cfg_x=pma_x,
                        addr=addr_field,
                        mask=mask,
                    )
                },
            )

        a_match = ((base & compared) | (rng.getrandbits(48) & mask)) & MASK48
        compared_bits = [b for b in range(48) if (compared >> b) & 1]
        masked_bits = [b for b in range(48) if (mask >> b) & 1]
        samples = [
            (
                a_match,
                [
                    "M-MASK-PARTIAL-MATCH",
                    "M-MASK-ITEM-LOW10",
                    "M-MASK-CODE23-EQ",
                ],
            )
        ]
        if masked_bits:
            a_ign = a_match ^ (1 << rng.choice(masked_bits))
            samples.append(
                (
                    a_ign,
                    ["M-MASK-PARTIAL-MATCH", "M-MASK-CODE23-EQ"],
                )
            )
        a_nomatch = a_match ^ (1 << rng.choice(compared_bits))
        samples.append(
            (
                a_nomatch,
                ["M-MASK-PARTIAL-NOMATCH", "M-MASK-CODE23-EQ"],
            )
        )
        low_zero = [b for b in range(12) if not ((mask >> b) & 1)]
        low_one = [b for b in range(12) if (mask >> b) & 1]
        if low_zero:
            a_bad_low = a_match ^ (1 << rng.choice(low_zero))
            samples.append(
                (
                    a_bad_low,
                    [
                        "M-MASK-PARTIAL-NOMATCH",
                        "M-MASK-REQ-LOW12",
                        "M-MASK-CODE23-EQ",
                    ],
                )
            )
        if low_one:
            a_ign_low = a_match ^ (1 << rng.choice(low_one))
            samples.append(
                (
                    a_ign_low,
                    [
                        "M-MASK-PARTIAL-MATCH",
                        "M-MASK-REQ-LOW12",
                        "M-MASK-CODE23-EQ",
                    ],
                )
            )
        cfg2 = _config(2)
        cfg3 = _config(3)
        for sample_addr, ids in samples:
            ev2 = await env.check(
                addr=sample_addr, cmd=cmd, config=cfg2, matrix_ids=ids
            )
            ev3 = await env.check(
                addr=sample_addr, cmd=cmd, config=cfg3, matrix_ids=ids
            )
            assert ev2.actual.as_tuple() == ev3.actual.as_tuple()


@pytest.mark.random
@pytest.mark.scenario("S-PRIORITY-NOHIT")
async def test_random_priority_nohit_defaults(uca_pmp_checker_env, ut_check, request):
    """S-PRIORITY-NOHIT random non-matching tables exercise default outputs."""
    env = uca_pmp_checker_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed + 1708)
    print(f"seed={seed} node=test_random_priority_nohit_defaults trials=24")
    for _ in range(24):
        addr = _rand_base(rng)
        pmp = {
            k: _nonmatching_pmp(rng, addr)
            for k in rng.sample(range(32), 12)
        }
        pma = {
            k: _nonmatching_pma(rng, addr)
            for k in rng.sample(range(32), 12)
        }
        config = build_config(
            mode=rng.randrange(4),
            debug=0,
            pmp_overrides=pmp,
            pma_overrides=pma,
        )
        ev = await env.check(
            addr=addr,
            cmd=rng.randrange(8),
            config=config,
            matrix_ids=["M-PRIORITY-DEFAULT"],
        )
        assert ev.state["pmp_hits"] == []
        assert ev.state["pma_hits"] == []


def _random_group(rng):
    addr = rng.getrandbits(48)
    cmd = rng.randrange(8)
    mode = rng.randrange(4)
    debug = rng.getrandbits(1)
    pmp = {}
    pma = {}
    for k in rng.sample(range(32), 3):
        pmp[k] = _rand_pmp(
            rng,
            rng.choice((0, 1, 2, 3)),
            rng.getrandbits(46),
            rng.getrandbits(48),
        )
        pma[k] = _rand_pma(
            rng,
            rng.choice((0, 1, 2, 3)),
            rng.getrandbits(46),
            rng.getrandbits(48),
        )
    return addr, cmd, mode, debug, pmp, pma


@pytest.mark.random
@pytest.mark.scenario("S-COMB-STATELESS")
async def test_random_comb_stateless_sequences(uca_pmp_checker_env, ut_check, request):
    """S-COMB-STATELESS random change stream followed by replayed revisits."""
    env = uca_pmp_checker_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = random.Random(seed + 1709)
    print(f"seed={seed} node=test_random_comb_stateless_sequences changes=8")
    groups = []
    seen = set()
    while len(groups) < 8:
        addr, cmd, mode, debug, pmp, pma = _random_group(rng)
        key = (addr, cmd, mode, debug)
        if key in seen:
            continue
        seen.add(key)
        groups.append((addr, cmd, mode, debug, pmp, pma))
    order = list(range(len(groups)))
    rng.shuffle(order)
    first = {}
    for k in order:
        addr, cmd, mode, debug, pmp, pma = groups[k]
        config = build_config(
            mode=mode, debug=debug, pmp_overrides=pmp, pma_overrides=pma
        )
        ev = await env.check(
            addr=addr,
            cmd=cmd,
            config=config,
            matrix_ids=["M-COMB-RECOMPUTE", "M-COMB-NOHISTORY"],
        )
        first[k] = ev.actual.as_tuple()
    revisits = rng.sample(order, 4)
    rng.shuffle(revisits)
    for k in revisits:
        addr, cmd, mode, debug, pmp, pma = groups[k]
        config = build_config(
            mode=mode, debug=debug, pmp_overrides=pmp, pma_overrides=pma
        )
        ev = await env.check(
            addr=addr,
            cmd=cmd,
            config=config,
            matrix_ids=["M-COMB-REPEAT"],
        )
        assert ev.actual.as_tuple() == first[k]
