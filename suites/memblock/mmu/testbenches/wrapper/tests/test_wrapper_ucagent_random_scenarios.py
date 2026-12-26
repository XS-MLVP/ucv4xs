"""Constrained-random scenario tests for TlbStorageWrapper.

Each node seeds a local RNG from the pytest task seed, drives legal top-level
transactions on the real DUT through the public environment, predicts the
expected response with the independent reference model in
``ut_project/env/reference.py``, compares via ``ut_check`` under the planned
matrix ids, and settles every read obligation.
"""

import random

import pytest

from suites.memblock.mmu.testbenches.wrapper.env.ucagent.reference import TlbReferenceModel
from suites.memblock.mmu.testbenches.wrapper.env.ucagent.scenario_support import (
    ctx,
    drive,
    fence,
    matching_context,
    page_vpn,
    page_write,
    read_check,
    read_req,
    reset_both,
    spaced_write,
)


def _seed(request):
    value = request.config.getoption("toffee_ut_seed")
    return int(value) if value is not None else 1


def _rand_bits(rng, count):
    out = 0
    for bit in range(count):
        if rng.randrange(2):
            out |= 1 << bit
    return out


# ---------------------------------------------------------------------------
# S-READ-MODE-CTX / M-READ-MODE
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-READ-MODE-CTX")
async def test_random_read_mode_ctx(uca_wrapper_env, request):
    env = uca_wrapper_env
    rng = random.Random(_seed(request) * 1009 + 11)
    model = TlbReferenceModel()
    await reset_both(env, model)

    entries = []
    for i in range(8):
        mode = i % 4
        vpn = page_vpn(
            0x100 + i,
            seg1=rng.randrange(0x200),
            seg2=rng.randrange(0x200),
            low=rng.randrange(0x40),
        )
        asid = rng.randrange(0x1000)
        vmid = rng.randrange(0x4000)
        perm_g = 1 if rng.random() < 0.3 else 0
        await spaced_write(
            env,
            model,
            page_write(
                vpn,
                mode=mode,
                level=3,
                asid=asid,
                vmid=vmid,
                perm_g=perm_g,
            ),
        )
        entries.append((vpn, mode, asid, vmid, perm_g))

    for _ in range(26):
        if rng.random() < 0.12:
            await drive(env, model)
            continue
        if rng.random() < 0.8:
            vpn, mode, asid, vmid, perm_g = rng.choice(entries)
        else:
            vpn = page_vpn(
                0x100 + rng.randrange(0x700),
                seg1=rng.randrange(0x200),
                seg2=rng.randrange(0x200),
                low=rng.randrange(0x40),
            )
            mode = rng.randrange(4)
            asid = rng.randrange(0x1000)
            vmid = rng.randrange(0x4000)
            perm_g = 0
        qmode = mode if rng.random() < 0.7 else (mode + rng.randrange(1, 4)) % 4

        if rng.random() < 0.55:
            if mode == 0:
                satp = 0 if perm_g else asid
                c = ctx(
                    satp_asid=satp,
                    vsatp_asid=rng.randrange(0x1000),
                    hgatp_vmid=rng.randrange(0x4000),
                )
            elif mode == 2:
                c = ctx(
                    satp_asid=rng.randrange(0x1000),
                    vsatp_asid=rng.randrange(0x1000),
                    hgatp_vmid=vmid,
                )
            else:
                c = ctx(
                    satp_asid=rng.randrange(0x1000),
                    vsatp_asid=0 if perm_g else asid,
                    hgatp_vmid=vmid,
                )
            if rng.random() < 0.4:
                c = ctx(
                    satp_asid=rng.randrange(0x1000),
                    vsatp_asid=c.vsatp_asid,
                    hgatp_vmid=c.hgatp_vmid,
                )
        else:
            c = ctx(
                satp_asid=rng.randrange(0x1000),
                vsatp_asid=rng.randrange(0x1000),
                hgatp_vmid=rng.randrange(0x4000),
            )

        await read_check(
            env, model, vpn, mode=qmode, context=c, matrix_id="M-READ-MODE"
        )
    await env.finish()


