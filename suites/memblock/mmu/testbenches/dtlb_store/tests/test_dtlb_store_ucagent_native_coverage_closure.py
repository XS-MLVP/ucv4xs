"""Native-coverage closure tests for TLB_2.

These nodes add legal stimulus for RTL behaviour that the earlier scenarios
did not reach: filling every way of the 48-entry fully-associative table
through the tree replacement history, driving complementary entry payloads,
and exercising lane-1 virtualisation / precheck / S2-only paths.

Expected values come from the confirmed component specification
(``TLB_2/component_spec.md`` P-PIPE, P-LOOKUP, P-WALK, appendix A/B) and the
design/verification contracts in ``docs/spec``.  No expectation reads DUT
internal state.
"""

import pytest

from suites.memblock.mmu.testbenches.dtlb_store.tests.tlb2_helpers import (
    MASK44,
    MASK48,
    MASK50,
    MASK64,
    make_return,
    per_config,
    query,
    s1_leaf_paddr,
    s2_leaf_paddr,
)


def _sv39(**kw):
    return per_config(satp_mode=8, **kw)


def _vs_only(asid=0x22, vmid=0x5, **kw):
    return per_config(priv_virt=1, vsatp_mode=8, vsatp_asid=asid,
                      hgatp_mode=0, hgatp_vmid=vmid, **kw)


def _s2_only(vmid=0x7, **kw):
    return per_config(priv_virt=1, vsatp_mode=0, hgatp_mode=8,
                      hgatp_vmid=vmid, **kw)


def _exc(**overrides):
    out = {key: 0 for key in ("gpf_ld", "gpf_st", "pf_ld", "pf_st",
                              "af_ld", "af_st")}
    out.update(overrides)
    return out


def _exc_actual(resp, lane=0):
    reply = resp[f"reply{lane}"]
    return {key: reply[key] for key in ("gpf_ld", "gpf_st", "pf_ld",
                                        "pf_st", "af_ld", "af_st")}


def _pages(count, xor_const, xor_gv):
    pages = []
    for i in range(count):
        vpn = ((i * 0x010101) ^ xor_const) & 0x7FFFFFF
        va = (vpn << 12) | ((i * 0x3B) & 0xFFF)
        gv = ((i * 0x020203) ^ xor_gv) & MASK44
        pages.append((va, gv, i & 3))
    return pages


async def _fill_spaced(env, cfg, pages, *, asid, payload_kw,
                       s2xlate=0, s1_level=0):
    """Fill one page per pair of cycles so the replacement history advances.

    One idle cycle between Return broadcasts lets the one-cycle touch pipeline
    update the 47-bit tree history before the next write-way selection.
    """
    for va, gv, pbmt in pages:
        kw = dict(s2xlate=s2xlate, s1_asid=asid, s1_level=s1_level,
                  pbmt=pbmt, get_gpa=0)
        kw.update(payload_kw)
        await env.cycle(config=cfg, ptw_resp=make_return(va, gv, **kw))
        await env.cycle(config=cfg)
    await env.cycle(config=cfg)


async def _check_capacity(env, ut_check, cfg, pages, matrix_id):
    """Query every page and check the 48-entry capacity invariant.

    The replacement order is implementation-defined, so the independent
    oracle is: exactly 48 of the 64 distinct filled pages are retained, each
    reported hit returns the translation that was written for that page, and
    each miss reports the queried VPN on its Walk.  The query lanes alternate
    so both requestor lanes are exercised.
    """
    hit_records = []
    miss_records = []
    bad = []
    for i, (va, gv, pbmt) in enumerate(pages):
        lane = i & 1
        resp = await env.cycle(
            config=cfg,
            **{f"query{lane}": query(va, cmd=0, fullva=va)},
        )
        reply = resp[f"reply{lane}"]
        walk = resp[f"walk{lane}"]
        protect = resp[f"protect{lane}"]
        other = 1 - lane
        if resp[f"reply{other}"]["valid"] or resp[f"protect{other}"]["valid"]:
            bad.append({"page": i, "issue": "other_lane_valid"})
        if protect["valid"] != reply["valid"]:
            bad.append({"page": i, "issue": "protect_valid_mismatch"})
        if reply["valid"] and protect["cmd"] != 0:
            bad.append({"page": i, "issue": "protect_cmd_mismatch"})
        if reply["miss"] == 0:
            hit_records.append(
                (i, reply["paddr_0"], reply["pbmt_0"], walk["valid"]))
        else:
            vpn = (va >> 12) & ((1 << 38) - 1)
            miss_records.append(
                (i, reply["valid"], walk["valid"], walk["vpn"], vpn))
    expected_hits = [
        (i, s1_leaf_paddr(pages[i][1], pages[i][0]), pages[i][2], 0)
        for i, *_ in hit_records
    ]
    expected_misses = [
        (i, 1, 1, vpn, vpn)
        for i, _v, _w, _wv, vpn in miss_records
    ]
    env.check(
        matrix_id,
        expected={
            "hit_count": 48,
            "miss_count": 16,
            "hits": expected_hits,
            "misses": expected_misses,
            "bad": [],
        },
        actual={
            "hit_count": len(hit_records),
            "miss_count": len(miss_records),
            "hits": hit_records,
            "misses": miss_records,
            "bad": bad,
        },
    )


@pytest.mark.scenario("SC-REFILL")
@pytest.mark.asyncio
async def test_native_fill_all_ways_capacity_and_replacement(uca_dtlb_store_env, ut_check):
    """Filling 64 distinct pages through the tree history exercises every
    one of the 48 ways and checks the capacity/replacement invariant."""
    env = uca_dtlb_store_env
    cfg = _sv39(satp_asid=0x41)
    await env.reset(config=cfg)
    pages = _pages(64, 0x2A5A5, 0xABCDE)
    await _fill_spaced(
        env, cfg, pages, asid=0x41,
        payload_kw={"valididx": 0xFF, "pteidx": 0xFF},
    )
    await _check_capacity(env, ut_check, cfg, pages, "M-REFILL-WRITE")

    # Lane-0-only hit followed by idle cycles: the replacement history must
    # take the lane-0 touch path without a lane-1 or refill touch.
    await env.reset(config=cfg)
    va = 0x770123
    gv = 0x77000
    await env.cycle(
        config=cfg,
        ptw_resp=make_return(va, gv, s2xlate=0, s1_asid=0x41, s1_level=0,
                             pbmt=0, get_gpa=0, valididx=0xFF, pteidx=0xFF),
    )
    for _ in range(2):
        await env.cycle(config=cfg)
    rh = await env.cycle(config=cfg, query0=query(va, cmd=0, fullva=va))
    for _ in range(5):
        await env.cycle(config=cfg)
    env.check(
        "M-REFILL-WRITE",
        expected={"miss": 0, "paddr_0": s1_leaf_paddr(gv, va),
                  "walk_valid": 0},
        actual={"miss": rh["reply0"]["miss"],
                "paddr_0": rh["reply0"]["paddr_0"],
                "walk_valid": rh["walk0"]["valid"]},
    )
    env.finish(ut_check=ut_check, matrix_id="M-REFILL-WRITE")


