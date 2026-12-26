"""Reproducible constrained-random DUT tests for PTW.

Every test derives its pseudo-random samples from the task's requested native
seed exposed by the fixture plugin (``toffee_ut_seed``); the same seed is
declared to the native DUT by ``conftest.py``.  Expected values come only from
the independent models in ``tests/ptw_helpers.py`` (derived from
``PTW/component_spec.md``), never from DUT observations.
"""

from __future__ import annotations

import random

import pytest

from suites.memblock.mmu.testbenches.ptw.transactions import HResponse, PtwRequest, Stage1Entry
from suites.memblock.mmu.testbenches.ptw.tests.ptw_helpers import (
    MASK36,
    fresh_reset,
    generated_response,
    h_merged_mem_address,
    leaf_flags,
    leaf_pte,
    pte_expected_response,
    read_pte_address,
    response_projection,
    reuse_response,
    stage1_guest_ppn,
    trace_at,
)


def _rng(request):
    seed = request.config.getoption("toffee_ut_seed")
    return random.Random(f"{seed}:{request.node.nodeid}")


def _csr(**overrides):
    base = {
        "satp_mode": 0,
        "satp_asid": 0,
        "satp_ppn": 0,
        "vsatp_mode": 0,
        "vsatp_asid": 0,
        "vsatp_ppn": 0,
        "hgatp_mode": 0,
        "hgatp_vmid": 0,
        "bme": 0,
        "cmode": 0,
        "mpbmte": 0,
        "hpbmte": 0,
    }
    base.update(overrides)
    return base


def _selected_asid(csr, s2xlate):
    return csr["vsatp_asid"] if s2xlate != 0 else csr["satp_asid"]


def _selected_pbmte(csr, s2xlate):
    return csr["mpbmte"] if s2xlate == 0 else csr["hpbmte"]


def _aligned_ppn(rng, level, *, limit_bits=36):
    align = {0: 0, 1: 9, 2: 18, 3: 27}[level]
    slots = 1 << (limit_bits - align)
    return (rng.randrange(slots) << align) & ((1 << limit_bits) - 1)


def _aligned_leaf_with_high(rng, level):
    align = {1: 9, 2: 18, 3: 27}[level]
    high8 = rng.choice([0, rng.randrange(1, 256)])
    low36 = rng.randrange(1 << (36 - align)) << align
    return (high8 << 36) | low36


def _rand_hresp(rng, **overrides):
    def bit():
        return rng.randrange(2)

    data = {
        "tag": rng.getrandbits(38),
        "vmid": rng.getrandbits(14),
        "n": bit(),
        "pbmt": rng.randrange(4),
        "ppn": rng.getrandbits(38),
        "perm_d": bit(),
        "perm_a": bit(),
        "perm_x": bit(),
        "perm_w": bit(),
        "perm_r": bit(),
        "level": rng.randrange(4),
        "gpf": 0,
        "gaf": 0,
    }
    data.update(overrides)
    return HResponse(**data)


def _h_fields(resp):
    return {
        "tag": resp.tag,
        "vmid": resp.vmid,
        "n": resp.n,
        "pbmt": resp.pbmt,
        "ppn": resp.ppn,
        "perm_d": resp.perm_d,
        "perm_a": resp.perm_a,
        "perm_x": resp.perm_x,
        "perm_w": resp.perm_w,
        "perm_r": resp.perm_r,
        "level": resp.level,
    }


def _rand_stage1_entry(rng):
    def bit():
        return rng.randrange(2)

    return Stage1Entry(
        tag=rng.getrandbits(35),
        asid=rng.getrandbits(16),
        vmid=rng.getrandbits(14),
        n=bit(),
        pbmt=rng.randrange(4),
        perm_d=bit(),
        perm_a=bit(),
        perm_g=bit(),
        perm_u=bit(),
        perm_x=bit(),
        perm_w=bit(),
        perm_r=bit(),
        level=rng.randrange(4),
        v=bit(),
        ppn=rng.getrandbits(41),
        ppn_low=rng.randrange(8),
        pf=bit(),
        cf=bit(),
    )


