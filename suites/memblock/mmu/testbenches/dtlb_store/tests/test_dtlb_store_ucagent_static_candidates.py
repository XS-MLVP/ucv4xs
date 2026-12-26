"""Directed experiments for the TLB_2 static review candidates.

Each node drives legal TLB_2 transactions and compares against the confirmed
P-LOOKUP/P-WALK contracts in ``docs/spec/design/TLB_2.md``.  Expectations are
derived from the confirmed component specification and design contracts, never
from DUT output.
"""

import pytest

from suites.memblock.mmu.testbenches.dtlb_store.tests.tlb2_helpers import (
    make_return,
    per_config,
    query,
    s1_gpa,
    s1_leaf_paddr,
)


def _sv39(**kw):
    return per_config(satp_mode=8, **kw)


def _vs_only(asid=0, vmid=0, **kw):
    return per_config(priv_virt=1, vsatp_mode=8, vsatp_asid=asid,
                      hgatp_mode=0, hgatp_vmid=vmid, **kw)


def _two_stage(asid=0x51, vmid=0x3, **kw):
    return per_config(priv_virt=1, vsatp_mode=8, vsatp_asid=asid,
                      hgatp_mode=8, hgatp_vmid=vmid, **kw)


def _rob_query(vaddr, rob, cmd=0):
    flag, value, is_former = rob
    return query(vaddr, cmd=cmd, fullva=vaddr, rob_idx_flag=flag,
                 rob_idx_value=value, rob_idx_is_former=is_former)


def _rob_pending(rob):
    flag, value, is_former = rob
    return {"flag": flag, "value": value, "is_former": is_former}


async def _fill_gpa_page(env, cfg, vaddr, gvpn=0x88000):
    return await env.cycle(
        config=cfg,
        ptw_resp=make_return(vaddr, gvpn, s2xlate=3, s1_asid=0x51,
                             s1_vmid=0x3, s2_vmid=0x3, s1_level=0,
                             s2_level=0, s2_gpf=1, get_gpa=0, pteidx=0xFF),
    )


async def _run_gpa_redirect_case(env, cfg, rob, vx, vy, redirect, cmd):
    await env.reset(config=cfg)
    await _fill_gpa_page(env, cfg, vx)
    alloc = await env.cycle(config=cfg, rob_pending=_rob_pending(rob),
                            query0=_rob_query(vx, rob, cmd=0))
    env.check("M-GPA-GETFLAG",
              expected={"walk_valid": 1, "walk_get_gpa": 1, "miss": 1},
              actual={"walk_valid": alloc["walk0"]["valid"],
                      "walk_get_gpa": alloc["walk0"]["get_gpa"],
                      "miss": alloc["reply0"]["miss"]})
    await env.cycle(config=cfg, rob_pending=_rob_pending(rob))
    await env.cycle(config=cfg, rob_pending=_rob_pending(rob),
                    query0=_rob_query(vx, (0, 6, 0), cmd=cmd),
                    query1=_rob_query(vx, (0, 6, 0), cmd=cmd))
    await env.cycle(config=cfg, rob_pending=_rob_pending(rob),
                    redirect=redirect)
    return await env.cycle(config=cfg, rob_pending=_rob_pending(rob),
                           query0=_rob_query(vy, rob, cmd=0))


@pytest.mark.scenario("SC-GPA")
@pytest.mark.asyncio
async def test_static_gpa_release_redirect_instruction_dual_lane(uca_dtlb_store_env, ut_check):
    """A matched redirect releases GPA occupancy even after instruction
    responses on both lanes when the ROB index is flushed (FC-GPA)."""
    env = uca_dtlb_store_env
    cfg = _two_stage()
    rob = (0, 5, 0)
    vx = 0x440123
    vy = 0x450123
    redirect = {"valid": 1, "level": 0, "rob_idx_flag": 0,
                "rob_idx_value": 2, "rob_idx_is_former": 0}

    control = await _run_gpa_redirect_case(env, cfg, rob, vx, vy,
                                            redirect, cmd=0)
    env.check("M-GPA-RELEASE",
              expected={"walk_valid": 1, "miss": 1, "walk_get_gpa": 0},
              actual={"walk_valid": control["walk0"]["valid"],
                      "miss": control["reply0"]["miss"],
                      "walk_get_gpa": control["walk0"]["get_gpa"]})

    probe = await _run_gpa_redirect_case(env, cfg, rob, vx, vy,
                                          redirect, cmd=2)
    env.check("M-GPA-RELEASE",
              expected={"walk_valid": 1, "miss": 1, "walk_get_gpa": 0},
              actual={"walk_valid": probe["walk0"]["valid"],
                      "miss": probe["reply0"]["miss"],
                      "walk_get_gpa": probe["walk0"]["get_gpa"]})
    env.finish(ut_check=ut_check, matrix_id="M-GPA-RELEASE")