@pytest.mark.scenario("SC-REFILL")
@pytest.mark.asyncio
async def test_native_fill_all_ways_toggle_patterns(uca_dtlb_store_env, ut_check):
    """Two complementary fill rounds over all 48 ways toggle entry payload
    bits in both directions while preserving the capacity invariant."""
    env = uca_dtlb_store_env
    cfg = _sv39(satp_asid=0x41)
    await env.reset(config=cfg)
    high_pages = _pages(64, 0x2A5A5, 0xFFFFFFFFFFF)
    await _fill_spaced(
        env, cfg, high_pages, asid=0x41,
        payload_kw={
            "s1_vmid": 0x3FFF, "s1_n": 0,
            "r": 1, "w": 1, "x": 1, "u": 1, "a": 1, "d": 1, "g": 1,
            "s2_pbmt": 3, "s2_n": 0, "s2_gpf": 1, "s2_gaf": 1,
            "valididx": 0xFF, "pteidx": 0xFF,
        },
    )
    await _check_capacity(env, ut_check, cfg, high_pages, "M-REFILL-WRITE")

    await env.reset(config=cfg)
    low_pages = _pages(64, 0x5A5A5, 0x00000000000)
    await _fill_spaced(
        env, cfg, low_pages, asid=0x0000,
        payload_kw={
            "s1_vmid": 0x0000, "s1_n": 0, "s1_v": 0,
            "s1_pf": 1, "s1_af": 1,
            "r": 0, "w": 0, "x": 0, "u": 0, "a": 0, "d": 0, "g": 0,
            "s2_pbmt": 0, "s2_n": 0, "s2_gpf": 0, "s2_gaf": 0,
            "valididx": 0x00, "pteidx": 0x00,
        },
    )
    env.finish(ut_check=ut_check, matrix_id="M-REFILL-WRITE")


@pytest.mark.scenario("SC-PRECHECK")
@pytest.mark.asyncio
async def test_native_lane1_precheck_faults(uca_dtlb_store_env, ut_check):
    """Lane-1 precheck PF/GPF/AF faults select the command exception bits and
    suppress public miss / address-extension requests."""
    # Sv39 non-canonical fullva -> PF on lane 1.
    env = uca_dtlb_store_env
    cfg_pf = _sv39(satp_asid=0x11)
    await env.reset(config=cfg_pf)
    fullva_pf = (1 << 50) | 0x1234
    for cmd, exp in ((0, _exc(pf_ld=1)), (1, _exc(pf_st=1)),
                     (2, _exc())):
        resp = await env.cycle(
            config=cfg_pf,
            query1=query(0x1234, cmd=cmd, fullva=fullva_pf, checkfullva=1),
        )
        env.check("M-PRECHECK-FAULTS", expected=exp,
                  actual=_exc_actual(resp, 1))
        env.check(
            "M-PRECHECK-SUPPRESS",
            expected={"reply_valid": 1, "protect_valid": 1, "cmd": cmd,
                      "miss": 0, "va_need_ext": 0,
                      "is_for_vs_nonleaf_pte": 0,
                      "lane0_valid": 0},
            actual={"reply_valid": resp["reply1"]["valid"],
                    "protect_valid": resp["protect1"]["valid"],
                    "cmd": resp["protect1"]["cmd"],
                    "miss": resp["reply1"]["miss"],
                    "va_need_ext": resp["reply1"]["va_need_ext"],
                    "is_for_vs_nonleaf_pte":
                        resp["reply1"]["is_for_vs_nonleaf_pte"],
                    "lane0_valid": resp["reply0"]["valid"]},
        )
        exp_gpa = (fullva_pf & ((1 << 51) - 1)) if cmd == 2 else fullva_pf
        env.check("M-PRECHECK-FAULTS",
                  expected={"gpaddr_0": exp_gpa},
                  actual={"gpaddr_0": resp["reply1"]["gpaddr_0"]})

    # S2-only Sv39x4 high bits -> GPF on lane 1.
    cfg_gpf = _s2_only(vmid=0x7)
    await env.reset(config=cfg_gpf)
    fullva_gpf = (1 << 50) | 0x2468
    for cmd, exp in ((0, _exc(gpf_ld=1)), (1, _exc(gpf_st=1)),
                     (2, _exc())):
        resp = await env.cycle(
            config=cfg_gpf,
            query1=query(0x2468, cmd=cmd, fullva=fullva_gpf, checkfullva=1),
        )
        env.check("M-PRECHECK-FAULTS", expected=exp,
                  actual=_exc_actual(resp, 1))
        env.check(
            "M-PRECHECK-SUPPRESS",
            expected={"reply_valid": 1, "protect_valid": 1, "cmd": cmd,
                      "miss": 0, "va_need_ext": 0},
            actual={"reply_valid": resp["reply1"]["valid"],
                    "protect_valid": resp["protect1"]["valid"],
                    "cmd": resp["protect1"]["cmd"],
                    "miss": resp["reply1"]["miss"],
                    "va_need_ext": resp["reply1"]["va_need_ext"]},
        )
        exp_gpa = (fullva_gpf & ((1 << 51) - 1)) if cmd == 2 else fullva_gpf
        env.check("M-PRECHECK-FAULTS",
                  expected={"gpaddr_0": exp_gpa},
                  actual={"gpaddr_0": resp["reply1"]["gpaddr_0"]})

    # Untranslated high 16 bits -> AF on lane 1.
    cfg_af = per_config(satp_mode=0, satp_asid=0, priv_virt=0)
    await env.reset(config=cfg_af)
    fullva_af = (1 << 48) | 0x369A
    for cmd, exp in ((0, _exc(af_ld=1)), (1, _exc(af_st=1)),
                     (2, _exc())):
        resp = await env.cycle(
            config=cfg_af,
            query1=query(0x369A, cmd=cmd, fullva=fullva_af, checkfullva=1),
        )
        env.check("M-PRECHECK-FAULTS", expected=exp,
                  actual=_exc_actual(resp, 1))
        env.check(
            "M-PRECHECK-SUPPRESS",
            expected={"reply_valid": 1, "protect_valid": 1, "cmd": cmd,
                      "miss": 0, "va_need_ext": 0},
            actual={"reply_valid": resp["reply1"]["valid"],
                    "protect_valid": resp["protect1"]["valid"],
                    "cmd": resp["protect1"]["cmd"],
                    "miss": resp["reply1"]["miss"],
                    "va_need_ext": resp["reply1"]["va_need_ext"]},
        )
        exp_gpa = (fullva_af & ((1 << 51) - 1)) if cmd == 2 else fullva_af
        env.check("M-PRECHECK-FAULTS",
                  expected={"gpaddr_0": exp_gpa},
                  actual={"gpaddr_0": resp["reply1"]["gpaddr_0"]})
    rn = await env.cycle(
        config=cfg_af, query1=query(0x1234, cmd=0, fullva=0x1234))
    env.check(
        "M-PRECHECK-SUPPRESS",
        expected={"reply_valid": 1, "protect_valid": 1, "miss": 0,
                  "paddr_0": 0x1234, "va_need_ext": 1},
        actual={"reply_valid": rn["reply1"]["valid"],
                "protect_valid": rn["protect1"]["valid"],
                "miss": rn["reply1"]["miss"],
                "paddr_0": rn["reply1"]["paddr_0"],
                "va_need_ext": rn["reply1"]["va_need_ext"]},
    )
    env.finish(ut_check=ut_check, matrix_id="M-PRECHECK-FAULTS")


