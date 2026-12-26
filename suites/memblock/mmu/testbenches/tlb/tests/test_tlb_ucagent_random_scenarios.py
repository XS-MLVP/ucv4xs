"""Constrained-random scenario tests with a replayable task seed.

Every sample derives its stimulus from ``Random(seed)`` where ``seed`` is the
task requested seed already wired by the root ``native_dut`` fixture to
``+verilator+seed+<seed>``.  Each accepted query is checked on its t+1
response against an independent specification model (no DUT output or internal
state is read to build expectations), and finite sequences settle via
``env.finish``.
"""

from random import Random

import pytest

from suites.memblock.mmu.testbenches.tlb.env.ucagent.tlb_ref import (
    MASK38,
    MASK50,
    bare_expectation,
    cfg_stage0,
    cfg_stage1,
    cfg_stage2,
    cfg_stage3,
    check_cell,
    gpaddr_from_s1,
    hit_expectation,
    hit_expectation_paddr,
    miss_expectation,
    paddr_level,
    query,
    refill,
    s1_payload,
    s2_payload,
    s3_payload,
)

_MASK64 = (1 << 64) - 1


def _task_seed(request):
    return int(request.config.getoption("toffee_ut_seed"))


def _sign_extend_bad(fullva, top_bit):
    """True when bits 63:top_bit+1 do not replicate sign bit top_bit."""
    sign = (fullva >> top_bit) & 1
    upper = fullva >> (top_bit + 1)
    width = 63 - top_bit
    expected = ((1 << width) - 1) if sign else 0
    return upper != expected


def _precheck_model(fullva, *, virt, satp_mode, vsatp_mode, hgatp_mode, imode):
    """Independent precheck per component_spec.md P-QUERY."""
    vs_on = vsatp_mode in (8, 9)
    g_on = hgatp_mode in (8, 9)
    if not virt:
        stage = 0
        enabled = imode != 3 and satp_mode in (8, 9)
        kind = "main" if enabled else "none"
        governing = satp_mode
    else:
        if vsatp_mode != 0 and hgatp_mode != 0:
            stage = 3
        elif vsatp_mode == 0:
            stage = 2
        else:
            stage = 1
        enabled = imode != 3 and (vs_on or g_on)
        governing = vsatp_mode
        if not enabled:
            kind = "none"
        elif stage == 1:
            kind = "vs"
        elif stage == 2:
            kind = "g"
        else:
            kind = "two"
    pf = gpf = af = 0
    if not enabled:
        af = int((fullva >> 48) != 0)
    elif kind == "g":
        gpf = int(((fullva >> 50) != 0) if hgatp_mode == 9 else ((fullva >> 41) != 0))
    else:
        mode = satp_mode if kind == "main" else vsatp_mode
        pf = int(_sign_extend_bad(fullva, 47 if mode == 9 else 38))
    return {
        "stage": stage,
        "enabled": enabled,
        "pf": pf,
        "gpf": gpf,
        "af": af,
        "governing": governing,
    }


def _precheck_expected(fullva, model):
    vaddr = fullva & MASK50
    stage = model["stage"]
    enabled = model["enabled"]
    if model["pf"] or model["gpf"] or model["af"]:
        return {
            "io_requestor_0_resp_bits_excp_0_pf_instr": model["pf"],
            "io_requestor_0_resp_bits_excp_0_gpf_instr": model["gpf"],
            "io_requestor_0_resp_bits_excp_0_af_instr": model["af"],
            "io_requestor_0_resp_bits_miss": 0,
            "io_requestor_0_resp_bits_isForVSnonLeafPTE": 0,
            "io_requestor_0_resp_bits_gpaddr_0": fullva & ((1 << 51) - 1),
            "io_ptw_req_0_valid": int(enabled),
            "io_ptw_req_0_bits_vpn": (vaddr >> 12) & MASK38,
            "io_ptw_req_0_bits_s2xlate": stage,
            "io_ptw_req_0_bits_getGpa": 0,
        }
    if enabled:
        return miss_expectation(vaddr, stage=stage)
    return bare_expectation(vaddr)


