"""Legal closure tests for previously unhit functional coverage bins.

Each node drives real native TLB_2 queries/broadcasts, compares an independent
P-PIPE/P-LOOKUP/P-WALK expectation through ``ut_check``, and reconciles the
offered/responded ledger in ``finish``.
"""

import pytest

from suites.memblock.mmu.testbenches.dtlb_store.tests.tlb2_helpers import (
    MASK36,
    MASK48,
    make_return,
    per_config,
    query,
    s1_leaf_paddr,
)


def _sv39(**kwargs):
    return per_config(satp_mode=8, **kwargs)


def _two_stage(asid=0x51, vmid=0x3, **kwargs):
    return per_config(priv_virt=1, vsatp_mode=8, vsatp_asid=asid,
                      hgatp_mode=8, hgatp_vmid=vmid, **kwargs)


def _pmp_expected(prefetch, hyperinst, dmode, spvp):
    return dmode if (prefetch or not hyperinst) else spvp


def _exc(**overrides):
    out = {key: 0 for key in ("gpf_ld", "gpf_st", "pf_ld", "pf_st",
                              "af_ld", "af_st")}
    out.update(overrides)
    return out


def _exc_actual(resp, lane=0):
    reply = resp[f"reply{lane}"]
    return {key: reply[key] for key in ("gpf_ld", "gpf_st", "pf_ld",
                                        "pf_st", "af_ld", "af_st")}


def _hit_expected(paddr, pbmt=0, **overrides):
    out = {"paddr_0": paddr, "pbmt_0": pbmt, "miss": 0}
    out.update(_exc(**overrides))
    return out


def _hit_actual(resp, lane=0):
    reply = resp[f"reply{lane}"]
    keys = ("paddr_0", "pbmt_0", "miss", "gpf_ld", "gpf_st", "pf_ld",
            "pf_st", "af_ld", "af_st")
    return {key: reply[key] for key in keys}


def _walk_actual(resp, lane=0):
    walk = resp[f"walk{lane}"]
    return {
        "walk_valid": walk["valid"],
        "walk_vpn": walk["vpn"],
        "walk_s2xlate": walk["s2xlate"],
        "walk_get_gpa": walk["get_gpa"],
        "walk_from_hw_prefetch": walk["from_hw_prefetch"],
        "miss": resp[f"reply{lane}"]["miss"],
    }


def _walk_expected(valid, vpn, s2xlate=0, get_gpa=0, prefetch=0, miss=0):
    return {
        "walk_valid": int(valid),
        "walk_vpn": vpn,
        "walk_s2xlate": s2xlate,
        "walk_get_gpa": get_gpa,
        "walk_from_hw_prefetch": prefetch,
        "miss": miss,
    }


@pytest.mark.scenario("SC-PIPE-ALIGN")
@pytest.mark.asyncio
async def test_closure_pipe_lane1_kill_and_pmp_mode3(uca_dtlb_store_env, ut_check):
    env = uca_dtlb_store_env
    cfg = per_config(priv_dmode=3, priv_spvp=0)
    await env.reset(config=cfg)
    v = 0x2A500
    r = await env.cycle(
        config=cfg,
        query1=query(v, cmd=1, fullva=v, kill=1),
    )
    env.check(
        "M-PIPE-ALIGN-VALID",
        expected={
            "reply0_valid": 0, "protect0_valid": 0,
            "reply1_valid": 1, "reply1_paddr": v & MASK48,
            "protect1_valid": 1, "protect1_addr": v & MASK48,
            "protect1_cmd": 1,
        },
        actual={
            "reply0_valid": r["reply0"]["valid"],
            "protect0_valid": r["protect0"]["valid"],
            "reply1_valid": r["reply1"]["valid"],
            "reply1_paddr": r["reply1"]["paddr_0"],
            "protect1_valid": r["protect1"]["valid"],
            "protect1_addr": r["protect1"]["addr"],
            "protect1_cmd": r["protect1"]["cmd"],
        },
    )
    env.check(
        "M-PIPE-ALIGN-PMPMODE",
        expected={"pmp1": _pmp_expected(0, 0, 3, 0)},
        actual={"pmp1": r["protect1"]["pmp_mode"]},
    )
    env.check(
        "M-PIPE-ALIGN-KILL",
        expected={"reply1_valid": 1, "protect1_valid": 1},
        actual={"reply1_valid": r["reply1"]["valid"],
                "protect1_valid": r["protect1"]["valid"]},
    )
    env.check(
        "M-PIPE-ALIGN-EMPTY",
        expected={"walk0_valid": 0, "walk1_valid": 0},
        actual={"walk0_valid": r["walk0"]["valid"],
                "walk1_valid": r["walk1"]["valid"]},
    )
    env.finish(ut_check=ut_check, matrix_id="M-PIPE-ALIGN-VALID")


