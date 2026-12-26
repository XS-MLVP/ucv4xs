"""Constrained-random scenario tests for TLB_1 on the real DUT.

Each test derives its samples from the task seed, drives legal Query / Return
sequences through the public ``TLB1Env`` API and compares the response cycle
against the independent oracle in ``suites.memblock.mmu.testbenches.dtlb_load.model`` (or a fixed contract
rule where the model has no dedicated helper).
"""

from __future__ import annotations

from random import Random

import pytest

from suites.memblock.mmu.testbenches.dtlb_load import model
from suites.memblock.mmu.testbenches.dtlb_load.tests import tlb_helpers as h

HIT_FIELDS = {
    "resp_bits_paddr_0": "paddr_0",
    "resp_bits_pbmt_0": "pbmt_0",
    "resp_bits_miss": "miss",
    "resp_bits_fastMiss": "fastMiss",
}
MISS_FIELDS = {"resp_bits_miss": "miss", "resp_bits_fastMiss": "fastMiss"}
ADDR_FIELDS = {
    "resp_bits_paddr_0": "paddr_0",
    "resp_bits_pbmt_0": "pbmt_0",
}
GPADDR_FIELDS = {
    "resp_bits_gpaddr_0": "gpaddr_0",
    "resp_bits_miss": "miss",
}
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
WALK_FIELDS = {
    "valid": "walk_valid",
    "vpn": "walk_vpn",
    "s2xlate": "walk_s2xlate",
    "getGpa": "walk_getGpa",
    "fromHwPrefetch": "walk_fromHwPrefetch",
    "retry": "retry",
}

LANE3_FIELDS = {
    "resp_bits_paddr_0": "paddr_0",
    "resp_bits_pbmt_0": "pbmt_0",
    "resp_bits_miss": "miss",
}


def exp_fields(ev, field_map):
    return {key: ev[ev_key] for key, ev_key in field_map.items()}


def actual_fields(env, record, lane, field_map):
    return h.response_map(env, record, lane, tuple(field_map))


def walk_obs(record, lane, keys):
    out = {}
    for key in keys:
        if key == "valid":
            out[key] = record.outputs[f"io_ptw_req_{lane}_valid"].as_int()
        elif key == "vpn":
            out[key] = record.outputs[f"io_ptw_req_{lane}_bits_vpn"].as_int()
        elif key == "s2xlate":
            out[key] = record.outputs[
                f"io_ptw_req_{lane}_bits_s2xlate"].as_int()
        elif key == "getGpa":
            out[key] = record.outputs[
                f"io_ptw_req_{lane}_bits_getGpa"].as_int()
        elif key == "fromHwPrefetch":
            out[key] = record.outputs[
                f"io_ptw_req_{lane}_bits_fromHwPrefetch"].as_int()
        elif key == "retry":
            out[key] = record.outputs[f"io_tlbreplay_{lane}"].as_int()
        else:
            raise KeyError(key)
    return out


def walk_exp(ev, keys):
    return {key: ev[WALK_FIELDS[key]] for key in keys}


def rand_vaddr(rng):
    vpn = rng.getrandbits(38)
    return (vpn << 12) | rng.getrandbits(12)


def random_ctx_for_s2(rng, s2xlate, *, priv=0):
    if s2xlate == 0:
        return model.make_context(
            satp_mode=rng.choice((8, 9)),
            satp_asid=rng.getrandbits(16), priv_dmode=priv)
    if s2xlate == 1:
        return model.make_context(
            vsatp_mode=rng.choice((8, 9)),
            vsatp_asid=rng.getrandbits(16), priv_virt=1, priv_dmode=priv)
    if s2xlate == 2:
        return model.make_context(
            hgatp_mode=rng.choice((8, 9)),
            hgatp_vmid=rng.getrandbits(14), priv_virt=1, priv_dmode=priv)
    return model.make_context(
        vsatp_mode=rng.choice((8, 9)), vsatp_asid=rng.getrandbits(16),
        hgatp_mode=rng.choice((8, 9)), hgatp_vmid=rng.getrandbits(14),
        priv_virt=1, priv_dmode=priv)


def entry_for_s2(rng, vaddr, ppn, s2xlate, ctx, **overrides):
    asid = ctx["vsatp_asid"] if s2xlate in (1, 3) else ctx["satp_asid"]
    vmid = ctx["hgatp_vmid"] if s2xlate in (2, 3) else 0
    kw = dict(
        s2xlate=s2xlate, asid=asid, vmid=vmid,
        s1_pbmt=rng.randrange(4), s2_pbmt=rng.randrange(4), g=0,
    )
    kw.update(overrides)
    return h.make_entry(vaddr, ppn, **kw)


def make_gpf_entry(vaddr, ppn, ctx):
    return h.make_entry(
        vaddr, ppn, s2xlate=3, asid=ctx["vsatp_asid"],
        vmid=ctx["hgatp_vmid"],
        s1_r=1, s1_w=1, s1_x=1, s1_u=1, s1_a=1, s1_d=1,
        s1_v=1, s1_pf=0, s1_af=0,
        s2_r=1, s2_w=1, s2_x=1, s2_a=1, s2_d=1,
        s2_gpf=1, s2_gaf=0)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-ADDR-TABLE")