# ---------------------------------------------------------------------------
# S-READ-TAG-SECTOR / M-READ-TAG
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-READ-TAG-SECTOR")
async def test_random_read_tag_sector(uca_wrapper_env, request):
    env = uca_wrapper_env
    rng = random.Random(_seed(request) * 1013 + 17)
    model = TlbReferenceModel()
    await reset_both(env, model)

    entries = []
    for i in range(10):
        mode = i % 4
        level = rng.randrange(4)
        n = rng.randrange(2)
        vpn = page_vpn(
            0x140 + i,
            seg1=rng.randrange(0x200),
            seg2=rng.randrange(0x200),
            low=rng.randrange(0x40),
        )
        k = rng.randrange(8)
        s2_tag = (vpn & ~7) | k
        await spaced_write(
            env,
            model,
            page_write(
                vpn,
                mode=mode,
                level=level,
                n=n,
                asid=0,
                vmid=0,
                perm_g=0,
                valididx=_rand_bits(rng, 8),
                pteidx=_rand_bits(rng, 8),
                s2_level=level,
                s2_n=n,
                s2_tag=s2_tag,
            ),
        )
        entries.append((vpn, mode, k))

    for vpn, mode, k in entries:
        qbase = (vpn & ~7) | k if mode == 2 else vpn
        await read_check(env, model, qbase, mode=mode, matrix_id="M-READ-TAG")
        bit = rng.choice((3, 4, 9, 18, 27))
        await read_check(
            env,
            model,
            qbase ^ (1 << bit),
            mode=mode,
            matrix_id="M-READ-TAG",
        )
        other_sector = (qbase & ~7) | rng.randrange(8)
        await read_check(
            env, model, other_sector, mode=mode, matrix_id="M-READ-TAG"
        )
        wrong_mode = (mode + rng.randrange(1, 4)) % 4
        await read_check(
            env, model, qbase, mode=wrong_mode, matrix_id="M-READ-TAG"
        )
    await env.finish()


# ---------------------------------------------------------------------------
# S-READ-PPN-ATTR / M-READ-PPN, M-READ-MISS
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-READ-PPN-ATTR")
async def test_random_read_ppn_attr(uca_wrapper_env, request):
    env = uca_wrapper_env
    rng = random.Random(_seed(request) * 1019 + 23)
    model = TlbReferenceModel()
    await reset_both(env, model)

    entries = []
    for i in range(12):
        mode = rng.randrange(4)
        level = rng.randrange(4)
        n = rng.randrange(2)
        vpn = page_vpn(
            0x180 + i,
            seg1=rng.randrange(0x200),
            seg2=rng.randrange(0x200),
            low=rng.randrange(0x40),
        )
        k = rng.randrange(8)
        asid = rng.randrange(0x1000)
        vmid = rng.randrange(0x4000)
        await spaced_write(
            env,
            model,
            page_write(
                vpn,
                mode=mode,
                level=level,
                n=n,
                asid=asid,
                vmid=vmid,
                perm_g=0,
                valididx=0xFF,
                pteidx=0xFF,
                s1_ppn=rng.randrange(1 << 41),
                s2_ppn=rng.randrange(1 << 38),
                s2_tag=(vpn & ~7) | k,
                s2_level=rng.randrange(4),
                s2_n=rng.randrange(2),
                s1_perms=tuple(rng.randrange(2) for _ in range(6)),
                s2_perms=tuple(rng.randrange(2) for _ in range(5)),
                pbmt=rng.randrange(4),
                g_pbmt=rng.randrange(4),
                ppn_low_base=rng.randrange(8),
            ),
        )
        entries.append((vpn, mode, asid, vmid, k))

    for vpn, mode, asid, vmid, k in entries:
        if mode == 2:
            qvpn = (vpn & ~7) | k
        else:
            qvpn = (vpn & ~7) | rng.randrange(8)
        c = matching_context(mode=mode, asid=asid, vmid=vmid, perm_g=0)
        await read_check(
            env,
            model,
            qvpn,
            mode=mode,
            context=c,
            matrix_id="M-READ-PPN",
            full=True,
        )
        if rng.random() < 0.35:
            await drive(env, model)

    for _ in range(5):
        vpn = page_vpn(
            0x100 + rng.randrange(0x700),
            seg1=rng.randrange(0x200),
            seg2=rng.randrange(0x200),
            low=rng.randrange(0x40),
        )
        mode = rng.randrange(4)
        c = ctx(
            satp_asid=rng.randrange(0x1000),
            vsatp_asid=rng.randrange(0x1000),
            hgatp_vmid=rng.randrange(0x4000),
        )
        await read_check(
            env, model, vpn, mode=mode, context=c, matrix_id="M-READ-MISS"
        )
    await env.finish()