@pytest.mark.scenario("SC-ADDR-SELECT")
@pytest.mark.asyncio
async def test_closure_addr_store_modes(uca_dtlb_store_env, ut_check):
    env = uca_dtlb_store_env
    cfg48 = per_config(satp_mode=9, satp_asid=0x11)
    await env.reset(config=cfg48)
    v = 0x220345
    g = 0x22222
    r = await env.cycle(
        config=cfg48,
        query0=query(v, cmd=1, fullva=v),
        ptw_resp=make_return(v, g, s2xlate=0, s1_asid=0x11,
                             s1_level=0, pbmt=1, get_gpa=1),
    )
    env.check(
        "M-ADDR-MODE",
        expected={"paddr_0": s1_leaf_paddr(g, v), "miss": 0, "pbmt_0": 1},
        actual={key: r["reply0"][key] for key in ("paddr_0", "miss",
                                                  "pbmt_0")},
    )

    cfg_two = _two_stage(asid=0x31, vmid=0x7)
    await env.reset(config=cfg_two)
    v2 = 0x330345
    g2 = 0x33333
    r2 = await env.cycle(
        config=cfg_two,
        query0=query(v2, cmd=1, fullva=v2),
        ptw_resp=make_return(v2, g2, s2xlate=3, s1_asid=0x31,
                             s1_vmid=0x7, s2_vmid=0x7, s1_level=0,
                             s2_level=0, get_gpa=1),
    )
    env.check(
        "M-ADDR-MODE",
        expected={"paddr_0": s1_leaf_paddr(g2, v2), "miss": 0},
        actual={key: r2["reply0"][key] for key in ("paddr_0", "miss")},
    )
    env.finish(ut_check=ut_check, matrix_id="M-ADDR-MODE")


@pytest.mark.scenario("SC-PRECHECK")
@pytest.mark.asyncio
async def test_closure_precheck_enabled_canonical(uca_dtlb_store_env, ut_check):
    env = uca_dtlb_store_env
    cfg = _sv39(satp_asid=0x11)
    await env.reset(config=cfg)
    v = 0x15000
    g = 0x15000
    r = await env.cycle(
        config=cfg,
        query0=query(v, cmd=0, fullva=v, checkfullva=1),
        ptw_resp=make_return(v, g, s2xlate=0, s1_asid=0x11,
                             s1_level=0, get_gpa=1),
    )
    env.check("M-PRECHECK-FAULTS", expected=_exc(),
              actual=_exc_actual(r, 0))
    env.check(
        "M-PRECHECK-SUPPRESS",
        expected={"paddr_0": s1_leaf_paddr(g, v), "miss": 0,
                  "pbmt_0": 0, "va_need_ext": 1,
                  "is_for_vs_nonleaf_pte": 0},
        actual={
            "paddr_0": r["reply0"]["paddr_0"],
            "miss": r["reply0"]["miss"],
            "pbmt_0": r["reply0"]["pbmt_0"],
            "va_need_ext": r["reply0"]["va_need_ext"],
            "is_for_vs_nonleaf_pte": r["reply0"]["is_for_vs_nonleaf_pte"],
        },
    )
    env.finish(ut_check=ut_check, matrix_id="M-PRECHECK-FAULTS")