def _random_fullva(rng):
    """Mix canonical, boundary violation, and upper-bit address classes."""
    choices = (
        lambda: rng.randrange(0, 1 << 38),
        lambda: rng.randrange(1 << 38, 1 << 47),
        lambda: ((1 << 64) - (1 << 39)) | rng.randrange(0, 1 << 38),
        lambda: (1 << 38) | rng.randrange(0, 1 << 37),
        lambda: (1 << 47) | rng.randrange(0, 1 << 46),
        lambda: (rng.randrange(1, 1 << 16) << 48) | rng.randrange(0, 1 << 48),
        lambda: rng.choice(
            (
                (1 << 38) - 1,
                1 << 38,
                (1 << 39) - 1,
                (1 << 41) - 1,
                1 << 41,
                (1 << 47) - 1,
                1 << 47,
                (1 << 50) - 1,
                1 << 50,
                (1 << 64) - (1 << 47),
                (1 << 64) - (1 << 39),
            )
        ),
    )
    return rng.choice(choices)() & _MASK64


def _random_precheck_config(rng):
    virt = rng.randrange(2)
    imode = rng.choice((0, 1, 3))
    asid = rng.randrange(0, 1 << 16)
    vmid = rng.randrange(0, 1 << 14)
    if not virt:
        satp = rng.choice((0, 8, 9))
        if satp == 0:
            cfg = {"io_csr_priv_imode": imode}
        else:
            cfg = cfg_stage0(mode=satp, asid=asid, imode=imode)
        params = dict(
            virt=0, satp_mode=satp, vsatp_mode=0, hgatp_mode=0, imode=imode
        )
        return cfg, params
    vsatp = rng.choice((0, 8, 9))
    hgatp = rng.choice((0, 8, 9))
    cfg = {
        "io_csr_priv_imode": imode,
        "io_csr_priv_virt": 1,
        "io_csr_satp_mode": 0,
        "io_csr_satp_asid": 0,
        "io_csr_vsatp_mode": vsatp,
        "io_csr_vsatp_asid": asid,
        "io_csr_hgatp_mode": hgatp,
        "io_csr_hgatp_vmid": vmid,
    }
    return cfg, dict(
        virt=1, satp_mode=0, vsatp_mode=vsatp, hgatp_mode=hgatp, imode=imode
    )


@pytest.mark.random
@pytest.mark.scenario("S-PRE-MODE")
async def test_random_pre_mode_address_matrix(uca_tlb_env, ut_check, request):
    """Random legal mode/address combinations against the P-QUERY precheck."""
    env = uca_tlb_env
    seed = _task_seed(request)
    rng = Random(seed)
    for trial in range(12):
        cfg, params = _random_precheck_config(rng)
        await env.reset(config=cfg)
        fullva = _random_fullva(rng)
        vaddr = fullva & MASK50
        print(f"seed={seed} trial={trial} cfg={params} fullva={fullva:#x}")
        model = _precheck_model(fullva, **params)
        if not model["enabled"]:
            matrix = "M-PRE-AF" if model["af"] else "M-PRE-NOTRANS"
        elif model["pf"]:
            matrix = (
                "M-PRE-PF-SV39" if model["governing"] == 8 else "M-PRE-PF-SV48"
            )
        elif model["gpf"]:
            matrix = "M-PRE-GPF-G"
        else:
            matrix = "M-PRE-STAGE"
        _, rec = await query(env, vaddr, fullva=fullva)
        check_cell(
            env, ut_check, matrix, _precheck_expected(fullva, model), rec,
            label=f"pre-mode-{trial}",
        )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.random
