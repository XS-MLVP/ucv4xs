"""Functional scenario cases for TLB_3 core translation, permissions and table.

Every case drives legal transactions through ``TLB3Env`` (no direct pin
writes), derives expected values from the independent model in ``tlb_ref``
and compares actual sampled fields through the ``ut_check`` matrix callback.
"""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions import Config, Fence, Pending, Query, Redirect
from suites.memblock.mmu.testbenches.dtlb_prefetch.tests.tlb_ref import (
    PA_MASK,
    auto_fill,
    check_dict,
    entry_perms_from_fill,
    expected_access,
    expected_paddr,
    expected_pbmt,
    page_vaddr,
    stage_config,
    stage_of,
    translation_enabled,
    vpn_of,
)


def _lane_query(lane: int, vaddr: int, prefetch: int = 0) -> Query:
    return Query(lane=lane, vaddr=vaddr, from_hw_prefetch=prefetch)


def _hit_expected(cfg, virt, fill, vaddr, stage, *, ppn, level=0):
    perms = entry_perms_from_fill(fill)
    access = expected_access(
        cfg,
        virt,
        s1=perms["s1"],
        s2=perms["s2"],
        s1_pf=perms["s1_pf"],
        s1_af=perms["s1_af"],
        s2_gpf=perms["s2_gpf"],
        s2_gaf=perms["s2_gaf"],
        s1_v=perms["s1_v"],
    )
    return {
        "valid": 1,
        "paddr": expected_paddr(vaddr, stage, ppn, level=level),
        "pbmt": expected_pbmt(stage, *fill.stage_pbmt),
        "miss": 0,
        **access,
    }