@pytest.mark.scenario("SC-MATCH")
@pytest.mark.asyncio
async def test_closure_match_write_and_priority(uca_dtlb_store_env, ut_check):
    env = uca_dtlb_store_env
    cfg = _sv39(satp_asid=0x21)
    await env.reset(config=cfg)

    va = 0x113123
    ga = 0x11300
    ra = await env.cycle(
        config=cfg,
        query0=query(va, cmd=0, fullva=va),
        ptw_resp=make_return(va, ga, s2xlate=0, s1_asid=0x21,
                             s1_level=0, pbmt=1, get_gpa=0),
    )
    env.check("M-MATCH-HIT",
              expected=_hit_expected(s1_leaf_paddr(ga, va), pbmt=1),
              actual=_hit_actual(ra, 0))

    vb = 0x633123
    await env.cycle(
        config=cfg,
        ptw_resp=make_return(vb, 0x633000, s2xlate=0, s1_asid=0x21,
                             s1_level=1, pbmt=0, get_gpa=0),
    )
    gb_bypass = 0x2B3000
    rb = await env.cycle(
        config=cfg,
        query0=query(vb, cmd=0, fullva=vb),
        ptw_resp=make_return(vb, gb_bypass, s2xlate=0, s1_asid=0x21,
                             s1_level=1, pbmt=2, get_gpa=1),
    )
    vpnb = (vb >> 12) & ((1 << 38) - 1)
    ppnb = ((gb_bypass & MASK36) & ~0x1FF) | (vpnb & 0x1FF)
    paddrb = ((ppnb << 12) | (vb & 0xFFF)) & MASK48
    env.check("M-MATCH-HIT",
              expected=_hit_expected(paddrb, pbmt=2),
              actual=_hit_actual(rb, 0))

    vc = 0x311123
    gc = 0x31100
    await env.cycle(
        config=cfg,
        ptw_resp=make_return(vc, gc, s2xlate=0, s1_asid=0x21,
                             s1_level=0, pbmt=3, get_gpa=0),
    )
    vd = 0x322123
    rc = await env.cycle(
        config=cfg,
        query0=query(vc, cmd=0, fullva=vc),
        ptw_resp=make_return(vd, 0x32200, s2xlate=0, s1_asid=0x21,
                             s1_level=0, pbmt=0, get_gpa=1),
    )
    env.check("M-MATCH-MISS",
              expected=_hit_expected(s1_leaf_paddr(gc, vc), pbmt=3),
              actual=_hit_actual(rc, 0))

    ve = 0x333123
    vf = 0x344123
    re = await env.cycle(
        config=cfg,
        query0=query(ve, cmd=0, fullva=ve),
        ptw_resp=make_return(vf, 0x34400, s2xlate=0, s1_asid=0x21,
                             s1_level=0, pbmt=0, get_gpa=0),
    )
    vpne = (ve >> 12) & ((1 << 38) - 1)
    env.check(
        "M-MATCH-MISS",
        expected={"miss": 1, "walk_valid": 1, "walk_vpn": vpne},
        actual={"miss": re["reply0"]["miss"],
                "walk_valid": re["walk0"]["valid"],
                "walk_vpn": re["walk0"]["vpn"]},
    )
    rf = await env.cycle(
        config=cfg,
        query0=query(vf, cmd=0, fullva=vf),
    )
    env.check("M-MATCH-HIT",
              expected=_hit_expected(s1_leaf_paddr(0x34400, vf), pbmt=0),
              actual=_hit_actual(rf, 0))
    env.finish(ut_check=ut_check, matrix_id="M-MATCH-HIT")


