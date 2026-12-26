"""Replayable constrained-random scenario tests for PTWFilter.

Each test derives its legal inputs from the task seed (``toffee_ut_seed``) and
compares every cycle against the independent reference model through
``PTWFilterEnv``.  The ``@pytest.mark.random`` nodes add combination and history
coverage on top of the directed scenario tests.
"""

from __future__ import annotations

from random import Random

import pytest

from suites.memblock.mmu.testbenches.ptwfilter.env.ucagent.transactions import PAYLOAD_WIDTHS, Ask, Ctx, CycleInput, Payload

TAG35_MASK = (1 << 35) - 1


def _shift(mode: int, level: int, n: int) -> int:
    if level == 3:
        return 27
    if level == 2:
        return 18
    if level == 1:
        return 9
    if n:
        return 4
    return 3 if mode == 0 else 0


def _s1_fields(vpn, *, asid=0, vmid=0, level=3, n=0, g=0, bit=None, idx_true=True):
    tag = (vpn >> 3) & TAG35_MASK
    low = vpn & 7
    if bit is not None:
        if bit < 3:
            low ^= 1 << bit
        else:
            tag ^= 1 << (bit - 3)
    valididx = {f"s1_valididx_{i}": 1 for i in range(8)}
    if not idx_true:
        valididx[f"s1_valididx_{vpn & 7}"] = 0
    return {
        "s1_entry_tag": tag,
        "s1_entry_asid": asid,
        "s1_entry_vmid": vmid,
        "s1_entry_level": level,
        "s1_entry_n": n,
        "s1_entry_perm_g": g,
        "s1_entry_v": 1,
        "s1_addr_low": low,
        **valididx,
    }


def _mode0_payload(vpn, *, asid, level, n, g, bit=None, idx_true=True):
    data = _s1_fields(
        vpn, asid=asid, level=level, n=n, g=g, bit=bit, idx_true=idx_true
    )
    data["s2xlate"] = 0
    return Payload(**data)


def _mode1_payload(vpn, *, vmid, asid, level, n, g, bit=None):
    data = _s1_fields(
        vpn, asid=asid, vmid=vmid, level=level, n=n, g=g, bit=bit
    )
    data["s2xlate"] = 1
    return Payload(**data)


def _mode2_payload(vpn, *, vmid, level, n, bit=None):
    tag = vpn if bit is None else (vpn ^ (1 << bit))
    return Payload(
        s2xlate=2,
        s2_entry_tag=tag,
        s2_entry_vmid=vmid,
        s2_entry_level=level,
        s2_entry_n=n,
        s1_entry_v=1,
    )


def _mode3_payload(
    vpn, *, vmid, asid, s1_level, s2_level, s1_n, s2_n, g, bit=None
):
    data = _s1_fields(
        vpn, asid=asid, vmid=vmid, level=s1_level, n=s1_n, g=g, bit=bit
    )
    data["s2xlate"] = 3
    data["s2_entry_level"] = s2_level
    data["s2_entry_n"] = s2_n
    return Payload(**data)


def _nonzero16(rng):
    return rng.randrange(1, 1 << 16)


async def _single_reply(env, ctx, ask, reply):
    await env.reset()
    await env.step(CycleInput(ctx=ctx, ask=ask))
    await env.step(CycleInput(ctx=ctx, reply_valid=1, reply=reply))
    r_cmp = await env.step(CycleInput(ctx=ctx))
    r_after = await env.step(CycleInput(ctx=ctx))
    return r_cmp, r_after


def _record(r_cmp, r_after):
    expected = {
        "fill_valid": r_cmp.expectation.fill.valid,
        "fill_get_gpa": r_cmp.expectation.fill.get_gpa
        if r_cmp.expectation.fill.valid
        else None,
        "post_walk_valid": r_after.expectation.walk.valid,
        "post_walk_vpn": r_after.expectation.walk.vpn
        if r_after.expectation.walk.valid
        else None,
    }
    actual = {
        "fill_valid": r_cmp.snapshot.fill_valid,
        "fill_get_gpa": r_cmp.snapshot.fill_get_gpa
        if r_cmp.snapshot.fill_valid
        else None,
        "post_walk_valid": r_after.snapshot.walk_valid,
        "post_walk_vpn": r_after.snapshot.walk_vpn
        if r_after.snapshot.walk_valid
        else None,
    }
    return expected, actual


