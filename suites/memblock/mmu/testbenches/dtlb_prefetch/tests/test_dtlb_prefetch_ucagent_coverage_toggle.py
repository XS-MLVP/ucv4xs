"""Targeted boundary patterns for native toggle-coverage closure.

These cases drive legal extreme field values through the public transaction
API and compare each response with the independent reference model.  They
extend the existing directed/random suites with all-ones/all-zeros data
patterns across all 48 table ways, configuration fields, fence/redirect/
pending pointer fields and high virtual-address bits so that native toggle
points are exercised in both directions.
"""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions import Config, Fence, Pending, Query, Redirect
from suites.memblock.mmu.testbenches.dtlb_prefetch.tests.tlb_ref import (
    PA_MASK,
    check_dict,
    expected_paddr,
    make_fill,
    page_vaddr,
    stage_config,
)

TAG_MASK = (1 << 35) - 1
PPN_ALL = (1 << 36) - 1
S1_PPN_ALL = (1 << 41) - 1
S2_PPN_ALL = (1 << 38) - 1
ALL_PERMS = {"d": 1, "a": 1, "g": 1, "u": 1, "x": 1, "w": 1, "r": 1}
ZERO_PERMS = {"d": 0, "a": 0, "g": 0, "u": 0, "x": 0, "w": 0, "r": 0}
S2_ALL_PERMS = {"d": 1, "a": 1, "x": 1, "w": 1, "r": 1}
S2_ZERO_PERMS = {"d": 0, "a": 0, "x": 0, "w": 0, "r": 0}


def _tag_for(sweep: int, index: int) -> int:
    # Keep all other tag bits high/low and encode the 64 distinct pages inside
    # tag[20:15], which is compared for level-1 and level-2 superpages.
    base = (TAG_MASK & ~(0x3F << 15)) | ((index & 0x3F) << 15)
    return (~base) & TAG_MASK if (sweep & 1) else base


def _idx_fields(valididx: int, pteidx: int):
    fields = {}
    for i in range(8):
        fields[f"io_ptw_resp_bits_s1_valididx_{i}"] = (valididx >> i) & 1
        fields[f"io_ptw_resp_bits_s1_pteidx_{i}"] = (pteidx >> i) & 1
    return fields


def _fill_for_sweep(sweep: int, index: int):
    tag = _tag_for(sweep, index)
    vpn = (tag << 3) | (index & 7)
    vaddr = page_vaddr(vpn, 0x400 + (index & 0xFF))
    if sweep == 0:
        fill = make_fill(
            vpn,
            3,
            ppn=PPN_ALL,
            level=0,
            n=0,
            asid=0xFFFF,
            vmid=0x3FFF,
            valididx=0xFF,
            pteidx=0xFF,
            from_hw_prefetch=1,
        )
        fill = fill.replace(
            io_ptw_resp_bits_s1_entry_ppn=S1_PPN_ALL,
            io_ptw_resp_bits_s2_entry_ppn=S2_PPN_ALL,
            **_idx_fields(0xFF, 0xFF),
        )
        return vpn, vaddr, fill, "hit"
    if sweep in (1, 3):
        level = 1 if sweep == 1 else 2
        fill = make_fill(
            vpn,
            0,
            ppn=PPN_ALL,
            level=level,
            n=0,
            s1_pbmt=3,
            s2_pbmt=3,
            asid=0xFFFF,
            vmid=0x3FFF,
            s1_perms=ALL_PERMS,
            s2_perms=S2_ALL_PERMS,
            s1_pf=1,
            s1_af=1,
            s2_gpf=1,
            s2_gaf=1,
            s1_v=1,
            valididx=0xFF,
            pteidx=0xFF,
            from_hw_prefetch=0,
        )
        fill = fill.replace(
            io_ptw_resp_bits_s1_entry_ppn=S1_PPN_ALL,
            io_ptw_resp_bits_s2_entry_ppn=S2_PPN_ALL,
            **_idx_fields(0xFF, 0xFF),
        )
        return vpn, vaddr, fill, "af"
    # Zero-payload sweep: sweep 2 also sets n=1; valididx=0 makes the entry
    # not match any subpage, so the follow-up query must miss.
    fill = make_fill(
        vpn,
        0,
        ppn=0,
        level=0,
        n=1 if sweep == 2 else 0,
        s1_pbmt=0,
        s2_pbmt=0,
        asid=0,
        vmid=0,
        s1_perms=ZERO_PERMS,
        s2_perms=S2_ZERO_PERMS,
        s1_pf=0,
        s1_af=0,
        s2_gpf=0,
        s2_gaf=0,
        s1_v=0,
        valididx=0x00,
        pteidx=0x00,
        from_hw_prefetch=0,
    )
    fill = fill.replace(
        io_ptw_resp_bits_s1_entry_ppn=0,
        io_ptw_resp_bits_s2_entry_ppn=0,
        **_idx_fields(0x00, 0x00),
    )
    return vpn, vaddr, fill, "miss"


