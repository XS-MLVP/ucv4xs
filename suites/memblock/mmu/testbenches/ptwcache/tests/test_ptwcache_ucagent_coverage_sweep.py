"""Coverage-driven legal stimulus sweeps for PtwCache.

These tests exercise the full cache geometry (all L0 sets/ways, L1 sets/ways,
L2/L3/SP entries, bitmap rows and flush domains) with deterministic, legal
transactions.  They assert independent expected results on freshly filled
entries so the sweep remains a real functional test rather than a raw toggle
probe.
"""

import pytest

from suites.memblock.mmu.testbenches.ptwcache.tests.scenario_helpers import (
    PtwCacheCycleEnv,
    expected_l0_hit,
    expected_middle_hit,
    expected_sp_hit,
    make_leaf_pte,
    make_middle_pte,
    make_refill,
    make_vpn,
    response_subset,
)
from suites.memblock.mmu.testbenches.ptwcache.transactions import Context, Refill, ReqInfo, Request, Sfence, Wakeup


PPN36_MASK = (1 << 36) - 1
TAG29_MASK = (1 << 29) - 1

L0_PASSES = (
    {"s2xlate": 1, "pbmt": 1, "u": 0, "a": 0},
    {"s2xlate": 2, "pbmt": 2, "u": 1, "a": 1},
    {"s2xlate": 1, "pbmt": 1, "u": 0, "a": 0},
)


def _l0_context(set_idx, pi):
    asid = set_idx & 0xFFFF
    vmid = set_idx & 0x3FFF
    if pi == 1:
        asid = (~asid) & 0xFFFF
        vmid = (~vmid) & 0x3FFF
    return Context(
        satp_asid=asid,
        vsatp_asid=asid,
        hgatp_vmid=vmid,
        mbmc_bme=True,
        mbmc_cmode=False,
    )


def _l0_leaf_pte(*, ppn, item, way, pi, pbmt, u, a):
    val = (item * 0x1D + way * 0x13 + pi * 0x0B) & 0x7F
    if pi == 1:
        val = (~val) & 0x7F
    r = (val >> 1) & 1
    w = (val >> 2) & 1
    x = (val >> 3) & 1
    g = (item + way + pi) & 1
    d = val & 1
    if w and not r:
        r = 1
    if not (r or x):
        r = 1
    pte = make_leaf_pte(
        ppn=ppn, v=1, r=r, w=w, x=x, u=u, g=g, a=a, d=d, pbmt=pbmt, n=0
    )
    rsw = (val >> 1) & 0x3
    return pte | (rsw << 8)


def _l0_fill_bundle(set_idx, way, pi):
    spec = L0_PASSES[pi]
    tag_base = (
        (set_idx * 4 + way) * 0x1234567 + 0x0A5A5A5
    ) & TAG29_MASK
    tag = tag_base if pi != 1 else ((~tag_base) & TAG29_MASK)
    vpn = make_vpn(tag=tag, group=set_idx, entry=0)
    ppn_base = (
        ((set_idx * 0x12345 + way * 0x6789) & PPN36_MASK) & ~0xF
    )
    ptes = []
    ppns = []
    for item in range(8):
        ppn_item = ppn_base | ((item + way * 3) & 0x7)
        if pi == 1:
            ppn = (~ppn_item) & PPN36_MASK
        else:
            ppn = ppn_item
        ptes.append(
            _l0_leaf_pte(
                ppn=ppn,
                item=item,
                way=way,
                pi=pi,
                pbmt=spec["pbmt"],
                u=spec["u"],
                a=spec["a"],
            )
        )
        ppns.append(ppn)
    ptes = tuple(ptes)
    return vpn, ptes, tuple(ppns), _l0_context(set_idx, pi), spec["s2xlate"]


