"""Accepted-request and context-initialization scenarios (FG-ACCEPT).

Each test drives a legally constructed request through the real PTW DUT and
compares the observable result against independent models derived from
``PTW/component_spec.md``.  Scenario tags link every node to the verification
specification in ``ut_project/docs/spec/verification/PTW.md``.
"""

import pytest

from suites.memblock.mmu.testbenches.ptw.transactions import HResponse, PtwRequest, Stage1Entry
from suites.memblock.mmu.testbenches.ptw.tests.ptw_helpers import (
    fresh_reset,
    generated_response,
    leaf_flags,
    level_aligned_leaf_ppn,
    leaf_pte,
    read_pte_address,
    response_projection,
    reuse_response,
    stage1_guest_ppn,
    trace_at,
)


async def _run_one(env, request, *, kind="resp", timeout=120):
    start_trace = len(env.trace)
    start_mem = len(env.mem_requests)
    start_h = len(env.h_requests)
    start_bm = len(env.bitmap_requests)
    accept = await env.send_request(request, timeout_cycles=10)
    response = None
    transfer = None
    if kind == "resp":
        response = await env.receive_response(timeout_cycles=timeout)
    else:
        transfer = await env.receive_ll(timeout_cycles=timeout)
    await env.step(1)
    return {
        "start_trace": start_trace,
        "accept": accept,
        "response": response,
        "transfer": transfer,
        "mem_requests": env.mem_requests[start_mem:],
        "h_requests": env.h_requests[start_h:],
        "bitmap_requests": env.bitmap_requests[start_bm:],
    }


def _first_mem_observation(obs):
    mem = obs["mem_requests"][0]
    entry = trace_at(env_trace_holder["env"], obs["start_trace"], mem["edge"])
    accept_next = trace_at(
        env_trace_holder["env"], obs["start_trace"], obs["accept"].accept_edge + 1
    )
    return {
        "mem_addr": entry["mem_addr"],
        "pmp_addr": entry["pmp_addr"],
        "start_level": accept_next["refill_level"],
    }


# Small indirection so the helper above can read env.trace without threading it
# through every call site.
env_trace_holder = {"env": None}


async def _case_leaf(
    env,
    *,
    s2xlate,
    source,
    vpn,
    csr,
    start_level,
    l2_hit=0,
    l3_hit=0,
    ppn=0,
    use_leaf_ppe=None,
    jmp_bitmap_check=0,
    sp_level=0,
    bitmap_pte=0,
    stage1_hit=0,
    pteidx_slot=0,
    not_super=0,
    entries=None,
):
    env_trace_holder["env"] = env
    pte = leaf_pte(ppn=level_aligned_leaf_ppn(start_level))
    if use_leaf_ppe is not None:
        pte = use_leaf_ppe
    request = PtwRequest(
        vpn=vpn,
        s2xlate=s2xlate,
        source=source,
        l2_hit=l2_hit,
        l3_hit=l3_hit,
        ppn=ppn,
        stage1_hit=stage1_hit,
        entries=entries or [Stage1Entry() for _ in range(8)],
        pteidx_slot=pteidx_slot,
        not_super=not_super,
        jmp_bitmap_check=jmp_bitmap_check,
        bitmap_pte=bitmap_pte,
        sp_level=sp_level,
    )
    await fresh_reset(env, csr=csr, mem_read=lambda addr, p=pte: p)
    obs = await _run_one(env, request)
    obs["mem_obs"] = _first_mem_observation(obs)
    obs["request"] = request
    obs["pte"] = pte
    return obs


def _selected_asid(csr, s2xlate):
    return csr.get("vsatp_asid", 0) if s2xlate != 0 else csr.get("satp_asid", 0)


def _selected_vmid(csr):
    return csr.get("hgatp_vmid", 0) & 0x3FFF


def _direct_leaf_csr(*, s2xlate, level, satp_mode=0, vsatp_mode=0, satp_ppn=0x1000,
                     vsatp_ppn=0x2000, satp_asid=0x11, vsatp_asid=0x22,
                     hgatp_mode=0, hgatp_vmid=0x33):
    return {
        "satp_mode": satp_mode,
        "satp_ppn": satp_ppn,
        "satp_asid": satp_asid,
        "vsatp_mode": vsatp_mode,
        "vsatp_ppn": vsatp_ppn,
        "vsatp_asid": vsatp_asid,
        "hgatp_mode": hgatp_mode,
        "hgatp_vmid": hgatp_vmid,
    }


def _direct_leaf_expected(obs, csr, *, start_level, l2_hit=0, l3_hit=0, ppn=0,
                          vpn=None, req_asid=None):
    request = obs["request"]
    s2xlate = request.s2xlate
    pte = obs["pte"]
    asid = _selected_asid(csr, s2xlate) if req_asid is None else req_asid
    vmid = _selected_vmid(csr)
    return generated_response(
        source=request.source,
        s2xlate=s2xlate,
        pte=pte,
        level=start_level,
        vpn=request.vpn if vpn is None else vpn,
        asid=asid,
        vmid=vmid,
        resp_level=start_level,
    )