@pytest.mark.scenario("S-TABLE-PERSIST")
@pytest.mark.scenario("S-DATA-TRANSLATE")
@pytest.mark.scenario("S-DATA-PERM")
@pytest.mark.scenario("S-DATA-MISS")
async def test_table_toggle_all_way_field_patterns(uca_dtlb_prefetch_env, ut_check):
    # Five 64-fill sweeps exercise every replacement-tree leaf repeatedly:
    #   sweep 0: stage-3 all-ones payload (clean hit, all-ones PA)
    #   sweep 1: stage-0 all-ones payload, level-1 superpage (AF response)
    #   sweep 2: stage-0 all-zeros payload, n=1, valididx=0 (miss)
    #   sweep 3: stage-0 all-ones payload, level-2 superpage (AF response)
    #   sweep 4: stage-0 all-zeros payload (miss)
    # A reset before each sweep clears the replacement tree/valid bits while
    # entry data registers keep their prior values, so each entry bit moves in
    # both directions across the five sweeps.
    env = uca_dtlb_prefetch_env
    cfg0 = stage_config(0, asid=0xFFFF).replace(io_csr_hgatp_vmid=0x3FFF)
    cfg3 = stage_config(3, vsatp_asid=0xFFFF, vmid=0x3FFF)
    for sweep in range(5):
        cfg = cfg3 if sweep == 0 else cfg0
        await env.reset(cfg)
        for index in range(64):
            _vpn, vaddr, fill, outcome = _fill_for_sweep(sweep, index)
            await env.step(fill=fill)
            await env.idle(1)
            snap = await env.step(
                queries=tuple(Query(lane=lane, vaddr=vaddr) for lane in (0, 1, 2))
            )
            for lane in (0, 1, 2):
                if outcome == "hit":
                    check_dict(
                        ut_check,
                        "M-DATA-HIT-PADDR",
                        lane,
                        snap,
                        {
                            "valid": 1,
                            "miss": 0,
                            "paddr": expected_paddr(vaddr, 3, PPN_ALL),
                            "pbmt": 0,
                            "af_ld": 0,
                            "pf_ld": 0,
                            "gpf_ld": 0,
                        },
                    )
                elif outcome == "af":
                    check_dict(
                        ut_check,
                        "M-DATA-PERM-AF",
                        lane,
                        snap,
                        {
                            "valid": 1,
                            "miss": 0,
                            "af_ld": 1,
                            "pf_ld": 0,
                            "gpf_ld": 0,
                        },
                    )
                else:
                    check_dict(
                        ut_check,
                        "M-DATA-MISS-FLAG",
                        lane,
                        snap,
                        {"valid": 1, "miss": 1},
                    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-DATA-DIRECT")
async def test_cfg_fence_redirect_pending_extremes(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg_max = Config(
        io_csr_satp_mode=0xF,
        io_csr_satp_asid=0xFFFF,
        io_csr_satp_changed=1,
        io_csr_vsatp_mode=0xF,
        io_csr_vsatp_asid=0xFFFF,
        io_csr_vsatp_changed=1,
        io_csr_hgatp_mode=0xF,
        io_csr_hgatp_vmid=0xFFFF,
        io_csr_hgatp_changed=1,
        io_csr_mbmc_BME=1,
        io_csr_mbmc_CMODE=1,
        io_csr_priv_mxr=1,
        io_csr_priv_sum=1,
        io_csr_priv_vmxr=1,
        io_csr_priv_vsum=1,
        io_csr_priv_virt=1,
        io_csr_priv_virtChanged=1,
        io_csr_priv_fenceVirt=1,
        io_csr_priv_spvp=1,
        io_csr_priv_imode=3,
        io_csr_priv_dmode=3,
        io_csr_pfRefresh_enable=1,
        io_csr_pmm_mseccfg=3,
        io_csr_pmm_menvcfg=3,
        io_csr_pmm_henvcfg=3,
        io_csr_pmm_hstatus=3,
        io_csr_pmm_senvcfg=3,
    )
    await env.reset(cfg_max)
    cfg_sv48 = cfg_max.replace(
        io_csr_satp_mode=9, io_csr_vsatp_mode=9, io_csr_hgatp_mode=9
    )
    vaddr_all = (1 << 50) - 1
    fence_hv = Fence(
        io_sfence_valid=1,
        io_sfence_bits_rs1=1,
        io_sfence_bits_rs2=1,
        io_sfence_bits_addr=(1 << 50) - 1,
        io_sfence_bits_id=0xFFFF,
        io_sfence_bits_hv=1,
        io_sfence_bits_hg=0,
    )
    fence_hg = Fence(
        io_sfence_valid=1,
        io_sfence_bits_rs1=1,
        io_sfence_bits_rs2=1,
        io_sfence_bits_addr=(1 << 50) - 1,
        io_sfence_bits_id=0xFFFF,
        io_sfence_bits_hv=0,
        io_sfence_bits_hg=1,
    )
    redirect_all = Redirect(
        io_redirect_valid=1,
        io_redirect_bits_level=1,
        io_redirect_bits_robIdx_flag=1,
        io_redirect_bits_robIdx_value=0xFF,
        io_redirect_bits_robIdx_isFormer=1,
    )
    pending_all = Pending(
        io_robPendingPtr_flag=1,
        io_robPendingPtr_value=0xFF,
        io_robPendingPtr_isFormer=1,
    )
    snap = await env.step(
        queries=(Query(lane=0, vaddr=vaddr_all),),
        fence=fence_hv,
        redirect=redirect_all,
        pending=pending_all,
        cfg=cfg_max,
    )
    check_dict(
        ut_check,
        "M-DATA-DIRECT-PADDR",
        0,
        snap,
        {
            "valid": 1,
            "miss": 0,
            "paddr": vaddr_all & PA_MASK,
            "pbmt": 0,
            "protect_mode": 3,
        },
    )
    snap1 = await env.step(
        queries=(Query(lane=1, vaddr=vaddr_all),),
        fence=fence_hg,
        pending=Pending(),
        cfg=cfg_sv48,
    )
    check_dict(
        ut_check,
        "M-DATA-DIRECT-PADDR",
        1,
        snap1,
        {
            "valid": 1,
            "miss": 0,
            "paddr": vaddr_all & PA_MASK,
            "pbmt": 0,
            "protect_mode": 3,
        },
    )
    await env.reset(Config())
    snap0 = await env.step(queries=(Query(lane=2, vaddr=0),), pending=Pending())
    check_dict(
        ut_check,
        "M-DATA-DIRECT-PADDR",
        2,
        snap0,
        {"valid": 1, "miss": 0, "paddr": 0, "pbmt": 0, "protect_mode": 0},
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-DATA-MISS")
@pytest.mark.scenario("S-WALK-ISSUE")
async def test_walk_high_vpn_miss_and_zero(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    await env.reset(cfg)
    vaddr_all = (1 << 50) - 1
    vpn_all = vaddr_all >> 12
    for lane in (0, 1, 2):
        snap = await env.step(queries=(Query(lane=lane, vaddr=vaddr_all),))
        check_dict(
            ut_check,
            "M-WALK-ISSUE-META",
            lane,
            snap,
            {
                "valid": 1,
                "miss": 1,
                "walk_valid": 1,
                "walk_vpn": vpn_all,
                "walk_stage": 0,
                "walk_getgpa": 0,
                "walk_prefetch": 0,
            },
        )
        snap0 = await env.step(queries=(Query(lane=lane, vaddr=0),))
        check_dict(
            ut_check,
            "M-WALK-ISSUE-META",
            lane,
            snap0,
            {
                "valid": 1,
                "miss": 1,
                "walk_valid": 1,
                "walk_vpn": 0,
                "walk_stage": 0,
                "walk_getgpa": 0,
                "walk_prefetch": 0,
            },
        )
    await env.finish(observe_cycles=1)