# ---------------------------------------------------------------------------
# S-PIPE-RESET: asynchronous cancellation and recovery
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-PIPE-RESET")
async def test_pipe_reset_async_cancel_and_recover(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    await env.reset(Config())
    q0 = _lane_query(0, 0x0000_0000_0012_3456)
    q2 = _lane_query(2, 0x0000_0000_0078_9ABC)
    snap = await env.step(queries=(q0, q2))
    assert snap.result(0).valid == 1 and snap.result(2).valid == 1

    probe = await env.async_reset_probe()
    for lane in (0, 1, 2):
        check_dict(
            ut_check,
            "M-PIPE-RESET-ASYNC",
            lane,
            probe,
            {"valid": 0, "protect_valid": 0, "walk_valid": 0},
        )

    await env.reset(Config())
    idle = await env.idle(1)
    for lane in (0, 1, 2):
        check_dict(
            ut_check,
            "M-PIPE-RESET-RECOVER",
            lane,
            idle,
            {"valid": 0, "protect_valid": 0, "walk_valid": 0},
        )

    new_queries = (
        _lane_query(0, 0x0000_0000_0000_1000),
        _lane_query(1, 0x0000_0000_0000_2FFC),
        _lane_query(2, 0x0000_0000_0000_3ABC),
    )
    recovered = await env.step(queries=new_queries)
    for query in new_queries:
        paddr = query.vaddr & PA_MASK
        check_dict(
            ut_check,
            "M-PIPE-RESET-RECOVER",
            query.lane,
            recovered,
            {
                "valid": 1,
                "paddr": paddr,
                "pbmt": 0,
                "miss": 0,
                "protect_valid": 1,
                "protect_addr": paddr,
                "protect_mode": 0,
                "walk_valid": 0,
            },
        )
    await env.finish(observe_cycles=2)


# ---------------------------------------------------------------------------
# S-CFG-DELAY: two-stage configuration and fence delay
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-CFG-DELAY")
async def test_cfg_field_delay_and_mode_response(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    await env.reset(Config())
    vaddr = 0x0000_0000_0040_0123
    q = Query(lane=0, vaddr=vaddr)

    # Change only satp_mode from 0 to 8: first edge after change still old.
    new_cfg = Config(io_csr_satp_mode=8)
    s1 = await env.step(queries=(q,), cfg=new_cfg)
    check_dict(
        ut_check,
        "M-CFG-FIELD-DELAY",
        0,
        s1,
        {
            "valid": 1,
            "paddr": vaddr & PA_MASK,
            "pbmt": 0,
            "miss": 0,
            "gpf_ld": 0,
            "pf_ld": 0,
            "af_ld": 0,
            "protect_mode": 0,
        },
    )
    q1 = Query(lane=1, vaddr=vaddr)
    s2 = await env.step(queries=(q1,), cfg=new_cfg)
    check_dict(
        ut_check,
        "M-CFG-FIELD-DELAY",
        1,
        s2,
        {"valid": 1, "miss": 1, "protect_mode": 0},
    )

    # Change only dmode from 0 to 1; pmpMode follows the delayed value.
    dmode_cfg = new_cfg.replace(io_csr_priv_dmode=1)
    s3 = await env.step(queries=(q,), cfg=dmode_cfg)
    check_dict(
        ut_check,
        "M-CFG-FIELD-DELAY",
        0,
        s3,
        {"protect_mode": 0, "miss": 1},
    )
    s4 = await env.step(queries=(q1,), cfg=dmode_cfg)
    check_dict(
        ut_check,
        "M-CFG-FIELD-DELAY",
        1,
        s4,
        {"protect_mode": 1, "miss": 1},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-CFG-DELAY")
async def test_cfg_mode_response_latched_virt_and_response_config(uca_dtlb_prefetch_env, ut_check):
    # Both vsatp and hgatp nonzero so a latched virt=1 selects stage 3.
    env = uca_dtlb_prefetch_env
    base = Config(
        io_csr_satp_mode=8,
        io_csr_vsatp_mode=8,
        io_csr_vsatp_asid=0x22,
        io_csr_hgatp_mode=8,
        io_csr_hgatp_vmid=0x33,
        io_csr_priv_dmode=0,
        io_csr_priv_virt=0,
    )
    await env.reset(base)
    changed = base.replace(io_csr_priv_virt=1, io_csr_priv_dmode=1)
    vaddr = 0x0000_0000_0050_0040
    q = Query(lane=0, vaddr=vaddr)

    # Edge A: still old delayed (dmode=0, virt=0).
    a = await env.step(queries=(q,), cfg=changed)
    check_dict(
        ut_check,
        "M-CFG-MODE-RESP",
        0,
        a,
        {"miss": 1, "protect_mode": 0, "walk_stage": 0},
    )
    # Edge A+1: request latches old virt=0 but response uses new delayed dmode=1.
    b = await env.step(queries=(q,), cfg=changed)
    check_dict(
        ut_check,
        "M-CFG-MODE-RESP",
        0,
        b,
        {"miss": 1, "protect_mode": 1, "walk_stage": 0},
    )
    # Edge A+2: request now latches new delayed virt=1 -> stage 3.
    c = await env.step(queries=(q,), cfg=changed)
    check_dict(
        ut_check,
        "M-CFG-MODE-RESP",
        0,
        c,
        {"miss": 1, "protect_mode": 1, "walk_stage": 3},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-CFG-DELAY")
async def test_cfg_fence_delay_write_gating(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    p0, p1, p2, p3 = 0x1000, 0x2000, 0x3000, 0x4000
    fence = Fence(
        io_sfence_valid=1,
        io_sfence_bits_rs1=0,
        io_sfence_bits_rs2=1,
        io_sfence_bits_addr=page_vaddr(p3, 0),
    )

    # Same-cycle fill as fence input: delayed fence still inactive -> write.
    await env.reset(cfg)
    v0 = page_vaddr(p0, 0x10)
    f0 = auto_fill(cfg, p0, 0, ppn=0x11111)
    await env.step(fill=f0, fence=fence)
    await env.idle(1)
    s0 = await env.step(queries=(Query(lane=0, vaddr=v0),))
    check_dict(
        ut_check,
        "M-CFG-FENCE-DELAY",
        0,
        s0,
        {"miss": 0, "paddr": expected_paddr(v0, 0, 0x11111), "pbmt": 0},
    )

    # One edge after fence input: delayed fence still inactive -> write.
    await env.reset(cfg)
    v1 = page_vaddr(p1, 0x20)
    f1 = auto_fill(cfg, p1, 0, ppn=0x22222)
    await env.step(fence=fence)
    await env.step(fill=f1)
    await env.idle(1)
    s1 = await env.step(queries=(Query(lane=1, vaddr=v1),))
    check_dict(
        ut_check,
        "M-CFG-FENCE-DELAY",
        1,
        s1,
        {"miss": 0, "paddr": expected_paddr(v1, 0, 0x22222), "pbmt": 0},
    )

    # Two edges after fence input: delayed fence active -> write blocked.
    await env.reset(cfg)
    v2 = page_vaddr(p2, 0x30)
    f2 = auto_fill(cfg, p2, 0, ppn=0x33333)
    await env.step(fence=fence)
    await env.idle(1)  # consumes A+1 while delayed fence output is still old
    await env.step(fill=f2)  # A+2: delayed fence active
    await env.idle(1)
    s2 = await env.step(queries=(Query(lane=2, vaddr=v2),))
    check_dict(ut_check, "M-CFG-FENCE-DELAY", 2, s2, {"miss": 1})
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-DATA-TRANSLATE: hit address, PBMT, stage code and bypass priority
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-DATA-TRANSLATE")
async def test_data_translate_stage0_stage1(uca_dtlb_prefetch_env, ut_check):
    # Stage 0 (bare) level 0 and level 1/2 address composition.
    env = uca_dtlb_prefetch_env
    cfg0 = stage_config(0, asid=0x1234)
    await env.reset(cfg0)
    v0 = page_vaddr(0x00100, 0xABC)
    ppn0 = 0x0123_4567
    f0 = auto_fill(cfg0, vpn_of(v0), 0, ppn=ppn0, s1_pbmt=1)
    await env.step(fill=f0)
    s0 = await env.step(queries=(Query(lane=0, vaddr=v0),))
    exp0 = _hit_expected(cfg0, 0, f0, v0, 0, ppn=ppn0)
    check_dict(ut_check, "M-DATA-HIT-PADDR", 0, s0, {"paddr": exp0["paddr"], "miss": 0})
    check_dict(ut_check, "M-DATA-HIT-PBMT", 0, s0, {"pbmt": 1})
    check_dict(ut_check, "M-DATA-HIT-STAGE", 0, s0, {"walk_stage": 0, "miss": 0})

    await env.reset(cfg0)
    v1 = page_vaddr(0x00200, 0x345)  # 2MB page with vpn[8:0]=0
    ppn1 = 0x1234 << 9  # aligned to 2MB
    f1 = auto_fill(cfg0, vpn_of(v1), 0, ppn=ppn1, level=1, s1_pbmt=2)
    await env.step(fill=f1)
    s1 = await env.step(queries=(Query(lane=1, vaddr=v1),))
    exp1 = _hit_expected(cfg0, 0, f1, v1, 0, ppn=ppn1, level=1)
    check_dict(ut_check, "M-DATA-HIT-PADDR", 1, s1, {"paddr": exp1["paddr"], "miss": 0})
    check_dict(ut_check, "M-DATA-HIT-PBMT", 1, s1, {"pbmt": 2})

    await env.reset(cfg0)
    v2 = page_vaddr(0x00400, 0x678)  # 1GB page with vpn[17:0]=0x400
    ppn2 = 0x12345 << 18  # aligned to 1GB
    f2 = auto_fill(cfg0, vpn_of(v2), 0, ppn=ppn2, level=2, s1_pbmt=0)
    await env.step(fill=f2)
    s2 = await env.step(queries=(Query(lane=2, vaddr=v2),))
    exp2 = _hit_expected(cfg0, 0, f2, v2, 0, ppn=ppn2, level=2)
    check_dict(ut_check, "M-DATA-HIT-PADDR", 2, s2, {"paddr": exp2["paddr"], "miss": 0})

    # Stage 1 (VS only): PBMT uses stage-1 entry, stage code 1.
    cfg1 = stage_config(1, vsatp_asid=0x2222, vmid=0x33)
    await env.reset(cfg1)
    v3 = page_vaddr(0x00300, 0x444)
    ppn3 = 0x0765_4321
    f3 = auto_fill(cfg1, vpn_of(v3), 1, ppn=ppn3, s1_pbmt=2)
    await env.step(fill=f3)
    s3 = await env.step(queries=(Query(lane=0, vaddr=v3),))
    exp3 = _hit_expected(cfg1, 1, f3, v3, 1, ppn=ppn3)
    check_dict(ut_check, "M-DATA-HIT-PADDR", 0, s3, {"paddr": exp3["paddr"], "miss": 0})
    check_dict(ut_check, "M-DATA-HIT-PBMT", 0, s3, {"pbmt": 2})
    check_dict(ut_check, "M-DATA-HIT-STAGE", 0, s3, {"walk_stage": 1})
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-DATA-TRANSLATE")
async def test_data_translate_stage2_stage3_and_bypass_priority(uca_dtlb_prefetch_env, ut_check):
    # Stage 2 (G only): PBMT uses stage-2 entry, address uses stage-2 PPN.
    env = uca_dtlb_prefetch_env
    cfg2 = stage_config(2, vmid=0x44)
    await env.reset(cfg2)
    v0 = page_vaddr(0x00500, 0x778)
    ppn0 = 0xA_BCDE_F012 & ((1 << 36) - 1)
    f0 = auto_fill(cfg2, vpn_of(v0), 2, ppn=ppn0, s1_pbmt=1, s2_pbmt=3)
    await env.step(fill=f0)
    s0 = await env.step(queries=(Query(lane=0, vaddr=v0),))
    exp0 = _hit_expected(cfg2, 1, f0, v0, 2, ppn=ppn0)
    check_dict(ut_check, "M-DATA-HIT-PADDR", 0, s0, {"paddr": exp0["paddr"], "miss": 0})
    check_dict(ut_check, "M-DATA-HIT-PBMT", 0, s0, {"pbmt": 3})
    check_dict(ut_check, "M-DATA-HIT-STAGE", 0, s0, {"walk_stage": 2})

    # Stage 3 (joint): stage-1 PBMT non-zero wins, otherwise stage-2.
    cfg3 = stage_config(3, vsatp_asid=0x5555, vmid=0x66)
    await env.reset(cfg3)
    va = page_vaddr(0x00600, 0x111)
    vpn_a = vpn_of(va)
    fa = auto_fill(cfg3, vpn_a, 3, ppn=0x111_222, s1_pbmt=1, s2_pbmt=2)
    vb = page_vaddr(0x00700, 0x222)
    vpn_b = vpn_of(vb)
    fb = auto_fill(cfg3, vpn_b, 3, ppn=0x333_444, s1_pbmt=0, s2_pbmt=2)
    await env.step(fill=fa)
    await env.idle(1)
    await env.step(fill=fb)
    await env.idle(1)
    sa = await env.step(queries=(Query(lane=0, vaddr=va),))
    expa = _hit_expected(cfg3, 1, fa, va, 3, ppn=0x111_222)
    check_dict(ut_check, "M-DATA-HIT-PADDR", 0, sa, {"paddr": expa["paddr"], "miss": 0})
    check_dict(ut_check, "M-DATA-HIT-PBMT", 0, sa, {"pbmt": 1})
    check_dict(ut_check, "M-DATA-HIT-STAGE", 0, sa, {"walk_stage": 3})
    sb = await env.step(queries=(Query(lane=1, vaddr=vb),))
    expb = _hit_expected(cfg3, 1, fb, vb, 3, ppn=0x333_444)
    check_dict(ut_check, "M-DATA-HIT-PADDR", 1, sb, {"paddr": expb["paddr"], "miss": 0})
    check_dict(ut_check, "M-DATA-HIT-PBMT", 1, sb, {"pbmt": 2})

    # Same-cycle matching fill overrides an existing table entry.
    cfg0 = stage_config(0, asid=0x77)
    await env.reset(cfg0)
    vb2 = page_vaddr(0x00900, 0xABC)
    pnew = page_vaddr(0x00900, 0xABC)  # same key for second fill
    old_ppn, new_ppn = 0x1111, 0x2222
    f_old = auto_fill(cfg0, vpn_of(vb2), 0, ppn=old_ppn, s1_pbmt=1)
    await env.step(fill=f_old)
    s_old = await env.step(queries=(Query(lane=0, vaddr=vb2),))
    check_dict(
        ut_check,
        "M-DATA-HIT-BYPASS-PRIO",
        0,
        s_old,
        {"paddr": expected_paddr(vb2, 0, old_ppn), "pbmt": 1, "miss": 0},
    )
    f_new = auto_fill(cfg0, vpn_of(vb2), 0, ppn=new_ppn, s1_pbmt=3)
    s_bypass = await env.step(queries=(Query(lane=0, vaddr=vb2),), fill=f_new)
    check_dict(
        ut_check,
        "M-DATA-HIT-BYPASS-PRIO",
        0,
        s_bypass,
        {"paddr": expected_paddr(vb2, 0, new_ppn), "pbmt": 3, "miss": 0},
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-DATA-PERM: read permission, exception priority and fault controls
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-DATA-PERM")
async def test_data_perm_af_pf_gpf(uca_dtlb_prefetch_env, ut_check):
    # AF has highest priority and suppresses PF/GPF.
    env = uca_dtlb_prefetch_env
    cfg0 = stage_config(0, asid=0x11)
    await env.reset(cfg0)
    v = page_vaddr(0x01000, 0x10)
    f_af = auto_fill(
        cfg0,
        vpn_of(v),
        0,
        ppn=0x100,
        s1_af=1,
        s1_perms={"a": 0, "r": 0, "x": 0},
    )
    await env.step(fill=f_af)
    s = await env.step(queries=(Query(lane=0, vaddr=v),))
    exp = expected_access(
        cfg0, 0, **{"s1": entry_perms_from_fill(f_af)["s1"], "s2": entry_perms_from_fill(f_af)["s2"], "s1_pf": 0, "s1_af": 1}
    )
    check_dict(
        ut_check,
        "M-DATA-PERM-AF",
        0,
        s,
        {"valid": 1, "miss": 0, **exp},
    )

    # Stage-1 PF: A bit missing with valid leaf, no AF.
    await env.reset(cfg0)
    v2 = page_vaddr(0x01001, 0x20)
    f_pf = auto_fill(cfg0, vpn_of(v2), 0, ppn=0x200, s1_perms={"a": 0})
    await env.step(fill=f_pf)
    s2 = await env.step(queries=(Query(lane=0, vaddr=v2),))
    exp2 = expected_access(
        cfg0, 0, **{"s1": entry_perms_from_fill(f_pf)["s1"], "s2": entry_perms_from_fill(f_pf)["s2"]}
    )
    assert exp2["pf_ld"] == 1
    check_dict(ut_check, "M-DATA-PERM-PF", 0, s2, {"valid": 1, "miss": 0, **exp2})

    # Stage-2 GPF: read permission / A violation on g-stage only.
    cfg2 = stage_config(2, vmid=0x44)
    await env.reset(cfg2)
    v3 = page_vaddr(0x01002, 0x30)
    f_gpf = auto_fill(cfg2, vpn_of(v3), 2, ppn=0x300, s2_perms={"a": 0, "r": 0})
    await env.step(fill=f_gpf)
    s3 = await env.step(queries=(Query(lane=0, vaddr=v3),))
    exp3 = expected_access(
        cfg2, 1, **{"s1": entry_perms_from_fill(f_gpf)["s1"], "s2": entry_perms_from_fill(f_gpf)["s2"]}
    )
    assert exp3["gpf_ld"] == 1
    check_dict(ut_check, "M-DATA-PERM-GPF", 0, s3, {"valid": 1, "miss": 0, **exp3})
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-DATA-PERM")
@pytest.mark.parametrize("kind", ["pseudo", "nonleaf"])
async def test_data_perm_pf_suppression(uca_dtlb_prefetch_env, ut_check, kind):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    await env.reset(cfg)
    v = page_vaddr(0x01100, 0x40)
    if kind == "pseudo":
        fill = auto_fill(
            cfg,
            vpn_of(v),
            0,
            ppn=0x400,
            s1_v=0,
            s1_perms={"a": 0, "r": 0, "x": 0},
            s1_pf=0,
            s1_af=0,
        )
    else:
        fill = auto_fill(
            cfg,
            vpn_of(v),
            0,
            ppn=0x400,
            s1_v=1,
            s1_perms={"a": 0, "r": 0, "w": 0, "x": 0},
            s1_pf=0,
            s1_af=0,
        )
    await env.step(fill=fill)
    s = await env.step(queries=(Query(lane=0, vaddr=v),))
    check_dict(
        ut_check,
        "M-DATA-PERM-PF-SUPPRESS",
        0,
        s,
        {"valid": 1, "miss": 0, "af_ld": 0, "pf_ld": 0, "gpf_ld": 0},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-DATA-PERM")
async def test_data_perm_priority_and_boundaries(uca_dtlb_prefetch_env, ut_check):
    # AF + PF + GPF combined in joint stage: only AF is asserted.
    env = uca_dtlb_prefetch_env
    cfg3 = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    await env.reset(cfg3)
    v = page_vaddr(0x01200, 0x50)
    f_comb = auto_fill(
        cfg3,
        vpn_of(v),
        3,
        ppn=0x500,
        s1_af=1,
        s1_perms={"a": 0, "r": 0},
        s2_perms={"a": 0, "r": 0},
        s2_gpf=1,
    )
    await env.step(fill=f_comb)
    s = await env.step(queries=(Query(lane=0, vaddr=v),))
    check_dict(
        ut_check,
        "M-DATA-PERM-PRIO",
        0,
        s,
        {"valid": 1, "miss": 0, "af_ld": 1, "pf_ld": 0, "gpf_ld": 0},
    )

    # PF and GPF combined without AF: PF wins and suppresses GPF.
    await env.reset(cfg3)
    v2 = page_vaddr(0x01201, 0x60)
    f_comb2 = auto_fill(
        cfg3,
        vpn_of(v2),
        3,
        ppn=0x600,
        s1_perms={"a": 0},
        s2_perms={"a": 0, "r": 0},
        s2_gpf=1,
    )
    await env.step(fill=f_comb2)
    s2 = await env.step(queries=(Query(lane=0, vaddr=v2),))
    check_dict(
        ut_check,
        "M-DATA-PERM-PRIO",
        0,
        s2,
        {"valid": 1, "miss": 0, "af_ld": 0, "pf_ld": 1, "gpf_ld": 0},
    )

    # User mode requires U=1; supervisor access to U=1 page requires SUM;
    # stage-1 MXR allows read via execute permission.
    cfg_user = stage_config(0, asid=0x11, dmode=0)
    await env.reset(cfg_user)
    v3 = page_vaddr(0x01300, 0x70)
    f_u0 = auto_fill(cfg_user, vpn_of(v3), 0, ppn=0x700, s1_perms={"u": 0})
    await env.step(fill=f_u0)
    s3 = await env.step(queries=(Query(lane=0, vaddr=v3),))
    check_dict(ut_check, "M-DATA-PERM-PF", 0, s3, {"pf_ld": 1, "gpf_ld": 0, "af_ld": 0})

    await env.reset(cfg_user)
    f_u1 = auto_fill(cfg_user, vpn_of(v3), 0, ppn=0x700, s1_perms={"u": 1})
    await env.step(fill=f_u1)
    s4 = await env.step(queries=(Query(lane=0, vaddr=v3),))
    check_dict(ut_check, "M-DATA-PERM-PF", 0, s4, {"pf_ld": 0, "gpf_ld": 0, "af_ld": 0})

    cfg_sup = stage_config(0, asid=0x11, dmode=1)
    await env.reset(cfg_sup)
    v4 = page_vaddr(0x01301, 0x80)
    f_sum0 = auto_fill(cfg_sup, vpn_of(v4), 0, ppn=0x701, s1_perms={"u": 1})
    await env.step(fill=f_sum0)
    s5 = await env.step(queries=(Query(lane=0, vaddr=v4),))
    check_dict(ut_check, "M-DATA-PERM-PF", 0, s5, {"pf_ld": 1, "gpf_ld": 0, "af_ld": 0})

    cfg_sum = cfg_sup.replace(io_csr_priv_sum=1)
    await env.reset(cfg_sum)
    f_sum1 = auto_fill(cfg_sum, vpn_of(v4), 0, ppn=0x701, s1_perms={"u": 1})
    await env.step(fill=f_sum1)
    s6 = await env.step(queries=(Query(lane=0, vaddr=v4),))
    check_dict(ut_check, "M-DATA-PERM-PF", 0, s6, {"pf_ld": 0, "gpf_ld": 0, "af_ld": 0})

    cfg_mxr = stage_config(0, asid=0x11, dmode=1, **{"io_csr_priv_mxr": 0})
    await env.reset(cfg_mxr)
    v5 = page_vaddr(0x01302, 0x90)
    f_x = auto_fill(
        cfg_mxr,
        vpn_of(v5),
        0,
        ppn=0x702,
        s1_perms={"r": 0, "x": 1, "w": 0, "a": 1},
    )
    await env.step(fill=f_x)
    s7 = await env.step(queries=(Query(lane=0, vaddr=v5),))
    check_dict(ut_check, "M-DATA-PERM-PF", 0, s7, {"pf_ld": 1, "gpf_ld": 0, "af_ld": 0})

    cfg_mxr1 = cfg_mxr.replace(io_csr_priv_mxr=1)
    await env.reset(cfg_mxr1)
    f_x2 = auto_fill(
        cfg_mxr1,
        vpn_of(v5),
        0,
        ppn=0x702,
        s1_perms={"r": 0, "x": 1, "w": 0, "a": 1},
    )
    await env.step(fill=f_x2)
    s8 = await env.step(queries=(Query(lane=0, vaddr=v5),))
    check_dict(ut_check, "M-DATA-PERM-PF", 0, s8, {"pf_ld": 0, "gpf_ld": 0, "af_ld": 0})

    # Virtual stage uses vsum / vmxr.
    cfg_v = stage_config(1, vsatp_asid=0x22, vmid=0x33, dmode=1)
    await env.reset(cfg_v)
    v6 = page_vaddr(0x01303, 0xA0)
    f_vu = auto_fill(cfg_v, vpn_of(v6), 1, ppn=0x703, s1_perms={"u": 1})
    await env.step(fill=f_vu)
    s9 = await env.step(queries=(Query(lane=0, vaddr=v6),))
    check_dict(ut_check, "M-DATA-PERM-PF", 0, s9, {"pf_ld": 1, "gpf_ld": 0, "af_ld": 0})

    cfg_vsum = cfg_v.replace(io_csr_priv_vsum=1)
    await env.reset(cfg_vsum)
    f_vu2 = auto_fill(cfg_vsum, vpn_of(v6), 1, ppn=0x703, s1_perms={"u": 1})
    await env.step(fill=f_vu2)
    s10 = await env.step(queries=(Query(lane=0, vaddr=v6),))
    check_dict(ut_check, "M-DATA-PERM-PF", 0, s10, {"pf_ld": 0, "gpf_ld": 0, "af_ld": 0})

    cfg_vmxr = cfg_v.replace(io_csr_priv_vmxr=1)
    await env.reset(cfg_vmxr)
    v7 = page_vaddr(0x01304, 0xB0)
    f_vx = auto_fill(
        cfg_vmxr,
        vpn_of(v7),
        1,
        ppn=0x704,
        s1_perms={"r": 0, "x": 1, "w": 0, "a": 1},
    )
    await env.step(fill=f_vx)
    s11 = await env.step(queries=(Query(lane=0, vaddr=v7),))
    check_dict(ut_check, "M-DATA-PERM-PF", 0, s11, {"pf_ld": 0, "gpf_ld": 0, "af_ld": 0})
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-EXCP-VALID: valid non-miss exception outputs and mutual exclusion
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-EXCP-VALID")
async def test_excp_valid_none_af_pf_gpf(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg0 = stage_config(0, asid=0x11)
    await env.reset(cfg0)
    v = page_vaddr(0x01400, 0x11)
    f_none = auto_fill(cfg0, vpn_of(v), 0, ppn=0x800)
    await env.step(fill=f_none)
    s = await env.step(queries=(Query(lane=0, vaddr=v),))
    check_dict(
        ut_check,
        "M-EXCP-VALID-NONE",
        0,
        s,
        {"valid": 1, "miss": 0, "af_ld": 0, "pf_ld": 0, "gpf_ld": 0},
    )

    await env.reset(cfg0)
    f_af = auto_fill(cfg0, vpn_of(v), 0, ppn=0x801, s1_af=1)
    await env.step(fill=f_af)
    s2 = await env.step(queries=(Query(lane=0, vaddr=v),))
    check_dict(
        ut_check,
        "M-EXCP-VALID-AF",
        0,
        s2,
        {"valid": 1, "miss": 0, "af_ld": 1, "pf_ld": 0, "gpf_ld": 0},
    )

    await env.reset(cfg0)
    f_pf = auto_fill(cfg0, vpn_of(v), 0, ppn=0x802, s1_perms={"a": 0})
    await env.step(fill=f_pf)
    s3 = await env.step(queries=(Query(lane=0, vaddr=v),))
    check_dict(
        ut_check,
        "M-EXCP-VALID-PF",
        0,
        s3,
        {"valid": 1, "miss": 0, "af_ld": 0, "pf_ld": 1, "gpf_ld": 0},
    )

    # GPF in G-only stage yields valid non-miss response.
    cfg2 = stage_config(2, vmid=0x44)
    await env.reset(cfg2)
    vg = page_vaddr(0x01401, 0x22)
    f_gpf = auto_fill(cfg2, vpn_of(vg), 2, ppn=0x803, s2_perms={"a": 0, "r": 0})
    await env.step(fill=f_gpf)
    s4 = await env.step(queries=(Query(lane=0, vaddr=vg),))
    check_dict(
        ut_check,
        "M-EXCP-VALID-GPF",
        0,
        s4,
        {"valid": 1, "miss": 0, "af_ld": 0, "pf_ld": 0, "gpf_ld": 1},
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# Table helpers and scenarios
# ---------------------------------------------------------------------------


async def _checked_requery(env, ut_check, tag, cfg, virt, vaddr, *, lane=0, expected_hit, ppn=0, fill=None, fill_level=0):
    snapshot = await env.step(queries=(Query(lane=lane, vaddr=vaddr),))
    if expected_hit:
        if fill is not None:
            perms = entry_perms_from_fill(fill)
            exp = {
                "valid": 1,
                "miss": 0,
                "paddr": expected_paddr(vaddr, stage_of(cfg, virt), ppn, level=fill_level),
                "pbmt": expected_pbmt(stage_of(cfg, virt), *fill.stage_pbmt),
                **expected_access(
                    cfg,
                    virt,
                    s1=perms["s1"],
                    s2=perms["s2"],
                    s1_pf=perms["s1_pf"],
                    s1_af=perms["s1_af"],
                    s2_gpf=perms["s2_gpf"],
                    s2_gaf=perms["s2_gaf"],
                    s1_v=perms["s1_v"],
                ),
            }
        else:
            exp = {"valid": 1, "miss": 0}
    else:
        exp = {"valid": 1, "miss": 1}
    check_dict(ut_check, tag, lane, snapshot, exp)
    return snapshot, exp


@pytest.mark.scenario("S-TABLE-WRITE-GATE")
async def test_table_write_gate_allow_getgpa(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    await env.reset(cfg)
    v_allow = page_vaddr(0x02000, 0x10)
    f_allow = auto_fill(cfg, vpn_of(v_allow), 0, ppn=0x1001, s1_pbmt=1)
    await env.step(fill=f_allow)
    await _checked_requery(env, ut_check, "M-TABLE-GATE-ALLOW", cfg, 0, v_allow, expected_hit=True, ppn=0x1001, fill=f_allow)

    # getGpa=1 fill is not persisted but bypasses on the next response.
    v_gpa = page_vaddr(0x02001, 0x20)
    f_gpa = auto_fill(cfg, vpn_of(v_gpa), 0, ppn=0x2002, s1_pbmt=2, get_gpa=1)
    s_bypass = await env.step(queries=(Query(lane=0, vaddr=v_gpa),), fill=f_gpa)
    exp = _hit_expected(cfg, 0, f_gpa, v_gpa, 0, ppn=0x2002)
    check_dict(
        ut_check,
        "M-TABLE-GATE-GETGPA",
        0,
        s_bypass,
        {"valid": 1, "miss": 0, "paddr": exp["paddr"], "pbmt": exp["pbmt"]},
    )
    await _checked_requery(env, ut_check, "M-TABLE-GATE-GETGPA", cfg, 0, v_gpa, expected_hit=False)
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-TABLE-WRITE-GATE")
async def test_table_write_gate_need_gpa(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    await env.reset(cfg)
    v_gpf = page_vaddr(0x02100, 0x10)
    v_new = page_vaddr(0x02101, 0x20)
    v_new2 = page_vaddr(0x02102, 0x30)
    # Entry that produces a GPF when hit in joint stage; stored while need_gpa=0.
    f_gpf = auto_fill(cfg, vpn_of(v_gpf), 3, ppn=0x3003, s2_perms={"a": 0, "r": 0})
    await env.step(fill=f_gpf)
    await env.idle(1)

    # Query the GPF entry alone: response reports GPF-appended miss and makes
    # need_gpa_wire active for the following response-edge write gate.
    s_gpf = await env.step(queries=(Query(lane=0, vaddr=v_gpf),))
    check_dict(
        ut_check,
        "M-TABLE-GATE-NEEDGPA",
        0,
        s_gpf,
        {"valid": 1, "miss": 1, "gpf_ld": 1},
    )
    # Fill on the next edge (while the GPF response is still consumed) is
    # blocked by the same-cycle new GPA demand.
    f_new = auto_fill(cfg, vpn_of(v_new), 3, ppn=0x3004)
    await env.step(fill=f_new)
    await env.idle(1)
    await _checked_requery(env, ut_check, "M-TABLE-GATE-NEEDGPA", cfg, 1, v_new, expected_hit=False)

    # Existing need_gpa occupancy also blocks another fill.
    f_new2 = auto_fill(cfg, vpn_of(v_new2), 3, ppn=0x3005)
    await env.step(fill=f_new2)
    await env.idle(1)
    await _checked_requery(env, ut_check, "M-TABLE-GATE-NEEDGPA", cfg, 1, v_new2, lane=1, expected_hit=False)
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-TABLE-WRITE-GATE")
async def test_table_write_gate_sfence_and_changed(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    await env.reset(cfg)
    p_fence = 0x22FFF
    fence = Fence(
        io_sfence_valid=1,
        io_sfence_bits_rs1=0,
        io_sfence_bits_rs2=1,
        io_sfence_bits_addr=page_vaddr(p_fence, 0),
    )
    v_before = page_vaddr(0x02200, 0x10)
    v_blocked = page_vaddr(0x02201, 0x20)
    f_before = auto_fill(cfg, vpn_of(v_before), 0, ppn=0x4004)
    f_blocked = auto_fill(cfg, vpn_of(v_blocked), 0, ppn=0x4005)
    await env.step(fence=fence)
    await env.step(fill=f_before)  # A+1: delayed fence not yet active
    await env.step(fill=f_blocked)  # A+2: delayed fence active
    await _checked_requery(env, ut_check, "M-TABLE-GATE-SFENCE", cfg, 0, v_before, expected_hit=True, ppn=0x4004, fill=f_before)
    await _checked_requery(env, ut_check, "M-TABLE-GATE-SFENCE", cfg, 0, v_blocked, expected_hit=False)

    # Each delayed changed flag blocks a write but does not clear old entries.
    for index, flag in enumerate(
        (
            "io_csr_satp_changed",
            "io_csr_vsatp_changed",
            "io_csr_hgatp_changed",
            "io_csr_priv_virtChanged",
        )
    ):
        await env.reset(cfg)
        base_vpn = 0x02300 + index * 3
        v_old = page_vaddr(base_vpn, 0x10)
        v_ok = page_vaddr(base_vpn + 1, 0x20)
        v_blk = page_vaddr(base_vpn + 2, 0x30)
        f_old = auto_fill(cfg, vpn_of(v_old), 0, ppn=0x5000 + index)
        f_ok = auto_fill(cfg, vpn_of(v_ok), 0, ppn=0x5100 + index)
        f_blk = auto_fill(cfg, vpn_of(v_blk), 0, ppn=0x5200 + index)
        await env.step(fill=f_old)
        pulse_cfg = cfg.replace(**{flag: 1})
        await env.step(cfg=pulse_cfg)  # edge A: flag enters stage 1
        await env.step(fill=f_ok, cfg=cfg)  # A+1: delayed flag still 0 -> allowed
        await env.step(fill=f_blk, cfg=cfg)  # A+2: delayed flag 1 -> blocked
        await _checked_requery(env, ut_check, "M-TABLE-GATE-CHANGED", cfg, 0, v_old, expected_hit=True, ppn=0x5000 + index, fill=f_old)
        await _checked_requery(env, ut_check, "M-TABLE-GATE-CHANGED", cfg, 0, v_ok, expected_hit=True, ppn=0x5100 + index, fill=f_ok)
        await _checked_requery(env, ut_check, "M-TABLE-GATE-CHANGED", cfg, 0, v_blk, expected_hit=False)
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-TABLE-PERSIST")
async def test_table_persist_empty_multi_mismatch(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    await env.reset(cfg)
    v_empty = page_vaddr(0x03000, 0x10)
    s_empty = await env.step(queries=(Query(lane=0, vaddr=v_empty),))
    check_dict(ut_check, "M-TABLE-PERSIST-EMPTY", 0, s_empty, {"valid": 1, "miss": 1})

    f0 = auto_fill(cfg, vpn_of(v_empty), 0, ppn=0x6000, s1_pbmt=1)
    await env.step(fill=f0)
    await _checked_requery(env, ut_check, "M-TABLE-PERSIST-EMPTY", cfg, 0, v_empty, expected_hit=True, ppn=0x6000, fill=f0)

    # MULTI: stage-0 normal and global mappings plus subpage valididx control.
    v_norm = page_vaddr(0x03100, 0x20)
    v_global = page_vaddr(0x03101, 0x30)
    v_sub = page_vaddr(0x03102, 0x00)
    v_sub_ok = page_vaddr(0x03102, 0x40)  # same vpn low3 must match valididx
    f_norm = auto_fill(cfg, vpn_of(v_norm), 0, ppn=0x6100, s1_pbmt=1)
    f_global = auto_fill(cfg, vpn_of(v_global), 0, ppn=0x6200, perm_g=1, asid=0x99, s1_pbmt=2)
    f_sub = auto_fill(cfg, vpn_of(v_sub), 0, ppn=0x6300, valididx=1 << ((vpn_of(v_sub) & 7)))
    await env.step(fill=f_norm)
    await env.idle(1)
    await env.step(fill=f_global)
    await env.idle(1)
    await env.step(fill=f_sub)
    await env.idle(1)
    await _checked_requery(env, ut_check, "M-TABLE-PERSIST-MULTI", cfg, 0, v_norm, expected_hit=True, ppn=0x6100, fill=f_norm)
    await _checked_requery(env, ut_check, "M-TABLE-PERSIST-MULTI", cfg, 0, v_global, expected_hit=True, ppn=0x6200, fill=f_global)
    await _checked_requery(env, ut_check, "M-TABLE-PERSIST-MULTI", cfg, 0, v_sub, expected_hit=True, ppn=0x6300, fill=f_sub)

    # MISMATCH: wrong ASID, wrong tag, wrong subpage.
    v_wrong_asid = page_vaddr(0x03200, 0x10)
    f_wrong_asid = auto_fill(cfg, vpn_of(v_wrong_asid), 0, ppn=0x6400, asid=0x99)
    await env.step(fill=f_wrong_asid)
    await _checked_requery(env, ut_check, "M-TABLE-PERSIST-MISMATCH", cfg, 0, v_wrong_asid, expected_hit=False)

    v_tag = page_vaddr(0x03201, 0x20)
    f_tag = auto_fill(cfg, vpn_of(v_tag), 0, ppn=0x6401)
    await env.step(fill=f_tag)
    v_tag_other = page_vaddr(0x03201 + 0x1000, 0x20)
    await _checked_requery(env, ut_check, "M-TABLE-PERSIST-MISMATCH", cfg, 0, v_tag_other, expected_hit=False)

    # Wrong subpage: fill account valididx bit for vpn low3, query with other low3
    # using same tag bits (same vpn with low3 changed).
    v_sub_wrong = page_vaddr(vpn_of(v_sub) & ~7 | ((vpn_of(v_sub) + 1) & 7), 0)
    await _checked_requery(env, ut_check, "M-TABLE-PERSIST-MISMATCH", cfg, 0, v_sub_wrong, expected_hit=False)

    # Stage 2 VMID mismatch and match control.
    cfg2 = stage_config(2, vmid=0x44)
    await env.reset(cfg2)
    v_g = page_vaddr(0x03300, 0x10)
    f_wrong_vmid = auto_fill(cfg2, vpn_of(v_g), 2, ppn=0x6500, vmid=0x55)
    await env.step(fill=f_wrong_vmid)
    await env.idle(1)
    await _checked_requery(env, ut_check, "M-TABLE-PERSIST-MISMATCH", cfg2, 1, v_g, expected_hit=False)
    f_good_vmid = auto_fill(cfg2, vpn_of(v_g), 2, ppn=0x6501, vmid=0x44)
    await env.step(fill=f_good_vmid)
    await env.idle(1)
    await _checked_requery(env, ut_check, "M-TABLE-PERSIST-MISMATCH", cfg2, 1, v_g, expected_hit=True, ppn=0x6501, fill=f_good_vmid)

    # Stage 1 wrong VS ASID vs global control.
    cfg1 = stage_config(1, vsatp_asid=0x22, vmid=0x33)
    await env.reset(cfg1)
    v_vs = page_vaddr(0x03400, 0x10)
    f_wrong_vsasid = auto_fill(cfg1, vpn_of(v_vs), 1, ppn=0x6600, asid=0x99)
    await env.step(fill=f_wrong_vsasid)
    await env.idle(1)
    await _checked_requery(env, ut_check, "M-TABLE-PERSIST-MISMATCH", cfg1, 1, v_vs, expected_hit=False)
    f_global_vs = auto_fill(cfg1, vpn_of(v_vs), 1, ppn=0x6601, asid=0x99, perm_g=1)
    await env.step(fill=f_global_vs)
    await env.idle(1)
    await _checked_requery(env, ut_check, "M-TABLE-PERSIST-MISMATCH", cfg1, 1, v_vs, expected_hit=True, ppn=0x6601, fill=f_global_vs)
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-TABLE-INVALIDATE
# ---------------------------------------------------------------------------


async def _fill_and_query(env, ut_check, tag, cfg, virt, v_addr, fill, *, ppn, lane=0, expect_hit=True):
    await env.step(fill=fill)
    await _checked_requery(env, ut_check, tag, cfg, virt, v_addr, lane=lane, expected_hit=expect_hit, ppn=ppn, fill=fill)


@pytest.mark.scenario("S-TABLE-PERSIST")
async def test_table_consecutive_fill_persist(uca_dtlb_prefetch_env, ut_check):
    # Two legal fills on consecutive edges (continuous fill valid).  Both must
    # persist into distinct empty ways; P-WALK allows continuous returns.
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    await env.reset(cfg)
    v0 = page_vaddr(0x03500, 0x10)
    v1 = page_vaddr(0x03510, 0x20)
    f0 = auto_fill(cfg, vpn_of(v0), 0, ppn=0x6700)
    f1 = auto_fill(cfg, vpn_of(v1), 0, ppn=0x6701)
    await env.step(fill=f0)
    await env.step(fill=f1)
    await env.idle(1)
    s0 = await env.step(queries=(Query(lane=0, vaddr=v0),))
    check_dict(
        ut_check,
        "M-TABLE-PERSIST-MULTI",
        0,
        s0,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v0, 0, 0x6700)},
    )
    s1 = await env.step(queries=(Query(lane=1, vaddr=v1),))
    check_dict(
        ut_check,
        "M-TABLE-PERSIST-MULTI",
        1,
        s1,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v1, 0, 0x6701)},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-TABLE-INVALIDATE")
async def test_table_invalidate_sfence_broad_and_page(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    # Broad normal fence (rs1=1, rs2=1, not virtual) clears non-virtual entries.
    await env.reset(cfg)
    v0 = page_vaddr(0x04000, 0x10)
    v1 = page_vaddr(0x04001, 0x20)
    f0 = auto_fill(cfg, vpn_of(v0), 0, ppn=0x7000)
    f1 = auto_fill(cfg, vpn_of(v1), 0, ppn=0x7001)
    await env.step(fill=f0)
    await env.idle(1)
    await env.step(fill=f1)
    await env.idle(1)
    await env.step(
        fence=Fence(
            io_sfence_valid=1,
            io_sfence_bits_rs1=1,
            io_sfence_bits_rs2=1,
            io_sfence_bits_addr=0,
        )
    )
    await env.idle(2)  # allow delayed fence to reach table valid bits
    await _checked_requery(env, ut_check, "M-TABLE-INV-SFENCE-BROAD", cfg, 0, v0, expected_hit=False)
    await _checked_requery(env, ut_check, "M-TABLE-INV-SFENCE-BROAD", cfg, 0, v1, expected_hit=False)

    # Address-compare + identity compare branch: only matching page and
    # non-global matching ASID entry is invalidated.
    await env.reset(cfg)
    va = page_vaddr(0x04100, 0x10)
    vb = page_vaddr(0x04101, 0x20)
    vc = page_vaddr(0x04100, 0x30)  # same page as va, different identity
    vg = page_vaddr(0x04102, 0x40)
    fa = auto_fill(cfg, vpn_of(va), 0, ppn=0x7100, asid=0x11)
    fb = auto_fill(cfg, vpn_of(vb), 0, ppn=0x7101, asid=0x22)
    fc = auto_fill(cfg, vpn_of(vc), 0, ppn=0x7102, asid=0x22)
    fg = auto_fill(cfg, vpn_of(vg), 0, ppn=0x7103, asid=0x22, perm_g=1)
    for fill in (fa, fb, fc, fg):
        await env.step(fill=fill)
        await env.idle(1)
    await env.step(
        fence=Fence(
            io_sfence_valid=1,
            io_sfence_bits_rs1=0,
            io_sfence_bits_rs2=0,
            io_sfence_bits_addr=page_vaddr(0x04100, 0),
            io_sfence_bits_id=0x11,
        )
    )
    await env.idle(2)
    # fa matched page and id -> invalidated; query with cfg id 0x11 misses.
    await _checked_requery(env, ut_check, "M-TABLE-INV-SFENCE-BROAD", cfg, 0, va, expected_hit=False)
    # Non-matching identity entries on another page and global page survive.
    cfg22 = cfg.replace(io_csr_satp_asid=0x22)
    await env.set_config(cfg22, settle_cycles=2)
    await _checked_requery(env, ut_check, "M-TABLE-INV-SFENCE-BROAD", cfg22, 0, vb, expected_hit=True, ppn=0x7101, fill=fb)
    await _checked_requery(env, ut_check, "M-TABLE-INV-SFENCE-BROAD", cfg22, 0, vc, expected_hit=True, ppn=0x7102, fill=fc)
    await _checked_requery(env, ut_check, "M-TABLE-INV-SFENCE-BROAD", cfg22, 0, vg, expected_hit=True, ppn=0x7103, fill=fg)

    # Page filter: rs2=1 address matched page cleared, other page retained.
    await env.reset(cfg)
    vp0 = page_vaddr(0x04200, 0x10)
    vp1 = page_vaddr(0x04201, 0x20)
    fp0 = auto_fill(cfg, vpn_of(vp0), 0, ppn=0x7200)
    fp1 = auto_fill(cfg, vpn_of(vp1), 0, ppn=0x7201)
    await env.step(fill=fp0)
    await env.idle(1)
    await env.step(fill=fp1)
    await env.idle(1)
    await env.step(
        fence=Fence(
            io_sfence_valid=1,
            io_sfence_bits_rs1=0,
            io_sfence_bits_rs2=1,
            io_sfence_bits_addr=page_vaddr(0x04200, 0),
        )
    )
    await env.idle(2)
    await _checked_requery(env, ut_check, "M-TABLE-INV-SFENCE-PAGE", cfg, 0, vp0, expected_hit=False)
    await _checked_requery(env, ut_check, "M-TABLE-INV-SFENCE-PAGE", cfg, 0, vp1, expected_hit=True, ppn=0x7201, fill=fp1)
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-TABLE-INVALIDATE")
async def test_table_invalidate_hfencev_hfenceg(uca_dtlb_prefetch_env, ut_check):
    # HFENCE.V: hv=1, rs2=1 clears all virtual-stage entries matching VMID;
    # rs2=0 clears only virtual non-global entries matching id and VMID.
    env = uca_dtlb_prefetch_env
    cfg1 = stage_config(1, vsatp_asid=0x11, vmid=0x55)
    await env.reset(cfg1)
    v0 = page_vaddr(0x04300, 0x10)
    v1 = page_vaddr(0x04301, 0x20)
    f0 = auto_fill(cfg1, vpn_of(v0), 1, ppn=0x7300, asid=0x11)
    f1_same = auto_fill(cfg1, vpn_of(v1), 1, ppn=0x7301, asid=0x11)
    f1 = auto_fill(cfg1, vpn_of(v1), 1, ppn=0x7301, asid=0x22)
    await env.step(fill=f0)
    await env.idle(1)
    await env.step(fill=f1_same)
    await env.idle(1)
    await env.step(
        fence=Fence(io_sfence_valid=1, io_sfence_bits_hv=1, io_sfence_bits_rs2=1)
    )
    await env.idle(2)
    await _checked_requery(env, ut_check, "M-TABLE-INV-HFENCEV", cfg1, 1, v0, expected_hit=False)
    await _checked_requery(env, ut_check, "M-TABLE-INV-HFENCEV", cfg1, 1, v1, expected_hit=False)

    # HFENCE.V rs2=0 with id=0x11: non-global asid match cleared; asid=0x22 kept.
    await env.reset(cfg1)
    await env.step(fill=f0)
    await env.idle(1)
    await env.step(fill=f1)
    await env.idle(1)
    await env.step(
        fence=Fence(
            io_sfence_valid=1,
            io_sfence_bits_hv=1,
            io_sfence_bits_rs2=0,
            io_sfence_bits_id=0x11,
        )
    )
    await env.idle(2)
    await _checked_requery(env, ut_check, "M-TABLE-INV-HFENCEV", cfg1, 1, v0, expected_hit=False)
    # Query v1 requires vsatp_asid=0x22 to match; change cfg with settle.
    cfg1b = cfg1.replace(io_csr_vsatp_asid=0x22)
    await env.set_config(cfg1b, settle_cycles=2)
    await _checked_requery(env, ut_check, "M-TABLE-INV-HFENCEV", cfg1b, 1, v1, expected_hit=True, ppn=0x7301, fill=f1)

    # HFENCE.G: hg=1, rs2=1 clears all virtual-stage entries (including stage 1);
    # non-virtual stage-0 entry is retained.
    cfg0 = stage_config(0, asid=0x11)
    await env.reset(cfg1)
    v_virt = page_vaddr(0x04400, 0x10)
    v_norm = page_vaddr(0x04401, 0x20)
    fv = auto_fill(cfg1, vpn_of(v_virt), 1, ppn=0x7400, asid=0x11)
    fn = auto_fill(cfg0, vpn_of(v_norm), 0, ppn=0x7401, asid=0x11)
    await env.step(fill=fv)
    await env.idle(1)
    await env.step(fill=fn)
    await env.idle(1)
    await env.step(
        fence=Fence(io_sfence_valid=1, io_sfence_bits_hg=1, io_sfence_bits_rs2=1)
    )
    await env.idle(2)
    await _checked_requery(env, ut_check, "M-TABLE-INV-HFENCEG", cfg1, 1, v_virt, expected_hit=False)
    await env.set_config(cfg0, settle_cycles=2)
    await _checked_requery(env, ut_check, "M-TABLE-INV-HFENCEG", cfg0, 0, v_norm, expected_hit=True, ppn=0x7401, fill=fn)

    # HFENCE.G rs2=0 with id matching VMID 0x55: matching VMID cleared, other kept.
    cfg1_c = cfg1.replace(io_csr_hgatp_vmid=0x66)
    await env.reset(cfg1)
    fv55 = auto_fill(cfg1, vpn_of(v_virt), 1, ppn=0x7410, asid=0x11, vmid=0x55)
    v_other = page_vaddr(0x04402, 0x30)
    fv66 = auto_fill(cfg1, vpn_of(v_other), 1, ppn=0x7411, asid=0x11, vmid=0x66)
    await env.step(fill=fv55)
    await env.idle(1)
    await env.step(fill=fv66)
    await env.idle(1)
    await env.step(
        fence=Fence(
            io_sfence_valid=1,
            io_sfence_bits_hg=1,
            io_sfence_bits_rs2=0,
            io_sfence_bits_id=0x55,
        )
    )
    await env.idle(2)
    await _checked_requery(env, ut_check, "M-TABLE-INV-HFENCEG", cfg1, 1, v_virt, expected_hit=False)
    await env.set_config(cfg1_c, settle_cycles=2)
    await _checked_requery(env, ut_check, "M-TABLE-INV-HFENCEG", cfg1_c, 1, v_other, expected_hit=True, ppn=0x7411, fill=fv66)
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-TABLE-INVALIDATE")
async def test_table_invalidate_changed_noclear_and_redirect_off(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    # Changed flag blocks a write but does not clear existing entries.
    await env.reset(cfg)
    v_old = page_vaddr(0x04500, 0x10)
    f_old = auto_fill(cfg, vpn_of(v_old), 0, ppn=0x7500)
    await env.step(fill=f_old)
    await env.step(cfg=cfg.replace(io_csr_satp_changed=1))
    await env.step(cfg=cfg)
    await env.idle(1)
    await _checked_requery(env, ut_check, "M-TABLE-INV-CHANGED-NOCLEAR", cfg, 0, v_old, expected_hit=True, ppn=0x7500, fill=f_old)

    # pfRefresh_enable=0: redirect fault clear mask inactive, fences still work.
    cfg_pf0 = cfg.replace(io_csr_pfRefresh_enable=0)
    await env.reset(cfg_pf0)
    v_fault = page_vaddr(0x04501, 0x20)
    v_normal = page_vaddr(0x04502, 0x30)
    f_fault = auto_fill(cfg_pf0, vpn_of(v_fault), 0, ppn=0x7501, s1_pf=1)
    f_normal = auto_fill(cfg_pf0, vpn_of(v_normal), 0, ppn=0x7502)
    await env.step(fill=f_fault)
    await env.idle(1)
    await env.step(fill=f_normal)
    await env.idle(1)
    redirect = Redirect(
        io_redirect_valid=1,
        io_redirect_bits_level=0,
        io_redirect_bits_robIdx_flag=0,
        io_redirect_bits_robIdx_value=0,
        io_redirect_bits_robIdx_isFormer=0,
    )
    await env.step(redirect=redirect)
    await env.idle(1)
    s_fault = await env.step(queries=(Query(lane=0, vaddr=v_fault),))
    check_dict(
        ut_check,
        "M-TABLE-INV-REDIRECT-OFF",
        0,
        s_fault,
        {"valid": 1, "miss": 0, "pf_ld": 1, "gpf_ld": 0, "af_ld": 0},
    )
    await env.step(
        fence=Fence(
            io_sfence_valid=1,
            io_sfence_bits_rs1=1,
            io_sfence_bits_rs2=1,
            io_sfence_bits_addr=0,
        )
    )
    await env.idle(2)
    await _checked_requery(env, ut_check, "M-TABLE-INV-REDIRECT-OFF", cfg_pf0, 0, v_normal, expected_hit=False)
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-TABLE-INVALIDATE")
async def test_table_invalidate_same_way_write(uca_dtlb_prefetch_env, ut_check):
    # A redirect fault-clear mask covers the fault entry's way while a
    # same-cycle fill selects that way again.  The written way must stay
    # valid because the clear mask exempts the written way.
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11, **{"io_csr_pfRefresh_enable": 1})
    await env.reset(cfg)
    v_fault = page_vaddr(0x04600, 0x10)
    f_fault = auto_fill(cfg, vpn_of(v_fault), 0, ppn=0x7600, s1_pf=1)
    await env.step(fill=f_fault)  # first way after reset (way 0)
    await env.idle(1)
    for i in range(1, 48):
        await env.step(fill=auto_fill(cfg, 0x04600 + i, 0, ppn=0x7600 + i))
        await env.idle(1)
    v_new = page_vaddr(0x04700, 0x20)
    f_new = auto_fill(cfg, vpn_of(v_new), 0, ppn=0x7700)
    redirect = Redirect(
        io_redirect_valid=1,
        io_redirect_bits_level=0,
        io_redirect_bits_robIdx_flag=0,
        io_redirect_bits_robIdx_value=0,
        io_redirect_bits_robIdx_isFormer=0,
    )
    await env.step(fill=f_new, redirect=redirect)
    await env.idle(1)
    s_new = await env.step(queries=(Query(lane=0, vaddr=v_new),))
    check_dict(
        ut_check,
        "M-TABLE-INV-SAME-WAY",
        0,
        s_new,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v_new, 0, 0x7700), "pbmt": 0},
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-TABLE-REPLACE
# ---------------------------------------------------------------------------


async def _fill_many(env, cfg, vpns, ppns):
    for vpn, ppn in zip(vpns, ppns):
        await env.step(fill=auto_fill(cfg, vpn, 0, ppn=ppn))
        await env.idle(1)


async def _query_many(env, vaddrs):
    hits = []
    for index, vaddr in enumerate(vaddrs):
        lane = index % 3
        snap = await env.step(queries=(Query(lane=lane, vaddr=vaddr),))
        hits.append(snap.result(lane).miss == 0)
    return hits


@pytest.mark.scenario("S-TABLE-REPLACE")
@pytest.mark.scenario("S-TABLE-PERSIST")
async def test_table_fill_all_ways_persist_new_entry(uca_dtlb_prefetch_env, ut_check):
    # 64 distinct-tag fills with one idle edge and an immediate query per fill.
    # A freshly stored mapping must be observable on the next response beat even
    # when the 48-way table has already started replacing victims; the sequence
    # is long enough to exercise every replacement-tree leaf.
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    await env.reset(cfg)
    vpns = [0x05000 + 8 * i for i in range(64)]
    ppns = [0x10000 + i for i in range(64)]
    for index, (vpn, ppn) in enumerate(zip(vpns, ppns)):
        vaddr = page_vaddr(vpn, 0x40 + (index & 0xF))
        lane = index % 3
        await env.step(fill=auto_fill(cfg, vpn, 0, ppn=ppn))
        await env.idle(1)
        snap = await env.step(queries=(Query(lane=lane, vaddr=vaddr),))
        check_dict(
            ut_check,
            "M-TABLE-PERSIST-MULTI",
            lane,
            snap,
            {"valid": 1, "miss": 0, "paddr": expected_paddr(vaddr, 0, ppn)},
        )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-TABLE-REPLACE")
async def test_table_replace_full(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    await env.reset(cfg)
    vpns = [0x05000 + i for i in range(48)]
    vaddrs = [page_vaddr(v, i & 0xFFF) for i, v in enumerate(vpns)]
    ppns = [0x10000 + i for i in range(48)]
    await _fill_many(env, cfg, vpns, ppns)
    hits = await _query_many(env, vaddrs)
    obs = {"hits": sum(hits), "misses": len(hits) - sum(hits)}
    ut_check(
        "M-TABLE-REPLACE-FULL",
        expected={"hits": 48, "misses": 0},
        actual=obs,
    )

    # Append 49th page; exactly one old page must be evicted.
    v_new = page_vaddr(0x05100, 0x123)
    f_new = auto_fill(cfg, 0x05100, 0, ppn=0x20000)
    await env.step(fill=f_new)
    await env.idle(1)
    hits_after = await _query_many(env, vaddrs + [v_new])
    new_hit = hits_after[-1]
    old_hits = hits_after[:-1]
    obs_append = {
        "new_hit": int(new_hit),
        "old_hits": sum(old_hits),
        "old_misses": len(old_hits) - sum(old_hits),
    }
    ut_check(
        "M-TABLE-REPLACE-FULL",
        expected={"new_hit": 1, "old_hits": 47, "old_misses": 1},
        actual=obs_append,
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-TABLE-REPLACE")
async def test_table_replace_touch(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    await env.reset(cfg)
    vpns = [0x05000 + i for i in range(48)]
    vaddrs = [page_vaddr(v, i & 0xFFF) for i, v in enumerate(vpns)]
    ppns = [0x10000 + i for i in range(48)]
    await _fill_many(env, cfg, vpns, ppns)
    # Touch one page (index 0) before appending a new page.
    snap_touch = await env.step(queries=(Query(lane=0, vaddr=vaddrs[0]),))
    check_dict(
        ut_check,
        "M-TABLE-REPLACE-TOUCH",
        0,
        snap_touch,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(vaddrs[0], 0, ppns[0])},
    )
    v_new = page_vaddr(0x05100, 0x123)
    f_new = auto_fill(cfg, 0x05100, 0, ppn=0x20000)
    await env.step(fill=f_new)
    await env.idle(1)
    hits_touch = await _query_many(env, vaddrs + [v_new])
    touched_hit = hits_touch[0]
    new_hit = hits_touch[-1]
    old_after = hits_touch[:-1]
    obs_touch = {
        "new_hit": int(new_hit),
        "old_hits": sum(old_after),
        "old_misses": len(old_after) - sum(old_after),
        "touched_victim_hit": int(touched_hit),
    }
    ut_check(
        "M-TABLE-REPLACE-TOUCH",
        expected={"new_hit": 1, "old_hits": 47, "old_misses": 1, "touched_victim_hit": 1},
        actual=obs_touch,
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-TABLE-REPLACE")
async def test_table_replace_multihit_cleanup(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    await env.reset(cfg)
    vpn = 0x05200
    v = page_vaddr(vpn, 0x40)
    f = auto_fill(cfg, vpn, 0, ppn=0x30000)
    await env.step(fill=f)
    await env.idle(1)
    await env.step(fill=f)  # second fill of same key creates a duplicate way
    await env.idle(1)
    snap_multi = await env.step(queries=(Query(lane=0, vaddr=v),))
    check_dict(
        ut_check,
        "M-TABLE-REPLACE-MULTIHIT",
        0,
        snap_multi,
        {"valid": 1, "miss": 1},
    )
    # Conflicting entries must have been cleared: a single refill of the same
    # key then hits.  If duplicates survived, this query would still multi-hit.
    await env.idle(1)
    f2 = auto_fill(cfg, vpn, 0, ppn=0x30001)
    await env.step(fill=f2)
    snap_after = await env.step(queries=(Query(lane=0, vaddr=v),))
    check_dict(
        ut_check,
        "M-TABLE-REPLACE-MULTIHIT",
        0,
        snap_after,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v, 0, 0x30001)},
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-TABLE-RESET
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-TABLE-RESET")
async def test_table_reset_clear_recover_concurrent(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    await env.reset(cfg)
    v_old = page_vaddr(0x06000, 0x10)
    f_old = auto_fill(cfg, 0x06000, 0, ppn=0x40000)
    await env.step(fill=f_old)
    await _checked_requery(env, ut_check, "M-TABLE-RESET-CLEAR", cfg, 0, v_old, expected_hit=True, ppn=0x40000, fill=f_old)

    # Asynchronous reset clears old mappings without a clock edge.
    probe = await env.async_reset_probe()
    for lane in (0, 1, 2):
        check_dict(
            ut_check,
            "M-TABLE-RESET-CLEAR",
            lane,
            probe,
            {"valid": 0, "protect_valid": 0, "walk_valid": 0},
        )
    await env.reset(cfg)
    await _checked_requery(env, ut_check, "M-TABLE-RESET-CLEAR", cfg, 0, v_old, expected_hit=False)

    # Recover: new mapping writes and hits after reset/warmup; old stays gone.
    v_new = page_vaddr(0x06001, 0x20)
    f_new = auto_fill(cfg, 0x06001, 0, ppn=0x40001)
    await env.step(fill=f_new)
    s_new = await env.step(queries=(Query(lane=1, vaddr=v_new),))
    check_dict(
        ut_check,
        "M-TABLE-RESET-RECOVER",
        1,
        s_new,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v_new, 0, 0x40001), "protect_valid": 1, "protect_addr": expected_paddr(v_new, 0, 0x40001), "protect_mode": 1},
    )
    await _checked_requery(env, ut_check, "M-TABLE-RESET-RECOVER", cfg, 0, v_old, lane=2, expected_hit=False)

    # Concurrent delayed control + write: reset overrides pending write and
    # warmup drains the old fence so a post-release fill is not polluted.
    await env.reset(cfg)
    v_conc = page_vaddr(0x06100, 0x30)
    f_conc = auto_fill(cfg, 0x06100, 0, ppn=0x41000)
    await env.step(fill=f_conc)
    fence = Fence(
        io_sfence_valid=1,
        io_sfence_bits_rs1=1,
        io_sfence_bits_rs2=1,
        io_sfence_bits_addr=0,
    )
    await env.step(fence=fence)
    probe2 = await env.async_reset_probe()
    for lane in (0, 1, 2):
        check_dict(
            ut_check,
            "M-TABLE-RESET-CONCURRENT",
            lane,
            probe2,
            {"valid": 0, "protect_valid": 0, "walk_valid": 0},
        )
    await env.reset(cfg)
    v_post = page_vaddr(0x06101, 0x40)
    f_post = auto_fill(cfg, 0x06101, 0, ppn=0x41001)
    await env.step(fill=f_post)
    s_post = await env.step(queries=(Query(lane=0, vaddr=v_post),))
    check_dict(
        ut_check,
        "M-TABLE-RESET-CONCURRENT",
        0,
        s_post,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v_post, 0, 0x41001), "protect_valid": 1},
    )
    await _checked_requery(env, ut_check, "M-TABLE-RESET-CONCURRENT", cfg, 0, v_conc, lane=1, expected_hit=False)
    await env.finish(observe_cycles=1)