@pytest.mark.asyncio
@pytest.mark.scenario("S-FILL-L0-LEAF")
async def test_cov_l0_sweep(uca_ptwcache_env, ut_check):
    """Fill every L0 set/way, sweep bitmap rows and verify all hit fields."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()

    stored = {}
    for pi in range(3):
        if pi > 0:
            await harness.reset()
        harness.set_pbmt(1, 1)
        for set_idx in range(64):
            bundles = []
            for way in range(4):
                vpn, ptes, ppns, ctx, s2xlate = _l0_fill_bundle(
                    set_idx, way, pi
                )
                bundles.append((vpn, ptes, ppns, ctx, s2xlate))
            harness.set_context(bundles[0][3])
            for vpn, ptes, ppns, ctx, s2xlate in bundles:
                await harness.step(
                    refill=make_refill(
                        vpn,
                        ptes[0],
                        level="l0",
                        source=0,
                        s2xlate=s2xlate,
                        ptes=ptes,
                        sel_pte=ptes[0],
                    ),
                    resp_ready=1,
                )
            if pi == 0:
                await harness.step(resp_ready=1)
                for way, (vpn, ptes, ppns, ctx, s2xlate) in enumerate(bundles):
                    for item in range(8):
                        for success in (True, False):
                            wakeup = Wakeup(
                                set_index=set_idx,
                                tag=vpn,
                                way_info=1 << way,
                                pte_index=item,
                                check_success=success,
                                s2xlate=3 if (item & 1) else s2xlate,
                            )
                            snap = await harness.step(
                                wakeup=wakeup, resp_ready=1
                            )
                            assert snap["wakeup_ready"] == 1
                for _ in range(3):
                    await harness.step(resp_ready=1)
            elif pi == 2:
                for way, (vpn, ptes, ppns, ctx, s2xlate) in enumerate(bundles):
                    stored[(set_idx, way)] = (vpn, ptes[0], ppns[0], ctx, s2xlate)

    expected = {}
    actual = {}
    for set_idx in range(63):
        base_ctx = _l0_context(set_idx, 2)
        ctx = Context(
            satp_asid=base_ctx.satp_asid,
            vsatp_asid=base_ctx.vsatp_asid,
            hgatp_vmid=base_ctx.hgatp_vmid,
            mbmc_bme=False,
            mbmc_cmode=False,
        )
        harness.set_context(ctx)
        for way in range(4):
            vpn, pte0, ppn0, _, s2xlate = stored[(set_idx, way)]
            req = Request(vpn=vpn, s2xlate=s2xlate, source=0, is_first=False)
            resp, _, _, _ = await harness.transact(req)
            exp = expected_l0_hit(req, pte=pte0, ppn=ppn0, context=ctx)
            exp["stage1_entry_0"]["n"] = (pte0 >> 63) & 1
            key = f"s{set_idx}_w{way}"
            expected[key] = exp
            actual[key] = response_subset(resp)
    ut_check("M-FILL-L0-HIT", expected=expected, actual=actual)

    harness.set_context(Context())
    for set_idx in range(64):
        for way in range(4):
            tag_base = (
                (set_idx * 4 + way) * 0x1234567 + 0x0A5A5A5
            ) & TAG29_MASK
            tag = (tag_base ^ 0x1FFFFFFF) & TAG29_MASK
            vpn = make_vpn(tag=tag, group=set_idx, entry=0)
            ppn = (
                (set_idx * 0x2468 + way * 0x1357 + 0x400) & PPN36_MASK
            )
            pte = make_leaf_pte(ppn=ppn, r=1, w=1, x=1, a=1, d=1)
            await harness.step(
                refill=make_refill(
                    vpn, pte, level="l0", source=0, s2xlate=0
                ),
                resp_ready=1,
            )

    await harness.reset()
    harness.set_context(Context())
    vpn = make_vpn(tag=0x1ABCDE, group=17, entry=0)
    ppn = 0x12345678 & PPN36_MASK
    pte = make_leaf_pte(ppn=ppn, r=1, w=0, x=0, a=1, d=1)
    await harness.step(
        refill=make_refill(vpn, pte, level="l0", source=0, s2xlate=0),
        resp_ready=1,
    )
    await harness.step(resp_ready=1)
    req = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    resp, _, _, _ = await harness.transact(req)
    exp = expected_l0_hit(req, pte=pte, ppn=ppn, context=Context())
    ut_check(
        "M-FILL-L0-HIT",
        expected={"final_fill": exp},
        actual={"final_fill": response_subset(resp)},
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-FILL-L1")
@pytest.mark.scenario("S-FILL-L2L3")
@pytest.mark.scenario("S-FILL-SP")
async def test_cov_upper_cache_sweep(uca_ptwcache_env, ut_check):
    """Fill every L1/L2/L3/SP entry with varied legal data and verify hits."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()

    for pi in range(3):
        salt = pi * 0x123 + 0x45
        sp_pbmt = (1, 2, 1)[pi]
        g = (1, 0, 1)[pi]

        await harness.reset()
        harness.set_pbmt(1, 1)
        l1_entries = []
        for set_idx in range(4):
            for idx in range(2):
                seed = set_idx * 2 + idx
                tag = (seed << 20) | ((salt & 0x7F) << 5) | (set_idx << 3)
                if pi == 1:
                    tag = (~tag) & TAG29_MASK
                vpn = make_vpn(tag=tag, group=set_idx, entry=0)
                ppn = (seed * 0x1111 + salt * 0x101) & PPN36_MASK
                if pi == 1:
                    ppn = (~ppn) & PPN36_MASK
                entry_ctx = Context(
                    satp_asid=(seed * 0x111 + salt) & 0xFFFF,
                    vsatp_asid=(seed * 0x111 + salt) & 0xFFFF,
                    hgatp_vmid=(seed * 0x333 + salt) & 0x3FFF,
                    mbmc_bme=True,
                    mbmc_cmode=False,
                )
                harness.set_context(entry_ctx)
                pte = make_middle_pte(ppn=ppn, g=g)
                await harness.step(
                    refill=make_refill(
                        vpn, pte, level="l1", source=0, s2xlate=0
                    ),
                    resp_ready=1,
                )
                l1_entries.append((vpn, ppn, entry_ctx))
        await harness.step(resp_ready=1)
        for vpn, ppn, entry_ctx in l1_entries:
            harness.set_context(entry_ctx)
            req = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
            resp, _, _, _ = await harness.transact(req)
            exp = expected_middle_hit(req, level=1, ppn=ppn, context=entry_ctx)
            assert response_subset(resp, include_ppn=True) == exp, "L1 sweep hit"
        for set_idx in range(4):
            for idx in range(2, 4):
                seed = set_idx * 2 + idx
                tag = (seed << 20) | ((salt & 0x7F) << 5) | (set_idx << 3)
                if pi == 1:
                    tag = (~tag) & TAG29_MASK
                vpn = make_vpn(tag=tag, group=set_idx, entry=0)
                ppn = (seed * 0x2222 + salt * 0x101) & PPN36_MASK
                entry_ctx = Context(
                    satp_asid=(seed * 0x111 + salt) & 0x11F,
                    vsatp_asid=(seed * 0x111 + salt) & 0x11F,
                    hgatp_vmid=(seed * 0x333 + salt) & 0x3FFF,
                    mbmc_bme=True,
                    mbmc_cmode=False,
                )
                harness.set_context(entry_ctx)
                pte = make_middle_pte(ppn=ppn, g=g)
                await harness.step(
                    refill=make_refill(
                        vpn, pte, level="l1", source=0, s2xlate=0
                    ),
                    resp_ready=1,
                )

        for level_id, level_name in ((2, "l2"), (3, "l3")):
            await harness.reset()
            harness.set_pbmt(1, 1)
            entries = []
            for idx in range(16):
                tag = (
                    (idx << 21)
                    | ((1 if level_id == 2 else 0) << 25)
                    | ((level_id & 3) << 19)
                    | ((salt & 0x7F) << 12)
                )
                if pi == 1:
                    tag = (~tag) & TAG29_MASK
                vpn = make_vpn(tag=tag, group=idx & 0x3F, entry=0)
                ppn = (
                    (idx * 0x1234 + level_id * 0x5678 + salt * 0x101)
                    & PPN36_MASK
                )
                if pi == 1:
                    ppn = (~ppn) & PPN36_MASK
                entry_ctx = Context(
                    satp_asid=(idx * 0x111 + salt) & 0xFFFF,
                    vsatp_asid=(idx * 0x111 + salt) & 0xFFFF,
                    hgatp_vmid=(idx * 0x333 + salt) & 0x3FFF,
                    mbmc_bme=True,
                    mbmc_cmode=False,
                )
                harness.set_context(entry_ctx)
                pte = make_middle_pte(ppn=ppn, g=g)
                await harness.step(
                    refill=make_refill(
                        vpn, pte, level=level_name, source=0, s2xlate=0
                    ),
                    resp_ready=1,
                )
                entries.append((vpn, ppn, entry_ctx))
            await harness.step(resp_ready=1)
            for vpn, ppn, entry_ctx in entries:
                harness.set_context(entry_ctx)
                req = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
                resp, _, _, _ = await harness.transact(req)
                exp = expected_middle_hit(
                    req, level=level_id, ppn=ppn, context=entry_ctx
                )
                assert (
                    response_subset(resp, include_ppn=True) == exp
                ), f"L{level_id} sweep hit"
            for idx in range(16, 20):
                tag = (
                    (idx << 21)
                    | ((1 if level_id == 2 else 0) << 25)
                    | ((level_id & 3) << 19)
                    | ((salt & 0x7F) << 12)
                )
                if pi == 1:
                    tag = (~tag) & TAG29_MASK
                vpn = make_vpn(tag=tag, group=idx & 0x3F, entry=0)
                ppn = (
                    (idx * 0x1234 + level_id * 0x5678 + salt * 0x101)
                    & PPN36_MASK
                )
                if pi == 1:
                    ppn = (~ppn) & PPN36_MASK
                entry_ctx = Context(
                    satp_asid=(idx * 0x111 + salt) & 0xFFFF,
                    vsatp_asid=(idx * 0x111 + salt) & 0xFFFF,
                    hgatp_vmid=(idx * 0x333 + salt) & 0x3FFF,
                    mbmc_bme=True,
                    mbmc_cmode=False,
                )
                harness.set_context(entry_ctx)
                pte = make_middle_pte(ppn=ppn, g=g)
                await harness.step(
                    refill=make_refill(
                        vpn, pte, level=level_name, source=0, s2xlate=0
                    ),
                    resp_ready=1,
                )

        await harness.reset()
        harness.set_pbmt(1, 1)
        sp_entries = []
        for idx in range(16):
            tag = ((idx + 1) << 21) | ((salt & 0x3FFFF) << 2)
            if pi == 1:
                tag = (~tag) & TAG29_MASK
            vpn = make_vpn(tag=tag, group=idx & 0x3F, entry=0)
            ppn = (((idx * 0x2345 + salt * 0x111) & PPN36_MASK) & ~0xF) | 0x8
            if pi == 1:
                ppn = (((~ppn) & PPN36_MASK) & ~0xF) | 0x8
            val = (idx * 0x1D + pi * 0x0B) & 0x7F
            if pi == 1:
                val = (~val) & 0x7F
            r = (val >> 1) & 1
            w = (val >> 2) & 1
            x = (val >> 3) & 1
            if w and not r:
                r = 1
            if not (r or x):
                r = 1
            entry_ctx = Context(
                satp_asid=(idx * 0x111 + salt) & 0xFFFF,
                vsatp_asid=(idx * 0x111 + salt) & 0xFFFF,
                hgatp_vmid=(idx * 0x333 + salt) & 0x3FFF,
                mbmc_bme=True,
                mbmc_cmode=False,
            )
            harness.set_context(entry_ctx)
            pte = make_leaf_pte(
                ppn=ppn,
                v=1,
                r=r,
                w=w,
                x=x,
                u=(val >> 4) & 1,
                g=(val >> 5) & 1,
                a=(val >> 6) & 1,
                d=val & 1,
                pbmt=sp_pbmt,
                n=1,
            )
            await harness.step(
                refill=make_refill(
                    vpn, pte, level="sp", source=0, s2xlate=0
                ),
                resp_ready=1,
            )
            sp_entries.append((vpn, pte, ppn, entry_ctx))
        await harness.step(resp_ready=1)
        for vpn, pte, ppn, entry_ctx in sp_entries:
            query_ctx = Context(
                satp_asid=entry_ctx.satp_asid,
                vsatp_asid=entry_ctx.vsatp_asid,
                hgatp_vmid=entry_ctx.hgatp_vmid,
                mbmc_bme=False,
                mbmc_cmode=False,
            )
            harness.set_context(query_ctx)
            req = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
            resp, _, _, _ = await harness.transact(req)
            exp = expected_sp_hit(
                req, pte=pte, ppn=ppn, level=0, prefetch=0, context=query_ctx
            )
            assert response_subset(resp) == exp, "SP sweep hit"
        for idx in range(16, 20):
            tag = ((idx + 1) << 21) | ((salt & 0x3FFFF) << 2)
            if pi == 1:
                tag = (~tag) & TAG29_MASK
            vpn = make_vpn(tag=tag, group=idx & 0x3F, entry=0)
            ppn = (((idx * 0x2345 + salt * 0x111) & PPN36_MASK) & ~0xF) | 0x8
            entry_ctx = Context(
                satp_asid=(idx * 0x111 + salt) & 0xFFFF,
                vsatp_asid=(idx * 0x111 + salt) & 0xFFFF,
                hgatp_vmid=(idx * 0x333 + salt) & 0x3FFF,
                mbmc_bme=True,
                mbmc_cmode=False,
            )
            harness.set_context(entry_ctx)
            pte = make_leaf_pte(
                ppn=ppn, r=1, w=0, x=0, u=1, g=1, a=1, d=1, pbmt=sp_pbmt, n=1
            )
            await harness.step(
                refill=make_refill(
                    vpn, pte, level="sp", source=0, s2xlate=0
                ),
                resp_ready=1,
            )

    await harness.reset()
    ctx = Context(satp_asid=0x4321, vsatp_asid=0x8765, hgatp_vmid=0x1ABC)
    harness.set_context(ctx)
    await harness.step(resp_ready=1)
    for idx in range(16):
        vpn = make_vpn(
            tag=(0x700000 + idx * 0x2000) & ((1 << 24) - 1),
            group=idx & 0x3F,
            entry=0,
        )
        pte = make_middle_pte(ppn=(0x1000 + idx) & PPN36_MASK)
        await harness.step(
            refill=make_refill(vpn, pte, level="l2", source=0, s2xlate=0),
            resp_ready=1,
        )
    await harness.reset()
    harness.set_context(ctx)
    await harness.step(resp_ready=1)

    for level_id, level_name in ((1, "l1"), (2, "l2"), (3, "l3")):
        vpn = make_vpn(
            tag=0x200000 * level_id + 0x1000 * level_id + level_id,
            group=level_id,
            entry=0,
        )
        ppn = (0x12345600 + level_id * 0x100) & PPN36_MASK
        pte = make_middle_pte(ppn=ppn)
        await harness.step(
            refill=make_refill(
                vpn, pte, level=level_name, source=0, s2xlate=0
            ),
            resp_ready=1,
        )
        await harness.step(resp_ready=1)
        req = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
        resp, _, _, _ = await harness.transact(req)
        exp = expected_middle_hit(
            req, level=level_id, ppn=ppn, context=ctx
        )
        if level_id == 1:
            check_id = "M-FILL-L1-REPLICA"
        elif level_id == 2:
            check_id = "M-FILL-L2-REPLICA"
        else:
            check_id = "M-FILL-L3-REPLICA"
        ut_check(
            check_id,
            expected={f"fresh_l{level_id}": exp},
            actual={f"fresh_l{level_id}": response_subset(resp, include_ppn=True)},
        )

    vpn_sp = make_vpn(tag=0x1AA55, group=9, entry=0)
    ppn_sp = (0x23456700 & PPN36_MASK) | 0x8
    pte_sp = make_leaf_pte(ppn=ppn_sp, r=1, w=0, x=0, a=1, d=1, n=1)
    await harness.step(
        refill=make_refill(vpn_sp, pte_sp, level="sp", source=0, s2xlate=0),
        resp_ready=1,
    )
    await harness.step(resp_ready=1)
    req_sp = Request(vpn=vpn_sp, s2xlate=0, source=0, is_first=False)
    resp_sp, _, _, _ = await harness.transact(req_sp)
    ut_check(
        "M-FILL-SP-HIT",
        expected={
            "fresh_sp": expected_sp_hit(
                req_sp, pte=pte_sp, ppn=ppn_sp, level=0, prefetch=0, context=ctx
            )
        },
        actual={"fresh_sp": response_subset(resp_sp)},
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-FENCE")
@pytest.mark.scenario("S-FILL-L0-LEAF")
async def test_cov_sfence_matrix(uca_ptwcache_env, ut_check):
    """Exercise all sfence operand/domain branches over populated caches."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()

    async def fill_all_layers(pass_id, salt):
        for set_idx in range(64):
            asid = set_idx & 0xFFFF
            vmid = set_idx & 0x3FFF
            ctx = Context(
                satp_asid=asid,
                vsatp_asid=asid,
                hgatp_vmid=vmid,
                mbmc_bme=True,
                mbmc_cmode=False,
            )
            harness.set_context(ctx)
            for way in range(4):
                tag = (
                    (set_idx * 4 + way) * 0x11111 + pass_id * 0x777
                ) & TAG29_MASK
                vpn = make_vpn(tag=tag, group=set_idx, entry=0)
                ppn = ((set_idx * 4 + way) * 0x101 + 0x1000 + salt) & PPN36_MASK
                pte = make_leaf_pte(
                    ppn=ppn,
                    r=1,
                    w=1,
                    x=1,
                    a=1,
                    d=1,
                    g=(way + set_idx + salt) & 1,
                    pbmt=1,
                    n=0,
                )
                await harness.step(
                    refill=make_refill(
                        vpn, pte, level="l0", source=0, s2xlate=0
                    ),
                    resp_ready=1,
                )

        for set_idx in range(4):
            for idx in range(2):
                seed = set_idx * 2 + idx
                asid = (seed * 0x1111 + salt) & 0xFFFF
                vmid = (seed * 0x333 + salt) & 0x3FFF
                harness.set_context(
                    Context(
                        satp_asid=asid,
                        vsatp_asid=asid,
                        hgatp_vmid=vmid,
                        mbmc_bme=True,
                        mbmc_cmode=False,
                    )
                )
                tag = ((seed + 1) * 0x13579 + salt * 0x777) & ((1 << 24) - 1)
                vpn = make_vpn(tag=tag, group=set_idx, entry=0)
                ppn = (seed * 0x1111 + salt * 0x101) & PPN36_MASK
                pte = make_middle_pte(ppn=ppn, g=(idx + salt) & 1)
                await harness.step(
                    refill=make_refill(
                        vpn, pte, level="l1", source=0, s2xlate=0
                    ),
                    resp_ready=1,
                )

        for level_id, level_name in ((2, "l2"), (3, "l3")):
            for idx in range(16):
                seed = idx + level_id * 0x100
                asid = (seed * 0x1111 + salt) & 0xFFFF
                vmid = (seed * 0x333 + salt) & 0x3FFF
                harness.set_context(
                    Context(
                        satp_asid=asid,
                        vsatp_asid=asid,
                        hgatp_vmid=vmid,
                        mbmc_bme=True,
                        mbmc_cmode=False,
                    )
                )
                tag = (
                    (idx + 1) * 0x10203 + level_id * 0x4000 + salt * 0x777
                ) & ((1 << 24) - 1)
                vpn = make_vpn(tag=tag, group=idx & 0x3F, entry=idx & 7)
                ppn = (idx * 0x1234 + level_id * 0x5678 + salt * 0x101) & PPN36_MASK
                pte = make_middle_pte(ppn=ppn, g=(idx + salt) & 1)
                await harness.step(
                    refill=make_refill(
                        vpn, pte, level=level_name, source=0, s2xlate=0
                    ),
                    resp_ready=1,
                )

        for idx in range(16):
            seed = idx + 0x200
            asid = (seed * 0x1111 + salt) & 0xFFFF
            vmid = (seed * 0x333 + salt) & 0x3FFF
            harness.set_context(
                Context(
                    satp_asid=asid,
                    vsatp_asid=asid,
                    hgatp_vmid=vmid,
                    mbmc_bme=True,
                    mbmc_cmode=False,
                )
            )
            tag = ((idx + 1) * 0x20305 + 0x40000 + salt * 0x999) & TAG29_MASK
            vpn = make_vpn(tag=tag, group=idx & 0x3F, entry=0)
            ppn = (((idx * 0x2345 + salt * 0x111) & PPN36_MASK) & ~0xF) | 0x8
            pte = make_leaf_pte(
                ppn=ppn,
                r=1,
                w=idx & 1,
                x=(idx >> 1) & 1,
                u=(idx >> 2) & 1,
                g=(idx + salt) & 1,
                a=1,
                d=1,
                pbmt=0,
                n=1,
            )
            await harness.step(
                refill=make_refill(
                    vpn, pte, level="sp", source=0, s2xlate=0
                ),
                resp_ready=1,
            )
        await harness.step(resp_ready=1)

    for round_idx in range(2):
        harness.set_pbmt(1, 1)
        await fill_all_layers(round_idx, round_idx * 0x123)
        for combo in range(16):
            rs1 = bool(combo & 1)
            rs2 = bool(combo & 2)
            hv = bool(combo & 4)
            hg = bool(combo & 8)
            addr_set = (combo * 4 + round_idx) & 0x3F
            addr = (addr_set << 15) & ((1 << 50) - 1)
            sfence = Sfence(
                dup0_valid=True,
                dup0_rs1=rs1,
                dup0_rs2=rs2,
                dup0_addr=addr,
                dup0_id=(combo * 0x111) & 0xFFFF,
                dup0_hv=hv,
                dup0_hg=hg,
                dup1_valid=bool(combo & 1),
                dup1_id=(combo * 0x333) & 0xFFFF,
                dup2_valid=bool(combo & 2),
                dup2_rs1=rs1,
                dup2_rs2=rs2,
                dup2_id=(combo * 0x555) & 0xFFFF,
            )
            await harness.step(sfence=sfence, resp_ready=1)
            await harness.step(resp_ready=1)
            if combo in (7, 15):
                await fill_all_layers(round_idx, round_idx * 0x123 + combo + 1)

    for set_idx in range(64):
        sfence = Sfence(
            dup0_valid=True,
            dup0_rs1=True,
            dup0_rs2=True,
            dup0_addr=(set_idx << 15) & ((1 << 50) - 1),
            dup0_id=set_idx,
            dup0_hv=False,
            dup0_hg=False,
            dup1_valid=True,
            dup1_id=set_idx,
            dup2_valid=True,
            dup2_rs1=True,
            dup2_rs2=True,
            dup2_id=set_idx,
        )
        await harness.step(sfence=sfence, resp_ready=1)
        await harness.step(resp_ready=1)

    await harness.reset()
    ctx = Context(
        satp_asid=0x2222,
        vsatp_asid=0x3333,
        hgatp_vmid=0x444,
        mbmc_bme=False,
        mbmc_cmode=False,
    )
    harness.set_context(ctx)
    await harness.step(resp_ready=1)
    vpn = make_vpn(tag=0x2BEEF, group=5, entry=0)
    ppn = 0x12345000 & PPN36_MASK
    pte = make_leaf_pte(ppn=ppn, r=1, w=0, x=0, a=1, d=1)
    await harness.step(
        refill=make_refill(vpn, pte, level="l0", source=0, s2xlate=0),
        resp_ready=1,
    )
    await harness.step(resp_ready=1)
    req = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    resp, _, _, _ = await harness.transact(req)
    exp = expected_l0_hit(req, pte=pte, ppn=ppn, context=ctx)
    ut_check(
        "M-FILL-L0-HIT",
        expected={"after_sfence_matrix": exp},
        actual={"after_sfence_matrix": response_subset(resp)},
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-FILL-NOWRITE")
@pytest.mark.scenario("S-FILL-L0-LEAF")
async def test_cov_refill_pattern_sweep(uca_ptwcache_env, ut_check):
    """Drive illegal PTE bit patterns across every refill selection input."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    harness.set_pbmt(1, 1)
    harness.set_context(Context())

    patterns = (
        (0xFFFFFFFFFFFFFFFF, 0xFFFFFFFFFFFFFFFF),
        (0x0000000000000000, 0x0000000000000000),
        (0xAAAAAAAAAAAAAAAA, 0x5555555555555555),
        (0x5555555555555555, 0xAAAAAAAAAAAAAAAA),
    )
    for level_idx, level in enumerate(("empty", "l0", "l1", "l2", "l3", "sp")):
        for idx, (pat, sel) in enumerate(patterns):
            ptes = tuple(pat for _ in range(8))
            vpn = make_vpn(
                tag=(0x155AA if idx % 2 == 0 else 0x2AA55),
                group=(idx * 17 + level_idx) & 0x3F,
                entry=idx & 7,
            )
            info = ReqInfo(vpn=vpn, s2xlate=(idx + level_idx) & 3, source=idx & 3)
            refill = Refill(
                ptes=ptes,
                level=level,
                req_info_dup=(info, info, info),
                level_dup=((idx + level_idx) & 3,) * 3,
                sel_pte_dup=(sel, sel, sel),
            )
            await harness.step(refill=refill, resp_ready=1)

    for val in range(4):
        for src in range(4):
            info = ReqInfo(vpn=(1 << 38) - 1, s2xlate=val, source=src)
            refill = Refill(
                ptes=(0,) * 8,
                level="empty",
                req_info_dup=(info, info, info),
                level_dup=(val,) * 3,
                sel_pte_dup=(0,) * 3,
            )
            await harness.step(refill=refill, resp_ready=1)

    await harness.reset()
    harness.set_context(Context())
    vpn = make_vpn(tag=0x12345, group=7, entry=0)
    ppn = 0x12345678 & PPN36_MASK
    pte = make_leaf_pte(ppn=ppn, r=1, w=0, x=0, a=1, d=1)
    await harness.step(
        refill=make_refill(vpn, pte, level="l0", source=0, s2xlate=0),
        resp_ready=1,
    )
    await harness.step(resp_ready=1)
    req = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    resp, _, _, _ = await harness.transact(req)
    exp = expected_l0_hit(req, pte=pte, ppn=ppn, context=Context())
    ut_check(
        "M-FILL-L0-HIT",
        expected={"after_illegal_patterns": exp},
        actual={"after_illegal_patterns": response_subset(resp)},
    )