async def test_random_addr_table(uca_dtlb_load_env, ut_check, request):
    """Random page tags/ASIDs/PPN/PBMT/offsets for table hit and mismatch."""
    env = uca_dtlb_load_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    asid = rng.getrandbits(16)
    ctx = model.make_context(satp_mode=8, satp_asid=asid, priv_dmode=0)
    await h.configure(env, ctx)
    entries = []
    pages = []
    seen = set()
    while len(pages) < 5:
        va = rand_vaddr(rng)
        vpn = (va >> 12) & model.mask(38)
        if vpn in seen:
            continue
        seen.add(vpn)
        pages.append(va)
    for va in pages:
        ppn = rng.getrandbits(36)
        entry = h.make_entry(
            va, ppn, s2xlate=0, asid=asid,
            s1_pbmt=rng.randrange(4), g=rng.choice((0, 0, 1)))
        await h.write_entry(env, ctx, entries, entry)
        await h.drive_cycle(env)
    hit_exp, hit_act = {}, {}
    for i, va in enumerate(pages):
        va_q = (va & ~0xFFF) | rng.getrandbits(12)
        req = model.make_request(lane=0, vaddr=va_q, fullva=va_q, cmd=0)
        rec, ev = await h.query_cycle_tracked(env, ctx, entries, req)
        assert ev["table_hit"] is True, f"oracle table miss sample {i}"
        hit_exp[f"hit{i}"] = exp_fields(ev, HIT_FIELDS)
        hit_act[f"hit{i}"] = actual_fields(env, rec, 0, HIT_FIELDS)
    miss_exp, miss_act = {}, {}
    for j in range(5):
        while True:
            va_m = rand_vaddr(rng)
            if ((va_m >> 12) & model.mask(38)) not in seen:
                break
        req = model.make_request(lane=0, vaddr=va_m, fullva=va_m, cmd=0)
        rec, ev = await h.query_cycle_tracked(env, ctx, entries, req)
        assert ev["table_hit"] is False
        miss_exp[f"miss{j}"] = exp_fields(ev, MISS_FIELDS)
        miss_act[f"miss{j}"] = actual_fields(env, rec, 0, MISS_FIELDS)
    ut_check("M-ADDR-TABLE-HIT", expected=hit_exp, actual=hit_act)
    ut_check("M-ADDR-TAG-MISMATCH", expected=miss_exp, actual=miss_act)
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-ADDR-BYPASS")
async def test_random_addr_bypass(uca_dtlb_load_env, ut_check, request):
    """Random same-cycle bypass match, mismatch fields and table priority."""
    env = uca_dtlb_load_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    empty_exp, empty_act = {}, {}
    prio_exp, prio_act = {}, {}
    miss_exp, miss_act = {}, {}
    for idx in range(12):
        s2 = rng.randrange(4)
        ctx = random_ctx_for_s2(rng, s2, priv=rng.choice((0, 1)))
        await h.configure(env, ctx)
        entries = []
        va = rand_vaddr(rng)
        ppn = rng.getrandbits(36)
        ret = entry_for_s2(rng, va, ppn, s2, ctx)
        req = model.make_request(lane=0, vaddr=va, fullva=va, cmd=0)
        mode = rng.choice(("match", "match", "type", "asid", "tag"))
        if mode == "match":
            rec, ev = await h.query_cycle_tracked(
                env, ctx, entries, req, ret=ret)
            assert ev["bypass_hit"] is True, f"sample {idx}"
            empty_exp[f"bp{idx}"] = exp_fields(ev, HIT_FIELDS)
            empty_act[f"bp{idx}"] = actual_fields(env, rec, 0, HIT_FIELDS)
        else:
            if mode == "type":
                ret["s2xlate"] = (ret["s2xlate"] + 1) % 4
            elif mode == "asid":
                if s2 == 2:
                    ret["s2_vmid"] ^= 1
                else:
                    ret["s1_asid"] ^= 1
            else:
                if s2 == 2:
                    ret["s2_tag"] ^= (1 << 30)
                else:
                    ret["s1_tag"] ^= (1 << 30)
            rec, ev = await h.query_cycle_tracked(
                env, ctx, entries, req, ret=ret)
            assert ev["bypass_hit"] is False, f"sample {idx} mode {mode}"
            miss_exp[f"mm{idx}"] = exp_fields(ev, MISS_FIELDS)
            miss_act[f"mm{idx}"] = actual_fields(env, rec, 0, MISS_FIELDS)
    for idx in range(3):
        s2 = rng.randrange(4)
        ctx = random_ctx_for_s2(rng, s2, priv=rng.choice((0, 1)))
        await h.configure(env, ctx)
        entries = []
        va = rand_vaddr(rng)
        ppn_a = rng.getrandbits(36)
        ppn_b = rng.getrandbits(36)
        if ppn_b == ppn_a:
            ppn_b ^= 1
        table_entry = entry_for_s2(rng, va, ppn_a, s2, ctx)
        await h.write_entry(env, ctx, entries, table_entry)
        await h.drive_cycle(env)
        ret_b = entry_for_s2(rng, va, ppn_b, s2, ctx)
        req = model.make_request(lane=0, vaddr=va, fullva=va, cmd=0)
        rec, ev = await h.query_cycle_tracked(
            env, ctx, entries, req, ret=ret_b)
        assert ev["bypass_hit"] is True and ev["table_hit"] is True
        prio_exp[f"pr{idx}"] = exp_fields(ev, HIT_FIELDS)
        prio_act[f"pr{idx}"] = actual_fields(env, rec, 0, HIT_FIELDS)
    ut_check("M-ADDR-BYPASS-EMPTY", expected=empty_exp, actual=empty_act)
    ut_check("M-ADDR-BYPASS-MISMATCH", expected=miss_exp, actual=miss_act)
    ut_check("M-ADDR-BYPASS-PRIORITY", expected=prio_exp, actual=prio_act)
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-ADDR-MODE")
async def test_random_addr_mode(uca_dtlb_load_env, ut_check, request):
    """Random translation paths, privilege, PBMT and translation-off rules."""
    env = uca_dtlb_load_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    path_exp, path_act = {}, {}
    pbmt_exp, pbmt_act = {}, {}
    off_exp, off_act = {}, {}
    for idx in range(15):
        off_mode = rng.random() < 0.25
        priv = rng.choice((0, 1))
        if off_mode:
            ctx = model.make_context(satp_mode=0, priv_dmode=priv)
            s2 = 0
        else:
            s2 = rng.randrange(4)
            ctx = random_ctx_for_s2(rng, s2, priv=priv)
        await h.configure(env, ctx)
        entries = []
        va = rand_vaddr(rng)
        ppn = rng.getrandbits(36)
        ret = entry_for_s2(rng, va, ppn, s2, ctx)
        no_translate = rng.choice((0, 0, 0, 1))
        pmp = rng.getrandbits(48)
        req = model.make_request(
            lane=0, vaddr=va, fullva=va, cmd=0,
            no_translate=no_translate, pmp_addr=pmp)
        rec, ev = await h.query_cycle_tracked(
            env, ctx, entries, req, ret=ret)
        assert ev["bypass_hit"] is True, f"sample {idx}"
        if off_mode or no_translate:
            off_exp[f"off{idx}"] = exp_fields(ev, ADDR_FIELDS)
            off_act[f"off{idx}"] = actual_fields(env, rec, 0, ADDR_FIELDS)
        else:
            path_exp[f"path{idx}"] = exp_fields(ev, HIT_FIELDS)
            path_act[f"path{idx}"] = actual_fields(env, rec, 0, HIT_FIELDS)
            pbmt_exp[f"pbmt{idx}"] = {"resp_bits_pbmt_0": ev["pbmt_0"]}
            pbmt_act[f"pbmt{idx}"] = actual_fields(
                env, rec, 0, {"resp_bits_pbmt_0": "pbmt_0"})
    ut_check("M-ADDR-MODE-PATH", expected=path_exp, actual=path_act)
    ut_check("M-ADDR-PBMT", expected=pbmt_exp, actual=pbmt_act)
    ut_check("M-ADDR-XLATE-OFF", expected=off_exp, actual=off_act)
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-ADDR-CROSSPAGE")
async def test_random_addr_crosspage(uca_dtlb_load_env, ut_check, request):
    """Random cross-page guest-address base and pointer-mask encodings."""
    env = uca_dtlb_load_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    gpa_exp, gpa_act = {}, {}
    for idx in range(10):
        ctx = model.make_context(
            hgatp_mode=rng.choice((8, 9)),
            hgatp_vmid=rng.getrandbits(14), priv_virt=1,
            priv_dmode=rng.choice((0, 1)))
        await h.configure(env, ctx)
        entries = []
        va = rand_vaddr(rng)
        fva = rng.getrandbits(64)
        if rng.random() < 0.3:
            fva = (fva & ~(1 << 12)) | (va & (1 << 12))
        cmd = rng.choice((0, 1, 2, 3, 6))
        ppn = rng.getrandbits(36)
        ret = entry_for_s2(rng, va, ppn, 2, ctx)
        req = model.make_request(lane=0, vaddr=va, fullva=fva, cmd=cmd)
        rec, ev = await h.query_cycle_tracked(
            env, ctx, entries, req, ret=ret)
        assert ev["bypass_hit"] is True, f"sample {idx}"
        if (cmd & 0x3) == 2 or ((fva >> 12) & 1) != ((va >> 12) & 1):
            exp_gpaddr = va & model.mask(50)
        else:
            exp_gpaddr = fva & model.mask(64)
        gpa_exp[f"gpa{idx}"] = {
            "resp_bits_gpaddr_0": exp_gpaddr,
            "resp_bits_miss": ev["miss"],
        }
        gpa_act[f"gpa{idx}"] = actual_fields(env, rec, 0, GPADDR_FIELDS)
    ut_check("M-ADDR-GPA-BASE", expected=gpa_exp, actual=gpa_act)

    mask_exp, mask_act = {}, {}
    for idx in range(8):
        menvcfg = rng.choice((0, 2, 3))
        satp_mode = rng.choice((0, 8, 9))
        hlvx = rng.choice((0, 1))
        ctx = model.make_context(
            satp_mode=satp_mode, satp_asid=rng.getrandbits(16),
            priv_dmode=1, pmm_menvcfg=menvcfg)
        await h.configure(env, ctx)
        entries = []
        va = rng.getrandbits(48)
        fva = rng.getrandbits(64)
        req = model.make_request(
            lane=0, vaddr=va, fullva=fva, cmd=0, hlvx=hlvx)
        rec, ev = await h.query_cycle_tracked(env, ctx, entries, req)
        mask_exp[f"mask{idx}"] = {"resp_bits_fullva": ev["fullva"]}
        mask_act[f"mask{idx}"] = actual_fields(
            env, rec, 0, {"resp_bits_fullva": "fullva"})
    ut_check("M-ADDR-MASK", expected=mask_exp, actual=mask_act)
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-ADDR-LANE3")
async def test_random_addr_lane3(uca_dtlb_load_env, ut_check, request):
    """Random lane-3 reduced-channel address and PBMT results."""
    env = uca_dtlb_load_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    asid = rng.getrandbits(16)
    ctx = model.make_context(satp_mode=8, satp_asid=asid, priv_dmode=0)
    await h.configure(env, ctx)
    entries = []
    exp, act = {}, {}
    for idx in range(6):
        va = rand_vaddr(rng)
        ppn = rng.getrandbits(36)
        pbmt = rng.randrange(4)
        entry = h.make_entry(
            va, ppn, s2xlate=0, asid=asid, s1_pbmt=pbmt)
        req = model.make_request(lane=3, vaddr=va, fullva=va, cmd=0)
        if idx % 2 == 0:
            rec, ev = await h.query_cycle_tracked(
                env, ctx, entries, req, ret=entry)
            assert ev["bypass_hit"] is True
        else:
            await h.write_entry(env, ctx, entries, entry)
            await h.drive_cycle(env)
            rec, ev = await h.query_cycle_tracked(env, ctx, entries, req)
            assert ev["table_hit"] is True
        exp[f"l3_{idx}"] = exp_fields(ev, LANE3_FIELDS)
        act[f"l3_{idx}"] = actual_fields(env, rec, 3, LANE3_FIELDS)
    ut_check("M-ADDR-LANE3-REDUCED", expected=exp, actual=act)
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-EXCP-PRECHECK")
async def test_random_excp_precheck(uca_dtlb_load_env, ut_check, request):
    """Random near-boundary fullva values across precheck modes and switch."""
    env = uca_dtlb_load_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    pf_exp, pf_act = {}, {}
    gpf_exp, gpf_act = {}, {}
    af_exp, af_act = {}, {}
    nocheck_exp, nocheck_act = {}, {}
    current = None
    for idx in range(16):
        kind = rng.choice(("normal", "only_s2", "untranslated"))
        if kind == "normal":
            mode = rng.choice((8, 9))
            ctx = model.make_context(
                satp_mode=mode, satp_asid=rng.getrandbits(16),
                priv_dmode=0)
            boundary = 39 if mode == 8 else 48
        elif kind == "only_s2":
            mode = rng.choice((8, 9))
            ctx = model.make_context(
                hgatp_mode=mode, hgatp_vmid=rng.getrandbits(14),
                priv_virt=1, priv_dmode=0)
            boundary = 41 if mode == 8 else 50
        else:
            ctx = model.make_context(satp_mode=0, priv_dmode=0)
            boundary = 48
        if current != ctx:
            if current is None:
                await h.configure(env, ctx)
            else:
                await h.switch_context(env, ctx)
            current = dict(ctx)
        checkfullva = rng.choice((0, 1))
        if rng.random() < 0.6:
            sign = rng.choice((0, 1))
            fullva = rng.getrandbits(boundary)
            if sign:
                fullva |= model.mask(64) ^ model.mask(boundary)
            if rng.random() < 0.5:
                fullva ^= (1 << boundary)
        else:
            fullva = rng.getrandbits(64)
        va = rand_vaddr(rng)
        req = model.make_request(
            lane=0, vaddr=va, fullva=fullva, checkfullva=checkfullva,
            cmd=rng.choice((0, 1)))
        rec, ev = await h.query_cycle_tracked(env, ctx, [], req)
        exp = exp_fields(ev, EXC6)
        act = actual_fields(env, rec, 0, EXC6)
        label = f"s{idx}"
        if not checkfullva:
            nocheck_exp[label] = exp
            nocheck_act[label] = act
        elif kind == "normal":
            pf_exp[label] = exp
            pf_act[label] = act
        elif kind == "only_s2":
            gpf_exp[label] = exp
            gpf_act[label] = act
        else:
            af_exp[label] = exp
            af_act[label] = act
    ut_check("M-EXCP-PF-BOUND", expected=pf_exp, actual=pf_act)
    ut_check("M-EXCP-GPF-BOUND", expected=gpf_exp, actual=gpf_act)
    ut_check("M-EXCP-AF-BOUND", expected=af_exp, actual=af_act)
    ut_check("M-EXCP-NOCHECK", expected=nocheck_exp, actual=nocheck_act)
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-EXCP-PERM")
async def test_random_excp_perm(uca_dtlb_load_env, ut_check, request):
    """Random permissions, command, privilege, SUM/MXR/HLVX and A/D bits."""
    env = uca_dtlb_load_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    perm_exp, perm_act = {}, {}
    af_exp, af_act = {}, {}
    entries = []
    current = None
    for idx in range(24):
        ctx = model.make_context(
            satp_mode=rng.choice((8, 9)),
            satp_asid=rng.getrandbits(16),
            priv_dmode=rng.choice((0, 1)),
            priv_sum=rng.choice((0, 1)),
            priv_mxr=rng.choice((0, 1)))
        if current != ctx:
            if current is None:
                await h.configure(env, ctx)
            else:
                await h.switch_context(env, ctx)
            current = dict(ctx)
        va = rand_vaddr(rng)
        ppn = rng.getrandbits(36)
        cmd = rng.choice((0, 1, 2, 5))
        hlvx = rng.choice((0, 1))
        s1_af = 1 if idx % 3 == 0 else 0
        entry = h.make_entry(
            va, ppn, s2xlate=0, asid=ctx["satp_asid"],
            s1_r=rng.choice((0, 1)), s1_w=rng.choice((0, 1)),
            s1_x=rng.choice((0, 1)), s1_u=rng.choice((0, 1)),
            s1_a=rng.choice((0, 1)), s1_d=rng.choice((0, 1)),
            s1_v=1, s1_pf=0, s1_af=s1_af, g=0)
        req = model.make_request(
            lane=0, vaddr=va, fullva=va, cmd=cmd, hlvx=hlvx)
        rec, ev = await h.query_cycle_tracked(
            env, ctx, entries, req, ret=entry)
        assert ev["bypass_hit"] is True, f"sample {idx}"
        exp = exp_fields(ev, EXC6)
        act = actual_fields(env, rec, 0, EXC6)
        if ev["excp_0_af_ld"] or ev["excp_0_af_st"]:
            af_exp[f"s{idx}"] = exp
            af_act[f"s{idx}"] = act
        else:
            perm_exp[f"s{idx}"] = exp
            perm_act[f"s{idx}"] = act
    ut_check("M-EXCP-PERM-CMD", expected=perm_exp, actual=perm_act)
    ut_check("M-EXCP-AF-AD", expected=af_exp, actual=af_act)
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-EXCP-PRIORITY")
async def test_random_excp_priority(uca_dtlb_load_env, ut_check, request):
    """Random exception priority, precheck/miss masking and fastMiss."""
    env = uca_dtlb_load_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    prio_exp, prio_act = {}, {}
    entries = []
    current = None
    for idx in range(12):
        two_stage = rng.choice((0, 1))
        if two_stage:
            ctx = model.make_context(
                vsatp_mode=rng.choice((8, 9)),
                vsatp_asid=rng.getrandbits(16),
                hgatp_mode=rng.choice((8, 9)),
                hgatp_vmid=rng.getrandbits(14),
                priv_virt=1, priv_dmode=0)
            s2 = 3
        else:
            ctx = model.make_context(
                satp_mode=rng.choice((8, 9)),
                satp_asid=rng.getrandbits(16), priv_dmode=0)
            s2 = 0
        if current != ctx:
            if current is None:
                await h.configure(env, ctx)
            else:
                await h.switch_context(env, ctx)
            current = dict(ctx)
        va = rand_vaddr(rng)
        ppn = rng.getrandbits(36)
        cmd = rng.choice((0, 1, 2))
        entry = h.make_entry(
            va, ppn, s2xlate=s2,
            asid=ctx["vsatp_asid"] if s2 == 3 else ctx["satp_asid"],
            vmid=ctx["hgatp_vmid"] if s2 == 3 else 0,
            s1_r=rng.choice((0, 1)), s1_w=rng.choice((0, 1)),
            s1_x=rng.choice((0, 1)), s1_u=1,
            s1_a=rng.choice((0, 1)), s1_d=rng.choice((0, 1)),
            s1_v=rng.choice((0, 1, 1)), s1_pf=rng.choice((0, 1)),
            s1_af=rng.choice((0, 1)), g=0,
            s2_gpf=rng.choice((0, 1)))
        req = model.make_request(lane=0, vaddr=va, fullva=va, cmd=cmd)
        rec, ev = await h.query_cycle_tracked(
            env, ctx, entries, req, ret=entry)
        assert ev["bypass_hit"] is True, f"sample {idx}"
        prio_exp[f"p{idx}"] = exp_fields(ev, EXC_NONLEAF)
        prio_act[f"p{idx}"] = actual_fields(
            env, rec, 0, EXC_NONLEAF)
    ut_check("M-EXCP-PRIORITY", expected=prio_exp, actual=prio_act)

    mask_exp, mask_act = {}, {}
    for idx in range(4):
        mode = rng.choice((8, 9))
        ctx = model.make_context(
            satp_mode=mode, satp_asid=rng.getrandbits(16),
            priv_dmode=0)
        await h.configure(env, ctx)
        va = rand_vaddr(rng)
        fullva = rng.getrandbits(64) | (1 << (39 if mode == 8 else 48))
        for tag, check in (("pre", 1), ("ctrl", 0)):
            req = model.make_request(
                lane=0, vaddr=va, fullva=fullva, checkfullva=check,
                cmd=0)
            rec, ev = await h.query_cycle_tracked(env, ctx, [], req)
            key = f"{tag}{idx}"
            mask_exp[key] = {
                "resp_bits_miss": ev["miss"],
                "resp_bits_fastMiss": ev["fastMiss"],
                "resp_bits_excp_0_pf_ld": ev["excp_0_pf_ld"],
            }
            mask_act[key] = {
                "resp_bits_miss": rec.outputs[
                    "io_requestor_0_resp_bits_miss"].as_int(),
                "resp_bits_fastMiss": rec.outputs[
                    "io_requestor_0_resp_bits_fastMiss"].as_int(),
                "resp_bits_excp_0_pf_ld": rec.outputs[
                    "io_requestor_0_resp_bits_excp_0_pf_ld"].as_int(),
            }
    ut_check("M-EXCP-MASK-MISS", expected=mask_exp, actual=mask_act)

    fast_exp, fast_act = {}, {}
    for idx in range(6):
        translate_on = rng.choice((0, 1))
        if translate_on:
            ctx = model.make_context(
                satp_mode=rng.choice((8, 9)),
                satp_asid=rng.getrandbits(16), priv_dmode=0)
        else:
            ctx = model.make_context(satp_mode=0, priv_dmode=0)
        await h.configure(env, ctx)
        va = rand_vaddr(rng)
        ppn = rng.getrandbits(36)
        hit = rng.choice((0, 1))
        ret = None
        if hit:
            ret = entry_for_s2(rng, va, ppn, 0, ctx)
        req = model.make_request(lane=0, vaddr=va, fullva=va, cmd=0)
        rec, ev = await h.query_cycle_tracked(
            env, ctx, [], req, ret=ret)
        fast_exp[f"f{idx}"] = {
            "resp_bits_fastMiss": ev["fastMiss"],
            "resp_bits_miss": ev["miss"],
        }
        fast_act[f"f{idx}"] = {
            "resp_bits_fastMiss": rec.outputs[
                "io_requestor_0_resp_bits_fastMiss"].as_int(),
            "resp_bits_miss": rec.outputs[
                "io_requestor_0_resp_bits_miss"].as_int(),
        }
    ut_check("M-EXCP-FASTMISS", expected=fast_exp, actual=fast_act)
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-EXCP-LANES")
async def test_random_excp_lanes(uca_dtlb_load_env, ut_check, request):
    """Random fault type and lane over the per-lane public exception fields."""
    env = uca_dtlb_load_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    fields_l0 = (
        "resp_bits_excp_0_gpf_ld", "resp_bits_excp_0_gpf_st",
        "resp_bits_excp_0_pf_ld", "resp_bits_excp_0_pf_st",
        "resp_bits_excp_0_af_ld", "resp_bits_excp_0_af_st",
        "resp_bits_excp_0_isHyper",
    )
    fields_l12 = (
        "resp_bits_excp_0_gpf_ld", "resp_bits_excp_0_pf_ld",
        "resp_bits_excp_0_af_ld", "resp_bits_excp_0_isHyper",
    )
    fields_l3 = (
        "resp_bits_excp_0_gpf_ld", "resp_bits_excp_0_pf_ld",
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

    ctx_u = model.make_context(
        satp_mode=8, satp_asid=rng.getrandbits(16), priv_dmode=0)
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=rng.getrandbits(16),
        hgatp_mode=8, hgatp_vmid=rng.getrandbits(14),
        priv_virt=1, priv_dmode=0)
    await h.configure(env, ctx_u)
    current = dict(ctx_u)
    entries = []
    l0_exp, l0_act = {}, {}
    l12_exp = {1: {}, 2: {}}
    l12_act = {1: {}, 2: {}}
    l3_exp, l3_act = {}, {}
    for block in range(4):
        order = [0, 1, 2, 3]
        rng.shuffle(order)
        for lane in order:
            idx = block * 4 + lane
            cmd = rng.choice((0, 1))
            kind = rng.choice(("pf", "af", "gpf"))
            ctx = ctx_2s if kind == "gpf" else ctx_u
            s2 = 3 if kind == "gpf" else 0
            if ctx != current:
                await h.switch_context(env, ctx)
                current = dict(ctx)
            va = rand_vaddr(rng)
            ppn = rng.getrandbits(36)
            if kind == "pf":
                if cmd == 0:
                    perms = dict(s1_r=0, s1_w=1, s1_x=1, s1_u=1,
                                 s1_a=1, s1_d=1)
                else:
                    perms = dict(s1_r=1, s1_w=0, s1_x=1, s1_u=1,
                                 s1_a=1, s1_d=1)
            elif kind == "af":
                perms = dict(s1_r=1, s1_w=1, s1_x=1, s1_u=1,
                             s1_a=1, s1_d=1, s1_af=1)
            else:
                perms = dict(s1_r=1, s1_w=1, s1_x=1, s1_u=1,
                             s1_a=1, s1_d=1, s2_gpf=1)
            asid = ctx["vsatp_asid"] if s2 == 3 else ctx["satp_asid"]
            vmid = ctx["hgatp_vmid"] if s2 == 3 else 0
            entry = h.make_entry(
                va, ppn, s2xlate=s2, asid=asid, vmid=vmid, **perms)
            req = model.make_request(
                lane=lane, vaddr=va, fullva=va, cmd=cmd)
            rec, ev = await h.query_cycle_tracked(
                env, ctx, entries, req, ret=entry)
            assert ev["bypass_hit"] is True, f"sample {idx}"
            full = exc_map(ev)
            label = f"l{lane}_{idx}"
            if lane == 0:
                l0_exp[label] = {k: full[k] for k in fields_l0}
                l0_act[label] = actual_fields(env, rec, 0, fields_l0)
            elif lane == 3:
                l3_exp[label] = {k: full[k] for k in fields_l3}
                l3_act[label] = actual_fields(env, rec, 3, fields_l3)
            else:
                l12_exp[lane][label] = {k: full[k] for k in fields_l12}
                l12_act[lane][label] = actual_fields(
                    env, rec, lane, fields_l12)
    ut_check("M-EXCP-LANE0-PUBLIC", expected=l0_exp, actual=l0_act)
    ut_check(
        "M-EXCP-LANE12-PUBLIC",
        expected={"lane1": l12_exp[1], "lane2": l12_exp[2]},
        actual={"lane1": l12_act[1], "lane2": l12_act[2]})
    ut_check("M-EXCP-LANE3-PUBLIC", expected=l3_exp, actual=l3_act)
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-WRITE-REPLACE")
async def test_random_write_replace(uca_dtlb_load_env, ut_check, request):
    """Random page set/fill order for depth, replacement and touch history."""
    env = uca_dtlb_load_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    asid = rng.getrandbits(16)
    ctx = model.make_context(satp_mode=8, satp_asid=asid, priv_dmode=0)
    base_vpn = rng.getrandbits(24)
    pages = [
        ((base_vpn + i) << 12) | rng.getrandbits(12) for i in range(49)
    ]
    ppn_base = rng.getrandbits(20) << 4

    def entry_for(idx):
        return h.make_entry(
            pages[idx], (ppn_base + idx) & model.mask(36),
            s2xlate=0, asid=asid, s1_pbmt=rng.randrange(4))

    async def query_miss(page):
        req = model.make_request(lane=0, vaddr=page, fullva=page, cmd=0)
        rec = await h.drive_cycle(env, requests=[req])
        return rec.outputs["io_requestor_0_resp_bits_miss"].as_int()

    await h.configure(env, ctx)
    entries = []
    order = list(range(48))
    rng.shuffle(order)
    fill_misses = 0
    for idx in order:
        await h.write_entry(env, ctx, entries, entry_for(idx))
        fill_misses += await query_miss(pages[idx])
    await h.write_entry(env, ctx, entries, entry_for(48))
    new_miss = await query_miss(pages[48])
    old_misses = []
    for i in range(48):
        if await query_miss(pages[i]):
            old_misses.append(i)
    ut_check(
        "M-WRITE-DEPTH",
        expected={
            "fill_48_all_queryable": 1,
            "new_page_hit": 1,
            "replacement_observed": 1,
        },
        actual={
            "fill_48_all_queryable": int(fill_misses == 0),
            "new_page_hit": int(new_miss == 0),
            "replacement_observed": int(1 <= len(old_misses) < 48),
        })

    await h.configure(env, ctx)
    entries = []
    order_a = list(range(48))
    rng.shuffle(order_a)
    for idx in order_a:
        await h.write_entry(env, ctx, entries, entry_for(idx))
        await query_miss(pages[idx])
    await h.write_entry(env, ctx, entries, entry_for(48))
    surviving_a = set()
    for i in range(48):
        if await query_miss(pages[i]) == 0:
            surviving_a.add(i)

    await h.configure(env, ctx)
    entries = []
    order_b = list(range(48))
    rng.shuffle(order_b)
    for idx in order_b:
        await h.write_entry(env, ctx, entries, entry_for(idx))
        await h.drive_cycle(env)
    await h.write_entry(env, ctx, entries, entry_for(48))
    surviving_b = set()
    for i in range(48):
        if await query_miss(pages[i]) == 0:
            surviving_b.add(i)
    ut_check(
        "M-WRITE-TOUCH",
        expected={"touch_changes_replacement": 1},
        actual={"touch_changes_replacement": int(surviving_a != surviving_b)})
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-WALK-MISS")
async def test_random_walk_miss(uca_dtlb_load_env, ut_check, request):
    """Random mode/vpn/lane/prefetch Walk payload and Walk/Retry mutex."""
    env = uca_dtlb_load_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    payload_exp, payload_act = {}, {}
    enc_exp, enc_act = {}, {}
    mutex_exp, mutex_act = {}, {}
    current = None
    for idx in range(16):
        mode = rng.choice(
            ("normal", "only_s1", "only_s2", "two_stage", "off"))
        priv = rng.choice((0, 1))
        if mode == "normal":
            ctx = model.make_context(
                satp_mode=rng.choice((8, 9)),
                satp_asid=rng.getrandbits(16), priv_dmode=priv)
        elif mode == "only_s1":
            ctx = model.make_context(
                vsatp_mode=rng.choice((8, 9)),
                vsatp_asid=rng.getrandbits(16), priv_virt=1,
                priv_dmode=priv)
        elif mode == "only_s2":
            ctx = model.make_context(
                hgatp_mode=rng.choice((8, 9)),
                hgatp_vmid=rng.getrandbits(14), priv_virt=1,
                priv_dmode=priv)
        elif mode == "two_stage":
            ctx = model.make_context(
                vsatp_mode=rng.choice((8, 9)),
                vsatp_asid=rng.getrandbits(16),
                hgatp_mode=rng.choice((8, 9)),
                hgatp_vmid=rng.getrandbits(14), priv_virt=1,
                priv_dmode=priv)
        else:
            ctx = model.make_context(satp_mode=0, priv_dmode=priv)
        if ctx != current:
            if current is None:
                await h.configure(env, ctx)
            else:
                await h.switch_context(env, ctx)
            current = dict(ctx)
        lane = idx % 4
        va = rand_vaddr(rng)
        pref = rng.choice((0, 1))
        req = model.make_request(
            lane=lane, vaddr=va, fullva=va, cmd=0, fromHwPrefetch=pref)
        ev = model.evaluate(ctx, req, entries=[], ret=None)
        rec = await h.drive_cycle(env, requests=[req])
        h.sample_observation(env, ctx, req, ev, rec, ret=None, entries=[])
        label = f"s{idx}"
        if ev["walk_valid"]:
            payload_exp[label] = walk_exp(
                ev, ("valid", "vpn", "getGpa", "fromHwPrefetch"))
            payload_act[label] = walk_obs(
                rec, lane, ("valid", "vpn", "getGpa", "fromHwPrefetch"))
            enc_exp[label] = ev["walk_s2xlate"]
            enc_act[label] = walk_obs(rec, lane, ("s2xlate",))["s2xlate"]
        mutex_exp[label] = walk_exp(ev, ("valid", "retry"))
        mutex_act[label] = walk_obs(rec, lane, ("valid", "retry"))
    ut_check("M-WALK-PAYLOAD", expected=payload_exp, actual=payload_act)
    ut_check("M-WALK-S2XLATE-ENC", expected=enc_exp, actual=enc_act)
    ut_check("M-WALK-MUTEX", expected=mutex_exp, actual=mutex_act)
    await env.finish(observe_cycles=1)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-WALK-ROB-QUAL")