@pytest.mark.scenario("SC-ADDR-SELECT")
@pytest.mark.asyncio
async def test_native_lane1_virt_and_s2only_lookup(uca_dtlb_store_env, ut_check):
    """Lane-1 VS-stage table hit, S2-only table hit/miss and GPA correction
    follow the confirmed P-LOOKUP address rules."""
    env = uca_dtlb_store_env
    cfg_vs = _vs_only(asid=0x22, vmid=0x5)
    await env.reset(config=cfg_vs)
    v = 0x240123
    g = 0x12345
    await env.cycle(
        config=cfg_vs,
        ptw_resp=make_return(v, g, s2xlate=1, s1_asid=0x22, s1_vmid=0x5,
                             s1_level=0, pbmt=1, get_gpa=0),
    )
    await env.cycle(config=cfg_vs)
    r = await env.cycle(config=cfg_vs, query1=query(v, cmd=0, fullva=v))
    env.check(
        "M-ADDR-MODE",
        expected={"reply_valid": 1, "paddr_0": s1_leaf_paddr(g, v),
                  "pbmt_0": 1, "miss": 0, "walk_valid": 0},
        actual={"reply_valid": r["reply1"]["valid"],
                "paddr_0": r["reply1"]["paddr_0"],
                "pbmt_0": r["reply1"]["pbmt_0"],
                "miss": r["reply1"]["miss"],
                "walk_valid": r["walk1"]["valid"]},
    )

    cfg_s2 = _s2_only(vmid=0x7)
    await env.reset(config=cfg_s2)
    v2 = 0x250456
    g2 = 0x44444
    await env.cycle(
        config=cfg_s2,
        ptw_resp=make_return(v2, g2, s2xlate=2, s2_level=0, s2_vmid=0x7,
                             s1_vmid=0x7, s2_ppn=g2, s2_pbmt=3, get_gpa=0),
    )
    await env.cycle(config=cfg_s2)
    r2 = await env.cycle(config=cfg_s2, query1=query(v2, cmd=0, fullva=v2))
    env.check(
        "M-ADDR-MODE",
        expected={"reply_valid": 1, "paddr_0": s2_leaf_paddr(g2, v2),
                  "pbmt_0": 3, "miss": 0, "walk_valid": 0,
                  "gpaddr_0": v2},
        actual={"reply_valid": r2["reply1"]["valid"],
                "paddr_0": r2["reply1"]["paddr_0"],
                "pbmt_0": r2["reply1"]["pbmt_0"],
                "miss": r2["reply1"]["miss"],
                "walk_valid": r2["walk1"]["valid"],
                "gpaddr_0": r2["reply1"]["gpaddr_0"]},
    )
    fullva_hi = MASK64 ^ (1 << 12)
    r2h = await env.cycle(
        config=cfg_s2, query1=query(v2, cmd=0, fullva=fullva_hi))
    env.check(
        "M-ADDR-MODE",
        expected={"gpaddr_0": fullva_hi, "miss": 0,
                  "paddr_0": s2_leaf_paddr(g2, v2)},
        actual={"gpaddr_0": r2h["reply1"]["gpaddr_0"],
                "miss": r2h["reply1"]["miss"],
                "paddr_0": r2h["reply1"]["paddr_0"]},
    )
    r2z = await env.cycle(
        config=cfg_s2, query1=query(v2, cmd=0, fullva=0))
    env.check(
        "M-ADDR-MODE",
        expected={"gpaddr_0": 0, "miss": 0,
                  "paddr_0": s2_leaf_paddr(g2, v2)},
        actual={"gpaddr_0": r2z["reply1"]["gpaddr_0"],
                "miss": r2z["reply1"]["miss"],
                "paddr_0": r2z["reply1"]["paddr_0"]},
    )
    v3 = 0x260789
    vpn3 = (v3 >> 12) & ((1 << 38) - 1)
    r3 = await env.cycle(config=cfg_s2, query1=query(v3, cmd=0, fullva=v3))
    env.check(
        "M-ADDR-MISS",
        expected={"reply_valid": 1, "miss": 1, "walk_valid": 1,
                  "walk_vpn": vpn3, "walk_s2xlate": 2},
        actual={"reply_valid": r3["reply1"]["valid"],
                "miss": r3["reply1"]["miss"],
                "walk_valid": r3["walk1"]["valid"],
                "walk_vpn": r3["walk1"]["vpn"],
                "walk_s2xlate": r3["walk1"]["s2xlate"]},
    )

    # Lane-1 VS-stage fake PTE (v=0) is reported as nonleaf/fake PTE.
    await env.reset(config=cfg_vs)
    vf = 0x270123
    gf = 0x27000
    rf = await env.cycle(
        config=cfg_vs,
        query1=query(vf, cmd=0, fullva=vf),
        ptw_resp=make_return(vf, gf, s2xlate=1, s1_asid=0x22,
                             s1_vmid=0x5, s1_level=0,
                             r=0, w=0, x=0, a=0, u=1, d=0, s1_v=0,
                             get_gpa=1),
    )
    env.check(
        "M-ADDR-MODE",
        expected={"reply_valid": 1, "protect_valid": 1,
                  "is_for_vs_nonleaf_pte": 1, "miss": 0, "pf_ld": 0},
        actual={"reply_valid": rf["reply1"]["valid"],
                "protect_valid": rf["protect1"]["valid"],
                "is_for_vs_nonleaf_pte":
                    rf["reply1"]["is_for_vs_nonleaf_pte"],
                "miss": rf["reply1"]["miss"],
                "pf_ld": rf["reply1"]["pf_ld"]},
    )
    vb = 0x280123
    gb = 0x28000
    rb = await env.cycle(
        config=cfg_vs, query1=query(vb, cmd=0, fullva=vb),
        ptw_resp=make_return(vb, gb, s2xlate=1, s1_asid=0x22,
                             s1_vmid=0x5, s1_level=0, pbmt=1, get_gpa=1),
    )
    env.check(
        "M-ADDR-MODE",
        expected={"reply_valid": 1, "paddr_0": s1_leaf_paddr(gb, vb),
                  "pbmt_0": 1, "miss": 0, "is_for_vs_nonleaf_pte": 0},
        actual={"reply_valid": rb["reply1"]["valid"],
                "paddr_0": rb["reply1"]["paddr_0"],
                "pbmt_0": rb["reply1"]["pbmt_0"],
                "miss": rb["reply1"]["miss"],
                "is_for_vs_nonleaf_pte":
                    rb["reply1"]["is_for_vs_nonleaf_pte"]},
    )
    env.finish(ut_check=ut_check, matrix_id="M-ADDR-MODE")


