"""Walk-request, bypass, suppression and GPA lifecycle scenario cases.

Expected values come from TLB_3/component_spec.md P-WALK/P-STORE and the
independent helpers in tlb_ref.  Every comparison uses sampled DUT outputs.
"""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions import Fence, Pending, Query
from suites.memblock.mmu.testbenches.dtlb_prefetch.tests.tlb_ref import (
    auto_fill,
    check_dict,
    expected_paddr,
    expected_pbmt,
    make_fill,
    page_vaddr,
    stage_config,
    vpn_of,
)


async def _put(env, fill):
    await env.step(fill=fill)
    await env.idle(1)


def _q(lane, vpn, prefetch=0):
    return Query(lane=lane, vaddr=page_vaddr(vpn, lane * 0x10), from_hw_prefetch=prefetch)


# ---------------------------------------------------------------------------
# S-WALK-BYPASS
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-WALK-BYPASS")
async def test_walk_bypass_match_all_stages(uca_dtlb_prefetch_env, ut_check):
    # Stage 0
    env = uca_dtlb_prefetch_env
    cfg0 = stage_config(0, asid=0x11)
    await env.reset(cfg0)
    v0 = page_vaddr(0x100, 0x123)
    f0 = auto_fill(cfg0, 0x100, 0, ppn=0x111, s1_pbmt=1)
    s0 = await env.step(queries=(Query(lane=0, vaddr=v0),), fill=f0)
    check_dict(
        ut_check,
        "M-WALK-BYPASS-MATCH",
        0,
        s0,
        {
            "valid": 1,
            "miss": 0,
            "paddr": expected_paddr(v0, 0, 0x111),
            "pbmt": 1,
            "walk_valid": 0,
        },
    )

    # Global match even with a different ASID.
    v1 = page_vaddr(0x101, 0x234)
    f1 = auto_fill(cfg0, 0x101, 0, ppn=0x222, asid=0x99, perm_g=1)
    s1 = await env.step(queries=(Query(lane=1, vaddr=v1),), fill=f1)
    check_dict(
        ut_check,
        "M-WALK-BYPASS-MATCH",
        1,
        s1,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v1, 0, 0x222), "pbmt": 0, "walk_valid": 0},
    )

    # Stage 1 (VS only)
    cfg1 = stage_config(1, vsatp_asid=0x22, vmid=0x33)
    await env.reset(cfg1)
    v2 = page_vaddr(0x102, 0x345)
    f2 = auto_fill(cfg1, 0x102, 1, ppn=0x333, s1_pbmt=2)
    s2 = await env.step(queries=(Query(lane=0, vaddr=v2),), fill=f2)
    check_dict(
        ut_check,
        "M-WALK-BYPASS-MATCH",
        0,
        s2,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v2, 1, 0x333), "pbmt": 2, "walk_valid": 0},
    )

    # Stage 2 (G only)
    cfg2 = stage_config(2, vmid=0x44)
    await env.reset(cfg2)
    v3 = page_vaddr(0x103, 0x456)
    f3 = auto_fill(cfg2, 0x103, 2, ppn=0x444, s1_pbmt=1, s2_pbmt=3)
    s3 = await env.step(queries=(Query(lane=0, vaddr=v3),), fill=f3)
    check_dict(
        ut_check,
        "M-WALK-BYPASS-MATCH",
        0,
        s3,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v3, 2, 0x444), "pbmt": 3, "walk_valid": 0},
    )

    # Stage 3 (joint)
    cfg3 = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    await env.reset(cfg3)
    v4 = page_vaddr(0x104, 0x567)
    f4 = auto_fill(cfg3, 0x104, 3, ppn=0x555, s1_pbmt=1, s2_pbmt=2)
    s4 = await env.step(queries=(Query(lane=0, vaddr=v4),), fill=f4)
    check_dict(
        ut_check,
        "M-WALK-BYPASS-MATCH",
        0,
        s4,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v4, 3, 0x555), "pbmt": 1, "walk_valid": 0},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-WALK-BYPASS")
