"""Active TLB_2 verification scenarios implemented on the real native DUT.

Every node is tagged with its active scenario ID from
``docs/spec/verification/TLB_2.md`` and compares DUT snapshots with
independent P-PIPE / P-LOOKUP / P-WALK expectations from the confirmed
component specification.  Real FAIL is preserved; no placeholder assertions
remain.
"""

import pytest

from suites.memblock.mmu.testbenches.dtlb_store.tests.tlb2_helpers import (
    EMPTY_EXPECTED,
    MASK36,
    MASK44,
    MASK48,
    MASK50,
    MASK64,
    empty_actual,
    effective_va,
    exc_sel,
    make_return,
    per_config,
    protect_sel,
    query,
    reply_sel,
    s1_gpa,
    s1_leaf_paddr,
    s2_leaf_paddr,
    walk_sel,
)


def sv39(**kw):
    return per_config(satp_mode=8, **kw)


def sv48(**kw):
    return per_config(satp_mode=9, **kw)


def vs_only(asid=0, vmid=0, **kw):
    return per_config(priv_virt=1, vsatp_mode=8, vsatp_asid=asid,
                      hgatp_mode=0, hgatp_vmid=vmid, **kw)


def s2_only(vmid=0, **kw):
    return per_config(priv_virt=1, vsatp_mode=0, hgatp_mode=8,
                      hgatp_vmid=vmid, **kw)


def two_stage(asid=0, vmid=0, **kw):
    return per_config(priv_virt=1, vsatp_mode=8, vsatp_asid=asid,
                      hgatp_mode=8, hgatp_vmid=vmid, **kw)


def _pmp_expected(for_hw_prefetch, hyperinst, dmode, spvp):
    return dmode if (for_hw_prefetch or not hyperinst) else spvp


@pytest.mark.scenario("SC-PIPE-INPUT")
@pytest.mark.asyncio
async def test_sc_pipe_input_legal_entry(uca_dtlb_store_env, ut_check):
    """SC-PIPE-INPUT / CK-INPUT (M-INPUT-LEGAL).

    Legal stimulus: after reset and two warmup cycles drive legal single-lane,
    dual-lane and empty Query cycles covering load/store/inst/other commands
    and normal/hw-prefetch/special-nonprefetch access classes, while the CSR
    controller, Fence, Order and walker Return producers supply valid frames.

    Expected: every planned entry is classified with its reply/protect lane,
    command, address and protection mode; empty cycles produce no valid lane
    and all input frames stay inside the legal domain (no validation error).
    """
    env = uca_dtlb_store_env
    dmode, spvp = 2, 1
    cfg = per_config(priv_dmode=dmode, priv_spvp=spvp)
    await env.reset(config=cfg)

    # (query0, query1, extra inputs)
    plan = [
        (None, None, {
            "fence": {"valid": 1, "rs1": 0, "rs2": 0, "addr": 0,
                      "id": 0, "hv": 0, "hg": 0},
            "rob_pending": {"flag": 0, "value": 1, "is_former": 0},
            "redirect": {"valid": 1, "level": 0, "rob_idx_flag": 0,
                         "rob_idx_value": 1, "rob_idx_is_former": 0},
            "ptw_resp": make_return(0, 0, s2xlate=0, get_gpa=1),
        }),
        (query(0x1000, cmd=0), None, {}),
        (None, query(0x2000, cmd=1), {}),
        (query(0x3000, cmd=2), query(0x4000, cmd=3), {}),
        (query(0x5000, cmd=1, from_hw_prefetch=1), None, {}),
        (None, query(0x6000, cmd=2, from_hw_prefetch=1), {}),
        (query(0x7000, cmd=0, from_hw_prefetch=1),
         query(0x8000, cmd=3, from_hw_prefetch=1), {}),
        (query(0x9000, cmd=3, hyperinst=1), None, {}),
        (None, query(0xA000, cmd=0, hyperinst=1), {}),
        (query(0xB000, cmd=1, hyperinst=1),
         query(0xC000, cmd=2, hyperinst=1), {}),
    ]

    expected_cycles = []
    actual_cycles = []
    seen_masks = set()
    seen_cmds = {0: set(), 1: set()}
    seen_classes = set()
    for q0, q1, extra in plan:
        cfg_cycle = dict(cfg)
        resp = await env.cycle(config=cfg_cycle, query0=q0, query1=q1, **extra)
        qplans = [q0, q1]
        mask = 0
        exp_rec = {}
        act_rec = {}
        for lane, qp in enumerate(qplans):
            if qp:
                mask |= (1 << lane)
                cmd = qp["cmd"]
                prefetch = qp.get("from_hw_prefetch", 0)
                hyper = qp.get("hyperinst", 0)
                cls = ("hw_prefetch" if prefetch else
                       "special_nonprefetch" if hyper else "normal")
                seen_cmds[lane].add(cmd)
                seen_classes.add(cls)
                vaddr = qp["vaddr"]
                exp_paddr = vaddr & MASK48
                exp_rec[f"lane{lane}_valid"] = 1
                exp_rec[f"lane{lane}_cmd"] = cmd
                exp_rec[f"lane{lane}_pmp"] = _pmp_expected(
                    prefetch, hyper, dmode, spvp)
                exp_rec[f"lane{lane}_paddr"] = exp_paddr
                act_rec[f"lane{lane}_valid"] = int(resp[f"reply{lane}"]["valid"])
                act_rec[f"lane{lane}_cmd"] = (
                    resp[f"protect{lane}"]["cmd"]
                    if resp[f"reply{lane}"]["valid"] else None)
                act_rec[f"lane{lane}_pmp"] = (
                    resp[f"protect{lane}"]["pmp_mode"]
                    if resp[f"reply{lane}"]["valid"] else None)
                act_rec[f"lane{lane}_paddr"] = (
                    resp[f"reply{lane}"]["paddr_0"]
                    if resp[f"reply{lane}"]["valid"] else None)
            else:
                exp_rec[f"lane{lane}_valid"] = 0
                act_rec[f"lane{lane}_valid"] = int(resp[f"reply{lane}"]["valid"])
        seen_masks.add(mask)
        exp_rec["protect_empty_ok"] = True
        act_rec["protect_empty_ok"] = all(
            resp[f"protect{lane}"]["valid"] == resp[f"reply{lane}"]["valid"]
            for lane in (0, 1))
        expected_cycles.append(exp_rec)
        actual_cycles.append(act_rec)

    assert seen_masks == {0, 1, 2, 3}
    assert seen_cmds[0] == {0, 1, 2, 3}
    assert seen_cmds[1] == {0, 1, 2, 3}
    assert seen_classes == {"normal", "hw_prefetch", "special_nonprefetch"}

    env.check("M-INPUT-LEGAL", expected={"cycles": expected_cycles},
              actual={"cycles": actual_cycles})
    accounting = env.finish(ut_check=ut_check, matrix_id="M-INPUT-LEGAL")
    assert accounting == {"offered": [6, 6], "responded": [6, 6]}


@pytest.mark.scenario("SC-PIPE-ALIGN")
@pytest.mark.asyncio
async def test_sc_pipe_align_access_classes(uca_dtlb_store_env, ut_check):
    """SC-PIPE-ALIGN / CK-ALIGN extra access-class and pmpMode coverage."""
    env = uca_dtlb_store_env
    dmode, spvp = 2, 1
    cfg = per_config(priv_dmode=dmode, priv_spvp=spvp)
    await env.reset(config=cfg)

    q0 = query(0x1100, cmd=0)
    q1 = query(0x2200, cmd=1, hyperinst=1)
    resp = await env.cycle(config=cfg, query0=q0, query1=q1)
    env.check(
        "M-PIPE-ALIGN-VALID",
        expected={
            "reply0_valid": 1, "reply0_paddr": 0x1100,
            "reply1_valid": 1, "reply1_paddr": 0x2200,
            "protect0_valid": 1, "protect0_addr": 0x1100,
            "protect0_cmd": 0,
            "protect1_valid": 1, "protect1_addr": 0x2200,
            "protect1_cmd": 1,
        },
        actual={
            "reply0_valid": resp["reply0"]["valid"],
            "reply0_paddr": resp["reply0"]["paddr_0"],
            "reply1_valid": resp["reply1"]["valid"],
            "reply1_paddr": resp["reply1"]["paddr_0"],
            "protect0_valid": resp["protect0"]["valid"],
            "protect0_addr": resp["protect0"]["addr"],
            "protect0_cmd": resp["protect0"]["cmd"],
            "protect1_valid": resp["protect1"]["valid"],
            "protect1_addr": resp["protect1"]["addr"],
            "protect1_cmd": resp["protect1"]["cmd"],
        },
    )
    env.check(
        "M-PIPE-ALIGN-PMPMODE",
        expected={"pmp0": dmode, "pmp1": spvp},
        actual={"pmp0": resp["protect0"]["pmp_mode"],
                "pmp1": resp["protect1"]["pmp_mode"]},
    )
    env.check(
        "M-PIPE-ALIGN-EMPTY",
        expected={"walk0_valid": 0, "walk1_valid": 0},
        actual={"walk0_valid": resp["walk0"]["valid"],
                "walk1_valid": resp["walk1"]["valid"]},
    )

    q0b = query(0x3300, cmd=2, from_hw_prefetch=1)
    resp2 = await env.cycle(config=cfg, query0=q0b)
    env.check(
        "M-PIPE-ALIGN-VALID",
        expected={"reply0_valid": 1, "reply0_paddr": 0x3300,
                  "reply1_valid": 0,
                  "protect0_cmd": 2, "protect1_valid": 0},
        actual={
            "reply0_valid": resp2["reply0"]["valid"],
            "reply0_paddr": resp2["reply0"]["paddr_0"],
            "reply1_valid": resp2["reply1"]["valid"],
            "protect0_cmd": resp2["protect0"]["cmd"],
            "protect1_valid": resp2["protect1"]["valid"],
        },
    )
    env.check(
        "M-PIPE-ALIGN-PMPMODE",
        expected={"pmp0": dmode},
        actual={"pmp0": resp2["protect0"]["pmp_mode"]},
    )

    idle = await env.cycle(config=cfg)
    env.check("M-PIPE-ALIGN-EMPTY", expected=EMPTY_EXPECTED,
              actual=empty_actual(idle))
    env.finish(ut_check=ut_check, matrix_id="M-PIPE-ALIGN-VALID")