@pytest.mark.scenario("SC-PIPE-ALIGN")
@pytest.mark.asyncio
async def test_native_hyperinst_spvp_imode_hstatus_path(uca_dtlb_store_env, ut_check):
    """Special non-prefetch hyperinst access with SPVP=0 and imode=0 selects
    the hstatus PMM source and reports the translated-off pass-through."""
    env = uca_dtlb_store_env
    cfg = per_config(priv_dmode=0, priv_spvp=0, priv_imode=0)
    await env.reset(config=cfg)
    v = 0x5000
    r = await env.cycle(
        config=cfg,
        query0=query(v, cmd=0, fullva=v, hyperinst=1),
    )
    env.check(
        "M-PIPE-ALIGN-VALID",
        expected={"reply_valid": 1, "paddr_0": v & MASK48,
                  "fullva": v, "miss": 0, "pbmt_0": 0,
                  "va_need_ext": 1, "is_hyper": 1,
                  "protect_valid": 1, "protect_addr": v & MASK48,
                  "protect_cmd": 0, "pmp_mode": 0,
                  "walk_valid": 0},
        actual={"reply_valid": r["reply0"]["valid"],
                "paddr_0": r["reply0"]["paddr_0"],
                "fullva": r["reply0"]["fullva"],
                "miss": r["reply0"]["miss"],
                "pbmt_0": r["reply0"]["pbmt_0"],
                "va_need_ext": r["reply0"]["va_need_ext"],
                "is_hyper": r["reply0"]["is_hyper"],
                "protect_valid": r["protect0"]["valid"],
                "protect_addr": r["protect0"]["addr"],
                "protect_cmd": r["protect0"]["cmd"],
                "pmp_mode": r["protect0"]["pmp_mode"],
                "walk_valid": r["walk0"]["valid"]},
    )
    env.finish(ut_check=ut_check, matrix_id="M-PIPE-ALIGN-VALID")


def _return_max(*, valid, get_gpa=1):
    return make_return(
        0x3FFFFFFFFFF, 0xFFFFFFFFFFF, s2xlate=3, s1_level=3, s2_level=3,
        s1_asid=0xFFFF, s1_vmid=0x3FFF, s2_vmid=0x3FFF,
        s1_n=1, s2_n=1, pbmt=3, s2_pbmt=3,
        r=1, w=1, x=1, u=1, a=1, d=1, g=1,
        s2_r=1, s2_w=1, s2_x=1, s2_a=1, s2_d=1,
        s1_v=1, s1_pf=1, s1_af=1, s2_gpf=1, s2_gaf=1,
        s1_tag=(1 << 35) - 1, s2_tag=(1 << 38) - 1,
        s1_ppn=(1 << 41) - 1, s2_ppn=(1 << 38) - 1,
        s1_ppn_low=7, addr_low=7, valididx=0xFF, pteidx=0xFF,
        get_gpa=get_gpa, from_hw_prefetch=1, valid=valid,
    )


def _return_zero(*, valid):
    return make_return(
        0, 0, s2xlate=0, s1_level=0, s2_level=0,
        s1_asid=0, s1_vmid=0, s2_vmid=0, s1_n=0, s2_n=0,
        pbmt=0, s2_pbmt=0, r=0, w=0, x=0, u=0, a=0, d=0, g=0,
        s2_r=0, s2_w=0, s2_x=0, s2_a=0, s2_d=0,
        s1_v=0, s1_pf=0, s1_af=0, s2_gpf=0, s2_gaf=0,
        s1_tag=0, s2_tag=0, s1_ppn=0, s2_ppn=0,
        s1_ppn_low=0, addr_low=0, valididx=0, pteidx=0,
        get_gpa=1, from_hw_prefetch=0, valid=valid,
    )