# ---------------------------------------------------------------------------
# S-FILL-MODE-FIELDS / M-FILL-FIELDS
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-FILL-MODE-FIELDS")
async def test_random_fill_mode_fields(uca_wrapper_env, request):
    env = uca_wrapper_env
    rng = random.Random(_seed(request) * 1021 + 29)
    model = TlbReferenceModel()

    for i in range(16):
        await reset_both(env, model)
        mode = rng.randrange(4)
        s1_level = rng.randrange(4)
        s2_level = rng.randrange(4)
        s1_n = rng.randrange(2)
        s2_n = rng.randrange(2)
        vpn = page_vpn(
            0x1C0 + i,
            seg1=rng.randrange(0x200),
            seg2=rng.randrange(0x200),
            low=rng.randrange(0x40),
        )
        k = rng.randrange(8)
        asid = rng.randrange(0x1000)
        vmid = rng.randrange(0x4000)
        perm_g = 1 if rng.random() < 0.25 else 0
        await drive(
            env,
            model,
            write=page_write(
                vpn,
                mode=mode,
                level=s1_level,
                n=s1_n,
                asid=asid,
                vmid=vmid,
                perm_g=perm_g,
                valididx=0xFF,
                pteidx=0xFF,
                s1_tag=vpn >> 3,
                s2_tag=(vpn & ~7) | k,
                s2_level=s2_level,
                s2_n=s2_n,
                s1_ppn=rng.randrange(1 << 41),
                s2_ppn=rng.randrange(1 << 38),
                s1_perms=tuple(rng.randrange(2) for _ in range(6)),
                s2_perms=tuple(rng.randrange(2) for _ in range(5)),
                pbmt=rng.randrange(4),
                g_pbmt=rng.randrange(4),
                ppn_low_base=rng.randrange(8),
            ),
            context=ctx(),
        )
        if mode == 2:
            qvpn = (vpn & ~7) | k
        else:
            qvpn = (vpn & ~7) | rng.randrange(8)
        c = matching_context(mode=mode, asid=asid, vmid=vmid, perm_g=perm_g)
        await read_check(
            env,
            model,
            qvpn,
            mode=mode,
            context=c,
            matrix_id="M-FILL-FIELDS",
            full=True,
        )
    await env.finish()