@pytest.mark.scenario("S-MAP-HIT")
async def test_random_map_hit_fields_and_levels(uca_tlb_env, ut_check, request):
    """Random stage/level/ppn/address/PBMT hits against OR-LOOKUP."""
    env = uca_tlb_env
    seed = _task_seed(request)
    rng = Random(seed)
    for trial in range(10):
        stage = rng.choice((0, 2, 3))
        offset = rng.randrange(0, 1 << 12)
        ppn = rng.randrange(0, 1 << 36)
        pbmt = rng.randrange(0, 4)
        if stage == 0:
            mode = rng.choice((8, 9))
            asid = rng.randrange(0, 1 << 16)
            await env.reset(config=cfg_stage0(mode=mode, asid=asid))
            max_level = 3 if mode == 9 else 2
            level = rng.choice(tuple(range(max_level + 1)))
            n_form = level == 0 and rng.random() < 0.4
            vpn_limit = (1 << 35) if mode == 9 else (1 << 26)
            base_vpn = rng.randrange(0, vpn_limit)
            ignored = (1 << (9 * level)) - 1
            refill_vpn = base_vpn & ~ignored
            if n_form:
                refill_vpn = base_vpn & ~0xF
                query_vpn = refill_vpn | rng.randrange(0, 16)
            else:
                query_vpn = refill_vpn | (
                    rng.randrange(0, 1 << (9 * level)) if level else 0
                )
            vaddr = (query_vpn << 12) | offset
            payload = s1_payload(
                refill_vpn,
                stage=0,
                ppn0=ppn,
                level=level,
                n=n_form,
                asid=asid,
                pbmt=pbmt,
            )
            if n_form:
                eff_ppn = (ppn & ~0xF) | (query_vpn & 0xF)
                expected = hit_expectation(vaddr, eff_ppn, pbmt=pbmt)
                gpaddr = gpaddr_from_s1(
                    vaddr,
                    payload["io_ptw_resp_bits_s1_entry_ppn"],
                    payload["io_ptw_resp_bits_s1_ppn_low_0"],
                    level=0,
                    n=True,
                )
            else:
                expected = hit_expectation_paddr(
                    paddr_level(vaddr, ppn, level), pbmt=pbmt
                )
                gpaddr = gpaddr_from_s1(
                    vaddr,
                    payload["io_ptw_resp_bits_s1_entry_ppn"],
                    payload["io_ptw_resp_bits_s1_ppn_low_0"],
                    level=level,
                )
            bypass = rng.random() < 0.5
            print(
                f"seed={seed} trial={trial} stage=0 mode={mode} level={level} "
                f"n={int(n_form)} bypass={int(bypass)} vaddr={vaddr:#x} "
                f"ppn={ppn:#x} pbmt={pbmt}"
            )
            if bypass:
                _, rec = await query(env, vaddr, refill_payload=payload)
                expected["io_requestor_0_resp_bits_gpaddr_0"] = gpaddr
                check_cell(
                    env, ut_check, "M-MAP-GPA", expected, rec,
                    label=f"hit-bypass-{trial}",
                )
                check_cell(
                    env, ut_check, "M-MAP-PBMT", expected, rec,
                    label=f"hit-bypass-pbmt-{trial}",
                )
            else:
                await refill(env, payload)
                _, rec = await query(env, vaddr)
                check_cell(
                    env, ut_check, "M-MAP-LEVEL", expected, rec,
                    label=f"hit-level-{trial}",
                )
                check_cell(
                    env, ut_check, "M-MAP-PBMT", expected, rec,
                    label=f"hit-pbmt-{trial}",
                )
        elif stage == 2:
            mode = rng.choice((8, 9))
            vmid = rng.randrange(0, 1 << 14)
            await env.reset(config=cfg_stage2(hgatp_vmid=vmid, hgatp_mode=mode))
            vpn_limit = (1 << 29) if mode == 8 else (1 << 38)
            vpn = rng.randrange(0, vpn_limit)
            vaddr = (vpn << 12) | offset
            payload = s2_payload(vpn, ppn0=ppn, vmid=vmid, pbmt=pbmt)
            print(
                f"seed={seed} trial={trial} stage=2 mode={mode} "
                f"vaddr={vaddr:#x} ppn={ppn:#x} pbmt={pbmt}"
            )
            _, rec = await query(env, vaddr, refill_payload=payload)
            expected = hit_expectation(vaddr, ppn, pbmt=pbmt)
            expected["io_requestor_0_resp_bits_gpaddr_0"] = vaddr & MASK50
            check_cell(
                env, ut_check, "M-MAP-PBMT", expected, rec,
                label=f"hit-g-pbmt-{trial}",
            )
            check_cell(
                env, ut_check, "M-MAP-GPA", expected, rec,
                label=f"hit-g-gpa-{trial}",
            )
        else:
            vs_mode = rng.choice((8, 9))
            hg_mode = rng.choice((8, 9))
            asid = rng.randrange(0, 1 << 16)
            vmid = rng.randrange(0, 1 << 14)
            await env.reset(
                config=cfg_stage3(
                    vsatp_asid=asid,
                    hgatp_vmid=vmid,
                    vsatp_mode=vs_mode,
                    hgatp_mode=hg_mode,
                )
            )
            vpn_limit = (1 << 26) if vs_mode == 8 else (1 << 35)
            vpn = rng.randrange(0, vpn_limit)
            vaddr = (vpn << 12) | offset
            s1_ppn = rng.randrange(0, 1 << 30)
            s2_ppn = rng.randrange(0, 1 << 36)
            s1_pbmt = rng.choice((0, 1, 2, 3))
            s2_pbmt = rng.randrange(0, 4)
            payload = s3_payload(
                vpn,
                s1_ppn0=s1_ppn,
                s2_ppn0=s2_ppn,
                asid=asid,
                vmid=vmid,
                s1_pbmt=s1_pbmt,
                s2_pbmt=s2_pbmt,
            )
            print(
                f"seed={seed} trial={trial} stage=3 vs_mode={vs_mode} "
                f"hg_mode={hg_mode} vaddr={vaddr:#x} s1_ppn={s1_ppn:#x} "
                f"s2_ppn={s2_ppn:#x} pbmt1={s1_pbmt} pbmt2={s2_pbmt}"
            )
            _, rec = await query(env, vaddr, refill_payload=payload)
            effective_pbmt = s1_pbmt if s1_pbmt != 0 else s2_pbmt
            expected = hit_expectation(vaddr, s2_ppn, pbmt=effective_pbmt)
            expected["io_requestor_0_resp_bits_gpaddr_0"] = (s1_ppn << 12) | offset
            check_cell(
                env, ut_check, "M-MAP-PBMT", expected, rec,
                label=f"hit-two-stage-pbmt-{trial}",
            )
            check_cell(
                env, ut_check, "M-MAP-GPA", expected, rec,
                label=f"hit-two-stage-gpa-{trial}",
            )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.random