@pytest.mark.scenario("SC-REFILL")
@pytest.mark.asyncio
async def test_native_entry_field_toggle_sweep(uca_dtlb_store_env, ut_check):
    """Write complementary high/low payloads through every way so all entry
    storage bits and replacement-state transitions are exercised."""
    env = uca_dtlb_store_env
    pages = _pages(64, 0x2A5A5, 0xFFFFFFFFFFF)
    hi_kw = dict(
        s1_tag=(1 << 35) - 1, s2_tag=(1 << 38) - 1, s1_asid=0xFFFF,
        s1_vmid=0x3FFF, s2_vmid=0x3FFF, s1_n=1, s2_n=1,
        pbmt=3, s2_pbmt=3, r=1, w=1, x=1, u=1, a=1, d=1, g=1,
        s2_r=1, s2_w=1, s2_x=1, s2_a=1, s2_d=1,
        s1_v=1, s1_pf=1, s1_af=1, s2_gpf=1, s2_gaf=1,
        s1_ppn=(1 << 41) - 1, s2_ppn=(1 << 38) - 1,
        s1_ppn_low=7, addr_low=7, valididx=0xFF, pteidx=0xFF,
        from_hw_prefetch=1,
    )
    lo_kw = dict(
        s1_tag=0, s2_tag=0, s1_asid=0, s1_vmid=0, s2_vmid=0,
        s1_n=0, s2_n=0, pbmt=0, s2_pbmt=0,
        r=0, w=0, x=0, u=0, a=0, d=0, g=0,
        s2_r=0, s2_w=0, s2_x=0, s2_a=0, s2_d=0,
        s1_v=0, s1_pf=0, s1_af=0, s2_gpf=0, s2_gaf=0,
        s1_ppn=0, s2_ppn=0, s1_ppn_low=0, addr_low=0,
        valididx=0, pteidx=0, from_hw_prefetch=0,
    )
    cfg_hi = _sv39(satp_asid=0xFFFF)
    cfg_lo = _sv39(satp_asid=0x0000)

    await env.reset(config=cfg_hi)
    await _fill_spaced(env, cfg_hi, pages, asid=0xFFFF, s1_level=3,
                       payload_kw=hi_kw)
    r_all = await env.cycle(
        config=cfg_hi, query0=query(MASK50, cmd=0, fullva=MASK50))
    env.check(
        "M-REFILL-WRITE",
        expected={"reply_valid": 1, "protect_valid": 1},
        actual={"reply_valid": r_all["reply0"]["valid"],
                "protect_valid": r_all["protect0"]["valid"]},
    )
    r_none = await env.cycle(
        config=cfg_hi, query0=query(0, cmd=0, fullva=0))
    env.check(
        "M-REFILL-WRITE",
        expected={"reply_valid": 1, "protect_valid": 1, "miss": 1,
                  "walk_valid": 1},
        actual={"reply_valid": r_none["reply0"]["valid"],
                "protect_valid": r_none["protect0"]["valid"],
                "miss": r_none["reply0"]["miss"],
                "walk_valid": r_none["walk0"]["valid"]},
    )

    # Lane-0 multi-hit clears the valid bits through multiHitMask; restore
    # the high-pattern entries before the lane-1 multi-hit sweep.
    await env.reset(config=cfg_hi)
    await _fill_spaced(env, cfg_hi, pages, asid=0xFFFF, s1_level=3,
                       payload_kw=hi_kw)

    # Lane-1 matching multi-hit and non-matching queries exercise the lane-1
    # hit/reject vectors for every way.
    for _ in range(2):
        r1 = await env.cycle(
            config=cfg_hi, query1=query(MASK50, cmd=0, fullva=MASK50))
        env.check(
            "M-REFILL-WRITE",
            expected={"reply_valid": 1, "protect_valid": 1},
            actual={"reply_valid": r1["reply1"]["valid"],
                    "protect_valid": r1["protect1"]["valid"]},
        )
    for _ in range(2):
        r2 = await env.cycle(
            config=cfg_hi, query1=query(0, cmd=0, fullva=0))
        env.check(
            "M-REFILL-WRITE",
            expected={"reply_valid": 1, "protect_valid": 1, "miss": 1,
                      "walk_valid": 1},
            actual={"reply_valid": r2["reply1"]["valid"],
                    "protect_valid": r2["protect1"]["valid"],
                    "miss": r2["reply1"]["miss"],
                    "walk_valid": r2["walk1"]["valid"]},
        )

    # PF-refresh redirect clears prefetch-fault entries across all ways.
    cfg_pf = dict(cfg_hi, pf_refresh_enable=1)
    for _ in range(3):
        await env.cycle(config=cfg_pf,
                        query1=query(0, cmd=0, fullva=0))
    rpf = await env.cycle(
        config=cfg_pf,
        redirect={"valid": 1, "level": 0, "rob_idx_flag": 0,
                  "rob_idx_value": 0, "rob_idx_is_former": 0},
        query1=query(0, cmd=0, fullva=0),
    )
    env.check(
        "M-REFILL-WRITE",
        expected={"reply_valid": 1, "miss": 1},
        actual={"reply_valid": rpf["reply1"]["valid"],
                "miss": rpf["reply1"]["miss"]},
    )
    await env.cycle(config=cfg_pf, query1=query(0, cmd=0, fullva=0))

    await env.reset(config=cfg_lo)
    await _fill_spaced(env, cfg_lo, pages, asid=0, s1_level=0,
                       payload_kw=lo_kw)
    await env.reset(config=cfg_lo)
    await _fill_spaced(env, cfg_lo, pages, asid=0xFFFF, s1_level=3,
                       s2xlate=1, payload_kw=hi_kw)
    await env.reset(config=cfg_lo)
    await _fill_spaced(env, cfg_lo, pages, asid=0xFFFF, s1_level=3,
                       s2xlate=2, payload_kw=hi_kw)
    await env.reset(config=cfg_lo)
    await _fill_spaced(env, cfg_lo, pages, asid=0, s1_level=0,
                       s2xlate=0, payload_kw=lo_kw)

    cfg_chk = _sv39(satp_asid=0x41)
    await env.reset(config=cfg_chk)
    va = 0x780123
    gv = 0x78000
    await env.cycle(
        config=cfg_chk,
        ptw_resp=make_return(va, gv, s2xlate=0, s1_asid=0x41, s1_level=0,
                             pbmt=2, get_gpa=0, valididx=0xFF, pteidx=0xFF),
    )
    for _ in range(2):
        await env.cycle(config=cfg_chk)
    rq = await env.cycle(config=cfg_chk, query0=query(va, cmd=0, fullva=va))
    env.check(
        "M-REFILL-WRITE",
        expected={"miss": 0, "paddr_0": s1_leaf_paddr(gv, va),
                  "pbmt_0": 2, "walk_valid": 0},
        actual={"miss": rq["reply0"]["miss"],
                "paddr_0": rq["reply0"]["paddr_0"],
                "pbmt_0": rq["reply0"]["pbmt_0"],
                "walk_valid": rq["walk0"]["valid"]},
    )
    env.finish(ut_check=ut_check, matrix_id="M-REFILL-WRITE")