@pytest.mark.scenario("SC-RESET")
@pytest.mark.asyncio
async def test_sc_reset_inflight_entry(uca_dtlb_store_env, ut_check):
    """SC-RESET / CK-RESET (M-RESET-INFLIGHT, M-RESET-WARMUP)."""
    env = uca_dtlb_store_env
    cfg = per_config(priv_dmode=0)
    await env.reset(config=cfg)

    # Establish an in-flight valid response.
    first = await env.cycle(config=cfg, query0=query(0x4000, cmd=0))
    env.check(
        "M-RESET-WARMUP",
        expected={"valid": 1, "paddr_0": 0x4000},
        actual=reply_sel(first, "valid", "paddr_0"),
    )
    env.check(
        "M-RESET-WARMUP",
        expected={"reply_valid": 1, "protect_valid": 1},
        actual={"reply_valid": first["reply0"]["valid"],
                "protect_valid": first["protect0"]["valid"]},
    )

    # Assert asynchronous reset between edges: valid outputs clear at once.
    probe = await env.probe_async_reset(config=cfg)
    env.check("M-RESET-INFLIGHT", expected=EMPTY_EXPECTED,
              actual=empty_actual(probe))

    # Complete reset hold and two warmup idle cycles.
    warm = await env.reset(config=cfg, hold_cycles=2, warmup_cycles=2)
    env.check("M-RESET-WARMUP", expected=EMPTY_EXPECTED,
              actual=empty_actual(warm))

    # First legal transaction after release and warmup.
    again = await env.cycle(config=cfg, query0=query(0x4000, cmd=0))
    env.check(
        "M-RESET-WARMUP",
        expected={"reply0_valid": 1, "reply0_paddr": 0x4000,
                  "protect0_valid": 1, "walk0_valid": 0},
        actual={
            "reply0_valid": again["reply0"]["valid"],
            "reply0_paddr": again["reply0"]["paddr_0"],
            "protect0_valid": again["protect0"]["valid"],
            "walk0_valid": again["walk0"]["valid"],
        },
    )
    env.finish(ut_check=ut_check, matrix_id="M-RESET-WARMUP")


@pytest.mark.scenario("SC-PERF")
@pytest.mark.asyncio
async def test_sc_perf_events_entry(uca_dtlb_store_env, ut_check):
    """SC-PERF / CK-PERF (M-PERF-TRANS, M-PERF-WALK)."""
    env = uca_dtlb_store_env
    enabled_cfg = sv39(satp_asid=0x11)
    disabled_cfg = per_config(priv_dmode=0)

    async def run_window(cfg, translation_enabled):
        await env.reset(config=cfg)
        plan = [
            {},
            {"query0": query(0x11000, cmd=0)},
            {"query0": query(0x12000, cmd=0),
             "query1": query(0x13000, cmd=1)},
            {},
            {"query1": query(0x14000, cmd=1)},
            {"query0": query(0x15000, cmd=2),
             "query1": query(0x16000, cmd=2)},
            {},
            {},
        ]
        history = {}
        start = env.cycle_index + 1
        responses = []
        for step, payload in enumerate(plan):
            resp = await env.cycle(config=cfg, **payload)
            count = int("query0" in payload) + int("query1" in payload)
            history[resp.cycle_index] = (
                count if translation_enabled else 0,
                count if translation_enabled else 0,
            )
            responses.append((resp, payload))
        for resp, payload in responses:
            source_cycle = resp.cycle_index - 2
            if source_cycle < start:
                continue
            exp0, exp1 = history[source_cycle]
            env.check(
                "M-PERF-TRANS",
                expected={"perf_0": exp0},
                actual={"perf_0": resp["perf"]["perf_0"]},
            )
            env.check(
                "M-PERF-WALK",
                expected={"perf_1": exp1},
                actual={"perf_1": resp["perf"]["perf_1"]},
            )

    await run_window(enabled_cfg, True)
    await run_window(disabled_cfg, False)
    env.finish(ut_check=ut_check, matrix_id="M-PERF-TRANS")


@pytest.mark.scenario("SC-ADDR-SELECT")
@pytest.mark.asyncio
async def test_sc_addr_select_entry(uca_dtlb_store_env, ut_check):
    """SC-ADDR-SELECT / CK-SELECT (M-ADDR-PADDR/FULLVA/MODE/MISS)."""
    # 1) Translation off passthrough: paddr == vaddr[47:0], pbmt zero, no miss.
    env = uca_dtlb_store_env
    cfg = per_config(priv_dmode=0)
    await env.reset(config=cfg)
    v = 0x12345678
    resp = await env.cycle(config=cfg, query0=query(v, cmd=0, fullva=v))
    env.check(
        "M-ADDR-PADDR",
        expected={"paddr_0": v & MASK48, "miss": 0, "pbmt_0": 0},
        actual=reply_sel(resp, "paddr_0", "miss", "pbmt_0"),
    )
    env.check(
        "M-ADDR-FULLVA",
        expected={"fullva": v},
        actual=reply_sel(resp, "fullva"),
    )
    env.check(
        "M-ADDR-MISS",
        expected={"miss": 0, "walk_valid": 0},
        actual={"miss": resp["reply0"]["miss"],
                "walk_valid": resp["walk0"]["valid"]},
    )

    # 2) Sv39 table hit, then same-page bypass with a different returned PPN.
    cfg = sv39(satp_asid=0x11)
    await env.reset(config=cfg)
    v = 0x120345
    g_table = 0x0000000ABCDE
    g_bypass = 0x00000054321
    await env.cycle(
        config=cfg,
        ptw_resp=make_return(
            v, g_table, s2xlate=0, s1_asid=0x11, s1_level=0, pbmt=1,
        ),
    )
    hit = await env.cycle(config=cfg, query0=query(v, cmd=0, fullva=v))
    exp_table = s1_leaf_paddr(g_table, v)
    env.check(
        "M-ADDR-PADDR",
        expected={"paddr_0": exp_table, "miss": 0},
        actual=reply_sel(hit, "paddr_0", "miss"),
    )
    env.check(
        "M-ADDR-FULLVA",
        expected={"fullva": v},
        actual=reply_sel(hit, "fullva"),
    )

    bypass = await env.cycle(
        config=cfg,
        query0=query(v, cmd=0, fullva=v),
        ptw_resp=make_return(
            v, g_bypass, s2xlate=0, s1_asid=0x11, s1_level=0, pbmt=2,
            get_gpa=1,
        ),
    )
    exp_bypass = s1_leaf_paddr(g_bypass, v)
    env.check(
        "M-ADDR-PADDR",
        expected={"paddr_0": exp_bypass, "miss": 0},
        actual=reply_sel(bypass, "paddr_0", "miss"),
    )

    # 3) Double source miss -> internal miss + Walk request.
    v_cold = 0x900000
    miss = await env.cycle(config=cfg, query0=query(v_cold, cmd=0,
                                                   fullva=v_cold))
    env.check(
        "M-ADDR-MISS",
        expected={"miss": 1, "walk_valid": 1,
                  "walk_vpn": (v_cold >> 12) & ((1 << 38) - 1)},
        actual={
            "miss": miss["reply0"]["miss"],
            "walk_valid": miss["walk0"]["valid"],
            "walk_vpn": miss["walk0"]["vpn"],
        },
    )

    # 4) Mode switches, privilege 3 and SATP/VSATP/HGATP modes 8/9.
    for mode_name, mode_cfg, gvpn in (
        ("sv39", sv39(satp_asid=0x11), 0x11111),
        ("sv48", sv48(satp_asid=0x11), 0x22222),
    ):
        await env.reset(config=mode_cfg)
        v2 = 0x220345
        r = await env.cycle(
            config=mode_cfg,
            query0=query(v2, cmd=0, fullva=v2),
            ptw_resp=make_return(v2, gvpn, s2xlate=0, s1_asid=0x11,
                                 s1_level=0, pbmt=1, get_gpa=1),
        )
        env.check(
            "M-ADDR-MODE",
            expected={"paddr_0": s1_leaf_paddr(gvpn, v2), "miss": 0,
                      "pbmt_0": 1},
            actual=reply_sel(r, "paddr_0", "miss", "pbmt_0"),
        )

    # Privilege 3 disables translation even with satp mode 8.
    cfg_p3 = sv39(satp_asid=0x11, priv_dmode=3)
    await env.reset(config=cfg_p3)
    v_p3 = 0x330456
    r_p3 = await env.cycle(
        config=cfg_p3,
        query0=query(v_p3, cmd=0, fullva=v_p3),
        ptw_resp=make_return(v_p3, 0x33333, s2xlate=0, s1_asid=0x11,
                             s1_level=0, pbmt=2, get_gpa=1),
    )
    env.check(
        "M-ADDR-MODE",
        expected={"paddr_0": v_p3 & MASK48, "miss": 0, "pbmt_0": 0},
        actual=reply_sel(r_p3, "paddr_0", "miss", "pbmt_0"),
    )

    # VS-only mode 8 and mode 9 (VSATP enabled, HGATP disabled).
    for vs_mode in (8, 9):
        cfg_vs = per_config(priv_virt=1, vsatp_mode=vs_mode,
                            vsatp_asid=0x22, hgatp_mode=0, hgatp_vmid=0x5)
        await env.reset(config=cfg_vs)
        v_vs = 0x440345
        g_vs = 0x44444
        r_vs = await env.cycle(
            config=cfg_vs,
            query0=query(v_vs, cmd=0, fullva=v_vs),
            ptw_resp=make_return(v_vs, g_vs, s2xlate=1, s1_asid=0x22,
                                 s1_vmid=0x5, s1_level=0, get_gpa=1),
        )
        env.check(
            "M-ADDR-MODE",
            expected={"paddr_0": s1_leaf_paddr(g_vs, v_vs), "miss": 0},
            actual=reply_sel(r_vs, "paddr_0", "miss"),
        )

    # S2-only mode 8 and mode 9 (HGATP enabled, VSATP zero).
    for hg_mode in (8, 9):
        cfg_s2 = per_config(priv_virt=1, vsatp_mode=0, hgatp_mode=hg_mode,
                            hgatp_vmid=0x7)
        await env.reset(config=cfg_s2)
        v_s2 = 0x550345
        g_s2 = 0x55555
        r_s2 = await env.cycle(
            config=cfg_s2,
            query0=query(v_s2, cmd=0, fullva=v_s2),
            ptw_resp=make_return(v_s2, g_s2, s2xlate=2, s2_level=0,
                                 s2_vmid=0x7, s2_pbmt=3,
                                 s2_ppn=g_s2 & ((1 << 38) - 1),
                                 get_gpa=1),
        )
        env.check(
            "M-ADDR-MODE",
            expected={"paddr_0": s2_leaf_paddr(g_s2, v_s2), "miss": 0,
                      "pbmt_0": 3},
            actual=reply_sel(r_s2, "paddr_0", "miss", "pbmt_0"),
        )

    # 5) PMM pointer mask selections 2 and 3: sign vs zero extension.
    fullva_57 = (1 << 56) | 0x12345
    fullva_48 = (1 << 47) | 0x23456
    cases = [
        (sv39(satp_asid=0x11, pmm_senvcfg=2), fullva_57, 2, True),
        (sv39(satp_asid=0x11, pmm_senvcfg=3), fullva_48, 3, True),
        (per_config(priv_dmode=0, pmm_senvcfg=2), fullva_57, 2, False),
        (per_config(priv_dmode=0, pmm_senvcfg=3), fullva_48, 3, False),
        (per_config(priv_virt=1, vsatp_mode=0, hgatp_mode=8,
                    hgatp_vmid=0x7, pmm_senvcfg=2), fullva_57, 2, False),
        (per_config(priv_virt=1, vsatp_mode=8, hgatp_mode=0,
                    hgatp_vmid=0x0, pmm_senvcfg=2), fullva_57, 2, True),
    ]
    for idx, (pmm_cfg, fullva, pmm, sign_ext) in enumerate(cases):
        await env.reset(config=pmm_cfg)
        v_pmm = 0x660345 + (idx << 16)
        r_pmm = await env.cycle(
            config=pmm_cfg,
            query0=query(v_pmm, cmd=0, fullva=fullva),
        )
        expected_fullva = effective_va(fullva, pmm=pmm,
                                       sign_extend=sign_ext)
        env.check(
            "M-ADDR-FULLVA",
            expected={"fullva": expected_fullva},
            actual=reply_sel(r_pmm, "fullva"),
        )

    env.finish(ut_check=ut_check, matrix_id="M-ADDR-PADDR")