async def _finish(env):
    await env.reset()
    env.check_widths()
    assert env.width_issues() == {}
    summary = await env.finish()
    assert summary["outstanding_slots"] == 0
    assert summary["resp_valid"] == 0
    assert summary["width_issues"] == 0


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-MODE0")
async def test_random_hit_mode0(uca_ptwfilter_env, request, ut_check):
    env = uca_ptwfilter_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    ident_expected, ident_actual = [], []
    range_expected, range_actual = [], []
    hits = misses = 0
    for i in range(18):
        ctx = Ctx(
            satp_asid=rng.getrandbits(16),
            vsatp_asid=rng.getrandbits(16),
            hgatp_vmid=rng.getrandbits(16),
        )
        vpn = rng.getrandbits(38)
        level = rng.randrange(4)
        n = rng.randrange(2)
        intent = ("hit", "miss_ident", "miss_addr")[i % 3]
        g = rng.randrange(2)
        if intent == "miss_ident":
            g = 0
            asid = (ctx.satp_asid ^ _nonzero16(rng)) & 0xFFFF
        elif g:
            asid = rng.choice(
                [ctx.satp_asid, (ctx.satp_asid ^ _nonzero16(rng)) & 0xFFFF]
            )
        else:
            asid = ctx.satp_asid
        bit = None
        if intent == "miss_addr":
            bit = rng.randrange(_shift(0, level, n), 38)
        get_gpa = rng.randrange(2)
        payload = _mode0_payload(
            vpn, asid=asid, level=level, n=n, g=g, bit=bit
        )
        r_cmp, r_after = await _single_reply(
            env, ctx, Ask(vpn=vpn, s2xlate=0, get_gpa=get_gpa), payload
        )
        expect_hit = int(intent == "hit")
        assert r_cmp.expectation.fill.valid == expect_hit
        expected, actual = _record(r_cmp, r_after)
        case = (i, intent, level, n, g)
        expected = {"case": case, **expected}
        actual = {"case": case, **actual}
        if intent in ("hit", "miss_ident"):
            ident_expected.append(expected)
            ident_actual.append(actual)
        if intent in ("hit", "miss_addr"):
            range_expected.append(expected)
            range_actual.append(actual)
        hits += expect_hit
        misses += 1 - expect_hit
    assert hits > 0 and misses > 0
    ut_check("M-HIT-MODE0-IDENT", expected=ident_expected, actual=ident_actual)
    ut_check("M-HIT-MODE0-RANGE", expected=range_expected, actual=range_actual)
    await _finish(env)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-MODE1")
async def test_random_hit_mode1(uca_ptwfilter_env, request, ut_check):
    env = uca_ptwfilter_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    ident_expected, ident_actual = [], []
    range_expected, range_actual = [], []
    hits = misses = 0
    for i in range(18):
        satp = rng.getrandbits(16)
        vsatp = rng.getrandbits(16)
        level = rng.randrange(4)
        n = rng.randrange(2)
        intent = ("hit", "miss_ident", "miss_addr")[i % 3]
        if intent == "miss_ident":
            g = 1
            if i % 2 == 0:
                hgatp = rng.getrandbits(14)
                vmid = (hgatp ^ rng.randrange(1, 1 << 14)) & 0x3FFF
            else:
                hgatp = (1 << 14) | rng.getrandbits(14)
                vmid = hgatp & 0x3FFF
            asid = vsatp
        else:
            hgatp = rng.getrandbits(14)
            vmid = hgatp
            g = rng.randrange(2)
            if g:
                asid = rng.choice([vsatp, (vsatp ^ _nonzero16(rng)) & 0xFFFF])
            else:
                asid = vsatp
        ctx = Ctx(satp_asid=satp, vsatp_asid=vsatp, hgatp_vmid=hgatp)
        vpn = rng.getrandbits(38)
        bit = None
        if intent == "miss_addr":
            bit = rng.randrange(_shift(1, level, n), 38)
        get_gpa = rng.randrange(2)
        payload = _mode1_payload(
            vpn, vmid=vmid, asid=asid, level=level, n=n, g=g, bit=bit
        )
        r_cmp, r_after = await _single_reply(
            env, ctx, Ask(vpn=vpn, s2xlate=1, get_gpa=get_gpa), payload
        )
        expect_hit = int(intent == "hit")
        assert r_cmp.expectation.fill.valid == expect_hit
        expected, actual = _record(r_cmp, r_after)
        case = (i, intent, level, n, g)
        expected = {"case": case, **expected}
        actual = {"case": case, **actual}
        if intent in ("hit", "miss_ident"):
            ident_expected.append(expected)
            ident_actual.append(actual)
        if intent in ("hit", "miss_addr"):
            range_expected.append(expected)
            range_actual.append(actual)
        hits += expect_hit
        misses += 1 - expect_hit
    assert hits > 0 and misses > 0
    ut_check("M-HIT-MODE1-IDENT", expected=ident_expected, actual=ident_actual)
    ut_check("M-HIT-MODE1-RANGE", expected=range_expected, actual=range_actual)
    await _finish(env)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-MODE2")
