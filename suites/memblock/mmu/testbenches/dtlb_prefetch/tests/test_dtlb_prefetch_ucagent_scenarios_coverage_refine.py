"""Targeted legal cases closing remaining functional-coverage bins.

These cases were added during refine_tests to cover legal combinations that the
original scenario suite did not drive: single-lane GPA registration on lane 2,
MXR-enabled read translation in stages 1/2/3, and hardware-prefetch queries
with a return in the same or previous cycle.  Each case compares independent
expected values against real DUT snapshots through ``ut_check``.
"""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions import Config, Query
from suites.memblock.mmu.testbenches.dtlb_prefetch.tests.tlb_ref import (
    PA_MASK,
    auto_fill,
    check_dict,
    expected_paddr,
    page_vaddr,
    stage_config,
    vpn_of,
)


@pytest.mark.scenario("S-WALK-GPA")
async def test_walk_gpa_register_lane2(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg3 = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    await env.reset(cfg3)
    p = 0x470
    await env.step(
        fill=auto_fill(cfg3, p, 3, ppn=0x2700, s2_perms={"a": 0, "r": 0})
    )
    await env.idle(1)
    s = await env.step(
        queries=(Query(lane=2, vaddr=page_vaddr(p, 0x20), from_hw_prefetch=0),)
    )
    check_dict(
        ut_check,
        "M-WALK-GPA-REGISTER",
        2,
        s,
        {
            "valid": 1,
            "miss": 1,
            "gpf_ld": 1,
            "walk_valid": 1,
            "walk_getgpa": 1,
            "walk_vpn": p,
            "walk_stage": 3,
        },
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-DATA-TRANSLATE")
@pytest.mark.parametrize("stage", [1, 2, 3])
async def test_data_perm_mxr_read_across_stages(uca_dtlb_prefetch_env, ut_check, stage):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(
        stage, vsatp_asid=0x22, vmid=0x33, dmode=1, io_csr_priv_mxr=1
    )
    await env.reset(cfg)
    vaddr = page_vaddr(0x7100 + stage, 0x40)
    ppn = 0x3100 + stage
    kwargs = {
        "ppn": ppn,
        "s1_perms": {"r": 0, "x": 1, "a": 1},
    }
    if stage in (2, 3):
        kwargs["s2_perms"] = {"r": 0, "x": 1, "a": 1}
    fill = auto_fill(cfg, vpn_of(vaddr), stage, **kwargs)
    await env.step(fill=fill)
    await env.idle(1)
    snap = await env.step(queries=(Query(lane=stage % 3, vaddr=vaddr),))
    check_dict(
        ut_check,
        "M-DATA-HIT-PADDR",
        stage % 3,
        snap,
        {
            "valid": 1,
            "miss": 0,
            "paddr": expected_paddr(vaddr, stage, ppn),
            "gpf_ld": 0,
            "pf_ld": 0,
            "af_ld": 0,
        },
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-WALK-BYPASS")
async def test_walk_prefetch_return_interval(uca_dtlb_prefetch_env, ut_check):
    env = uca_dtlb_prefetch_env
    cfg = stage_config(0, asid=0x11)
    await env.reset(cfg)
    # Same-cycle return with a hardware-prefetch query (bypass hit).
    v0 = page_vaddr(0x7200, 0x10)
    f0 = auto_fill(cfg, vpn_of(v0), 0, ppn=0x4100)
    s0 = await env.step(
        queries=(Query(lane=0, vaddr=v0, from_hw_prefetch=1),), fill=f0
    )
    check_dict(
        ut_check,
        "M-WALK-BYPASS-MATCH",
        0,
        s0,
        {
            "valid": 1,
            "miss": 0,
            "paddr": expected_paddr(v0, 0, 0x4100),
            "walk_valid": 0,
        },
    )
    # Previous-cycle return with a hardware-prefetch query (persistent hit).
    v1 = page_vaddr(0x7201, 0x20)
    f1 = auto_fill(cfg, vpn_of(v1), 0, ppn=0x4101)
    await env.step(fill=f1)
    s1 = await env.step(
        queries=(Query(lane=1, vaddr=v1, from_hw_prefetch=1),)
    )
    check_dict(
        ut_check,
        "M-WALK-BYPASS-TIMING",
        1,
        s1,
        {
            "valid": 1,
            "miss": 0,
            "paddr": expected_paddr(v1, 0, 0x4101),
            "walk_valid": 0,
        },
    )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-DATA-TRANSLATE")
@pytest.mark.scenario("S-DATA-DIRECT")
@pytest.mark.parametrize("pmm,translate", [(2, 1), (3, 1), (2, 0), (3, 0)])
async def test_pmm_effective_va_paths(uca_dtlb_prefetch_env, ut_check, pmm, translate):
    # Exercise pmm==2/3 sign-extension branches with translation enabled
    # (prevmEnable=1) and disabled (prevmEnable=0); pmm does not alter the
    # architectural translation result when checkfullva is tied off.
    env = uca_dtlb_prefetch_env
    if translate:
        cfg = stage_config(0, asid=0x11).replace(io_csr_pmm_menvcfg=pmm)
        await env.reset(cfg)
        vaddr = page_vaddr(0x06100 + pmm, 0x30)
        ppn = 0x5100 + pmm
        await env.step(fill=auto_fill(cfg, vpn_of(vaddr), 0, ppn=ppn))
        await env.idle(1)
        snap = await env.step(queries=(Query(lane=0, vaddr=vaddr),))
        check_dict(
            ut_check,
            "M-DATA-HIT-PADDR",
            0,
            snap,
            {"valid": 1, "miss": 0, "paddr": expected_paddr(vaddr, 0, ppn)},
        )
    else:
        cfg = Config(
            io_csr_satp_mode=0, io_csr_priv_dmode=1, io_csr_pmm_menvcfg=pmm
        )
        await env.reset(cfg)
        vaddr = page_vaddr(0x06200 + pmm, 0x34)
        snap = await env.step(queries=(Query(lane=0, vaddr=vaddr),))
        check_dict(
            ut_check,
            "M-DATA-DIRECT-PADDR",
            0,
            snap,
            {
                "valid": 1,
                "miss": 0,
                "paddr": vaddr & PA_MASK,
                "pbmt": 0,
                "protect_mode": 1,
            },
        )
    await env.finish(observe_cycles=1)


@pytest.mark.scenario("S-DATA-PERM")
async def test_data_perm_s2gpf_fake_s1_fill(uca_dtlb_prefetch_env, ut_check):
    # A legal stage-3 fill carrying a stage-2 GPF fault and a fake stage-1
    # entry (v=0, no pf/af, no leaf permissions): fake suppresses PF while the
    # stage-2 GPF is still reported.
    env = uca_dtlb_prefetch_env
    cfg = stage_config(3, vsatp_asid=0x55, vmid=0x66)
    await env.reset(cfg)
    vaddr = page_vaddr(0x06300, 0x44)
    fill = auto_fill(
        cfg,
        vpn_of(vaddr),
        3,
        ppn=0x5200,
        s1_v=0,
        s1_pf=0,
        s1_af=0,
        s2_gpf=1,
        s1_perms={"r": 0, "w": 0, "x": 0, "a": 0, "d": 0},
    )
    await env.step(fill=fill)
    await env.idle(1)
    snap = await env.step(queries=(Query(lane=0, vaddr=vaddr),))
    check_dict(
        ut_check,
        "M-DATA-PERM-GPF",
        0,
        snap,
        {"valid": 1, "gpf_ld": 1, "pf_ld": 0, "af_ld": 0},
    )
    await env.finish(observe_cycles=1)