# ---------------------------------------------------------------------------
# S-FILL-TREE-REUSE / M-FILL-REPLACE
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-FILL-TREE-REUSE")
async def test_random_fill_tree_reuse(uca_wrapper_env, request):
    env = uca_wrapper_env
    rng = random.Random(_seed(request) * 1031 + 37)
    model = TlbReferenceModel()
    await reset_both(env, model)

    pages = []
    next_idx = 0

    def new_vpn():
        nonlocal next_idx
        vpn = page_vpn(
            0x300 + next_idx,
            seg1=(next_idx * 7) & 0x1FF,
            seg2=(next_idx * 13) & 0x1FF,
        )
        next_idx += 1
        return vpn

    for _ in range(72):
        vpn = new_vpn()
        await spaced_write(env, model, page_write(vpn, mode=0, level=3))
        pages.append(vpn)

    for _ in range(32):
        r = rng.random()
        if r < 0.18:
            await drive(env, model)
        elif r < 0.62:
            if rng.random() < 0.85 and pages:
                vpn = rng.choice(pages)
            else:
                vpn = page_vpn(
                    0x100 + rng.randrange(0x600),
                    seg1=rng.randrange(0x200),
                    seg2=rng.randrange(0x200),
                )
            await read_check(
                env, model, vpn, mode=0, matrix_id="M-FILL-REPLACE"
            )
        else:
            wv = new_vpn()
            pages.append(wv)
            if rng.random() < 0.75 and pages:
                rv = rng.choice(pages)
            else:
                rv = page_vpn(
                    0x100 + rng.randrange(0x600),
                    seg1=rng.randrange(0x200),
                    seg2=rng.randrange(0x200),
                )
            await drive(
                env,
                model,
                read=read_req(rv, 0),
                write=page_write(wv, mode=0, level=3),
                matrix_id="M-FILL-REPLACE",
            )
    await env.finish()


# ---------------------------------------------------------------------------
# S-FILL-SAME-CYCLE / M-FILL-SAMECYCLE
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-FILL-SAME-CYCLE")
async def test_random_fill_same_cycle(uca_wrapper_env, request):
    env = uca_wrapper_env
    rng = random.Random(_seed(request) * 1033 + 41)
    model = TlbReferenceModel()

    for ep in range(6):
        await reset_both(env, model)
        pages = []
        tag_to_vpn = {}
        for i in range(4):
            vpn = page_vpn(
                0x3A0 + ep * 8 + i,
                seg1=rng.randrange(0x200),
                seg2=rng.randrange(0x200),
            )
            await spaced_write(env, model, page_write(vpn, mode=0, level=3))
            pages.append(vpn)
            tag_to_vpn[vpn >> 3] = vpn

        for step in range(3):
            way = model.tree.select()
            entry = model.entries[way]
            same_vpn = None
            if model.valid[way] and entry is not None:
                same_vpn = tag_to_vpn.get(entry.tag)
            choice = rng.randrange(3)
            if choice == 0 and same_vpn is not None:
                rv = same_vpn
            elif choice == 1 and pages:
                others = [p for p in pages if p != same_vpn]
                rv = rng.choice(others) if others else same_vpn
            else:
                rv = None
            new_vpn = page_vpn(
                0x3A0 + ep * 8 + 4 + step,
                seg1=rng.randrange(0x200),
                seg2=rng.randrange(0x200),
            )
            if rv is None:
                if rng.random() < 0.5:
                    rv = new_vpn
                else:
                    rv = page_vpn(
                        0x500 + rng.randrange(0x100),
                        seg1=rng.randrange(0x200),
                        seg2=rng.randrange(0x200),
                    )
            await drive(
                env,
                model,
                read=read_req(rv, 0),
                write=page_write(new_vpn, mode=0, level=3),
                matrix_id="M-FILL-SAMECYCLE",
            )
            pages.append(new_vpn)
            tag_to_vpn[new_vpn >> 3] = new_vpn
            await drive(env, model)
            await read_check(
                env, model, new_vpn, mode=0, matrix_id="M-FILL-SAMECYCLE"
            )
            await read_check(
                env, model, rv, mode=0, matrix_id="M-FILL-SAMECYCLE"
            )
    await env.finish()


