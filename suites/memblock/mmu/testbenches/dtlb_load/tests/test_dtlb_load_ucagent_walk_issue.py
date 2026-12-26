"""P-WALK issue / conflict scenarios (FC-WALK-ISSUE) on the real TLB_1 DUT."""

from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.dtlb_load import model
from suites.memblock.mmu.testbenches.dtlb_load.tests import tlb_helpers as h

WALK_FIELDS = {
    "valid": "walk_valid",
    "vpn": "walk_vpn",
    "s2xlate": "walk_s2xlate",
    "getGpa": "walk_getGpa",
    "fromHwPrefetch": "walk_fromHwPrefetch",
    "retry": "retry",
}
WALK_STATUS = {
    "valid": "walk_valid",
    "getGpa": "walk_getGpa",
    "retry": "retry",
}


def walk_obs(record, lane, keys=tuple(WALK_FIELDS)):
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


def walk_exp(ev, keys=tuple(WALK_FIELDS)):
    return {key: ev[WALK_FIELDS[key]] for key in keys}


def req_int(record, port):
    return record.outputs[port].as_int()


def make_gpf_entry(vaddr, ppn, ctx, *, s2xlate=3):
    vmid = ctx["hgatp_vmid"]
    asid = ctx["vsatp_asid"] if s2xlate == 3 else ctx["satp_asid"]
    return h.make_entry(
        vaddr, ppn, s2xlate=s2xlate, asid=asid, vmid=vmid,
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


async def query_cycle(env, ctx, entries, req, *, ret=None, extra=None,
                      **kwargs):
    eval_kw, _ = h.split_eval_kwargs(kwargs)
    ev = model.evaluate(ctx, req, entries=entries, ret=ret, **eval_kw)
    rec = await h.drive_cycle(env, requests=[req], ret=ret, extra=extra)
    h.sample_observation(env, ctx, req, ev, rec, ret=ret, entries=entries,
                         **kwargs)
    if ret is not None and model.write_gate_open(ctx, ret=ret):
        stored = dict(ret)
        stored["valid"] = 1
        entries.append(stored)
    return rec, ev


@pytest.mark.asyncio
@pytest.mark.scenario("S-WALK-MISS")
async def test_walk_miss(uca_dtlb_load_env, ut_check):
    """Walk payload, s2xlate encoding and Walk/Retry mutual exclusion."""
    env = uca_dtlb_load_env
    ctx_normal = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    ctx_s1 = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, priv_virt=1, priv_dmode=0)
    ctx_s2 = model.make_context(
        hgatp_mode=8, hgatp_vmid=0x7, priv_virt=1, priv_dmode=0)
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=0x7,
        priv_virt=1, priv_dmode=0)
    ctx_off = model.make_context(satp_mode=0, priv_dmode=0)

    await h.configure(env, ctx_normal)
    entries = []
    payload_expected = {}
    payload_actual = {}
    enc_expected = {}
    enc_actual = {}
    mutex_expected = {}
    mutex_actual = {}
    current_ctx = dict(ctx_normal)

    async def sample(label, ctx, vaddr, prefetch, expect_enc):
        nonlocal current_ctx
        if ctx != current_ctx:
            await h.switch_context(env, ctx)
            current_ctx = dict(ctx)
        req = model.make_request(
            lane=0, vaddr=vaddr, fullva=vaddr, cmd=0,
            fromHwPrefetch=prefetch)
        rec, ev = await query_cycle(env, ctx, entries, req)
        assert ev["walk_valid"] == 1 and ev["retry"] == 0
        assert ev["walk_s2xlate"] == expect_enc
        assert ev["walk_vpn"] == ((vaddr >> 12) & model.mask(38))
        assert ev["walk_getGpa"] == 0
        assert ev["walk_fromHwPrefetch"] == prefetch
        payload_expected[label] = walk_exp(
            ev, ("valid", "vpn", "getGpa", "fromHwPrefetch"))
        payload_actual[label] = walk_obs(
            rec, 0, ("valid", "vpn", "getGpa", "fromHwPrefetch"))
        enc_expected[label] = ev["walk_s2xlate"]
        enc_actual[label] = walk_obs(rec, 0, ("s2xlate",))["s2xlate"]
        mutex_expected[label] = walk_exp(ev, ("valid", "retry"))
        mutex_actual[label] = walk_obs(rec, 0, ("valid", "retry"))

    await sample("normal0", ctx_normal, 0x0000_1000_1000, 0, 0)
    await sample("normal_pf", ctx_normal, 0x0000_2000_2000, 1, 0)
    await sample("only_s1", ctx_s1, 0x0000_3000_3000, 0, 1)
    await sample("only_s2", ctx_s2, 0x0000_4000_4000, 0, 2)
    await sample("two_stage", ctx_2s, 0x0000_5000_5000, 0, 3)

    # No candidate (translation off, no late kill): Walk and Retry both low.
    await h.switch_context(env, ctx_off)
    current_ctx = dict(ctx_off)
    req_off = model.make_request(
        lane=0, vaddr=0x6000, fullva=0x6000, cmd=0)
    rec_off, ev_off = await query_cycle(env, ctx_off, entries, req_off)
    assert ev_off["walk_valid"] == 0 and ev_off["retry"] == 0
    mutex_expected["no_candidate"] = walk_exp(ev_off, ("valid", "retry"))
    mutex_actual["no_candidate"] = walk_obs(rec_off, 0, ("valid", "retry"))

    ut_check("M-WALK-PAYLOAD", expected=payload_expected,
             actual=payload_actual)
    ut_check("M-WALK-S2XLATE-ENC", expected=enc_expected,
             actual=enc_actual)
    for key, val in mutex_actual.items():
        assert not (val["valid"] and val["retry"]), key
    ut_check("M-WALK-MUTEX", expected=mutex_expected, actual=mutex_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WALK-BLOCK")
async def test_walk_block(uca_dtlb_load_env, ut_check):
    """Current/previous-cycle matching return blocks Walk; no duplicate Walk."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    block_expected = {}
    block_actual = {}
    nodup_expected = {}
    nodup_actual = {}

    # Return in an earlier step is not retained as a blocking return when the
    # query arrives later; the candidate dispatches normally.
    await h.configure(env, ctx)
    entries = []
    vaddr_p = 0x0000_1200_0000
    vpn_p = (vaddr_p >> 12) & model.mask(38)
    ppn_p = 0x0000_0500_0000 | (vpn_p & 7)
    ret_prev_p = h.make_entry(
        vaddr_p, ppn_p, s2xlate=0, asid=0x12, getGpa=1)
    await h.drive_cycle(env, requests=None, ret=ret_prev_p)
    req_p = model.make_request(
        lane=0, vaddr=vaddr_p, fullva=vaddr_p, cmd=0)
    rec_blk, ev_blk = await query_cycle(
        env, ctx, entries, req_p, prev_return_block=False)
    assert ev_blk["walk_valid"] == 1 and ev_blk["retry"] == 0
    assert ev_blk["miss"] == 1
    block_expected["prev_return_not_held"] = {
        **walk_exp(ev_blk, ("valid", "retry")), "miss": ev_blk["miss"]}
    block_actual["prev_return_not_held"] = {
        **walk_obs(rec_blk, 0, ("valid", "retry")),
        "miss": req_int(rec_blk, "io_requestor_0_resp_bits_miss")}
    nodup_expected["request_after_return"] = walk_exp(
        ev_blk, ("valid", "retry"))
    nodup_actual["request_after_return"] = walk_obs(
        rec_blk, 0, ("valid", "retry"))

    # Following idle cycle must not repeat the Walk.
    rec_idle = await h.drive_cycle(env, requests=None)
    nodup_expected["idle"] = {"valid": 0, "retry": 0}
    nodup_actual["idle"] = walk_obs(rec_idle, 0, ("valid", "retry"))

    # Matching same-cycle normal return is a bypass hit; no candidate/retry.
    vaddr_s = 0x0000_1400_0000
    vpn_s = (vaddr_s >> 12) & model.mask(38)
    ppn_s = 0x0000_0520_0000 | (vpn_s & 7)
    ret_s = make_allow_entry(vaddr_s, ppn_s, ctx, s2xlate=0)
    req_s = model.make_request(
        lane=0, vaddr=vaddr_s, fullva=vaddr_s, cmd=0)
    rec_s, ev_s = await query_cycle(
        env, ctx, entries, req_s, ret=ret_s)
    assert ev_s["bypass_hit"] is True
    block_expected["same_cycle_hit"] = walk_exp(ev_s, ("valid", "retry"))
    block_actual["same_cycle_hit"] = walk_obs(rec_s, 0, ("valid", "retry"))

    # Retry-needed refill qualification blocks Walk and sets Retry.
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=0x7,
        priv_virt=1, priv_dmode=0)
    await h.configure(env, ctx_2s)
    entries = []
    vaddr_t = 0x0000_1500_0000
    vpn_t = (vaddr_t >> 12) & model.mask(38)
    ppn_t = 0x0000_0530_0000 | (vpn_t & 7)
    entry_t = make_gpf_entry(vaddr_t, ppn_t, ctx_2s)
    await h.write_entry(env, ctx_2s, entries, entry_t)
    pending = (1, 0x22, 1)
    req_t = model.make_request(
        lane=0, vaddr=vaddr_t, fullva=vaddr_t, cmd=0,
        debug_robIdx_flag=0, debug_robIdx_value=0x11,
        debug_robIdx_isFormer=0)
    extra_t = {
        "io_robPendingPtr_flag": pending[0],
        "io_robPendingPtr_value": pending[1],
        "io_robPendingPtr_isFormer": pending[2],
    }
    rec_t, ev_t = await query_cycle(
        env, ctx_2s, entries, req_t, extra=extra_t, rob_pending=pending)
    assert ev_t["walk_valid"] == 0 and ev_t["retry"] == 1
    block_expected["retry_block"] = walk_exp(ev_t, ("valid", "retry"))
    block_actual["retry_block"] = walk_obs(rec_t, 0, ("valid", "retry"))
    rec_idle2 = await h.drive_cycle(env, requests=None)
    nodup_expected["idle_after_block"] = {"valid": 0, "retry": 0}
    nodup_actual["idle_after_block"] = walk_obs(rec_idle2, 0, ("valid", "retry"))

    ut_check("M-WALK-BLOCK-RETURN", expected=block_expected,
             actual=block_actual)
    ut_check("M-WALK-NODUP", expected=nodup_expected, actual=nodup_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WALK-LATE-KILL")
async def test_walk_late_kill(uca_dtlb_load_env, ut_check):
    """Late cancel on lanes 0..2 forces Retry and suppresses Walk; lane 3
    has no independent late-cancel replay path."""
    env = uca_dtlb_load_env
    ctx = model.make_context(satp_mode=8, satp_asid=0x12, priv_dmode=0)
    await h.configure(env, ctx)
    entries = []

    late_expected = {}
    late_actual = {}
    lane3_expected = {}
    lane3_actual = {}

    # Lanes 0..2 drive late kill with previous raw valid=1 and no internal
    # miss candidate (direct/pass-through): Retry high, Walk low.
    reqs_a = [
        model.make_request(
            lane=lane, vaddr=0x10000 + lane * 0x1000,
            fullva=0x10000 + lane * 0x1000, cmd=0,
            req_kill=1, no_translate=1)
        for lane in (0, 1, 2)
    ]
    rec_lk = await h.drive_cycle(env, requests=reqs_a)
    for lane, req in enumerate(reqs_a):
        ev = model.evaluate(
            ctx, req, entries=entries, ret=None, prev_raw_valid=True)
        h.sample_observation(
            env, ctx, req, ev, rec_lk, entries=entries,
            prev_raw_valid=True)
        assert ev["walk_valid"] == 0 and ev["retry"] == 1
        late_expected[f"no_candidate_late_lane{lane}"] = walk_exp(
            ev, ("valid", "retry"))
        late_actual[f"no_candidate_late_lane{lane}"] = walk_obs(
            rec_lk, lane, ("valid", "retry"))
    # Lane 3 has no late-kill port: no request -> both low.
    late_expected["no_candidate_late_lane3"] = {"valid": 0, "retry": 0}
    late_actual["no_candidate_late_lane3"] = walk_obs(
        rec_lk, 3, ("valid", "retry"))

    # Late kill combined with a current internal miss candidate on lanes 0..2.
    reqs_b = [
        model.make_request(lane=lane, vaddr=0x20000 + lane * 0x1000,
                           fullva=0x20000 + lane * 0x1000, cmd=0)
        for lane in (0, 1, 2)
    ]
    await h.drive_cycle(env, requests=reqs_b)
    reqs_c = [
        model.make_request(
            lane=lane, vaddr=0x30000 + lane * 0x1000,
            fullva=0x30000 + lane * 0x1000, cmd=0, req_kill=1)
        for lane in (0, 1, 2)
    ]
    rec_cand = await h.drive_cycle(env, requests=reqs_c)
    for lane, req in enumerate(reqs_c):
        ev = model.evaluate(
            ctx, req, entries=entries, ret=None, prev_raw_valid=True)
        h.sample_observation(
            env, ctx, req, ev, rec_cand, entries=entries,
            prev_raw_valid=True)
        assert ev["walk_valid"] == 0 and ev["retry"] == 1
        late_expected[f"candidate_late_lane{lane}"] = walk_exp(
            ev, ("valid", "retry"))
        late_actual[f"candidate_late_lane{lane}"] = walk_obs(
            rec_cand, lane, ("valid", "retry"))

    # Lane 3 normal candidate dispatches; after idle no replay path.
    req_l3 = model.make_request(
        lane=3, vaddr=0x50000, fullva=0x50000, cmd=0)
    rec_l3, ev_l3 = await query_cycle(
        env, ctx, entries, req_l3, prev_raw_valid=True)
    assert ev_l3["walk_valid"] == 1 and ev_l3["retry"] == 0
    lane3_expected["candidate"] = walk_exp(ev_l3, ("valid", "retry"))
    lane3_actual["candidate"] = walk_obs(rec_l3, 3, ("valid", "retry"))
    rec_idle = await h.drive_cycle(env, requests=None)
    lane3_expected["idle_after"] = {"valid": 0, "retry": 0}
    lane3_actual["idle_after"] = walk_obs(rec_idle, 3, ("valid", "retry"))

    ut_check("M-WALK-LATE-KILL", expected=late_expected,
             actual=late_actual)
    ut_check("M-WALK-LANE3-NOLATE", expected=lane3_expected,
             actual=lane3_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WALK-GPA-CAUSE")
async def test_walk_gpa_cause(uca_dtlb_load_env, ut_check):
    """Guest-page-fault GPA Walk cause, exclusion toggles and precheck mask."""
    env = uca_dtlb_load_env
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=0x7,
        priv_virt=1, priv_dmode=0)
    ctx_s2 = model.make_context(
        hgatp_mode=8, hgatp_vmid=0x7, priv_virt=1, priv_dmode=0)

    issue_expected = {}
    issue_actual = {}
    exclude_expected = {}
    exclude_actual = {}
    pre_expected = {}
    pre_actual = {}

    # --- M-WALK-GPA-ISSUE ---
    await h.configure(env, ctx_2s)
    entries = []
    vaddr = 0x0000_2100_0200 | 0x022
    vpn = (vaddr >> 12) & model.mask(38)
    ppn = 0x0000_0600_0000 | (vpn & 7)
    entry = make_gpf_entry(vaddr, ppn, ctx_2s)
    await h.write_entry(env, ctx_2s, entries, entry)
    req = model.make_request(lane=0, vaddr=vaddr, fullva=vaddr, cmd=0)
    rec, ev = await query_cycle(env, ctx_2s, entries, req)
    assert ev["has_gpf"] is True
    assert ev["walk_valid"] == 1 and ev["walk_getGpa"] == 1
    assert ev["retry"] == 0
    issue_expected["gpa_issue"] = walk_exp(ev)
    issue_actual["gpa_issue"] = walk_obs(rec, 0)
    ut_check("M-WALK-GPA-ISSUE", expected=issue_expected,
             actual=issue_actual)

    # --- M-WALK-GPA-EXCLUDE ---
    # (a) only-s2 miss page: normal miss retained, getGpa=0.
    await h.configure(env, ctx_s2)
    entries = []
    va = 0x0000_2200_0300 | 0x033
    req_a = model.make_request(lane=0, vaddr=va, fullva=va, cmd=0)
    rec_a, ev_a = await query_cycle(env, ctx_s2, entries, req_a)
    assert ev_a["walk_valid"] == 1 and ev_a["walk_getGpa"] == 0
    exclude_expected["only_s2_miss"] = {
        **walk_exp(ev_a, ("valid", "getGpa", "retry")),
        "miss": ev_a["miss"]}
    exclude_actual["only_s2_miss"] = {
        **walk_obs(rec_a, 0, ("valid", "getGpa", "retry")),
        "miss": req_int(rec_a, "io_requestor_0_resp_bits_miss")}

    # (b) two-stage miss page with hardware prefetch: normal miss retained.
    await h.configure(env, ctx_2s)
    entries = []
    vb = 0x0000_2300_0400 | 0x044
    req_b = model.make_request(
        lane=0, vaddr=vb, fullva=vb, cmd=0, fromHwPrefetch=1)
    rec_b, ev_b = await query_cycle(env, ctx_2s, entries, req_b)
    assert ev_b["walk_valid"] == 1 and ev_b["walk_getGpa"] == 0
    exclude_expected["prefetch_miss"] = {
        **walk_exp(ev_b, ("valid", "getGpa", "retry")),
        "miss": ev_b["miss"]}
    exclude_actual["prefetch_miss"] = {
        **walk_obs(rec_b, 0, ("valid", "getGpa", "retry")),
        "miss": req_int(rec_b, "io_requestor_0_resp_bits_miss")}

    # (c) two-stage hit+gpf with hardware prefetch: appended cause excluded.
    await h.configure(env, ctx_2s)
    entries = []
    vc = 0x0000_2400_0500 | 0x055
    vpn_c = (vc >> 12) & model.mask(38)
    ppn_c = 0x0000_0620_0000 | (vpn_c & 7)
    entry_c = make_gpf_entry(vc, ppn_c, ctx_2s)
    await h.write_entry(env, ctx_2s, entries, entry_c)
    req_c = model.make_request(
        lane=0, vaddr=vc, fullva=vc, cmd=0, fromHwPrefetch=1)
    rec_c, ev_c = await query_cycle(env, ctx_2s, entries, req_c)
    assert ev_c["has_gpf"] is True and ev_c["walk_valid"] == 0
    exclude_expected["prefetch_gpf"] = {
        **walk_exp(ev_c, ("valid", "getGpa", "retry")),
        "miss": ev_c["miss"]}
    exclude_actual["prefetch_gpf"] = {
        **walk_obs(rec_c, 0, ("valid", "getGpa", "retry")),
        "miss": req_int(rec_c, "io_requestor_0_resp_bits_miss")}

    # (d) two-stage hit+gpf with same-cycle bypass: excluded.
    await h.configure(env, ctx_2s)
    entries = []
    vd = 0x0000_2500_0600 | 0x066
    vpn_d = (vd >> 12) & model.mask(38)
    ppn_d = 0x0000_0630_0000 | (vpn_d & 7)
    ret_d = make_gpf_entry(vd, ppn_d, ctx_2s)
    req_d = model.make_request(lane=0, vaddr=vd, fullva=vd, cmd=0)
    rec_d, ev_d = await query_cycle(
        env, ctx_2s, entries, req_d, ret=ret_d)
    assert ev_d["bypass_hit"] is True and ev_d["has_gpf"] is True
    assert ev_d["walk_valid"] == 0
    exclude_expected["bypass_gpf"] = {
        **walk_exp(ev_d, ("valid", "getGpa", "retry")),
        "miss": ev_d["miss"]}
    exclude_actual["bypass_gpf"] = {
        **walk_obs(rec_d, 0, ("valid", "getGpa", "retry")),
        "miss": req_int(rec_d, "io_requestor_0_resp_bits_miss")}

    # (e) two-stage hit+gpf with matching redirect active on the response
    # cycle (registered redirect from the same request step).
    await h.configure(env, ctx_2s)
    entries = []
    ve = 0x0000_2600_0700 | 0x077
    vpn_e = (ve >> 12) & model.mask(38)
    ppn_e = 0x0000_0640_0000 | (vpn_e & 7)
    entry_e = make_gpf_entry(ve, ppn_e, ctx_2s)
    await h.write_entry(env, ctx_2s, entries, entry_e)
    req_e = model.make_request(lane=0, vaddr=ve, fullva=ve, cmd=0)
    redirect_extra_e = {
        "io_redirect_valid": 1,
        "io_redirect_bits_level": 1,
        "io_redirect_bits_robIdx_flag": 0,
        "io_redirect_bits_robIdx_value": 0,
        "io_redirect_bits_robIdx_isFormer": 0,
    }
    rec_e, ev_e = await query_cycle(
        env, ctx_2s, entries, req_e, extra=redirect_extra_e,
        last_redirect_match=True)
    assert ev_e["has_gpf"] is True and ev_e["walk_valid"] == 0
    exclude_expected["redirect_gpf"] = {
        **walk_exp(ev_e, ("valid", "getGpa", "retry")),
        "miss": ev_e["miss"]}
    exclude_actual["redirect_gpf"] = {
        **walk_obs(rec_e, 0, ("valid", "getGpa", "retry")),
        "miss": req_int(rec_e, "io_requestor_0_resp_bits_miss")}

    ut_check("M-WALK-GPA-EXCLUDE", expected=exclude_expected,
             actual=exclude_actual)

    # --- M-WALK-GPA-PRECHECK: public miss masked, internal candidate stays ---
    await h.configure(env, ctx_2s)
    entries = []
    vf = 0x0000_2700_0800 | 0x088
    vpn_f = (vf >> 12) & model.mask(38)
    ppn_f = 0x0000_0650_0000 | (vpn_f & 7)
    entry_f = make_gpf_entry(vf, ppn_f, ctx_2s)
    await h.write_entry(env, ctx_2s, entries, entry_f)
    req_f = model.make_request(
        lane=0, vaddr=vf, fullva=0x0000_0040_0000_0000,
        checkfullva=1, cmd=0)
    rec_f, ev_f = await query_cycle(env, ctx_2s, entries, req_f)
    assert ev_f["miss"] == 0 and ev_f["fastMiss"] == 0
    assert ev_f["excp_0_pf_ld"] == 1
    assert ev_f["walk_valid"] == 1 and ev_f["walk_getGpa"] == 1
    pre_expected["masked_public_miss"] = {
        "resp_bits_miss": ev_f["miss"],
        "resp_bits_fastMiss": ev_f["fastMiss"],
        "resp_bits_excp_0_pf_ld": ev_f["excp_0_pf_ld"],
        **walk_exp(ev_f, ("valid", "getGpa", "retry")),
    }
    pre_actual["masked_public_miss"] = {
        "resp_bits_miss": req_int(
            rec_f, "io_requestor_0_resp_bits_miss"),
        "resp_bits_fastMiss": req_int(
            rec_f, "io_requestor_0_resp_bits_fastMiss"),
        "resp_bits_excp_0_pf_ld": req_int(
            rec_f, "io_requestor_0_resp_bits_excp_0_pf_ld"),
        **walk_obs(rec_f, 0, ("valid", "getGpa", "retry")),
    }
    ut_check("M-WALK-GPA-PRECHECK", expected=pre_expected,
             actual=pre_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WALK-ROB-QUAL")
async def test_walk_rob_qual(uca_dtlb_load_env, ut_check):
    """ROB pointer equality / cmd[1:0]==2 / lane-3 MABUF qualification."""
    env = uca_dtlb_load_env
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=0x7,
        priv_virt=1, priv_dmode=0)
    rob_expected = {}
    rob_actual = {}
    mabuf_expected = {}
    mabuf_actual = {}

    async def run_case(label, lane, req_kwargs, pending, target_exp,
                       target_act, expect_walk):
        await h.configure(env, ctx_2s)
        entries = []
        vaddr = 0x0000_2800_0900 | 0x099
        vpn = (vaddr >> 12) & model.mask(38)
        ppn = 0x0000_0700_0000 | (vpn & 7)
        entry = make_gpf_entry(vaddr, ppn, ctx_2s)
        await h.write_entry(env, ctx_2s, entries, entry)
        req = model.make_request(
            lane=lane, vaddr=vaddr, fullva=vaddr, **req_kwargs)
        extra = {
            "io_robPendingPtr_flag": pending[0],
            "io_robPendingPtr_value": pending[1],
            "io_robPendingPtr_isFormer": pending[2],
        }
        rec, ev = await query_cycle(
            env, ctx_2s, entries, req, extra=extra,
            rob_pending=pending)
        assert ev["walk_valid"] == expect_walk, label
        if expect_walk:
            assert ev["retry"] == 0 and ev["walk_getGpa"] == 1
        else:
            assert ev["retry"] == 1 and ev["walk_getGpa"] == 1
        target_exp[label] = walk_exp(ev, ("valid", "getGpa", "retry"))
        target_act[label] = walk_obs(rec, lane, ("valid", "getGpa", "retry"))

    await run_case(
        "rob_equal", 0,
        {"cmd": 0, "debug_robIdx_flag": 1,
         "debug_robIdx_value": 0x42, "debug_robIdx_isFormer": 1},
        (1, 0x42, 1), rob_expected, rob_actual, expect_walk=True)
    await run_case(
        "cmd_low2", 0,
        {"cmd": 2, "debug_robIdx_flag": 0,
         "debug_robIdx_value": 0x11, "debug_robIdx_isFormer": 0},
        (1, 0x22, 1), rob_expected, rob_actual, expect_walk=True)
    await run_case(
        "rob_mismatch", 0,
        {"cmd": 0, "debug_robIdx_flag": 0,
         "debug_robIdx_value": 0x11, "debug_robIdx_isFormer": 0},
        (1, 0x22, 1), rob_expected, rob_actual, expect_walk=False)

    await run_case(
        "lane3_mabuf", 3,
        {"cmd": 0, "frm_mabuf": 1, "debug_robIdx_flag": 0,
         "debug_robIdx_value": 0x11, "debug_robIdx_isFormer": 0},
        (1, 0x22, 1), mabuf_expected, mabuf_actual, expect_walk=True)
    await run_case(
        "lane3_no_mabuf", 3,
        {"cmd": 0, "frm_mabuf": 0, "debug_robIdx_flag": 0,
         "debug_robIdx_value": 0x11, "debug_robIdx_isFormer": 0},
        (1, 0x22, 1), mabuf_expected, mabuf_actual, expect_walk=False)

    ut_check("M-WALK-ROB-QUAL", expected=rob_expected, actual=rob_actual)
    ut_check("M-WALK-MABUF", expected=mabuf_expected, actual=mabuf_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WALK-SHARED")
async def test_walk_shared(uca_dtlb_load_env, ut_check):
    """Shared GPA record cleanup/non-clear, counter persistence and reset."""
    env = uca_dtlb_load_env
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=0x7,
        priv_virt=1, priv_dmode=0)
    use_expected = {}
    use_actual = {}
    nonclear_expected = {}
    nonclear_actual = {}
    counter_expected = {}
    counter_actual = {}
    reset_expected = {}
    reset_actual = {}

    async def setup_occupied(vaddr_a):
        await h.configure(env, ctx_2s)
        entries = []
        vpn_a = (vaddr_a >> 12) & model.mask(38)
        ppn_a = 0x0000_0800_0000 | (vpn_a & 7)
        entry_a = make_gpf_entry(vaddr_a, ppn_a, ctx_2s)
        await h.write_entry(env, ctx_2s, entries, entry_a)
        req_a = model.make_request(
            lane=0, vaddr=vaddr_a, fullva=vaddr_a, cmd=0)
        rec_a, ev_a = await query_cycle(env, ctx_2s, entries, req_a)
        assert ev_a["walk_valid"] == 1 and ev_a["walk_getGpa"] == 1
        return entries, rec_a, ev_a, req_a

    # --- M-WALK-CLEAN-USE: applicable ROB redirect clears occupancy ---
    vaddr_a = 0x0000_3000_0000 | 0x111
    entries, rec_a, ev_a, req_a = await setup_occupied(vaddr_a)
    use_expected["occupied"] = walk_exp(ev_a, ("valid", "getGpa", "retry"))
    use_actual["occupied"] = walk_obs(rec_a, 0, ("valid", "getGpa", "retry"))

    cleanup_req = model.make_request(
        lane=0, vaddr=0x0000_3F00_0000, fullva=0x0000_3F00_0000,
        cmd=0, no_translate=1)
    redirect_extra = {
        "io_redirect_valid": 1,
        "io_redirect_bits_level": 1,
        "io_redirect_bits_robIdx_flag": 0,
        "io_redirect_bits_robIdx_value": 0,
        "io_redirect_bits_robIdx_isFormer": 0,
    }
    await h.drive_cycle(env, requests=[cleanup_req], extra=redirect_extra)

    vaddr_b = 0x0000_3100_0000 | 0x222
    req_b = model.make_request(
        lane=0, vaddr=vaddr_b, fullva=vaddr_b, cmd=0)
    rec_b, ev_b = await query_cycle(
        env, ctx_2s, entries, req_b, shared_block=False,
        shared_cleanup="redirect_cleared")
    assert ev_b["walk_valid"] == 1 and ev_b["retry"] == 0
    use_expected["after_redirect"] = {
        **walk_exp(ev_b, ("valid", "retry")), "miss": ev_b["miss"]}
    use_actual["after_redirect"] = {
        **walk_obs(rec_b, 0, ("valid", "retry")),
        "miss": req_int(rec_b, "io_requestor_0_resp_bits_miss")}

    # Matching getGpa refill result is used: suppresses the internal miss,
    # reports no public miss, and clears occupancy for later candidates.
    entries, rec_a, ev_a, req_a = await setup_occupied(vaddr_a)
    vpn_a = (vaddr_a >> 12) & model.mask(38)
    ppn_a = 0x0000_0800_0000 | (vpn_a & 7)
    await env.idle(1)
    ret_match = make_gpf_entry(vaddr_a, ppn_a, ctx_2s)
    ret_match["getGpa"] = 1
    await h.drive_cycle(env, requests=None, ret=ret_match)
    rec_m, ev_m = await query_cycle(
        env, ctx_2s, entries, req_a, matched_gpa_result=True,
        shared_cleanup="matched_fill_used")
    assert ev_m["has_gpf"] is True
    assert ev_m["miss"] == 0 and ev_m["walk_valid"] == 0
    use_expected["matched_result"] = {
        "resp_bits_miss": ev_m["miss"],
        "resp_bits_fastMiss": ev_m["fastMiss"],
        **walk_exp(ev_m, ("valid", "retry")),
    }
    use_actual["matched_result"] = {
        "resp_bits_miss": req_int(rec_m, "io_requestor_0_resp_bits_miss"),
        "resp_bits_fastMiss": req_int(
            rec_m, "io_requestor_0_resp_bits_fastMiss"),
        **walk_obs(rec_m, 0, ("valid", "retry")),
    }
    rec_mb, ev_mb = await query_cycle(
        env, ctx_2s, entries, req_b, shared_block=False)
    assert ev_mb["walk_valid"] == 1
    use_expected["matched_result_cleanup_walk"] = walk_exp(
        ev_mb, ("valid", "retry"))
    use_actual["matched_result_cleanup_walk"] = walk_obs(
        rec_mb, 0, ("valid", "retry"))

    # Same-cycle matching normal return on a gpf table hit performs bypass
    # cleanup of the shared occupancy for the next cycle.
    await h.configure(env, ctx_2s)
    entries = []
    entry_a_bp = make_gpf_entry(vaddr_a, ppn_a, ctx_2s)
    vaddr_bp = 0x0000_3200_0000 | 0x333
    vpn_bp = (vaddr_bp >> 12) & model.mask(38)
    ppn_bp = 0x0000_0820_0000 | (vpn_bp & 7)
    entry_bp_gpf = make_gpf_entry(vaddr_bp, ppn_bp, ctx_2s)
    entry_bp_allow = make_allow_entry(vaddr_bp, ppn_bp, ctx_2s, s2xlate=3)
    await h.write_entry(env, ctx_2s, entries, entry_a_bp)
    await query_cycle(
        env, ctx_2s, entries,
        model.make_request(
            lane=0, vaddr=vaddr_a, fullva=vaddr_a, cmd=0,
            fromHwPrefetch=1))
    await h.write_entry(env, ctx_2s, entries, entry_bp_gpf)
    await query_cycle(
        env, ctx_2s, entries,
        model.make_request(
            lane=0, vaddr=vaddr_bp, fullva=vaddr_bp, cmd=0,
            fromHwPrefetch=1))
    req_a_bp = model.make_request(
        lane=0, vaddr=vaddr_a, fullva=vaddr_a, cmd=0)
    rec_occ_bp, ev_occ_bp = await query_cycle(
        env, ctx_2s, entries, req_a_bp)
    assert ev_occ_bp["walk_valid"] == 1
    req_bp = model.make_request(
        lane=0, vaddr=vaddr_bp, fullva=vaddr_bp, cmd=0)
    rec_bp, ev_bp = await query_cycle(
        env, ctx_2s, entries, req_bp, ret=entry_bp_allow)
    assert ev_bp["bypass_hit"] is True and ev_bp["walk_valid"] == 0
    vaddr_c = 0x0000_3300_0000 | 0x444
    req_c = model.make_request(
        lane=0, vaddr=vaddr_c, fullva=vaddr_c, cmd=0)
    rec_bpc, ev_bpc = await query_cycle(
        env, ctx_2s, entries, req_c, shared_block=False,
        shared_cleanup="bypass_cleared")
    assert ev_bpc["walk_valid"] == 1
    use_expected["bypass_cleanup_walk"] = walk_exp(
        ev_bpc, ("valid", "retry"))
    use_actual["bypass_cleanup_walk"] = walk_obs(
        rec_bpc, 0, ("valid", "retry"))

    # A multi-hit table read clears the shared occupancy for later candidates.
    await h.configure(env, ctx_2s)
    entries = []
    entry_a_mh = make_gpf_entry(vaddr_a, ppn_a, ctx_2s)
    vaddr_mh = 0x0000_3400_0000 | 0x555
    vpn_mh = (vaddr_mh >> 12) & model.mask(38)
    ppn_mh = 0x0000_0830_0000 | (vpn_mh & 7)
    entry_mh = make_gpf_entry(vaddr_mh, ppn_mh, ctx_2s)
    vaddr_n = 0x0000_3500_0000 | 0x666
    vpn_n = (vaddr_n >> 12) & model.mask(38)
    ppn_n = 0x0000_0840_0000 | (vpn_n & 7)
    entry_n = make_allow_entry(vaddr_n, ppn_n, ctx_2s, s2xlate=3)
    await h.write_entry(env, ctx_2s, entries, entry_a_mh)
    await query_cycle(
        env, ctx_2s, entries,
        model.make_request(
            lane=0, vaddr=vaddr_a, fullva=vaddr_a, cmd=0,
            fromHwPrefetch=1))
    await h.write_entry(env, ctx_2s, entries, entry_n)
    await query_cycle(
        env, ctx_2s, entries,
        model.make_request(
            lane=0, vaddr=vaddr_n, fullva=vaddr_n, cmd=0))
    await h.write_entry(env, ctx_2s, entries, entry_mh)
    await query_cycle(
        env, ctx_2s, entries,
        model.make_request(
            lane=0, vaddr=vaddr_mh, fullva=vaddr_mh, cmd=0,
            fromHwPrefetch=1))
    await h.write_entry(env, ctx_2s, entries, entry_mh)
    req_mh = model.make_request(
        lane=0, vaddr=vaddr_mh, fullva=vaddr_mh, cmd=0)
    req_a_mh = model.make_request(
        lane=0, vaddr=vaddr_a, fullva=vaddr_a, cmd=0)
    rec_occ_mh, ev_occ_mh = await query_cycle(
        env, ctx_2s, entries, req_a_mh)
    assert ev_occ_mh["walk_valid"] == 1
    await h.drive_cycle(env, requests=[req_mh])
    rec_mhc, ev_mhc = await query_cycle(
        env, ctx_2s, entries, req_c, shared_block=False,
        shared_cleanup="multihit_cleared")
    assert ev_mhc["walk_valid"] == 1
    use_expected["multihit_cleanup_walk"] = walk_exp(
        ev_mhc, ("valid", "retry"))
    use_actual["multihit_cleanup_walk"] = walk_obs(
        rec_mhc, 0, ("valid", "retry"))

    # A full 9-bit counter clears the shared occupancy.
    entries, rec_a, ev_a, req_a = await setup_occupied(vaddr_a)
    vaddr_qf = 0x0000_3E80_0000
    vpn_qf = (vaddr_qf >> 12) & model.mask(38)
    ppn_qf = 0x0000_0840_0000 | (vpn_qf & 7)
    ret_qf = h.make_entry(
        vaddr_qf, ppn_qf, s2xlate=3, asid=0x12, vmid=0x7, getGpa=1)
    for _ in range(520):
        await h.drive_cycle(env, requests=None, ret=ret_qf)
    await env.idle(1)
    rec_cf, ev_cf = await query_cycle(
        env, ctx_2s, entries, req_b, shared_block=False,
        shared_cleanup="counter_full_cleared")
    assert ev_cf["walk_valid"] == 1
    use_expected["counter_full_cleanup_walk"] = walk_exp(
        ev_cf, ("valid", "retry"))
    use_actual["counter_full_cleanup_walk"] = walk_obs(
        rec_cf, 0, ("valid", "retry"))

    ut_check("M-WALK-CLEAN-USE", expected=use_expected, actual=use_actual)

    # --- M-WALK-CLEAN-NONCLEAR ---
    entries, rec_a, ev_a, req_a = await setup_occupied(vaddr_a)
    nonapp_extra = {
        "io_redirect_valid": 1,
        "io_redirect_bits_level": 1,
        "io_redirect_bits_robIdx_flag": 0,
        "io_redirect_bits_robIdx_value": 0x33,
        "io_redirect_bits_robIdx_isFormer": 1,
    }
    await h.drive_cycle(env, requests=[cleanup_req], extra=nonapp_extra)
    # Mismatched getGpa return (different page) must not clear occupancy.
    vaddr_q = 0x0000_3E00_0000
    vpn_q = (vaddr_q >> 12) & model.mask(38)
    ppn_q = 0x0000_0810_0000 | (vpn_q & 7)
    ret_q = h.make_entry(
        vaddr_q, ppn_q, s2xlate=3, asid=0x12, vmid=0x7, getGpa=1)
    await h.drive_cycle(env, requests=None, ret=ret_q)
    rec_b2, ev_b2 = await query_cycle(
        env, ctx_2s, entries, req_b, shared_block=True,
        shared_cleanup="nonmatching_kept")
    assert ev_b2["walk_valid"] == 0 and ev_b2["retry"] == 1
    nonclear_expected["after_nonclear"] = {
        **walk_exp(ev_b2, ("valid", "retry")), "miss": ev_b2["miss"]}
    nonclear_actual["after_nonclear"] = {
        **walk_obs(rec_b2, 0, ("valid", "retry")),
        "miss": req_int(rec_b2, "io_requestor_0_resp_bits_miss")}
    ut_check("M-WALK-CLEAN-NONCLEAR", expected=nonclear_expected,
             actual=nonclear_actual)

    # --- M-WALK-COUNTER ---
    entries, rec_a, ev_a, req_a = await setup_occupied(vaddr_a)
    await env.idle(16)
    rec_b3, ev_b3 = await query_cycle(
        env, ctx_2s, entries, req_b, shared_block=True)
    assert ev_b3["walk_valid"] == 0 and ev_b3["retry"] == 1
    counter_expected["after_idle_no_timeout"] = walk_exp(
        ev_b3, ("valid", "retry"))
    counter_actual["after_idle_no_timeout"] = walk_obs(
        rec_b3, 0, ("valid", "retry"))
    # Effective refill return increments the counter but occupancy persists.
    ret_q2 = h.make_entry(
        vaddr_q, ppn_q ^ 1, s2xlate=3, asid=0x12, vmid=0x7, getGpa=1)
    await h.drive_cycle(env, requests=None, ret=ret_q2)
    rec_b4, ev_b4 = await query_cycle(
        env, ctx_2s, entries, req_b, shared_block=True,
        shared_cleanup="counter_incremented")
    assert ev_b4["walk_valid"] == 0 and ev_b4["retry"] == 1
    counter_expected["after_refill_increment"] = walk_exp(
        ev_b4, ("valid", "retry"))
    counter_actual["after_refill_increment"] = walk_obs(
        rec_b4, 0, ("valid", "retry"))
    ut_check("M-WALK-COUNTER", expected=counter_expected,
             actual=counter_actual)

    # --- M-WALK-RESET ---
    entries, rec_a, ev_a, req_a = await setup_occupied(vaddr_a)
    await env.assert_reset_between_edges()
    entries.clear()
    await env.release_reset_between_edges()
    await env.idle(2)
    rec_br, ev_br = await query_cycle(
        env, ctx_2s, entries, req_b, shared_block=False,
        shared_cleanup="reset_cleared")
    assert ev_br["walk_valid"] == 1 and ev_br["retry"] == 0
    reset_expected["after_reset"] = {
        **walk_exp(ev_br, ("valid", "getGpa", "retry")),
        "miss": ev_br["miss"]}
    reset_actual["after_reset"] = {
        **walk_obs(rec_br, 0, ("valid", "getGpa", "retry")),
        "miss": req_int(rec_br, "io_requestor_0_resp_bits_miss")}
    ut_check("M-WALK-RESET", expected=reset_expected, actual=reset_actual)
    await env.finish(observe_cycles=1)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WALK-CONFLICT")
async def test_walk_conflict(uca_dtlb_load_env, ut_check):
    """Foreign-page / foreign-type / lane-3 candidates during occupancy."""
    env = uca_dtlb_load_env
    ctx_2s = model.make_context(
        vsatp_mode=8, vsatp_asid=0x12, hgatp_mode=8, hgatp_vmid=0x7,
        priv_virt=1, priv_dmode=0)
    ctx_norm = model.make_context(
        satp_mode=8, satp_asid=0x12, priv_dmode=0)
    page_expected = {}
    page_actual = {}
    type_expected = {}
    type_actual = {}
    lane3_expected = {}
    lane3_actual = {}

    vaddr_a = 0x0000_4000_0000 | 0x123
    vaddr_b = 0x0000_4100_0000 | 0x456
    vaddr_c = 0x0000_4200_0000 | 0x789
    vpn_a = (vaddr_a >> 12) & model.mask(38)
    vpn_b = (vaddr_b >> 12) & model.mask(38)
    ppn_a = 0x0000_0900_0000 | (vpn_a & 7)
    ppn_b = 0x0000_0910_0000 | (vpn_b & 7)

    async def setup_conflict_entries():
        await h.configure(env, ctx_2s)
        entries = []
        e_a3 = make_gpf_entry(vaddr_a, ppn_a, ctx_2s, s2xlate=3)
        e_b3 = make_gpf_entry(vaddr_b, ppn_b, ctx_2s, s2xlate=3)
        for entry, page in ((e_a3, vaddr_a), (e_b3, vaddr_b)):
            await h.write_entry(env, ctx_2s, entries, entry)
            # Prefetch touch advances replacement history without creating a
            # GPA refill candidate (hardware prefetch excludes gpf_ms).
            req_t = model.make_request(
                lane=0, vaddr=page, fullva=page, cmd=0,
                fromHwPrefetch=1)
            rec_t, ev_t = await query_cycle(env, ctx_2s, entries, req_t)
            assert ev_t["table_hit"] is True
            assert ev_t["walk_valid"] == 0
        req_a = model.make_request(
            lane=0, vaddr=vaddr_a, fullva=vaddr_a, cmd=0)
        rec_occ, ev_occ = await query_cycle(
            env, ctx_2s, entries, req_a)
        assert ev_occ["walk_valid"] == 1 and ev_occ["walk_getGpa"] == 1
        return entries

    async def drive_fence_all():
        fields = {
            "io_sfence_valid": 1,
            "io_sfence_bits_rs1": 1,
            "io_sfence_bits_rs2": 1,
            "io_sfence_bits_addr": 0,
            "io_sfence_bits_id": 0,
            "io_sfence_bits_hv": 0,
            "io_sfence_bits_hg": 0,
        }
        await env.step(h.merge_vectors(h.lane_off_overrides(), fields))
        await env.step(h.lane_off_overrides())
        await env.step(h.lane_off_overrides())

    async def run_all_lanes(label, ctx, vaddr, entries, *, shared_block,
                            relation, conflict, target_expected,
                            target_actual):
        reqs = [
            model.make_request(
                lane=lane, vaddr=vaddr, fullva=vaddr, cmd=0)
            for lane in h.LANES
        ]
        evs = [
            model.evaluate(ctx, r, entries=entries, ret=None,
                           shared_block=shared_block)
            for r in reqs
        ]
        rec = await h.drive_cycle(env, requests=reqs)
        for lane, (req, ev) in enumerate(zip(reqs, evs)):
            h.sample_observation(
                env, ctx, req, ev, rec, entries=entries,
                shared_block=shared_block, shared_relation=relation,
                conflict_kind=conflict)
            if shared_block:
                assert ev["walk_valid"] == 0 and ev["retry"] == 1
            else:
                assert ev["walk_valid"] == 1 and ev["retry"] == 0
            target_expected[f"{label}_lane{lane}"] = walk_exp(
                ev, ("valid", "retry"))
            target_actual[f"{label}_lane{lane}"] = walk_obs(
                rec, lane, ("valid", "retry"))

    # --- M-CONFLICT-OTHER-PAGE ---
    entries = await setup_conflict_entries()
    await run_all_lanes(
        "other_page_gpa", ctx_2s, vaddr_b, entries, shared_block=True,
        relation="other_page", conflict="other_page",
        target_expected=page_expected, target_actual=page_actual)
    await run_all_lanes(
        "other_page_normal", ctx_2s, vaddr_c, entries, shared_block=True,
        relation="other_page", conflict="other_page",
        target_expected=page_expected, target_actual=page_actual)
    await run_all_lanes(
        "same_page_gpa", ctx_2s, vaddr_a, entries, shared_block=False,
        relation="same_page_same_type", conflict="none",
        target_expected=page_expected, target_actual=page_actual)

    # --- M-CONFLICT-OTHER-TYPE ---
    # Clear the table with a fence; occupancy persists across the fence so
    # same-page candidates with another translation type still conflict.
    await drive_fence_all()
    entries.clear()
    await h.switch_context(env, ctx_norm)
    await run_all_lanes(
        "other_type_normal", ctx_norm, vaddr_a, entries, shared_block=True,
        relation="other_type", conflict="other_type",
        target_expected=type_expected, target_actual=type_actual)
    await h.switch_context(env, ctx_2s)
    await run_all_lanes(
        "same_page_normal", ctx_2s, vaddr_a, entries, shared_block=False,
        relation="same_page_same_type", conflict="none",
        target_expected=page_expected, target_actual=page_actual)

    # After reset cleanup a new candidate can issue.
    await env.assert_reset_between_edges()
    entries.clear()
    await env.release_reset_between_edges()
    await env.idle(2)
    req_after = model.make_request(
        lane=0, vaddr=vaddr_b, fullva=vaddr_b, cmd=0)
    rec_after, ev_after = await query_cycle(
        env, ctx_2s, entries, req_after, shared_block=False)
    assert ev_after["walk_valid"] == 1 and ev_after["retry"] == 0
    page_expected["after_cleanup"] = walk_exp(
        ev_after, ("valid", "retry"))
    page_actual["after_cleanup"] = walk_obs(
        rec_after, 0, ("valid", "retry"))
    ut_check("M-CONFLICT-OTHER-PAGE", expected=page_expected,
             actual=page_actual)
    ut_check("M-CONFLICT-OTHER-TYPE", expected=type_expected,
             actual=type_actual)

    # --- M-CONFLICT-LANE3 ---
    entries = await setup_conflict_entries()
    req_l3 = model.make_request(
        lane=3, vaddr=vaddr_b, fullva=vaddr_b, cmd=0)
    rec_l3, ev_l3 = await query_cycle(
        env, ctx_2s, entries, req_l3, shared_block=True,
        shared_relation="other_page", conflict_kind="other_page")
    assert ev_l3["walk_valid"] == 0 and ev_l3["retry"] == 1
    lane3_expected["foreign_page_lane3"] = walk_exp(
        ev_l3, ("valid", "retry"))
    lane3_actual["foreign_page_lane3"] = walk_obs(
        rec_l3, 3, ("valid", "retry"))
    ut_check("M-CONFLICT-LANE3", expected=lane3_expected,
             actual=lane3_actual)
    await env.finish(observe_cycles=1)