# ---------------------------------------------------------------------------
# Shared helpers for the remaining scenario cells
# ---------------------------------------------------------------------------

_HIT_FIELDS = ("paddr_0", "pbmt_0", "miss", "gpf_ld", "gpf_st",
               "pf_ld", "pf_st", "af_ld", "af_st")


def _exc(**overrides):
    out = {key: 0 for key in ("gpf_ld", "gpf_st", "pf_ld", "pf_st",
                              "af_ld", "af_st")}
    out.update(overrides)
    return out


def _hit_actual(resp, lane=0):
    return reply_sel(resp, *_HIT_FIELDS, lane=lane)


def _hit_expected(paddr, pbmt=0, miss=0, **exc_overrides):
    out = {"paddr_0": paddr, "pbmt_0": pbmt, "miss": miss}
    for key in ("gpf_ld", "gpf_st", "pf_ld", "pf_st", "af_ld", "af_st"):
        out[key] = exc_overrides.get(key, 0)
    return out


async def _bypass_cycle(env, cfg, vaddr, gvpn, *, cmd=0, lane=0, **ret_kw):
    ret_kw.setdefault("get_gpa", 1)
    kwargs = {"config": cfg,
              "ptw_resp": make_return(vaddr, gvpn, **ret_kw)}
    kwargs[f"query{lane}"] = query(vaddr, cmd=cmd, fullva=vaddr)
    return await env.cycle(**kwargs)


# ---------------------------------------------------------------------------
# SC-PRECHECK
# ---------------------------------------------------------------------------

@pytest.mark.scenario("SC-PRECHECK")
@pytest.mark.asyncio
async def test_sc_precheck_faults_and_disable(uca_dtlb_store_env, ut_check):
    """SC-PRECHECK / CK-PRECHECK (M-PRECHECK-FAULTS, DISABLE, SUPPRESS)."""
    # Level-1 PF in Sv39 for read and write commands.
    env = uca_dtlb_store_env
    cfg = sv39(satp_asid=0x11)
    await env.reset(config=cfg)
    v_pf = 0x12000
    fullva_pf = (1 << 50) | v_pf
    for cmd, bit in ((0, "pf_ld"), (1, "pf_st")):
        resp = await env.cycle(
            config=cfg,
            query0=query(v_pf, cmd=cmd, fullva=fullva_pf,
                         checkfullva=1),
        )
        env.check("M-PRECHECK-FAULTS", expected=_exc(**{bit: 1}),
                  actual=exc_sel(resp, 0))
        env.check(
            "M-PRECHECK-SUPPRESS",
            expected={"miss": 0, "va_need_ext": 0,
                      "is_for_vs_nonleaf_pte": 0},
            actual=reply_sel(resp, "miss", "va_need_ext",
                             "is_for_vs_nonleaf_pte"),
        )

    # Only-S2 GPF (Sv39x4) selected onto read/write exception bits.
    cfg_s2 = s2_only(vmid=0x7)
    await env.reset(config=cfg_s2)
    v_gpf = 0x13000
    fullva_gpf = (1 << 50) | v_gpf
    for cmd, bit in ((0, "gpf_ld"), (1, "gpf_st")):
        resp = await env.cycle(
            config=cfg_s2,
            query0=query(v_gpf, cmd=cmd, fullva=fullva_gpf,
                         checkfullva=1),
        )
        env.check("M-PRECHECK-FAULTS", expected=_exc(**{bit: 1}),
                  actual=exc_sel(resp, 0))
        env.check(
            "M-PRECHECK-SUPPRESS",
            expected={"miss": 0, "va_need_ext": 0,
                      "is_for_vs_nonleaf_pte": 0},
            actual=reply_sel(resp, "miss", "va_need_ext",
                             "is_for_vs_nonleaf_pte"),
        )

    # Untranslated AF for read and write commands.
    cfg_off = per_config(priv_dmode=0)
    await env.reset(config=cfg_off)
    v_af = 0x14000
    fullva_af = (1 << 60) | v_af
    for cmd, bit in ((0, "af_ld"), (1, "af_st")):
        resp = await env.cycle(
            config=cfg_off,
            query0=query(v_af, cmd=cmd, fullva=fullva_af,
                         checkfullva=1),
        )
        env.check("M-PRECHECK-FAULTS", expected=_exc(**{bit: 1}),
                  actual=exc_sel(resp, 0))
        env.check(
            "M-PRECHECK-SUPPRESS",
            expected={"miss": 0, "va_need_ext": 0,
                      "is_for_vs_nonleaf_pte": 0},
            actual=reply_sel(resp, "miss", "va_need_ext",
                             "is_for_vs_nonleaf_pte"),
        )

    # checkfullva disabled: no precheck fault, vaNeedExt remains 1.
    await env.reset(config=cfg)
    for cmd in (0, 1):
        resp = await env.cycle(
            config=cfg,
            query0=query(v_pf, cmd=cmd, fullva=fullva_pf,
                         checkfullva=0),
        )
        env.check(
            "M-PRECHECK-DISABLE",
            expected=_exc(va_need_ext=1),
            actual={**exc_sel(resp, 0),
                    "va_need_ext": resp["reply0"]["va_need_ext"]},
        )

    # Instruction command: exception bits are not exported; only public
    # suppression (vaNeedExt/miss/nonleaf) is observable (OB-INSTR-EXCP).
    resp_inst = await env.cycle(
        config=cfg,
        query0=query(v_pf, cmd=2, fullva=fullva_pf, checkfullva=1),
    )
    env.check(
        "M-PRECHECK-SUPPRESS",
        expected={"miss": 0, "va_need_ext": 0,
                  "is_for_vs_nonleaf_pte": 0},
        actual=reply_sel(resp_inst, "miss", "va_need_ext",
                         "is_for_vs_nonleaf_pte"),
    )
    env.finish(ut_check=ut_check, matrix_id="M-PRECHECK-FAULTS")


# ---------------------------------------------------------------------------
# SC-MATCH
# ---------------------------------------------------------------------------