def _selected_mode(csr, s2xlate):
    return csr.get("vsatp_mode", 0) if s2xlate != 0 else csr.get("satp_mode", 0)


# ---------------------------------------------------------------------------
# S-ACCEPT-ONE-IDLE-TARGET-BP
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-ONE-IDLE-TARGET-BP")
async def test_accept_one_idle_target_backpressure(uca_ptw_env, ut_check):
    env = uca_ptw_env
    await fresh_reset(
        env,
        csr={"satp_ppn": 0x1000, "satp_asid": 0x1234},
        mem_read=lambda addr: leaf_pte(ppn=level_aligned_leaf_ppn(2)),
    )
    env.mem.ready_policy = 0
    env.h.ready_policy = 0
    env.bitmap.ready_policy = 0
    env.ll.ready_policy = 0
    env.resp.ready_policy = 0
    start = len(env.trace)
    assert env.output_value("io_req_ready") == 1
    request = PtwRequest(vpn=0x00402010, s2xlate=0, source=1)
    offer = env.offer_request(request)
    accept = await env.wait_accepted(timeout_cycles=5)
    await env.step(1)
    accept_entry = trace_at(env, start, offer.offer_edge)
    occupied_entry = trace_at(env, start, accept.accept_edge + 1)

    ut_check(
        "M-ACCEPT-ONE-05",
        expected={
            "target_ready_at_accept": {
                "mem": 0,
                "h": 0,
                "bitmap": 0,
                "ll": 0,
                "resp": 0,
            },
            "req_ready_before_accept": 1,
            "accepted_on_offer_edge": True,
            "accept_count": 1,
            "req_ready_after_accept": 0,
        },
        actual={
            "target_ready_at_accept": {
                "mem": accept_entry["mem_req_ready"],
                "h": accept_entry["hptw_req_ready"],
                "bitmap": accept_entry["bitmap_req_ready"],
                "ll": accept_entry["llptw_ready"],
                "resp": accept_entry["resp_ready"],
            },
            "req_ready_before_accept": accept_entry["req_ready"],
            "accepted_on_offer_edge": accept.accept_edge == offer.offer_edge,
            "accept_count": len(env.req_accepts),
            "req_ready_after_accept": occupied_entry["req_ready"],
        },
    )

    env.mem.ready_policy = 1
    env.h.ready_policy = 1
    env.bitmap.ready_policy = 1
    env.ll.ready_policy = 1
    env.resp.ready_policy = 1
    await env.receive_response(timeout_cycles=120)
    await env.step(1)
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-ACCEPT-INIT-ROOT-LEVEL
# ---------------------------------------------------------------------------
async def _run_direct_cfg(env, **kwargs):
    csr = kwargs.pop("csr")
    vpn = kwargs.pop("vpn", 0x00402010)
    s2xlate = kwargs.pop("s2xlate", 0)
    source = kwargs.pop("source", 1)
    l2_hit = kwargs.pop("l2_hit", 0)
    l3_hit = kwargs.pop("l3_hit", 0)
    req_ppn = kwargs.pop("ppn", 0)
    start_level = kwargs.pop("start_level")
    return await _case_leaf(
        env,
        s2xlate=s2xlate,
        source=source,
        vpn=vpn,
        csr=csr,
        start_level=start_level,
        l2_hit=l2_hit,
        l3_hit=l3_hit,
        ppn=req_ppn,
    )