# ---------------------------------------------------------------------------
# S-TREE-SELECT / M-TREE-SURVIVE
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-TREE-SELECT")
async def test_random_tree_select(uca_wrapper_env, request):
    env = uca_wrapper_env
    rng = random.Random(_seed(request) * 1039 + 43)
    model = TlbReferenceModel()
    await reset_both(env, model)
    pages = []

    def fresh_vpn():
        idx = len(pages)
        return page_vpn(
            0x200 + idx,
            seg1=(idx * 5) & 0x1FF,
            seg2=(idx * 11) & 0x1FF,
        )

    for _ in range(60):
        r = rng.random()
        if r < 0.35:
            vpn = fresh_vpn()
            await spaced_write(env, model, page_write(vpn, mode=0, level=3))
            pages.append(vpn)
        elif r < 0.55:
            vpn = fresh_vpn()
            await drive(env, model, write=page_write(vpn, mode=0, level=3))
            pages.append(vpn)
        elif r < 0.8:
            if pages:
                vpn = rng.choice(pages)
                await read_check(
                    env, model, vpn, mode=0, matrix_id="M-TREE-SURVIVE"
                )
            await drive(env, model)
        else:
            if pages:
                rv = rng.choice(pages)
            else:
                rv = fresh_vpn()
            wv = fresh_vpn()
            await drive(
                env,
                model,
                read=read_req(rv, 0),
                write=page_write(wv, mode=0, level=3),
                matrix_id="M-TREE-SURVIVE",
            )
            pages.append(wv)

    for vpn in pages[-20:]:
        await read_check(env, model, vpn, mode=0, matrix_id="M-TREE-SURVIVE")
    await env.finish()


# ---------------------------------------------------------------------------
# S-REJECT-DUP / M-REJECT-DUP, M-REJECT-NOCONFLICT
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-REJECT-DUP")
async def test_random_reject_dup(uca_wrapper_env, request):
    env = uca_wrapper_env
    rng = random.Random(_seed(request) * 1049 + 47)
    model = TlbReferenceModel()

    for ep in range(4):
        await reset_both(env, model)
        dup = page_vpn(
            0x400 + ep * 4,
            seg1=0x01 + ep,
            seg2=0x02 + ep,
        )
        other = page_vpn(
            0x401 + ep * 4,
            seg1=0x11 + ep,
            seg2=0x12 + ep,
        )
        n_dup = rng.choice((2, 3))
        for j in range(n_dup):
            await spaced_write(
                env,
                model,
                page_write(
                    dup,
                    mode=0,
                    level=3,
                    s1_ppn=0x11000000 + j * 0x1000000,
                ),
            )
        await spaced_write(env, model, page_write(other, mode=0, level=3))
        await read_check(env, model, dup, mode=0, matrix_id="M-REJECT-DUP")

        choice = rng.randrange(4)
        if choice == 0:
            await read_check(
                env, model, other, mode=0, matrix_id="M-REJECT-DUP"
            )
        elif choice == 1:
            await read_check(
                env, model, dup, mode=0, matrix_id="M-REJECT-DUP"
            )
        elif choice == 2:
            await drive(env, model)
        else:
            rec, _ = await drive(env, model)
            env.check_response(
                "M-REJECT-NOCONFLICT",
                expected={"multiHit": 0},
                actual={"multiHit": rec.outputs["multiHit"]},
            )

        for _ in range(rng.randrange(1, 4)):
            pv = rng.choice(
                [
                    dup,
                    other,
                    page_vpn(
                        0x420 + rng.randrange(0x10),
                        seg1=rng.randrange(0x200),
                        seg2=rng.randrange(0x200),
                    ),
                ]
            )
            await read_check(
                env, model, pv, mode=0, matrix_id="M-REJECT-DUP"
            )

        await reset_both(env, model)
        fault = page_vpn(0x430 + ep, seg1=0x21, seg2=0x22)
        mode_f = rng.choice((0, 2))
        await spaced_write(
            env,
            model,
            page_write(
                fault,
                mode=mode_f,
                level=3,
                s1_pf=1 if mode_f == 0 else 0,
                s2_gpf=1 if mode_f == 2 else 0,
                from_hw_prefetch=1,
            ),
        )
        await read_check(
            env, model, fault, mode=mode_f, matrix_id="M-REJECT-NOCONFLICT"
        )
        await read_check(
            env, model, fault, mode=mode_f, matrix_id="M-REJECT-NOCONFLICT"
        )
    await env.finish()


