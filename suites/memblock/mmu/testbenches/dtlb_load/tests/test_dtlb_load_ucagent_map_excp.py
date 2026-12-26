"""P-LOOKUP exception scenarios (FC-MAP-EXCP) on the real TLB_1 DUT."""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.dtlb_load import model
from suites.memblock.mmu.testbenches.dtlb_load.tests import tlb_helpers as h

EXC6 = {
    "resp_bits_excp_0_pf_ld": "excp_0_pf_ld",
    "resp_bits_excp_0_pf_st": "excp_0_pf_st",
    "resp_bits_excp_0_gpf_ld": "excp_0_gpf_ld",
    "resp_bits_excp_0_gpf_st": "excp_0_gpf_st",
    "resp_bits_excp_0_af_ld": "excp_0_af_ld",
    "resp_bits_excp_0_af_st": "excp_0_af_st",
}
EXC_NONLEAF = {
    **EXC6,
    "resp_bits_isForVSnonLeafPTE": "isForVSnonLeafPTE",
}


def port_int(record, name):
    return record.outputs[name].as_int()


def exc_actual(env, record, lane, fields):
    return h.response_map(env, record, lane, fields)


def exp_map(ev, fields):
    return {resp_key: ev[ev_key] for resp_key, ev_key in fields.items()}


def walk_obs(record, lane):
    return {
        "walk_valid": port_int(record, f"io_ptw_req_{lane}_valid"),
        "walk_getGpa": port_int(record, f"io_ptw_req_{lane}_bits_getGpa"),
        "retry": port_int(record, f"io_tlbreplay_{lane}"),
    }


def walk_exp(ev):
    return {
        "walk_valid": ev["walk_valid"],
        "walk_getGpa": ev["walk_getGpa"],
        "retry": ev["retry"],
    }


def make_gpf_entry(vaddr, ppn, ctx, *, s2xlate=3):
    """Level-0 entry that hits and reports a stage-2 guest page fault."""
    vmid = ctx["hgatp_vmid"]
    asid = ctx["vsatp_asid"] if s2xlate == 3 else ctx["satp_asid"]
    return h.make_entry(
        vaddr, ppn, s2xlate=s2xlate,
        asid=asid, vmid=vmid, s1_pbmt=0, s2_pbmt=0,
        s1_r=1, s1_w=1, s1_x=1, s1_u=1, s1_a=1, s1_d=1,
        s1_v=1, s1_pf=0, s1_af=0,
        s2_r=1, s2_w=1, s2_x=1, s2_a=1, s2_d=1,
        s2_gpf=1, s2_gaf=0,
    )