@pytest.mark.scenario("SC-MATCH")
@pytest.mark.asyncio
async def test_sc_match_hit_and_priority(uca_dtlb_store_env, ut_check):
    """SC-MATCH / CK-MATCH (M-MATCH-HIT)."""
    env = uca_dtlb_store_env
    cfg = sv39(satp_asid=0x21)
    await env.reset(config=cfg)

    # Same-cycle leaf broadcast match.
    v1 = 0x111123
    g1 = 0x11111
    r1 = await _bypass_cycle(env, cfg, v1, g1, s2xlate=0,
                             s1_asid=0x21, s1_level=0, pbmt=1)
    env.check("M-MATCH-HIT",
              expected=_hit_expected(s1_leaf_paddr(g1, v1), pbmt=1),
              actual=_hit_actual(r1))

    # Global (ASID-exempt) broadcast match.
    v2 = 0x122123
    g2 = 0x22222
    r2 = await _bypass_cycle(env, cfg, v2, g2, s2xlate=0,
                             s1_asid=0x99, s1_level=0, pbmt=2, g=1)
    env.check("M-MATCH-HIT",
              expected=_hit_expected(s1_leaf_paddr(g2, v2), pbmt=2),
              actual=_hit_actual(r2))

    # Superpage (level 1) broadcast match.
    v3 = 0x133123
    g3 = 0x133000
    r3 = await _bypass_cycle(env, cfg, v3, g3, s2xlate=0,
                             s1_asid=0x21, s1_level=1, pbmt=0)
    vpn3 = (v3 >> 12) & ((1 << 38) - 1)
    ppn3 = ((g3 & MASK36) & ~0x1FF) | (vpn3 & 0x1FF)
    paddr3 = ((ppn3 << 12) | (v3 & 0xFFF)) & MASK48
    env.check("M-MATCH-HIT", expected=_hit_expected(paddr3, pbmt=0),
              actual=_hit_actual(r3))

    # S2-only tag/VMID match.
    cfg_s2 = s2_only(vmid=0x7)
    await env.reset(config=cfg_s2)
    v4 = 0x144123
    g4 = 0x44444
    r4 = await _bypass_cycle(env, cfg_s2, v4, g4, s2xlate=2,
                             s2_level=0, s2_vmid=0x7, s2_pbmt=3)
    env.check("M-MATCH-HIT",
              expected=_hit_expected(s2_leaf_paddr(g4, v4), pbmt=3),
              actual=_hit_actual(r4))

    # Bypass priority over a same-page table hit, with no residual bypass.
    await env.reset(config=cfg)
    v5 = 0x155123
    g_a = 0xAAAAA
    g_b = 0xBBBBB
    await env.cycle(config=cfg,
                    ptw_resp=make_return(v5, g_a, s2xlate=0,
                                         s1_asid=0x21, s1_level=0,
                                         pbmt=1))
    table_hit = await env.cycle(config=cfg,
                                query0=query(v5, cmd=0, fullva=v5))
    env.check("M-MATCH-HIT",
              expected=_hit_expected(s1_leaf_paddr(g_a, v5), pbmt=1),
              actual=_hit_actual(table_hit))
    prio = await env.cycle(
        config=cfg,
        query0=query(v5, cmd=0, fullva=v5),
        ptw_resp=make_return(v5, g_b, s2xlate=0, s1_asid=0x21,
                             s1_level=0, pbmt=2, get_gpa=1),
    )
    env.check("M-MATCH-HIT",
              expected=_hit_expected(s1_leaf_paddr(g_b, v5), pbmt=2),
              actual=_hit_actual(prio))
    replay = await env.cycle(config=cfg,
                             query0=query(v5, cmd=0, fullva=v5))
    env.check("M-MATCH-HIT",
              expected=_hit_expected(s1_leaf_paddr(g_a, v5), pbmt=1),
              actual=_hit_actual(replay))
    env.finish(ut_check=ut_check, matrix_id="M-MATCH-HIT")


@pytest.mark.scenario("SC-MATCH")
@pytest.mark.asyncio
async def test_sc_match_miss_and_nobypass(uca_dtlb_store_env, ut_check):
    """SC-MATCH / CK-MATCH (M-MATCH-MISS, M-MATCH-NOBYPASS)."""
    env = uca_dtlb_store_env
    cfg = sv39(satp_asid=0x21)
    await env.reset(config=cfg)

    # Stage mismatch: normal query with S2-stage broadcast.
    v6 = 0x166123
    r6 = await env.cycle(
        config=cfg,
        query0=query(v6, cmd=0, fullva=v6),
        ptw_resp=make_return(v6, 0x66666, s2xlate=1, s1_asid=0x21,
                             s1_level=0, get_gpa=1),
    )
    env.check("M-MATCH-MISS",
              expected={"miss": 1, "walk_valid": 1, "walk_get_gpa": 0},
              actual={"miss": r6["reply0"]["miss"],
                      "walk_valid": r6["walk0"]["valid"],
                      "walk_get_gpa": r6["walk0"]["get_gpa"]})

    # ASID mismatch (global bit clear).
    v7 = 0x177123
    r7 = await env.cycle(
        config=cfg,
        query0=query(v7, cmd=0, fullva=v7),
        ptw_resp=make_return(v7, 0x77777, s2xlate=0, s1_asid=0x99,
                             s1_level=0, get_gpa=1),
    )
    env.check("M-MATCH-MISS",
              expected={"miss": 1, "walk_valid": 1, "walk_get_gpa": 0},
              actual={"miss": r7["reply0"]["miss"],
                      "walk_valid": r7["walk0"]["valid"],
                      "walk_get_gpa": r7["walk0"]["get_gpa"]})

    # Tag/page mismatch.
    v9 = 0x199123
    r9 = await env.cycle(
        config=cfg,
        query0=query(v9, cmd=0, fullva=v9),
        ptw_resp=make_return(0x299123, 0x99999, s2xlate=0,
                             s1_asid=0x21, s1_level=0, get_gpa=1),
    )
    env.check("M-MATCH-MISS",
              expected={"miss": 1, "walk_valid": 1, "walk_get_gpa": 0},
              actual={"miss": r9["reply0"]["miss"],
                      "walk_valid": r9["walk0"]["valid"],
                      "walk_get_gpa": r9["walk0"]["get_gpa"]})

    # VMID mismatch in VS-only stage.
    cfg_vs = vs_only(asid=0x21, vmid=0x5)
    await env.reset(config=cfg_vs)
    v8 = 0x188123
    r8 = await env.cycle(
        config=cfg_vs,
        query0=query(v8, cmd=0, fullva=v8),
        ptw_resp=make_return(v8, 0x88888, s2xlate=1, s1_asid=0x21,
                             s1_vmid=0x6, s1_level=0, get_gpa=1),
    )
    env.check("M-MATCH-MISS",
              expected={"miss": 1, "walk_valid": 1, "walk_get_gpa": 0,
                        "walk_s2xlate": 1},
              actual={"miss": r8["reply0"]["miss"],
                      "walk_valid": r8["walk0"]["valid"],
                      "walk_get_gpa": r8["walk0"]["get_gpa"],
                      "walk_s2xlate": r8["walk0"]["s2xlate"]})

    # No valid broadcast: seek bypass must not occur, and a stored table
    # entry still serves a later query without a broadcast.
    await env.reset(config=cfg)
    v10 = 0x1AA123
    r10 = await env.cycle(
        config=cfg,
        query0=query(v10, cmd=0, fullva=v10),
        ptw_resp=make_return(v10, 0xAAAAA, s2xlate=0, s1_asid=0x21,
                             s1_level=0, valid=0, get_gpa=1),
    )
    env.check("M-MATCH-NOBYPASS",
              expected={"miss": 1, "walk_valid": 1},
              actual={"miss": r10["reply0"]["miss"],
                      "walk_valid": r10["walk0"]["valid"]})
    v11 = 0x1BB123
    g11 = 0xBBBBB
    await env.cycle(config=cfg,
                    ptw_resp=make_return(v11, g11, s2xlate=0,
                                         s1_asid=0x21, s1_level=0,
                                         pbmt=1))
    r11 = await env.cycle(config=cfg,
                          query0=query(v11, cmd=0, fullva=v11))
    env.check("M-MATCH-NOBYPASS",
              expected=_hit_expected(s1_leaf_paddr(g11, v11), pbmt=1),
              actual=_hit_actual(r11))
    env.finish(ut_check=ut_check, matrix_id="M-MATCH-MISS")


# ---------------------------------------------------------------------------
# SC-PERM
# ---------------------------------------------------------------------------

