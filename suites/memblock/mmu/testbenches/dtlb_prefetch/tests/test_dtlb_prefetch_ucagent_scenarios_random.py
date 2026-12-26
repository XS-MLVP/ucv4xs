"""Reproducible constrained-random scenario cases for TLB_3.

Each case derives its Python input stream from the pytest task seed
(``toffee_ut_seed``) so a targeted run and the full regression replay the
same legal transactions.  Expected values still come from the independent
models in ``tlb_ref``; random data only widens the sampled input/history
combinations beyond the directed cases.
"""

from __future__ import annotations

from random import Random

import pytest

from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions import Query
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
    translation_enabled,
    vpn_of,
)


def _random_stage_config(rng: Random, stage: int, *, dmode: int = 1, **changes: int):
    return stage_config(
        stage,
        asid=rng.randrange(1, 0x10000),
        vsatp_asid=rng.randrange(1, 0x10000),
        vmid=rng.randrange(0, 0x4000),
        dmode=dmode,
        **changes,
    )


@pytest.mark.random
@pytest.mark.scenario("S-DATA-TRANSLATE")
async def test_random_data_translate_hits(uca_dtlb_prefetch_env, ut_check, request):
    env = uca_dtlb_prefetch_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    for sample in range(12):
        stage = rng.choice([0, 1, 2, 3])
        level = rng.choice([0, 1, 2]) if stage == 0 else 0
        cfg = _random_stage_config(rng, stage)
        await env.reset(cfg)
        offset = rng.randrange(0, 0x1000)
        if level == 0:
            vpn = rng.randrange(1, 1 << 36)
            ppn = rng.randrange(0, 1 << 36)
        elif level == 1:
            vpn = rng.randrange(1, 1 << 29) << 9
            ppn = rng.randrange(1, 1 << 27) << 9
        else:
            vpn = rng.randrange(1, 1 << 20) << 18
            ppn = rng.randrange(1, 1 << 18) << 18
        vaddr = page_vaddr(vpn, offset)
        s1_pbmt = rng.randrange(4)
        s2_pbmt = rng.randrange(4)
        lane = rng.randrange(3)
        fill = auto_fill(
            cfg,
            vpn_of(vaddr),
            stage,
            ppn=ppn,
            level=level,
            s1_pbmt=s1_pbmt,
            s2_pbmt=s2_pbmt,
        )
        await env.step(fill=fill)
        snap = await env.step(queries=(Query(lane=lane, vaddr=vaddr),))
        exp_paddr = expected_paddr(vaddr, stage, ppn, level=level)
        exp_pbmt = expected_pbmt(stage, s1_pbmt, s2_pbmt)
        print(
            f"seed={seed} sample={sample} stage={stage} level={level} "
            f"vpn={vpn:#x} vaddr={vaddr:#x} ppn={ppn:#x} "
            f"pbmt={exp_pbmt} lane={lane}"
        )
        check_dict(
            ut_check,
            "M-DATA-HIT-PADDR",
            lane,
            snap,
            {"valid": 1, "miss": 0, "paddr": exp_paddr},
        )
        check_dict(ut_check, "M-DATA-HIT-PBMT", lane, snap, {"pbmt": exp_pbmt})
        check_dict(
            ut_check, "M-DATA-HIT-STAGE", lane, snap, {"walk_stage": stage}
        )
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-DATA-PERM")
async def test_random_data_perm_and_priority(uca_dtlb_prefetch_env, ut_check, request):
    env = uca_dtlb_prefetch_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    for sample in range(18):
        stage = rng.choice([0, 1, 2, 3])
        dmode = rng.choice([0, 1, 3])
        cfg = _random_stage_config(
            rng,
            stage,
            dmode=dmode,
            io_csr_priv_sum=rng.randrange(2),
            io_csr_priv_mxr=rng.randrange(2),
            io_csr_priv_vmxr=rng.randrange(2),
            io_csr_priv_vsum=rng.randrange(2),
        )
        await env.reset(cfg)
        virt = 0 if stage == 0 else 1
        vaddr = page_vaddr(rng.randrange(1, 1 << 24), rng.randrange(0, 0x1000))
        s1 = {
            "d": rng.randrange(2),
            "a": rng.randrange(2),
            "g": rng.randrange(2),
            "u": rng.randrange(2),
            "x": rng.randrange(2),
            "w": rng.randrange(2),
            "r": rng.randrange(2),
        }
        s2 = {
            "d": rng.randrange(2),
            "a": rng.randrange(2),
            "x": rng.randrange(2),
            "w": rng.randrange(2),
            "r": rng.randrange(2),
        }
        s1_pf = 1 if rng.random() < 0.15 else 0
        s1_af = 1 if rng.random() < 0.15 else 0
        s2_gpf = 1 if rng.random() < 0.15 else 0
        s2_gaf = 1 if rng.random() < 0.15 else 0
        s1_v = 0 if rng.random() < 0.12 else 1
        lane = rng.randrange(3)
        fill = auto_fill(
            cfg,
            vpn_of(vaddr),
            stage,
            ppn=rng.randrange(0, 1 << 24),
            s1_perms=s1,
            s2_perms=s2,
            s1_pf=s1_pf,
            s1_af=s1_af,
            s2_gpf=s2_gpf,
            s2_gaf=s2_gaf,
            s1_v=s1_v,
        )
        await env.step(fill=fill)
        snap = await env.step(queries=(Query(lane=lane, vaddr=vaddr),))
        perms = entry_perms_from_fill(fill)
        enabled = translation_enabled(cfg, virt)
        acc = expected_access(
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
        if not enabled:
            exp = {
                "valid": 1,
                "miss": 0,
                "paddr": vaddr & PA_MASK,
                "pbmt": 0,
                **acc,
            }
            tag = "M-DATA-PERM-PF"
        else:
            exp = {"valid": 1, **acc}
            if not (stage == 3 and acc["gpf_ld"]):
                exp["miss"] = 0
            if acc["af_ld"]:
                tag = "M-DATA-PERM-AF"
            elif acc["pf_ld"]:
                tag = "M-DATA-PERM-PF"
            elif acc["gpf_ld"]:
                tag = "M-DATA-PERM-GPF"
            else:
                tag = "M-DATA-PERM-PF"
        print(
            f"seed={seed} sample={sample} stage={stage} dmode={dmode} "
            f"vaddr={vaddr:#x} s1={s1} s2={s2} pf={s1_pf} af={s1_af} "
            f"gpf={s2_gpf} gaf={s2_gaf} v={s1_v} exp={acc} tag={tag}"
        )
        check_dict(ut_check, tag, lane, snap, exp)
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-WALK-BYPASS")
async def test_random_walk_bypass_match_and_mismatch(uca_dtlb_prefetch_env, ut_check, request):
    env = uca_dtlb_prefetch_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    for sample in range(16):
        stage = rng.choice([0, 1, 2, 3])
        cfg = _random_stage_config(rng, stage)
        await env.reset(cfg)
        vpn = rng.randrange(1, 1 << 24)
        vaddr = page_vaddr(vpn, rng.randrange(0, 0x1000))
        ppn = rng.randrange(0, 1 << 30)
        s1_pbmt = rng.randrange(4)
        s2_pbmt = rng.randrange(4)
        lane = rng.randrange(3)
        prefetch = rng.randrange(2)
        fill = auto_fill(
            cfg, vpn, stage, ppn=ppn, s1_pbmt=s1_pbmt, s2_pbmt=s2_pbmt
        )
        if rng.random() < 0.5:
            snap = await env.step(
                queries=(
                    Query(lane=lane, vaddr=vaddr, from_hw_prefetch=prefetch),
                ),
                fill=fill,
            )
            exp_paddr = expected_paddr(vaddr, stage, ppn)
            exp_pbmt = expected_pbmt(stage, s1_pbmt, s2_pbmt)
            print(
                f"seed={seed} sample={sample} kind=match stage={stage} "
                f"vpn={vpn:#x} vaddr={vaddr:#x} ppn={ppn:#x} "
                f"pbmt={exp_pbmt} lane={lane} prefetch={prefetch}"
            )
            check_dict(
                ut_check,
                "M-WALK-BYPASS-MATCH",
                lane,
                snap,
                {
                    "valid": 1,
                    "miss": 0,
                    "paddr": exp_paddr,
                    "pbmt": exp_pbmt,
                    "walk_valid": 0,
                },
            )
        else:
            kinds = ["tag"]
            if stage == 0:
                kinds.append("valididx")
            if stage in (1, 3):
                kinds.append("addr_low")
            if stage in (0, 1):
                kinds.append("asid")
            if stage in (1, 2, 3):
                kinds.append("vmid")
            kinds.append("stage")
            kind = rng.choice(kinds)
            bad = fill
            if kind == "tag":
                bad = auto_fill(
                    cfg, vpn ^ 8, stage, ppn=ppn,
                    s1_pbmt=s1_pbmt, s2_pbmt=s2_pbmt,
                )
            elif kind == "valididx":
                bad_idx = 1 << (((vpn & 7) + 1) & 7)
                bad = auto_fill(
                    cfg, vpn, stage, ppn=ppn,
                    s1_pbmt=s1_pbmt, s2_pbmt=s2_pbmt, valididx=bad_idx,
                )
            elif kind == "addr_low":
                bad = fill.replace(
                    io_ptw_resp_bits_s1_addr_low=(vpn & 7) ^ 1
                )
            elif kind == "asid":
                cur_asid = (
                    cfg.supervisor_asid if stage == 0 else cfg.guest_asid
                )
                bad = auto_fill(
                    cfg, vpn, stage, ppn=ppn,
                    s1_pbmt=s1_pbmt, s2_pbmt=s2_pbmt,
                    asid=cur_asid ^ 0x100,
                )
            elif kind == "vmid":
                bad = auto_fill(
                    cfg, vpn, stage, ppn=ppn,
                    s1_pbmt=s1_pbmt, s2_pbmt=s2_pbmt,
                    vmid=(cfg.vmid ^ 1) & 0x3FFF,
                )
            else:
                other = (stage + 1) % 4
                bad = auto_fill(
                    cfg, vpn, other, ppn=ppn,
                    s1_pbmt=s1_pbmt, s2_pbmt=s2_pbmt,
                )
            snap = await env.step(
                queries=(
                    Query(lane=lane, vaddr=vaddr, from_hw_prefetch=prefetch),
                ),
                fill=bad,
            )
            print(
                f"seed={seed} sample={sample} kind=mismatch:{kind} "
                f"stage={stage} vpn={vpn:#x} lane={lane} prefetch={prefetch}"
            )
            check_dict(
                ut_check,
                "M-WALK-BYPASS-MISMATCH",
                lane,
                snap,
                {"valid": 1, "miss": 1},
            )
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-WALK-ISSUE")
@pytest.mark.scenario("S-DATA-MISS")
async def test_random_walk_issue_metadata(uca_dtlb_prefetch_env, ut_check, request):
    env = uca_dtlb_prefetch_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    for sample in range(10):
        stage = rng.choice([0, 1, 2, 3])
        cfg = _random_stage_config(rng, stage)
        await env.reset(cfg)
        nlanes = rng.choice([1, 2, 3])
        lanes = sorted(rng.sample([0, 1, 2], nlanes))
        queries = []
        for lane in lanes:
            vaddr = page_vaddr(
                rng.randrange(1, 1 << 24), rng.randrange(0, 0x1000)
            )
            queries.append(
                Query(
                    lane=lane,
                    vaddr=vaddr,
                    from_hw_prefetch=rng.randrange(2),
                )
            )
        snap = await env.step(queries=tuple(queries))
        for query in queries:
            vpn = vpn_of(query.vaddr)
            print(
                f"seed={seed} sample={sample} stage={stage} lane={query.lane} "
                f"vaddr={query.vaddr:#x} prefetch={query.from_hw_prefetch}"
            )
            check_dict(
                ut_check,
                "M-WALK-ISSUE-VALID",
                query.lane,
                snap,
                {"valid": 1, "miss": 1, "walk_valid": 1},
            )
            check_dict(
                ut_check,
                "M-WALK-ISSUE-META",
                query.lane,
                snap,
                {
                    "walk_valid": 1,
                    "walk_vpn": vpn,
                    "walk_stage": stage,
                    "walk_prefetch": query.from_hw_prefetch,
                },
            )
            check_dict(
                ut_check,
                "M-WALK-ISSUE-GETGPA",
                query.lane,
                snap,
                {"walk_getgpa": 0},
            )
            check_dict(
                ut_check,
                "M-DATA-MISS-FLAG",
                query.lane,
                snap,
                {"valid": 1, "miss": 1},
            )
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-TABLE-PERSIST")
async def test_random_table_persist_contexts(uca_dtlb_prefetch_env, ut_check, request):
    env = uca_dtlb_prefetch_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    for sample in range(6):
        stage = rng.choice([0, 1, 2, 3])
        cfg = _random_stage_config(rng, stage)
        await env.reset(cfg)
        used = set()
        entries = []
        for _ in range(rng.choice([2, 3])):
            while True:
                vpn = rng.randrange(1, 1 << 22)
                if vpn not in used:
                    used.add(vpn)
                    break
            ppn = rng.randrange(0, 1 << 30)
            s1_pbmt = rng.randrange(4)
            s2_pbmt = rng.randrange(4)
            fill = auto_fill(
                cfg, vpn, stage, ppn=ppn,
                s1_pbmt=s1_pbmt, s2_pbmt=s2_pbmt,
            )
            await env.step(fill=fill)
            await env.idle(1)
            entries.append((vpn, ppn, s1_pbmt, s2_pbmt, fill))
        await env.idle(1)
        for index, (vpn, ppn, s1_pbmt, s2_pbmt, fill) in enumerate(entries):
            vaddr = page_vaddr(vpn, rng.randrange(0, 0x1000))
            lane = index % 3
            snap = await env.step(queries=(Query(lane=lane, vaddr=vaddr),))
            exp_paddr = expected_paddr(vaddr, stage, ppn)
            exp_pbmt = expected_pbmt(stage, s1_pbmt, s2_pbmt)
            actual = snap.result(lane)
            print(
                f"seed={seed} sample={sample} kind=hit stage={stage} "
                f"vpn={vpn:#x} vaddr={vaddr:#x} ppn={ppn:#x} "
                f"pbmt={exp_pbmt} lane={lane} cfg={cfg} "
                f"entries={[hex(e[0]) for e in entries]} "
                f"actual=({actual.valid},{actual.miss},{actual.paddr:#x},{actual.pbmt}) "
                f"fill={fill}"
            )
            check_dict(
                ut_check,
                "M-TABLE-PERSIST-MULTI",
                lane,
                snap,
                {
                    "valid": 1,
                    "miss": 0,
                    "paddr": exp_paddr,
                    "pbmt": exp_pbmt,
                },
            )
        m_vpn = rng.randrange(1, 1 << 22)
        while m_vpn in used:
            m_vpn = rng.randrange(1, 1 << 22)
        m_vaddr = page_vaddr(m_vpn, rng.randrange(0, 0x1000))
        m_ppn = rng.randrange(0, 1 << 30)
        mkinds = ["tag", "valididx"]
        if stage in (0, 1):
            mkinds.append("asid")
        if stage in (1, 2, 3):
            mkinds.append("vmid")
        mkind = rng.choice(mkinds)
        if mkind == "tag":
            mfill = auto_fill(cfg, m_vpn ^ 8, stage, ppn=m_ppn)
        elif mkind == "valididx":
            mfill = auto_fill(
                cfg, m_vpn, stage, ppn=m_ppn,
                valididx=1 << (((m_vpn & 7) + 1) & 7),
            )
        elif mkind == "asid":
            cur_asid = (
                cfg.supervisor_asid if stage == 0 else cfg.guest_asid
            )
            mfill = auto_fill(
                cfg, m_vpn, stage, ppn=m_ppn, asid=cur_asid ^ 0x100
            )
        else:
            mfill = auto_fill(
                cfg, m_vpn, stage, ppn=m_ppn,
                vmid=(cfg.vmid ^ 1) & 0x3FFF,
            )
        await env.step(fill=mfill)
        await env.idle(1)
        msnap = await env.step(queries=(Query(lane=0, vaddr=m_vaddr),))
        print(
            f"seed={seed} sample={sample} kind=mismatch:{mkind} "
            f"stage={stage} vpn={m_vpn:#x} vaddr={m_vaddr:#x}"
        )
        check_dict(
            ut_check,
            "M-TABLE-PERSIST-MISMATCH",
            0,
            msnap,
            {"valid": 1, "miss": 1},
        )
    await env.finish(observe_cycles=1)