def _config_max():
    cfg = per_config()
    cfg.update({
        "satp_mode": 9, "satp_asid": 0xFFFF, "satp_changed": 1,
        "vsatp_mode": 9, "vsatp_asid": 0xFFFF, "vsatp_changed": 1,
        "hgatp_mode": 9, "hgatp_vmid": 0xFFFF, "hgatp_changed": 1,
        "mbmc_bme": 1, "mbmc_cmode": 1,
        "priv_mxr": 1, "priv_sum": 1, "priv_vmxr": 1, "priv_vsum": 1,
        "priv_virt": 1, "priv_virt_changed": 1, "priv_fence_virt": 1,
        "priv_spvp": 1, "priv_imode": 3, "priv_dmode": 3,
        "pf_refresh_enable": 1,
        "pmm_mseccfg": 3, "pmm_menvcfg": 3, "pmm_henvcfg": 3,
        "pmm_hstatus": 3, "pmm_senvcfg": 3,
    })
    return cfg


@pytest.mark.scenario("SC-PIPE-ALIGN")
@pytest.mark.asyncio
async def test_native_input_domain_toggle_sweep(uca_dtlb_store_env, ut_check):
    """Drive every input port through zero/max patterns (legal encodings for
    active cycles) and check active pass-through replies on both lanes."""
    env = uca_dtlb_store_env
    cfg0 = per_config()
    cfg_max = _config_max()
    fence_max = {"valid": 1, "rs1": 1, "rs2": 1,
                 "addr": MASK50, "id": 0xFFFF, "hv": 1, "hg": 1}
    redirect_max = {"valid": 1, "level": 1, "rob_idx_flag": 1,
                    "rob_idx_value": 0xFF, "rob_idx_is_former": 1}
    rob_max = {"flag": 1, "value": 0xFF, "is_former": 1}
    qinv_max = {"valid": 0, "vaddr": MASK50, "fullva": MASK64,
                "checkfullva": 1, "cmd": 7, "hyperinst": 1,
                "from_hw_prefetch": 1, "rob_idx_flag": 1,
                "rob_idx_value": 0xFF, "rob_idx_is_former": 1, "kill": 1}
    qinv_zero = {"valid": 0}
    qact_max = dict(qinv_max, valid=1, checkfullva=0)
    qact_zero = query(0, cmd=0, fullva=0)
    ptw_inv_max = _return_max(valid=0, get_gpa=1)
    ptw_val_max = _return_max(valid=1, get_gpa=1)
    ptw_val_zero = _return_zero(valid=1)
    ptw_inv_zero = _return_zero(valid=0)

    await env.reset(config=cfg0)
    for _ in range(3):
        await env.cycle(config=cfg_max, fence=fence_max,
                        redirect=redirect_max, rob_pending=rob_max,
                        query0=qinv_max, query1=qinv_max,
                        ptw_resp=ptw_inv_max)
    for _ in range(2):
        await env.cycle(config=cfg0, ptw_resp=ptw_val_max)
    for _ in range(2):
        await env.cycle(config=cfg0, ptw_resp=ptw_val_zero)
    for _ in range(3):
        await env.cycle(config=cfg0, query0=qinv_zero, query1=qinv_zero,
                        ptw_resp=ptw_inv_zero)

    ra = await env.cycle(config=cfg0, query0=qact_max, query1=qact_max)
    exp_max = {}
    act_max = {}
    for lane in (0, 1):
        exp_max[f"lane{lane}_reply_valid"] = 1
        exp_max[f"lane{lane}_paddr"] = MASK48
        exp_max[f"lane{lane}_fullva"] = MASK64
        exp_max[f"lane{lane}_miss"] = 0
        exp_max[f"lane{lane}_pbmt"] = 0
        exp_max[f"lane{lane}_va_need_ext"] = 1
        exp_max[f"lane{lane}_is_hyper"] = 1
        exp_max[f"lane{lane}_protect_valid"] = 1
        exp_max[f"lane{lane}_protect_addr"] = MASK48
        exp_max[f"lane{lane}_protect_cmd"] = 7
        exp_max[f"lane{lane}_pmp_mode"] = 0
        exp_max[f"lane{lane}_walk_valid"] = 0
        act_max[f"lane{lane}_reply_valid"] = ra[f"reply{lane}"]["valid"]
        act_max[f"lane{lane}_paddr"] = ra[f"reply{lane}"]["paddr_0"]
        act_max[f"lane{lane}_fullva"] = ra[f"reply{lane}"]["fullva"]
        act_max[f"lane{lane}_miss"] = ra[f"reply{lane}"]["miss"]
        act_max[f"lane{lane}_pbmt"] = ra[f"reply{lane}"]["pbmt_0"]
        act_max[f"lane{lane}_va_need_ext"] = (
            ra[f"reply{lane}"]["va_need_ext"])
        act_max[f"lane{lane}_is_hyper"] = ra[f"reply{lane}"]["is_hyper"]
        act_max[f"lane{lane}_protect_valid"] = (
            ra[f"protect{lane}"]["valid"])
        act_max[f"lane{lane}_protect_addr"] = ra[f"protect{lane}"]["addr"]
        act_max[f"lane{lane}_protect_cmd"] = ra[f"protect{lane}"]["cmd"]
        act_max[f"lane{lane}_pmp_mode"] = (
            ra[f"protect{lane}"]["pmp_mode"])
        act_max[f"lane{lane}_walk_valid"] = ra[f"walk{lane}"]["valid"]
    env.check("M-PIPE-ALIGN-VALID", expected=exp_max, actual=act_max)

    rz = await env.cycle(config=cfg0, query0=qact_zero, query1=qact_zero)
    exp_zero = {}
    act_zero = {}
    for lane in (0, 1):
        exp_zero[f"lane{lane}_reply_valid"] = 1
        exp_zero[f"lane{lane}_paddr"] = 0
        exp_zero[f"lane{lane}_fullva"] = 0
        exp_zero[f"lane{lane}_miss"] = 0
        exp_zero[f"lane{lane}_pbmt"] = 0
        exp_zero[f"lane{lane}_va_need_ext"] = 1
        exp_zero[f"lane{lane}_is_hyper"] = 0
        exp_zero[f"lane{lane}_protect_valid"] = 1
        exp_zero[f"lane{lane}_protect_addr"] = 0
        exp_zero[f"lane{lane}_protect_cmd"] = 0
        exp_zero[f"lane{lane}_pmp_mode"] = 0
        exp_zero[f"lane{lane}_walk_valid"] = 0
        act_zero[f"lane{lane}_reply_valid"] = rz[f"reply{lane}"]["valid"]
        act_zero[f"lane{lane}_paddr"] = rz[f"reply{lane}"]["paddr_0"]
        act_zero[f"lane{lane}_fullva"] = rz[f"reply{lane}"]["fullva"]
        act_zero[f"lane{lane}_miss"] = rz[f"reply{lane}"]["miss"]
        act_zero[f"lane{lane}_pbmt"] = rz[f"reply{lane}"]["pbmt_0"]
        act_zero[f"lane{lane}_va_need_ext"] = (
            rz[f"reply{lane}"]["va_need_ext"])
        act_zero[f"lane{lane}_is_hyper"] = rz[f"reply{lane}"]["is_hyper"]
        act_zero[f"lane{lane}_protect_valid"] = (
            rz[f"protect{lane}"]["valid"])
        act_zero[f"lane{lane}_protect_addr"] = rz[f"protect{lane}"]["addr"]
        act_zero[f"lane{lane}_protect_cmd"] = rz[f"protect{lane}"]["cmd"]
        act_zero[f"lane{lane}_pmp_mode"] = (
            rz[f"protect{lane}"]["pmp_mode"])
        act_zero[f"lane{lane}_walk_valid"] = rz[f"walk{lane}"]["valid"]
    env.check("M-PIPE-ALIGN-VALID", expected=exp_zero, actual=act_zero)
    env.finish(ut_check=ut_check, matrix_id="M-PIPE-ALIGN-VALID")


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