@pytest.mark.scenario("S-MAP-MATCH")
async def test_random_map_match_field_combinations(uca_tlb_env, ut_check, request):
    """Random ASID/VMID/global/sub-index combinations against OR-LOOKUP."""
    env = uca_tlb_env
    seed = _task_seed(request)
    rng = Random(seed)
    for trial in range(12):
        stage = rng.choice((0, 1, 2, 3))
        offset = rng.randrange(0, 1 << 12)
        ppn = rng.randrange(0, 1 << 36)
        if stage == 0:
            cfg_asid = rng.randrange(0, 1 << 16)
            entry_asid = rng.randrange(0, 1 << 16)
            entry_vmid = rng.randrange(0, 1 << 14)
            global_bit = rng.randrange(2)
            valididx = rng.randrange(0, 256)
            k = rng.randrange(0, 8)
            await env.reset(config=cfg_stage0(mode=9, asid=cfg_asid))
            refill_vpn = rng.randrange(0, 1 << 35) & ~7
            query_vpn = refill_vpn | k
            vaddr = (query_vpn << 12) | offset
            payload = s1_payload(
                refill_vpn,
                stage=0,
                ppn0=ppn,
                asid=entry_asid,
                vmid=entry_vmid,
                valididx=valididx,
                perms={"g": global_bit},
            )
            await refill(env, payload)
            _, rec = await query(env, vaddr)
            asid_ok = bool(global_bit) or entry_asid == cfg_asid
            sub_ok = bool((valididx >> k) & 1)
            print(
                f"seed={seed} trial={trial} stage=0 cfg_asid={cfg_asid:#x} "
                f"entry_asid={entry_asid:#x} global={global_bit} "
                f"entry_vmid={entry_vmid:#x} valididx={valididx:#x} k={k} "
                f"vaddr={vaddr:#x}"
            )
            expected = (
                hit_expectation(vaddr, ppn)
                if (asid_ok and sub_ok)
                else miss_expectation(vaddr, stage=0)
            )
            check_cell(
                env, ut_check, "M-MAP-ASID", expected, rec,
                label=f"match-s0-asid-{trial}",
            )
            if asid_ok:
                check_cell(
                    env, ut_check, "M-MAP-SUBIDX", expected, rec,
                    label=f"match-s0-subidx-{trial}",
                )
        elif stage == 1:
            cfg_asid = rng.randrange(0, 1 << 16)
            cfg_vmid = rng.randrange(0, 1 << 14)
            entry_asid = rng.randrange(0, 1 << 16)
            entry_vmid = rng.randrange(0, 1 << 14)
            global_bit = rng.randrange(2)
            await env.reset(
                config=cfg_stage1(
                    vsatp_asid=cfg_asid, hgatp_vmid=cfg_vmid, vsatp_mode=9
                )
            )
            vpn = rng.randrange(0, 1 << 35)
            vaddr = (vpn << 12) | offset
            payload = s1_payload(
                vpn,
                stage=1,
                ppn0=ppn,
                asid=entry_asid,
                vmid=entry_vmid,
                perms={"g": global_bit},
            )
            await refill(env, payload)
            _, rec = await query(env, vaddr)
            asid_ok = bool(global_bit) or entry_asid == cfg_asid
            vmid_ok = entry_vmid == cfg_vmid
            print(
                f"seed={seed} trial={trial} stage=1 cfg_asid={cfg_asid:#x} "
                f"cfg_vmid={cfg_vmid:#x} entry_asid={entry_asid:#x} "
                f"entry_vmid={entry_vmid:#x} global={global_bit} "
                f"vaddr={vaddr:#x}"
            )
            expected = (
                hit_expectation(vaddr, ppn)
                if (asid_ok and vmid_ok)
                else miss_expectation(vaddr, stage=1)
            )
            if vmid_ok:
                check_cell(
                    env, ut_check, "M-MAP-ASID", expected, rec,
                    label=f"match-s1-asid-{trial}",
                )
            if asid_ok:
                check_cell(
                    env, ut_check, "M-MAP-VMID", expected, rec,
                    label=f"match-s1-vmid-{trial}",
                )
            if not (vmid_ok or asid_ok):
                check_cell(
                    env, ut_check, "M-MAP-ASID", expected, rec,
                    label=f"match-s1-both-{trial}",
                )
        elif stage == 2:
            cfg_vmid = rng.randrange(0, 1 << 14)
            entry_vmid = rng.randrange(0, 1 << 14)
            ignored_asid = rng.randrange(0, 1 << 16)
            await env.reset(config=cfg_stage2(hgatp_vmid=cfg_vmid, hgatp_mode=9))
            vpn = rng.randrange(0, 1 << 38)
            vaddr = (vpn << 12) | offset
            payload = s2_payload(
                vpn, ppn0=ppn, vmid=entry_vmid, s1_asid=ignored_asid
            )
            await refill(env, payload)
            _, rec = await query(env, vaddr)
            print(
                f"seed={seed} trial={trial} stage=2 cfg_vmid={cfg_vmid:#x} "
                f"entry_vmid={entry_vmid:#x} ignored_asid={ignored_asid:#x} "
                f"vaddr={vaddr:#x}"
            )
            expected = (
                hit_expectation(vaddr, ppn)
                if entry_vmid == cfg_vmid
                else miss_expectation(vaddr, stage=2)
            )
            check_cell(
                env, ut_check, "M-MAP-VMID", expected, rec,
                label=f"match-s2-vmid-{trial}",
            )
            if entry_vmid == cfg_vmid:
                check_cell(
                    env, ut_check, "M-MAP-ASID", expected, rec,
                    label=f"match-s2-asid-{trial}",
                )
        else:
            cfg_asid = rng.randrange(0, 1 << 16)
            cfg_vmid = rng.randrange(0, 1 << 14)
            entry_asid = rng.randrange(0, 1 << 16)
            entry_vmid = rng.randrange(0, 1 << 14)
            global_bit = rng.randrange(2)
            pteidx = rng.randrange(0, 256)
            k = rng.randrange(0, 8)
            await env.reset(
                config=cfg_stage3(
                    vsatp_asid=cfg_asid,
                    hgatp_vmid=cfg_vmid,
                    vsatp_mode=9,
                    hgatp_mode=9,
                )
            )
            base_vpn = rng.randrange(0, 1 << 35) & ~7
            query_vpn = base_vpn | k
            vaddr = (query_vpn << 12) | offset
            payload = s3_payload(
                base_vpn,
                s1_ppn0=0x100,
                s2_ppn0=ppn,
                asid=entry_asid,
                vmid=entry_vmid,
                s1_valididx=0xFF,
                s1_pteidx=pteidx,
            )
            payload["io_ptw_resp_bits_s1_entry_perm_g"] = global_bit
            await refill(env, payload)
            _, rec = await query(env, vaddr)
            asid_ok = bool(global_bit) or entry_asid == cfg_asid
            vmid_ok = entry_vmid == cfg_vmid
            pte_ok = bool((pteidx >> k) & 1)
            print(
                f"seed={seed} trial={trial} stage=3 cfg_asid={cfg_asid:#x} "
                f"cfg_vmid={cfg_vmid:#x} entry_asid={entry_asid:#x} "
                f"entry_vmid={entry_vmid:#x} global={global_bit} "
                f"pteidx={pteidx:#x} k={k} vaddr={vaddr:#x}"
            )
            expected = (
                hit_expectation(vaddr, ppn)
                if (asid_ok and vmid_ok and pte_ok)
                else miss_expectation(vaddr, stage=3)
            )
            if vmid_ok and pte_ok:
                check_cell(
                    env, ut_check, "M-MAP-SUBIDX", expected, rec,
                    label=f"match-s3-subidx-{trial}",
                )
            if vmid_ok:
                check_cell(
                    env, ut_check, "M-MAP-ASID", expected, rec,
                    label=f"match-s3-asid-{trial}",
                )
            if asid_ok:
                check_cell(
                    env, ut_check, "M-MAP-VMID", expected, rec,
                    label=f"match-s3-vmid-{trial}",
                )
            if not (vmid_ok or asid_ok):
                check_cell(
                    env, ut_check, "M-MAP-ASID", expected, rec,
                    label=f"match-s3-both-{trial}",
                )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.random