async def test_random_hit_mode2(uca_ptwfilter_env, request, ut_check):
    env = uca_ptwfilter_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    ident_expected, ident_actual = [], []
    range_expected, range_actual = [], []
    hits = misses = 0
    for i in range(18):
        satp = rng.getrandbits(16)
        vsatp = rng.getrandbits(16)
        level = rng.randrange(4)
        n = rng.randrange(2)
        intent = ("hit", "miss_ident", "miss_addr")[i % 3]
        if intent == "miss_ident":
            if i % 2 == 0:
                hgatp = rng.getrandbits(14)
                vmid = (hgatp ^ rng.randrange(1, 1 << 14)) & 0x3FFF
            else:
                hgatp = (1 << 14) | rng.getrandbits(14)
                vmid = hgatp & 0x3FFF
        else:
            hgatp = rng.getrandbits(14)
            vmid = hgatp
        ctx = Ctx(satp_asid=satp, vsatp_asid=vsatp, hgatp_vmid=hgatp)
        vpn = rng.getrandbits(38)
        bit = None
        if intent == "miss_addr":
            bit = rng.randrange(_shift(2, level, n), 38)
        get_gpa = rng.randrange(2)
        payload = _mode2_payload(vpn, vmid=vmid, level=level, n=n, bit=bit)
        r_cmp, r_after = await _single_reply(
            env, ctx, Ask(vpn=vpn, s2xlate=2, get_gpa=get_gpa), payload
        )
        expect_hit = int(intent == "hit")
        assert r_cmp.expectation.fill.valid == expect_hit
        expected, actual = _record(r_cmp, r_after)
        case = (i, intent, level, n)
        expected = {"case": case, **expected}
        actual = {"case": case, **actual}
        if intent in ("hit", "miss_ident"):
            ident_expected.append(expected)
            ident_actual.append(actual)
        if intent in ("hit", "miss_addr"):
            range_expected.append(expected)
            range_actual.append(actual)
        hits += expect_hit
        misses += 1 - expect_hit
    assert hits > 0 and misses > 0
    ut_check("M-HIT-MODE2-IDENT", expected=ident_expected, actual=ident_actual)
    ut_check("M-HIT-MODE2-RANGE", expected=range_expected, actual=range_actual)
    await _finish(env)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-MODE3")