def _cfg_mem_addr(csr, s2xlate, vpn, l2_hit, l3_hit, req_ppn, default_level):
    mode = csr.get("vsatp_mode", 0) if s2xlate != 0 else csr.get("satp_mode", 0)
    root = csr.get("vsatp_ppn", 0) if s2xlate != 0 else csr.get("satp_ppn", 0)
    if l2_hit:
        level = 1
        page = req_ppn
    elif mode == 9 and l3_hit:
        level = 2
        page = req_ppn
    elif mode == 9:
        level = 3
        page = root
    else:
        level = 2
        page = root
    return read_pte_address(level, vpn, page), level


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-INIT-ROOT-LEVEL")
async def test_accept_init_root_level(uca_ptw_env, ut_check):
    """M-ACCEPT-INIT-01: s2xlate!=0 selects vsatp root, else satp root."""
    env = uca_ptw_env
    vpn = 0x00402010
    csr0 = _direct_leaf_csr(
        s2xlate=0, level=2, satp_ppn=0x1000, vsatp_ppn=0x2000,
        satp_asid=0x1111, vsatp_asid=0x2222, hgatp_mode=8, hgatp_vmid=0x44,
    )
    obs0 = await _run_direct_cfg(env, csr=csr0, s2xlate=0, vpn=vpn, start_level=2)
    exp0_mem = read_pte_address(2, vpn, 0x1000)

    csr1 = dict(csr0, vsatp_ppn=0x2000)
    obs1 = await _run_direct_cfg(env, csr=csr1, s2xlate=1, vpn=vpn, start_level=2)
    exp1_mem = read_pte_address(2, vpn, 0x2000)

    # mode 2: ppn fallback in the generated response uses the selected vsatp root
    hresp = HResponse(
        tag=0x123, vmid=0x44, n=0, pbmt=0, ppn=0x9000,
        perm_d=1, perm_a=1, perm_x=1, perm_w=1, perm_r=1, level=2, gpf=0, gaf=0,
    )
    await fresh_reset(env, csr=csr0)
    env.h.enqueue_response(hresp)
    req2 = PtwRequest(vpn=vpn, s2xlate=2, source=1)
    obs2 = await _run_one(env, req2)
    exp2_ppn = (0x2000 >> 3) & ((1 << 41) - 1)

    # mode 3: first intermediate H gvpn is the selected vsatp root ppn
    await fresh_reset(env, csr=csr0, mem_read=lambda addr: 0)
    env.h.enqueue_response(hresp)
    req3 = PtwRequest(vpn=vpn, s2xlate=3, source=1)
    obs3 = await _run_one(env, req3)
    obs3_h = obs3["h_requests"][0]

    expected = [
        {"case": "mode0_satp", "mem_addr": exp0_mem, "asid": 0x1111},
        {"case": "mode1_vsatp", "mem_addr": exp1_mem, "asid": 0x2222},
        {"case": "mode2_vsatp_ppn_fallback", "ppn": exp2_ppn, "s2xlate": 2},
        {"case": "mode3_vsatp_root", "h_gvpn": 0x2000, "h_source": 1},
    ]
    actual = [
        {"case": "mode0_satp", "mem_addr": obs0["mem_obs"]["mem_addr"], "asid": obs0["response"].entries[0]["asid"]},
        {"case": "mode1_vsatp", "mem_addr": obs1["mem_obs"]["mem_addr"], "asid": obs1["response"].entries[0]["asid"]},
        {"case": "mode2_vsatp_ppn_fallback", "ppn": obs2["response"].entries[0]["ppn"], "s2xlate": obs2["response"].s2xlate},
        {"case": "mode3_vsatp_root", "h_gvpn": obs3_h["gvpn"], "h_source": obs3_h["source"]},
    ]
    ut_check("M-ACCEPT-INIT-01", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-INIT-ROOT-LEVEL")
async def test_accept_init_start_level(uca_ptw_env, ut_check):
    """M-ACCEPT-INIT-02: starting level per l2Hit, mode9+l3Hit and default."""
    env = uca_ptw_env
    vpn = 0x00402010
    base = _direct_leaf_csr(
        s2xlate=0, level=2, satp_mode=9, satp_ppn=0x1000, vsatp_ppn=0x2000,
    )
    cases = [
        # (name, csr overrides, s2xlate, l2_hit, l3_hit, expected level)
        ("l2hit", {"satp_mode": 0}, 0, 1, 0, 1),
        ("mode9_l3hit", {"satp_mode": 9}, 0, 0, 1, 2),
        ("mode9_miss", {"satp_mode": 9}, 0, 0, 0, 3),
        ("non_mode9_default", {"satp_mode": 0}, 0, 0, 1, 2),
    ]
    expected = []
    actual = []
    for name, overrides, s2xlate, l2_hit, l3_hit, expected_level in cases:
        csr = dict(base, **overrides)
        obs = await _run_direct_cfg(
            env, csr=csr, s2xlate=s2xlate, vpn=vpn, l2_hit=l2_hit, l3_hit=l3_hit,
            start_level=expected_level,
        )
        addr, _ = _cfg_mem_addr(csr, s2xlate, vpn, l2_hit, l3_hit, 0, expected_level)
        expected.append(
            {"case": name, "start_level": expected_level, "mem_addr": addr}
        )
        actual.append(
            {
                "case": name,
                "start_level": obs["mem_obs"]["start_level"],
                "mem_addr": obs["mem_obs"]["mem_addr"],
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-ACCEPT-INIT-02", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-INIT-ROOT-LEVEL")
async def test_accept_init_ppn_source(uca_ptw_env, ut_check):
    """M-ACCEPT-INIT-03: l2Hit or mode9+l3Hit uses request ppn, else root ppn."""
    env = uca_ptw_env
    vpn = 0x00402010
    req_ppn = 0x3000
    root_ppn = 0x1000
    base = _direct_leaf_csr(
        s2xlate=0, level=2, satp_mode=9, satp_ppn=root_ppn, vsatp_ppn=0x2000,
    )
    cases = [
        ("l2hit_req_ppn", {"satp_mode": 0}, 1, 0, 1, 0x3000),
        ("mode9_l3hit_req_ppn", {"satp_mode": 9}, 0, 1, 2, 0x3000),
        ("mode9_miss_root_ppn", {"satp_mode": 9}, 0, 0, 3, root_ppn),
        ("non_mode9_ignores_l3hit", {"satp_mode": 0}, 0, 1, 2, root_ppn),
    ]
    expected = []
    actual = []
    for name, overrides, l2_hit, l3_hit, expected_level, expected_page in cases:
        csr = dict(base, **overrides)
        obs = await _run_direct_cfg(
            env, csr=csr, s2xlate=0, vpn=vpn, l2_hit=l2_hit, l3_hit=l3_hit,
            ppn=req_ppn, start_level=expected_level,
        )
        addr = read_pte_address(expected_level, vpn, expected_page)
        expected.append({"case": name, "mem_addr": addr})
        actual.append({"case": name, "mem_addr": obs["mem_obs"]["mem_addr"]})
        await env.finish(observe_cycles=1)
    ut_check("M-ACCEPT-INIT-03", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-INIT-ROOT-LEVEL")
async def test_accept_init_mode2_zero_extend_vpn(uca_ptw_env, ut_check):
    """M-ACCEPT-INIT-04: normal mode 2 uses the zero-extended VPN as guest page."""
    env = uca_ptw_env
    vpn = 0x00402010
    csr = _direct_leaf_csr(
        s2xlate=0, level=2, satp_ppn=0x1000, vsatp_ppn=0x2000,
        vsatp_asid=0x2222, hgatp_mode=8, hgatp_vmid=0x77,
    )
    hresp = HResponse(
        tag=0x345, vmid=0x77, n=0, pbmt=1, ppn=0x7000,
        perm_d=1, perm_a=1, perm_x=0, perm_w=0, perm_r=1, level=1, gpf=0, gaf=0,
    )
    await fresh_reset(env, csr=csr)
    env.h.enqueue_response(hresp)
    request = PtwRequest(vpn=vpn, s2xlate=2, source=2, l2_hit=0, l3_hit=0, ppn=0)
    obs = await _run_one(env, request)
    hreq = obs["h_requests"][0]
    expected = {
        "h_request_count": 1,
        "h_gvpn": vpn,
        "h_source": 2,
        "s2xlate": 2,
        "gpf": 0,
    }
    actual = {
        "h_request_count": len(obs["h_requests"]),
        "h_gvpn": hreq["gvpn"],
        "h_source": hreq["source"],
        "s2xlate": obs["response"].s2xlate,
        "gpf": obs["response"].gpf,
    }
    ut_check("M-ACCEPT-INIT-04", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# S-ACCEPT-INIT-JUMP
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-INIT-JUMP")
async def test_accept_init_jump(uca_ptw_env, ut_check):
    """M-ACCEPT-INIT-05: jump initializes from cached PTE and SPlevel."""
    env = uca_ptw_env
    vpn_jump = 0x00A4C010
    cached_pte = leaf_pte(ppn=level_aligned_leaf_ppn(1))
    csr = _direct_leaf_csr(
        s2xlate=0, level=2, satp_ppn=0x1000, vsatp_ppn=0x2000,
        satp_asid=0x1234, hgatp_vmid=0x55,
    )
    req_jump = PtwRequest(
        vpn=vpn_jump,
        s2xlate=0,
        source=1,
        jmp_bitmap_check=1,
        bitmap_pte=cached_pte,
        sp_level=1,
    )
    await fresh_reset(env, csr=csr, mem_read=lambda addr: 0)
    obs_jump = await _run_one(env, req_jump)
    jump_bm = obs_jump["bitmap_requests"]
    expected_jump = generated_response(
        source=1,
        s2xlate=0,
        pte=cached_pte,
        level=1,
        vpn=vpn_jump,
        asid=0x1234,
        vmid=0x55,
        resp_level=1,
    )

    # Non-jump control: the cached jump PTE must not leak into a normal walk.
    vpn_norm = 0x00080010
    live_pte = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    req_norm = PtwRequest(
        vpn=vpn_norm,
        s2xlate=0,
        source=2,
        jmp_bitmap_check=0,
        bitmap_pte=cached_pte,
        sp_level=1,
    )
    await fresh_reset(env, csr=csr, mem_read=lambda addr: live_pte)
    obs_norm = await _run_one(env, req_norm)
    expected_norm = generated_response(
        source=2,
        s2xlate=0,
        pte=live_pte,
        level=2,
        vpn=vpn_norm,
        asid=0x1234,
        vmid=0x55,
        resp_level=2,
    )

    expected = {
        "jump_bm_count": 1,
        "jump_bm_fields": {
            "bmppn": (cached_pte >> 10) & ((1 << 36) - 1),
            "vpn": vpn_jump,
            "level": 1,
            "s2xlate": 0,
            "n": (cached_pte >> 63) & 1,
        },
        "jump_response": expected_jump,
        "jump_hom": [len(obs_jump["h_requests"])],
        "normal_response": expected_norm,
        "normal_hom": [len(obs_norm["h_requests"]), len(obs_norm["bitmap_requests"])],
    }
    actual = {
        "jump_bm_count": len(jump_bm),
        "jump_bm_fields": {
            "bmppn": jump_bm[0]["bmppn"],
            "vpn": jump_bm[0]["vpn"],
            "level": jump_bm[0]["level"],
            "s2xlate": jump_bm[0]["s2xlate"],
            "n": jump_bm[0]["n"],
        } if jump_bm else {},
        "jump_response": response_projection(obs_jump["response"]),
        "jump_hom": [len(obs_jump["h_requests"])],
        "normal_response": response_projection(obs_norm["response"]),
        "normal_hom": [len(obs_norm["h_requests"]), len(obs_norm["bitmap_requests"])],
    }
    ut_check("M-ACCEPT-INIT-05", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# S-ACCEPT-MODE-GATE
# ---------------------------------------------------------------------------
async def _run_mode2_response(env, csr, *, vpn=0x00402010, source=1, jmp=0,
                              sp_level=0, bitmap_pte=0, hresp=None):
    if hresp is None:
        hresp = HResponse(
            tag=0x123, vmid=csr.get("hgatp_vmid", 0) & 0x3FFF, n=0, pbmt=0,
            ppn=0x9000, perm_d=1, perm_a=1, perm_x=1, perm_w=1, perm_r=1,
            level=2, gpf=0, gaf=0,
        )
    await fresh_reset(env, csr=csr)
    env.h.enqueue_response(hresp)
    request = PtwRequest(
        vpn=vpn, s2xlate=2, source=source,
        jmp_bitmap_check=jmp, sp_level=sp_level, bitmap_pte=bitmap_pte,
    )
    return await _run_one(env, request)


async def _run_mode3_fault(env, csr, *, vpn=0x00402010, source=1, hresp=None):
    if hresp is None:
        hresp = HResponse(
            tag=0x234, vmid=csr.get("hgatp_vmid", 0) & 0x3FFF, n=0, pbmt=0,
            ppn=0x8000, perm_d=1, perm_a=1, perm_x=1, perm_w=1, perm_r=1,
            level=2, gpf=0, gaf=0,
        )
    await fresh_reset(env, csr=csr, mem_read=lambda addr: 0)
    env.h.enqueue_response(hresp)
    request = PtwRequest(vpn=vpn, s2xlate=3, source=source)
    return await _run_one(env, request)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-MODE-GATE")
async def test_accept_mode_gate(uca_ptw_env, ut_check):
    """M-ACCEPT-MODE-01: non-mode9 ignores l3Hit while mode9 uses three-level start."""
    env = uca_ptw_env
    vpn = 0x00402010
    req_ppn = 0x3000
    root_ppn = 0x1000
    cases = [
        ("non_mode9_l3hit_ignored", {"satp_mode": 0}, 1, 2, root_ppn),
        ("mode9_l3hit_start2", {"satp_mode": 9}, 1, 2, req_ppn),
        ("mode9_nohit_start3", {"satp_mode": 9}, 0, 3, root_ppn),
    ]
    expected = []
    actual = []
    for name, overrides, l3_hit, level, page in cases:
        csr = _direct_leaf_csr(
            s2xlate=0, level=level, satp_mode=overrides["satp_mode"],
            satp_ppn=root_ppn, vsatp_ppn=0x2000,
        )
        obs = await _run_direct_cfg(
            env, csr=csr, s2xlate=0, vpn=vpn, l3_hit=l3_hit, ppn=req_ppn,
            start_level=level,
        )
        expected.append(
            {
                "case": name,
                "start_level": level,
                "mem_addr": read_pte_address(level, vpn, page),
            }
        )
        actual.append(
            {
                "case": name,
                "start_level": obs["mem_obs"]["start_level"],
                "mem_addr": obs["mem_obs"]["mem_addr"],
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-ACCEPT-MODE-01", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-MODE-GATE")
async def test_accept_mode_gate_jump_mask(uca_ptw_env, ut_check):
    """M-ACCEPT-MODE-02: s2xlate=2 masks the jump snapshot and its BM path."""
    env = uca_ptw_env
    vpn = 0x00402010
    csr = _direct_leaf_csr(
        s2xlate=0, level=2, satp_ppn=0x1000, vsatp_ppn=0x2000,
        vsatp_asid=0x2222, hgatp_mode=8, hgatp_vmid=0x77,
    )
    cached_pte = leaf_pte(ppn=level_aligned_leaf_ppn(1))
    obs = await _run_mode2_response(
        env, csr, vpn=vpn, source=1, jmp=1, sp_level=1, bitmap_pte=cached_pte,
    )
    hreq = obs["h_requests"][0]
    expected = {
        "bitmap_request_count": 0,
        "h_request_count": 1,
        "h_gvpn": vpn,
        "h_source": 1,
        "response_s2xlate": 2,
        "response_pf": [0] * 8,
    }
    actual = {
        "bitmap_request_count": len(obs["bitmap_requests"]),
        "h_request_count": len(obs["h_requests"]),
        "h_gvpn": hreq["gvpn"],
        "h_source": hreq["source"],
        "response_s2xlate": obs["response"].s2xlate,
        "response_pf": [entry["pf"] for entry in obs["response"].entries],
    }
    ut_check("M-ACCEPT-MODE-02", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-MODE-GATE")
async def test_accept_mode_gate_mode_map(uca_ptw_env, ut_check):
    """M-ACCEPT-MODE-03: s2xlate 0/1/2/3 map to normal/S1-only/S2-only/combined."""
    env = uca_ptw_env
    vpn = 0x00402010
    base_csr = _direct_leaf_csr(
        s2xlate=0, level=2, satp_ppn=0x1000, vsatp_ppn=0x2000,
        satp_asid=0x11, vsatp_asid=0x22, hgatp_mode=8, hgatp_vmid=0x33,
    )
    obs0 = await _run_direct_cfg(env, csr=base_csr, s2xlate=0, vpn=vpn, start_level=2)
    obs1 = await _run_direct_cfg(env, csr=base_csr, s2xlate=1, vpn=vpn, start_level=2)
    obs2 = await _run_mode2_response(env, base_csr, vpn=vpn, source=1)
    obs3 = await _run_mode3_fault(env, base_csr, vpn=vpn, source=1)
    expected = [
        {"mode": 0, "resp_s2xlate": 0, "h_requests": 0, "bitmap_requests": 0},
        {"mode": 1, "resp_s2xlate": 1, "h_requests": 0, "bitmap_requests": 0},
        {"mode": 2, "resp_s2xlate": 2, "h_requests": 1, "bitmap_requests": 0},
        {"mode": 3, "resp_s2xlate": 3, "h_requests": 1, "bitmap_requests": 0},
    ]
    actual = [
        {"mode": 0, "resp_s2xlate": obs0["response"].s2xlate,
         "h_requests": len(obs0["h_requests"]), "bitmap_requests": len(obs0["bitmap_requests"])},
        {"mode": 1, "resp_s2xlate": obs1["response"].s2xlate,
         "h_requests": len(obs1["h_requests"]), "bitmap_requests": len(obs1["bitmap_requests"])},
        {"mode": 2, "resp_s2xlate": obs2["response"].s2xlate,
         "h_requests": len(obs2["h_requests"]), "bitmap_requests": len(obs2["bitmap_requests"])},
        {"mode": 3, "resp_s2xlate": obs3["response"].s2xlate,
         "h_requests": len(obs3["h_requests"]), "bitmap_requests": len(obs3["bitmap_requests"])},
    ]
    ut_check("M-ACCEPT-MODE-03", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-MODE-GATE")
async def test_accept_mode_gate_paths(uca_ptw_env, ut_check):
    """M-ACCEPT-MODE-04: mode1 no H; mode2/3 two-stage; mode0/1 bitmap path."""
    env = uca_ptw_env
    vpn = 0x00402010
    bm_csr = _direct_leaf_csr(
        s2xlate=0, level=2, satp_ppn=0x1000, vsatp_ppn=0x2000,
        vsatp_asid=0x22, hgatp_mode=8, hgatp_vmid=0x33,
    )
    bm_csr["bme"] = 1
    bm_csr["cmode"] = 0
    obs0 = await _run_direct_cfg(env, csr=bm_csr, s2xlate=0, vpn=vpn, start_level=2)
    obs1 = await _run_direct_cfg(env, csr=bm_csr, s2xlate=1, vpn=vpn, start_level=2)
    obs2 = await _run_mode2_response(env, bm_csr, vpn=vpn, source=1)
    obs3 = await _run_mode3_fault(env, bm_csr, vpn=vpn, source=1)
    expected = [
        {"mode": 0, "bitmap_path": True, "h_requested": False},
        {"mode": 1, "bitmap_path": True, "h_requested": False},
        {"mode": 2, "bitmap_path": False, "h_requested": True},
        {"mode": 3, "bitmap_path": False, "h_requested": True},
    ]
    actual = [
        {"mode": 0, "bitmap_path": len(obs0["bitmap_requests"]) == 1,
         "h_requested": len(obs0["h_requests"]) > 0},
        {"mode": 1, "bitmap_path": len(obs1["bitmap_requests"]) == 1,
         "h_requested": len(obs1["h_requests"]) > 0},
        {"mode": 2, "bitmap_path": len(obs2["bitmap_requests"]) == 1,
         "h_requested": len(obs2["h_requests"]) > 0},
        {"mode": 3, "bitmap_path": len(obs3["bitmap_requests"]) == 1,
         "h_requested": len(obs3["h_requests"]) > 0},
    ]
    ut_check("M-ACCEPT-MODE-04", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# S-ACCEPT-STAGE1-REUSE
# ---------------------------------------------------------------------------
def _distinct_entries():
    entries = []
    for slot in range(8):
        entries.append(
            Stage1Entry(
                tag=0x100000 + slot * 0x11111,
                asid=0x100 + slot,
                vmid=slot,
                n=0,
                pbmt=slot & 0x3,
                perm_d=1,
                perm_a=1,
                perm_g=slot & 1,
                perm_u=1,
                perm_x=(slot >> 1) & 1,
                perm_w=(slot >> 2) & 1,
                perm_r=1,
                level=slot & 0x3,
                v=1,
                ppn=0x0200000 + slot * 0x1000,
                ppn_low=slot & 0x7,
                pf=0,
                cf=slot & 1,
            )
        )
    return entries


def _stage1_request(slot, *, vpn=0x00402010, source=1, not_super=0, entries=None, s2xlate=0):
    return PtwRequest(
        vpn=vpn,
        s2xlate=s2xlate,
        source=source,
        stage1_hit=1,
        entries=entries or _distinct_entries(),
        pteidx_slot=slot,
        not_super=not_super,
    )


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-STAGE1-REUSE")
async def test_accept_stage1_reuse_select(uca_ptw_env, ut_check):
    """M-ACCEPT-STAGE1-01: one-hot pteidx selects exactly one slot."""
    env = uca_ptw_env
    entries = _distinct_entries()
    expected = []
    actual = []
    for slot in range(8):
        request = _stage1_request(slot, source=1 + (slot % 3), entries=entries)
        await fresh_reset(env, csr={"hgatp_mode": 0})
        obs = await _run_one(env, request)
        hreq = obs["h_requests"][0]
        expected.append(
            {
                "slot": slot,
                "h_gvpn": stage1_guest_ppn(entries[slot], slot),
                "resp_pteidx": 1 << slot,
            }
        )
        actual.append(
            {
                "slot": slot,
                "h_gvpn": hreq["gvpn"],
                "resp_pteidx": obs["response"].pteidx,
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-ACCEPT-STAGE1-01", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-STAGE1-REUSE")
async def test_accept_stage1_reuse(uca_ptw_env, ut_check):
    """M-ACCEPT-STAGE1-02: reuse response preserves all slots and identifiers."""
    env = uca_ptw_env
    entries = _distinct_entries()
    expected = []
    actual = []
    for slot, not_super, source in ((0, 0, 1), (3, 1, 2), (7, 1, 3)):
        request = _stage1_request(slot, source=source, not_super=not_super, entries=entries)
        await fresh_reset(env)
        obs = await _run_one(env, request)
        expected.append(
            reuse_response(
                request=request,
                source=source,
                s2xlate=request.s2xlate,
                pteidx_mask=1 << slot,
            )
        )
        actual.append(response_projection(obs["response"]))
        await env.finish(observe_cycles=1)
    ut_check("M-ACCEPT-STAGE1-02", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-STAGE1-REUSE")
async def test_accept_stage1_gpa_rebuild(uca_ptw_env, ut_check):
    """M-ACCEPT-STAGE1-03: guest page number rebuild for level 0..3 and N=0/1."""
    env = uca_ptw_env
    expected = []
    actual = []
    for level in range(4):
        for n in (0, 1):
            slot = (level * 2 + n) % 8
            entries = _distinct_entries()
            entries[slot] = Stage1Entry(
                tag=0x1ABCDEF + slot,
                asid=0x10 + slot,
                vmid=slot,
                n=n,
                pbmt=slot & 0x3,
                perm_d=1, perm_a=1, perm_g=0, perm_u=1,
                perm_x=1, perm_w=1, perm_r=1,
                level=level,
                v=1,
                ppn=0x0080000 + slot * 0x1000,
                ppn_low=slot & 0x7,
                pf=0,
                cf=0,
            )
            request = _stage1_request(slot, source=1, entries=entries)
            await fresh_reset(env)
            obs = await _run_one(env, request)
            hreq = obs["h_requests"][0]
            expected.append(
                {
                    "level": level,
                    "n": n,
                    "slot": slot,
                    "h_gvpn": stage1_guest_ppn(entries[slot], slot),
                }
            )
            actual.append(
                {
                    "level": level,
                    "n": n,
                    "slot": slot,
                    "h_gvpn": hreq["gvpn"],
                }
            )
            await env.finish(observe_cycles=1)
    ut_check("M-ACCEPT-STAGE1-03", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-STAGE1-REUSE")
async def test_accept_stage1_vpn_update(uca_ptw_env, ut_check):
    """M-ACCEPT-STAGE1-04: normal/jump update VPN, pure stage1 hit does not."""
    env = uca_ptw_env
    vpn_first = 0x00402015  # low bits deliberately differ from the hit slot
    vpn_stage1 = 0x00000021
    slot = 1
    entries = _distinct_entries()

    csr = _direct_leaf_csr(
        s2xlate=0, level=2, satp_ppn=0x1000, vsatp_ppn=0x2000, satp_asid=0x1234,
    )
    await fresh_reset(
        env,
        csr=csr,
        mem_read=lambda addr: leaf_pte(ppn=level_aligned_leaf_ppn(2)),
    )
    first = PtwRequest(vpn=vpn_first, s2xlate=0, source=1)
    await env.send_request(first, timeout_cycles=10)
    await env.receive_response(timeout_cycles=120)
    await env.step(1)

    start_trace = len(env.trace)
    stage1 = _stage1_request(slot, vpn=vpn_stage1, source=2, not_super=1, entries=entries)
    accept = await env.send_request(stage1, timeout_cycles=10)
    await env.step(1)
    after_stage1 = trace_at(env, start_trace, accept.accept_edge + 1)
    resp_stage1 = await env.receive_response(timeout_cycles=120)
    await env.step(1)

    # Jump request updates the stored VPN to the new jump VPN.
    vpn_jump = 0x00C0D010
    cached_pte = leaf_pte(ppn=level_aligned_leaf_ppn(1))
    await fresh_reset(env, csr=csr)
    jump_start = len(env.trace)
    jump = PtwRequest(
        vpn=vpn_jump,
        s2xlate=0,
        source=3,
        jmp_bitmap_check=1,
        bitmap_pte=cached_pte,
        sp_level=1,
    )
    jump_accept = await env.send_request(jump, timeout_cycles=10)
    await env.step(1)
    after_jump = trace_at(env, jump_start, jump_accept.accept_edge + 1)
    await env.receive_response(timeout_cycles=120)
    await env.step(1)

    expected = [
        {
            "case": "pure_stage1_after_normal",
            "refill_vpn": vpn_first,
            "refill_source": 2,
            "refill_s2xlate": 0,
            "resp_pteidx": 1 << slot,
        },
        {
            "case": "jump_updates_vpn",
            "refill_vpn": vpn_jump,
            "refill_source": 3,
            "refill_s2xlate": 0,
        },
    ]
    actual = [
        {
            "case": "pure_stage1_after_normal",
            "refill_vpn": after_stage1["refill_vpn"],
            "refill_source": after_stage1["refill_source"],
            "refill_s2xlate": after_stage1["refill_s2xlate"],
            "resp_pteidx": resp_stage1.pteidx,
        },
        {
            "case": "jump_updates_vpn",
            "refill_vpn": after_jump["refill_vpn"],
            "refill_source": after_jump["refill_source"],
            "refill_s2xlate": after_jump["refill_s2xlate"],
        },
    ]
    ut_check("M-ACCEPT-STAGE1-04", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# Single-cycle REQ wait and post-LL next-cycle acceptance
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-ONE-SEQUENCE", "S-RESULT-LL-HANDOFF")
async def test_accept_one_post_ll_and_single_cycle_req_wait(uca_ptw_env, ut_check):
    """M-ACCEPT-ONE-03/04: one-cycle REQ wait on consume and accept after LL."""
    env = uca_ptw_env
    vpn = 0x00402010
    leaf = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    csr = _direct_leaf_csr(
        s2xlate=0, level=2, satp_ppn=0x1000, satp_asid=0x1234, hgatp_vmid=0x33
    )

    # Part 1: offer a second request on the response consume edge.
    await fresh_reset(env, csr=csr, mem_read=lambda addr: leaf)
    env.resp.ready_policy = 0
    await env.send_request(
        PtwRequest(vpn=vpn, s2xlate=0, source=1), timeout_cycles=10
    )
    await env.wait_for(
        lambda e: e.output_value("io_resp_valid") == 1,
        timeout_cycles=120,
        name="resp_valid",
    )
    start = len(env.trace)
    env.offer_request(PtwRequest(vpn=vpn, s2xlate=0, source=2))
    env.resp.ready_policy = 1
    accept_b = await env.wait_accepted(timeout_cycles=10)
    resp_a = await env.receive_response(timeout_cycles=5)
    consume_edge = resp_a.sampled_edge
    consume_entry = trace_at(env, start, consume_edge)
    resp_b = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    await env.finish(observe_cycles=1)

    # Part 2: LL handoff frees the entrance on the very next cycle.
    nonleaf = leaf_pte(
        ppn=0x1234,
        flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1),
    )
    await fresh_reset(env, csr=csr, mem_read=lambda addr: nonleaf)
    env.ll.ready_policy = 1
    await env.send_request(
        PtwRequest(vpn=vpn, s2xlate=0, source=3, l2_hit=1, ppn=0x2000),
        timeout_cycles=10,
    )
    transfer = await env.receive_ll(timeout_cycles=120)
    ll_edge = env.ll_transfers[-1]["edge"]
    env.mem.set_read_fn(lambda addr: leaf)
    env.offer_request(PtwRequest(vpn=vpn, s2xlate=0, source=0))
    accept_d = await env.wait_accepted(timeout_cycles=5)
    response_d = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    exp_d = generated_response(
        source=0,
        s2xlate=0,
        pte=leaf,
        level=2,
        vpn=vpn,
        asid=0x1234,
        vmid=0x33,
        resp_level=2,
    )

    ut_check(
        "M-ACCEPT-ONE-03",
        expected=[
            {
                "case": "single_cycle_req_wait",
                "req_valid_on_consume_edge": 1,
                "req_ready_on_consume_edge": 0,
                "b_accept_next_cycle": True,
                "b_source": 2,
            },
            {
                "case": "post_ll_accept",
                "ll_s2xlate": 0,
                "ll_source": 3,
                "d_accept_next_cycle": True,
                "d_response": exp_d,
            },
        ],
        actual=[
            {
                "case": "single_cycle_req_wait",
                "req_valid_on_consume_edge": consume_entry["req_valid"],
                "req_ready_on_consume_edge": consume_entry["req_ready"],
                "b_accept_next_cycle": accept_b.accept_edge == consume_edge + 1,
                "b_source": resp_b.source,
            },
            {
                "case": "post_ll_accept",
                "ll_s2xlate": transfer.s2xlate,
                "ll_source": transfer.source,
                "d_accept_next_cycle": accept_d.accept_edge == ll_edge + 1,
                "d_response": response_projection(response_d),
            },
        ],
    )