async def test_walk_bypass_mismatch_dimensions(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg0 = stage_config(0, asid=0x11)
    await env.reset(cfg0)
    # Tag mismatch.
    v = page_vaddr(0x110, 0x10)
    f_bad = auto_fill(cfg0, 0x120, 0, ppn=0x600)
    s = await env.step(queries=(Query(lane=0, vaddr=v),), fill=f_bad)
    check_dict(ut_check, "M-WALK-BYPASS-MISMATCH", 0, s, {"valid": 1, "miss": 1})
    # ASID mismatch (non-global).
    v = page_vaddr(0x111, 0x20)
    f_bad = auto_fill(cfg0, 0x111, 0, ppn=0x601, asid=0x99)
    s = await env.step(queries=(Query(lane=1, vaddr=v),), fill=f_bad)
    check_dict(ut_check, "M-WALK-BYPASS-MISMATCH", 1, s, {"valid": 1, "miss": 1})
    # Sub-page valididx mismatch.
    v = page_vaddr(0x112, 0x30)
    other = 1 << (((0x112 & 7) + 1) & 7)
    f_bad = auto_fill(cfg0, 0x112, 0, ppn=0x602, valididx=other)
    s = await env.step(queries=(Query(lane=2, vaddr=v),), fill=f_bad)
    check_dict(ut_check, "M-WALK-BYPASS-MISMATCH", 2, s, {"valid": 1, "miss": 1})
    # Stage mismatch (fill stage 1 vs stage-0 query).
    v = page_vaddr(0x118, 0x40)
    f_bad = auto_fill(cfg0, 0x118, 1, ppn=0x603)
    s = await env.step(queries=(Query(lane=0, vaddr=v),), fill=f_bad)
    check_dict(ut_check, "M-WALK-BYPASS-MISMATCH", 0, s, {"valid": 1, "miss": 1})

    # Stage 1 VMID mismatch vs matching control.
    cfg1 = stage_config(1, vsatp_asid=0x22, vmid=0x33)
    await env.reset(cfg1)
    v = page_vaddr(0x120, 0x50)
    f_wrong_vmid = auto_fill(cfg1, 0x120, 1, ppn=0x604, vmid=0x44)
    s = await env.step(queries=(Query(lane=0, vaddr=v),), fill=f_wrong_vmid)
    check_dict(ut_check, "M-WALK-BYPASS-MISMATCH", 0, s, {"valid": 1, "miss": 1})
    f_ok_vmid = auto_fill(cfg1, 0x120, 1, ppn=0x604, vmid=0x33)
    s = await env.step(queries=(Query(lane=0, vaddr=v),), fill=f_ok_vmid)
    check_dict(
        ut_check,
        "M-WALK-BYPASS-MATCH",
        0,
        s,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v, 1, 0x604), "walk_valid": 0},
    )
    # Stage 1 VS-ASID mismatch vs global control.
    v = page_vaddr(0x121, 0x60)
    f_bad_asid = auto_fill(cfg1, 0x121, 1, ppn=0x605, asid=0x99)
    s = await env.step(queries=(Query(lane=1, vaddr=v),), fill=f_bad_asid)
    check_dict(ut_check, "M-WALK-BYPASS-MISMATCH", 1, s, {"valid": 1, "miss": 1})
    f_global = auto_fill(cfg1, 0x121, 1, ppn=0x605, asid=0x99, perm_g=1)
    s = await env.step(queries=(Query(lane=1, vaddr=v),), fill=f_global)
    check_dict(
        ut_check,
        "M-WALK-BYPASS-MATCH",
        1,
        s,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v, 1, 0x605), "walk_valid": 0},
    )

    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-WALK-BYPASS")
