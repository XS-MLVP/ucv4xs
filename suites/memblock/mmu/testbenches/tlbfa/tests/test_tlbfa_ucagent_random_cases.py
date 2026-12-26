"""Constrained-random real-DUT cases for TLBFA scenarios.

Each case draws legal inputs from ``random.Random(task_seed)`` and compares
real DUT responses against specification-derived independent formulas and the
independent reference model through ``ut_check`` on the scenario matrix units.
Every case settles obligations with a bounded finish.
"""

from __future__ import annotations

from random import Random

import pytest

from suites.memblock.mmu.testbenches.tlbfa.env.ucagent.transactions import (
    Context,
    FillRequest,
    LookupRequest,
    SfenceRequest,
)

TAG_MASK = (1 << 35) - 1
PPN33_MASK = (1 << 33) - 1
PPN36_MASK = (1 << 36) - 1


def _tag(vpn: int) -> int:
    return (vpn >> 3) & TAG_MASK


def _fresh_vpn(rng: Random, prefixes: set[int]) -> int:
    while True:
        prefix = rng.randrange(1 << 11)
        if prefix not in prefixes:
            prefixes.add(prefix)
            return (prefix << 27) | rng.randrange(1 << 27)


def _ctx_for(mode: int, *, asid: int = 0, vmid: int = 0, **changes) -> Context:
    if mode == 0:
        base = Context(
            satp_asid=asid,
            vsatp_asid=(asid ^ 0x1555) & 0xFFFF,
            hgatp_vmid=(vmid ^ 0x2AAA) & 0xFFFF,
        )
    elif mode == 2:
        base = Context(
            satp_asid=(asid ^ 0x0F0F) & 0xFFFF,
            vsatp_asid=(asid ^ 0x5555) & 0xFFFF,
            hgatp_vmid=vmid,
        )
    else:
        base = Context(
            satp_asid=(asid ^ 0x0AAA) & 0xFFFF,
            vsatp_asid=asid,
            hgatp_vmid=vmid,
        )
    return base.replace(**changes)


def _rand_ctx(rng: Random) -> Context:
    return Context(
        satp_asid=rng.randrange(1 << 16),
        vsatp_asid=rng.randrange(1 << 16),
        hgatp_vmid=rng.randrange(1 << 16),
        mbmc_BME=rng.randrange(2),
        mbmc_CMODE=rng.randrange(2),
        priv_fenceVirt=rng.randrange(2),
        pfRefresh_enable=0,
    )


def _make_fill(way: int, mode: int, vpn: int, **overrides) -> FillRequest:
    tag = _tag(vpn)
    sub = vpn & 0x7
    base = FillRequest(
        wayIdx=way,
        s2xlate=mode,
        valid=1,
        s1_entry_tag=tag,
        s1_entry_asid=0,
        s1_entry_vmid=0,
        s1_entry_n=0,
        s1_entry_pbmt=0,
        s1_entry_perm_d=0,
        s1_entry_perm_a=0,
        s1_entry_perm_g=0,
        s1_entry_perm_u=0,
        s1_entry_perm_x=1,
        s1_entry_perm_w=1,
        s1_entry_perm_r=1,
        s1_entry_level=0,
        s1_entry_v=1,
        s1_entry_ppn=0,
        s1_ppn_low=(0, 0, 0, 0, 0, 0, 0, 0),
        s1_valididx=0xFF,
        s1_pteidx=0xFF,
        s1_pf=0,
        s1_af=0,
        s2_entry_tag=((tag << 3) | sub) & ((1 << 38) - 1),
        s2_entry_vmid=0,
        s2_entry_n=0,
        s2_entry_pbmt=0,
        s2_entry_ppn=0,
        s2_entry_perm_d=0,
        s2_entry_perm_a=0,
        s2_entry_perm_x=0,
        s2_entry_perm_w=0,
        s2_entry_perm_r=0,
        s2_entry_level=0,
        s2_gpf=0,
        s2_gaf=0,
        fromHwPrefetch=0,
    )
    return base.replace(**overrides)


def _transformed_s2_ppn(s2_ppn: int, s2_tag: int, s2_level: int, s2_n: int) -> int:
    base = s2_ppn & PPN36_MASK
    if s2_level == 1:
        return (base & ~0x1FF) | (s2_tag & 0x1FF)
    if s2_level == 2:
        return (base & ~0x3FFFF) | (s2_tag & 0x3FFFF)
    if s2_level == 3:
        return (base & ~0x7FFFFFF) | (s2_tag & 0x7FFFFFF)
    if s2_n == 1:
        return (base & ~0xF) | (s2_tag & 0xF)
    return base


def _read_ppn(body36: int, ppn_low, level: int, n: int, vpn: int) -> int:
    if level == 0:
        if n:
            return (body36 & ~0xF) | (vpn & 0xF)
        return (body36 & ~0x7) | (ppn_low[vpn & 0x7] & 0x7)
    if level == 1:
        return (body36 & ~0x1FF) | (vpn & 0x1FF)
    if level == 2:
        return (body36 & ~0x3FFFF) | (vpn & 0x3FFFF)
    if level == 3:
        return (body36 & ~0x7FFFFFF) | (vpn & 0x7FFFFFF)
    return body36


def _mode3_level_n(
    s1_level: int,
    s2_level: int,
    s1_n: int,
    s2_n: int,
    s1_pf: int,
    s1_af: int,
    s2_gpf: int,
    s2_gaf: int,
    s1_v: int,
    s1_rwx: int,
) -> tuple[int, int]:
    s1_rwx_v = bool(s1_v and s1_rwx)
    if s1_pf or s1_af or ((s2_gpf or s2_gaf) and not s1_rwx_v):
        level = s1_level
    else:
        level = min(s1_level, s2_level)
    n = int(
        bool(
            (s1_n & s2_n)
            | (s1_n & int(s2_level != 0))
            | (s2_n & int(s1_level != 0))
        )
    )
    return level, n


def _tag_matches(tag: int, level: int, n: int, vpn: int) -> bool:
    if ((tag >> 24) & 0x7FF) != ((vpn >> 27) & 0x7FF):
        return False
    if level != 3 and ((tag >> 15) & 0x1FF) != ((vpn >> 18) & 0x1FF):
        return False
    if level < 2 and ((tag >> 6) & 0x1FF) != ((vpn >> 9) & 0x1FF):
        return False
    if level == 0:
        if n:
            if ((tag >> 1) & 0x1F) != ((vpn >> 4) & 0x1F):
                return False
        elif (tag & 0x3F) != ((vpn >> 3) & 0x3F):
            return False
    return True


def _tracked_entry(
    rng: Random,
    way: int,
    mode: int,
    vpn: int,
    *,
    asid: int | None = None,
    vmid: int | None = None,
    perm_g: int | None = None,
    s1_level: int | None = None,
    s1_n: int | None = None,
    s2_level: int | None = None,
    s2_n: int | None = None,
    s1_pf: int = 0,
    s1_af: int = 0,
    s2_gpf: int = 0,
    s2_gaf: int = 0,
    from_hw: int = 0,
) -> dict:
    tag = _tag(vpn)
    sub = vpn & 0x7
    asid = rng.randrange(1 << 16) if asid is None else asid
    vmid = rng.randrange(1 << 14) if vmid is None else vmid
    perm_g = rng.randrange(2) if perm_g is None else perm_g
    s1_level = rng.randrange(4) if s1_level is None else s1_level
    s1_n = rng.randrange(2) if s1_n is None else s1_n
    s2_level = rng.randrange(4) if s2_level is None else s2_level
    s2_n = rng.randrange(2) if s2_n is None else s2_n
    s1_ppn = rng.randrange(1 << 41)
    low = tuple(rng.randrange(8) for _ in range(8))
    s2_tag = ((tag << 3) | sub) & ((1 << 38) - 1)
    s2_ppn = rng.randrange(1 << 38)
    if mode == 2:
        stored_level, stored_n = s2_level, s2_n
        transformed = _transformed_s2_ppn(s2_ppn, s2_tag, s2_level, s2_n)
        ppn = _read_ppn(
            transformed, (transformed & 0x7,) * 8, stored_level, stored_n, vpn
        )
        is_super = stored_level != 0 or stored_n != 0
        valididx = 0xFF if is_super else (1 << sub)
        pteidx = 1 << sub
    elif mode == 3:
        stored_level, stored_n = _mode3_level_n(
            s1_level, s2_level, s1_n, s2_n, s1_pf, s1_af, s2_gpf, s2_gaf, 1, 1
        )
        transformed = _transformed_s2_ppn(s2_ppn, s2_tag, s2_level, s2_n)
        ppn = _read_ppn(
            transformed, (transformed & 0x7,) * 8, stored_level, stored_n, vpn
        )
        valididx = 0xFF
        pteidx = 0xFF
    else:
        stored_level, stored_n = s1_level, s1_n
        ppn = _read_ppn((s1_ppn & PPN33_MASK) << 3, low, stored_level, stored_n, vpn)
        valididx = 0xFF
        pteidx = 0xFF
    fill = _make_fill(
        way,
        mode,
        vpn,
        s1_entry_asid=asid,
        s1_entry_vmid=vmid,
        s1_entry_perm_g=perm_g,
        s1_entry_level=s1_level,
        s1_entry_n=s1_n,
        s1_entry_ppn=s1_ppn,
        s1_ppn_low=low,
        s1_valididx=0xFF,
        s1_pteidx=0xFF,
        s1_pf=s1_pf,
        s1_af=s1_af,
        s2_entry_tag=s2_tag,
        s2_entry_vmid=vmid,
        s2_entry_level=s2_level,
        s2_entry_n=s2_n,
        s2_entry_ppn=s2_ppn,
        s2_gpf=s2_gpf,
        s2_gaf=s2_gaf,
        fromHwPrefetch=from_hw,
    )
    return {
        "way": way,
        "mode": mode,
        "vpn": vpn,
        "asid": asid,
        "vmid": vmid,
        "perm_g": perm_g,
        "tag": tag,
        "level": stored_level,
        "n": stored_n,
        "valididx": valididx,
        "pteidx": pteidx,
        "ppn": ppn,
        "fill": fill,
        "s2_tag": s2_tag,
    }