@pytest.mark.scenario("S-MAP-PERM")
async def test_random_map_permission_and_af_combinations(uca_tlb_env, ut_check, request):
    """Random fetch X/A, U/imode/SUM and AF combinations against OR-LOOKUP."""
    env = uca_tlb_env
    seed = _task_seed(request)
    rng = Random(seed)
    asid = rng.randrange(0, 1 << 16)
    for trial in range(10):
        imode = rng.choice((0, 1))
        sum_bit = rng.randrange(2)
        await env.reset(
            config=cfg_stage0(
                mode=9, asid=asid, imode=imode, io_csr_priv_sum=sum_bit
            )
        )
        x = rng.randrange(2)
        a = rng.randrange(2)
        u = rng.randrange(2)
        af = rng.randrange(2)
        ppn = rng.randrange(0, 1 << 36)
        offset = rng.randrange(0, 1 << 12)
        vpn = rng.randrange(0, 1 << 35)
        vaddr = (vpn << 12) | offset
        payload = s1_payload(
            vpn,
            stage=0,
            ppn0=ppn,
            asid=asid,
            perms={"x": x, "a": a, "u": u},
            s1_af=af,
        )
        await refill(env, payload)
        _, rec = await query(env, vaddr)
        print(
            f"seed={seed} trial={trial} imode={imode} sum={sum_bit} "
            f"x={x} a={a} u={u} af={af} vaddr={vaddr:#x} ppn={ppn:#x}"
        )
        if af:
            expected = {
                "io_requestor_0_resp_bits_excp_0_af_instr": 1,
                "io_requestor_0_resp_bits_excp_0_pf_instr": 0,
                "io_requestor_0_resp_bits_excp_0_gpf_instr": 0,
                "io_requestor_0_resp_bits_miss": 0,
                "io_ptw_req_0_valid": 0,
            }
            check_cell(
                env, ut_check, "M-PERM-AF-PRIO", expected, rec,
                label=f"perm-af-{trial}",
            )
        elif x == 0 or a == 0:
            expected = {
                "io_requestor_0_resp_bits_excp_0_pf_instr": 1,
                "io_requestor_0_resp_bits_miss": 0,
                "io_ptw_req_0_valid": 0,
            }
            check_cell(
                env, ut_check, "M-PERM-XA", expected, rec,
                label=f"perm-xa-{trial}",
            )
        elif (imode == 0 and u == 0) or (imode == 1 and u == 1):
            expected = {
                "io_requestor_0_resp_bits_excp_0_pf_instr": 1,
                "io_requestor_0_resp_bits_miss": 0,
                "io_ptw_req_0_valid": 0,
            }
            check_cell(
                env, ut_check, "M-PERM-U", expected, rec,
                label=f"perm-u-{trial}",
            )
        else:
            check_cell(
                env, ut_check, "M-PERM-XA", hit_expectation(vaddr, ppn), rec,
                label=f"perm-hit-{trial}",
            )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.random