@pytest.mark.scenario("SC-PERM")
@pytest.mark.asyncio
async def test_sc_perm_exceptions(uca_dtlb_store_env, ut_check):
    """SC-PERM / CK-PERM (M-PERM-EXCP)."""
    env = uca_dtlb_store_env
    cfg = sv39(satp_asid=0x31)
    await env.reset(config=cfg)
    v = 0x200123
    g = 0x31000

    # Allowed load/store.
    r = await _bypass_cycle(env, cfg, v, g, cmd=0, s2xlate=0,
                            s1_asid=0x31, s1_level=0)
    env.check("M-PERM-EXCP", expected=_exc(), actual=exc_sel(r, 0))
    r = await _bypass_cycle(env, cfg, v, g, cmd=1, s2xlate=0,
                            s1_asid=0x31, s1_level=0)
    env.check("M-PERM-EXCP", expected=_exc(), actual=exc_sel(r, 0))

    # Load denied by R=0 without MXR.
    r = await _bypass_cycle(env, cfg, v, g, cmd=0, s2xlate=0,
                            s1_asid=0x31, s1_level=0, r=0, x=1,
                            w=1, a=1, d=1, u=1)
    env.check("M-PERM-EXCP", expected=_exc(pf_ld=1), actual=exc_sel(r, 0))

    # Store denied by W=0.
    r = await _bypass_cycle(env, cfg, v, g, cmd=1, s2xlate=0,
                            s1_asid=0x31, s1_level=0, r=1, x=1,
                            w=0, a=1, d=1, u=1)
    env.check("M-PERM-EXCP", expected=_exc(pf_st=1), actual=exc_sel(r, 0))

    # Load A=0 and store D=0.
    r = await _bypass_cycle(env, cfg, v, g, cmd=0, s2xlate=0,
                            s1_asid=0x31, s1_level=0, r=1, x=1,
                            w=1, a=0, d=1, u=1)
    env.check("M-PERM-EXCP", expected=_exc(pf_ld=1), actual=exc_sel(r, 0))
    r = await _bypass_cycle(env, cfg, v, g, cmd=1, s2xlate=0,
                            s1_asid=0x31, s1_level=0, r=1, x=1,
                            w=1, a=1, d=0, u=1)
    env.check("M-PERM-EXCP", expected=_exc(pf_st=1), actual=exc_sel(r, 0))

    # U/SUM privilege check: mode 0 with U=0 denied.
    r = await _bypass_cycle(env, cfg, v, g, cmd=0, s2xlate=0,
                            s1_asid=0x31, s1_level=0, r=1, x=1,
                            w=1, a=1, d=1, u=0)
    env.check("M-PERM-EXCP", expected=_exc(pf_ld=1), actual=exc_sel(r, 0))

    # AF suppresses PF for load and store.
    r = await _bypass_cycle(env, cfg, v, g, cmd=0, s2xlate=0,
                            s1_asid=0x31, s1_level=0, r=0, x=1,
                            w=1, a=1, d=1, u=1)
    r_af = await _bypass_cycle(env, cfg, v, g, cmd=0, s2xlate=0,
                               s1_asid=0x31, s1_level=0, r=0, x=1,
                               w=1, a=1, d=1, u=1, s1_af=1)
    env.check("M-PERM-EXCP", expected=_exc(af_ld=1), actual=exc_sel(r_af, 0))
    r_af_st = await _bypass_cycle(env, cfg, v, g, cmd=1, s2xlate=0,
                                  s1_asid=0x31, s1_level=0, r=1, x=1,
                                  w=1, a=1, d=0, u=1, s1_af=1)
    env.check("M-PERM-EXCP", expected=_exc(af_st=1),
              actual=exc_sel(r_af_st, 0))

    # MXR allows execute-only pages for loads.
    cfg_mxr = sv39(satp_asid=0x31, priv_mxr=1)
    await env.reset(config=cfg_mxr)
    r = await _bypass_cycle(env, cfg_mxr, v, g, cmd=0, s2xlate=0,
                            s1_asid=0x31, s1_level=0, r=0, x=1,
                            w=1, a=1, d=1, u=1)
    env.check("M-PERM-EXCP", expected=_exc(), actual=exc_sel(r, 0))

    # S-mode SUM=0 denies U=1 pages; SUM=1 permits.
    cfg_smode = sv39(satp_asid=0x31, priv_dmode=1)
    await env.reset(config=cfg_smode)
    r = await _bypass_cycle(env, cfg_smode, v, g, cmd=0, s2xlate=0,
                            s1_asid=0x31, s1_level=0, r=1, x=1,
                            w=1, a=1, d=1, u=1)
    env.check("M-PERM-EXCP", expected=_exc(pf_ld=1), actual=exc_sel(r, 0))
    cfg_sum = sv39(satp_asid=0x31, priv_dmode=1, priv_sum=1)
    await env.reset(config=cfg_sum)
    r = await _bypass_cycle(env, cfg_sum, v, g, cmd=0, s2xlate=0,
                            s1_asid=0x31, s1_level=0, r=1, x=1,
                            w=1, a=1, d=1, u=1)
    env.check("M-PERM-EXCP", expected=_exc(), actual=exc_sel(r, 0))

    # S2-only GPF and GAF suppression of GPF.
    cfg_s2 = s2_only(vmid=0x7)
    await env.reset(config=cfg_s2)
    r = await _bypass_cycle(env, cfg_s2, v, g, cmd=0, s2xlate=2,
                            s2_level=0, s2_vmid=0x7)
    env.check("M-PERM-EXCP", expected=_exc(), actual=exc_sel(r, 0))
    r = await _bypass_cycle(env, cfg_s2, v, g, cmd=0, s2xlate=2,
                            s2_level=0, s2_vmid=0x7, s2_r=0, s2_x=1,
                            s2_a=1, s2_d=1)
    env.check("M-PERM-EXCP", expected=_exc(gpf_ld=1), actual=exc_sel(r, 0))
    r = await _bypass_cycle(env, cfg_s2, v, g, cmd=1, s2xlate=2,
                            s2_level=0, s2_vmid=0x7, s2_w=0)
    env.check("M-PERM-EXCP", expected=_exc(gpf_st=1), actual=exc_sel(r, 0))
    r = await _bypass_cycle(env, cfg_s2, v, g, cmd=0, s2xlate=2,
                            s2_level=0, s2_vmid=0x7, s2_a=0)
    env.check("M-PERM-EXCP", expected=_exc(gpf_ld=1), actual=exc_sel(r, 0))
    r = await _bypass_cycle(env, cfg_s2, v, g, cmd=0, s2xlate=2,
                            s2_level=0, s2_vmid=0x7, s2_r=0, s2_gaf=1)
    env.check("M-PERM-EXCP", expected=_exc(af_ld=1), actual=exc_sel(r, 0))

    # Two-stage: L2 GPF reported, L1 PF suppresses L2 GPF, AF suppresses both.
    cfg_two = two_stage(asid=0x31, vmid=0x7)
    await env.reset(config=cfg_two)
    r = await _bypass_cycle(env, cfg_two, v, g, cmd=0, s2xlate=3,
                            s1_asid=0x31, s1_vmid=0x7, s2_vmid=0x7,
                            s1_level=0, s2_level=0, s2_r=0)
    env.check("M-PERM-EXCP", expected=_exc(gpf_ld=1), actual=exc_sel(r, 0))
    r = await _bypass_cycle(env, cfg_two, v, g, cmd=0, s2xlate=3,
                            s1_asid=0x31, s1_vmid=0x7, s2_vmid=0x7,
                            s1_level=0, s2_level=0, r=0, s2_r=0)
    env.check("M-PERM-EXCP", expected=_exc(pf_ld=1), actual=exc_sel(r, 0))
    r = await _bypass_cycle(env, cfg_two, v, g, cmd=0, s2xlate=3,
                            s1_asid=0x31, s1_vmid=0x7, s2_vmid=0x7,
                            s1_level=0, s2_level=0, r=0, s2_r=0, s1_af=1)
    env.check("M-PERM-EXCP", expected=_exc(af_ld=1), actual=exc_sel(r, 0))
    env.finish(ut_check=ut_check, matrix_id="M-PERM-EXCP")


@pytest.mark.scenario("SC-PERM")
@pytest.mark.asyncio
async def test_sc_perm_pbmt_and_nonleaf(uca_dtlb_store_env, ut_check):
    """SC-PERM / CK-PERM (M-PERM-PBMT, M-PERM-NONLEAF)."""
    env = uca_dtlb_store_env
    cfg = sv39(satp_asid=0x31)
    await env.reset(config=cfg)
    v = 0x210123
    g = 0x32000

    # Single-stage PBMT 0..3.
    for pbmt in range(4):
        r = await _bypass_cycle(env, cfg, v, g, cmd=0, s2xlate=0,
                                s1_asid=0x31, s1_level=0, pbmt=pbmt)
        env.check("M-PERM-PBMT", expected={"pbmt_0": pbmt},
                  actual=reply_sel(r, "pbmt_0"))

    # VS-only uses S1 PBMT.
    cfg_vs = vs_only(asid=0x22, vmid=0x5)
    await env.reset(config=cfg_vs)
    r = await _bypass_cycle(env, cfg_vs, v, g, cmd=0, s2xlate=1,
                            s1_asid=0x22, s1_vmid=0x5, s1_level=0,
                            pbmt=2, s2_pbmt=1)
    env.check("M-PERM-PBMT", expected={"pbmt_0": 2},
              actual=reply_sel(r, "pbmt_0"))

    # S2-only uses S2 PBMT.
    cfg_s2 = s2_only(vmid=0x7)
    await env.reset(config=cfg_s2)
    r = await _bypass_cycle(env, cfg_s2, v, g, cmd=0, s2xlate=2,
                            s2_level=0, s2_vmid=0x7, pbmt=1, s2_pbmt=3)
    env.check("M-PERM-PBMT", expected={"pbmt_0": 3},
              actual=reply_sel(r, "pbmt_0"))

    # Two-stage PBMT preference: nonzero L1 else L2.
    cfg_two = two_stage(asid=0x31, vmid=0x7)
    await env.reset(config=cfg_two)
    r = await _bypass_cycle(env, cfg_two, v, g, cmd=0, s2xlate=3,
                            s1_asid=0x31, s1_vmid=0x7, s2_vmid=0x7,
                            s1_level=0, s2_level=0, pbmt=2, s2_pbmt=1)
    env.check("M-PERM-PBMT", expected={"pbmt_0": 2},
              actual=reply_sel(r, "pbmt_0"))
    r = await _bypass_cycle(env, cfg_two, v, g, cmd=0, s2xlate=3,
                            s1_asid=0x31, s1_vmid=0x7, s2_vmid=0x7,
                            s1_level=0, s2_level=0, pbmt=0, s2_pbmt=3)
    env.check("M-PERM-PBMT", expected={"pbmt_0": 3},
              actual=reply_sel(r, "pbmt_0"))

    # Translation off: PBMT is zero and ordinary permission faults are masked.
    cfg_off = per_config(priv_dmode=0)
    await env.reset(config=cfg_off)
    r = await _bypass_cycle(env, cfg_off, v, g, cmd=0, s2xlate=0,
                            s1_asid=0x0, s1_level=0, pbmt=2, s2_pbmt=3,
                            r=0, w=1, x=1, a=0, u=1, d=1)
    env.check(
        "M-PERM-PBMT",
        expected={"pbmt_0": 0, "pf_ld": 0, "gpf_ld": 0, "af_ld": 0},
        actual=reply_sel(r, "pbmt_0", "pf_ld", "gpf_ld", "af_ld"),
    )

    # Non-leaf and fake PTE indication plus suppression of L1 PF.
    await env.reset(config=cfg)
    r_leaf = await _bypass_cycle(env, cfg, v, g, cmd=0, s2xlate=0,
                                 s1_asid=0x31, s1_level=0)
    env.check(
        "M-PERM-NONLEAF",
        expected={"is_for_vs_nonleaf_pte": 0, "pf_ld": 0, "af_ld": 0},
        actual=reply_sel(r_leaf, "is_for_vs_nonleaf_pte", "pf_ld",
                         "af_ld"),
    )
    r_nonleaf = await _bypass_cycle(env, cfg, v, g, cmd=0, s2xlate=0,
                                    s1_asid=0x31, s1_level=0, r=0, w=0,
                                    x=0, a=0, u=1, d=0, s1_v=1)
    env.check(
        "M-PERM-NONLEAF",
        expected={"is_for_vs_nonleaf_pte": 1, "pf_ld": 0, "af_ld": 0,
                  "gpf_ld": 0},
        actual=reply_sel(r_nonleaf, "is_for_vs_nonleaf_pte", "pf_ld",
                         "af_ld", "gpf_ld"),
    )
    r_fake = await _bypass_cycle(env, cfg, v, g, cmd=0, s2xlate=0,
                                 s1_asid=0x31, s1_level=0, r=1, w=1,
                                 x=1, a=0, u=1, d=1, s1_v=0)
    env.check(
        "M-PERM-NONLEAF",
        expected={"is_for_vs_nonleaf_pte": 1, "pf_ld": 0},
        actual=reply_sel(r_fake, "is_for_vs_nonleaf_pte", "pf_ld"),
    )
    env.finish(ut_check=ut_check, matrix_id="M-PERM-EXCP")