def _gpa_match_return(va, *, vmid=0x3, asid=0x51, gvpn=0xCC000, **overrides):
    vpn = (va >> 12) & ((1 << 38) - 1)
    tag = (vpn >> 3) & ((1 << 35) - 1)
    kw = dict(
        s2xlate=3, s1_asid=asid, s1_vmid=vmid, s2_vmid=vmid,
        s1_level=0, s2_level=0, s1_tag=tag, s2_tag=0,
        s1_v=1, s1_pf=0, s1_af=0, s2_gpf=0, s2_gaf=0,
        get_gpa=0, pteidx=0, valididx=0xFF,
    )
    kw.update(overrides)
    return make_return(va, gvpn, **kw)


async def _alloc_lane0_gpa(env, cfg, va, gv, rob, *, asid=0x51, vmid=0x3):
    await env.reset(config=cfg)
    await env.cycle(
        config=cfg,
        ptw_resp=make_return(va, gv, s2xlate=3, s1_asid=asid,
                             s1_vmid=vmid, s2_vmid=vmid, s1_level=0,
                             s2_level=0, s2_gpf=1, get_gpa=0, pteidx=0xFF),
    )
    await env.cycle(config=cfg)
    alloc = await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        query0=_rob_query(va, rob, cmd=0),
    )
    env.check(
        "M-GPA-GETFLAG",
        expected={"walk_valid": 1, "walk_get_gpa": 1, "miss": 1},
        actual={"walk_valid": alloc["walk0"]["valid"],
                "walk_get_gpa": alloc["walk0"]["get_gpa"],
                "miss": alloc["reply0"]["miss"]},
    )


async def _gpa_redirect_probe(env, ut_check, cfg, va, gv, rob, *,
                              trigger_ret, expect_release=True):
    await _alloc_lane0_gpa(env, cfg, va, gv, rob)
    q = await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        query0=query(0x600000, cmd=2, fullva=0x600000),
        query1=query(0x610000, cmd=0, fullva=0x610000),
    )
    env.check(
        "M-GPA-ROB",
        expected={"lane0_reply": 1, "lane1_reply": 1,
                  "lane0_protect": 1, "lane1_protect": 1,
                  "lane0_cmd": 2, "lane1_cmd": 0,
                  "lane0_miss": 1, "lane1_miss": 1},
        actual={"lane0_reply": q["reply0"]["valid"],
                "lane1_reply": q["reply1"]["valid"],
                "lane0_protect": q["protect0"]["valid"],
                "lane1_protect": q["protect1"]["valid"],
                "lane0_cmd": q["protect0"]["cmd"],
                "lane1_cmd": q["protect1"]["cmd"],
                "lane0_miss": q["reply0"]["miss"],
                "lane1_miss": q["reply1"]["miss"]},
    )
    await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        redirect={"valid": 1, "level": 0, "rob_idx_flag": 0,
                  "rob_idx_value": 2, "rob_idx_is_former": 0},
        ptw_resp=trigger_ret,
    )
    probe = await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        query0=_rob_query(0x630000, rob, cmd=0),
    )
    env.check(
        "M-GPA-RELEASE",
        expected={"walk_valid": 1 if expect_release else 0,
                  "miss": 1, "walk_get_gpa": 0},
        actual={"walk_valid": probe["walk0"]["valid"],
                "miss": probe["reply0"]["miss"],
                "walk_get_gpa": probe["walk0"]["get_gpa"]},
    )