async def _run_dut(
    env,
    request,
    *,
    csr,
    mem_read=None,
    h_responses=None,
    kind="resp",
    timeout=150,
    setup=None,
):
    await fresh_reset(env, csr=csr, mem_read=mem_read)
    if setup is not None:
        setup()
    for hr in (h_responses or []):
        env.h.enqueue_response(hr)
    start = len(env.trace)
    m0 = len(env.mem_requests)
    h0 = len(env.h_requests)
    b0 = len(env.bitmap_requests)
    accept = await env.send_request(request, timeout_cycles=10)
    response = None
    transfer = None
    if kind == "resp":
        response = await env.receive_response(timeout_cycles=timeout)
    else:
        transfer = await env.receive_ll(timeout_cycles=timeout)
    await env.step(1)
    return {
        "start": start,
        "accept": accept,
        "response": response,
        "transfer": transfer,
        "mem_requests": env.mem_requests[m0:],
        "h_requests": env.h_requests[h0:],
        "bitmap_requests": env.bitmap_requests[b0:],
        "trace": env.trace[start:],
    }


def _first_mem_addr(env, obs):
    return trace_at(env, obs["start"], obs["mem_requests"][0]["edge"])["mem_addr"]


def _start_level(env, obs):
    entry = trace_at(env, obs["start"], obs["accept"].accept_edge + 1)
    return entry["refill_level"]