# ---------------------------------------------------------------------------
# S-REJECT-PF-CLEAR / M-REJECT-PF, M-REJECT-AF
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-REJECT-PF-CLEAR")
async def test_random_reject_pf_clear(uca_wrapper_env, request):
    env = uca_wrapper_env
    rng = random.Random(_seed(request) * 1051 + 53)
    model = TlbReferenceModel()

    for i in range(16):
        await reset_both(env, model)
        mode = rng.randrange(4)
        source = rng.choice(("pf", "af", "none"))
        prefetch = rng.randrange(2)
        refresh = rng.randrange(2)
        vpn = page_vpn(
            0x440 + i,
            seg1=rng.randrange(0x200),
            seg2=rng.randrange(0x200),
        )
        use_s1 = mode in (0, 1)
        s1_pf = 1 if (source == "pf" and use_s1) else 0
        s2_gpf = 1 if (source == "pf" and not use_s1) else 0
        s1_af = 1 if (source == "af" and use_s1) else 0
        s2_gaf = 1 if (source == "af" and not use_s1) else 0
        c = ctx(pfRefresh_enable=refresh)
        await drive(
            env,
            model,
            write=page_write(
                vpn,
                mode=mode,
                level=3,
                asid=0,
                vmid=0,
                s1_pf=s1_pf,
                s1_af=s1_af,
                s2_gpf=s2_gpf,
                s2_gaf=s2_gaf,
                from_hw_prefetch=prefetch,
            ),
            context=c,
        )
        matrix_id = "M-REJECT-PF" if source == "pf" else "M-REJECT-AF"
        full = source == "pf"
        await read_check(
            env,
            model,
            vpn,
            mode=mode,
            context=c,
            matrix_id=matrix_id,
            full=full,
        )
        if rng.random() < 0.75:
            if rng.random() < 0.45:
                new_vpn = page_vpn(
                    0x480 + i,
                    seg1=rng.randrange(0x200),
                    seg2=rng.randrange(0x200),
                )
                await drive(
                    env,
                    model,
                    write=page_write(new_vpn, mode=mode, level=3),
                    context=c,
                    pf_clear=1,
                )
                await read_check(
                    env,
                    model,
                    new_vpn,
                    mode=mode,
                    context=c,
                    matrix_id=matrix_id,
                    full=full,
                )
                await read_check(
                    env,
                    model,
                    vpn,
                    mode=mode,
                    context=c,
                    matrix_id=matrix_id,
                    full=full,
                )
            else:
                await drive(env, model, context=c, pf_clear=1)
                await read_check(
                    env,
                    model,
                    vpn,
                    mode=mode,
                    context=c,
                    matrix_id=matrix_id,
                    full=full,
                )
    await env.finish()


# ---------------------------------------------------------------------------
# S-FENCE-TYPES / M-FENCE-TYPE, M-FENCE-EDGE
# ---------------------------------------------------------------------------
def _matching_ctx_extras(rd, rng):
    if rd["mode"] == 0:
        satp = 0 if rd["perm_g"] else rd["asid"]
        vsatp = rng.randrange(0x1000)
        hgatp = rng.randrange(0x4000)
    elif rd["mode"] == 2:
        satp = rng.randrange(0x1000)
        vsatp = rng.randrange(0x1000)
        hgatp = rd["vmid"]
    else:
        satp = rng.randrange(0x1000)
        vsatp = 0 if rd["perm_g"] else rd["asid"]
        hgatp = rd["vmid"]
    return ctx(
        satp_asid=satp,
        vsatp_asid=vsatp,
        hgatp_vmid=hgatp,
        mbmc_BME=rng.randrange(2),
        mbmc_CMODE=rng.randrange(2),
        priv_fenceVirt=rng.randrange(2),
    )