@pytest.mark.scenario("SC-GPADDR")
@pytest.mark.asyncio
async def test_static_gpaddr_table_hit_after_refill(uca_dtlb_store_env, ut_check):
    """A table hit must return gpaddr from the refilled entry's page number
    and offset without a same-cycle PTW broadcast (FC-GPADDR)."""
    env = uca_dtlb_store_env
    cfg = _sv39(satp_asid=0x11)
    await env.reset(config=cfg)
    v = 0x100123
    g = 0x12345
    await env.cycle(
        config=cfg,
        ptw_resp=make_return(v, g, s2xlate=0, s1_asid=0x11,
                             s1_level=0, pbmt=1, get_gpa=0),
    )
    await env.cycle(config=cfg)
    r = await env.cycle(config=cfg, query0=query(v, cmd=0, fullva=v))
    env.check("M-GPADDR-LEAF",
              expected={"paddr_0": s1_leaf_paddr(g, v), "miss": 0,
                        "is_for_vs_nonleaf_pte": 0},
              actual={"paddr_0": r["reply0"]["paddr_0"],
                      "miss": r["reply0"]["miss"],
                      "is_for_vs_nonleaf_pte":
                          r["reply0"]["is_for_vs_nonleaf_pte"]})
    env.check("M-GPADDR-LEAF",
              expected={"gpaddr_0": s1_gpa(g, v & 0xFFF)},
              actual={"gpaddr_0": r["reply0"]["gpaddr_0"]})
    env.finish(ut_check=ut_check, matrix_id="M-GPADDR-LEAF")


@pytest.mark.scenario("SC-GPADDR")
@pytest.mark.asyncio
async def test_static_gpaddr_fake_pte_level1_index(uca_dtlb_store_env, ut_check):
    """A fake (v=0) VS-stage PTE returned at level 1 must index gpaddr with
    VPN[0] (level minus one), not the forced Sv39 top-level index (FC-GPADDR)."""
    env = uca_dtlb_store_env
    cfg = _vs_only(asid=0x22, vmid=0x5)
    await env.reset(config=cfg)
    vpn0 = 0x1A5
    vpn1 = 0x0B6
    vpn2 = 0x0C3
    v = (vpn2 << 30) | (vpn1 << 21) | (vpn0 << 12) | 0x45
    g = (0x12345 << 9) | vpn0
    r = await env.cycle(
        config=cfg,
        query0=query(v, cmd=0, fullva=v),
        ptw_resp=make_return(v, g, s2xlate=1, s1_asid=0x22,
                             s1_vmid=0x5, s1_level=1,
                             r=0, w=0, x=0, a=0, u=1, d=0, s1_v=0,
                             get_gpa=1),
    )
    env.check("M-GPADDR-LEAF",
              expected={"is_for_vs_nonleaf_pte": 1, "miss": 0, "pf_ld": 0},
              actual={"is_for_vs_nonleaf_pte":
                          r["reply0"]["is_for_vs_nonleaf_pte"],
                      "miss": r["reply0"]["miss"],
                      "pf_ld": r["reply0"]["pf_ld"]})
    env.check("M-GPADDR-LEAF",
              expected={"gpaddr_0": s1_gpa(g, vpn0 << 3)},
              actual={"gpaddr_0": r["reply0"]["gpaddr_0"]})
    env.finish(ut_check=ut_check, matrix_id="M-GPADDR-LEAF")


@pytest.mark.scenario("SC-REFILL")
@pytest.mark.asyncio
async def test_static_refill_back_to_back_broadcasts_both_hit(uca_dtlb_store_env, ut_check):
    """Two consecutive eligible ordinary broadcasts for distinct pages must
    both be retained and hit on later queries (FC-REFILL)."""
    env = uca_dtlb_store_env
    cfg = _sv39(satp_asid=0x41)
    await env.reset(config=cfg)
    va = 0x110123
    ga = 0x11100
    vb = 0x120456
    gb = 0x22200
    await env.cycle(config=cfg,
                    ptw_resp=make_return(va, ga, s2xlate=0, s1_asid=0x41,
                                         s1_level=0, pbmt=0, get_gpa=0))
    await env.cycle(config=cfg,
                    ptw_resp=make_return(vb, gb, s2xlate=0, s1_asid=0x41,
                                         s1_level=0, pbmt=0, get_gpa=0))
    await env.cycle(config=cfg)
    await env.cycle(config=cfg)
    ra = await env.cycle(config=cfg, query0=query(va, cmd=0, fullva=va))
    env.check("M-REFILL-WRITE",
              expected={"miss": 0, "walk_valid": 0,
                        "paddr_0": s1_leaf_paddr(ga, va)},
              actual={"miss": ra["reply0"]["miss"],
                      "walk_valid": ra["walk0"]["valid"],
                      "paddr_0": ra["reply0"]["paddr_0"]})
    rb = await env.cycle(config=cfg, query0=query(vb, cmd=0, fullva=vb))
    env.check("M-REFILL-WRITE",
              expected={"miss": 0, "walk_valid": 0,
                        "paddr_0": s1_leaf_paddr(gb, vb)},
              actual={"miss": rb["reply0"]["miss"],
                      "walk_valid": rb["walk0"]["valid"],
                      "paddr_0": rb["reply0"]["paddr_0"]})
    env.finish(ut_check=ut_check, matrix_id="M-REFILL-WRITE")