async def test_random_hit_mode3(uca_ptwfilter_env, request, ut_check):
    env = uca_ptwfilter_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    ident_expected, ident_actual = [], []
    level_expected, level_actual = [], []
    n_expected, n_actual = [], []
    hits = misses = 0
    for i in range(18):
        group = i % 3
        satp = rng.getrandbits(16)
        vsatp = rng.getrandbits(16)
        vpn = rng.getrandbits(38)
        if group == 0:
            intent = ("hit", "miss_ident")[(i // 3) % 2]
            s1_level = rng.randrange(4)
            s2_level = rng.randrange(4)
            s1_n = rng.randrange(2)
            s2_n = rng.randrange(2)
        elif group == 1:
            intent = ("hit", "miss_addr")[(i // 3) % 2]
            s1_level = rng.randrange(1, 4)
            s2_level = rng.randrange(1, 4)
            s1_n = 0
            s2_n = 0
        else:
            intent = ("hit", "miss_addr")[(i // 3) % 2]
            s1_level = rng.randrange(4)
            s2_level = rng.randrange(4)
            s1_n = rng.randrange(2)
            s2_n = rng.randrange(2)
        if intent == "miss_ident":
            g = 1
            if i % 2 == 0:
                hgatp = rng.getrandbits(14)
                vmid = (hgatp ^ rng.randrange(1, 1 << 14)) & 0x3FFF
            else:
                hgatp = (1 << 14) | rng.getrandbits(14)
                vmid = hgatp & 0x3FFF
            asid = vsatp
        else:
            hgatp = rng.getrandbits(14)
            vmid = hgatp
            g = rng.randrange(2)
            if g:
                asid = rng.choice([vsatp, (vsatp ^ _nonzero16(rng)) & 0xFFFF])
            else:
                asid = vsatp
        ctx = Ctx(satp_asid=satp, vsatp_asid=vsatp, hgatp_vmid=hgatp)
        eff_level = min(s1_level, s2_level)
        eff_n = int(
            (s1_n and s2_level != 0)
            or (s2_n and s1_level != 0)
            or (s1_n and s2_n)
        )
        bit = None
        if intent == "miss_addr":
            bit = rng.randrange(_shift(3, eff_level, eff_n), 38)
        get_gpa = rng.randrange(2)
        payload = _mode3_payload(
            vpn,
            vmid=vmid,
            asid=asid,
            s1_level=s1_level,
            s2_level=s2_level,
            s1_n=s1_n,
            s2_n=s2_n,
            g=g,
            bit=bit,
        )
        r_cmp, r_after = await _single_reply(
            env, ctx, Ask(vpn=vpn, s2xlate=3, get_gpa=get_gpa), payload
        )
        expect_hit = int(intent == "hit")
        assert r_cmp.expectation.fill.valid == expect_hit
        expected, actual = _record(r_cmp, r_after)
        case = (i, intent, s1_level, s2_level, s1_n, s2_n, g)
        expected = {"case": case, **expected}
        actual = {"case": case, **actual}
        if group == 0:
            ident_expected.append(expected)
            ident_actual.append(actual)
        elif group == 1:
            level_expected.append(expected)
            level_actual.append(actual)
        else:
            n_expected.append(expected)
            n_actual.append(actual)
        hits += expect_hit
        misses += 1 - expect_hit
    assert hits > 0 and misses > 0
    ut_check("M-HIT-MODE3-IDENT", expected=ident_expected, actual=ident_actual)
    ut_check("M-HIT-MODE3-EFFLEVEL", expected=level_expected, actual=level_actual)
    ut_check("M-HIT-MODE3-EFFN", expected=n_expected, actual=n_actual)
    await _finish(env)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-LEVEL0-N0")
async def test_random_hit_level0_n0(uca_ptwfilter_env, request, ut_check):
    env = uca_ptwfilter_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    m0_expected, m0_actual = [], []
    non0_expected, non0_actual = [], []
    for i in range(16):
        mode = i % 4
        ctx = Ctx(
            satp_asid=rng.getrandbits(16),
            vsatp_asid=rng.getrandbits(16),
            hgatp_vmid=rng.getrandbits(14),
        )
        vpn = rng.getrandbits(38)
        if mode == 0:
            idx_true = rng.randrange(2)
            low_bit = rng.randrange(3)
            payload = _mode0_payload(
                vpn,
                asid=ctx.satp_asid,
                level=0,
                n=0,
                g=0,
                bit=low_bit,
                idx_true=bool(idx_true),
            )
            expect_hit = int(bool(idx_true))
            r_cmp, r_after = await _single_reply(
                env, ctx, Ask(vpn=vpn, s2xlate=0, get_gpa=1), payload
            )
            assert r_cmp.expectation.fill.valid == expect_hit
            expected, actual = _record(r_cmp, r_after)
            case = (i, idx_true, low_bit)
            m0_expected.append({"case": case, **expected})
            m0_actual.append({"case": case, **actual})
        else:
            bit = None if rng.randrange(2) else rng.randrange(0, 38)
            if mode == 1:
                payload = _mode1_payload(
                    vpn,
                    vmid=ctx.hgatp_vmid,
                    asid=ctx.vsatp_asid,
                    level=0,
                    n=0,
                    g=0,
                    bit=bit,
                )
            elif mode == 2:
                payload = _mode2_payload(
                    vpn, vmid=ctx.hgatp_vmid, level=0, n=0, bit=bit
                )
            else:
                payload = _mode3_payload(
                    vpn,
                    vmid=ctx.hgatp_vmid,
                    asid=ctx.vsatp_asid,
                    s1_level=0,
                    s2_level=0,
                    s1_n=0,
                    s2_n=0,
                    g=0,
                    bit=bit,
                )
            expect_hit = int(bit is None)
            r_cmp, r_after = await _single_reply(
                env, ctx, Ask(vpn=vpn, s2xlate=mode, get_gpa=1), payload
            )
            assert r_cmp.expectation.fill.valid == expect_hit
            expected, actual = _record(r_cmp, r_after)
            case = (i, mode, bit)
            non0_expected.append({"case": case, **expected})
            non0_actual.append({"case": case, **actual})
    ut_check("M-HIT-M0-IDX", expected=m0_expected, actual=m0_actual)
    ut_check("M-HIT-NON0-FULL", expected=non0_expected, actual=non0_actual)
    await _finish(env)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-MULTI")
async def test_random_hit_multi(uca_ptwfilter_env, request, ut_check):
    env = uca_ptwfilter_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    release_expected, release_actual = [], []
    gpa_expected, gpa_actual = [], []
    unsent_expected, unsent_actual = [], []
    for i in range(4):
        mode = i % 4
        ctx = Ctx(
            satp_asid=rng.getrandbits(16),
            vsatp_asid=rng.getrandbits(16),
            hgatp_vmid=rng.getrandbits(14),
        )
        base_vpn = rng.getrandbits(38)
        if mode == 0:
            level = rng.randrange(1, 4)
            n = rng.randrange(2)
            eff_level, eff_n = level, n
            g = rng.randrange(2)
            asid = ctx.satp_asid
        elif mode == 1:
            level = rng.randrange(1, 4)
            n = rng.randrange(2)
            eff_level, eff_n = level, n
            g = rng.randrange(2)
            asid = ctx.vsatp_asid
        elif mode == 2:
            level = rng.randrange(1, 4)
            n = rng.randrange(2)
            eff_level, eff_n = level, n
            g = 0
            asid = 0
        else:
            s1_level = rng.randrange(1, 4)
            s2_level = rng.randrange(1, 4)
            s1_n = rng.randrange(2)
            s2_n = rng.randrange(2)
            eff_level = min(s1_level, s2_level)
            eff_n = int(
                (s1_n and s2_level != 0)
                or (s2_n and s1_level != 0)
                or (s1_n and s2_n)
            )
            level, n = s1_level, s1_n
            g = rng.randrange(2)
            asid = ctx.vsatp_asid
        shift = _shift(mode, eff_level, eff_n)
        assert shift >= 9
        high = base_vpn & ~((1 << shift) - 1)
        k = rng.randrange(2, 5)
        keys = []
        while len(keys) < k:
            candidate = high | rng.randrange(1 << shift)
            if candidate not in keys:
                keys.append(candidate)
        nonmatch = base_vpn ^ (1 << shift)
        assert nonmatch not in keys
        gpas = [1, 0] + [rng.randrange(2) for _ in range(k - 2)]
        sent_count = rng.randrange(0, k)
        if mode == 0:
            reply = _mode0_payload(
                base_vpn, asid=asid, level=level, n=n, g=g
            )
        elif mode == 1:
            reply = _mode1_payload(
                base_vpn,
                vmid=ctx.hgatp_vmid,
                asid=asid,
                level=level,
                n=n,
                g=g,
            )
        elif mode == 2:
            reply = _mode2_payload(
                base_vpn, vmid=ctx.hgatp_vmid, level=level, n=n
            )
        else:
            reply = _mode3_payload(
                base_vpn,
                vmid=ctx.hgatp_vmid,
                asid=asid,
                s1_level=s1_level,
                s2_level=s2_level,
                s1_n=s1_n,
                s2_n=s2_n,
                g=g,
            )
        await env.reset()
        for key, gpa in zip(keys, gpas):
            await env.step(
                CycleInput(
                    ctx=ctx, ask=Ask(vpn=key, s2xlate=mode, get_gpa=gpa)
                )
            )
        await env.step(
            CycleInput(ctx=ctx, ask=Ask(vpn=nonmatch, s2xlate=mode, get_gpa=0))
        )
        for _ in range(sent_count):
            await env.step(CycleInput(ctx=ctx, walk_ready=1))
        await env.step(CycleInput(ctx=ctx, reply_valid=1, reply=reply))
        r_cmp = await env.step(CycleInput(ctx=ctx))
        r_after = await env.step(CycleInput(ctx=ctx))
        assert r_cmp.expectation.fill.valid == 1
        assert r_cmp.expectation.fill.get_gpa == 1
        assert r_after.expectation.walk.valid == 1
        assert r_after.expectation.walk.vpn == nonmatch
        assert r_cmp.snapshot.fill_valid == 1
        assert r_cmp.snapshot.fill_get_gpa == 1
        assert r_after.snapshot.walk_valid == 1
        assert r_after.snapshot.walk_vpn == nonmatch
        await env.step(CycleInput(ctx=ctx, walk_ready=1))
        r_idle = await env.step(CycleInput(ctx=ctx))
        case = (i, mode, k, sent_count)
        release_expected.append(
            {
                "case": case,
                "fill_valid": r_cmp.expectation.fill.valid,
                "post_walk_valid": r_after.expectation.walk.valid,
                "post_walk_vpn": r_after.expectation.walk.vpn,
                "all_sent_walk_valid": r_idle.expectation.walk.valid,
            }
        )
        release_actual.append(
            {
                "case": case,
                "fill_valid": r_cmp.snapshot.fill_valid,
                "post_walk_valid": r_after.snapshot.walk_valid,
                "post_walk_vpn": r_after.snapshot.walk_vpn,
                "all_sent_walk_valid": r_idle.snapshot.walk_valid,
            }
        )
        gpa_expected.append(
            {
                "case": case,
                "fill_valid": r_cmp.expectation.fill.valid,
                "fill_get_gpa": r_cmp.expectation.fill.get_gpa,
            }
        )
        gpa_actual.append(
            {
                "case": case,
                "fill_valid": r_cmp.snapshot.fill_valid,
                "fill_get_gpa": r_cmp.snapshot.fill_get_gpa,
            }
        )
        unsent_expected.append(
            {
                "case": case,
                "pre_walk_valid": r_cmp.expectation.walk.valid,
                "pre_walk_vpn": r_cmp.expectation.walk.vpn,
                "post_walk_valid": r_after.expectation.walk.valid,
                "post_walk_vpn": r_after.expectation.walk.vpn,
            }
        )
        unsent_actual.append(
            {
                "case": case,
                "pre_walk_valid": r_cmp.snapshot.walk_valid,
                "pre_walk_vpn": r_cmp.snapshot.walk_vpn,
                "post_walk_valid": r_after.snapshot.walk_valid,
                "post_walk_vpn": r_after.snapshot.walk_vpn,
            }
        )
    ut_check("M-HIT-MULTI-RELEASE", expected=release_expected, actual=release_actual)
    ut_check("M-HIT-GETGPA", expected=gpa_expected, actual=gpa_actual)
    ut_check("M-HIT-UNSENT", expected=unsent_expected, actual=unsent_actual)
    await _finish(env)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-XLATE-DATA")
async def test_random_hit_xlate_data(uca_ptwfilter_env, request, ut_check):
    env = uca_ptwfilter_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    payload_expected, payload_actual = [], []
    nogate_expected, nogate_actual = [], []
    fromhw_expected, fromhw_actual = [], []
    for i in range(8):
        mode = i % 4
        ctx = Ctx(
            satp_asid=rng.getrandbits(16),
            vsatp_asid=rng.getrandbits(16),
            hgatp_vmid=rng.getrandbits(14),
        )
        vpn = rng.getrandbits(38)
        vals = {
            name: rng.getrandbits(width)
            for name, width in PAYLOAD_WIDTHS.items()
        }
        vals["s2xlate"] = mode
        if mode == 0:
            level = rng.randrange(4)
            n = rng.randrange(2)
            g = rng.randrange(2)
            vals.update(
                _s1_fields(
                    vpn, asid=ctx.satp_asid, level=level, n=n, g=g
                )
            )
        elif mode == 1:
            level = rng.randrange(4)
            n = rng.randrange(2)
            g = rng.randrange(2)
            vals.update(
                _s1_fields(
                    vpn,
                    asid=ctx.vsatp_asid,
                    vmid=ctx.hgatp_vmid,
                    level=level,
                    n=n,
                    g=g,
                )
            )
        elif mode == 2:
            level = rng.randrange(4)
            n = rng.randrange(2)
            vals["s2_entry_tag"] = vpn
            vals["s2_entry_vmid"] = ctx.hgatp_vmid
            vals["s2_entry_level"] = level
            vals["s2_entry_n"] = n
        else:
            s1_level = rng.randrange(4)
            s2_level = rng.randrange(4)
            s1_n = rng.randrange(2)
            s2_n = rng.randrange(2)
            g = rng.randrange(2)
            vals.update(
                _s1_fields(
                    vpn,
                    asid=ctx.vsatp_asid,
                    vmid=ctx.hgatp_vmid,
                    level=s1_level,
                    n=s1_n,
                    g=g,
                )
            )
            vals["s2_entry_level"] = s2_level
            vals["s2_entry_n"] = s2_n
        if i % 2 == 0:
            vals["s1_pf"] = 1
            vals["s1_af"] = 1
            vals["s2_gpf"] = 1
            vals["s2_gaf"] = 1
            vals["s1_entry_v"] = 0
        reply = Payload(vals)
        get_gpa = rng.randrange(2)
        r_cmp, r_after = await _single_reply(
            env, ctx, Ask(vpn=vpn, s2xlate=mode, get_gpa=get_gpa), reply
        )
        assert r_cmp.expectation.fill.valid == 1
        assert r_cmp.snapshot.fill_valid == 1
        assert r_cmp.snapshot.fill_get_gpa == get_gpa
        assert dict(r_cmp.snapshot.fill_payload) == reply.as_dict()
        assert r_after.snapshot.walk_valid == 0
        case = (i, mode, r_cmp.expectation.exception_present)
        payload_expected.append(
            {
                "case": case,
                "fill_valid": r_cmp.expectation.fill.valid,
                "get_gpa": r_cmp.expectation.fill.get_gpa,
                "payload_matches": True,
            }
        )
        payload_actual.append(
            {
                "case": case,
                "fill_valid": r_cmp.snapshot.fill_valid,
                "get_gpa": r_cmp.snapshot.fill_get_gpa,
                "payload_matches": dict(r_cmp.snapshot.fill_payload)
                == reply.as_dict(),
            }
        )
        sp = r_cmp.snapshot.fill_payload
        actual_exc = int(
            bool(
                sp["s1_pf"]
                or sp["s1_af"]
                or sp["s2_gpf"]
                or sp["s2_gaf"]
                or not sp["s1_entry_v"]
            )
        )
        nogate_expected.append(
            {
                "case": case,
                "exception_present": r_cmp.expectation.exception_present,
                "fill_valid": r_cmp.expectation.fill.valid,
            }
        )
        nogate_actual.append(
            {
                "case": case,
                "exception_present": actual_exc,
                "fill_valid": r_cmp.snapshot.fill_valid,
            }
        )
        fromhw_expected.append({"case": case, "from_hw_prefetch": 0})
        fromhw_actual.append(
            {
                "case": case,
                "from_hw_prefetch": r_cmp.snapshot.fill_from_hw_prefetch,
            }
        )
    assert any(item["exception_present"] for item in nogate_expected)
    ut_check("M-HIT-PAYLOAD", expected=payload_expected, actual=payload_actual)
    ut_check(
        "M-HIT-NONMATCH-NOGATE",
        expected=nogate_expected,
        actual=nogate_actual,
    )
    ut_check("M-HIT-FROMHW", expected=fromhw_expected, actual=fromhw_actual)
    await _finish(env)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-NONE")
async def test_random_hit_none(uca_ptwfilter_env, request, ut_check):
    env = uca_ptwfilter_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    expected_list, actual_list = [], []
    for i in range(12):
        mode = i % 4
        ctx = Ctx(
            satp_asid=rng.getrandbits(16),
            vsatp_asid=rng.getrandbits(16),
            hgatp_vmid=rng.getrandbits(14),
        )
        vpn = rng.getrandbits(38)
        if mode == 0:
            level = rng.randrange(4)
            n = rng.randrange(2)
            eff_level, eff_n = level, n
        elif mode == 1:
            level = rng.randrange(4)
            n = rng.randrange(2)
            eff_level, eff_n = level, n
        elif mode == 2:
            level = rng.randrange(4)
            n = rng.randrange(2)
            eff_level, eff_n = level, n
        else:
            s1_level = rng.randrange(4)
            s2_level = rng.randrange(4)
            s1_n = rng.randrange(2)
            s2_n = rng.randrange(2)
            eff_level = min(s1_level, s2_level)
            eff_n = int(
                (s1_n and s2_level != 0)
                or (s2_n and s1_level != 0)
                or (s1_n and s2_n)
            )
        shift = _shift(mode, eff_level, eff_n)
        nslots = rng.randrange(1, 4)
        slot_keys = []
        while len(slot_keys) < nslots:
            candidate = vpn ^ (1 << rng.randrange(shift, 38))
            if candidate not in slot_keys and candidate != vpn:
                slot_keys.append(candidate)
        if mode == 0:
            reply = _mode0_payload(
                vpn, asid=ctx.satp_asid, level=level, n=n, g=0
            )
        elif mode == 1:
            reply = _mode1_payload(
                vpn,
                vmid=ctx.hgatp_vmid,
                asid=ctx.vsatp_asid,
                level=level,
                n=n,
                g=0,
            )
        elif mode == 2:
            reply = _mode2_payload(
                vpn, vmid=ctx.hgatp_vmid, level=level, n=n
            )
        else:
            reply = _mode3_payload(
                vpn,
                vmid=ctx.hgatp_vmid,
                asid=ctx.vsatp_asid,
                s1_level=s1_level,
                s2_level=s2_level,
                s1_n=s1_n,
                s2_n=s2_n,
                g=0,
            )
        await env.reset()
        for key in slot_keys:
            await env.step(
                CycleInput(ctx=ctx, ask=Ask(vpn=key, s2xlate=mode, get_gpa=1))
            )
        await env.step(CycleInput(ctx=ctx, reply_valid=1, reply=reply))
        r_cmp = await env.step(CycleInput(ctx=ctx))
        r_after = await env.step(CycleInput(ctx=ctx))
        assert r_cmp.expectation.fill.valid == 0
        assert r_after.expectation.walk.valid == 1
        assert r_cmp.snapshot.fill_valid == 0
        assert r_after.snapshot.walk_valid == 1
        case = (i, mode, nslots, shift)
        expected_list.append(
            {
                "case": case,
                "fill_valid": r_cmp.expectation.fill.valid,
                "retained_walk_valid": r_after.expectation.walk.valid,
                "next_fill_valid": r_after.expectation.fill.valid,
            }
        )
        actual_list.append(
            {
                "case": case,
                "fill_valid": r_cmp.snapshot.fill_valid,
                "retained_walk_valid": r_after.snapshot.walk_valid,
                "next_fill_valid": r_after.snapshot.fill_valid,
            }
        )
    ut_check("M-HIT-NOMATCH", expected=expected_list, actual=actual_list)
    await _finish(env)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-HIT-CONSEC")
async def test_random_hit_consec(uca_ptwfilter_env, request, ut_check):
    env = uca_ptwfilter_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    consec_expected, consec_actual = [], []
    hold_expected, hold_actual = [], []
    nobypass_expected, nobypass_actual = [], []
    for i in range(2):
        ctx = Ctx(
            satp_asid=rng.getrandbits(16),
            vsatp_asid=rng.getrandbits(16),
            hgatp_vmid=rng.getrandbits(14),
        )
        vpn0 = rng.getrandbits(38)
        vpn1 = vpn0 ^ (1 << 27)
        vpn_miss = vpn0 ^ (1 << 28)
        level = 3
        n = rng.randrange(2)
        reply0 = _mode0_payload(
            vpn0, asid=ctx.satp_asid, level=level, n=n, g=0
        )
        reply1 = _mode0_payload(
            vpn1, asid=ctx.satp_asid, level=level, n=n, g=0
        )
        replym = _mode0_payload(
            vpn_miss, asid=ctx.satp_asid, level=level, n=n, g=0
        )
        await env.reset()
        await env.step(
            CycleInput(ctx=ctx, ask=Ask(vpn=vpn0, s2xlate=0, get_gpa=1))
        )
        await env.step(
            CycleInput(ctx=ctx, ask=Ask(vpn=vpn1, s2xlate=0, get_gpa=0))
        )
        pattern = [1, 1, 0, 1, 0, 1, 1, 0]
        valid_index = 0
        for t, reply_valid in enumerate(pattern):
            if reply_valid:
                if valid_index == 0:
                    payload = reply0
                elif valid_index == 1:
                    payload = reply1
                else:
                    payload = rng.choice([reply0, reply1, replym])
                valid_index += 1
            else:
                payload = rng.choice([reply0, reply1, replym])
            prev_valid = t > 0 and pattern[t - 1] == 1
            result = await env.step(
                CycleInput(ctx=ctx, reply_valid=reply_valid, reply=payload)
            )
            case = (i, t, reply_valid, prev_valid)
            if prev_valid:
                consec_expected.append(
                    {
                        "case": case,
                        "fill_valid": result.expectation.fill.valid,
                        "fill_payload": result.expectation.fill.payload.as_dict()
                        if result.expectation.fill.valid
                        else None,
                    }
                )
                consec_actual.append(
                    {
                        "case": case,
                        "fill_valid": result.snapshot.fill_valid,
                        "fill_payload": dict(result.snapshot.fill_payload)
                        if result.snapshot.fill_valid
                        else None,
                    }
                )
            else:
                hold_expected.append(
                    {
                        "case": case,
                        "fill_valid": result.expectation.fill.valid,
                    }
                )
                hold_actual.append(
                    {
                        "case": case,
                        "fill_valid": result.snapshot.fill_valid,
                    }
                )
            if reply_valid and not prev_valid:
                nobypass_expected.append(
                    {
                        "case": case,
                        "fill_valid": result.expectation.fill.valid,
                    }
                )
                nobypass_actual.append(
                    {
                        "case": case,
                        "fill_valid": result.snapshot.fill_valid,
                    }
                )
    ut_check("M-HIT-CONSEC", expected=consec_expected, actual=consec_actual)
    ut_check("M-HIT-INVALID-HOLD", expected=hold_expected, actual=hold_actual)
    ut_check("M-HIT-NO-BYPASS", expected=nobypass_expected, actual=nobypass_actual)
    await _finish(env)
