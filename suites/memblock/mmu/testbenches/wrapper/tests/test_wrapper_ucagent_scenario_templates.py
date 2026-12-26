"""Executable scenario tests for active TlbStorageWrapper verification scenarios.

Each test drives legal top-level transactions on the real DUT through the
public environment, predicts responses with the independent specification
model in ``ut_project/env/reference.py``, compares through ``ut_check`` under
the planned matrix id, and settles every read obligation.
"""

import pytest

from suites.memblock.mmu.testbenches.wrapper.env.ucagent import Context, FenceRequest, ReadRequest
from suites.memblock.mmu.testbenches.wrapper.env.ucagent.reference import TlbReferenceModel
from suites.memblock.mmu.testbenches.wrapper.env.ucagent.scenario_support import (
    compare_outputs,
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


async def _finish(env):
    await env.finish()


# ---------------------------------------------------------------------------
# S-READ-MODE-CTX / M-READ-MODE
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-READ-MODE-CTX")
async def test_read_mode_context(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()

    # mode 0: compares satp_asid only, ignores vsatp_asid and vmid.
    await reset_both(env, model)
    vpn = page_vpn(0x101)
    await drive(env, model, write=page_write(vpn, mode=0, asid=0x11, vmid=0x22))
    await read_check(
        env, model, vpn, mode=0,
        context=ctx(satp_asid=0x11, vsatp_asid=0x99, hgatp_vmid=0x4033),
        matrix_id="M-READ-MODE",
    )
    await drive(env, model)  # idle beat
    await read_check(
        env, model, vpn, mode=0,
        context=ctx(satp_asid=0x12, vsatp_asid=0x11, hgatp_vmid=0x22),
        matrix_id="M-READ-MODE",
    )

    # mode 0 global entry exempts ASID match.
    await reset_both(env, model)
    vpn_g0 = page_vpn(0x102)
    await drive(env, model, write=page_write(vpn_g0, mode=0, asid=0x33, perm_g=1))
    await read_check(
        env, model, vpn_g0, mode=0,
        context=ctx(satp_asid=0x44, vsatp_asid=0x55, hgatp_vmid=0x66),
        matrix_id="M-READ-MODE",
    )

    # mode 1: compares vsatp_asid and zero-extended vmid.
    await reset_both(env, model)
    vpn1 = page_vpn(0x111)
    await drive(env, model, write=page_write(vpn1, mode=1, asid=0x21, vmid=0x31))
    await read_check(
        env, model, vpn1, mode=1,
        context=ctx(satp_asid=0x99, vsatp_asid=0x21, hgatp_vmid=0x31),
        matrix_id="M-READ-MODE",
    )
    await drive(env, model)
    await read_check(
        env, model, vpn1, mode=1,
        context=ctx(vsatp_asid=0x22, hgatp_vmid=0x31),
        matrix_id="M-READ-MODE",
    )
    await read_check(
        env, model, vpn1, mode=1,
        context=ctx(vsatp_asid=0x21, hgatp_vmid=0x32),
        matrix_id="M-READ-MODE",
    )
    await read_check(
        env, model, vpn1, mode=1,
        context=ctx(vsatp_asid=0x21, hgatp_vmid=0x4031),
        matrix_id="M-READ-MODE",
    )
    await read_check(
        env, model, vpn1, mode=1,
        context=ctx(satp_asid=0x88, vsatp_asid=0x21, hgatp_vmid=0x31),
        matrix_id="M-READ-MODE",
    )

    # mode 2: exempts ASID but still compares VMID.
    await reset_both(env, model)
    vpn2 = page_vpn(0x121)
    await drive(env, model, write=page_write(vpn2, mode=2, asid=0x55, vmid=0x41))
    await read_check(
        env, model, vpn2, mode=2,
        context=ctx(vsatp_asid=0x99, hgatp_vmid=0x41),
        matrix_id="M-READ-MODE",
    )
    await drive(env, model)
    await read_check(
        env, model, vpn2, mode=2,
        context=ctx(vsatp_asid=0x99, hgatp_vmid=0x42),
        matrix_id="M-READ-MODE",
    )
    await read_check(
        env, model, vpn2, mode=2,
        context=ctx(vsatp_asid=0x55, hgatp_vmid=0x41),
        matrix_id="M-READ-MODE",
    )

    # mode 3 global entry: global exempts ASID, not VMID.
    await reset_both(env, model)
    vpn3 = page_vpn(0x131)
    await drive(
        env, model,
        write=page_write(vpn3, mode=3, asid=0x61, vmid=0x51, perm_g=1),
    )
    await read_check(
        env, model, vpn3, mode=3,
        context=ctx(vsatp_asid=0x77, hgatp_vmid=0x51),
        matrix_id="M-READ-MODE",
    )
    await drive(env, model)
    await read_check(
        env, model, vpn3, mode=3,
        context=ctx(vsatp_asid=0x77, hgatp_vmid=0x52),
        matrix_id="M-READ-MODE",
    )
    await read_check(
        env, model, vpn3, mode=3,
        context=ctx(vsatp_asid=0x61, hgatp_vmid=0x51),
        matrix_id="M-READ-MODE",
    )
    await _finish(env)


# ---------------------------------------------------------------------------
# S-READ-TAG-SECTOR / M-READ-TAG
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-READ-TAG-SECTOR")
async def test_read_tag_sector(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()

    for level in range(4):
        for n in (0, 1):
            await reset_both(env, model)
            vpn = page_vpn(0x155, seg1=0x0AA, seg2=0x055, low=0x2A)
            await drive(
                env, model,
                write=page_write(
                    vpn, mode=0, level=level, n=n,
                    valididx=0xFF, pteidx=0xFF,
                ),
            )
            await read_check(env, model, vpn, mode=0, matrix_id="M-READ-TAG")
            await read_check(
                env, model, vpn ^ (1 << 27), mode=0, matrix_id="M-READ-TAG"
            )
            if level == 3:
                for bit in (18, 9, 4, 3):
                    await read_check(
                        env, model, vpn ^ (1 << bit), mode=0,
                        matrix_id="M-READ-TAG",
                    )
            elif level == 2:
                await read_check(
                    env, model, vpn ^ (1 << 18), mode=0, matrix_id="M-READ-TAG"
                )
                for bit in (9, 3):
                    await read_check(
                        env, model, vpn ^ (1 << bit), mode=0,
                        matrix_id="M-READ-TAG",
                    )
            elif level == 1:
                for bit in (18, 9):
                    await read_check(
                        env, model, vpn ^ (1 << bit), mode=0,
                        matrix_id="M-READ-TAG",
                    )
                await read_check(
                    env, model, vpn ^ (1 << 3), mode=0, matrix_id="M-READ-TAG"
                )
            else:
                if n == 1:
                    await read_check(
                        env, model, vpn ^ (1 << 4), mode=0,
                        matrix_id="M-READ-TAG",
                    )
                    await read_check(
                        env, model, vpn ^ (1 << 3), mode=0,
                        matrix_id="M-READ-TAG",
                    )
                    await read_check(
                        env, model, vpn ^ (1 << 9), mode=0,
                        matrix_id="M-READ-TAG",
                    )
                    await read_check(
                        env, model, vpn ^ (1 << 18), mode=0,
                        matrix_id="M-READ-TAG",
                    )
                else:
                    for bit in (3, 4, 9, 18):
                        await read_check(
                            env, model, vpn ^ (1 << bit), mode=0,
                            matrix_id="M-READ-TAG",
                        )

    # Each valididx bit 0..7 gates only its own sector.
    for sector in range(8):
        await reset_both(env, model)
        vpn = page_vpn(0x160, seg1=0x11, seg2=0x22, low=0x15)
        await drive(
            env, model,
            write=page_write(
                vpn, mode=0, level=0, n=0,
                valididx=1 << sector, pteidx=0xFF,
            ),
        )
        base = vpn & ~7
        await read_check(env, model, base | sector, mode=0, matrix_id="M-READ-TAG")
        await read_check(
            env, model, base | ((sector + 1) & 7), mode=0, matrix_id="M-READ-TAG"
        )

    # All eight sectors are visitable when valididx is all ones.
    await reset_both(env, model)
    vpn = page_vpn(0x161, seg1=0x12, seg2=0x23, low=0x15)
    await drive(
        env, model,
        write=page_write(vpn, mode=0, level=0, n=0, valididx=0xFF, pteidx=0xFF),
    )
    base = vpn & ~7
    for sector in range(8):
        await read_check(
            env, model, base | sector, mode=0, matrix_id="M-READ-TAG"
        )

    # Mode 2/3 zero-level non-N pteidx_0..7 set and clear.
    for k in range(8):
        await reset_both(env, model)
        base = page_vpn(0x170, seg1=0x13, seg2=0x24, low=0x15)
        s2_tag = ((base >> 3) << 3) | k
        await drive(
            env, model,
            write=page_write(
                base, mode=2, level=0, n=0,
                s2_tag=s2_tag, s2_level=0, s2_n=0,
            ),
        )
        await read_check(
            env, model, (base & ~7) | k, mode=2, matrix_id="M-READ-TAG"
        )
        await read_check(
            env, model, (base & ~7) | ((k + 1) & 7), mode=2,
            matrix_id="M-READ-TAG",
        )

    for k in range(8):
        await reset_both(env, model)
        base = page_vpn(0x180, seg1=0x14, seg2=0x25, low=0x15)
        await drive(
            env, model,
            write=page_write(
                base, mode=3, level=0, n=0,
                valididx=0xFF, pteidx=1 << k,
                s2_level=0, s2_n=0,
            ),
        )
        await read_check(
            env, model, (base & ~7) | k, mode=3, matrix_id="M-READ-TAG"
        )
        await read_check(
            env, model, (base & ~7) | ((k + 1) & 7), mode=3,
            matrix_id="M-READ-TAG",
        )
    await _finish(env)


# ---------------------------------------------------------------------------
# S-READ-PPN-ATTR / M-READ-PPN, M-READ-MISS
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-READ-PPN-ATTR")
async def test_read_ppn_attr_full(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()

    for level in (1, 2, 3):
        await reset_both(env, model)
        vpn = page_vpn(0x190 + level, seg1=0x0AB, seg2=0x0CD, low=0x15)
        c = ctx(satp_asid=0x4)
        await drive(
            env, model,
            write=page_write(
                vpn, mode=0, level=level, n=0,
                asid=0x4, vmid=0x5, valididx=0x00, pteidx=0x00,
                pbmt=2, g_pbmt=1,
                s1_ppn=0x1ABCDEF12, s2_ppn=0x2CDEF1234,
                s1_perms=(1, 0, 1, 1, 0, 1),
                s2_perms=(0, 1, 1, 0, 1),
                ppn_low_base=3,
            ),
            context=c,
        )
        await read_check(
            env, model, vpn, mode=0, context=c,
            matrix_id="M-READ-PPN", full=True,
        )

    # Level-0 N page replaces low four PPN bits.
    await reset_both(env, model)
    vpn = page_vpn(0x197, seg1=0x11, seg2=0x22, low=0x15)
    c = ctx(satp_asid=0x4)
    await drive(
        env, model,
        write=page_write(
            vpn, mode=0, level=0, n=1, asid=0x4,
            valididx=0x00, pteidx=0x00,
            s1_ppn=0x1ABCDEF12, ppn_low_base=5,
        ),
        context=c,
    )
    await read_check(
        env, model, vpn, mode=0, context=c,
        matrix_id="M-READ-PPN", full=True,
    )

    # Level-0 normal pages select ppn_low by sector 0..7.
    await reset_both(env, model)
    vpn = page_vpn(0x198, seg1=0x12, seg2=0x23, low=0x15)
    c = ctx(satp_asid=0x4)
    await drive(
        env, model,
        write=page_write(
            vpn, mode=0, level=0, n=0, asid=0x4,
            valididx=0xFF, pteidx=0xFF,
            s1_ppn=0x1ABCDEF12, ppn_low_base=2,
        ),
        context=c,
    )
    base = vpn & ~7
    for sector in range(8):
        await read_check(
            env, model, base | sector, mode=0, context=c,
            matrix_id="M-READ-PPN", full=True,
        )

    # Miss and single-entry prefetch-fault rejection: hit=0, data not compared.
    await reset_both(env, model)
    await read_check(
        env, model, page_vpn(0x1A0), mode=0, matrix_id="M-READ-MISS"
    )
    await drive(
        env, model,
        write=page_write(page_vpn(0x1A1), mode=0, level=3, asid=0),
    )
    await read_check(
        env, model, page_vpn(0x1A2), mode=0, matrix_id="M-READ-MISS"
    )
    await reset_both(env, model)
    fault_vpn = page_vpn(0x1A3)
    await drive(
        env, model,
        write=page_write(
            fault_vpn, mode=0, level=3,
            s1_pf=1, from_hw_prefetch=1,
        ),
    )
    await read_check(
        env, model, fault_vpn, mode=0, matrix_id="M-READ-MISS"
    )
    await _finish(env)


# ---------------------------------------------------------------------------
# S-READ-EMPTY-STALE / M-READ-EMPTY
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-READ-EMPTY-STALE")
async def test_read_empty_stale(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()
    await reset_both(env, model)

    # Empty-table valid read is accepted and misses at the fixed next beat.
    await read_check(
        env, model, page_vpn(0x1B0), mode=0, matrix_id="M-READ-EMPTY"
    )

    # Idle beats change vpn/context; no new response is interpreted.
    for idx in range(3):
        rec, _ = await drive(
            env,
            model,
            read=read_req(page_vpn(0x1B1 + idx), (idx + 1) & 3, valid=0),
            context=ctx(satp_asid=0x10 + idx, vsatp_asid=0x20 + idx,
                        hgatp_vmid=0x30 + idx),
        )
        assert rec.read.valid == 0

    vpn_b = page_vpn(0x1B5)
    await drive(
        env, model,
        write=page_write(vpn_b, mode=0, level=3, asid=0),
        context=ctx(),
    )
    await read_check(
        env, model, vpn_b, mode=0, context=ctx(),
        matrix_id="M-READ-EMPTY",
    )
    # After a hit, an idle beat with changed vpn/context must not become a hit.
    rec, _ = await drive(
        env, model,
        read=read_req(page_vpn(0x1B6), 1, valid=0),
        context=ctx(satp_asid=0x5, vsatp_asid=0x5, hgatp_vmid=0x5),
    )
    assert rec.read.valid == 0
    await read_check(
        env, model, page_vpn(0x1B6), mode=1,
        context=ctx(satp_asid=0x5, vsatp_asid=0x5, hgatp_vmid=0x5),
        matrix_id="M-READ-EMPTY",
    )
    await _finish(env)


# ---------------------------------------------------------------------------
# S-FILL-MODE-FIELDS / M-FILL-FIELDS
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-FILL-MODE-FIELDS")
async def test_fill_mode_fields(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()

    for mode in range(4):
        for level in range(4):
            for n in (0, 1):
                await reset_both(env, model)
                tag_top = (0x200 + mode * 0x40 + level * 8 + n) & 0x7FF
                vpn = page_vpn(tag_top, seg1=0x111, seg2=0x0F0, low=0x15)
                asid = (0x30 + mode * 4 + level) & 0xFFFF
                vmid = (0x20 + mode * 0x10 + level) & 0x3FFF
                valididx = 0xFF if (level == 0 and n == 0) else 0x00
                await drive(
                    env, model,
                    write=page_write(
                        vpn, mode=mode, level=level, n=n,
                        asid=asid, vmid=vmid,
                        valididx=valididx, pteidx=0xFF,
                        s1_ppn=0x10000000 + (mode << 20) + (level << 12),
                        s2_ppn=0x20000000 + (mode << 21) + (n << 18),
                        s2_level=level, s2_n=n,
                        pbmt=(mode + level) % 4,
                        g_pbmt=(mode + 1 + n) % 4,
                        ppn_low_base=(mode + level) & 7,
                    ),
                    context=ctx(),
                )
                c = matching_context(mode=mode, asid=asid, vmid=vmid)
                await read_check(
                    env, model, vpn, mode=mode, context=c,
                    matrix_id="M-FILL-FIELDS", full=True,
                )

    # Mode 3: normal min-level selection.
    await reset_both(env, model)
    vpn = page_vpn(0x250, seg1=0x11, seg2=0x22, low=0x15)
    await drive(
        env, model,
        write=page_write(
            vpn, mode=3, level=3, n=0, asid=0x14, vmid=0x15,
            s2_level=1, s2_n=0,
            s1_tag=vpn >> 3,
            s2_tag=(((vpn >> 3) ^ 0x12345) << 3) | 3,
            valididx=0x02, pteidx=0xFF,
            ppn_low_base=2,
        ),
        context=ctx(),
    )
    c = matching_context(mode=3, asid=0x14, vmid=0x15)
    await read_check(
        env, model, vpn, mode=3, context=c,
        matrix_id="M-FILL-FIELDS", full=True,
    )
    await read_check(
        env, model, vpn ^ (1 << 9), mode=3, context=c,
        matrix_id="M-FILL-FIELDS",
    )

    # Mode 3: first-stage PF selects first-stage level (level 0).
    await reset_both(env, model)
    vpn_pf = page_vpn(0x251, seg1=0x12, seg2=0x23, low=0x15)
    await drive(
        env, model,
        write=page_write(
            vpn_pf, mode=3, level=0, n=0, asid=0x15, vmid=0x16,
            s2_level=3, s2_n=0,
            s1_tag=vpn_pf >> 3,
            s2_tag=(((vpn_pf >> 3) ^ 0x23456) << 3) | 2,
            s1_pf=1, valididx=0x00, pteidx=0xFF,
            ppn_low_base=4,
        ),
        context=ctx(),
    )
    c = matching_context(mode=3, asid=0x15, vmid=0x16)
    await read_check(
        env, model, vpn_pf, mode=3, context=c,
        matrix_id="M-FILL-FIELDS", full=True,
    )
    await read_check(
        env, model, vpn_pf ^ (1 << 18), mode=3, context=c,
        matrix_id="M-FILL-FIELDS",
    )

    # Mode 3: second-stage exception with no valid first-stage leaf uses s1 level.
    await reset_both(env, model)
    vpn_s2 = page_vpn(0x252, seg1=0x13, seg2=0x24, low=0x15)
    await drive(
        env, model,
        write=page_write(
            vpn_s2, mode=3, level=2, n=0, asid=0x16, vmid=0x17,
            s2_level=3, s2_n=0, s1_v=0,
            s2_gpf=1, valididx=0x00, pteidx=0x00,
            s1_tag=vpn_s2 >> 3,
            s2_tag=(((vpn_s2 >> 3) ^ 0x34567) << 3) | 1,
            ppn_low_base=5,
        ),
        context=ctx(),
    )
    c = matching_context(mode=3, asid=0x16, vmid=0x17)
    await read_check(
        env, model, vpn_s2, mode=3, context=c,
        matrix_id="M-FILL-FIELDS", full=True,
    )
    await read_check(
        env, model, vpn_s2 ^ (1 << 18), mode=3, context=c,
        matrix_id="M-FILL-FIELDS",
    )

    # Mode 3 joint N rules.
    joint_cases = (
        (0, 2, 1, 0, 0x260),  # s1_n & nonzero s2 level
        (0, 0, 1, 1, 0x261),  # both N
        (1, 0, 0, 1, 0x262),  # s2_n & nonzero s1 level
        (0, 2, 0, 0, 0x263),  # no N
    )
    for s1_level, s2_level, s1_n, s2_n, tag in joint_cases:
        await reset_both(env, model)
        vpn_j = page_vpn(tag, seg1=0x21, seg2=0x32, low=0x15)
        await drive(
            env, model,
            write=page_write(
                vpn_j, mode=3, level=s1_level, n=s1_n,
                asid=0x17, vmid=0x18,
                s2_level=s2_level, s2_n=s2_n,
                s1_tag=vpn_j >> 3,
                s2_tag=(((vpn_j >> 3) ^ 0x45678) << 3) | 4,
                valididx=0x00, pteidx=0xFF,
                ppn_low_base=6,
            ),
            context=ctx(),
        )
        c = matching_context(mode=3, asid=0x17, vmid=0x18)
        await read_check(
            env, model, vpn_j, mode=3, context=c,
            matrix_id="M-FILL-FIELDS", full=True,
        )
        await read_check(
            env, model, vpn_j ^ (1 << 3), mode=3, context=c,
            matrix_id="M-FILL-FIELDS", full=True,
        )
    await _finish(env)


# ---------------------------------------------------------------------------
# S-FILL-TREE-REUSE / M-FILL-REPLACE
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-FILL-TREE-REUSE")
async def test_fill_tree_reuse(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()

    # Continuous writes overwrite the same pre-update tree way.
    await reset_both(env, model)
    pages = [page_vpn(0x300), page_vpn(0x301), page_vpn(0x302)]
    for vpn in pages:
        await drive(env, model, write=page_write(vpn, mode=0, level=3))
    await drive(env, model)
    for vpn in pages:
        await read_check(env, model, vpn, mode=0, matrix_id="M-FILL-REPLACE")

    # Spaced writes fill all 48 ways; probe each new and previous page.
    await reset_both(env, model)
    fill_pages = [
        page_vpn(0x380 + i, seg1=0x10 + (i & 7), seg2=0x20 + (i & 7))
        for i in range(48)
    ]
    for i, vpn in enumerate(fill_pages):
        await drive(env, model, write=page_write(vpn, mode=0, level=3))
        await drive(env, model)  # apply write touch
        await read_check(env, model, vpn, mode=0, matrix_id="M-FILL-REPLACE")
        await drive(env, model)  # apply hit touch
        if i > 0:
            await read_check(
                env, model, fill_pages[i - 1], mode=0, matrix_id="M-FILL-REPLACE"
            )

    # 49th write replaces one old page (model predicts the replaced identity).
    extra_vpn = page_vpn(0x3B0, seg1=0x33, seg2=0x44)
    await drive(env, model, write=page_write(extra_vpn, mode=0, level=3))
    await drive(env, model)
    await read_check(env, model, extra_vpn, mode=0, matrix_id="M-FILL-REPLACE")
    await drive(env, model)
    for vpn in fill_pages:
        await read_check(env, model, vpn, mode=0, matrix_id="M-FILL-REPLACE")

    # Same-way concurrent read: consecutive second write lands on first way.
    await reset_both(env, model)
    vpn_a = page_vpn(0x3C0)
    vpn_b = page_vpn(0x3C1)
    await drive(env, model, write=page_write(vpn_a, mode=0, level=3))
    await drive(
        env, model,
        write=page_write(vpn_b, mode=0, level=3),
        read=read_req(vpn_a, 0),
        matrix_id="M-FILL-REPLACE",
    )
    await read_check(env, model, vpn_b, mode=0, matrix_id="M-FILL-REPLACE")
    await read_check(env, model, vpn_a, mode=0, matrix_id="M-FILL-REPLACE")

    # Different-way concurrent read: spaced write selects another way.
    await reset_both(env, model)
    vpn_c = page_vpn(0x3C2)
    vpn_d = page_vpn(0x3C3)
    await spaced_write(env, model, page_write(vpn_c, mode=0, level=3))
    await drive(
        env, model,
        write=page_write(vpn_d, mode=0, level=3),
        read=read_req(vpn_c, 0),
        matrix_id="M-FILL-REPLACE",
    )
    await read_check(env, model, vpn_d, mode=0, matrix_id="M-FILL-REPLACE")

    # Clean spaced fill visits all 48 ways without interleaved hit touches.
    # The 48-leaf tree alternates its 32-leaf and 16-leaf subtrees, so a full
    # round needs up to 64 writes before every way has been selected once.
    await reset_both(env, model)
    all_pages = []
    for i in range(128):
        vpn = page_vpn(
            0x600 + i, seg1=0x10 + (i & 7), seg2=0x20 + (i & 7)
        )
        all_pages.append(vpn)
        await drive(env, model, write=page_write(vpn, mode=0, level=3))
        await drive(env, model)  # apply write touch
        if all(model.valid):
            break
    assert all(model.valid)
    for vpn in all_pages:
        await read_check(env, model, vpn, mode=0, matrix_id="M-FILL-REPLACE")

    tag_to_vpn = {vpn >> 3: vpn for vpn in all_pages}

    # Full table replacement with no concurrent read.
    extra_none = page_vpn(0x650, seg1=0x41, seg2=0x42)
    await drive(env, model, write=page_write(extra_none, mode=0, level=3))
    await read_check(env, model, extra_none, mode=0, matrix_id="M-FILL-REPLACE")
    tag_to_vpn[extra_none >> 3] = extra_none

    # Full table replacement with same-way concurrent read.
    sel_way = model.tree.select()
    sel_entry = model.entries[sel_way]
    assert sel_entry is not None and model.valid[sel_way]
    same_vpn = tag_to_vpn[sel_entry.tag]
    extra_same = page_vpn(0x651, seg1=0x43, seg2=0x44)
    await drive(
        env, model,
        write=page_write(extra_same, mode=0, level=3),
        read=read_req(same_vpn, 0),
        matrix_id="M-FILL-REPLACE",
    )
    await read_check(env, model, extra_same, mode=0, matrix_id="M-FILL-REPLACE")
    await read_check(env, model, same_vpn, mode=0, matrix_id="M-FILL-REPLACE")
    tag_to_vpn[extra_same >> 3] = extra_same

    # Full table replacement with other-way concurrent read.
    sel_way2 = model.tree.select()
    other_vpn = None
    for way in range(48):
        if way == sel_way2 or not model.valid[way]:
            continue
        entry = model.entries[way]
        if entry is not None and entry.tag in tag_to_vpn:
            other_vpn = tag_to_vpn[entry.tag]
            break
    assert other_vpn is not None
    extra_other = page_vpn(0x652, seg1=0x45, seg2=0x46)
    await drive(
        env, model,
        write=page_write(extra_other, mode=0, level=3),
        read=read_req(other_vpn, 0),
        matrix_id="M-FILL-REPLACE",
    )
    await read_check(env, model, extra_other, mode=0, matrix_id="M-FILL-REPLACE")
    await read_check(env, model, other_vpn, mode=0, matrix_id="M-FILL-REPLACE")
    tag_to_vpn[extra_other >> 3] = extra_other

    # Spaced write selecting an occupied way -> spaced x same_way.
    await reset_both(env, model)
    sp0 = page_vpn(0x660, seg1=0x51, seg2=0x52)
    sp_pages = [sp0]
    await spaced_write(env, model, page_write(sp0, mode=0, level=3))
    found_seq = None
    for step in range(40):
        way_map = {}
        for vpn in sp_pages:
            tag = vpn >> 3
            for way in range(48):
                entry = model.entries[way]
                if model.valid[way] and entry is not None and entry.tag == tag:
                    way_map[vpn] = way
                    break
        sel = model.tree.select()
        if model.valid[sel] and not all(model.valid):
            found_seq = []
            break
        from itertools import product
        candidate = None
        for length in (1, 2, 3):
            for seq in product(sp_pages, repeat=length):
                tree = model.tree.clone()
                for vpn in seq:
                    tree.touch(way_map[vpn])
                if model.valid[tree.select()] and not all(model.valid):
                    candidate = seq
                    break
            if candidate is not None:
                break
        if candidate is not None:
            for vpn in candidate:
                await read_check(env, model, vpn, mode=0, matrix_id="M-FILL-REPLACE")
                await drive(env, model)  # apply hit touch
            found_seq = list(candidate)
            break
        if all(model.valid):
            break
        new_vpn = page_vpn(0x661 + step, seg1=0x53 + step, seg2=0x54 + step)
        sp_pages.append(new_vpn)
        await spaced_write(env, model, page_write(new_vpn, mode=0, level=3))
    assert found_seq is not None
    sel_sp = model.tree.select()
    same_sp_vpn = None
    for vpn in sp_pages:
        tag = vpn >> 3
        entry = model.entries[sel_sp]
        if model.valid[sel_sp] and entry is not None and entry.tag == tag:
            same_sp_vpn = vpn
            break
    assert same_sp_vpn is not None
    sp_new = page_vpn(0x690, seg1=0x5A, seg2=0x5B)
    await drive(
        env, model,
        write=page_write(sp_new, mode=0, level=3),
        read=read_req(same_sp_vpn, 0),
        matrix_id="M-FILL-REPLACE",
    )
    await read_check(env, model, sp_new, mode=0, matrix_id="M-FILL-REPLACE")
    await read_check(env, model, same_sp_vpn, mode=0, matrix_id="M-FILL-REPLACE")

    # Consecutive write with other-way concurrent read.
    await reset_both(env, model)
    cr0 = page_vpn(0x6A0, seg1=0x61, seg2=0x62)
    cr1 = page_vpn(0x6A1, seg1=0x63, seg2=0x64)
    cr2 = page_vpn(0x6A2, seg1=0x65, seg2=0x66)
    await spaced_write(env, model, page_write(cr0, mode=0, level=3))
    await drive(env, model, write=page_write(cr1, mode=0, level=3))
    await drive(
        env, model,
        write=page_write(cr2, mode=0, level=3),
        read=read_req(cr0, 0),
        matrix_id="M-FILL-REPLACE",
    )
    await read_check(env, model, cr2, mode=0, matrix_id="M-FILL-REPLACE")
    await _finish(env)


# ---------------------------------------------------------------------------
# S-FILL-SAME-CYCLE / M-FILL-SAMECYCLE
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-FILL-SAME-CYCLE")
async def test_fill_same_cycle(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()

    # Same-way write masks old value and does not bypass new value.
    await reset_both(env, model)
    vpn_a = page_vpn(0x3D0)
    vpn_b = page_vpn(0x3D1)
    await drive(env, model, write=page_write(vpn_a, mode=0, level=3))
    await drive(
        env, model,
        write=page_write(vpn_b, mode=0, level=3),
        read=read_req(vpn_a, 0),
        matrix_id="M-FILL-SAMECYCLE",
    )
    await read_check(env, model, vpn_b, mode=0, matrix_id="M-FILL-SAMECYCLE")
    await read_check(env, model, vpn_a, mode=0, matrix_id="M-FILL-SAMECYCLE")

    # Different-way write leaves another way hit-able.
    await reset_both(env, model)
    vpn_c = page_vpn(0x3D2)
    vpn_d = page_vpn(0x3D3)
    await spaced_write(env, model, page_write(vpn_c, mode=0, level=3))
    await drive(
        env, model,
        write=page_write(vpn_d, mode=0, level=3),
        read=read_req(vpn_c, 0),
        matrix_id="M-FILL-SAMECYCLE",
    )
    await read_check(env, model, vpn_d, mode=0, matrix_id="M-FILL-SAMECYCLE")
    await read_check(env, model, vpn_c, mode=0, matrix_id="M-FILL-SAMECYCLE")

    # Delayed write touch: third write selects the updated tree way.
    await reset_both(env, model)
    vpn_e = page_vpn(0x3D4)
    vpn_f = page_vpn(0x3D5)
    vpn_g = page_vpn(0x3D6)
    await drive(env, model, write=page_write(vpn_e, mode=0, level=3))
    await drive(env, model, write=page_write(vpn_f, mode=0, level=3))
    await drive(env, model, write=page_write(vpn_g, mode=0, level=3))
    await drive(env, model)
    for vpn in (vpn_e, vpn_f, vpn_g):
        await read_check(env, model, vpn, mode=0, matrix_id="M-FILL-SAMECYCLE")
    await _finish(env)


# ---------------------------------------------------------------------------
# S-FILL-PAIR / M-FILL-PAIR
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-FILL-PAIR")
async def test_fill_pair(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()
    await reset_both(env, model)
    vpn_a = page_vpn(0x3E0)
    vpn_b = page_vpn(0x3E1)
    # Two consecutive writes after silent reset reuse the same way.
    await drive(env, model, write=page_write(vpn_a, mode=0, level=3))
    await drive(env, model, write=page_write(vpn_b, mode=0, level=3))
    await read_check(env, model, vpn_a, mode=0, matrix_id="M-FILL-PAIR")
    await read_check(env, model, vpn_b, mode=0, matrix_id="M-FILL-PAIR")
    await _finish(env)


# ---------------------------------------------------------------------------
# S-TREE-SELECT / M-TREE-SURVIVE
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-TREE-SELECT")
async def test_tree_select(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()

    # Round 1: consecutive writes reuse a way.
    await reset_both(env, model)
    c0, c1 = page_vpn(0x3F0), page_vpn(0x3F1)
    await drive(env, model, write=page_write(c0, mode=0, level=3))
    await drive(env, model, write=page_write(c1, mode=0, level=3))
    await drive(env, model)
    for vpn in (c0, c1):
        await read_check(env, model, vpn, mode=0, matrix_id="M-TREE-SURVIVE")

    # Round 2: spaced writes select distinct ways.
    await reset_both(env, model)
    s_pages = [page_vpn(0x3F2 + i) for i in range(3)]
    for vpn in s_pages:
        await spaced_write(env, model, page_write(vpn, mode=0, level=3))
    for vpn in s_pages:
        await read_check(env, model, vpn, mode=0, matrix_id="M-TREE-SURVIVE")

    # Round 3: hit touch steers the next refill.
    await reset_both(env, model)
    h0, h1, h2 = page_vpn(0x3F6), page_vpn(0x3F7), page_vpn(0x3F8)
    await spaced_write(env, model, page_write(h0, mode=0, level=3))
    await read_check(env, model, h0, mode=0, matrix_id="M-TREE-SURVIVE")
    await drive(env, model)  # apply hit touch
    await drive(env, model, write=page_write(h1, mode=0, level=3))
    await drive(env, model)
    await read_check(env, model, h1, mode=0, matrix_id="M-TREE-SURVIVE")
    await drive(env, model)
    await drive(env, model, write=page_write(h2, mode=0, level=3))
    await drive(env, model)
    for vpn in (h0, h1, h2):
        await read_check(env, model, vpn, mode=0, matrix_id="M-TREE-SURVIVE")

    # Round 4: same-edge hit touch and write touch; write touch has priority.
    await reset_both(env, model)
    w0, w1, w2, w3 = (
        page_vpn(0x3FA), page_vpn(0x3FB), page_vpn(0x3FC), page_vpn(0x3FD)
    )
    await spaced_write(env, model, page_write(w0, mode=0, level=3))
    await spaced_write(env, model, page_write(w1, mode=0, level=3))
    await drive(
        env, model,
        write=page_write(w2, mode=0, level=3),
        read=read_req(w1, 0),
        matrix_id="M-TREE-SURVIVE",
    )
    await drive(env, model)
    await drive(env, model, write=page_write(w3, mode=0, level=3))
    await drive(env, model)
    for vpn in (w0, w1, w2, w3):
        await read_check(env, model, vpn, mode=0, matrix_id="M-TREE-SURVIVE")
    await _finish(env)


# ---------------------------------------------------------------------------
# S-REJECT-DUP / M-REJECT-DUP, M-REJECT-NOCONFLICT
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-REJECT-DUP")
async def test_reject_dup(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()

    # Duplicate entries plus an unrelated entry; conflict, parallel read, clear.
    await reset_both(env, model)
    dup = page_vpn(0x400, seg1=0x01, seg2=0x02)
    other = page_vpn(0x401, seg1=0x03, seg2=0x04)
    w_dup = page_write(dup, mode=0, level=3, s1_ppn=0x11000000)
    w_dup2 = page_write(dup, mode=0, level=3, s1_ppn=0x12000000)
    await spaced_write(env, model, w_dup)
    await spaced_write(env, model, w_dup2)
    await spaced_write(env, model, page_write(other, mode=0, level=3))
    await read_check(env, model, dup, mode=0, matrix_id="M-REJECT-DUP")
    # Parallel new read of unrelated page on the response closing edge.
    await read_check(env, model, other, mode=0, matrix_id="M-REJECT-DUP")
    # Duplicate candidates were cleared; re-query does not reproduce.
    await read_check(env, model, dup, mode=0, matrix_id="M-REJECT-DUP")
    await read_check(env, model, other, mode=0, matrix_id="M-REJECT-DUP")

    # Parallel new read of the same duplicated page saves the conflict mask.
    await reset_both(env, model)
    await spaced_write(env, model, page_write(dup, mode=0, level=3))
    await spaced_write(env, model, page_write(dup, mode=0, level=3))
    await read_check(env, model, dup, mode=0, matrix_id="M-REJECT-DUP")
    await read_check(env, model, dup, mode=0, matrix_id="M-REJECT-DUP")
    await read_check(env, model, dup, mode=0, matrix_id="M-REJECT-DUP")

    # Single faulty entry is rejected without a conflict.
    await reset_both(env, model)
    fault = page_vpn(0x402)
    await spaced_write(
        env, model,
        page_write(fault, mode=0, level=3, s1_pf=1, from_hw_prefetch=1),
    )
    await read_check(env, model, fault, mode=0, matrix_id="M-REJECT-NOCONFLICT")
    await read_check(env, model, fault, mode=0, matrix_id="M-REJECT-NOCONFLICT")

    # No valid read does not report a new conflict on an idle beat.
    await reset_both(env, model)
    await spaced_write(env, model, page_write(dup, mode=0, level=3))
    await spaced_write(env, model, page_write(dup, mode=0, level=3))
    await read_check(env, model, dup, mode=0, matrix_id="M-REJECT-DUP")
    rec_idle, exp_idle = await drive(env, model)
    assert rec_idle.read.valid == 0
    env.check_response(
        "M-REJECT-NOCONFLICT",
        expected={"multiHit": 0},
        actual={"multiHit": rec_idle.outputs["multiHit"]},
    )
    await read_check(env, model, dup, mode=0, matrix_id="M-REJECT-DUP")
    await _finish(env)


# ---------------------------------------------------------------------------
# S-REJECT-PF-CLEAR / M-REJECT-PF, M-REJECT-AF
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-REJECT-PF-CLEAR")
async def test_reject_pf_clear(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()

    for mode in range(4):
        for prefetch in (0, 1):
            for refresh in (0, 1):
                for source in ("pf", "af"):
                    await reset_both(env, model)
                    vpn = page_vpn(0x410, seg1=0x01, seg2=0x02)
                    use_s1 = mode in (0, 1)
                    s1_pf = 1 if (source == "pf" and use_s1) else 0
                    s2_gpf = 1 if (source == "pf" and not use_s1) else 0
                    s1_af = 1 if (source == "af" and use_s1) else 0
                    s2_gaf = 1 if (source == "af" and not use_s1) else 0
                    c = ctx(pfRefresh_enable=refresh)
                    await drive(
                        env, model,
                        write=page_write(
                            vpn, mode=mode, level=3,
                            s1_pf=s1_pf, s1_af=s1_af,
                            s2_gpf=s2_gpf, s2_gaf=s2_gaf,
                            from_hw_prefetch=prefetch,
                        ),
                        context=c,
                    )
                    m = "M-REJECT-PF" if source == "pf" else "M-REJECT-AF"
                    await read_check(
                        env, model, vpn, mode=mode, context=c,
                        matrix_id=m, full=(source == "pf"),
                    )
                    # Independent clear without a read.
                    await drive(env, model, context=c, pf_clear=1)
                    await read_check(
                        env, model, vpn, mode=mode, context=c,
                        matrix_id=m, full=(source == "pf"),
                    )

    # Same-way write exempts ordinary fault clearing on the clear edge.
    await reset_both(env, model)
    c = ctx(pfRefresh_enable=1)
    fault_vpn = page_vpn(0x420, seg1=0x11, seg2=0x12)
    new_vpn = page_vpn(0x421, seg1=0x13, seg2=0x14)
    await drive(
        env, model,
        write=page_write(
            fault_vpn, mode=0, level=3,
            s1_pf=1, from_hw_prefetch=0,
        ),
        context=c,
    )
    await drive(
        env, model,
        write=page_write(new_vpn, mode=0, level=3),
        context=c,
        pf_clear=1,
    )
    await read_check(
        env, model, new_vpn, mode=0, context=c,
        matrix_id="M-REJECT-AF", full=True,
    )
    await read_check(
        env, model, fault_vpn, mode=0, context=c,
        matrix_id="M-REJECT-PF",
    )

    # No-fault hardware-prefetch entry is retained (no_fault x hw_prefetch).
    await reset_both(env, model)
    c = ctx(pfRefresh_enable=0)
    nf_vpn = page_vpn(0x430, seg1=0x21, seg2=0x22)
    await drive(
        env, model,
        write=page_write(
            nf_vpn, mode=0, level=3, from_hw_prefetch=1,
        ),
        context=c,
    )
    await read_check(
        env, model, nf_vpn, mode=0, context=c,
        matrix_id="M-REJECT-AF", full=True,
    )
    await _finish(env)


# ---------------------------------------------------------------------------
# S-FENCE-TYPES / M-FENCE-TYPE, M-FENCE-EDGE
# ---------------------------------------------------------------------------
async def _setup_fence_entries(env, model):
    """Build six entries spanning modes, identities, global bits and tags."""
    descs = [
        dict(vpn=page_vpn(0x500, seg1=0x01, seg2=0x01), mode=0,
             asid=0x10, vmid=0x20, perm_g=0),
        dict(vpn=page_vpn(0x501, seg1=0x02, seg2=0x02), mode=1,
             asid=0x11, vmid=0x21, perm_g=0),
        dict(vpn=page_vpn(0x502, seg1=0x03, seg2=0x03), mode=2,
             asid=0x12, vmid=0x22, perm_g=0),
        dict(vpn=page_vpn(0x503, seg1=0x04, seg2=0x04), mode=3,
             asid=0x13, vmid=0x23, perm_g=1),
        dict(vpn=page_vpn(0x504, seg1=0x05, seg2=0x05), mode=0,
             asid=0x14, vmid=0x21, perm_g=1),
        dict(vpn=page_vpn(0x505, seg1=0x06, seg2=0x06), mode=1,
             asid=0x15, vmid=0x21, perm_g=1),
    ]
    for d in descs:
        await spaced_write(
            env, model,
            page_write(
                d["vpn"], mode=d["mode"], level=3,
                asid=d["asid"], vmid=d["vmid"], perm_g=d["perm_g"],
            ),
        )
    return descs


async def _probe_fence_entries(env, model, descs, matrix_id):
    for d in descs:
        c = matching_context(
            mode=d["mode"], asid=d["asid"], vmid=d["vmid"],
            perm_g=d["perm_g"],
        )
        await read_check(
            env, model, d["vpn"], mode=d["mode"], context=c,
            matrix_id=matrix_id,
        )


@pytest.mark.scenario("S-FENCE-TYPES")
async def test_fence_types(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()

    # HG rs2=1 clears non-zero modes; same-edge read sees old set.
    await reset_both(env, model)
    descs = await _setup_fence_entries(env, model)
    c = ctx(hgatp_vmid=0x21, satp_asid=0x11)
    await drive(
        env, model,
        read=read_req(descs[1]["vpn"], 1),
        fence_req=fence(rs2=1, hg=1, addr=0x123),
        context=c,
        matrix_id="M-FENCE-EDGE",
    )
    await _probe_fence_entries(env, model, descs, "M-FENCE-TYPE")

    # HG rs2=0 clears non-zero modes whose VMID matches id; mode 0 stays.
    await reset_both(env, model)
    descs = await _setup_fence_entries(env, model)
    await drive(
        env, model,
        fence_req=fence(rs2=0, hg=1, id=0x22, addr=0x123),
        context=ctx(),
    )
    await _probe_fence_entries(env, model, descs, "M-FENCE-TYPE")

    # HV rs2=1 clears current-VMID non-zero modes; same-edge read old set.
    await reset_both(env, model)
    descs = await _setup_fence_entries(env, model)
    c = ctx(hgatp_vmid=0x21)
    await drive(
        env, model,
        read=read_req(descs[1]["vpn"], 1),
        fence_req=fence(rs2=1, hv=1),
        context=c,
        matrix_id="M-FENCE-EDGE",
    )
    await _probe_fence_entries(env, model, descs, "M-FENCE-TYPE")

    # HV rs2=0 additionally requires non-global and matching ASID.
    await reset_both(env, model)
    descs = await _setup_fence_entries(env, model)
    await drive(
        env, model,
        fence_req=fence(rs2=0, hv=1, id=0x11),
        context=ctx(hgatp_vmid=0x21),
    )
    await _probe_fence_entries(env, model, descs, "M-FENCE-TYPE")

    # Normal fence address ignored by rs1 -> clears mode 0 entries.
    await reset_both(env, model)
    descs = await _setup_fence_entries(env, model)
    await drive(
        env, model,
        fence_req=fence(rs1=1, rs2=1, addr=0x3FFFF),
        context=ctx(),
    )
    await _probe_fence_entries(env, model, descs, "M-FENCE-TYPE")

    # Normal fence address ignored by priv_fenceVirt -> current VMID non-zero.
    await reset_both(env, model)
    descs = await _setup_fence_entries(env, model)
    await drive(
        env, model,
        fence_req=fence(rs1=0, rs2=1),
        context=ctx(priv_fenceVirt=1, hgatp_vmid=0x21),
    )
    await _probe_fence_entries(env, model, descs, "M-FENCE-TYPE")

    # Normal fence address ignored by BME & ~CMODE -> clears mode 0 entries.
    await reset_both(env, model)
    descs = await _setup_fence_entries(env, model)
    await drive(
        env, model,
        fence_req=fence(rs1=0, rs2=1),
        context=ctx(mbmc_BME=1, mbmc_CMODE=0),
    )
    await _probe_fence_entries(env, model, descs, "M-FENCE-TYPE")

    # Normal fence address branch clears a matching non-zero mode entry too.
    await reset_both(env, model)
    descs = await _setup_fence_entries(env, model)
    target = descs[1]
    addr = target["vpn"] << 12
    await drive(
        env, model,
        fence_req=fence(rs1=0, rs2=1, addr=addr),
        context=ctx(priv_fenceVirt=0, mbmc_BME=0, mbmc_CMODE=0),
    )
    await _probe_fence_entries(env, model, descs, "M-FENCE-TYPE")

    # Normal fence rs2=0 address branch limits to non-global and matching ASID.
    await reset_both(env, model)
    e_nonglobal = page_vpn(0x510, seg1=0x07, seg2=0x07)
    e_global = page_vpn(0x510, seg1=0x07, seg2=0x07)
    await spaced_write(
        env, model,
        page_write(e_nonglobal, mode=0, level=3, asid=0x10, perm_g=0),
    )
    await spaced_write(
        env, model,
        page_write(e_global, mode=0, level=3, asid=0x14, perm_g=1),
    )
    await drive(
        env, model,
        fence_req=fence(rs1=0, rs2=0, id=0x10, addr=e_nonglobal << 12),
        context=ctx(),
    )
    # Global entry with same tag remains the only matching entry.
    await read_check(
        env, model, e_global, mode=0,
        context=ctx(satp_asid=0x99), matrix_id="M-FENCE-TYPE",
    )

    # Normal fence on same edge as a read and write: old-set read + surviving write.
    await reset_both(env, model)
    descs = await _setup_fence_entries(env, model)
    w_new = page_vpn(0x520, seg1=0x08, seg2=0x08)
    await drive(
        env, model,
        read=read_req(descs[0]["vpn"], 0),
        write=page_write(w_new, mode=0, level=3),
        fence_req=fence(rs1=1, rs2=1),
        context=ctx(),
        matrix_id="M-FENCE-EDGE",
    )
    await read_check(
        env, model, w_new, mode=0, context=ctx(),
        matrix_id="M-FENCE-TYPE",
    )
    await _finish(env)


@pytest.mark.scenario("S-FENCE-TYPES")
async def test_fence_static_candidate_controls(uca_wrapper_env):
    """Distinguishing controls for S-FENCE-ADDR-1 and S-FENCE-MODE2-ASID-1."""
    env = uca_wrapper_env
    model = TlbReferenceModel()

    # S-FENCE-ADDR-1: fenceVirt=1 ignore-address branch selects current-VMID
    # non-zero modes, so mode 1 is cleared regardless of zero-level pteidx=0;
    # mode 0 is not selected by the virtual branch.
    await reset_both(env, model)
    vpn_m1 = page_vpn(0x560, seg1=0x21, seg2=0x22)
    vpn_m0 = page_vpn(0x561, seg1=0x23, seg2=0x24)
    await spaced_write(
        env, model,
        page_write(
            vpn_m1, mode=1, level=0, n=0, asid=0x11, vmid=0x21,
            valididx=0xFF, pteidx=0x00,
        ),
    )
    await spaced_write(
        env, model,
        page_write(
            vpn_m0, mode=0, level=0, n=0, asid=0x10, vmid=0x21,
            valididx=0xFF, pteidx=0x00,
        ),
    )
    await drive(
        env, model,
        fence_req=fence(rs1=0, rs2=1),
        context=ctx(priv_fenceVirt=1, hgatp_vmid=0x21),
    )
    await read_check(
        env, model, vpn_m1, mode=1,
        context=matching_context(mode=1, asid=0x11, vmid=0x21),
        matrix_id="M-FENCE-TYPE",
    )
    await read_check(
        env, model, vpn_m0, mode=0,
        context=matching_context(mode=0, asid=0x10, vmid=0x21),
        matrix_id="M-FENCE-TYPE",
    )

    # S-FENCE-ADDR-1: fenceVirt=0 address branch compares tag and sector only,
    # clearing matching mode 2/3 zero-level entries even when live VMID differs.
    await reset_both(env, model)
    vpn_m2 = page_vpn(0x562, seg1=0x25, seg2=0x26)
    await spaced_write(
        env, model,
        page_write(
            vpn_m2, mode=2, level=0, n=0, asid=0x12, vmid=0x55,
            s2_level=0, s2_n=0,
        ),
    )
    await drive(
        env, model,
        fence_req=fence(rs1=0, rs2=1, addr=vpn_m2 << 12),
        context=ctx(hgatp_vmid=0x21),
    )
    await read_check(
        env, model, vpn_m2, mode=2,
        context=matching_context(mode=2, asid=0x12, vmid=0x55),
        matrix_id="M-FENCE-TYPE",
    )

    await reset_both(env, model)
    vpn_m3 = page_vpn(0x563, seg1=0x27, seg2=0x28)
    await spaced_write(
        env, model,
        page_write(
            vpn_m3, mode=3, level=0, n=0, asid=0x13, vmid=0x66,
            s2_level=0, s2_n=0, pteidx=0xFF,
        ),
    )
    await drive(
        env, model,
        fence_req=fence(rs1=0, rs2=1, addr=vpn_m3 << 12),
        context=ctx(hgatp_vmid=0x21),
    )
    await read_check(
        env, model, vpn_m3, mode=3,
        context=matching_context(mode=3, asid=0x13, vmid=0x66),
        matrix_id="M-FENCE-TYPE",
    )

    # S-FENCE-MODE2-ASID-1: rs2=0 normal address fence requires non-global and
    # ASID equal to id for mode 2 as for other modes; mismatched ASID survives,
    # matched ASID is cleared, and rs2=1 clears without the ASID filter.
    await reset_both(env, model)
    vpn_surv = page_vpn(0x564, seg1=0x29, seg2=0x2A)
    await spaced_write(
        env, model,
        page_write(vpn_surv, mode=2, level=3, asid=0x12, vmid=0x22,
                   perm_g=0),
    )
    await drive(
        env, model,
        fence_req=fence(rs1=0, rs2=0, id=0x10, addr=vpn_surv << 12),
        context=ctx(hgatp_vmid=0x22),
    )
    await read_check(
        env, model, vpn_surv, mode=2,
        context=matching_context(mode=2, asid=0x12, vmid=0x22),
        matrix_id="M-FENCE-TYPE",
    )

    await reset_both(env, model)
    vpn_clr = page_vpn(0x565, seg1=0x2B, seg2=0x2C)
    await spaced_write(
        env, model,
        page_write(vpn_clr, mode=2, level=3, asid=0x10, vmid=0x22,
                   perm_g=0),
    )
    await drive(
        env, model,
        fence_req=fence(rs1=0, rs2=0, id=0x10, addr=vpn_clr << 12),
        context=ctx(hgatp_vmid=0x22),
    )
    await read_check(
        env, model, vpn_clr, mode=2,
        context=matching_context(mode=2, asid=0x10, vmid=0x22),
        matrix_id="M-FENCE-TYPE",
    )

    await reset_both(env, model)
    vpn_rs2 = page_vpn(0x566, seg1=0x2D, seg2=0x2E)
    await spaced_write(
        env, model,
        page_write(vpn_rs2, mode=2, level=3, asid=0x12, vmid=0x22,
                   perm_g=0),
    )
    await drive(
        env, model,
        fence_req=fence(rs1=0, rs2=1, addr=vpn_rs2 << 12),
        context=ctx(hgatp_vmid=0x22),
    )
    await read_check(
        env, model, vpn_rs2, mode=2,
        context=matching_context(mode=2, asid=0x12, vmid=0x22),
        matrix_id="M-FENCE-TYPE",
    )
    await _finish(env)


# ---------------------------------------------------------------------------
# S-FENCE-RESET / M-FENCE-RESET
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-FENCE-RESET")
async def test_fence_reset(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()
    await reset_both(env, model)
    old_vpn = page_vpn(0x530, seg1=0x11, seg2=0x11)
    new_vpn = page_vpn(0x531, seg1=0x12, seg2=0x12)
    await spaced_write(env, model, page_write(old_vpn, mode=0, level=3))
    await read_check(env, model, old_vpn, mode=0, matrix_id="M-FENCE-RESET")

    # Asynchronous reset over a silent rising edge; outputs during reset ignored.
    records = await env.reset(cycles=2, context=ctx())
    for rec in records:
        model.step(
            read=None, write=None, fence=None,
            context=ctx(), pf_clear=0, reset=rec.reset,
        )
        assert rec.read.valid == 0 and rec.write["valid"] == 0
        assert rec.fence.valid == 0 and rec.pf_clear == 0

    # After silent release: old page misses, new fill is queryable.
    await read_check(env, model, old_vpn, mode=0, matrix_id="M-FENCE-RESET")
    await drive(env, model, write=page_write(new_vpn, mode=0, level=3))
    await read_check(env, model, new_vpn, mode=0, matrix_id="M-FENCE-RESET")
    await _finish(env)


# ---------------------------------------------------------------------------
# S-FENCE-COMBINED / M-FENCE-COMBINED
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-FENCE-COMBINED")
async def test_fence_combined(uca_wrapper_env):
    env = uca_wrapper_env
    model = TlbReferenceModel()

    # Fence + write selecting an invalid way: invalid way stays a miss.
    await reset_both(env, model)
    vpn_w = page_vpn(0x540, seg1=0x01, seg2=0x01)
    await drive(
        env, model,
        write=page_write(vpn_w, mode=0, level=3),
        fence_req=fence(rs1=1, rs2=1),
        context=ctx(),
    )
    await read_check(env, model, vpn_w, mode=0, matrix_id="M-FENCE-COMBINED")

    # Fence + write selecting a valid way not cleared by the fence: new content.
    await reset_both(env, model)
    vpn_a = page_vpn(0x541, seg1=0x02, seg2=0x02)
    vpn_b = page_vpn(0x542, seg1=0x03, seg2=0x03)
    await drive(
        env, model,
        write=page_write(vpn_a, mode=0, level=3),
    )
    await drive(
        env, model,
        write=page_write(vpn_b, mode=0, level=3),
        fence_req=fence(rs2=1, hg=1),
        context=ctx(),
    )
    await read_check(env, model, vpn_b, mode=0, matrix_id="M-FENCE-COMBINED")
    await read_check(env, model, vpn_a, mode=0, matrix_id="M-FENCE-COMBINED")

    # Fence clearing the valid way on the same edge as write: stays invalid.
    await reset_both(env, model)
    vpn_c = page_vpn(0x543, seg1=0x04, seg2=0x04)
    vpn_d = page_vpn(0x544, seg1=0x05, seg2=0x05)
    await drive(
        env, model,
        write=page_write(vpn_c, mode=0, level=3),
    )
    await drive(
        env, model,
        write=page_write(vpn_d, mode=0, level=3),
        fence_req=fence(rs1=1, rs2=1),
        context=ctx(),
    )
    await read_check(env, model, vpn_d, mode=0, matrix_id="M-FENCE-COMBINED")

    # Fault clear on same edge as same-way write is exempt by the write.
    await reset_both(env, model)
    c = ctx(pfRefresh_enable=1)
    vpn_f = page_vpn(0x545, seg1=0x06, seg2=0x06)
    vpn_n = page_vpn(0x546, seg1=0x07, seg2=0x07)
    await drive(
        env, model,
        write=page_write(
            vpn_f, mode=0, level=3,
            s1_pf=1, from_hw_prefetch=0,
        ),
        context=c,
    )
    await drive(
        env, model,
        write=page_write(vpn_n, mode=0, level=3),
        fence_req=fence(rs2=1, hg=1),
        context=c,
        pf_clear=1,
    )
    await read_check(
        env, model, vpn_n, mode=0, context=c,
        matrix_id="M-FENCE-COMBINED",
    )

    # HG/HV fence on same edge as a write selecting an invalid way with only
    # non-global survivors (written invalid way stays invalid).
    for hv_flag, hg_flag in ((0, 1), (1, 0)):
        await reset_both(env, model)
        vpn_i = page_vpn(0x547, seg1=0x08, seg2=0x09)
        await drive(
            env, model,
            write=page_write(vpn_i, mode=0, level=3),
            fence_req=fence(rs2=1, hg=hg_flag, hv=hv_flag),
            context=ctx(),
        )
        await read_check(
            env, model, vpn_i, mode=0, matrix_id="M-FENCE-COMBINED",
        )

    # HG/HV fence on same edge as a write selecting an invalid way with a
    # surviving global mode-0 entry on another way.
    for hv_flag, hg_flag in ((0, 1), (1, 0)):
        await reset_both(env, model)
        g_vpn = page_vpn(0x548, seg1=0x0A, seg2=0x0B)
        await spaced_write(
            env, model, page_write(g_vpn, mode=0, level=3, perm_g=1),
        )
        vpn_i2 = page_vpn(0x549, seg1=0x0C, seg2=0x0D)
        await drive(
            env, model,
            write=page_write(vpn_i2, mode=0, level=3),
            fence_req=fence(rs2=1, hg=hg_flag, hv=hv_flag),
            context=ctx(),
        )
        await read_check(
            env, model, g_vpn, mode=0, matrix_id="M-FENCE-COMBINED",
        )
        await read_check(
            env, model, vpn_i2, mode=0, matrix_id="M-FENCE-COMBINED",
        )

    # HG/HV fence on same edge as a write selecting a valid way with the new
    # global mode-0 entry surviving.
    for hv_flag, hg_flag in ((0, 1), (1, 0)):
        await reset_both(env, model)
        old_vpn = page_vpn(0x54A, seg1=0x0E, seg2=0x0F)
        new_vpn = page_vpn(0x54B, seg1=0x10, seg2=0x11)
        await drive(env, model, write=page_write(old_vpn, mode=0, level=3))
        await drive(
            env, model,
            write=page_write(new_vpn, mode=0, level=3, perm_g=1),
            fence_req=fence(rs2=1, hg=hg_flag, hv=hv_flag),
            context=ctx(),
        )
        await read_check(
            env, model, new_vpn, mode=0, matrix_id="M-FENCE-COMBINED",
        )
        await read_check(
            env, model, old_vpn, mode=0, matrix_id="M-FENCE-COMBINED",
        )

    # HV fence on same edge as a write selecting a valid way with only
    # non-global survivors.
    await reset_both(env, model)
    old_vpn = page_vpn(0x54C, seg1=0x12, seg2=0x13)
    new_vpn = page_vpn(0x54D, seg1=0x14, seg2=0x15)
    await drive(env, model, write=page_write(old_vpn, mode=0, level=3))
    await drive(
        env, model,
        write=page_write(new_vpn, mode=0, level=3),
        fence_req=fence(rs2=1, hv=1),
        context=ctx(),
    )
    await read_check(
        env, model, new_vpn, mode=0, matrix_id="M-FENCE-COMBINED",
    )

    # Normal fence on same edge as a write selecting a valid way with the new
    # global mode-0 entry surviving (old non-zero entry not cleared by rs1).
    await reset_both(env, model)
    old_vpn = page_vpn(0x54E, seg1=0x16, seg2=0x17)
    new_vpn = page_vpn(0x54F, seg1=0x18, seg2=0x19)
    await drive(
        env, model,
        write=page_write(old_vpn, mode=1, level=3, asid=0x10, vmid=0x20),
    )
    await drive(
        env, model,
        write=page_write(new_vpn, mode=0, level=3, perm_g=1),
        fence_req=fence(rs1=1, rs2=1),
        context=ctx(),
    )
    await read_check(
        env, model, new_vpn, mode=0, matrix_id="M-FENCE-COMBINED",
    )
    await _finish(env)