async def test_random_walk_rob_qual(uca_dtlb_load_env, ut_check, request):
    """Random ROB triplet/cmd/frm_mabuf GPA refill eligibility."""
    env = uca_dtlb_load_env
    seed = request.config.getoption("toffee_ut_seed")
    rng = Random(seed)
    rob_exp, rob_act = {}, {}
    mabuf_exp, mabuf_act = {}, {}
    for idx in range(12):
        lane = 0 if idx % 2 == 0 else 3
        ctx = model.make_context(
            vsatp_mode=8, vsatp_asid=rng.getrandbits(16),
            hgatp_mode=8, hgatp_vmid=rng.getrandbits(14),
            priv_virt=1, priv_dmode=0)
        await h.configure(env, ctx)
        entries = []
        va = rand_vaddr(rng)
        ppn = rng.getrandbits(36)
        entry = make_gpf_entry(va, ppn, ctx)
        await h.write_entry(env, ctx, entries, entry)
        flag = rng.choice((0, 1))
        value = rng.getrandbits(6)
        former = rng.choice((0, 1))
        if rng.random() < 0.5:
            pending = (flag, value, former)
        else:
            pending = (rng.choice((0, 1)), rng.getrandbits(6),
                       rng.choice((0, 1)))
        cmd = rng.choice((0, 1, 2, 6))
        frm_mabuf = rng.choice((0, 1)) if lane == 3 else 0
        req = model.make_request(
            lane=lane, vaddr=va, fullva=va, cmd=cmd,
            debug_robIdx_flag=flag, debug_robIdx_value=value,
            debug_robIdx_isFormer=former, frm_mabuf=frm_mabuf)
        extra = {
            "io_robPendingPtr_flag": pending[0],
            "io_robPendingPtr_value": pending[1],
            "io_robPendingPtr_isFormer": pending[2],
        }
        ev = model.evaluate(
            ctx, req, entries=entries, ret=None, rob_pending=pending)
        rec = await h.drive_cycle(env, requests=[req], extra=extra)
        h.sample_observation(
            env, ctx, req, ev, rec, ret=None, entries=entries,
            rob_pending=pending)
        assert ev["has_gpf"] is True, f"sample {idx}"
        label = f"s{idx}"
        if lane == 3:
            mabuf_exp[label] = walk_exp(ev, ("valid", "getGpa", "retry"))
            mabuf_act[label] = walk_obs(
                rec, lane, ("valid", "getGpa", "retry"))
        else:
            rob_exp[label] = walk_exp(ev, ("valid", "getGpa", "retry"))
            rob_act[label] = walk_obs(
                rec, lane, ("valid", "getGpa", "retry"))
    ut_check("M-WALK-ROB-QUAL", expected=rob_exp, actual=rob_act)
    ut_check("M-WALK-MABUF", expected=mabuf_exp, actual=mabuf_act)
    await env.finish(observe_cycles=1)