@pytest.mark.api
@pytest.mark.random
@pytest.mark.scenario("S-ACCEPT-STAGE1-REUSE", "S-RESULT-ASSEMBLE-REUSE")
async def test_random_accept_stage1_reuse(uca_ptw_env, ut_check, request):
    env = uca_ptw_env
    rng = _rng(request)
    exp_resp, act_resp = [], []
    exp_sel, act_sel = [], []
    for i in range(6):
        slot = rng.randrange(8)
        source = rng.randrange(4)
        vpn = rng.getrandbits(38)
        not_super = rng.randrange(2)
        entries = [_rand_stage1_entry(rng) for _ in range(8)]
        req = PtwRequest(
            vpn=vpn,
            s2xlate=0,
            source=source,
            stage1_hit=1,
            entries=entries,
            pteidx_slot=slot,
            not_super=not_super,
        )
        csr = _csr(hgatp_mode=0, hgatp_vmid=rng.getrandbits(16))
        obs = await _run_dut(env, req, csr=csr)
        exp_resp.append(
            reuse_response(
                request=req, source=source, s2xlate=0, pteidx_mask=1 << slot
            )
        )
        act_resp.append(response_projection(obs["response"]))
        exp_sel.append(
            {
                "case": i,
                "slot": slot,
                "pteidx": 1 << slot,
                "h_gvpn": stage1_guest_ppn(entries[slot], slot),
            }
        )
        act_sel.append(
            {
                "case": i,
                "slot": slot,
                "pteidx": obs["response"].pteidx,
                "h_gvpn": obs["h_requests"][0]["gvpn"],
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-ACCEPT-STAGE1-01", expected=exp_sel, actual=act_sel)
    ut_check("M-ACCEPT-STAGE1-02", expected=exp_resp, actual=act_resp)
    ut_check("M-ASSEMBLE-03", expected=exp_resp, actual=act_resp)


@pytest.mark.api
@pytest.mark.random
@pytest.mark.scenario("S-ACCEPT-INIT-ROOT-LEVEL")
async def test_random_init_root_level(uca_ptw_env, ut_check, request):
    env = uca_ptw_env
    rng = _rng(request)
    exp_root, act_root = [], []
    exp_level, act_level = [], []
    exp_ppn, act_ppn = [], []
    for i in range(6):
        s2xlate = rng.choice([0, 1])
        mode = rng.choice([0, 8, 9])
        csr = _csr(
            satp_mode=mode,
            vsatp_mode=mode,
            satp_ppn=rng.getrandbits(44),
            vsatp_ppn=rng.getrandbits(44),
            satp_asid=rng.getrandbits(16),
            vsatp_asid=rng.getrandbits(16),
            hgatp_mode=0,
            hgatp_vmid=rng.getrandbits(16),
        )
        hint = rng.choice(["none", "l2", "l3"])
        l2_hit = 1 if hint == "l2" else 0
        l3_hit = 1 if hint == "l3" else 0
        vpn = rng.getrandbits(38)
        source = rng.randrange(4)
        req_ppn = rng.getrandbits(44)
        selected_mode = csr["vsatp_mode"] if s2xlate != 0 else csr["satp_mode"]
        selected_root = csr["vsatp_ppn"] if s2xlate != 0 else csr["satp_ppn"]
        selected_asid = _selected_asid(csr, s2xlate)
        if l2_hit:
            level, page = 1, req_ppn
        elif selected_mode == 9 and l3_hit:
            level, page = 2, req_ppn
        elif selected_mode == 9:
            level, page = 3, selected_root
        else:
            level, page = 2, selected_root
        leaf = leaf_pte(ppn=_aligned_ppn(rng, level))
        req = PtwRequest(
            vpn=vpn,
            s2xlate=s2xlate,
            source=source,
            l2_hit=l2_hit,
            l3_hit=l3_hit,
            ppn=req_ppn,
        )
        obs = await _run_dut(
            env, req, csr=csr, mem_read=lambda addr, _leaf=leaf: _leaf
        )
        addr = _first_mem_addr(env, obs)
        start_level = _start_level(env, obs)
        exp_resp = generated_response(
            source=source,
            s2xlate=s2xlate,
            pte=leaf,
            level=level,
            vpn=vpn,
            asid=selected_asid,
            vmid=csr["hgatp_vmid"] & 0x3FFF,
            resp_level=level,
        )
        exp_root.append(
            {"case": i, "mem_addr": read_pte_address(level, vpn, page), "asid": selected_asid}
        )
        act_root.append(
            {"case": i, "mem_addr": addr, "asid": obs["response"].entries[0]["asid"]}
        )
        exp_level.append(
            {
                "case": i,
                "start_level": level,
                "mem_addr": read_pte_address(level, vpn, page),
                "response": exp_resp,
            }
        )
        act_level.append(
            {
                "case": i,
                "start_level": start_level,
                "mem_addr": addr,
                "response": response_projection(obs["response"]),
            }
        )
        exp_ppn.append(
            {"case": i, "mem_addr": read_pte_address(level, vpn, page)}
        )
        act_ppn.append({"case": i, "mem_addr": addr})
        await env.finish(observe_cycles=1)
    ut_check("M-ACCEPT-INIT-01", expected=exp_root, actual=act_root)
    ut_check("M-ACCEPT-INIT-02", expected=exp_level, actual=act_level)
    ut_check("M-ACCEPT-INIT-03", expected=exp_ppn, actual=act_ppn)


@pytest.mark.api
@pytest.mark.random
@pytest.mark.scenario("S-ACCEPT-INIT-JUMP")
async def test_random_init_jump(uca_ptw_env, ut_check, request):
    env = uca_ptw_env
    rng = _rng(request)
    exp_rows, act_rows = [], []
    for i in range(6):
        level = rng.randrange(4)
        pte = leaf_pte(ppn=_aligned_ppn(rng, level, limit_bits=44))
        vpn = rng.getrandbits(38)
        source = rng.randrange(4)
        csr = _csr(
            satp_mode=0,
            satp_asid=rng.getrandbits(16),
            satp_ppn=rng.getrandbits(44),
            vsatp_mode=0,
            vsatp_asid=rng.getrandbits(16),
            vsatp_ppn=rng.getrandbits(44),
            hgatp_mode=0,
            hgatp_vmid=rng.getrandbits(16),
        )
        req = PtwRequest(
            vpn=vpn,
            s2xlate=0,
            source=source,
            jmp_bitmap_check=1,
            bitmap_pte=pte,
            sp_level=level,
        )
        obs = await _run_dut(env, req, csr=csr, mem_read=lambda addr: 0)
        exp = pte_expected_response(
            pte=pte,
            level=level,
            vpn=vpn,
            source=source,
            s2xlate=0,
            asid=csr["satp_asid"],
            vmid=csr["hgatp_vmid"] & 0x3FFF,
            pbmte_enabled=0,
            bitmap_enable=0,
            bitmap_cf=0,
            resp_level=level,
        )
        exp_rows.append(
            {"case": i, "response": exp, "mem_requests": 0, "sp_level": level}
        )
        act_rows.append(
            {
                "case": i,
                "response": response_projection(obs["response"]),
                "mem_requests": len(obs["mem_requests"]),
                "sp_level": obs["response"].entries[0]["level"],
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-ACCEPT-INIT-05", expected=exp_rows, actual=act_rows)


@pytest.mark.api
@pytest.mark.random
@pytest.mark.scenario("S-WALK-ADDR-LEVEL")
async def test_random_walk_addr_level(uca_ptw_env, ut_check, request):
    env = uca_ptw_env
    rng = _rng(request)
    exp_rows, act_rows = [], []
    nonleaf_flags = leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1)
    for i in range(6):
        s2xlate = rng.choice([0, 1])
        mode = rng.choice([0, 9])
        csr = _csr(
            satp_mode=mode,
            vsatp_mode=mode,
            satp_ppn=rng.getrandbits(44),
            vsatp_ppn=rng.getrandbits(44),
            satp_asid=rng.getrandbits(16),
            vsatp_asid=rng.getrandbits(16),
            hgatp_mode=0,
            hgatp_vmid=rng.getrandbits(16),
        )
        selected_root = csr["vsatp_ppn"] if s2xlate != 0 else csr["satp_ppn"]
        selected_asid = _selected_asid(csr, s2xlate)
        start_level = 3 if mode == 9 else 2
        vpn = rng.getrandbits(38)
        vpn |= rng.randrange(1, 1 << 9) << 27
        vpn |= rng.randrange(1, 1 << 9) << 18
        vpn |= rng.randrange(1, 1 << 9) << 9
        source = rng.randrange(4)
        addrs = []
        reads = []
        cur_page = selected_root
        leaf = 0
        for lvl in range(start_level, 0, -1):
            addrs.append(read_pte_address(lvl, vpn, cur_page))
            if lvl > 1:
                next_ppn = rng.getrandbits(36)
                reads.append(leaf_pte(ppn=next_ppn, flags=nonleaf_flags))
                cur_page = next_ppn
            else:
                leaf = leaf_pte(ppn=_aligned_ppn(rng, 1))
                reads.append(leaf)
        state = {"index": 0}

        def read_fn(addr, _reads=reads, _state=state):
            value = _reads[min(_state["index"], len(_reads) - 1)]
            _state["index"] += 1
            return value

        req = PtwRequest(vpn=vpn, s2xlate=s2xlate, source=source)
        obs = await _run_dut(env, req, csr=csr, mem_read=read_fn)
        actual_addrs = [
            trace_at(env, obs["start"], mem["edge"])["mem_addr"]
            for mem in obs["mem_requests"]
        ]
        exp_resp = generated_response(
            source=source,
            s2xlate=s2xlate,
            pte=leaf,
            level=1,
            vpn=vpn,
            asid=selected_asid,
            vmid=csr["hgatp_vmid"] & 0x3FFF,
            resp_level=1,
        )
        exp_rows.append(
            {
                "case": i,
                "mem_addrs": addrs,
                "mem_requests": len(addrs),
                "response": exp_resp,
            }
        )
        act_rows.append(
            {
                "case": i,
                "mem_addrs": actual_addrs,
                "mem_requests": len(obs["mem_requests"]),
                "response": response_projection(obs["response"]),
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-ADDR-01", expected=exp_rows, actual=act_rows)


@pytest.mark.api
@pytest.mark.random
@pytest.mark.scenario("S-WALK-PTE-FAULT")
async def test_random_pte_fault(uca_ptw_env, ut_check, request):
    env = uca_ptw_env
    rng = _rng(request)
    exp_rows, act_rows = [], []
    for i in range(8):
        s2xlate = rng.choice([0, 1])
        level = rng.choice([1, 2, 3])
        if level == 1:
            l2_hit, l3_hit, mode_all = 1, 0, 0
        elif level == 2:
            l2_hit, l3_hit, mode_all = 0, 0, rng.choice([0, 8])
        else:
            l2_hit, l3_hit, mode_all = 0, 0, 9
        csr = _csr(
            satp_mode=mode_all,
            vsatp_mode=mode_all,
            satp_ppn=rng.getrandbits(44),
            vsatp_ppn=rng.getrandbits(44),
            satp_asid=rng.getrandbits(16),
            vsatp_asid=rng.getrandbits(16),
            hgatp_mode=0,
            hgatp_vmid=rng.getrandbits(16),
            bme=0,
            cmode=0,
            mpbmte=rng.randrange(2),
            hpbmte=rng.randrange(2),
        )
        vpn = rng.getrandbits(38)
        source = rng.randrange(4)
        req_ppn = rng.getrandbits(44)
        kind = rng.choice(["valid_leaf", "leaf_raw", "nonleaf_fault", "v0"])
        if kind == "valid_leaf":
            ppn = _aligned_ppn(rng, level)
            ppn_high = 0
            flags = leaf_flags(
                d=rng.randrange(2),
                a=rng.randrange(2),
                g=rng.randrange(2),
                u=rng.randrange(2),
                x=rng.randrange(2),
                w=rng.randrange(2),
                r=1,
                v=1,
            )
            pte = leaf_pte(ppn=ppn, ppn_high=ppn_high, flags=flags)
        elif kind == "leaf_raw":
            ppn = rng.getrandbits(36)
            ppn_high = rng.choice([0, rng.randrange(1, 256)])
            flags = leaf_flags(
                d=rng.randrange(2),
                a=rng.randrange(2),
                g=rng.randrange(2),
                u=rng.randrange(2),
                x=rng.randrange(2),
                w=rng.randrange(2),
                r=1,
                v=1,
            )
            pte = leaf_pte(
                ppn=ppn,
                n=rng.randrange(2),
                pbmt=rng.randrange(4),
                reserved=rng.choice([0, rng.randrange(1, 128)]),
                ppn_high=ppn_high,
                flags=flags,
            )
        elif kind == "nonleaf_fault":
            ppn = rng.getrandbits(36)
            ppn_high = rng.choice([0, rng.randrange(1, 256)])
            base_nonleaf = leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1)
            forbid = rng.choice([1 << 4, 1 << 6, 1 << 7])
            pte = leaf_pte(
                ppn=ppn,
                n=rng.randrange(2),
                pbmt=rng.randrange(4),
                reserved=0,
                ppn_high=ppn_high,
                flags=base_nonleaf | forbid,
            )
        else:
            ppn = rng.getrandbits(36)
            ppn_high = rng.choice([0, rng.randrange(1, 256)])
            flags = leaf_flags(
                d=rng.randrange(2),
                a=rng.randrange(2),
                g=rng.randrange(2),
                u=rng.randrange(2),
                x=rng.randrange(2),
                w=rng.randrange(2),
                r=rng.randrange(2),
                v=0,
            )
            pte = leaf_pte(
                ppn=ppn,
                n=rng.randrange(2),
                pbmt=rng.randrange(4),
                reserved=rng.choice([0, rng.randrange(1, 128)]),
                ppn_high=ppn_high,
                flags=flags,
            )
        req = PtwRequest(
            vpn=vpn,
            s2xlate=s2xlate,
            source=source,
            l2_hit=l2_hit,
            l3_hit=l3_hit,
            ppn=req_ppn,
        )
        obs = await _run_dut(
            env, req, csr=csr, mem_read=lambda addr, _pte=pte: _pte
        )
        exp = pte_expected_response(
            pte=pte,
            level=level,
            vpn=vpn,
            source=source,
            s2xlate=s2xlate,
            asid=_selected_asid(csr, s2xlate),
            vmid=csr["hgatp_vmid"] & 0x3FFF,
            pbmte_enabled=_selected_pbmte(csr, s2xlate),
            bitmap_enable=0,
            bitmap_cf=0,
            resp_level=level,
        )
        exp_rows.append(
            {
                "case": i,
                "kind": kind,
                "level": level,
                "response": exp,
                "pf": [entry["pf"] for entry in exp["entries"]],
                "af": [entry["af"] for entry in exp["entries"]],
            }
        )
        act_rows.append(
            {
                "case": i,
                "kind": kind,
                "level": level,
                "response": response_projection(obs["response"]),
                "pf": [entry["pf"] for entry in obs["response"].entries],
                "af": [entry["af"] for entry in obs["response"].entries],
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-PTE-01", expected=exp_rows, actual=act_rows)


@pytest.mark.api
@pytest.mark.random
@pytest.mark.scenario("S-WALK-PTE-GUEST")
async def test_random_pte_guest(uca_ptw_env, ut_check, request):
    env = uca_ptw_env
    rng = _rng(request)
    exp_rows, act_rows = [], []
    for i in range(6):
        hgatp_mode = rng.choice([8, 9])
        hgatp_vmid = rng.getrandbits(16)
        vsatp_ppn = rng.getrandbits(44)
        vsatp_asid = rng.getrandbits(16)
        source = rng.randrange(4)
        if hgatp_mode == 8:
            out_of_bound = rng.choice([True, False])
            if out_of_bound:
                vpn = (rng.randrange(1, 1 << 9) << 29) | rng.getrandbits(29)
            else:
                vpn = rng.getrandbits(29)
        else:
            out_of_bound = False
            vpn = rng.getrandbits(38)
        csr = _csr(
            satp_mode=0,
            satp_asid=rng.getrandbits(16),
            satp_ppn=rng.getrandbits(44),
            vsatp_mode=0,
            vsatp_asid=vsatp_asid,
            vsatp_ppn=vsatp_ppn,
            hgatp_mode=hgatp_mode,
            hgatp_vmid=hgatp_vmid,
        )
        if out_of_bound:
            h_responses = []
        else:
            h_responses = [_rand_hresp(rng, gpf=0, gaf=0)]
        req = PtwRequest(vpn=vpn, s2xlate=2, source=source)
        obs = await _run_dut(
            env, req, csr=csr, h_responses=h_responses
        )
        if out_of_bound:
            exp = pte_expected_response(
                pte=0,
                level=2,
                vpn=vpn,
                source=source,
                s2xlate=2,
                asid=vsatp_asid,
                vmid=hgatp_vmid & 0x3FFF,
                pbmte_enabled=0,
                bitmap_enable=0,
                bitmap_cf=0,
                pte_valid=0,
                guest_fault=1,
                resp_level=0,
                ppn_fallback=vsatp_ppn,
            )
            exp["h_resp"] = {
                "tag": vpn & ((1 << 38) - 1),
                "vmid": hgatp_vmid & 0x3FFF,
                "n": 0,
                "pbmt": 0,
                "ppn": 0,
                "perm_d": 0,
                "perm_a": 0,
                "perm_x": 0,
                "perm_w": 0,
                "perm_r": 0,
                "level": 0,
            }
            exp["gpf"] = 1
            exp["gaf"] = 0
            exp_h_count = 0
            exp_h_gvpn = None
            exp_h_source = None
        else:
            hresp = h_responses[0]
            exp = pte_expected_response(
                pte=0,
                level=2,
                vpn=vpn,
                source=source,
                s2xlate=2,
                asid=vsatp_asid,
                vmid=hgatp_vmid & 0x3FFF,
                pbmte_enabled=0,
                bitmap_enable=0,
                bitmap_cf=0,
                pte_valid=0,
                resp_level=2,
                ppn_fallback=vsatp_ppn,
            )
            exp["h_resp"] = _h_fields(hresp)
            exp["gpf"] = 0
            exp["gaf"] = 0
            exp_h_count = 1
            exp_h_gvpn = vpn
            exp_h_source = source
        obs_h = obs["h_requests"]
        exp_rows.append(
            {
                "case": i,
                "hgatp_mode": hgatp_mode,
                "out_of_bound": out_of_bound,
                "response": exp,
                "h_requests": exp_h_count,
                "h_gvpn": exp_h_gvpn,
                "h_source": exp_h_source,
            }
        )
        act_rows.append(
            {
                "case": i,
                "hgatp_mode": hgatp_mode,
                "out_of_bound": out_of_bound,
                "response": response_projection(obs["response"], include_h=True),
                "h_requests": len(obs_h),
                "h_gvpn": obs_h[0]["gvpn"] if obs_h else None,
                "h_source": obs_h[0]["source"] if obs_h else None,
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-PTE-09", expected=exp_rows, actual=act_rows)


@pytest.mark.api
@pytest.mark.random
@pytest.mark.scenario("S-WALK-H-MERGE")
async def test_random_h_merge(uca_ptw_env, ut_check, request):
    env = uca_ptw_env
    rng = _rng(request)
    exp_rows, act_rows = [], []
    for i in range(6):
        level = rng.choice([1, 3])
        vpn = rng.getrandbits(38)
        vpn |= rng.randrange(1, 1 << 9) << 27
        vpn |= rng.randrange(1, 1 << 9) << 18
        vpn |= rng.randrange(1, 1 << 9) << 9
        source = rng.randrange(4)
        hgatp_vmid = rng.getrandbits(16)
        vsatp_asid = rng.getrandbits(16)
        if level == 1:
            mode_all = 0
            l2_hit = 1
            guest_ppn = rng.getrandbits(36)
            req_ppn = guest_ppn
            vsatp_ppn = rng.getrandbits(36)
            vpn_index = (vpn >> 9) & 0x1FF
        else:
            mode_all = 9
            l2_hit = 0
            guest_ppn = rng.getrandbits(36)
            req_ppn = 0
            vsatp_ppn = guest_ppn
            vpn_index = (vpn >> 27) & 0x1FF
        csr = _csr(
            satp_mode=mode_all,
            vsatp_mode=mode_all,
            satp_ppn=rng.getrandbits(36),
            vsatp_ppn=vsatp_ppn,
            satp_asid=rng.getrandbits(16),
            vsatp_asid=vsatp_asid,
            hgatp_mode=9,
            hgatp_vmid=hgatp_vmid,
            hpbmte=0,
        )
        host_ppn = rng.getrandbits(38)
        inter = _rand_hresp(
            rng,
            level=level,
            ppn=host_ppn,
            gpf=0,
            gaf=0,
            perm_d=1,
            perm_a=1,
            perm_x=1,
            perm_w=1,
            perm_r=1,
        )
        final = _rand_hresp(rng, gpf=0, gaf=0)
        leaf = leaf_pte(ppn=_aligned_ppn(rng, level))
        req = PtwRequest(
            vpn=vpn,
            s2xlate=3,
            source=source,
            l2_hit=l2_hit,
            ppn=req_ppn,
        )
        obs = await _run_dut(
            env,
            req,
            csr=csr,
            mem_read=lambda addr, _leaf=leaf: _leaf,
            h_responses=[inter, final],
        )
        exp_addr = h_merged_mem_address(
            host_ppn=host_ppn,
            guest_ppn=guest_ppn,
            level=level,
            n=0,
            vpn_index=vpn_index,
        )
        exp_resp = generated_response(
            source=source,
            s2xlate=3,
            pte=leaf,
            level=level,
            vpn=vpn,
            asid=vsatp_asid,
            vmid=hgatp_vmid & 0x3FFF,
            resp_level=level,
        )
        exp_resp["h_resp"] = _h_fields(final)
        exp_resp["gpf"] = 0
        exp_resp["gaf"] = 0
        exp_rows.append(
            {
                "case": i,
                "level": level,
                "mem_addr": exp_addr,
                "h_requests": 2,
                "h_source": source,
                "response": exp_resp,
            }
        )
        act_rows.append(
            {
                "case": i,
                "level": level,
                "mem_addr": _first_mem_addr(env, obs),
                "h_requests": len(obs["h_requests"]),
                "h_source": obs["h_requests"][0]["source"],
                "response": response_projection(obs["response"], include_h=True),
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-H-02", expected=exp_rows, actual=act_rows)


@pytest.mark.api
@pytest.mark.random
@pytest.mark.scenario("S-RESULT-ASSEMBLE-GEN")
async def test_random_assemble_gen(uca_ptw_env, ut_check, request):
    env = uca_ptw_env
    rng = _rng(request)
    exp_rows, act_rows = [], []
    for i in range(6):
        s2xlate = rng.choice([0, 1])
        level = rng.choice([1, 2, 3])
        if level == 1:
            l2_hit, l3_hit, mode_all = 1, 0, 0
        elif level == 2:
            l2_hit, l3_hit, mode_all = 0, 0, rng.choice([0, 8])
        else:
            l2_hit, l3_hit, mode_all = 0, 0, 9
        csr = _csr(
            satp_mode=mode_all,
            vsatp_mode=mode_all,
            satp_ppn=rng.getrandbits(44),
            vsatp_ppn=rng.getrandbits(44),
            satp_asid=rng.getrandbits(16),
            vsatp_asid=rng.getrandbits(16),
            hgatp_mode=0,
            hgatp_vmid=rng.getrandbits(16),
            bme=0,
            cmode=0,
            mpbmte=rng.randrange(2),
            hpbmte=rng.randrange(2),
        )
        vpn = rng.getrandbits(38)
        source = rng.randrange(4)
        ppn = _aligned_leaf_with_high(rng, level)
        flags = leaf_flags(
            d=rng.randrange(2),
            a=rng.randrange(2),
            g=rng.randrange(2),
            u=rng.randrange(2),
            x=rng.randrange(2),
            w=rng.randrange(2),
            r=1,
            v=1,
        )
        pte = leaf_pte(
            ppn=ppn,
            pbmt=rng.choice([0, 0, 1, 2, 3]),
            flags=flags,
        )
        req = PtwRequest(
            vpn=vpn,
            s2xlate=s2xlate,
            source=source,
            l2_hit=l2_hit,
            l3_hit=l3_hit,
            ppn=rng.getrandbits(44),
        )
        obs = await _run_dut(
            env, req, csr=csr, mem_read=lambda addr, _pte=pte: _pte
        )
        exp = pte_expected_response(
            pte=pte,
            level=level,
            vpn=vpn,
            source=source,
            s2xlate=s2xlate,
            asid=_selected_asid(csr, s2xlate),
            vmid=csr["hgatp_vmid"] & 0x3FFF,
            pbmte_enabled=_selected_pbmte(csr, s2xlate),
            bitmap_enable=0,
            bitmap_cf=0,
            resp_level=level,
        )
        exp_rows.append({"case": i, "level": level, "response": exp})
        act_rows.append(
            {
                "case": i,
                "level": level,
                "response": response_projection(obs["response"]),
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-ASSEMBLE-04", expected=exp_rows, actual=act_rows)


@pytest.mark.api
@pytest.mark.random
@pytest.mark.scenario("S-WALK-BITMAP-CHECK")
async def test_random_bitmap(uca_ptw_env, ut_check, request):
    env = uca_ptw_env
    rng = _rng(request)
    exp_bm, act_bm = [], []
    exp_resp, act_resp = [], []
    for i in range(6):
        s2xlate = rng.choice([0, 1])
        level = rng.choice([1, 2])
        if level == 1:
            l2_hit, mode_all = 1, 0
        else:
            l2_hit, mode_all = 0, 0
        csr = _csr(
            satp_mode=mode_all,
            vsatp_mode=mode_all,
            satp_ppn=rng.getrandbits(36),
            vsatp_ppn=rng.getrandbits(36),
            satp_asid=rng.getrandbits(16),
            vsatp_asid=rng.getrandbits(16),
            hgatp_mode=0,
            hgatp_vmid=rng.getrandbits(16),
            bme=1,
            cmode=0,
        )
        vpn = rng.getrandbits(38)
        source = rng.randrange(4)
        leaf_ppn = _aligned_ppn(rng, level)
        pte = leaf_pte(ppn=leaf_ppn)
        cf = rng.randrange(2)
        req = PtwRequest(
            vpn=vpn,
            s2xlate=s2xlate,
            source=source,
            l2_hit=l2_hit,
            ppn=rng.getrandbits(36) if level == 1 else 0,
        )
        obs = await _run_dut(
            env,
            req,
            csr=csr,
            mem_read=lambda addr, _pte=pte: _pte,
            setup=lambda _cf=cf, _env=env: setattr(_env.bitmap, "default_cf", _cf),
        )
        bm = obs["bitmap_requests"][0] if obs["bitmap_requests"] else None
        exp_bm.append(
            {
                "case": i,
                "count": 1,
                "bmppn": leaf_ppn & MASK36,
                "vpn": vpn,
                "level": level,
                "s2xlate": s2xlate,
                "n": 0,
            }
        )
        act_bm.append(
            {
                "case": i,
                "count": len(obs["bitmap_requests"]),
                "bmppn": bm["bmppn"] if bm else None,
                "vpn": bm["vpn"] if bm else None,
                "level": bm["level"] if bm else None,
                "s2xlate": bm["s2xlate"] if bm else None,
                "n": bm["n"] if bm else None,
            }
        )
        exp = pte_expected_response(
            pte=pte,
            level=level,
            vpn=vpn,
            source=source,
            s2xlate=s2xlate,
            asid=_selected_asid(csr, s2xlate),
            vmid=csr["hgatp_vmid"] & 0x3FFF,
            pbmte_enabled=_selected_pbmte(csr, s2xlate),
            bitmap_enable=1,
            bitmap_cf=cf,
            resp_level=level,
        )
        exp_resp.append({"case": i, "cf": cf, "response": exp})
        act_resp.append(
            {
                "case": i,
                "cf": cf,
                "response": response_projection(obs["response"]),
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-BITMAP-02", expected=exp_bm, actual=act_bm)
    ut_check("M-WALK-BITMAP-04", expected=exp_resp, actual=act_resp)