@pytest.mark.random
@pytest.mark.scenario("S-FENCE-TYPES")
async def test_random_fence_types(uca_wrapper_env, request):
    env = uca_wrapper_env
    rng = random.Random(_seed(request) * 1061 + 59)
    model = TlbReferenceModel()

    for ep in range(6):
        await reset_both(env, model)
        descs = []
        for i in range(6):
            vpn = page_vpn(
                0x500 + ep * 8 + i,
                seg1=rng.randrange(0x200),
                seg2=rng.randrange(0x200),
            )
            mode = rng.randrange(4)
            asid = rng.choice((0, rng.randrange(0x1000)))
            vmid = rng.choice((0, rng.randrange(0x4000)))
            perm_g = 1 if rng.random() < 0.3 else 0
            await spaced_write(
                env,
                model,
                page_write(
                    vpn,
                    mode=mode,
                    level=3,
                    asid=asid,
                    vmid=vmid,
                    perm_g=perm_g,
                ),
            )
            descs.append(
                {
                    "vpn": vpn,
                    "mode": mode,
                    "asid": asid,
                    "vmid": vmid,
                    "perm_g": perm_g,
                }
            )

        ftype = rng.choice(("hg", "hv", "normal"))
        hg = 1 if ftype == "hg" else 0
        hv = 1 if ftype == "hv" else 0
        rs1 = rng.randrange(2)
        rs2 = rng.randrange(2)
        target = rng.choice(descs)
        fid = rng.choice(
            (target["asid"], target["vmid"], rng.randrange(0x1000))
        )
        if rng.random() < 0.7:
            addr = (target["vpn"] << 12) | rng.randrange(8)
        else:
            addr = (rng.randrange(1 << 24) << 12) | rng.randrange(8)
        addr &= (1 << 50) - 1

        rd = rng.choice(descs)
        c = _matching_ctx_extras(rd, rng)
        f = fence(
            rs1=rs1, rs2=rs2, addr=addr, id=fid, hg=hg, hv=hv
        )
        if rng.random() < 0.55:
            await drive(
                env,
                model,
                read=read_req(rd["vpn"], rd["mode"]),
                fence_req=f,
                context=c,
                matrix_id="M-FENCE-EDGE",
            )
        else:
            await drive(env, model, fence_req=f, context=c)

        for d in descs:
            pc = matching_context(
                mode=d["mode"],
                asid=d["asid"],
                vmid=d["vmid"],
                perm_g=d["perm_g"],
            )
            await read_check(
                env,
                model,
                d["vpn"],
                mode=d["mode"],
                context=pc,
                matrix_id="M-FENCE-TYPE",
            )
    await env.finish()