@pytest.mark.scenario("SC-REFILL")
@pytest.mark.asyncio
async def test_closure_refill_lane1_suppression(uca_dtlb_store_env, ut_check):
    env = uca_dtlb_store_env
    cfg = _sv39(satp_asid=0x41)
    await env.reset(config=cfg)
    vc = 0x155123
    vpnc = (vc >> 12) & ((1 << 38) - 1)
    rc = await env.cycle(
        config=cfg,
        query1=query(vc, cmd=0, fullva=vc, kill=1),
    )
    env.check("M-REFILL-SUPPRESS",
              expected=_walk_expected(False, vpnc, miss=1),
              actual=_walk_actual(rc, 1))
    env.check("M-REFILL-SUPPRESS",
              expected={"lane0_reply_valid": 0,
                        "lane0_protect_valid": 0},
              actual={"lane0_reply_valid": rc["reply0"]["valid"],
                      "lane0_protect_valid": rc["protect0"]["valid"]})

    vm = 0x166123
    vpnm = (vm >> 12) & ((1 << 38) - 1)
    gm = 0x66000
    rm = await env.cycle(
        config=cfg,
        query1=query(vm, cmd=0, fullva=vm),
        ptw_resp=make_return(vm, gm, s2xlate=0, s1_asid=0x41,
                             s1_level=0, get_gpa=1),
    )
    env.check(
        "M-REFILL-SUPPRESS",
        expected={**_walk_expected(False, vpnm, miss=0),
                  **_hit_expected(s1_leaf_paddr(gm, vm), pbmt=0)},
        actual={**_walk_actual(rm, 1), **_hit_actual(rm, 1)},
    )
    env.finish(ut_check=ut_check, matrix_id="M-REFILL-SUPPRESS")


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
                             s2_level=0, s2_gpf=1, get_gpa=0,
                             pteidx=0xFF),
    )


async def _gpa_query(env, cfg, vaddr, rob=(0, 5, 0), cmd=0,
                     rob_pending=None, redirect=None):
    pending = rob if rob_pending is None else rob_pending
    return await env.cycle(
        config=cfg,
        rob_pending=_rob_pending(pending),
        redirect=redirect,
        query0=_rob_query(vaddr, rob, cmd=cmd),
    )


@pytest.mark.scenario("SC-GPA")
@pytest.mark.asyncio
async def test_closure_gpa_redirect_crosses(uca_dtlb_store_env, ut_check):
    env = uca_dtlb_store_env
    cfg = _two_stage()
    rob = (0, 5, 0)

    await env.reset(config=cfg)
    v = 0x440123
    vpn = (v >> 12) & ((1 << 38) - 1)
    r0 = await _gpa_query(
        env, cfg, v, rob=rob, rob_pending=rob,
        redirect={"valid": 1, "level": 0, "rob_idx_flag": 0,
                  "rob_idx_value": 7, "rob_idx_is_former": 0},
    )
    env.check(
        "M-GPA-ROB",
        expected={"walk_valid": 1, "walk_vpn": vpn, "walk_get_gpa": 0,
                  "miss": 1},
        actual={"walk_valid": r0["walk0"]["valid"],
                "walk_vpn": r0["walk0"]["vpn"],
                "walk_get_gpa": r0["walk0"]["get_gpa"],
                "miss": r0["reply0"]["miss"]},
    )

    await env.reset(config=cfg)
    vx = 0x450123
    vy = 0x460123
    await _fill_gpa_page(env, cfg, vx)
    alloc = await _gpa_query(env, cfg, vx, rob=rob, rob_pending=rob)
    env.check(
        "M-GPA-GETFLAG",
        expected={"walk_valid": 1, "walk_get_gpa": 1, "miss": 1},
        actual={"walk_valid": alloc["walk0"]["valid"],
                "walk_get_gpa": alloc["walk0"]["get_gpa"],
                "miss": alloc["reply0"]["miss"]},
    )
    await env.cycle(config=cfg, rob_pending=_rob_pending(rob))
    ry = await _gpa_query(
        env, cfg, vy, rob=(0, 6, 0), rob_pending=rob,
        redirect={"valid": 1, "level": 0, "rob_idx_flag": 0,
                  "rob_idx_value": 2, "rob_idx_is_former": 0},
    )
    env.check(
        "M-GPA-OCCUPY",
        expected={"reply_valid": 1, "protect_valid": 1, "miss": 1,
                  "protect_cmd": 0, "same_addr": True},
        actual={"reply_valid": ry["reply0"]["valid"],
                "protect_valid": ry["protect0"]["valid"],
                "miss": ry["reply0"]["miss"],
                "protect_cmd": ry["protect0"]["cmd"],
                "same_addr": ry["reply0"]["paddr_0"] == ry["protect0"]["addr"]},
    )
    probe = await _gpa_query(env, cfg, vy, rob=rob, rob_pending=rob)
    env.check(
        "M-GPA-RELEASE",
        expected={"walk_valid": 1, "miss": 1},
        actual={"walk_valid": probe["walk0"]["valid"],
                "miss": probe["reply0"]["miss"]},
    )

    await env.reset(config=cfg)
    vx2 = 0x470123
    await _fill_gpa_page(env, cfg, vx2)
    alloc2 = await _gpa_query(env, cfg, vx2, rob=rob, rob_pending=rob)
    env.check(
        "M-GPA-GETFLAG",
        expected={"walk_valid": 1, "walk_get_gpa": 1, "miss": 1},
        actual={"walk_valid": alloc2["walk0"]["valid"],
                "walk_get_gpa": alloc2["walk0"]["get_gpa"],
                "miss": alloc2["reply0"]["miss"]},
    )
    await env.cycle(config=cfg, rob_pending=_rob_pending(rob))
    r_inst = await _gpa_query(
        env, cfg, vx2, rob=(0, 6, 0), rob_pending=rob, cmd=2,
        redirect={"valid": 1, "level": 0, "rob_idx_flag": 0,
                  "rob_idx_value": 2, "rob_idx_is_former": 0},
    )
    env.check(
        "M-GPA-ROB",
        expected={
            "reply0_valid": 1,
            "protect0_valid": 1,
            "reply0_paddr": s1_leaf_paddr(0x88000, vx2),
            "protect0_addr": s1_leaf_paddr(0x88000, vx2),
            "protect0_cmd": 2,
        },
        actual={
            "reply0_valid": r_inst["reply0"]["valid"],
            "protect0_valid": r_inst["protect0"]["valid"],
            "reply0_paddr": r_inst["reply0"]["paddr_0"],
            "protect0_addr": r_inst["protect0"]["addr"],
            "protect0_cmd": r_inst["protect0"]["cmd"],
        },
    )
    env.finish(ut_check=ut_check, matrix_id="M-GPA-ROB")