# ---------------------------------------------------------------------------
# SC-REFILL
# ---------------------------------------------------------------------------

def _refill_actual(resp, lane=0):
    w = resp[f"walk{lane}"]
    return {
        "walk_valid": w["valid"],
        "walk_vpn": w["vpn"],
        "walk_s2xlate": w["s2xlate"],
        "walk_get_gpa": w["get_gpa"],
        "walk_from_hw_prefetch": w["from_hw_prefetch"],
        "miss": resp[f"reply{lane}"]["miss"],
    }


def _refill_expected(valid, vpn, s2xlate=0, get_gpa=0,
                     from_hw_prefetch=0, miss=0):
    return {
        "walk_valid": int(valid),
        "walk_vpn": vpn,
        "walk_s2xlate": s2xlate,
        "walk_get_gpa": get_gpa,
        "walk_from_hw_prefetch": from_hw_prefetch,
        "miss": miss,
    }


@pytest.mark.scenario("SC-REFILL")
@pytest.mark.asyncio
async def test_sc_refill_walk(uca_dtlb_store_env, ut_check):
    """SC-REFILL / CK-REFILL (M-REFILL-WALK)."""
    env = uca_dtlb_store_env
    cfg = sv39(satp_asid=0x41)
    await env.reset(config=cfg)
    v1 = 0x110123
    vpn1 = (v1 >> 12) & ((1 << 38) - 1)
    r1 = await env.cycle(config=cfg, query0=query(v1, cmd=0, fullva=v1))
    env.check("M-REFILL-WALK",
              expected=_refill_expected(True, vpn1, miss=1),
              actual=_refill_actual(r1))

    v2 = 0x120123
    vpn2 = (v2 >> 12) & ((1 << 38) - 1)
    r2 = await env.cycle(
        config=cfg,
        query0=query(v2, cmd=0, fullva=v2, from_hw_prefetch=1),
    )
    env.check("M-REFILL-WALK",
              expected=_refill_expected(True, vpn2, miss=1,
                                        from_hw_prefetch=1),
              actual=_refill_actual(r2))

    cfg_off = per_config(priv_dmode=0)
    await env.reset(config=cfg_off)
    v3 = 0x130123
    vpn3 = (v3 >> 12) & ((1 << 38) - 1)
    r3 = await env.cycle(config=cfg_off,
                         query0=query(v3, cmd=0, fullva=v3))
    env.check("M-REFILL-WALK",
              expected=_refill_expected(False, vpn3, miss=0),
              actual=_refill_actual(r3))
    env.finish(ut_check=ut_check, matrix_id="M-REFILL-WALK")


@pytest.mark.scenario("SC-REFILL")
@pytest.mark.asyncio
async def test_sc_refill_suppress(uca_dtlb_store_env, ut_check):
    """SC-REFILL / CK-REFILL (M-REFILL-SUPPRESS safe branches)."""
    env = uca_dtlb_store_env
    cfg = sv39(satp_asid=0x41)
    await env.reset(config=cfg)

    # Response-cycle cancel hides Walk but keeps the missing Reply.
    v4 = 0x140123
    vpn4 = (v4 >> 12) & ((1 << 38) - 1)
    r4 = await env.cycle(config=cfg,
                         query0=query(v4, cmd=0, fullva=v4, kill=1))
    env.check("M-REFILL-SUPPRESS",
              expected=_refill_expected(False, vpn4, miss=1),
              actual=_refill_actual(r4))

    # Same-cycle matching broadcast bypass serves the request (no Walk).
    v5 = 0x150123
    vpn5 = (v5 >> 12) & ((1 << 38) - 1)
    r5 = await env.cycle(
        config=cfg,
        query0=query(v5, cmd=0, fullva=v5),
        ptw_resp=make_return(v5, 0x55000, s2xlate=0, s1_asid=0x41,
                             s1_level=0, get_gpa=1),
    )
    env.check("M-REFILL-SUPPRESS",
              expected=_refill_expected(False, vpn5, miss=0),
              actual=_refill_actual(r5))

    # Existing GPA occupancy blocks Walk for a different-page miss.
    await env.reset(config=_gpa_cfg())
    vx = 0x257123
    vy = 0x267123
    await _fill_gpa_page(env, _gpa_cfg(), vx)
    await _gpa_query(env, _gpa_cfg(), vx)
    ry = await _gpa_query(env, _gpa_cfg(), vy)
    vpny = (vy >> 12) & ((1 << 38) - 1)
    env.check("M-REFILL-SUPPRESS",
              expected=_refill_expected(False, vpny, s2xlate=3, miss=1),
              actual=_refill_actual(ry))
    env.finish(ut_check=ut_check, matrix_id="M-REFILL-SUPPRESS")


@pytest.mark.scenario("SC-REFILL")
@pytest.mark.asyncio
async def test_sc_refill_prev_broadcast_suppress(uca_dtlb_store_env, ut_check):
    """SC-REFILL / CK-REFILL broadcast history and Walk suppression window.

    P-WALK anchors the blocking broadcast to the response cycle: a broadcast in
    the query cycle (previous cycle to the Reply) is registered with the query,
    and a broadcast in the response cycle is matched directly.  An older
    broadcast is outside that window.

    A delayed Fence collides with the ordinary broadcast so the table write is
    blocked (legal P-WALK refill/invalidation collision).  The query in that
    same cycle still uses the registered bypass result (P-LOOKUP: bypass has
    priority even when the broadcast does not write), giving miss=0 and no
    Walk.  A query in the following cycle has no matching broadcast in its
    previous or current cycle and the table was not written, so its miss must
    re-issue a Walk.
    """
    env = uca_dtlb_store_env
    cfg = sv39(satp_asid=0x41)
    await env.reset(config=cfg)
    v6 = 0x160123
    vpn6 = (v6 >> 12) & ((1 << 38) - 1)
    await env.cycle(config=cfg, fence={"valid": 1})
    await env.cycle(config=cfg, fence={"valid": 0})
    r6 = await env.cycle(
        config=cfg,
        ptw_resp=make_return(v6, 0x66000, s2xlate=0, s1_asid=0x41,
                             s1_level=0, get_gpa=0),
        query0=query(v6, cmd=0, fullva=v6),
    )
    env.check("M-REFILL-SUPPRESS",
              expected=_refill_expected(False, vpn6, miss=0),
              actual=_refill_actual(r6))
    env.check("M-REFILL-SUPPRESS",
              expected={"paddr_0": s1_leaf_paddr(0x66000, v6),
                        "pbmt_0": 0},
              actual=reply_sel(r6, "paddr_0", "pbmt_0"))
    r7 = await env.cycle(config=cfg, query0=query(v6, cmd=0, fullva=v6))
    env.check("M-REFILL-SUPPRESS",
              expected=_refill_expected(True, vpn6, miss=1),
              actual=_refill_actual(r7))
    env.finish(ut_check=ut_check, matrix_id="M-REFILL-SUPPRESS")


@pytest.mark.scenario("SC-REFILL")
@pytest.mark.asyncio
async def test_sc_refill_write(uca_dtlb_store_env, ut_check):
    """SC-REFILL / CK-REFILL (M-REFILL-WRITE)."""
    env = uca_dtlb_store_env
    cfg = sv39(satp_asid=0x41)
    await env.reset(config=cfg)

    # Eligible ordinary broadcast writes the table; later query hits.
    vw = 0x170123
    vpnw = (vw >> 12) & ((1 << 38) - 1)
    gw = 0x77000
    await env.cycle(config=cfg,
                    ptw_resp=make_return(vw, gw, s2xlate=0, s1_asid=0x41,
                                         s1_level=0, pbmt=1, get_gpa=0))
    rw = await env.cycle(config=cfg, query0=query(vw, cmd=0, fullva=vw))
    env.check("M-REFILL-WRITE",
              expected=_refill_expected(False, vpnw, miss=0),
              actual=_refill_actual(rw))
    env.check("M-REFILL-WRITE",
              expected={"paddr_0": s1_leaf_paddr(gw, vw), "pbmt_0": 1},
              actual=reply_sel(rw, "paddr_0", "pbmt_0"))

    # getGpa broadcast is not an ordinary write.
    vb = 0x180123
    vpnb = (vb >> 12) & ((1 << 38) - 1)
    await env.cycle(config=cfg,
                    ptw_resp=make_return(vb, 0x88000, s2xlate=0,
                                         s1_asid=0x41, s1_level=0,
                                         get_gpa=1))
    rb = await env.cycle(config=cfg, query0=query(vb, cmd=0, fullva=vb))
    env.check("M-REFILL-WRITE",
              expected=_refill_expected(True, vpnb, miss=1),
              actual=_refill_actual(rb))

    # Delayed CSR changed bit blocks the write.
    await env.reset(config=cfg)
    cfg_ch = sv39(satp_asid=0x41, satp_changed=1)
    vc = 0x190123
    vpnc = (vc >> 12) & ((1 << 38) - 1)
    await env.cycle(config=cfg_ch)
    await env.cycle(config=cfg_ch)
    await env.cycle(config=cfg_ch,
                    ptw_resp=make_return(vc, 0x99000, s2xlate=0,
                                         s1_asid=0x41, s1_level=0,
                                         get_gpa=0))
    await env.cycle(config=cfg)
    await env.cycle(config=cfg)
    rc = await env.cycle(config=cfg, query0=query(vc, cmd=0, fullva=vc))
    env.check("M-REFILL-WRITE",
              expected=_refill_expected(True, vpnc, miss=1),
              actual=_refill_actual(rc))

    # Delayed Fence colliding with ordinary broadcast blocks the write.
    await env.reset(config=cfg)
    vf = 0x1A0123
    vpnf = (vf >> 12) & ((1 << 38) - 1)
    await env.cycle(config=cfg, fence={"valid": 1})
    await env.cycle(config=cfg, fence={"valid": 0})
    await env.cycle(config=cfg,
                    ptw_resp=make_return(vf, 0xAA000, s2xlate=0,
                                         s1_asid=0x41, s1_level=0,
                                         get_gpa=0))
    await env.cycle(config=cfg)
    rf = await env.cycle(config=cfg, query0=query(vf, cmd=0, fullva=vf))
    env.check("M-REFILL-WRITE",
              expected=_refill_expected(True, vpnf, miss=1),
              actual=_refill_actual(rf))
    env.finish(ut_check=ut_check, matrix_id="M-REFILL-WRITE")