async def test_walk_bypass_nowrite_and_timing(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg0 = stage_config(0, asid=0x11)

    # Write-gated by getGpa=1: bypass works on the same response, not persisted.
    await env.reset(cfg0)
    v = page_vaddr(0x150, 0x80)
    f_now = auto_fill(cfg0, 0x150, 0, ppn=0x700, s1_pbmt=1, get_gpa=1)
    s_hit = await env.step(queries=(Query(lane=0, vaddr=v),), fill=f_now)
    check_dict(
        ut_check,
        "M-WALK-BYPASS-NOWRITE",
        0,
        s_hit,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v, 0, 0x700), "pbmt": 1},
    )
    s_after = await env.step(queries=(Query(lane=0, vaddr=v),))
    check_dict(ut_check, "M-WALK-BYPASS-NOWRITE", 0, s_after, {"valid": 1, "miss": 1})
    # A gated fill must not remain available for a later query (one-cycle only).
    check_dict(
        ut_check,
        "M-WALK-BYPASS-TIMING",
        0,
        s_after,
        {"valid": 1, "miss": 1, "walk_valid": 1},
    )

    # Write-gated by delayed fence: bypass still works on the same response.
    await env.reset(cfg0)
    fence = Fence(
        io_sfence_valid=1,
        io_sfence_bits_rs1=0,
        io_sfence_bits_rs2=1,
        io_sfence_bits_addr=page_vaddr(0x15FFF, 0),
    )
    await env.step(fence=fence)
    await env.idle(1)
    v = page_vaddr(0x151, 0x90)
    f_now = auto_fill(cfg0, 0x151, 0, ppn=0x701, get_gpa=0)
    s_hit = await env.step(queries=(Query(lane=1, vaddr=v),), fill=f_now)
    check_dict(
        ut_check,
        "M-WALK-BYPASS-NOWRITE",
        1,
        s_hit,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v, 0, 0x701)},
    )
    s_after = await env.step(queries=(Query(lane=1, vaddr=v),))
    check_dict(ut_check, "M-WALK-BYPASS-NOWRITE", 1, s_after, {"valid": 1, "miss": 1})

    # Write-gated by delayed changed flag.
    await env.reset(cfg0)
    await env.step(cfg=cfg0.replace(io_csr_satp_changed=1))
    await env.idle(1)
    v = page_vaddr(0x152, 0xA0)
    f_now = auto_fill(cfg0, 0x152, 0, ppn=0x702)
    s_hit = await env.step(queries=(Query(lane=2, vaddr=v),), fill=f_now)
    check_dict(
        ut_check,
        "M-WALK-BYPASS-NOWRITE",
        2,
        s_hit,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v, 0, 0x702)},
    )
    s_after = await env.step(queries=(Query(lane=2, vaddr=v),))
    check_dict(ut_check, "M-WALK-BYPASS-NOWRITE", 2, s_after, {"valid": 1, "miss": 1})

    # Timing: response-cycle fill does not rewrite an already formed table hit.
    await env.reset(cfg0)
    v = page_vaddr(0x160, 0xB0)
    f_old = auto_fill(cfg0, 0x160, 0, ppn=0x710, s1_pbmt=1)
    await _put(env, f_old)
    s_old = await env.step(queries=(Query(lane=0, vaddr=v),))
    check_dict(
        ut_check,
        "M-WALK-BYPASS-TIMING",
        0,
        s_old,
        {"valid": 1, "miss": 0, "paddr": expected_paddr(v, 0, 0x710), "pbmt": 1},
    )
    f_new = auto_fill(cfg0, 0x160, 0, ppn=0x711, s1_pbmt=2)
    probe = await env.response_cycle_fill_probe(f_new)
    check_dict(
        ut_check,
        "M-WALK-BYPASS-TIMING",
        0,
        probe,
        {
            "valid": 1,
            "miss": 0,
            "paddr": expected_paddr(v, 0, 0x710),
            "pbmt": 1,
            "walk_valid": 0,
        },
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-WALK-ISSUE
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-WALK-ISSUE")
async def test_walk_issue_valid_meta_all_lanes(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg0 = stage_config(0, asid=0x11)
    await env.reset(cfg0)
    q0 = _q(0, 0x200, 0)
    q1 = _q(1, 0x201, 1)
    q2 = _q(2, 0x202, 1)
    s = await env.step(queries=(q0, q1, q2))
    for query, prefetch in ((q0, 0), (q1, 1), (q2, 1)):
        check_dict(
            ut_check,
            "M-WALK-ISSUE-VALID",
            query.lane,
            s,
            {"valid": 1, "miss": 1, "walk_valid": 1, "walk_getgpa": 0},
        )
        check_dict(
            ut_check,
            "M-WALK-ISSUE-META",
            query.lane,
            s,
            {
                "walk_valid": 1,
                "walk_vpn": vpn_of(query.vaddr),
                "walk_stage": 0,
                "walk_prefetch": prefetch,
            },
        )
        check_dict(ut_check, "M-WALK-ISSUE-GETGPA", query.lane, s, {"walk_getgpa": 0})

    # Stage code and prefetch metadata across stages 1-3.
    for stage, vpn, prefetch in ((1, 0x210, 0), (2, 0x220, 1), (3, 0x230, 0)):
        cfg = stage_config(stage, vsatp_asid=0x22, vmid=0x33)
        await env.reset(cfg)
        q = _q(stage % 3, vpn, prefetch)
        snap = await env.step(queries=(q,))
        check_dict(
            ut_check,
            "M-WALK-ISSUE-META",
            q.lane,
            snap,
            {
                "walk_valid": 1,
                "walk_vpn": vpn,
                "walk_stage": stage,
                "walk_prefetch": prefetch,
            },
        )
        check_dict(ut_check, "M-WALK-ISSUE-VALID", q.lane, snap, {"miss": 1, "walk_valid": 1})

    # A mismatching same-cycle fill must not suppress the walk.
    await env.reset(cfg0)
    q = _q(0, 0x240, 0)
    f_other = auto_fill(cfg0, 0x241, 0, ppn=0x800)
    snap = await env.step(queries=(q,), fill=f_other)
    check_dict(
        ut_check,
        "M-WALK-ISSUE-VALID",
        0,
        snap,
        {"valid": 1, "miss": 1, "walk_valid": 1},
    )
    check_dict(
        ut_check,
        "M-WALK-ISSUE-META",
        0,
        snap,
        {"walk_vpn": 0x240, "walk_stage": 0, "walk_prefetch": 0},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-WALK-ISSUE")
async def test_walk_issue_gpf_and_prefetch(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg3 = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    # Non-prefetch GPF hit appends miss and issues getGpa walk.
    await env.reset(cfg3)
    p = 0x250
    await _put(env, auto_fill(cfg3, p, 3, ppn=0x900, s2_perms={"a": 0, "r": 0}))
    q = _q(0, p, 0)
    s = await env.step(queries=(q,))
    check_dict(
        ut_check,
        "M-WALK-ISSUE-GPF-MISS",
        0,
        s,
        {"valid": 1, "miss": 1, "gpf_ld": 1, "walk_valid": 1},
    )
    check_dict(ut_check, "M-WALK-ISSUE-GETGPA", 0, s, {"walk_valid": 1, "walk_getgpa": 1})
    check_dict(
        ut_check,
        "M-WALK-ISSUE-META",
        0,
        s,
        {"walk_valid": 1, "walk_vpn": p, "walk_stage": 3, "walk_prefetch": 0},
    )

    # Prefetch GPF hit does not append miss, register GPA or walk; a following
    # different-page normal miss still walks (proves no registration).
    await env.reset(cfg3)
    p = 0x251
    await _put(env, auto_fill(cfg3, p, 3, ppn=0x901, s2_perms={"a": 0, "r": 0}))
    s_pre = await env.step(queries=(_q(0, p, 1),))
    check_dict(
        ut_check,
        "M-WALK-ISSUE-PREFETCH",
        0,
        s_pre,
        {"valid": 1, "miss": 0, "walk_valid": 0},
    )
    s_norm = await env.step(queries=(_q(1, 0x252, 0),))
    check_dict(
        ut_check,
        "M-WALK-ISSUE-PREFETCH",
        1,
        s_norm,
        {"valid": 1, "miss": 1, "walk_valid": 1, "walk_getgpa": 0},
    )
    # Normal miss with hardware prefetch bit still walks and carries metadata.
    s_pf = await env.step(queries=(_q(2, 0x253, 1),))
    check_dict(
        ut_check,
        "M-WALK-ISSUE-PREFETCH",
        2,
        s_pf,
        {"valid": 1, "miss": 1, "walk_valid": 1, "walk_getgpa": 0},
    )
    check_dict(
        ut_check,
        "M-WALK-ISSUE-META",
        2,
        s_pf,
        {"walk_vpn": 0x253, "walk_stage": 3, "walk_prefetch": 1},
    )

    # G-only GPF hit suppresses the GPF-appended miss (control).
    cfg2 = stage_config(2, vmid=0x44)
    await env.reset(cfg2)
    p = 0x254
    await _put(env, auto_fill(cfg2, p, 2, ppn=0x902, s2_perms={"a": 0, "r": 0}))
    s_g = await env.step(queries=(_q(0, p, 0),))
    check_dict(
        ut_check,
        "M-WALK-ISSUE-GPF-MISS",
        0,
        s_g,
        {"valid": 1, "miss": 0, "gpf_ld": 1, "walk_valid": 0},
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-WALK-BLOCK
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-WALK-BLOCK")
async def test_walk_block_current_and_prev_return(uca_dtlb_prefetch_env, ut_check):
    # Response-cycle matching fill suppresses the walk without rewriting the
    # response (the response remains the GPF hit from the table).
    env = uca_dtlb_prefetch_env
    cfg3 = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    await env.reset(cfg3)
    p = 0x300
    await _put(env, auto_fill(cfg3, p, 3, ppn=0x1000, s2_perms={"a": 0, "r": 0}))
    q = _q(0, p, 0)
    pre = await env.step(queries=(q,))
    assert pre.result(0).miss == 1 and pre.result(0).gpf_ld == 1
    assert pre.walk(0).valid == 1 and pre.walk(0).get_gpa == 1
    f_good = auto_fill(cfg3, p, 3, ppn=0x1001)
    probe = await env.response_cycle_fill_probe(f_good)
    check_dict(
        ut_check,
        "M-WALK-BLOCK-CUR-RET",
        0,
        probe,
        {"valid": 1, "miss": 1, "gpf_ld": 1, "walk_valid": 0},
    )

    # Query-cycle matching fill: next response uses bypass and emits no walk.
    cfg0 = stage_config(0, asid=0x11)
    await env.reset(cfg0)
    v = page_vaddr(0x310, 0x20)
    f_gated = auto_fill(cfg0, 0x310, 0, ppn=0x1010, get_gpa=1)
    s_hit = await env.step(queries=(Query(lane=0, vaddr=v),), fill=f_gated)
    check_dict(
        ut_check,
        "M-WALK-BLOCK-PREV-RET",
        0,
        s_hit,
        {
            "valid": 1,
            "miss": 0,
            "paddr": expected_paddr(v, 0, 0x1010),
            "walk_valid": 0,
        },
    )
    s_after = await env.step(queries=(Query(lane=0, vaddr=v),))
    check_dict(
        ut_check,
        "M-WALK-BLOCK-PREV-RET",
        0,
        s_after,
        {"valid": 1, "miss": 1, "walk_valid": 1, "walk_getgpa": 0},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-WALK-BLOCK")
async def test_walk_block_replay_and_gpa_other(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg3 = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    # Non-zero pending suppresses GPF-candidate walk and blocks registration.
    await env.reset(cfg3)
    p = 0x320
    await _put(env, auto_fill(cfg3, p, 3, ppn=0x1100, s2_perms={"a": 0, "r": 0}))
    pending_nonzero = Pending(
        io_robPendingPtr_flag=1, io_robPendingPtr_value=1, io_robPendingPtr_isFormer=0
    )
    s_replay = await env.step(queries=(_q(0, p, 0),), pending=pending_nonzero)
    check_dict(
        ut_check,
        "M-WALK-BLOCK-REPLAY",
        0,
        s_replay,
        {"valid": 1, "miss": 1, "gpf_ld": 1, "walk_valid": 0},
    )
    # Keep pending non-zero while the registration edge consumes the GPF
    # response: ordinary misses still walk and no GPA is registered.
    s_zero = await env.step(queries=(_q(1, 0x321, 0),), pending=pending_nonzero)
    check_dict(
        ut_check,
        "M-WALK-BLOCK-REPLAY",
        1,
        s_zero,
        {"valid": 1, "miss": 1, "walk_valid": 1, "walk_getgpa": 0},
    )
    # With pending now cleared, a different-page miss still walks, proving no
    # GPA occupation was recorded from the pending-blocked candidate.
    s_zero2 = await env.step(queries=(_q(2, 0x322, 0),), pending=Pending())
    check_dict(
        ut_check,
        "M-WALK-BLOCK-REPLAY",
        2,
        s_zero2,
        {"valid": 1, "miss": 1, "walk_valid": 1, "walk_getgpa": 0},
    )
    s_reg = await env.step(queries=(_q(0, p, 0),), pending=Pending())
    check_dict(
        ut_check,
        "M-WALK-BLOCK-REPLAY",
        0,
        s_reg,
        {"valid": 1, "miss": 1, "walk_valid": 1, "walk_getgpa": 1},
    )

    # Occupied GPA blocks different-page and different-stage walks; same page
    # and stage still walks.
    await env.reset(cfg3)
    p = 0x330
    await _put(env, auto_fill(cfg3, p, 3, ppn=0x1200, s2_perms={"a": 0, "r": 0}))
    await env.step(queries=(_q(0, p, 0),))
    await env.idle(1)  # register GPA record from the GPF response
    s_other = await env.step(queries=(_q(1, 0x331, 0),))
    check_dict(
        ut_check,
        "M-WALK-BLOCK-GPA-OTHER",
        1,
        s_other,
        {"valid": 1, "miss": 1, "walk_valid": 0},
    )
    s_same = await env.step(queries=(_q(2, p, 0),))
    check_dict(
        ut_check,
        "M-WALK-BLOCK-GPA-OTHER",
        2,
        s_same,
        {"valid": 1, "miss": 1, "gpf_ld": 1, "walk_valid": 1, "walk_getgpa": 1},
    )
    # Change to stage 2 while keeping the stage-3 GPA occupancy.
    cfg2 = stage_config(2, vmid=0x66)
    await env.set_config(cfg2, settle_cycles=2)
    s_diff_stage = await env.step(queries=(_q(0, 0x332, 0),))
    check_dict(
        ut_check,
        "M-WALK-BLOCK-GPA-OTHER",
        0,
        s_diff_stage,
        {"valid": 1, "miss": 1, "walk_valid": 0},
    )
    s_same_vpn_stage = await env.step(queries=(_q(1, p, 0),))
    check_dict(
        ut_check,
        "M-WALK-BLOCK-GPA-OTHER",
        1,
        s_same_vpn_stage,
        {"valid": 1, "miss": 1, "walk_valid": 0},
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-WALK-GPA
# ---------------------------------------------------------------------------


@pytest.mark.scenario("S-WALK-GPA")
async def test_walk_gpa_register_and_priority(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg3 = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    # Single-lane registration.
    await env.reset(cfg3)
    p = 0x400
    await _put(env, auto_fill(cfg3, p, 3, ppn=0x2000, s2_perms={"a": 0, "r": 0}))
    s = await env.step(queries=(_q(0, p, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-REGISTER",
        0,
        s,
        {"valid": 1, "miss": 1, "walk_valid": 1, "walk_getgpa": 1, "walk_vpn": p, "walk_stage": 3},
    )

    # Same-cycle multi-lane GPF candidates: lane 2 wins priority.
    await env.reset(cfg3)
    p0, p1, p2 = 0x410, 0x411, 0x412
    for vpn in (p0, p1, p2):
        await _put(env, auto_fill(cfg3, vpn, 3, ppn=0x2100 + vpn, s2_perms={"a": 0, "r": 0}))
    s_tri = await env.step(queries=(_q(0, p0, 0), _q(1, p1, 0), _q(2, p2, 0)))
    for lane, vpn in ((0, p0), (1, p1), (2, p2)):
        assert s_tri.result(lane).miss == 1 and s_tri.result(lane).gpf_ld == 1
        assert s_tri.walk(lane).valid == 1 and s_tri.walk(lane).get_gpa == 1
        assert s_tri.walk(lane).vpn == vpn
    # At next edge the recorded VPN must be lane 2's page: lane0's page is
    # blocked, lane2's page still walks.
    s_p0 = await env.step(queries=(_q(0, p0, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-PRIORITY",
        0,
        s_p0,
        {"valid": 1, "miss": 1, "gpf_ld": 1, "walk_valid": 0},
    )
    s_p2 = await env.step(queries=(_q(1, p2, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-PRIORITY",
        1,
        s_p2,
        {"valid": 1, "miss": 1, "gpf_ld": 1, "walk_valid": 1, "walk_getgpa": 1, "walk_vpn": p2},
    )
    s_p1 = await env.step(queries=(_q(2, p1, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-PRIORITY",
        2,
        s_p1,
        {"valid": 1, "miss": 1, "gpf_ld": 1, "walk_valid": 0},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-WALK-GPA")
async def test_walk_gpa_release_match_return(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg3 = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    await env.reset(cfg3)
    p = 0x420
    await _put(env, auto_fill(cfg3, p, 3, ppn=0x2200, s2_perms={"a": 0, "r": 0}))
    await env.step(queries=(_q(0, p, 0),))
    await env.idle(1)  # register GPA occupancy
    s_pre = await env.step(queries=(_q(1, 0x421, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-RELEASE-MATCHRET",
        1,
        s_pre,
        {"valid": 1, "miss": 1, "walk_valid": 0},
    )
    # Matching GPA return for the occupied VPN/stage.
    f_gpa = auto_fill(cfg3, p, 3, ppn=0x2201, get_gpa=1)
    await env.step(fill=f_gpa)
    # Matching GPF recheck sees the arrived GPA: appended miss suppressed.
    s_match = await env.step(queries=(_q(0, p, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-RELEASE-MATCHRET",
        0,
        s_match,
        {"valid": 1, "miss": 0, "gpf_ld": 1, "walk_valid": 0},
    )
    # Occupancy released: different-page miss walks again.
    s_after = await env.step(queries=(_q(2, 0x422, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-RELEASE-MATCHRET",
        2,
        s_after,
        {"valid": 1, "miss": 1, "walk_valid": 1, "walk_getgpa": 0},
    )
    # Re-registration after release: new GPF candidate walks with getGpa=1.
    s_re = await env.step(queries=(_q(0, p, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-RELEASE-MATCHRET",
        0,
        s_re,
        {"valid": 1, "miss": 1, "gpf_ld": 1, "walk_valid": 1, "walk_getgpa": 1},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-WALK-GPA")
async def test_walk_gpa_release_multihit(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg3 = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    await env.reset(cfg3)
    p = 0x430
    q_page = 0x431
    f_gpf = auto_fill(cfg3, p, 3, ppn=0x2300, s2_perms={"a": 0, "r": 0})
    f_dup = auto_fill(cfg3, q_page, 3, ppn=0x2301)
    await _put(env, f_gpf)
    await _put(env, f_dup)
    await _put(env, f_dup)  # duplicate key -> multi-hit on query
    await env.step(queries=(_q(0, p, 0),))
    await env.idle(1)  # register GPA occupancy
    s_block = await env.step(queries=(_q(1, 0x432, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-RELEASE-MULTIHIT",
        1,
        s_block,
        {"valid": 1, "miss": 1, "walk_valid": 0},
    )
    s_multi = await env.step(queries=(_q(0, q_page, 0),))
    assert s_multi.result(0).miss == 1
    # Multi-hit event releases the recorded GPA: different-page miss walks.
    s_after = await env.step(queries=(_q(2, 0x433, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-RELEASE-MULTIHIT",
        2,
        s_after,
        {"valid": 1, "miss": 1, "walk_valid": 1, "walk_getgpa": 0},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-WALK-GPA")
async def test_walk_gpa_release_fast_bypass(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg3 = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    await env.reset(cfg3)
    p = 0x440
    await _put(env, auto_fill(cfg3, p, 3, ppn=0x2400, s2_perms={"a": 0, "r": 0}))
    # First response is the GPF hit; next cycle query+good fill drives fast
    # bypass while the GPA candidate is registered and cleaned.
    await env.step(queries=(_q(0, p, 0),))
    f_good = auto_fill(cfg3, p, 3, ppn=0x2401, s1_pbmt=1)
    s_bypass = await env.step(queries=(_q(0, p, 0),), fill=f_good)
    check_dict(
        ut_check,
        "M-WALK-GPA-RELEASE-FASTBYPASS",
        0,
        s_bypass,
        {
            "valid": 1,
            "miss": 0,
            "gpf_ld": 0,
            "paddr": expected_paddr(page_vaddr(p, 0), 3, 0x2401),
            "pbmt": 1,
            "walk_valid": 0,
        },
    )
    # Fast-bypass cleanup must release the transient GPA record: a different
    # page miss already walks on the next edge.
    s_after = await env.step(queries=(_q(1, 0x441, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-RELEASE-FASTBYPASS",
        1,
        s_after,
        {"valid": 1, "miss": 1, "walk_valid": 1, "walk_getgpa": 0},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-WALK-GPA")
async def test_walk_gpa_count_full(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg3 = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    await env.reset(cfg3)
    p = 0x450
    await _put(env, auto_fill(cfg3, p, 3, ppn=0x2500, s2_perms={"a": 0, "r": 0}))
    await env.step(queries=(_q(0, p, 0),))
    await env.idle(1)  # register GPA occupancy
    s_occ = await env.step(queries=(_q(1, 0x451, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-COUNT-FULL",
        1,
        s_occ,
        {"valid": 1, "miss": 1, "walk_valid": 0},
    )
    # Filler getGpa returns for an unrelated stage do not match the GPA record.
    filler = make_fill(0x90000, 0, get_gpa=1)
    for _ in range(500):
        await env.step(fill=filler)
    # 500 increments is below the 9-bit full threshold: still occupied.
    s_mid = await env.step(queries=(_q(2, 0x452, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-COUNT-FULL",
        2,
        s_mid,
        {"valid": 1, "miss": 1, "walk_valid": 0},
    )
    for _ in range(20):
        await env.step(fill=filler)
    s_full = await env.step(queries=(_q(0, 0x453, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-COUNT-FULL",
        0,
        s_full,
        {"valid": 1, "miss": 1, "walk_valid": 1, "walk_getgpa": 0},
    )
    # Count reset by full: a new GPF candidate registers again.
    s_re = await env.step(queries=(_q(1, p, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-COUNT-FULL",
        1,
        s_re,
        {"valid": 1, "miss": 1, "gpf_ld": 1, "walk_valid": 1, "walk_getgpa": 1},
    )
    await env.idle(1)
    s_blocked = await env.step(queries=(_q(2, 0x454, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-COUNT-FULL",
        2,
        s_blocked,
        {"valid": 1, "miss": 1, "walk_valid": 0},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-WALK-GPA")
async def test_walk_gpa_reset_clear(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg3 = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    await env.reset(cfg3)
    p = 0x460
    await _put(env, auto_fill(cfg3, p, 3, ppn=0x2600, s2_perms={"a": 0, "r": 0}))
    await env.step(queries=(_q(0, p, 0),))
    await env.idle(1)
    s_occ = await env.step(queries=(_q(1, 0x461, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-RESET-CLEAR",
        1,
        s_occ,
        {"valid": 1, "miss": 1, "walk_valid": 0},
    )
    probe = await env.async_reset_probe()
    for lane in (0, 1, 2):
        check_dict(
            ut_check,
            "M-WALK-GPA-RESET-CLEAR",
            lane,
            probe,
            {"valid": 0, "protect_valid": 0, "walk_valid": 0},
        )
    await env.reset(cfg3)
    s_after = await env.step(queries=(_q(2, 0x462, 0),))
    check_dict(
        ut_check,
        "M-WALK-GPA-RESET-CLEAR",
        2,
        s_after,
        {"valid": 1, "miss": 1, "walk_valid": 1, "walk_getgpa": 0},
    )
    await env.finish(observe_cycles=1)