# ---------------------------------------------------------------------------
# S-FENCE-COMBINED / M-FENCE-COMBINED
# ---------------------------------------------------------------------------
@pytest.mark.random
@pytest.mark.scenario("S-FENCE-COMBINED")
async def test_random_fence_combined(uca_wrapper_env, request):
    env = uca_wrapper_env
    rng = random.Random(_seed(request) * 1063 + 61)
    model = TlbReferenceModel()

    for ep in range(6):
        await reset_both(env, model)
        descs = []
        for i in range(rng.randrange(1, 4)):
            vpn = page_vpn(
                0x580 + ep * 8 + i,
                seg1=rng.randrange(0x200),
                seg2=rng.randrange(0x200),
            )
            mode = rng.randrange(4)
            asid = rng.randrange(0x100)
            vmid = rng.randrange(0x4000)
            perm_g = 1 if rng.random() < 0.35 else 0
            fault = rng.random() < 0.3
            s1_pf = 1 if (fault and mode in (0, 1)) else 0
            s2_gpf = 1 if (fault and mode in (2, 3)) else 0
            await spaced_write(
                env,
                model,
                page_write(
                    vpn,
                    mode=mode,
                    level=3,
                    asid=asid,
                    vmid=vmid,
                    perm_g=perm_g,
                    s1_pf=s1_pf,
                    s2_gpf=s2_gpf,
                    from_hw_prefetch=0,
                ),
            )
            descs.append(
                {
                    "vpn": vpn,
                    "mode": mode,
                    "asid": asid,
                    "vmid": vmid,
                    "perm_g": perm_g,
                }
            )

        new_vpn = page_vpn(
            0x5A0 + ep,
            seg1=rng.randrange(0x200),
            seg2=rng.randrange(0x200),
        )
        new_mode = rng.randrange(4)
        new_asid = rng.randrange(0x100)
        new_vmid = rng.randrange(0x4000)
        new_perm_g = 1 if rng.random() < 0.35 else 0

        ftype = rng.choice(("hg", "hv", "normal"))
        hg = 1 if ftype == "hg" else 0
        hv = 1 if ftype == "hv" else 0
        rs1 = rng.randrange(2)
        rs2 = rng.randrange(2)
        target = rng.choice(descs)
        fid = rng.choice(
            (target["asid"], target["vmid"], rng.randrange(0x1000))
        )
        if rng.random() < 0.6:
            addr = (target["vpn"] << 12) | rng.randrange(8)
        else:
            addr = (rng.randrange(1 << 24) << 12) | rng.randrange(8)
        addr &= (1 << 50) - 1
        pf_clear = 1 if rng.random() < 0.5 else 0
        f = fence(
            rs1=rs1, rs2=rs2, addr=addr, id=fid, hg=hg, hv=hv
        )

        do_read = rng.random() < 0.5
        if do_read:
            rd = rng.choice(descs)
            c = _matching_ctx_extras(rd, rng)
            c = ctx(
                satp_asid=c.satp_asid,
                vsatp_asid=c.vsatp_asid,
                hgatp_vmid=c.hgatp_vmid,
                mbmc_BME=c.mbmc_BME,
                mbmc_CMODE=c.mbmc_CMODE,
                priv_fenceVirt=c.priv_fenceVirt,
                pfRefresh_enable=rng.randrange(2),
            )
            await drive(
                env,
                model,
                read=read_req(rd["vpn"], rd["mode"]),
                write=page_write(
                    new_vpn,
                    mode=new_mode,
                    level=3,
                    asid=new_asid,
                    vmid=new_vmid,
                    perm_g=new_perm_g,
                ),
                fence_req=f,
                context=c,
                pf_clear=pf_clear,
                matrix_id="M-FENCE-COMBINED",
            )
        else:
            c = ctx(
                satp_asid=rng.randrange(0x100),
                vsatp_asid=rng.randrange(0x100),
                hgatp_vmid=rng.randrange(0x4000),
                mbmc_BME=rng.randrange(2),
                mbmc_CMODE=rng.randrange(2),
                priv_fenceVirt=rng.randrange(2),
                pfRefresh_enable=rng.randrange(2),
            )
            await drive(
                env,
                model,
                write=page_write(
                    new_vpn,
                    mode=new_mode,
                    level=3,
                    asid=new_asid,
                    vmid=new_vmid,
                    perm_g=new_perm_g,
                ),
                fence_req=f,
                context=c,
                pf_clear=pf_clear,
            )

        nc = matching_context(
            mode=new_mode,
            asid=new_asid,
            vmid=new_vmid,
            perm_g=new_perm_g,
        )
        await read_check(
            env,
            model,
            new_vpn,
            mode=new_mode,
            context=nc,
            matrix_id="M-FENCE-COMBINED",
        )
        for d in descs:
            pc = matching_context(
                mode=d["mode"],
                asid=d["asid"],
                vmid=d["vmid"],
                perm_g=d["perm_g"],
            )
            await read_check(
                env,
                model,
                d["vpn"],
                mode=d["mode"],
                context=pc,
                matrix_id="M-FENCE-COMBINED",
            )
    await env.finish()