async def _probe(
    env,
    rec: dict,
    *,
    units=None,
    context: Context | None = None,
    pf_clear: int = 0,
):
    if context is None:
        context = _ctx_for(rec["mode"], asid=rec["asid"], vmid=rec["vmid"])
    return await env.lookup(
        rec["vpn"],
        rec["mode"],
        context=context,
        pf_clear=pf_clear,
        units=units,
    )


@pytest.mark.random
@pytest.mark.scenario("S-FILL-MODE0")
async def test_random_fill_mode0(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for _ in range(6):
        way = rng.randrange(48)
        vpn = _fresh_vpn(rng, prefixes)
        level = rng.randrange(4)
        n = rng.randrange(2)
        ppn = rng.randrange(1 << 41)
        low = tuple(rng.randrange(8) for _ in range(8))
        asid = rng.randrange(1 << 16)
        fill = _make_fill(
            way,
            0,
            vpn,
            s1_entry_asid=asid,
            s1_entry_level=level,
            s1_entry_n=n,
            s1_entry_ppn=ppn,
            s1_ppn_low=low,
        )
        await env.cycle(fill=fill, context=Context(), pf_clear=0)
        body = (ppn & PPN33_MASK) << 3
        units = {
            "read": "M-MODE0-HIT",
            "payload": "M-MODE0-PPNLOW",
            "ppn": "M-MODE0-PPNLOW",
        }
        obs = await env.lookup(
            vpn, 0, context=_ctx_for(0, asid=asid), units=units
        )
        assert obs.hit == 1 and obs.multi_hit == 0
        assert obs.ppn == _read_ppn(body, low, level, n, vpn)
        if level == 0 and n == 0:
            vpn2 = (vpn & ~0x7) | ((vpn & 0x7) ^ 1)
            obs2 = await env.lookup(
                vpn2, 0, context=_ctx_for(0, asid=asid), units=units
            )
            assert obs2.hit == 1
            assert obs2.ppn == _read_ppn(body, low, level, n, vpn2)
        miss_vpn = _fresh_vpn(rng, prefixes)
        miss = await env.lookup(
            miss_vpn,
            0,
            context=_ctx_for(0, asid=asid),
            units={"read": "M-MODE0-NOWRITE"},
        )
        assert miss.hit == 0 and miss.multi_hit == 0
    print(f"random fill mode0 seed={seed} iterations=6")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-FILL-MODE1")
async def test_random_fill_mode1(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for _ in range(5):
        way = rng.randrange(48)
        vpn = _fresh_vpn(rng, prefixes)
        asid = rng.randrange(1 << 16)
        vmid = rng.randrange(1 << 14)
        level = rng.randrange(4)
        n = rng.randrange(2)
        ppn = rng.randrange(1 << 41)
        low = tuple(rng.randrange(8) for _ in range(8))
        perm_g = rng.randrange(2)
        pbmt = rng.randrange(4)
        g_pbmt = rng.randrange(4)
        fill = _make_fill(
            way,
            1,
            vpn,
            s1_entry_asid=asid,
            s1_entry_vmid=vmid,
            s1_entry_perm_g=perm_g,
            s1_entry_level=level,
            s1_entry_n=n,
            s1_entry_ppn=ppn,
            s1_ppn_low=low,
            s1_entry_pbmt=pbmt,
            s2_entry_pbmt=g_pbmt,
        )
        await env.cycle(fill=fill, context=Context(), pf_clear=0)
        exp = _read_ppn((ppn & PPN33_MASK) << 3, low, level, n, vpn)
        match = await env.lookup(
            vpn,
            1,
            context=_ctx_for(1, asid=asid, vmid=vmid),
            units={
                "read": "M-MODE1-MATCH",
                "payload": "M-MODE1-MATCH",
                "ppn": "M-MODE1-MATCH",
            },
        )
        assert match.hit == 1 and match.multi_hit == 0
        assert match.ppn == exp
        assert match.actual["s2xlate"] == 1
        assert match.actual["pbmt"] == pbmt
        assert match.actual["g_pbmt"] == g_pbmt
        wrong_asid = await env.lookup(
            vpn,
            1,
            context=_ctx_for(1, asid=asid ^ 1, vmid=vmid),
            units={"read": "M-MODE1-ASID-MISS"},
        )
        if perm_g:
            assert wrong_asid.hit == 1 and wrong_asid.ppn == exp
        else:
            assert wrong_asid.hit == 0 and wrong_asid.multi_hit == 0
        high_vmid = await env.lookup(
            vpn,
            1,
            context=_ctx_for(1, asid=asid, vmid=vmid | (0b11 << 14)),
            units={"read": "M-MODE1-VMID-EXT"},
        )
        assert high_vmid.hit == 0 and high_vmid.multi_hit == 0
    print(f"random fill mode1 seed={seed} iterations=5")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-FILL-MODE2")
async def test_random_fill_mode2(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for _ in range(6):
        way = rng.randrange(48)
        vpn = _fresh_vpn(rng, prefixes)
        sub = vpn & 0x7
        tag = _tag(vpn)
        s2_tag = ((tag << 3) | sub) & ((1 << 38) - 1)
        vmid = rng.randrange(1 << 14)
        s2_level = rng.randrange(4)
        s2_n = rng.randrange(2)
        s2_ppn = rng.randrange(1 << 38)
        fill = _make_fill(
            way,
            2,
            vpn,
            s1_entry_tag=rng.randrange(1 << 35),
            s1_entry_asid=rng.randrange(1 << 16),
            s1_entry_vmid=rng.randrange(1 << 14),
            s1_entry_level=rng.randrange(4),
            s1_entry_n=rng.randrange(2),
            s1_entry_ppn=rng.randrange(1 << 41),
            s1_ppn_low=tuple(rng.randrange(8) for _ in range(8)),
            s2_entry_tag=s2_tag,
            s2_entry_vmid=vmid,
            s2_entry_level=s2_level,
            s2_entry_n=s2_n,
            s2_entry_ppn=s2_ppn,
        )
        await env.cycle(fill=fill, context=Context(), pf_clear=0)
        transformed = _transformed_s2_ppn(s2_ppn, s2_tag, s2_level, s2_n)
        exp = _read_ppn(
            transformed, (transformed & 0x7,) * 8, s2_level, s2_n, vpn
        )
        ctx = _ctx_for(2, asid=rng.randrange(1 << 16), vmid=vmid)
        obs = await env.lookup(
            vpn,
            2,
            context=ctx,
            units={
                "read": "M-MODE2-TRANSFORM",
                "payload": "M-MODE2-TRANSFORM",
                "ppn": "M-MODE2-TRANSFORM",
            },
        )
        assert obs.hit == 1 and obs.multi_hit == 0
        assert obs.ppn == exp
        assert obs.actual["s2xlate"] == 2
        if s2_level == 0 and s2_n == 0:
            alt = (vpn & ~0x7) | ((sub + rng.randrange(1, 8)) & 0x7)
            miss_sub = await env.lookup(
                alt, 2, context=ctx, units={"read": "M-MODE2-SUBENTRY"}
            )
            assert miss_sub.hit == 0 and miss_sub.multi_hit == 0
        wrong_vmid = await env.lookup(
            vpn,
            2,
            context=_ctx_for(2, asid=0, vmid=(vmid ^ 1) & 0x3FFF),
            units={"read": "M-MODE2-ASID-SKIP"},
        )
        assert wrong_vmid.hit == 0 and wrong_vmid.multi_hit == 0
        high_vmid = await env.lookup(
            vpn,
            2,
            context=_ctx_for(2, asid=0, vmid=vmid | (0b11 << 14)),
            units={"read": "M-MODE2-ASID-SKIP"},
        )
        assert high_vmid.hit == 0 and high_vmid.multi_hit == 0
    print(f"random fill mode2 seed={seed} iterations=6")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-FILL-MODE3")
async def test_random_fill_mode3(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for _ in range(8):
        way = rng.randrange(48)
        vpn = _fresh_vpn(rng, prefixes)
        asid = rng.randrange(1 << 16)
        vmid = rng.randrange(1 << 14)
        s1_level = rng.randrange(4)
        s2_level = rng.randrange(4)
        s1_n = rng.randrange(2)
        s2_n = rng.randrange(2)
        s1_pf = rng.randrange(2)
        s1_af = rng.randrange(2)
        s2_gpf = rng.randrange(2)
        s2_gaf = rng.randrange(2)
        s1_v = rng.randrange(2)
        s1_r = rng.randrange(2)
        s1_w = rng.randrange(2)
        s1_x = rng.randrange(2)
        s1_rwx = 1 if (s1_r or s1_w or s1_x) else 0
        s1_ppn = rng.randrange(1 << 41)
        low = tuple(rng.randrange(8) for _ in range(8))
        s2_tag = rng.randrange(1 << 38)
        s2_ppn = rng.randrange(1 << 38)
        fill = _make_fill(
            way,
            3,
            vpn,
            s1_entry_asid=asid,
            s1_entry_vmid=vmid,
            s1_entry_level=s1_level,
            s1_entry_n=s1_n,
            s1_entry_ppn=s1_ppn,
            s1_ppn_low=low,
            s1_entry_v=s1_v,
            s1_entry_perm_r=s1_r,
            s1_entry_perm_w=s1_w,
            s1_entry_perm_x=s1_x,
            s1_pf=s1_pf,
            s1_af=s1_af,
            s2_entry_tag=s2_tag,
            s2_entry_level=s2_level,
            s2_entry_n=s2_n,
            s2_entry_ppn=s2_ppn,
            s2_gpf=s2_gpf,
            s2_gaf=s2_gaf,
        )
        await env.cycle(fill=fill, context=Context(), pf_clear=0)
        level, n = _mode3_level_n(
            s1_level,
            s2_level,
            s1_n,
            s2_n,
            s1_pf,
            s1_af,
            s2_gpf,
            s2_gaf,
            s1_v,
            s1_rwx,
        )
        transformed = _transformed_s2_ppn(s2_ppn, s2_tag, s2_level, s2_n)
        exp = _read_ppn(transformed, (transformed & 0x7,) * 8, level, n, vpn)
        ctx = _ctx_for(3, asid=asid, vmid=vmid)
        obs = await env.lookup(
            vpn,
            3,
            context=ctx,
            units={
                "read": "M-MODE3-INNER-LEVEL",
                "payload": "M-MODE3-PPN-S2LEVEL",
                "ppn": "M-MODE3-PPN-S2LEVEL",
            },
        )
        assert obs.hit == 1 and obs.multi_hit == 0
        assert obs.ppn == exp
        assert obs.actual["s2xlate"] == 3
        wrong_asid = await env.lookup(
            vpn,
            3,
            context=_ctx_for(3, asid=asid ^ 1, vmid=vmid),
            units={"read": "M-MODE3-MATCH-ASID"},
        )
        assert wrong_asid.hit == 0 and wrong_asid.multi_hit == 0
        wrong_vmid = await env.lookup(
            vpn,
            3,
            context=_ctx_for(3, asid=asid, vmid=vmid ^ (1 << 13)),
            units={"read": "M-MODE3-MATCH-ASID"},
        )
        assert wrong_vmid.hit == 0 and wrong_vmid.multi_hit == 0
    print(f"random fill mode3 seed={seed} iterations=8")
    await env.finish(observe_cycles=1, timeout_cycles=4)

@pytest.mark.random
@pytest.mark.scenario("S-MATCH-CONTEXT")
async def test_random_match_context(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for _ in range(6):
        way = rng.randrange(48)
        vpn = _fresh_vpn(rng, prefixes)
        mode = rng.randrange(4)
        asid = rng.randrange(1 << 16)
        vmid = rng.randrange(1 << 14)
        perm_g = rng.randrange(2)
        rec = _tracked_entry(
            rng,
            way,
            mode,
            vpn,
            asid=asid,
            vmid=vmid,
            perm_g=perm_g,
            s1_level=0,
            s1_n=0,
            s2_level=0,
            s2_n=0,
        )
        await env.cycle(fill=rec["fill"], context=Context(), pf_clear=0)
        match = await _probe(
            env,
            rec,
            units={
                "read": "M-MATCH-CONTEXT-SWITCH",
                "payload": "M-MATCH-CONTEXT-SWITCH",
                "ppn": "M-MATCH-CONTEXT-SWITCH",
            },
        )
        assert match.hit == 1 and match.multi_hit == 0
        assert match.ppn == rec["ppn"]
        if mode == 2:
            wrong_asid = await _probe(
                env,
                rec,
                context=_ctx_for(2, asid=(asid ^ 1) & 0xFFFF, vmid=vmid),
                units={"read": "M-MATCH-CONTEXT-ASID"},
            )
            assert wrong_asid.hit == 1 and wrong_asid.ppn == rec["ppn"]
        else:
            wrong_asid = await _probe(
                env,
                rec,
                context=_ctx_for(mode, asid=(asid ^ 1) & 0xFFFF, vmid=vmid),
                units={"read": "M-MATCH-CONTEXT-ASID"},
            )
            if perm_g:
                assert wrong_asid.hit == 1 and wrong_asid.ppn == rec["ppn"]
            else:
                assert wrong_asid.hit == 0 and wrong_asid.multi_hit == 0
        if mode == 0:
            other_vmid = await _probe(
                env,
                rec,
                context=_ctx_for(0, asid=asid, vmid=(vmid ^ 0x2AAA) & 0x3FFF),
                units={"read": "M-MATCH-CONTEXT-VMID"},
            )
            assert other_vmid.hit == 1 and other_vmid.ppn == rec["ppn"]
        else:
            other_vmid = await _probe(
                env,
                rec,
                context=_ctx_for(mode, asid=asid, vmid=(vmid ^ 1) & 0x3FFF),
                units={"read": "M-MATCH-CONTEXT-VMID"},
            )
            assert other_vmid.hit == 0 and other_vmid.multi_hit == 0
            high_vmid = await _probe(
                env,
                rec,
                context=_ctx_for(
                    mode, asid=asid, vmid=vmid | (0b11 << 14)
                ),
                units={"read": "M-MATCH-CONTEXT-VMID"},
            )
            assert high_vmid.hit == 0 and high_vmid.multi_hit == 0
    print(f"random match context seed={seed} iterations=6")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-MATCH-SUBENTRY")
async def test_random_match_subentry(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for _ in range(8):
        way = rng.randrange(48)
        vpn = _fresh_vpn(rng, prefixes)
        sub = vpn & 0x7
        mode = rng.randrange(4)
        asid = rng.randrange(1 << 16)
        vmid = rng.randrange(1 << 14)
        s1_level = rng.randrange(4)
        s1_n = rng.randrange(2)
        s2_level = rng.randrange(4)
        s2_n = rng.randrange(2)
        s1_ppn = rng.randrange(1 << 41)
        low = tuple(rng.randrange(8) for _ in range(8))
        s2_ppn = rng.randrange(1 << 38)
        s2_tag = ((_tag(vpn) << 3) | sub) & ((1 << 38) - 1)
        valididx_bits = rng.randrange(1 << 8) | (1 << sub)
        pteidx_bits = rng.randrange(1 << 8) | (1 << sub)
        fill = _make_fill(
            way,
            mode,
            vpn,
            s1_entry_asid=asid,
            s1_entry_vmid=vmid,
            s1_entry_level=s1_level,
            s1_entry_n=s1_n,
            s1_entry_ppn=s1_ppn,
            s1_ppn_low=low,
            s1_valididx=valididx_bits,
            s1_pteidx=pteidx_bits,
            s2_entry_tag=s2_tag,
            s2_entry_vmid=vmid,
            s2_entry_level=s2_level,
            s2_entry_n=s2_n,
            s2_entry_ppn=s2_ppn,
        )
        await env.cycle(fill=fill, context=Context(), pf_clear=0)
        if mode == 2:
            stored_level, stored_n = s2_level, s2_n
            stored_tag = _tag(vpn)
            transformed = _transformed_s2_ppn(s2_ppn, s2_tag, s2_level, s2_n)
            is_super = stored_level != 0 or stored_n != 0
            eff_valididx = 0xFF if is_super else (1 << sub)
            eff_pteidx = 1 << sub
        elif mode == 3:
            stored_level, stored_n = _mode3_level_n(
                s1_level, s2_level, s1_n, s2_n, 0, 0, 0, 0, 1, 1
            )
            stored_tag = _tag(vpn)
            transformed = _transformed_s2_ppn(s2_ppn, s2_tag, s2_level, s2_n)
            is_super = stored_level != 0 or stored_n != 0
            eff_valididx = 0xFF if is_super else valididx_bits
            eff_pteidx = pteidx_bits
        else:
            stored_level, stored_n = s1_level, s1_n
            stored_tag = _tag(vpn)
            is_super = stored_level != 0 or stored_n != 0
            eff_valididx = 0xFF if is_super else valididx_bits
            eff_pteidx = pteidx_bits
            transformed = None

        def ppn_at(p: int) -> int:
            if mode in (0, 1):
                return _read_ppn(
                    (s1_ppn & PPN33_MASK) << 3, low, stored_level, stored_n, p
                )
            return _read_ppn(
                transformed,
                (transformed & 0x7,) * 8,
                stored_level,
                stored_n,
                p,
            )

        pte_required = mode in (2, 3) and stored_level == 0 and stored_n == 0
        alt_sub = (vpn & ~0x7) | ((sub + rng.randrange(1, 8)) & 0x7)
        probes = [
            (vpn, "pte" if pte_required else "sub"),
            (alt_sub, "pte" if pte_required else "sub"),
            (vpn ^ (1 << (3 + rng.randrange(6))), "width"),
            (vpn ^ (1 << (9 + rng.randrange(29))), "width"),
        ]
        ctx = _ctx_for(mode, asid=asid, vmid=vmid)
        for p, kind in probes:
            tag_ok = _tag_matches(stored_tag, stored_level, stored_n, p)
            psub = p & 0x7
            valid_ok = is_super or bool((eff_valididx >> psub) & 1)
            pte_ok = (not pte_required) or bool((eff_pteidx >> psub) & 1)
            exp_hit = int(tag_ok and valid_ok and pte_ok)
            if kind == "pte":
                unit = "M-MATCH-PTEIDX"
            elif kind == "sub":
                unit = "M-MATCH-SUBENTRY-VALID"
            else:
                unit = "M-MATCH-LEVEL-WIDTH"
            obs = await env.lookup(p, mode, context=ctx, units={"read": unit})
            assert obs.hit == exp_hit, (
                f"probe={p:#x} mode={mode} level={stored_level} n={stored_n}"
            )
            if exp_hit:
                assert obs.ppn == ppn_at(p)
    print(f"random match subentry seed={seed} iterations=8")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-MATCH-REJECT-CONFLICT")
async def test_random_match_reject_conflict(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for i in range(6):
        kind = i % 3
        w0 = (4 * i) % 48
        w1 = w0 + 1
        if kind == 0:
            vpn = _fresh_vpn(rng, prefixes)
            mode = rng.randrange(4)
            asid = rng.randrange(1 << 16)
            vmid = rng.randrange(1 << 14)
            for way in (w0, w1):
                rec = _tracked_entry(
                    rng,
                    way,
                    mode,
                    vpn,
                    asid=asid,
                    vmid=vmid,
                    perm_g=0,
                    s1_level=0,
                    s1_n=0,
                    s2_level=0,
                    s2_n=0,
                )
                await env.cycle(fill=rec["fill"], context=Context(), pf_clear=0)
            ctx = _ctx_for(mode, asid=asid, vmid=vmid)
            conflict = await env.lookup(
                vpn,
                mode,
                context=ctx,
                units={"read": "M-MATCH-MULTIHIT"},
            )
            assert conflict.multi_hit == 1 and conflict.hit == 0
            idle = await env.cycle(
                units={
                    "read": "M-MATCH-CONFLICT-NEXT",
                    "touch": "M-MATCH-CONFLICT-NEXT",
                }
            )
            assert idle.multi_hit == 0 and idle.touch_valid == 0
            after = await env.lookup(
                vpn,
                mode,
                context=ctx,
                units={"read": "M-MATCH-CONFLICT-NEXT"},
            )
            assert after.hit == 0 and after.multi_hit == 0
        elif kind == 1:
            vpn_old = _fresh_vpn(rng, prefixes)
            mode = rng.randrange(4)
            asid = rng.randrange(1 << 16)
            vmid = rng.randrange(1 << 14)
            old = _tracked_entry(
                rng,
                w0,
                mode,
                vpn_old,
                asid=asid,
                vmid=vmid,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            await env.cycle(fill=old["fill"], context=Context(), pf_clear=0)
            vpn_new = _fresh_vpn(rng, prefixes)
            new = _tracked_entry(
                rng,
                w0,
                mode,
                vpn_new,
                asid=asid,
                vmid=vmid,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            ctx = _ctx_for(mode, asid=asid, vmid=vmid)
            edge = await env.cycle(
                fill=new["fill"],
                lookup=LookupRequest(valid=1, vpn=vpn_old, s2xlate=mode),
                context=ctx,
                pf_clear=0,
                units={"read": "M-MATCH-SAMEWAY-MASK"},
            )
            assert edge.hit == 0 and edge.multi_hit == 0
            oldp = await env.lookup(
                vpn_old,
                mode,
                context=ctx,
                units={"read": "M-MATCH-SAMEWAY-MASK"},
            )
            assert oldp.hit == 0 and oldp.multi_hit == 0
            newp = await env.lookup(
                vpn_new,
                mode,
                context=ctx,
                units={
                    "read": "M-MATCH-SAMEWAY-MASK",
                    "payload": "M-MATCH-SAMEWAY-MASK",
                    "ppn": "M-MATCH-SAMEWAY-MASK",
                },
            )
            assert newp.hit == 1 and newp.ppn == new["ppn"]
        else:
            vpn = _fresh_vpn(rng, prefixes)
            mode = rng.randrange(4)
            asid = rng.randrange(1 << 16)
            vmid = rng.randrange(1 << 14)
            faults = {"s2_gpf": 1} if mode == 2 else {"s1_pf": 1}
            rec = _tracked_entry(
                rng,
                w0,
                mode,
                vpn,
                asid=asid,
                vmid=vmid,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
                from_hw=1,
                **faults,
            )
            await env.cycle(fill=rec["fill"], context=Context(), pf_clear=0)
            ctx = _ctx_for(mode, asid=asid, vmid=vmid)
            rej = await env.lookup(
                vpn,
                mode,
                context=ctx,
                units={"read": "M-MATCH-REJECT"},
            )
            assert rej.hit == 0 and rej.multi_hit == 0
            empty_vpn = _fresh_vpn(rng, prefixes)
            empty = await env.lookup(
                empty_vpn,
                mode,
                context=ctx,
                units={"read": "M-MATCH-REJECT"},
            )
            assert empty.hit == 0 and empty.multi_hit == 0
    print(f"random match reject/conflict seed={seed} iterations=6")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-PPN-ATTR")
async def test_random_ppn_attr(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for _ in range(8):
        way = rng.randrange(48)
        vpn = _fresh_vpn(rng, prefixes)
        mode = rng.randrange(4)
        asid = rng.randrange(1 << 16)
        vmid = rng.randrange(1 << 14)
        s1_level = rng.randrange(4)
        s2_level = rng.randrange(4)
        s1_n = rng.randrange(2)
        s2_n = rng.randrange(2)
        s1_pf = rng.randrange(2)
        s1_af = rng.randrange(2)
        s2_gpf = rng.randrange(2)
        s2_gaf = rng.randrange(2)
        s1_v = rng.randrange(2)
        s1_d = rng.randrange(2)
        s1_a = rng.randrange(2)
        s1_u = rng.randrange(2)
        s1_x = rng.randrange(2)
        s1_w = rng.randrange(2)
        s1_r = rng.randrange(2)
        s2_d = rng.randrange(2)
        s2_a = rng.randrange(2)
        s2_x = rng.randrange(2)
        s2_w = rng.randrange(2)
        s2_r = rng.randrange(2)
        pbmt = rng.randrange(4)
        g_pbmt = rng.randrange(4)
        s1_ppn = rng.randrange(1 << 41)
        low = tuple(rng.randrange(8) for _ in range(8))
        sub = vpn & 0x7
        if mode == 2:
            s2_tag = ((_tag(vpn) << 3) | sub) & ((1 << 38) - 1)
        else:
            s2_tag = rng.randrange(1 << 38)
        s2_ppn = rng.randrange(1 << 38)
        fill = _make_fill(
            way,
            mode,
            vpn,
            s1_entry_asid=asid,
            s1_entry_vmid=vmid,
            s1_entry_level=s1_level,
            s1_entry_n=s1_n,
            s1_entry_ppn=s1_ppn,
            s1_ppn_low=low,
            s1_entry_pbmt=pbmt,
            s2_entry_pbmt=g_pbmt,
            s1_entry_v=s1_v,
            s1_entry_perm_d=s1_d,
            s1_entry_perm_a=s1_a,
            s1_entry_perm_u=s1_u,
            s1_entry_perm_x=s1_x,
            s1_entry_perm_w=s1_w,
            s1_entry_perm_r=s1_r,
            s1_pf=s1_pf,
            s1_af=s1_af,
            s2_entry_tag=s2_tag,
            s2_entry_vmid=vmid,
            s2_entry_level=s2_level,
            s2_entry_n=s2_n,
            s2_entry_ppn=s2_ppn,
            s2_gpf=s2_gpf,
            s2_gaf=s2_gaf,
            s2_entry_perm_d=s2_d,
            s2_entry_perm_a=s2_a,
            s2_entry_perm_x=s2_x,
            s2_entry_perm_w=s2_w,
            s2_entry_perm_r=s2_r,
        )
        await env.cycle(fill=fill, context=Context(), pf_clear=0)
        s1_rwx = 1 if (s1_r or s1_w or s1_x) else 0
        if mode == 2:
            transformed = _transformed_s2_ppn(s2_ppn, s2_tag, s2_level, s2_n)
            exp = _read_ppn(
                transformed,
                (transformed & 0x7,) * 8,
                s2_level,
                s2_n,
                vpn,
            )
        elif mode == 3:
            level, n = _mode3_level_n(
                s1_level,
                s2_level,
                s1_n,
                s2_n,
                s1_pf,
                s1_af,
                s2_gpf,
                s2_gaf,
                s1_v,
                s1_rwx,
            )
            transformed = _transformed_s2_ppn(s2_ppn, s2_tag, s2_level, s2_n)
            exp = _read_ppn(transformed, (transformed & 0x7,) * 8, level, n, vpn)
        else:
            exp = _read_ppn(
                (s1_ppn & PPN33_MASK) << 3, low, s1_level, s1_n, vpn
            )
        obs = await env.lookup(
            vpn,
            mode,
            context=_ctx_for(mode, asid=asid, vmid=vmid),
            units={
                "read": "M-PPN-ATTR",
                "payload": "M-PPN-ATTR",
                "ppn": "M-PPN-CONCAT",
            },
        )
        assert obs.hit == 1 and obs.multi_hit == 0
        assert obs.ppn == exp
        expected = {
            "pbmt": pbmt,
            "g_pbmt": g_pbmt,
            "perm_pf": s1_pf,
            "perm_af": s1_af,
            "perm_v": s1_v,
            "perm_d": s1_d,
            "perm_a": s1_a,
            "perm_u": s1_u,
            "perm_x": s1_x,
            "perm_w": s1_w,
            "perm_r": s1_r,
            "g_perm_pf": s2_gpf,
            "g_perm_af": s2_gaf,
            "g_perm_d": s2_d,
            "g_perm_a": s2_a,
            "g_perm_x": s2_x,
            "g_perm_w": s2_w,
            "g_perm_r": s2_r,
            "s2xlate": mode,
        }
        for field, value in expected.items():
            assert obs.actual[field] == value, field
    print(f"random ppn/attr seed={seed} iterations=8")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-TOUCH-RACE")
async def test_random_touch_race(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for i in range(4):
        w0 = 4 * i
        w1 = w0 + 1
        if i == 0:
            asid = rng.randrange(1 << 16)
            vpn_old = _fresh_vpn(rng, prefixes)
            old = _tracked_entry(
                rng,
                w0,
                0,
                vpn_old,
                asid=asid,
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            await env.cycle(fill=old["fill"], context=Context(), pf_clear=0)
            vpn_new = _fresh_vpn(rng, prefixes)
            new = _tracked_entry(
                rng,
                w0,
                0,
                vpn_new,
                asid=asid,
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            ctx = _ctx_for(0, asid=asid)
            edge = await env.cycle(
                fill=new["fill"],
                lookup=LookupRequest(valid=1, vpn=vpn_old, s2xlate=0),
                context=ctx,
                pf_clear=0,
                units={
                    "read": "M-TOUCH-SAMEWAY",
                    "touch": "M-TOUCH-SAMEWAY",
                },
            )
            assert edge.hit == 0 and edge.multi_hit == 0
            assert edge.touch_valid == 1 and edge.touch_bits == w0
            oldp = await env.lookup(
                vpn_old, 0, context=ctx, units={"read": "M-TOUCH-SAMEWAY"}
            )
            assert oldp.hit == 0
            newp = await env.lookup(
                vpn_new,
                0,
                context=ctx,
                units={
                    "read": "M-TOUCH-SAMEWAY",
                    "payload": "M-TOUCH-SAMEWAY",
                    "ppn": "M-TOUCH-SAMEWAY",
                    "touch": "M-TOUCH-READ",
                },
            )
            assert newp.hit == 1 and newp.ppn == new["ppn"]
            assert newp.touch_valid == 1 and newp.touch_bits == w0
        elif i == 1:
            asid_a = rng.randrange(1 << 16)
            asid_b = rng.randrange(1 << 16)
            vpn_a = _fresh_vpn(rng, prefixes)
            rec_a = _tracked_entry(
                rng,
                w0,
                0,
                vpn_a,
                asid=asid_a,
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            await env.cycle(fill=rec_a["fill"], context=Context(), pf_clear=0)
            vpn_b = _fresh_vpn(rng, prefixes)
            rec_b = _tracked_entry(
                rng,
                w1,
                0,
                vpn_b,
                asid=asid_b,
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            edge = await env.cycle(
                fill=rec_b["fill"],
                lookup=LookupRequest(valid=1, vpn=vpn_a, s2xlate=0),
                context=_ctx_for(0, asid=asid_a),
                pf_clear=0,
                units={
                    "read": "M-TOUCH-WRITE-PRIO",
                    "payload": "M-TOUCH-WRITE-PRIO",
                    "ppn": "M-TOUCH-WRITE-PRIO",
                    "touch": "M-TOUCH-WRITE-PRIO",
                },
            )
            assert edge.hit == 1 and edge.ppn == rec_a["ppn"]
            assert edge.touch_valid == 1 and edge.touch_bits == w1
            probe_b = await env.lookup(
                vpn_b,
                0,
                context=_ctx_for(0, asid=asid_b),
                units={
                    "read": "M-TOUCH-WRITE-PRIO",
                    "payload": "M-TOUCH-WRITE-PRIO",
                    "ppn": "M-TOUCH-WRITE-PRIO",
                    "touch": "M-TOUCH-WRITE-PRIO",
                },
            )
            assert probe_b.hit == 1 and probe_b.ppn == rec_b["ppn"]
            assert probe_b.touch_valid == 1 and probe_b.touch_bits == w1
        elif i == 2:
            asid = rng.randrange(1 << 16)
            vpn = _fresh_vpn(rng, prefixes)
            rec = _tracked_entry(
                rng,
                w0,
                0,
                vpn,
                asid=asid,
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            await env.cycle(fill=rec["fill"], context=Context(), pf_clear=0)
            ctx = _ctx_for(0, asid=asid)
            read_hit = await env.lookup(
                vpn,
                0,
                context=ctx,
                units={
                    "read": "M-TOUCH-READ",
                    "payload": "M-TOUCH-READ",
                    "ppn": "M-TOUCH-READ",
                    "touch": "M-TOUCH-READ",
                },
            )
            assert read_hit.hit == 1 and read_hit.ppn == rec["ppn"]
            assert read_hit.touch_valid == 1 and read_hit.touch_bits == w0
            inv_fill = FillRequest(
                valid=0,
                wayIdx=w0,
                s2xlate=0,
                s1_entry_tag=rng.randrange(1 << 35),
            )
            inv_edge = await env.cycle(
                fill=inv_fill,
                lookup=LookupRequest(valid=1, vpn=vpn, s2xlate=0),
                context=ctx,
                pf_clear=0,
                units={
                    "read": "M-TOUCH-WRITE-INVALID",
                    "payload": "M-TOUCH-WRITE-INVALID",
                    "ppn": "M-TOUCH-WRITE-INVALID",
                    "touch": "M-TOUCH-WRITE-INVALID",
                },
            )
            assert inv_edge.hit == 1 and inv_edge.ppn == rec["ppn"]
            assert inv_edge.touch_valid == 1 and inv_edge.touch_bits == w0
            silent = await env.cycle(
                fill=inv_fill,
                context=ctx,
                pf_clear=0,
                units={"touch": "M-TOUCH-WRITE-INVALID"},
            )
            assert silent.touch_valid == 0 and silent.multi_hit == 0
        else:
            asid = rng.randrange(1 << 16)
            vpn = _fresh_vpn(rng, prefixes)
            miss = await env.lookup(
                vpn,
                0,
                context=_ctx_for(0, asid=asid),
                units={"read": "M-TOUCH-READ", "touch": "M-TOUCH-READ"},
            )
            assert miss.hit == 0 and miss.multi_hit == 0
            assert miss.touch_valid == 0
    print(f"random touch race seed={seed} iterations=4")
    await env.finish(observe_cycles=1, timeout_cycles=4)

@pytest.mark.random
@pytest.mark.scenario("S-INPUT-SAMPLE")
async def test_random_input_sample(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    entries: dict[int, dict] = {}
    kinds = [
        "fill",
        "lookup_hit",
        "lookup_miss",
        "idle",
        "read_invalid",
        "sfence",
    ]
    for step in range(14):
        kind = "fill" if step == 0 else rng.choice(kinds)
        if kind == "lookup_hit" and not entries:
            kind = "fill"
        if kind == "fill":
            way = rng.randrange(48)
            vpn = _fresh_vpn(rng, prefixes)
            asid = rng.randrange(1 << 16)
            rec = _tracked_entry(
                rng,
                way,
                0,
                vpn,
                asid=asid,
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            obs = await env.cycle(
                fill=rec["fill"],
                context=_rand_ctx(rng),
                pf_clear=rng.randrange(2),
                units={
                    "read": "M-INPUT-SAMPLE-FILLSFENCE",
                    "payload": "M-INPUT-SAMPLE-FILLSFENCE",
                    "touch": "M-INPUT-SAMPLE-FILLSFENCE",
                },
            )
            assert obs.touch_valid == 1 and obs.touch_bits == way
            entries[way] = rec
        elif kind == "lookup_hit":
            rec = rng.choice(list(entries.values()))
            ctx = _ctx_for(
                0, asid=rec["asid"], vmid=rng.randrange(1 << 16)
            ).replace(
                vsatp_asid=rng.randrange(1 << 16),
                pfRefresh_enable=0,
            )
            unit = "M-INPUT-SAMPLE-CONTEXT"
            obs = await env.lookup(
                rec["vpn"],
                0,
                context=ctx,
                pf_clear=rng.randrange(2),
                units={
                    "read": unit,
                    "payload": unit,
                    "ppn": unit,
                    "touch": unit,
                },
            )
            assert obs.hit == 1 and obs.multi_hit == 0
            assert obs.ppn == rec["ppn"]
            assert obs.touch_valid == 1 and obs.touch_bits == rec["way"]
        elif kind == "lookup_miss":
            vpn = _fresh_vpn(rng, prefixes)
            unit = "M-INPUT-SAMPLE-IDLE"
            obs = await env.lookup(
                vpn,
                0,
                context=_rand_ctx(rng),
                pf_clear=rng.randrange(2),
                units={"read": unit, "payload": unit, "touch": unit},
            )
            assert obs.hit == 0 and obs.multi_hit == 0
            assert obs.touch_valid == 0
        elif kind == "idle":
            unit = "M-INPUT-SAMPLE-IDLE"
            obs = await env.cycle(
                context=_rand_ctx(rng),
                pf_clear=rng.randrange(2),
                units={"read": unit, "touch": unit},
            )
            assert obs.multi_hit == 0 and obs.touch_valid == 0
        elif kind == "read_invalid":
            unit = "M-INPUT-SAMPLE-IDLE"
            obs = await env.cycle(
                lookup=LookupRequest(
                    valid=0,
                    vpn=rng.randrange(1 << 38),
                    s2xlate=rng.randrange(4),
                ),
                context=_rand_ctx(rng),
                pf_clear=rng.randrange(2),
                units={"read": unit, "touch": unit},
            )
            assert obs.multi_hit == 0 and obs.touch_valid == 0
        else:
            unit = "M-INPUT-SAMPLE-FILLSFENCE"
            fence = SfenceRequest(
                valid=1,
                hg=1,
                hv=rng.randrange(2),
                rs1=rng.randrange(2),
                rs2=rng.randrange(2),
                addr=rng.randrange(1 << 50),
                id=rng.randrange(1 << 16),
            )
            obs = await env.cycle(
                sfence=fence,
                context=_rand_ctx(rng),
                pf_clear=rng.randrange(2),
                units={"read": unit, "touch": unit},
            )
            assert obs.multi_hit == 0 and obs.touch_valid == 0
    print(f"random input sample seed={seed} steps=14 entries={len(entries)}")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-FAULT-REJECT")
async def test_random_clear_fault_reject(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for i in range(8):
        way = (i * 3) % 48
        vpn = _fresh_vpn(rng, prefixes)
        mode = rng.randrange(4)
        asid = rng.randrange(1 << 16)
        vmid = rng.randrange(1 << 14)
        s1_pf = rng.randrange(2)
        s1_af = rng.randrange(2)
        s2_gpf = rng.randrange(2)
        s2_gaf = rng.randrange(2)
        from_hw = rng.randrange(2)
        refresh = rng.randrange(2)
        pf_clear = rng.randrange(2)
        rec = _tracked_entry(
            rng,
            way,
            mode,
            vpn,
            asid=asid,
            vmid=vmid,
            perm_g=0,
            s1_level=0,
            s1_n=0,
            s2_level=0,
            s2_n=0,
            s1_pf=s1_pf,
            s1_af=s1_af,
            s2_gpf=s2_gpf,
            s2_gaf=s2_gaf,
            from_hw=from_hw,
        )
        await env.cycle(fill=rec["fill"], context=Context(), pf_clear=0)
        d_flag = bool(
            (mode != 2 and s1_pf) or (mode in (2, 3) and s2_gpf)
        )
        f_flag = bool(d_flag and (from_hw or (refresh and pf_clear)))
        if d_flag and from_hw:
            unit = "M-CLEAR-F-PREFETCH"
        elif d_flag and not refresh and pf_clear:
            unit = "M-CLEAR-F-REFRESH-OFF"
        else:
            unit = "M-CLEAR-D-DEF"
        ctx = _ctx_for(mode, asid=asid, vmid=vmid).replace(
            pfRefresh_enable=refresh
        )
        obs = await env.lookup(
            vpn,
            mode,
            context=ctx,
            pf_clear=pf_clear,
            units={"read": unit, "payload": unit, "ppn": unit, "touch": unit},
        )
        if f_flag:
            assert obs.hit == 0 and obs.multi_hit == 0
        else:
            assert obs.hit == 1 and obs.multi_hit == 0
            assert obs.ppn == rec["ppn"]
    print(f"random clear fault reject seed={seed} iterations=8")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-FAULT-REFRESH")
async def test_random_clear_fault_refresh(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for i in range(4):
        base = 4 * i
        records = []
        for j in range(4):
            way = base + j
            vpn = _fresh_vpn(rng, prefixes)
            mode = rng.randrange(4)
            asid = rng.randrange(1 << 16)
            vmid = rng.randrange(1 << 14)
            kind = rng.randrange(4)
            s1_pf = 1 if kind == 2 else 0
            s2_gpf = 1 if kind == 3 else 0
            s1_af = 1 if kind == 1 else 0
            from_hw = rng.randrange(2)
            rec = _tracked_entry(
                rng,
                way,
                mode,
                vpn,
                asid=asid,
                vmid=vmid,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
                s1_pf=s1_pf,
                s1_af=s1_af,
                s2_gpf=s2_gpf,
                from_hw=from_hw,
            )
            await env.cycle(fill=rec["fill"], context=Context(), pf_clear=0)
            records.append(rec)
        do_write = rng.randrange(2)
        write_idx = rng.randrange(4)
        write_rec = None
        if do_write:
            write_vpn = _fresh_vpn(rng, prefixes)
            write_rec = _tracked_entry(
                rng,
                base + write_idx,
                0,
                write_vpn,
                asid=rng.randrange(1 << 16),
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
        await env.cycle(
            fill=write_rec["fill"] if write_rec else None,
            context=Context(pfRefresh_enable=1),
            pf_clear=1,
        )
        for j, rec in enumerate(records):
            d_flag = bool(
                (rec["mode"] != 2 and rec["fill"].s1_pf)
                or (rec["mode"] in (2, 3) and rec["fill"].s2_gpf)
            )
            if do_write and j == write_idx:
                oldp = await _probe(
                    env, rec, units={"read": "M-CLEAR-REFRESH-WRITE"}
                )
                assert oldp.hit == 0 and oldp.multi_hit == 0
            else:
                exp_hit = 0 if d_flag else 1
                unit = (
                    "M-CLEAR-REFRESH-CLEAR"
                    if d_flag
                    else "M-CLEAR-REFRESH-READ"
                )
                obs = await _probe(
                    env,
                    rec,
                    units={
                        "read": unit,
                        "payload": unit,
                        "ppn": unit,
                    },
                )
                assert obs.hit == exp_hit and obs.multi_hit == 0
                if exp_hit:
                    assert obs.ppn == rec["ppn"]
        if write_rec is not None:
            wp = await _probe(
                env,
                write_rec,
                units={
                    "read": "M-CLEAR-REFRESH-WRITE",
                    "payload": "M-CLEAR-REFRESH-WRITE",
                    "ppn": "M-CLEAR-REFRESH-WRITE",
                },
            )
            assert wp.hit == 1 and wp.multi_hit == 0
            assert wp.ppn == write_rec["ppn"]
    print(f"random clear fault refresh seed={seed} iterations=4")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-FENCE-HG")
async def test_random_clear_fence_hg(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for i in range(4):
        base = 4 * i
        records = []
        for j in range(4):
            way = base + j
            vpn = _fresh_vpn(rng, prefixes)
            mode = 0 if j == 0 else rng.randrange(4)
            asid = rng.randrange(1 << 16)
            vmid = rng.randrange(1 << 14)
            perm_g = rng.randrange(2)
            rec = _tracked_entry(
                rng, way, mode, vpn, asid=asid, vmid=vmid, perm_g=perm_g
            )
            await env.cycle(fill=rec["fill"], context=Context(), pf_clear=0)
            records.append(rec)
        rs2 = rng.randrange(2)
        hv = rng.randrange(2)
        rs1 = rng.randrange(2)
        if rs2 == 0 and rng.randrange(2):
            id_val = rng.choice(records)["vmid"]
        else:
            id_val = rng.randrange(1 << 16)
        fence = SfenceRequest(
            valid=1,
            hg=1,
            hv=hv,
            rs1=rs1,
            rs2=rs2,
            addr=rng.randrange(1 << 50),
            id=id_val,
        )
        fctx = Context(
            hgatp_vmid=rng.randrange(1 << 16),
            priv_fenceVirt=rng.randrange(2),
            mbmc_BME=rng.randrange(2),
            mbmc_CMODE=rng.randrange(2),
        )
        await env.cycle(sfence=fence, context=fctx, pf_clear=0)
        for rec in records:
            selected = rec["mode"] != 0 and (
                rs2 == 1 or rec["vmid"] == id_val
            )
            exp_hit = 0 if selected else 1
            unit = (
                "M-CLEAR-HG-PRIO" if (hv or rs1) else "M-CLEAR-HG-RANGE"
            )
            obs = await _probe(
                env,
                rec,
                units={"read": unit, "payload": unit, "ppn": unit},
            )
            assert obs.hit == exp_hit and obs.multi_hit == 0
            if exp_hit:
                assert obs.ppn == rec["ppn"]
    print(f"random clear fence HG seed={seed} iterations=4")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-FENCE-HV")
async def test_random_clear_fence_hv(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for i in range(4):
        base = 4 * i
        cur_vmid = rng.randrange(1 << 14)
        id_val = rng.randrange(1 << 16)
        records = []
        for j in range(4):
            way = base + j
            vpn = _fresh_vpn(rng, prefixes)
            mode = 0 if j == 0 else rng.randrange(4)
            vmid = (
                cur_vmid if rng.randrange(2) else rng.randrange(1 << 14)
            )
            asid = id_val if rng.randrange(2) else rng.randrange(1 << 16)
            perm_g = rng.randrange(2)
            rec = _tracked_entry(
                rng, way, mode, vpn, asid=asid, vmid=vmid, perm_g=perm_g
            )
            await env.cycle(fill=rec["fill"], context=Context(), pf_clear=0)
            records.append(rec)
        rs2 = rng.randrange(2)
        rs1 = rng.randrange(2)
        fence = SfenceRequest(
            valid=1,
            hg=0,
            hv=1,
            rs1=rs1,
            rs2=rs2,
            addr=rng.randrange(1 << 50),
            id=id_val,
        )
        fctx = Context(
            hgatp_vmid=cur_vmid,
            priv_fenceVirt=rng.randrange(2),
            mbmc_BME=rng.randrange(2),
            mbmc_CMODE=rng.randrange(2),
        )
        await env.cycle(sfence=fence, context=fctx, pf_clear=0)
        for rec in records:
            selected = (
                rec["mode"] != 0
                and rec["vmid"] == cur_vmid
                and (
                    rs2 == 1
                    or ((not rec["perm_g"]) and rec["asid"] == id_val)
                )
            )
            exp_hit = 0 if selected else 1
            unit = (
                "M-CLEAR-HV-RANGE"
                if selected
                else "M-CLEAR-HV-PRESERVE"
            )
            obs = await _probe(
                env,
                rec,
                units={"read": unit, "payload": unit, "ppn": unit},
            )
            assert obs.hit == exp_hit and obs.multi_hit == 0
            if exp_hit:
                assert obs.ppn == rec["ppn"]
    print(f"random clear fence HV seed={seed} iterations=4")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-FENCE-NORMAL")
async def test_random_clear_fence_normal(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for i in range(5):
        base = 3 * i
        records = []
        for j in range(3):
            way = base + j
            vpn = _fresh_vpn(rng, prefixes)
            mode = 0 if j == 0 else rng.randrange(4)
            perm_g = rng.randrange(2)
            rec = _tracked_entry(rng, way, mode, vpn, perm_g=perm_g)
            await env.cycle(fill=rec["fill"], context=Context(), pf_clear=0)
            records.append(rec)
        branch = rng.randrange(4)
        addr = rng.randrange(1 << 50)
        if branch == 0:
            rs1, fence_virt, bme, cmode = 1, 0, 0, 0
            ctx_vmid = rng.randrange(1 << 14)
        elif branch == 1:
            rs1, fence_virt, bme, cmode = 0, 1, 0, 0
            ctx_vmid = (
                rng.choice(records)["vmid"]
                if rng.randrange(2)
                else rng.randrange(1 << 14)
            )
        elif branch == 2:
            rs1, fence_virt, bme, cmode = 0, 0, 1, 0
            ctx_vmid = rng.randrange(1 << 14)
        else:
            rs1, fence_virt = 0, 0
            bme = rng.randrange(2)
            cmode = 1 if bme == 0 else rng.randrange(2)
            ctx_vmid = rng.randrange(1 << 14)
            target = (
                rng.choice(records)["vpn"]
                if rng.randrange(2)
                else _fresh_vpn(rng, prefixes)
            )
            addr = (target << 12) | rng.randrange(1 << 12)
        rs2 = rng.randrange(2)
        id_val = (
            rng.choice(records)["asid"]
            if rng.randrange(2)
            else rng.randrange(1 << 16)
        )
        fence = SfenceRequest(
            valid=1,
            hg=0,
            hv=0,
            rs1=rs1,
            rs2=rs2,
            addr=addr,
            id=id_val,
        )
        fctx = Context(
            hgatp_vmid=ctx_vmid,
            priv_fenceVirt=fence_virt,
            mbmc_BME=bme,
            mbmc_CMODE=cmode,
        )
        await env.cycle(sfence=fence, context=fctx, pf_clear=0)
        ignore = bool(rs1 or fence_virt or (bme and not cmode))
        addr_vpn = (addr >> 12) & ((1 << 38) - 1)
        for rec in records:
            if ignore:
                if fence_virt:
                    hit_base = (
                        rec["mode"] != 0 and rec["vmid"] == ctx_vmid
                    )
                else:
                    hit_base = rec["mode"] == 0
            else:
                psub = addr_vpn & 0x7
                hit_base = _tag_matches(
                    rec["tag"], rec["level"], rec["n"], addr_vpn
                ) and bool((rec["valididx"] >> psub) & 1)
            if rs2 == 0:
                selected = bool(
                    hit_base
                    and (not rec["perm_g"])
                    and rec["asid"] == id_val
                )
            else:
                selected = bool(hit_base)
            exp_hit = 0 if selected else 1
            if not ignore:
                unit = "M-CLEAR-NORMAL-ADDR"
            elif rs2 == 0:
                unit = "M-CLEAR-NORMAL-RS2"
            else:
                unit = "M-CLEAR-NORMAL-IGNORE"
            obs = await _probe(
                env,
                rec,
                units={"read": unit, "payload": unit, "ppn": unit},
            )
            assert obs.hit == exp_hit and obs.multi_hit == 0
            if exp_hit:
                assert obs.ppn == rec["ppn"]
    print(f"random clear fence normal seed={seed} iterations=5")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-FENCE-WRITE")
async def test_random_clear_fence_write(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for i in range(5):
        wa = 2 * i
        wb = wa + 1
        if i == 0:
            mode = rng.randrange(4)
            asid = rng.randrange(1 << 16)
            vmid = rng.randrange(1 << 14)
            vpn_old = _fresh_vpn(rng, prefixes)
            old = _tracked_entry(
                rng,
                wa,
                mode,
                vpn_old,
                asid=asid,
                vmid=vmid,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            await env.cycle(fill=old["fill"], context=Context(), pf_clear=0)
            vpn_new = _fresh_vpn(rng, prefixes)
            new = _tracked_entry(
                rng,
                wa,
                mode,
                vpn_new,
                asid=asid,
                vmid=vmid,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            fence = SfenceRequest(
                valid=0,
                hg=rng.randrange(2),
                hv=rng.randrange(2),
                rs1=rng.randrange(2),
                rs2=rng.randrange(2),
                addr=rng.randrange(1 << 50),
                id=rng.randrange(1 << 16),
            )
            ctx = _ctx_for(mode, asid=asid, vmid=vmid)
            unit = "M-CLEAR-FENCE-INVALID"
            edge = await env.cycle(
                fill=new["fill"],
                lookup=LookupRequest(valid=1, vpn=vpn_old, s2xlate=mode),
                sfence=fence,
                context=ctx,
                pf_clear=0,
                units={"read": unit, "touch": unit},
            )
            assert edge.hit == 0 and edge.multi_hit == 0
            assert edge.touch_valid == 1 and edge.touch_bits == wa
            newp = await env.lookup(
                vpn_new,
                mode,
                context=ctx,
                units={"read": unit, "payload": unit, "ppn": unit},
            )
            assert newp.hit == 1 and newp.ppn == new["ppn"]
            oldp = await env.lookup(
                vpn_old, mode, context=ctx, units={"read": unit}
            )
            assert oldp.hit == 0 and oldp.multi_hit == 0
        elif i == 1:
            vpn_new = _fresh_vpn(rng, prefixes)
            asid_new = rng.randrange(1 << 16)
            new = _tracked_entry(
                rng,
                wb,
                0,
                vpn_new,
                asid=asid_new,
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            fence = SfenceRequest(
                valid=1,
                hg=1,
                hv=0,
                rs1=0,
                rs2=1,
                addr=rng.randrange(1 << 50),
                id=rng.randrange(1 << 16),
            )
            unit = "M-CLEAR-FENCE-WRITE-VALID"
            edge = await env.cycle(
                fill=new["fill"],
                sfence=fence,
                context=Context(),
                pf_clear=0,
                units={"touch": unit},
            )
            assert edge.touch_valid == 1 and edge.touch_bits == wb
            newp = await env.lookup(
                vpn_new,
                0,
                context=_ctx_for(0, asid=asid_new),
                units={"read": unit},
            )
            assert newp.hit == 0 and newp.multi_hit == 0
        elif i == 2:
            asid_old = rng.randrange(1 << 16)
            vpn_old = _fresh_vpn(rng, prefixes)
            old = _tracked_entry(
                rng,
                wb,
                0,
                vpn_old,
                asid=asid_old,
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            await env.cycle(fill=old["fill"], context=Context(), pf_clear=0)
            vpn_new = _fresh_vpn(rng, prefixes)
            asid_new = rng.randrange(1 << 16)
            new = _tracked_entry(
                rng,
                wb,
                0,
                vpn_new,
                asid=asid_new,
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            fence = SfenceRequest(
                valid=1,
                hg=0,
                hv=0,
                rs1=1,
                rs2=0,
                addr=0,
                id=asid_old,
            )
            unit = "M-CLEAR-FENCE-WRITE-VALID"
            edge = await env.cycle(
                fill=new["fill"],
                sfence=fence,
                context=Context(),
                pf_clear=0,
                units={"touch": unit},
            )
            assert edge.touch_valid == 1 and edge.touch_bits == wb
            oldp = await env.lookup(
                vpn_old,
                0,
                context=_ctx_for(0, asid=asid_old),
                units={"read": unit},
            )
            assert oldp.hit == 0
            newp = await env.lookup(
                vpn_new,
                0,
                context=_ctx_for(0, asid=asid_new),
                units={"read": unit},
            )
            assert newp.hit == 0 and newp.multi_hit == 0
        elif i == 3:
            asid_old = rng.randrange(1 << 16)
            vpn_old = _fresh_vpn(rng, prefixes)
            old = _tracked_entry(
                rng,
                wb,
                0,
                vpn_old,
                asid=asid_old,
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            await env.cycle(fill=old["fill"], context=Context(), pf_clear=0)
            vpn_new = _fresh_vpn(rng, prefixes)
            asid_new = rng.randrange(1 << 16)
            new = _tracked_entry(
                rng,
                wb,
                0,
                vpn_new,
                asid=asid_new,
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            fence = SfenceRequest(
                valid=1,
                hg=1,
                hv=0,
                rs1=0,
                rs2=1,
                addr=rng.randrange(1 << 50),
                id=rng.randrange(1 << 16),
            )
            unit = "M-CLEAR-FENCE-WRITE-VALID"
            edge = await env.cycle(
                fill=new["fill"],
                sfence=fence,
                context=Context(),
                pf_clear=0,
                units={"touch": unit},
            )
            assert edge.touch_valid == 1 and edge.touch_bits == wb
            oldp = await env.lookup(
                vpn_old,
                0,
                context=_ctx_for(0, asid=asid_old),
                units={"read": unit},
            )
            assert oldp.hit == 0
            newp = await env.lookup(
                vpn_new,
                0,
                context=_ctx_for(0, asid=asid_new),
                units={"read": unit, "payload": unit, "ppn": unit},
            )
            assert newp.hit == 1 and newp.ppn == new["ppn"]
        else:
            asid_d = rng.randrange(1 << 16)
            vpn_d = _fresh_vpn(rng, prefixes)
            rec_d = _tracked_entry(
                rng,
                wa,
                0,
                vpn_d,
                asid=asid_d,
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
                s1_pf=1,
                from_hw=0,
            )
            await env.cycle(fill=rec_d["fill"], context=Context(), pf_clear=0)
            asid_c = rng.randrange(1 << 16)
            vpn_c = _fresh_vpn(rng, prefixes)
            rec_c = _tracked_entry(
                rng,
                wb,
                0,
                vpn_c,
                asid=asid_c,
                vmid=0,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            await env.cycle(fill=rec_c["fill"], context=Context(), pf_clear=0)
            unit = "M-CLEAR-REFRESH-READ-REJECT"
            edge_d = await env.lookup(
                vpn_d,
                0,
                context=_ctx_for(0, asid=asid_d, pfRefresh_enable=1),
                pf_clear=1,
                units={"read": unit},
            )
            assert edge_d.hit == 0 and edge_d.multi_hit == 0
            edge_c = await env.lookup(
                vpn_c,
                0,
                context=_ctx_for(0, asid=asid_c, pfRefresh_enable=1),
                pf_clear=1,
                units={"read": unit, "payload": unit, "ppn": unit},
            )
            assert edge_c.hit == 1 and edge_c.ppn == rec_c["ppn"]
    print(f"random clear fence/write seed={seed} iterations=5")
    await env.finish(observe_cycles=1, timeout_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-MULTIHIT")
async def test_random_clear_multihit(uca_tlbfa_env, request):
    env = uca_tlbfa_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prefixes: set[int] = set()
    for i in range(4):
        base = 6 * i
        w0, w1, w2, w3 = base, base + 1, base + 2, base + 3
        mode = rng.randrange(4)
        asid = rng.randrange(1 << 16)
        vmid = rng.randrange(1 << 14)
        vpn_conf = _fresh_vpn(rng, prefixes)
        for way in (w0, w1):
            rec = _tracked_entry(
                rng,
                way,
                mode,
                vpn_conf,
                asid=asid,
                vmid=vmid,
                perm_g=0,
                s1_level=0,
                s1_n=0,
                s2_level=0,
                s2_n=0,
            )
            await env.cycle(fill=rec["fill"], context=Context(), pf_clear=0)
        vpn_ctl = _fresh_vpn(rng, prefixes)
        ctl = _tracked_entry(
            rng,
            w2,
            rng.randrange(4),
            vpn_ctl,
            s1_level=0,
            s1_n=0,
            s2_level=0,
            s2_n=0,
        )
        await env.cycle(fill=ctl["fill"], context=Context(), pf_clear=0)
        ctx = _ctx_for(mode, asid=asid, vmid=vmid)
        conflict = await env.lookup(
            vpn_conf,
            mode,
            context=ctx,
            units={"read": "M-CLEAR-MULTIHIT-CLEAR"},
        )
        assert conflict.multi_hit == 1 and conflict.hit == 0
        action = rng.randrange(2)
        new_way = w3 if action == 1 else rng.choice([w0, w1])
        vpn_new = _fresh_vpn(rng, prefixes)
        asid_new = rng.randrange(1 << 16)
        new_rec = _tracked_entry(
            rng,
            new_way,
            0,
            vpn_new,
            asid=asid_new,
            vmid=0,
            perm_g=0,
            s1_level=0,
            s1_n=0,
            s2_level=0,
            s2_n=0,
        )
        await env.cycle(fill=new_rec["fill"], context=Context(), pf_clear=0)
        after = await env.lookup(
            vpn_conf,
            mode,
            context=ctx,
            units={
                "read": (
                    "M-CLEAR-MULTIHIT-WRITE"
                    if action == 1
                    else "M-CLEAR-MULTIHIT-CLEAR"
                )
            },
        )
        assert after.hit == 0 and after.multi_hit == 0
        newp = await env.lookup(
            vpn_new,
            0,
            context=_ctx_for(0, asid=asid_new),
            units={
                "read": "M-CLEAR-MULTIHIT-WRITE",
                "payload": "M-CLEAR-MULTIHIT-WRITE",
                "ppn": "M-CLEAR-MULTIHIT-WRITE",
            },
        )
        if action == 0:
            assert newp.hit == 0 and newp.multi_hit == 0
        else:
            assert newp.hit == 1 and newp.ppn == new_rec["ppn"]
        ctl_obs = await env.lookup(
            ctl["vpn"],
            ctl["mode"],
            context=_ctx_for(
                ctl["mode"], asid=ctl["asid"], vmid=ctl["vmid"]
            ),
            units={
                "read": "M-CLEAR-MULTIHIT-PRESERVE",
                "payload": "M-CLEAR-MULTIHIT-PRESERVE",
                "ppn": "M-CLEAR-MULTIHIT-PRESERVE",
            },
        )
        assert ctl_obs.hit == 1 and ctl_obs.multi_hit == 0
        assert ctl_obs.ppn == ctl["ppn"]
    print(f"random clear multihit seed={seed} iterations=4")
    await env.finish(observe_cycles=1, timeout_cycles=4)