def make_allow_entry(vaddr, ppn, ctx, *, s2xlate=0):
    vmid = ctx["hgatp_vmid"]
    asid = ctx["vsatp_asid"] if s2xlate == 3 else ctx["satp_asid"]
    return h.make_entry(
        vaddr, ppn, s2xlate=s2xlate, asid=asid, vmid=vmid,
        s1_r=1, s1_w=1, s1_x=1, s1_u=1, s1_a=1, s1_d=1,
        s1_v=1, s1_pf=0, s1_af=0,
        s2_r=1, s2_w=1, s2_x=1, s2_a=1, s2_d=1,
        s2_gpf=0, s2_gaf=0,
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-EXCP-PRECHECK")
async def test_excp_precheck(uca_dtlb_load_env, ut_check):
    """Canonical address precheck boundaries for PF/GPF/AF and checkfullva=0."""
    env = uca_dtlb_load_env
    entries = []
    pf_expected = {}
    pf_actual = {}
    gpf_expected = {}
    gpf_actual = {}
    af_expected = {}
    af_actual = {}
    nocheck_expected = {}
    nocheck_actual = {}

    async def run_boundary(label, ctx, fullva, *, checkfullva, s2xlate,
                           expected_kind, target_expected, target_actual,
                           intent_fault):
        vaddr = 0x1000
        vpn = (vaddr >> 12) & model.mask(38)
        ppn = 0x0000_0100_0000 | (vpn & 7)
        ret = make_allow_entry(vaddr, ppn, ctx, s2xlate=s2xlate)
        req = model.make_request(
            lane=0, vaddr=vaddr, fullva=fullva, checkfullva=checkfullva,
            cmd=0)
        pre = model.precheck(ctx, req)
        if checkfullva:
            assert pre[f"prefault_{expected_kind}"] is intent_fault, \
                f"{label}: oracle precheck mismatch {pre}"
        else:
            assert pre["prefault_any"] is False, f"{label}: {pre}"
        rec, ev = await h.query_cycle_tracked(
            env, ctx, entries, req, ret=ret)
        target_expected[label] = exp_map(ev, EXC6)
        target_actual[label] = exc_actual(env, rec, 0, tuple(EXC6))

    ctx_pf39 = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await h.configure(env, ctx_pf39)
    entries = []
    await run_boundary(
        "pf39_in0", ctx_pf39, 0x0000_003F_FFFF_FFFF, checkfullva=1,
        s2xlate=0, expected_kind="pf", target_expected=pf_expected,
        target_actual=pf_actual, intent_fault=False)
    await run_boundary(
        "pf39_out0", ctx_pf39, 0x0000_0040_0000_0000, checkfullva=1,
        s2xlate=0, expected_kind="pf", target_expected=pf_expected,
        target_actual=pf_actual, intent_fault=True)
    await run_boundary(
        "pf39_in1", ctx_pf39, 0xFFFF_FFFF_FFFF_FFFF, checkfullva=1,
        s2xlate=0, expected_kind="pf", target_expected=pf_expected,
        target_actual=pf_actual, intent_fault=False)
    await run_boundary(
        "pf39_out1", ctx_pf39, 0xFFFF_FF80_0000_0000, checkfullva=1,
        s2xlate=0, expected_kind="pf", target_expected=pf_expected,
        target_actual=pf_actual, intent_fault=True)

    ctx_pf48 = model.make_context(satp_mode=9, satp_asid=0x12, priv_dmode=0)
    await h.switch_context(env, ctx_pf48)
    await run_boundary(
        "pf48_in0", ctx_pf48, 0x0000_7FFF_FFFF_FFFF, checkfullva=1,
        s2xlate=0, expected_kind="pf", target_expected=pf_expected,
        target_actual=pf_actual, intent_fault=False)
    await run_boundary(
        "pf48_out0", ctx_pf48, 0x0000_8000_0000_0000, checkfullva=1,
        s2xlate=0, expected_kind="pf", target_expected=pf_expected,
        target_actual=pf_actual, intent_fault=True)
    await run_boundary(
        "pf48_in1", ctx_pf48, 0xFFFF_FFFF_FFFF_FFFF, checkfullva=1,
        s2xlate=0, expected_kind="pf", target_expected=pf_expected,
        target_actual=pf_actual, intent_fault=False)
    await run_boundary(
        "pf48_out1", ctx_pf48, 0xFFFF_0000_0000_0000, checkfullva=1,
        s2xlate=0, expected_kind="pf", target_expected=pf_expected,
        target_actual=pf_actual, intent_fault=True)
    ut_check("M-EXCP-PF-BOUND", expected=pf_expected, actual=pf_actual)

    ctx_gpf39 = model.make_context(
        hgatp_mode=8, hgatp_vmid=0x0, priv_virt=1, priv_dmode=0)
    await h.switch_context(env, ctx_gpf39)
    await run_boundary(
        "gpf41_in", ctx_gpf39, 0x0000_0000_0000_1234, checkfullva=1,
        s2xlate=2, expected_kind="gpf", target_expected=gpf_expected,
        target_actual=gpf_actual, intent_fault=False)
    await run_boundary(
        "gpf41_out", ctx_gpf39, 0x0000_0200_0000_0000, checkfullva=1,
        s2xlate=2, expected_kind="gpf", target_expected=gpf_expected,
        target_actual=gpf_actual, intent_fault=True)

    ctx_gpf50 = model.make_context(
        hgatp_mode=9, hgatp_vmid=0x0, priv_virt=1, priv_dmode=0)
    await h.switch_context(env, ctx_gpf50)
    await run_boundary(
        "gpf50_in", ctx_gpf50, 0x0000_0000_0000_1234, checkfullva=1,
        s2xlate=2, expected_kind="gpf", target_expected=gpf_expected,
        target_actual=gpf_actual, intent_fault=False)
    await run_boundary(
        "gpf50_out", ctx_gpf50, 0x0004_0000_0000_0000, checkfullva=1,
        s2xlate=2, expected_kind="gpf", target_expected=gpf_expected,
        target_actual=gpf_actual, intent_fault=True)
    ut_check("M-EXCP-GPF-BOUND", expected=gpf_expected, actual=gpf_actual)

    ctx_af = model.make_context(satp_mode=0, priv_dmode=0)
    await h.switch_context(env, ctx_af)
    await run_boundary(
        "af48_in", ctx_af, 0x0000_0000_0000_1234, checkfullva=1,
        s2xlate=0, expected_kind="af", target_expected=af_expected,
        target_actual=af_actual, intent_fault=False)
    await run_boundary(
        "af48_out", ctx_af, 0x0001_0000_0000_0000, checkfullva=1,
        s2xlate=0, expected_kind="af", target_expected=af_expected,
        target_actual=af_actual, intent_fault=True)
    ut_check("M-EXCP-AF-BOUND", expected=af_expected, actual=af_actual)

    # checkfullva=0 must not raise the precheck fault for out-of-bound VA.
    await run_boundary(
        "nocheck_pf", ctx_pf39, 0x0000_0040_0000_0000, checkfullva=0,
        s2xlate=0, expected_kind="pf", target_expected=nocheck_expected,
        target_actual=nocheck_actual, intent_fault=False)
    await run_boundary(
        "nocheck_gpf", ctx_gpf39, 0x0000_0200_0000_0000, checkfullva=0,
        s2xlate=2, expected_kind="gpf", target_expected=nocheck_expected,
        target_actual=nocheck_actual, intent_fault=False)
    await run_boundary(
        "nocheck_af", ctx_af, 0x0001_0000_0000_0000, checkfullva=0,
        s2xlate=0, expected_kind="af", target_expected=nocheck_expected,
        target_actual=nocheck_actual, intent_fault=False)
    ut_check("M-EXCP-NOCHECK", expected=nocheck_expected,
             actual=nocheck_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-EXCP-PERM")
async def test_excp_perm(uca_dtlb_load_env, ut_check):
    """Permission checks by cmd/U-S/SUM/MXR/HLVX and A/D update faults."""
    env = uca_dtlb_load_env
    ctx_u = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await h.configure(env, ctx_u)
    entries = []

    current_ctx = dict(ctx_u)

    async def sample(label, target_expected, target_actual, ctx,
                     req_kwargs, entry_kwargs):
        nonlocal entries, current_ctx
        if ctx != current_ctx:
            await h.switch_context(env, ctx)
            current_ctx = dict(ctx)
        vaddr = 0x4000
        vpn = (vaddr >> 12) & model.mask(38)
        ppn = 0x0000_0200_0000 | (vpn & 7)
        entry = h.make_entry(
            vaddr, ppn, s2xlate=0, asid=ctx["satp_asid"], **entry_kwargs)
        req = model.make_request(
            lane=0, vaddr=vaddr, fullva=vaddr, **req_kwargs)
        rec, ev = await h.query_cycle_tracked(
            env, ctx, entries, req, ret=entry)
        assert ev["bypass_hit"] is True, f"{label}: oracle bypass miss"
        target_expected[label] = exp_map(ev, EXC6)
        target_actual[label] = exc_actual(env, rec, 0, tuple(EXC6))

    perm_expected = {}
    perm_actual = {}
    af_expected = {}
    af_actual = {}

    # Command permission: r denied -> load PF while store allowed.
    await sample(
        "ld_perm_denied", perm_expected, perm_actual, ctx_u,
        {"cmd": 0},
        {"s1_r": 0, "s1_w": 1, "s1_x": 1, "s1_u": 1})
    # w denied -> store PF while load allowed.
    await sample(
        "st_perm_denied", perm_expected, perm_actual, ctx_u,
        {"cmd": 1},
        {"s1_r": 1, "s1_w": 0, "s1_x": 1, "s1_u": 1})
    # HLVX uses execute permission for loads.
    await sample(
        "hlvx_x_denied", perm_expected, perm_actual, ctx_u,
        {"cmd": 0, "hlvx": 1},
        {"s1_r": 0, "s1_w": 1, "s1_x": 0, "s1_u": 1})
    await sample(
        "hlvx_x_allowed", perm_expected, perm_actual, ctx_u,
        {"cmd": 0, "hlvx": 1},
        {"s1_r": 0, "s1_w": 1, "s1_x": 1, "s1_u": 1})
    # U-mode page accessed with u=0 -> privilege denial.
    await sample(
        "u_bit_denied", perm_expected, perm_actual, ctx_u,
        {"cmd": 0},
        {"s1_r": 1, "s1_w": 1, "s1_x": 1, "s1_u": 0})

    # S-mode accessing a U page with SUM=0 vs SUM=1.
    ctx_s0 = model.make_context(
        satp_mode=8, satp_asid=0x12, priv_dmode=1, priv_sum=0)
    ctx_s1 = model.make_context(
        satp_mode=8, satp_asid=0x12, priv_dmode=1, priv_sum=1)
    await sample(
        "sum_denied", perm_expected, perm_actual, ctx_s0,
        {"cmd": 0},
        {"s1_r": 1, "s1_w": 1, "s1_x": 1, "s1_u": 1})
    await sample(
        "sum_allowed", perm_expected, perm_actual, ctx_s1,
        {"cmd": 0},
        {"s1_r": 1, "s1_w": 1, "s1_x": 1, "s1_u": 1})

    # MXR allows loads from execute-only pages when set.
    await sample(
        "mxr_denied", perm_expected, perm_actual, ctx_u,
        {"cmd": 0},
        {"s1_r": 0, "s1_w": 0, "s1_x": 1, "s1_u": 1})
    ctx_mxr = model.make_context(
        satp_mode=8, satp_asid=0x12, priv_dmode=0, priv_mxr=1)
    await sample(
        "mxr_allowed", perm_expected, perm_actual, ctx_mxr,
        {"cmd": 0},
        {"s1_r": 0, "s1_w": 0, "s1_x": 1, "s1_u": 1})
    ut_check("M-EXCP-PERM-CMD", expected=perm_expected,
             actual=perm_actual)

    # --- M-EXCP-AF-AD ---
    # AF suppresses page fault: r=0 would cause PF, but s1_af=1 yields AF.
    await sample(
        "af_suppresses_pf", af_expected, af_actual, ctx_u,
        {"cmd": 0},
        {"s1_r": 0, "s1_w": 1, "s1_x": 1, "s1_u": 1, "s1_af": 1})
    await sample(
        "af_control_pf", af_expected, af_actual, ctx_u,
        {"cmd": 0},
        {"s1_r": 0, "s1_w": 1, "s1_x": 1, "s1_u": 1, "s1_af": 0})
    await sample(
        "af_store", af_expected, af_actual, ctx_u,
        {"cmd": 1},
        {"s1_r": 1, "s1_w": 0, "s1_x": 1, "s1_u": 1, "s1_af": 1})
    # A bit missing causes update fault on load.
    await sample(
        "a_missing_ld", af_expected, af_actual, ctx_u,
        {"cmd": 0},
        {"s1_r": 1, "s1_w": 1, "s1_x": 1, "s1_u": 1,
         "s1_a": 0, "s1_d": 1})
    await sample(
        "a_present_ld", af_expected, af_actual, ctx_u,
        {"cmd": 0},
        {"s1_r": 1, "s1_w": 1, "s1_x": 1, "s1_u": 1,
         "s1_a": 1, "s1_d": 1})
    # D bit missing causes update fault on store.
    await sample(
        "d_missing_st", af_expected, af_actual, ctx_u,
        {"cmd": 1},
        {"s1_r": 1, "s1_w": 1, "s1_x": 1, "s1_u": 1,
         "s1_a": 1, "s1_d": 0})
    await sample(
        "d_present_st", af_expected, af_actual, ctx_u,
        {"cmd": 1},
        {"s1_r": 1, "s1_w": 1, "s1_x": 1, "s1_u": 1,
         "s1_a": 1, "s1_d": 1})
    ut_check("M-EXCP-AF-AD", expected=af_expected, actual=af_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-EXCP-PRIORITY")
async def test_excp_priority(uca_dtlb_load_env, ut_check):
    """Exception priority, precheck/miss masking and fastMiss definition."""
    env = uca_dtlb_load_env
    ctx_u = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=0x7,
        priv_virt=1, priv_dmode=0)
    await h.configure(env, ctx_u)
    entries = []
    current_ctx = dict(ctx_u)

    prio_expected = {}
    prio_actual = {}

    async def sample(label, ctx, req_kwargs, entry_kwargs, *, s2xlate=0,
                     fields=EXC_NONLEAF):
        nonlocal entries, current_ctx
        if ctx != current_ctx:
            await h.switch_context(env, ctx)
            current_ctx = dict(ctx)
        vaddr = 0x5000
        vpn = (vaddr >> 12) & model.mask(38)
        ppn = 0x0000_0300_0000 | (vpn & 7)
        asid = ctx["vsatp_asid"] if s2xlate == 3 else ctx["satp_asid"]
        entry = h.make_entry(
            vaddr, ppn, s2xlate=s2xlate, asid=asid,
            vmid=ctx["hgatp_vmid"], **entry_kwargs)
        req = model.make_request(
            lane=0, vaddr=vaddr, fullva=vaddr, **req_kwargs)
        rec, ev = await h.query_cycle_tracked(
            env, ctx, entries, req, ret=entry)
        assert ev["bypass_hit"] is True, f"{label}: oracle bypass miss"
        prio_expected[label] = exp_map(ev, fields)
        prio_actual[label] = exc_actual(env, rec, 0, tuple(fields))

    # Valid stage-1 PF suppresses GPF in two-stage translation.
    await sample(
        "s1_pf_over_gpf", ctx_2s, {"cmd": 0},
        {"s1_r": 0, "s1_w": 1, "s1_x": 1, "s1_u": 1,
         "s2_gpf": 1}, s2xlate=3)
    await sample(
        "gpf_without_pf", ctx_2s, {"cmd": 0},
        {"s1_r": 1, "s1_w": 1, "s1_x": 1, "s1_u": 1,
         "s2_gpf": 1}, s2xlate=3)
    # AF suppresses PF.
    await sample(
        "af_over_pf", ctx_u, {"cmd": 0},
        {"s1_r": 0, "s1_w": 1, "s1_x": 1, "s1_u": 1, "s1_af": 1})
    await sample(
        "pf_without_af", ctx_u, {"cmd": 0},
        {"s1_r": 0, "s1_w": 1, "s1_x": 1, "s1_u": 1, "s1_af": 0})
    # Fake and non-leaf entries are not reported as normal stage-1 PF.
    await sample(
        "fake_pte", ctx_u, {"cmd": 0},
        {"s1_v": 0, "s1_r": 0, "s1_w": 1, "s1_x": 1, "s1_u": 1,
         "s1_pf": 0, "s1_af": 0, "s1_a": 1, "s1_d": 1})
    await sample(
        "nonleaf_pte", ctx_u, {"cmd": 0},
        {"s1_v": 1, "s1_r": 0, "s1_w": 0, "s1_x": 0, "s1_u": 1,
         "s1_pf": 0, "s1_af": 0, "s1_a": 1, "s1_d": 1})
    ut_check("M-EXCP-PRIORITY", expected=prio_expected,
             actual=prio_actual)

    # --- M-EXCP-MASK-MISS ---
    ctx_pf = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await h.configure(env, ctx_pf)
    entries = []
    mask_expected = {}
    mask_actual = {}
    vaddr = 0x6000
    req_pf = model.make_request(
        lane=0, vaddr=vaddr, fullva=0x0000_0040_0000_0000,
        checkfullva=1, cmd=0)
    rec_pf, ev_pf = await h.query_cycle_tracked(
        env, ctx_pf, entries, req_pf, ret=None)
    assert ev_pf["excp_0_pf_ld"] == 1
    assert ev_pf["miss"] == 0 and ev_pf["fastMiss"] == 1
    mask_expected["prefault_miss"] = {
        "resp_bits_miss": ev_pf["miss"],
        "resp_bits_fastMiss": ev_pf["fastMiss"],
        "resp_bits_excp_0_pf_ld": ev_pf["excp_0_pf_ld"],
    }
    mask_actual["prefault_miss"] = {
        "resp_bits_miss": port_int(rec_pf, "io_requestor_0_resp_bits_miss"),
        "resp_bits_fastMiss": port_int(
            rec_pf, "io_requestor_0_resp_bits_fastMiss"),
        "resp_bits_excp_0_pf_ld": port_int(
            rec_pf, "io_requestor_0_resp_bits_excp_0_pf_ld"),
    }
    req_ctrl = model.make_request(
        lane=0, vaddr=vaddr, fullva=0x0000_0040_0000_0000,
        checkfullva=0, cmd=0)
    rec_ctrl, ev_ctrl = await h.query_cycle_tracked(
        env, ctx_pf, entries, req_ctrl, ret=None)
    mask_expected["no_prefault"] = {
        "resp_bits_miss": ev_ctrl["miss"],
        "resp_bits_fastMiss": ev_ctrl["fastMiss"],
        "resp_bits_excp_0_pf_ld": ev_ctrl["excp_0_pf_ld"],
    }
    mask_actual["no_prefault"] = {
        "resp_bits_miss": port_int(
            rec_ctrl, "io_requestor_0_resp_bits_miss"),
        "resp_bits_fastMiss": port_int(
            rec_ctrl, "io_requestor_0_resp_bits_fastMiss"),
        "resp_bits_excp_0_pf_ld": port_int(
            rec_ctrl, "io_requestor_0_resp_bits_excp_0_pf_ld"),
    }
    assert mask_expected["prefault_miss"]["resp_bits_miss"] == 0
    assert mask_expected["prefault_miss"]["resp_bits_fastMiss"] == 1
    assert mask_expected["no_prefault"]["resp_bits_miss"] == 1
    ut_check("M-EXCP-MASK-MISS", expected=mask_expected,
             actual=mask_actual)

    # --- M-EXCP-FASTMISS ---
    ctx_off = model.make_context(satp_mode=0, priv_dmode=0)
    fast_expected = {}
    fast_actual = {}

    async def fast_sample(label, ctx, vaddr, ret=None, write_entry=None):
        await h.configure(env, ctx)
        local_entries = []
        if write_entry is not None:
            await h.write_entry(env, ctx, local_entries, write_entry)
        req = model.make_request(
            lane=0, vaddr=vaddr, fullva=vaddr, cmd=0)
        rec, ev = await h.query_cycle_tracked(
            env, ctx, local_entries, req, ret=ret)
        fast_expected[label] = {
            "resp_bits_fastMiss": ev["fastMiss"],
            "resp_bits_miss": ev["miss"],
        }
        fast_actual[label] = {
            "resp_bits_fastMiss": port_int(
                rec, "io_requestor_0_resp_bits_fastMiss"),
            "resp_bits_miss": port_int(
                rec, "io_requestor_0_resp_bits_miss"),
        }
        return ev

    await fast_sample("xlate_off", ctx_off, 0x7100)
    ev_on = await fast_sample("both_miss", ctx_pf, 0x7200)
    assert ev_on["fastMiss"] == 1
    vaddr_bypass = 0x7300
    vpn = (vaddr_bypass >> 12) & model.mask(38)
    ppn = 0x0000_0400_0000 | (vpn & 7)
    ret_b = make_allow_entry(vaddr_bypass, ppn, ctx_pf, s2xlate=0)
    ev_bp = await fast_sample(
        "bypass_hit", ctx_pf, vaddr_bypass, ret=ret_b)
    assert ev_bp["fastMiss"] == 0
    vaddr_table = 0x7400
    vpn_t = (vaddr_table >> 12) & model.mask(38)
    ppn_t = 0x0000_0410_0000 | (vpn_t & 7)
    entry_t = make_allow_entry(vaddr_table, ppn_t, ctx_pf, s2xlate=0)
    ev_tb = await fast_sample(
        "table_hit", ctx_pf, vaddr_table, write_entry=entry_t)
    assert ev_tb["fastMiss"] == 0
    ut_check("M-EXCP-FASTMISS", expected=fast_expected,
             actual=fast_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-EXCP-INTERNAL-MISS")
async def test_excp_internal_miss(uca_dtlb_load_env, ut_check):
    """Guest-page-fault GPA refill cause and its exclusion conditions."""
    env = uca_dtlb_load_env
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=0x7,
        priv_virt=1, priv_dmode=0,
    )
    ctx_s2 = model.make_context(
        hgatp_mode=8, hgatp_vmid=0x7, priv_virt=1, priv_dmode=0,
    )

    # --- M-EXCP-GPA-MISS: two-stage table hit with gpf -> internal miss ---
    await h.configure(env, ctx_2s)
    entries = []
    vaddr = 0x0000_8000_0C00 | 0x0CC
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0081_0000 | (vpn & 7)
    entry = make_gpf_entry(vaddr, ppn, ctx_2s)
    await h.write_entry(env, ctx_2s, entries, entry)
    req = model.make_request(lane=0, vaddr=vaddr, fullva=vaddr, cmd=0)
    rec, ev = await h.query_cycle_tracked(
        env, ctx_2s, entries, req, ret=None)
    assert ev["table_hit"] is True and ev["has_gpf"] is True
    assert ev["walk_valid"] == 1 and ev["walk_getGpa"] == 1
    expected = {
        "resp_bits_miss": ev["miss"],
        "resp_bits_fastMiss": ev["fastMiss"],
    }
    expected.update(walk_exp(ev))
    actual = {
        "resp_bits_miss": port_int(rec, "io_requestor_0_resp_bits_miss"),
        "resp_bits_fastMiss": port_int(
            rec, "io_requestor_0_resp_bits_fastMiss"),
    }
    actual.update(walk_obs(rec, 0))
    ut_check("M-EXCP-GPA-MISS", expected=expected, actual=actual)

    # --- M-EXCP-GPA-EXCLUDE ---
    exclude_expected = {}
    exclude_actual = {}

    await h.configure(env, ctx_s2)
    entries = []
    vaddr_a = 0x0000_8100_0D00 | 0x0DD
    req_a = model.make_request(
        lane=0, vaddr=vaddr_a, fullva=vaddr_a, cmd=0)
    rec_a, ev_a = await h.query_cycle_tracked(
        env, ctx_s2, entries, req_a, ret=None)
    assert ev_a["s2xlate"] == 2 and ev_a["has_gpf"] is False
    exclude_expected["only_s2_miss"] = {
        "resp_bits_miss": ev_a["miss"],
        "resp_bits_fastMiss": ev_a["fastMiss"],
        **walk_exp(ev_a),
    }
    exclude_actual["only_s2_miss"] = {
        "resp_bits_miss": port_int(rec_a, "io_requestor_0_resp_bits_miss"),
        "resp_bits_fastMiss": port_int(
            rec_a, "io_requestor_0_resp_bits_fastMiss"),
        **walk_obs(rec_a, 0),
    }

    await h.configure(env, ctx_2s)
    entries = []
    vaddr_b = 0x0000_8200_0E00 | 0x0EE
    req_b = model.make_request(
        lane=0, vaddr=vaddr_b, fullva=vaddr_b, cmd=0,
        fromHwPrefetch=1)
    rec_b, ev_b = await h.query_cycle_tracked(
        env, ctx_2s, entries, req_b, ret=None)
    assert ev_b["s2xlate"] == 3 and ev_b["has_gpf"] is False
    exclude_expected["prefetch_miss"] = {
        "resp_bits_miss": ev_b["miss"],
        "resp_bits_fastMiss": ev_b["fastMiss"],
        **walk_exp(ev_b),
    }
    exclude_actual["prefetch_miss"] = {
        "resp_bits_miss": port_int(rec_b, "io_requestor_0_resp_bits_miss"),
        "resp_bits_fastMiss": port_int(
            rec_b, "io_requestor_0_resp_bits_fastMiss"),
        **walk_obs(rec_b, 0),
    }

    await h.configure(env, ctx_2s)
    entries = []
    vaddr_c = 0x0000_8300_0F00 | 0x0FF
    vpn_c = (vaddr_c >> 12) & model.mask(38)
    ppn_c = 0x0000_0083_0000 | (vpn_c & 7)
    entry_c = make_gpf_entry(vaddr_c, ppn_c, ctx_2s)
    await h.write_entry(env, ctx_2s, entries, entry_c)
    req_c = model.make_request(
        lane=0, vaddr=vaddr_c, fullva=vaddr_c, cmd=0,
        fromHwPrefetch=1)
    rec_c, ev_c = await h.query_cycle_tracked(
        env, ctx_2s, entries, req_c, ret=None)
    assert ev_c["table_hit"] is True and ev_c["has_gpf"] is True
    exclude_expected["prefetch_gpf"] = {
        "resp_bits_miss": ev_c["miss"],
        "resp_bits_fastMiss": ev_c["fastMiss"],
        **walk_exp(ev_c),
    }
    exclude_actual["prefetch_gpf"] = {
        "resp_bits_miss": port_int(rec_c, "io_requestor_0_resp_bits_miss"),
        "resp_bits_fastMiss": port_int(
            rec_c, "io_requestor_0_resp_bits_fastMiss"),
        **walk_obs(rec_c, 0),
    }

    # (c2) only-stage-2 table hit with guest page fault: additional cause
    # excluded because s2xlate == 2; the table hit still returns no miss.
    await h.configure(env, ctx_s2)
    entries = []
    vaddr_g = 0x0000_8500_1100 | 0x012
    vpn_g = (vaddr_g >> 12) & model.mask(38)
    ppn_g = 0x0000_0085_0000 | (vpn_g & 7)
    entry_g = make_gpf_entry(vaddr_g, ppn_g, ctx_s2, s2xlate=2)
    await h.write_entry(env, ctx_s2, entries, entry_g)
    req_g = model.make_request(
        lane=0, vaddr=vaddr_g, fullva=vaddr_g, cmd=0)
    rec_g, ev_g = await h.query_cycle_tracked(
        env, ctx_s2, entries, req_g, ret=None)
    assert ev_g["has_gpf"] is True and ev_g["s2xlate"] == 2
    exclude_expected["only_s2_gpf"] = {
        "resp_bits_miss": ev_g["miss"],
        "resp_bits_fastMiss": ev_g["fastMiss"],
        **walk_exp(ev_g),
    }
    exclude_actual["only_s2_gpf"] = {
        "resp_bits_miss": port_int(rec_g, "io_requestor_0_resp_bits_miss"),
        "resp_bits_fastMiss": port_int(
            rec_g, "io_requestor_0_resp_bits_fastMiss"),
        **walk_obs(rec_g, 0),
    }

    await h.configure(env, ctx_2s)
    entries = []
    vaddr_d = 0x0000_8400_1000 | 0x011
    vpn_d = (vaddr_d >> 12) & model.mask(38)
    ppn_d = 0x0000_0084_0000 | (vpn_d & 7)
    entry_d = make_gpf_entry(vaddr_d, ppn_d, ctx_2s)
    req_d = model.make_request(
        lane=0, vaddr=vaddr_d, fullva=vaddr_d, cmd=0)
    rec_d, ev_d = await h.query_cycle_tracked(
        env, ctx_2s, entries, req_d, ret=entry_d)
    assert ev_d["bypass_hit"] is True and ev_d["has_gpf"] is True
    exclude_expected["bypass_gpf"] = {
        "resp_bits_miss": ev_d["miss"],
        "resp_bits_fastMiss": ev_d["fastMiss"],
        **walk_exp(ev_d),
    }
    exclude_actual["bypass_gpf"] = {
        "resp_bits_miss": port_int(rec_d, "io_requestor_0_resp_bits_miss"),
        "resp_bits_fastMiss": port_int(
            rec_d, "io_requestor_0_resp_bits_fastMiss"),
        **walk_obs(rec_d, 0),
    }

    ut_check(
        "M-EXCP-GPA-EXCLUDE",
        expected=exclude_expected,
        actual=exclude_actual,
    )
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-EXCP-LANES")
async def test_excp_lanes(uca_dtlb_load_env, ut_check):
    """Per-lane publicly exported exception fields across read/write faults."""
    env = uca_dtlb_load_env
    ctx_u = model.make_context(
        satp_mode=8, satp_asid=0x12, priv_dmode=0)
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=0x7,
        priv_virt=1, priv_dmode=0,
    )
    await h.configure(env, ctx_u)
    entries = []

    vaddr = 0x0000_9000_1100 | 0x012
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0091_0000 | (vpn & 7)

    fields_l0 = (
        "resp_bits_excp_0_gpf_ld",
        "resp_bits_excp_0_gpf_st",
        "resp_bits_excp_0_pf_ld",
        "resp_bits_excp_0_pf_st",
        "resp_bits_excp_0_af_ld",
        "resp_bits_excp_0_af_st",
        "resp_bits_excp_0_isHyper",
    )
    fields_l12 = (
        "resp_bits_excp_0_gpf_ld",
        "resp_bits_excp_0_pf_ld",
        "resp_bits_excp_0_af_ld",
        "resp_bits_excp_0_isHyper",
    )
    fields_l3 = (
        "resp_bits_excp_0_gpf_ld",
        "resp_bits_excp_0_pf_ld",
        "resp_bits_excp_0_af_ld",
    )

    def exc_map(ev):
        return {
            "resp_bits_excp_0_gpf_ld": ev["excp_0_gpf_ld"],
            "resp_bits_excp_0_gpf_st": ev["excp_0_gpf_st"],
            "resp_bits_excp_0_pf_ld": ev["excp_0_pf_ld"],
            "resp_bits_excp_0_pf_st": ev["excp_0_pf_st"],
            "resp_bits_excp_0_af_ld": ev["excp_0_af_ld"],
            "resp_bits_excp_0_af_st": ev["excp_0_af_st"],
            "resp_bits_excp_0_isHyper": ev["isHyper"],
        }

    def sample_expected(ev, fields):
        full = exc_map(ev)
        return {k: full[k] for k in fields}

    expected_l0 = {}
    actual_l0 = {}
    expected_l12 = {1: {}, 2: {}}
    actual_l12 = {1: {}, 2: {}}
    expected_l3 = {}
    actual_l3 = {}

    def record_sample(name, rec, evs):
        expected_l0[name] = sample_expected(evs[0], fields_l0)
        actual_l0[name] = exc_actual(env, rec, 0, fields_l0)
        expected_l3[name] = sample_expected(evs[3], fields_l3)
        actual_l3[name] = exc_actual(env, rec, 3, fields_l3)
        for lane in (1, 2):
            expected_l12[lane][name] = sample_expected(evs[lane], fields_l12)
            actual_l12[lane][name] = exc_actual(env, rec, lane, fields_l12)

    async def run_all_lanes(ctx, req_cmd, ret, entries_state):
        reqs = [
            model.make_request(
                lane=lane, vaddr=vaddr, fullva=vaddr, cmd=req_cmd)
            for lane in h.LANES
        ]
        evs = [
            model.evaluate(ctx, r, entries=entries_state, ret=ret)
            for r in reqs
        ]
        rec = await h.drive_cycle(env, requests=reqs, ret=ret)
        for lane, req in enumerate(reqs):
            h.sample_observation(
                env, ctx, req, evs[lane], rec, ret=ret,
                entries=entries_state)
        if ret is not None and model.write_gate_open(ctx, ret=ret):
            stored = dict(ret)
            stored["valid"] = 1
            entries_state.append(stored)
        return rec, evs

    entry_pf_ld = h.make_entry(
        vaddr, ppn, s2xlate=0, asid=0x12, s1_r=0, s1_w=1, s1_x=1,
        s1_u=1, s1_a=1, s1_d=1, s1_v=1)
    entry_pf_st = h.make_entry(
        vaddr, ppn, s2xlate=0, asid=0x12, s1_r=1, s1_w=0, s1_x=1,
        s1_u=1, s1_a=1, s1_d=1, s1_v=1)
    entry_af = h.make_entry(
        vaddr, ppn, s2xlate=0, asid=0x12, s1_r=1, s1_w=1, s1_x=1,
        s1_u=1, s1_a=1, s1_d=1, s1_v=1, s1_af=1)

    rec, evs = await run_all_lanes(ctx_u, 0, entry_pf_ld, entries)
    record_sample("pf_ld", rec, evs)
    rec, evs = await run_all_lanes(ctx_u, 1, entry_pf_st, entries)
    record_sample("pf_st", rec, evs)
    rec, evs = await run_all_lanes(ctx_u, 0, entry_af, entries)
    record_sample("af_ld", rec, evs)
    rec, evs = await run_all_lanes(ctx_u, 1, entry_af, entries)
    record_sample("af_st", rec, evs)

    await h.switch_context(env, ctx_2s)
    entries = []
    entry_gpf = make_gpf_entry(vaddr, ppn, ctx_2s, s2xlate=3)
    rec, evs = await run_all_lanes(ctx_2s, 0, entry_gpf, entries)
    record_sample("gpf_ld", rec, evs)
    rec, evs = await run_all_lanes(ctx_2s, 1, entry_gpf, entries)
    record_sample("gpf_st", rec, evs)

    ut_check("M-EXCP-LANE0-PUBLIC", expected=expected_l0,
             actual=actual_l0)
    ut_check(
        "M-EXCP-LANE12-PUBLIC",
        expected={"lane1": expected_l12[1], "lane2": expected_l12[2]},
        actual={"lane1": actual_l12[1], "lane2": actual_l12[2]},
    )
    ut_check("M-EXCP-LANE3-PUBLIC", expected=expected_l3,
             actual=actual_l3)
    await env.finish(observe_cycles=1)