@pytest.mark.scenario("SC-GPA")
@pytest.mark.asyncio
async def test_closure_gpa_multi_hit_release(uca_dtlb_store_env, ut_check):
    env = uca_dtlb_store_env
    cfg = _two_stage()
    rob = (0, 5, 0)
    await env.reset(config=cfg)

    vx = 0x520123
    vz = 0x530123
    await env.cycle(
        config=cfg,
        ptw_resp=make_return(vx, 0x88000, s2xlate=3, s1_asid=0x51,
                             s1_vmid=0x3, s2_vmid=0x3, s1_level=0,
                             s2_level=0, get_gpa=0, pteidx=0xFF),
    )
    await env.cycle(config=cfg)
    await env.cycle(
        config=cfg,
        ptw_resp=make_return(vx, 0x88000, s2xlate=3, s1_asid=0x51,
                             s1_vmid=0x3, s2_vmid=0x3, s1_level=0,
                             s2_level=0, get_gpa=0, pteidx=0xFF),
    )
    await env.cycle(config=cfg)
    await _fill_gpa_page(env, cfg, vz)
    alloc = await _gpa_query(env, cfg, vz, rob=rob, rob_pending=rob)
    env.check(
        "M-GPA-GETFLAG",
        expected={"walk_valid": 1, "walk_get_gpa": 1, "miss": 1},
        actual={"walk_valid": alloc["walk0"]["valid"],
                "walk_get_gpa": alloc["walk0"]["get_gpa"],
                "miss": alloc["reply0"]["miss"]},
    )
    await env.cycle(config=cfg, rob_pending=_rob_pending(rob))
    rx = await _gpa_query(env, cfg, vx, rob=rob, rob_pending=rob)
    env.check(
        "M-GPA-RELEASE",
        expected={"reply0_valid": 1, "protect0_valid": 1,
                  "protect0_cmd": 0},
        actual={"reply0_valid": rx["reply0"]["valid"],
                "protect0_valid": rx["protect0"]["valid"],
                "protect0_cmd": rx["protect0"]["cmd"]},
    )
    probe = await _gpa_query(env, cfg, 0x540123, rob=rob,
                             rob_pending=rob)
    env.check(
        "M-GPA-RELEASE",
        expected={"walk_valid": 1, "miss": 1},
        actual={"walk_valid": probe["walk0"]["valid"],
                "miss": probe["reply0"]["miss"]},
    )
    env.finish(ut_check=ut_check, matrix_id="M-GPA-RELEASE")