# ---------------------------------------------------------------------------
# SC-GPA
# ---------------------------------------------------------------------------

_GPA_ASID = 0x51
_GPA_VMID = 0x3


def _gpa_cfg():
    return two_stage(asid=_GPA_ASID, vmid=_GPA_VMID, priv_dmode=0)


async def _fill_gpa_page(env, cfg, vaddr, gvpn=0x88000, **overrides):
    params = {
        "s2xlate": 3, "s1_asid": _GPA_ASID, "s1_vmid": _GPA_VMID,
        "s2_vmid": _GPA_VMID, "s1_level": 0, "s2_level": 0,
        "s2_gpf": 1, "get_gpa": 0, "pteidx": 0xFF,
    }
    params.update(overrides)
    return await env.cycle(
        config=cfg, ptw_resp=make_return(vaddr, gvpn, **params))


def _rob_query(vaddr, rob, cmd=0):
    flag, value, is_former = rob
    return query(vaddr, cmd=cmd, fullva=vaddr,
                 rob_idx_flag=flag, rob_idx_value=value,
                 rob_idx_is_former=is_former)


def _rob_pending(rob):
    flag, value, is_former = rob
    return {"flag": flag, "value": value, "is_former": is_former}


async def _gpa_query(env, cfg, vaddr, rob=(0, 5, 0), cmd=0,
                     rob_pending=None):
    pending = rob if rob_pending is None else rob_pending
    return await env.cycle(
        config=cfg, rob_pending=_rob_pending(pending),
        query0=_rob_query(vaddr, rob, cmd=cmd))


def _gpa_getflag_actual(resp, lane=0):
    return {
        "walk_valid": resp[f"walk{lane}"]["valid"],
        "walk_get_gpa": resp[f"walk{lane}"]["get_gpa"],
        "miss": resp[f"reply{lane}"]["miss"],
    }


@pytest.mark.scenario("SC-GPA")
@pytest.mark.asyncio
async def test_sc_gpa_getflag(uca_dtlb_store_env, ut_check):
    """SC-GPA / CK-GPA (M-GPA-GETFLAG)."""
    env = uca_dtlb_store_env
    cfg = _gpa_cfg()
    await env.reset(config=cfg)

    # Cold miss: getGpa low.
    vc = 0x307123
    rc = await _gpa_query(env, cfg, vc)
    env.check("M-GPA-GETFLAG",
              expected={"walk_valid": 1, "walk_get_gpa": 0, "miss": 1},
              actual=_gpa_getflag_actual(rc))

    # Table-hit guest page fault: getGpa high.
    vx = 0x317123
    await _fill_gpa_page(env, cfg, vx)
    rx = await _gpa_query(env, cfg, vx)
    env.check("M-GPA-GETFLAG",
              expected={"walk_valid": 1, "walk_get_gpa": 1, "miss": 1},
              actual=_gpa_getflag_actual(rx))
    env.finish(ut_check=ut_check, matrix_id="M-GPA-GETFLAG")


@pytest.mark.scenario("SC-GPA")
@pytest.mark.asyncio
async def test_sc_gpa_occupy(uca_dtlb_store_env, ut_check):
    """SC-GPA / CK-GPA (M-GPA-OCCUPY)."""
    env = uca_dtlb_store_env
    cfg = _gpa_cfg()
    await env.reset(config=cfg)
    vx = 0x327123
    vy = 0x337123
    await _fill_gpa_page(env, cfg, vx)
    await _gpa_query(env, cfg, vx)  # allocate GPA occupancy on page X

    # Different-page miss is blocked and suppresses Walk.
    ry = await _gpa_query(env, cfg, vy)
    env.check("M-GPA-OCCUPY",
              expected={"walk_valid": 0, "miss": 1},
              actual={"walk_valid": ry["walk0"]["valid"],
                      "miss": ry["reply0"]["miss"]})

    # Different-stage request for the same page is blocked.
    cfg_vs = vs_only(asid=_GPA_ASID, vmid=_GPA_VMID)
    await env.cycle(config=cfg_vs)
    await env.cycle(config=cfg_vs)
    rs = await _gpa_query(env, cfg_vs, vx)
    env.check("M-GPA-OCCUPY",
              expected={"walk_valid": 0, "miss": 1},
              actual={"walk_valid": rs["walk0"]["valid"],
                      "miss": rs["reply0"]["miss"]})
    env.finish(ut_check=ut_check, matrix_id="M-GPA-OCCUPY")


@pytest.mark.scenario("SC-GPA")
@pytest.mark.asyncio
async def test_sc_gpa_rob(uca_dtlb_store_env, ut_check):
    """SC-GPA / CK-GPA (M-GPA-ROB)."""
    env = uca_dtlb_store_env
    cfg = _gpa_cfg()

    # ROB match allocates occupancy.
    await env.reset(config=cfg)
    vx = 0x347123
    vy = 0x357123
    rob = (0, 5, 0)
    await _fill_gpa_page(env, cfg, vx)
    rx = await _gpa_query(env, cfg, vx, rob=rob, rob_pending=rob)
    env.check("M-GPA-ROB",
              expected={"walk_valid": 1, "walk_get_gpa": 1, "miss": 1},
              actual=_gpa_getflag_actual(rx))
    ry = await _gpa_query(env, cfg, vy, rob=rob, rob_pending=rob)
    env.check("M-GPA-ROB",
              expected={"walk_valid": 0, "miss": 1},
              actual={"walk_valid": ry["walk0"]["valid"],
                      "miss": ry["reply0"]["miss"]})

    # ROB mismatch with ordinary load: need_replay suppresses Walk and no
    # occupancy is allocated, so a following different page is not blocked.
    await env.reset(config=cfg)
    vx2 = 0x367123
    vy2 = 0x377123
    await _fill_gpa_page(env, cfg, vx2)
    rx2 = await _gpa_query(env, cfg, vx2, rob=(0, 6, 0),
                           rob_pending=(0, 5, 0))
    env.check("M-GPA-ROB",
              expected={"walk_valid": 0, "miss": 1},
              actual={"walk_valid": rx2["walk0"]["valid"],
                      "miss": rx2["reply0"]["miss"]})
    ry2 = await _gpa_query(env, cfg, vy2, rob=(0, 5, 0),
                           rob_pending=(0, 5, 0))
    env.check("M-GPA-ROB",
              expected={"walk_valid": 1, "miss": 1},
              actual={"walk_valid": ry2["walk0"]["valid"],
                      "miss": ry2["reply0"]["miss"]})

    # Instruction command low bits == 2 qualifies regardless of ROB mismatch
    # and allocates occupancy.
    await env.reset(config=cfg)
    vx3 = 0x387123
    vy3 = 0x397123
    await _fill_gpa_page(env, cfg, vx3)
    rx3 = await _gpa_query(env, cfg, vx3, rob=(0, 6, 0),
                           rob_pending=(0, 5, 0), cmd=2)
    env.check("M-GPA-ROB",
              expected={"walk_valid": 1, "walk_get_gpa": 1, "miss": 1},
              actual=_gpa_getflag_actual(rx3))
    ry3 = await _gpa_query(env, cfg, vy3, rob=(0, 5, 0),
                           rob_pending=(0, 5, 0))
    env.check("M-GPA-ROB",
              expected={"walk_valid": 0, "miss": 1},
              actual={"walk_valid": ry3["walk0"]["valid"],
                      "miss": ry3["reply0"]["miss"]})

    # Both lanes qualified: lane 1 page is recorded as the occupant.
    await env.reset(config=cfg)
    va = 0x3A7123
    vb = 0x3B7123
    await _fill_gpa_page(env, cfg, va)
    await env.cycle(config=cfg)
    await _fill_gpa_page(env, cfg, vb)
    await env.cycle(config=cfg)
    rob = (0, 5, 0)
    dual = await env.cycle(
        config=cfg, rob_pending=_rob_pending(rob),
        query0=_rob_query(va, rob), query1=_rob_query(vb, rob),
    )
    env.check("M-GPA-ROB",
              expected={"miss0": 1, "miss1": 1,
                        "walk0_valid": 1, "walk1_valid": 1,
                        "walk0_get_gpa": 1, "walk1_get_gpa": 1},
              actual={"miss0": dual["reply0"]["miss"],
                      "miss1": dual["reply1"]["miss"],
                      "walk0_valid": dual["walk0"]["valid"],
                      "walk1_valid": dual["walk1"]["valid"],
                      "walk0_get_gpa": dual["walk0"]["get_gpa"],
                      "walk1_get_gpa": dual["walk1"]["get_gpa"]})
    ra = await _gpa_query(env, cfg, va, rob=rob, rob_pending=rob)
    env.check("M-GPA-ROB",
              expected={"walk_valid": 0, "miss": 1},
              actual={"walk_valid": ra["walk0"]["valid"],
                      "miss": ra["reply0"]["miss"]})
    rb = await _gpa_query(env, cfg, vb, rob=rob, rob_pending=rob)
    env.check("M-GPA-ROB",
              expected={"walk_valid": 1, "miss": 1},
              actual={"walk_valid": rb["walk0"]["valid"],
                      "miss": rb["reply0"]["miss"]})
    env.finish(ut_check=ut_check, matrix_id="M-GPA-ROB")