@pytest.mark.scenario("S-MISS-COLD")
async def test_random_miss_cold_stage_addresses(uca_tlb_env, ut_check, request):
    """Random stage/mode/address cold walks against OR-WALK."""
    env = uca_tlb_env
    seed = _task_seed(request)
    rng = Random(seed)
    for trial in range(9):
        stage = rng.choice((0, 1, 2, 3))
        mode = rng.choice((8, 9))
        asid = rng.randrange(0, 1 << 16)
        vmid = rng.randrange(0, 1 << 14)
        if stage == 0:
            cfg = cfg_stage0(mode=mode, asid=asid)
        elif stage == 1:
            cfg = cfg_stage1(vsatp_asid=asid, hgatp_vmid=vmid, vsatp_mode=mode)
        elif stage == 2:
            cfg = cfg_stage2(hgatp_vmid=vmid, hgatp_mode=mode)
        else:
            cfg = cfg_stage3(
                vsatp_asid=asid, hgatp_vmid=vmid,
                vsatp_mode=mode, hgatp_mode=mode,
            )
        await env.reset(config=cfg)
        vaddr = rng.randrange(0, 1 << 38)
        print(
            f"seed={seed} trial={trial} stage={stage} mode={mode} "
            f"vaddr={vaddr:#x}"
        )
        _, rec = await query(env, vaddr)
        expected = miss_expectation(vaddr, stage=stage)
        check_cell(
            env, ut_check, "M-MISS-COLD", expected, rec,
            label=f"cold-{trial}",
        )
        if stage == 2:
            check_cell(
                env, ut_check, "M-MISS-GONLY", expected, rec,
                label=f"cold-gonly-{trial}",
            )
        else:
            check_cell(
                env, ut_check, "M-MISS-WALKFFLD", expected, rec,
                label=f"cold-walkfld-{trial}",
            )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True