@pytest.mark.scenario("SC-GPA")
@pytest.mark.asyncio
async def test_native_gpa_refill_update_paths(uca_dtlb_store_env, ut_check):
    """GPA occupancy release/refill paths on lane 0 and lane 1."""
    env = uca_dtlb_store_env
    cfg = _two_stage()
    rob = (0, 5, 0)
    vx = 0x440123
    gv = 0x88000

    # Lane-0 occupancy with lane-0 instruction command on the redirect cycle:
    # T_14 clears need_gpa_vpn while T_58 is suppressed by cmd==inst.
    await _alloc_lane0_gpa(env, cfg, vx, gv, rob)
    q1 = await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        query1=query(0x620000, cmd=2, fullva=0x620000),
    )
    env.check(
        "M-GPA-ROB",
        expected={"reply_valid": 1, "protect_valid": 1, "protect_cmd": 2,
                  "miss": 1},
        actual={"reply_valid": q1["reply1"]["valid"],
                "protect_valid": q1["protect1"]["valid"],
                "protect_cmd": q1["protect1"]["cmd"],
                "miss": q1["reply1"]["miss"]},
    )
    await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        redirect={"valid": 1, "level": 0, "rob_idx_flag": 0,
                  "rob_idx_value": 2, "rob_idx_is_former": 0},
    )
    probe = await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        query0=_rob_query(0x630000, rob, cmd=0),
    )
    env.check(
        "M-GPA-RELEASE",
        expected={"walk_valid": 1, "miss": 1, "walk_get_gpa": 0},
        actual={"walk_valid": probe["walk0"]["valid"],
                "miss": probe["reply0"]["miss"],
                "walk_get_gpa": probe["walk0"]["get_gpa"]},
    )

    # Lane-1 clear (T_58) with matching lane-0 refill (T_40) selects the
    # _GEN_22/!_GEN_13 response update path with default leaf permissions.
    await _gpa_redirect_probe(
        env, ut_check, cfg, 0x450123, gv, rob,
        trigger_ret=_gpa_match_return(0x450123, gvpn=MASK44),
    )
    # Same path with r=w=x=0, v=1 exercises the leaf/nonleaf ternary then arm.
    await _gpa_redirect_probe(
        env, ut_check, cfg, 0x460123, gv, rob,
        trigger_ret=_gpa_match_return(
            0x460123, gvpn=0, r=0, w=0, x=0, u=1, a=1, d=1, g=0),
    )
    # High VPN bits are allocated and then cleared by a lane-0 redirect.
    va_hi = (((1 << 38) - 1) << 12) | 0x123
    await _alloc_lane0_gpa(env, cfg, va_hi, gv, rob)
    await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        query1=query(0x620000, cmd=2, fullva=0x620000),
    )
    await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        redirect={"valid": 1, "level": 0, "rob_idx_flag": 0,
                  "rob_idx_value": 2, "rob_idx_is_former": 0},
    )
    # Matching refill without redirect (T_84=1 -> _GEN_22=0) and r=w=x=0,
    # v=1 exercises the else-branch nonleaf ternary then arm.
    await _alloc_lane0_gpa(env, cfg, 0x470123, gv, rob)
    await env.cycle(config=cfg, rob_pending=_rob_pending(rob))
    rref = await env.cycle(
        config=cfg,
        ptw_resp=_gpa_match_return(
            0x470123, r=0, w=0, x=0, u=1, a=1, d=1, g=0),
    )
    env.check(
        "M-GPA-RELEASE",
        expected={"reply_valid": 0},
        actual={"reply_valid": rref["reply0"]["valid"]},
    )

    # Lane-1 GPA allocation sets getGpa on the lane-1 Walk and a following
    # non-GPF lane-1 miss clears it.
    await env.reset(config=cfg)
    v1 = 0x480123
    await env.cycle(
        config=cfg,
        ptw_resp=make_return(v1, 0x99000, s2xlate=3, s1_asid=0x51,
                             s1_vmid=0x3, s2_vmid=0x3, s1_level=0,
                             s2_level=0, s2_gpf=1, get_gpa=0, pteidx=0xFF),
    )
    await env.cycle(config=cfg)
    a1 = await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        query1=_rob_query(v1, rob, cmd=0),
    )
    env.check(
        "M-GPA-GETFLAG",
        expected={"reply_valid": 1, "gpf_ld": 1, "walk_valid": 1,
                  "walk_get_gpa": 1, "miss": 1},
        actual={"reply_valid": a1["reply1"]["valid"],
                "gpf_ld": a1["reply1"]["gpf_ld"],
                "walk_valid": a1["walk1"]["valid"],
                "walk_get_gpa": a1["walk1"]["get_gpa"],
                "miss": a1["reply1"]["miss"]},
    )
    m1 = await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        query1=_rob_query(0x490123, rob, cmd=0),
    )
    env.check(
        "M-GPA-OCCUPY",
        expected={"reply_valid": 1, "miss": 1, "walk_get_gpa": 0},
        actual={"reply_valid": m1["reply1"]["valid"],
                "miss": m1["reply1"]["miss"],
                "walk_get_gpa": m1["walk1"]["get_gpa"]},
    )

    # Lane-1 GPF candidate with mismatched ROB needs replay; a matching ROB
    # then emits the Walk with getGpa set.
    await env.reset(config=cfg)
    vr = 0x4B0123
    await env.cycle(
        config=cfg,
        ptw_resp=make_return(vr, gv, s2xlate=3, s1_asid=0x51,
                             s1_vmid=0x3, s2_vmid=0x3, s1_level=0,
                             s2_level=0, s2_gpf=1, get_gpa=0, pteidx=0xFF),
    )
    await env.cycle(config=cfg)
    rr = await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        query1=_rob_query(vr, (0, 6, 0), cmd=0),
    )
    env.check(
        "M-GPA-ROB",
        expected={"reply_valid": 1, "gpf_ld": 1, "walk_get_gpa": 1},
        actual={"reply_valid": rr["reply1"]["valid"],
                "gpf_ld": rr["reply1"]["gpf_ld"],
                "walk_get_gpa": rr["walk1"]["get_gpa"]},
    )
    rm = await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        query1=_rob_query(vr, rob, cmd=0),
    )
    env.check(
        "M-GPA-GETFLAG",
        expected={"reply_valid": 1, "gpf_ld": 1, "walk_valid": 1,
                  "walk_get_gpa": 1, "miss": 1},
        actual={"reply_valid": rm["reply1"]["valid"],
                "gpf_ld": rm["reply1"]["gpf_ld"],
                "walk_valid": rm["walk1"]["valid"],
                "walk_get_gpa": rm["walk1"]["get_gpa"],
                "miss": rm["reply1"]["miss"]},
    )

    # A same-cycle bypass hit with GPF sets need_clear_need_gpa, and the
    # following non-bypass cycle clears it.
    await env.reset(config=cfg)
    vc = 0x4C0123
    await env.cycle(
        config=cfg,
        ptw_resp=make_return(vc, gv, s2xlate=3, s1_asid=0x51,
                             s1_vmid=0x3, s2_vmid=0x3, s1_level=0,
                             s2_level=0, s2_gpf=1, get_gpa=0, pteidx=0xFF),
    )
    await env.cycle(config=cfg)
    rc = await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        query0=_rob_query(vc, rob, cmd=0),
        ptw_resp=make_return(vc, gv, s2xlate=3, s1_asid=0x51,
                             s1_vmid=0x3, s2_vmid=0x3, s1_level=0,
                             s2_level=0, s2_gpf=1, get_gpa=0, pteidx=0xFF),
    )
    env.check(
        "M-GPA-GETFLAG",
        expected={"reply_valid": 1, "gpf_ld": 1, "miss": 0},
        actual={"reply_valid": rc["reply0"]["valid"],
                "gpf_ld": rc["reply0"]["gpf_ld"],
                "miss": rc["reply0"]["miss"]},
    )
    await env.cycle(config=cfg, rob_pending=_rob_pending(rob))
    env.finish(ut_check=ut_check, matrix_id="M-GPA-RELEASE")