@pytest.mark.scenario("SC-GPA")
@pytest.mark.asyncio
async def test_sc_gpa_release(uca_dtlb_store_env, ut_check):
    """SC-GPA / CK-GPA (M-GPA-RELEASE)."""
    env = uca_dtlb_store_env
    cfg = _gpa_cfg()
    rob = (0, 5, 0)

    # Matched refill broadcast sets the refill flag; the matching re-query
    # clears miss/Walk, and a following different page is unblocked.
    await env.reset(config=cfg)
    vx = 0x3C7123
    vy = 0x3D7123
    await _fill_gpa_page(env, cfg, vx)
    await _gpa_query(env, cfg, vx, rob=rob, rob_pending=rob)
    await env.cycle(config=cfg, rob_pending=_rob_pending(rob))
    await env.cycle(
        config=cfg,
        ptw_resp=make_return(vx, 0xCC000, s2xlate=3,
                             s1_asid=_GPA_ASID, s1_vmid=_GPA_VMID,
                             s2_vmid=_GPA_VMID, s1_level=0, s2_level=0,
                             s2_gpf=1, get_gpa=0, pteidx=0xFF),
    )
    rmatch = await _gpa_query(env, cfg, vx, rob=rob, rob_pending=rob)
    env.check("M-GPA-RELEASE",
              expected={"walk_valid": 0, "miss": 0},
              actual={"walk_valid": rmatch["walk0"]["valid"],
                      "miss": rmatch["reply0"]["miss"]})
    rprobe = await _gpa_query(env, cfg, vy, rob=rob, rob_pending=rob)
    env.check("M-GPA-RELEASE",
              expected={"walk_valid": 1, "miss": 1},
              actual={"walk_valid": rprobe["walk0"]["valid"],
                      "miss": rprobe["reply0"]["miss"]})

    # Matched redirect with a younger recorded ROB entry releases occupancy.
    await env.reset(config=cfg)
    vx2 = 0x3E7123
    vy2 = 0x3F7123
    await _fill_gpa_page(env, cfg, vx2)
    await _gpa_query(env, cfg, vx2, rob=rob, rob_pending=rob)
    await env.cycle(config=cfg, rob_pending=_rob_pending(rob))
    await env.cycle(
        config=cfg,
        redirect={"valid": 1, "level": 0, "rob_idx_flag": 0,
                  "rob_idx_value": 2, "rob_idx_is_former": 0},
        rob_pending=_rob_pending(rob),
        query0=_rob_query(vx2, rob),
    )
    rprobe2 = await _gpa_query(env, cfg, vy2, rob=rob, rob_pending=rob)
    env.check("M-GPA-RELEASE",
              expected={"walk_valid": 1, "miss": 1},
              actual={"walk_valid": rprobe2["walk0"]["valid"],
                      "miss": rprobe2["reply0"]["miss"]})

    # Nine-bit counter full releases occupancy.
    await env.reset(config=cfg)
    vx3 = 0x407123
    vy3 = 0x417123
    await _fill_gpa_page(env, cfg, vx3)
    await _gpa_query(env, cfg, vx3, rob=rob, rob_pending=rob)
    await env.cycle(config=cfg, rob_pending=_rob_pending(rob))
    inc = make_return(0, 0, s2xlate=0, get_gpa=1)
    for _ in range(511):
        await env.cycle(config=cfg, ptw_resp=inc)
    await env.cycle(config=cfg)
    rprobe3 = await _gpa_query(env, cfg, vy3, rob=rob, rob_pending=rob)
    env.check("M-GPA-RELEASE",
              expected={"walk_valid": 1, "miss": 1},
              actual={"walk_valid": rprobe3["walk0"]["valid"],
                      "miss": rprobe3["reply0"]["miss"]})
    env.finish(ut_check=ut_check, matrix_id="M-GPA-RELEASE")


# ---------------------------------------------------------------------------
# SC-GPADDR
# ---------------------------------------------------------------------------

@pytest.mark.scenario("SC-GPADDR")
@pytest.mark.asyncio
async def test_sc_gpaddr_precheck(uca_dtlb_store_env, ut_check):
    """SC-GPADDR / CK-GPADDR (M-GPADDR-PRECHECK)."""
    env = uca_dtlb_store_env
    cfg = sv39(satp_asid=0x11)
    await env.reset(config=cfg)
    fullva_pf = (1 << 50) | 0x4444
    r_pf = await env.cycle(
        config=cfg,
        query0=query(0x4444, cmd=0, fullva=fullva_pf, checkfullva=1),
    )
    env.check("M-GPADDR-PRECHECK",
              expected={"gpaddr_0": fullva_pf, "va_need_ext": 0},
              actual=reply_sel(r_pf, "gpaddr_0", "va_need_ext"))

    fullva_inst = (1 << 52) | (1 << 50) | 0x6666
    r_inst = await env.cycle(
        config=cfg,
        query0=query(0x6666, cmd=2, fullva=fullva_inst, checkfullva=1),
    )
    exp_inst = fullva_inst & ((1 << 51) - 1)
    env.check("M-GPADDR-PRECHECK",
              expected={"gpaddr_0": exp_inst, "va_need_ext": 0},
              actual=reply_sel(r_inst, "gpaddr_0", "va_need_ext"))

    cfg_pmm = sv39(satp_asid=0x11, pmm_senvcfg=2)
    await env.reset(config=cfg_pmm)
    fullva_pmm = (1 << 56) | 0x7777
    r_pmm = await env.cycle(
        config=cfg_pmm,
        query0=query(0x7777, cmd=0, fullva=fullva_pmm, checkfullva=1),
    )
    exp_pmm = effective_va(fullva_pmm, pmm=2, sign_extend=True)
    env.check("M-GPADDR-PRECHECK",
              expected={"gpaddr_0": exp_pmm, "va_need_ext": 0},
              actual=reply_sel(r_pmm, "gpaddr_0", "va_need_ext"))
    env.finish(ut_check=ut_check, matrix_id="M-GPADDR-PRECHECK")


@pytest.mark.scenario("SC-GPADDR")
@pytest.mark.asyncio
async def test_sc_gpaddr_leaf(uca_dtlb_store_env, ut_check):
    """SC-GPADDR / CK-GPADDR (M-GPADDR-LEAF)."""
    env = uca_dtlb_store_env
    cfg = sv39(satp_asid=0x11)
    await env.reset(config=cfg)

    # Leaf bypass GPA: gvpn concatenated with original page offset.
    v = 0x100123
    g = 0x123456789AB & ((1 << 44) - 1)
    r = await _bypass_cycle(env, cfg, v, g, cmd=0, s2xlate=0,
                            s1_asid=0x11, s1_level=0)
    env.check(
        "M-GPADDR-LEAF",
        expected={"gpaddr_0": s1_gpa(g, v & 0xFFF), "miss": 0,
                  "is_for_vs_nonleaf_pte": 0},
        actual=reply_sel(r, "gpaddr_0", "miss",
                         "is_for_vs_nonleaf_pte"),
    )

    # Non-leaf level 1: gvpn plus VPN[0]*8.
    v_nl = 0x123000
    g_nl = 0x223456789AB & ((1 << 44) - 1)
    r_nl = await _bypass_cycle(env, cfg, v_nl, g_nl, cmd=0, s2xlate=0,
                               s1_asid=0x11, s1_level=1, r=0, w=0, x=0,
                               a=0, u=1, d=0, s1_v=1)
    vpn0 = (v_nl >> 12) & 0x1FF
    env.check(
        "M-GPADDR-LEAF",
        expected={"gpaddr_0": s1_gpa(g_nl, vpn0 << 3), "miss": 0,
                  "is_for_vs_nonleaf_pte": 1, "pf_ld": 0},
        actual=reply_sel(r_nl, "gpaddr_0", "miss",
                         "is_for_vs_nonleaf_pte", "pf_ld"),
    )

    # Non-leaf level 2: gvpn plus VPN[1]*8.
    v_nl2 = 0x12300000
    g_nl2 = 0x323456789AB & ((1 << 44) - 1)
    r_nl2 = await _bypass_cycle(env, cfg, v_nl2, g_nl2, cmd=0,
                                s2xlate=0, s1_asid=0x11, s1_level=2,
                                r=0, w=0, x=0, a=0, u=1, d=0, s1_v=1)
    vpn1 = (v_nl2 >> 21) & 0x1FF
    env.check(
        "M-GPADDR-LEAF",
        expected={"gpaddr_0": s1_gpa(g_nl2, vpn1 << 3), "miss": 0,
                  "is_for_vs_nonleaf_pte": 1, "pf_ld": 0},
        actual=reply_sel(r_nl2, "gpaddr_0", "miss",
                         "is_for_vs_nonleaf_pte", "pf_ld"),
    )
    env.finish(ut_check=ut_check, matrix_id="M-GPADDR-LEAF")


@pytest.mark.scenario("SC-GPADDR")
@pytest.mark.asyncio
async def test_sc_gpaddr_cross(uca_dtlb_store_env, ut_check):
    """SC-GPADDR / CK-GPADDR (M-GPADDR-CROSS)."""
    env = uca_dtlb_store_env
    cfg = s2_only(vmid=0x7)
    await env.reset(config=cfg)
    g = 0x55555

    # S2-only with equal bit 12 uses the full effective VA.
    v1 = 0x300345
    r1 = await _bypass_cycle(env, cfg, v1, g, cmd=0, s2xlate=2,
                             s2_level=0, s2_vmid=0x7, s2_ppn=g)
    env.check("M-GPADDR-CROSS",
              expected={"gpaddr_0": v1, "miss": 0},
              actual=reply_sel(r1, "gpaddr_0", "miss"))

    # S2-only with differing bit 12 falls back to zero-extended query VA.
    v2 = 0x312000 | (1 << 12)
    fullva2 = v2 & ~(1 << 12)
    r2 = await env.cycle(
        config=cfg,
        query0=query(v2, cmd=0, fullva=fullva2),
        ptw_resp=make_return(v2, g, s2xlate=2, s2_level=0,
                             s2_vmid=0x7, s2_ppn=g, get_gpa=1),
    )
    env.check("M-GPADDR-CROSS",
              expected={"gpaddr_0": v2, "miss": 0},
              actual=reply_sel(r2, "gpaddr_0", "miss"))

    # Instruction command forces the zero-extended query-address fallback.
    v3 = 0x320345
    r3 = await _bypass_cycle(env, cfg, v3, g, cmd=2, s2xlate=2,
                             s2_level=0, s2_vmid=0x7, s2_ppn=g)
    env.check("M-GPADDR-CROSS",
              expected={"gpaddr_0": v3, "miss": 0},
              actual=reply_sel(r3, "gpaddr_0", "miss"))
    env.finish(ut_check=ut_check, matrix_id="M-GPADDR-CROSS")