@pytest.mark.random
@pytest.mark.scenario("S-PERF-EVENT")
async def test_random_perf_history_sequences(uca_tlb_env, ut_check, request):
    """Random query/idle/flush histories against the two-cycle event delay."""
    env = uca_tlb_env
    seed = _task_seed(request)
    rng = Random(seed)
    asid = rng.randrange(0, 1 << 16)
    await env.reset(config=cfg_stage0(mode=9, asid=asid))
    raw_req = []
    walk_exp = []
    records = []
    for index in range(18):
        action = rng.random()
        is_query = action >= 0.4
        flush = int(is_query and action < 0.6)
        updates = {
            "io_requestor_0_req_valid": int(is_query),
            "io_flushPipe_0": flush,
            "io_ptw_resp_valid": 0,
        }
        vaddr = rng.randrange(0, 1 << 38)
        if is_query:
            updates["io_requestor_0_req_bits_vaddr"] = vaddr
            updates["io_requestor_0_req_bits_fullva"] = vaddr
        rec = await env.cycle(updates=updates)
        raw_req.append(int(is_query))
        walk_exp.append(int(is_query and not flush))
        records.append(rec)
        print(
            f"seed={seed} step={index} query={int(is_query)} flush={flush} "
            f"vaddr={vaddr if is_query else 0:#x}"
        )
        if is_query:
            if flush:
                env.compare(
                    {
                        "io_requestor_0_resp_bits_miss": 1,
                        "io_ptw_req_0_valid": 0,
                    },
                    rec,
                    label=f"perf-flush-{index}",
                )
            else:
                env.compare(
                    miss_expectation(vaddr, stage=0), rec,
                    label=f"perf-cold-{index}",
                )
    for cycle in range(2, len(records)):
        exp0 = raw_req[cycle - 2]
        exp1 = walk_exp[cycle - 2]
        act0 = records[cycle].values["io_perf_0_value"]
        act1 = records[cycle].values["io_perf_1_value"]
        ut_check(
            "M-PERF-EV0",
            expected={"io_perf_0_value": exp0},
            actual={"io_perf_0_value": act0},
        )
        ut_check(
            "M-PERF-EV1",
            expected={"io_perf_1_value": exp1},
            actual={"io_perf_1_value": act1},
        )
        ut_check(
            "M-PERF-PULSE",
            expected={"io_perf_0_value": exp0, "io_perf_1_value": exp1},
            actual={"io_perf_0_value": act0, "io_perf_1_value": act1},
        )
    assert await env.finish(timeout_cycles=0, observe_cycles=0) is True
