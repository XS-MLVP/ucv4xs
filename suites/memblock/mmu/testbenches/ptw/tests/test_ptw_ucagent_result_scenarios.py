"""Result handoff, response validity and response-assembly scenarios (FG-RESULT)."""

import pytest

from suites.memblock.mmu.testbenches.ptw.transactions import HResponse, PtwRequest, Stage1Entry
from suites.memblock.mmu.testbenches.ptw.tests.ptw_helpers import (
    MASK36,
    fresh_reset,
    generated_entry,
    leaf_flags,
    leaf_pte,
    level_aligned_leaf_ppn,
    pte_expected_response,
    response_projection,
    reuse_entries,
    reuse_response,
    set_csr_preserving,
    trace_at,
)


def _csr(**overrides):
    base = {
        "satp_mode": 0,
        "satp_asid": 0x1234,
        "satp_ppn": 0x1000,
        "vsatp_mode": 0,
        "vsatp_asid": 0x2222,
        "vsatp_ppn": 0x2000,
        "hgatp_mode": 0,
        "hgatp_vmid": 0x33,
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


def _expected_entry(csr, *, pte, level, vpn, source, s2xlate, **kwargs):
    kwargs.setdefault("pbmte_enabled", _selected_pbmte(csr, s2xlate))
    return pte_expected_response(
        pte=pte,
        level=level,
        vpn=vpn,
        source=source,
        s2xlate=s2xlate,
        asid=_selected_asid(csr, s2xlate),
        vmid=csr["hgatp_vmid"] & 0x3FFF,
        **kwargs,
    )


def _clean_hresp(**overrides):
    data = {
        "tag": 0x123,
        "vmid": 0x44,
        "n": 0,
        "pbmt": 0,
        "ppn": 0x8000,
        "perm_d": 1,
        "perm_a": 1,
        "perm_x": 1,
        "perm_w": 1,
        "perm_r": 1,
        "level": 2,
        "gpf": 0,
        "gaf": 0,
    }
    data.update(overrides)
    return HResponse(**data)


def _hresp_h_fields(resp):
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


async def _run(env, request, *, csr=None, mem_read=None, h_responses=None,
               kind="resp", timeout=150):
    await fresh_reset(env, csr=csr, mem_read=mem_read)
    for hr in (h_responses or []):
        env.h.enqueue_response(hr)
    start = len(env.trace)
    m0 = len(env.mem_requests)
    r0 = len(env.mem_responses)
    h0 = len(env.h_requests)
    b0 = len(env.bitmap_requests)
    l0 = len(env.ll_transfers)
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
        "mem_responses": env.mem_responses[r0:],
        "h_requests": env.h_requests[h0:],
        "bitmap_requests": env.bitmap_requests[b0:],
        "ll_transfers": env.ll_transfers[l0:],
        "trace": env.trace[start:],
    }


def _distinct_entries():
    return [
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
            pf=slot & 1,
            cf=(slot >> 1) & 1,
        )
        for slot in range(8)
    ]


# ---------------------------------------------------------------------------
# S-RESULT-LL-HANDOFF
# ---------------------------------------------------------------------------
async def _ll_case(env, *, bme=0, cmode=0, vpn=0x00402010, source=1):
    nonleaf = leaf_pte(
        ppn=0x1234,
        flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1),
    )
    csr = _csr(bme=bme, cmode=cmode)
    request = PtwRequest(vpn=vpn, s2xlate=0, source=source, l2_hit=1, ppn=0x2000)
    obs = await _run(
        env, request, csr=csr, mem_read=lambda addr: nonleaf, kind="ll"
    )
    return obs, csr, request, nonleaf


@pytest.mark.api
@pytest.mark.scenario("S-RESULT-LL-HANDOFF")
async def test_result_ll_handoff(uca_ptw_env, ut_check):
    """M-RESULT-LL-01: level-1 handoff valid carries vpn/s2xlate/source."""
    env = uca_ptw_env
    vpn = 0x00402010
    obs, _, _, _ = await _ll_case(env, vpn=vpn, source=1)
    tr = trace_at(
        env,
        obs["start"],
        obs["ll_transfers"][0]["edge"],
    )
    ut_check(
        "M-RESULT-LL-01",
        expected={
            "llptw_valid": 1,
            "vpn": vpn,
            "s2xlate": 0,
            "source": 1,
            "responses": 0,
        },
        actual={
            "llptw_valid": tr["llptw_valid"],
            "vpn": tr["llptw_vpn"],
            "s2xlate": tr["llptw_s2xlate"],
            "source": tr["llptw_source"],
            "responses": 1 if obs["response"] is not None else 0,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESULT-LL-HANDOFF")
async def test_result_ll_handoff_bitmap_delay(uca_ptw_env, ut_check):
    """M-RESULT-LL-02: bitmap disabled decides directly, enabled adds one check."""
    env = uca_ptw_env
    expected = []
    actual = []
    for name, bme, cmode, expected_delay in (
        ("bitmap_disabled", 0, 0, 1),
        ("bitmap_enabled", 1, 0, 2),
    ):
        obs, _, _, _ = await _ll_case(env, bme=bme, cmode=cmode)
        mem_edge = obs["mem_responses"][-1]["edge"]
        ll_edge = obs["ll_transfers"][0]["edge"]
        expected.append(
            {
                "case": name,
                "ll_delay_after_mem_return": expected_delay,
                "bitmap_requests": 0,
            }
        )
        actual.append(
            {
                "case": name,
                "ll_delay_after_mem_return": ll_edge - mem_edge,
                "bitmap_requests": len(obs["bitmap_requests"]),
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-RESULT-LL-02", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-RESULT-LL-HANDOFF")
async def test_result_ll_handoff_count(uca_ptw_env, ut_check):
    """M-RESULT-LL-03: only a double-high LL handshake counts one, no RESP."""
    env = uca_ptw_env
    vpn = 0x00402010
    nonleaf = leaf_pte(
        ppn=0x1234,
        flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1),
    )
    csr = _csr()
    await fresh_reset(env, csr=csr, mem_read=lambda addr: nonleaf)
    env.ll.ready_policy = 0
    l0 = len(env.ll_transfers)
    request = PtwRequest(vpn=vpn, s2xlate=0, source=1, l2_hit=1, ppn=0x2000)
    await env.send_request(request, timeout_cycles=10)
    await env.wait_for(
        lambda e: e.output_value("io_llptw_valid") == 1,
        timeout_cycles=80,
        name="llptw_valid",
    )
    start = len(env.trace)
    await env.step(3)
    stalled = env.trace[start:]
    during_wait = len(env.ll_transfers) - l0
    env.ll.ready_policy = 1
    await env.wait_for(
        lambda e: len(e.ll_transfers) > l0,
        timeout_cycles=20,
        name="llptw_handshake",
    )
    await env.receive_ll(timeout_cycles=5)
    await env.step(2)
    ut_check(
        "M-RESULT-LL-03",
        expected={
            "ll_valid_during_wait": [1, 1, 1],
            "handshakes_during_wait": 0,
            "handshakes_after_release": 1,
            "main_responses": 0,
        },
        actual={
            "ll_valid_during_wait": [e["llptw_valid"] for e in stalled],
            "handshakes_during_wait": during_wait,
            "handshakes_after_release": len(env.ll_transfers) - l0,
            "main_responses": len(env.responses),
        },
    )
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-RESULT-LL-HANDOFF")
async def test_result_ll_handoff_release(uca_ptw_env, ut_check):
    """M-RESULT-LL-04: LL handshake clears context and restores req_ready next cycle."""
    env = uca_ptw_env
    obs, _, _, _ = await _ll_case(env)
    handshake = next(
        e
        for e in obs["trace"]
        if e["llptw_valid"] and e["llptw_ready"]
    )
    next_entry = next(
        e for e in obs["trace"] if e["edge"] == handshake["edge"] + 1
    )
    ut_check(
        "M-RESULT-LL-04",
        expected={"handshake_seen": True, "next_cycle_req_ready": 1, "next_cycle_ll_valid": 0},
        actual={
            "handshake_seen": handshake["llptw_valid"] == 1,
            "next_cycle_req_ready": next_entry["req_ready"],
            "next_cycle_ll_valid": next_entry["llptw_valid"],
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESULT-LL-HANDOFF")
async def test_result_ll_handoff_backpressure(uca_ptw_env, ut_check):
    """M-RESULT-LL-05: backpressure holds valid and fields without duplicate delivery."""
    env = uca_ptw_env
    vpn = 0x00402010
    nonleaf = leaf_pte(
        ppn=0x1234,
        flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1),
    )
    csr = _csr()
    await fresh_reset(env, csr=csr, mem_read=lambda addr: nonleaf)
    env.ll.ready_policy = 0
    l0 = len(env.ll_transfers)
    request = PtwRequest(vpn=vpn, s2xlate=0, source=2, l2_hit=1, ppn=0x2000)
    await env.send_request(request, timeout_cycles=10)
    await env.wait_for(
        lambda e: e.output_value("io_llptw_valid") == 1,
        timeout_cycles=80,
        name="llptw_valid",
    )
    start = len(env.trace)
    await env.step(4)
    stalled = env.trace[start:]
    env.ll.ready_policy = 1
    await env.wait_for(
        lambda e: len(e.ll_transfers) > l0,
        timeout_cycles=20,
        name="llptw_handshake",
    )
    await env.receive_ll(timeout_cycles=5)
    await env.step(3)
    after = env.trace[-3:]
    fields = [
        {
            "vpn": e["llptw_vpn"],
            "s2xlate": e["llptw_s2xlate"],
            "source": e["llptw_source"],
        }
        for e in stalled
    ]
    ut_check(
        "M-RESULT-LL-05",
        expected={
            "valid_held": [1, 1, 1, 1],
            "fields_held": [{"vpn": vpn, "s2xlate": 0, "source": 2}] * 4,
            "duplicate_ll": 0,
        },
        actual={
            "valid_held": [e["llptw_valid"] for e in stalled],
            "fields_held": fields,
            "duplicate_ll": len(env.ll_transfers) - l0 - 1,
        },
    )
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-RESULT-LL-HANDOFF")
async def test_result_ll_handoff_nonqualifying(uca_ptw_env, ut_check):
    """M-RESULT-LL-06: level2/3 or fault paths never qualify for LL handoff."""
    env = uca_ptw_env
    vpn = 0x00402010
    expected = []
    actual = []

    # level 3 non-leaf continues to level 2 leaf -> response, not LL
    nonleaf = leaf_pte(ppn=0x1234, flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1))
    leaf2 = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    calls = []

    def read_fn(addr):
        if len(calls) == 0:
            calls.append(addr)
            return nonleaf
        return leaf2

    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=0, source=1, l3_hit=0),
        csr=_csr(satp_mode=9),
        mem_read=read_fn,
    )
    exp = _expected_entry(
        _csr(satp_mode=9, satp_ppn=0x1000),
        pte=leaf2,
        level=2,
        vpn=vpn,
        source=1,
        s2xlate=0,
        resp_level=2,
    )
    expected.append(
        {
            "case": "level3_then_level2_leaf",
            "ll_transfers": 0,
            "response": exp,
        }
    )
    actual.append(
        {
            "case": "level3_then_level2_leaf",
            "ll_transfers": len(obs["ll_transfers"]),
            "response": response_projection(obs["response"]),
        }
    )
    await env.finish(observe_cycles=1)

    # level 1 leaf -> response, not LL
    leaf1 = leaf_pte(ppn=level_aligned_leaf_ppn(1))
    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=0, source=1, l2_hit=1, ppn=0x2000),
        csr=_csr(),
        mem_read=lambda addr: leaf1,
    )
    exp = _expected_entry(
        _csr(), pte=leaf1, level=1, vpn=vpn, source=1, s2xlate=0, resp_level=1
    )
    expected.append({"case": "level1_leaf", "ll_transfers": 0, "response": exp})
    actual.append(
        {
            "case": "level1_leaf",
            "ll_transfers": len(obs["ll_transfers"]),
            "response": response_projection(obs["response"]),
        }
    )
    await env.finish(observe_cycles=1)

    # level 1 PTE page fault -> response PF, not LL
    fault_pte = leaf_pte(
        ppn=0x1234,
        reserved=0x01,
        flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1),
    )
    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=0, source=1, l2_hit=1, ppn=0x2000),
        csr=_csr(),
        mem_read=lambda addr: fault_pte,
    )
    exp = _expected_entry(_csr(), pte=fault_pte, level=1, vpn=vpn, source=1, s2xlate=0)
    expected.append(
        {
            "case": "level1_pte_fault",
            "ll_transfers": 0,
            "response": exp,
        }
    )
    actual.append(
        {
            "case": "level1_pte_fault",
            "ll_transfers": len(obs["ll_transfers"]),
            "response": response_projection(obs["response"]),
        }
    )
    await env.finish(observe_cycles=1)

    # access fault (PMP deny) -> response AF, not LL
    csr = _csr()
    await fresh_reset(env, csr=csr, mem_read=lambda addr: leaf_pte())
    env.pmp.set_response(ld=1, mmio=0)
    l_before = len(env.ll_transfers)
    await env.send_request(PtwRequest(vpn=vpn, s2xlate=0, source=1), timeout_cycles=10)
    fault_resp = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    obs = {"ll_transfers": env.ll_transfers[l_before:], "response": fault_resp}
    exp = _expected_entry(
        csr,
        pte=0,
        level=2,
        vpn=vpn,
        source=1,
        s2xlate=0,
        pte_valid=0,
        access_fault=1,
        resp_level=2,
        ppn_fallback=csr["satp_ppn"],
    )
    expected.append({"case": "access_fault", "ll_transfers": 0, "response": exp})
    actual.append(
        {
            "case": "access_fault",
            "ll_transfers": len(obs["ll_transfers"]),
            "response": response_projection(obs["response"]),
        }
    )
    await env.finish(observe_cycles=1)

    # guest fault on mode2 final H -> response guest fault, not LL
    csr2 = _csr(vsatp_ppn=0x1000, hgatp_mode=8, hgatp_vmid=0x44)
    hresp = _clean_hresp(gpf=1, gaf=0)
    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=2, source=1),
        csr=csr2,
        h_responses=[hresp],
    )
    expected.append(
        {
            "case": "guest_fault",
            "ll_transfers": 0,
            "gpf": 1,
            "response_present": True,
        }
    )
    actual.append(
        {
            "case": "guest_fault",
            "ll_transfers": len(obs["ll_transfers"]),
            "gpf": obs["response"].gpf,
            "response_present": obs["response"] is not None,
        }
    )
    await env.finish(observe_cycles=1)
    ut_check("M-RESULT-LL-06", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# S-RESULT-RESP-VALID
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-RESULT-RESP-VALID")
async def test_result_resp_valid_first_hit(uca_ptw_env, ut_check):
    """M-RESP-VALID-01: stage-1 hit response needs final H record or GPA bound fault."""
    env = uca_ptw_env
    vpn = 0x00402010
    entries = _distinct_entries()
    slot = 1
    # normal stage-1 hit with delayed H response: resp_valid must wait for it
    csr = _csr()
    await fresh_reset(env, csr=csr)
    env.h.enqueue_response(_clean_hresp(level=2, ppn=0x8000))
    env.h.latency = 3
    start = len(env.trace)
    h0 = len(env.h_responses)
    req = PtwRequest(
        vpn=vpn, s2xlate=0, source=1, stage1_hit=1,
        entries=entries, pteidx_slot=slot,
    )
    accept = await env.send_request(req, timeout_cycles=10)
    response = await env.receive_response(timeout_cycles=150)
    await env.step(1)
    h_edge = env.h_responses[h0]["edge"]
    before_h = [
        trace_at(env, start, edge)["resp_valid"]
        for edge in range(accept.accept_edge + 1, h_edge + 1)
    ]
    after_h = trace_at(env, start, h_edge + 1)["resp_valid"]
    await env.finish(observe_cycles=1)

    # stage-1 hit with out-of-bound guest page number: GPF response without H
    gpf_entries = _distinct_entries()
    gpf_entries[0] = Stage1Entry(
        tag=0x11, asid=0x22, vmid=0x33, n=0, pbmt=0,
        perm_d=1, perm_a=1, perm_g=0, perm_u=1, perm_x=1, perm_w=1, perm_r=1,
        level=0, v=1, ppn=0x20000000, ppn_low=0, pf=0, cf=0,
    )
    csr3 = _csr(vsatp_asid=0x2222, hgatp_mode=8, hgatp_vmid=0x44)
    req_gpf = PtwRequest(
        vpn=vpn, s2xlate=3, source=2, stage1_hit=1,
        entries=gpf_entries, pteidx_slot=0,
    )
    obs = await _run(env, req_gpf, csr=csr3)
    ut_check(
        "M-RESP-VALID-01",
        expected={
            "case_normal_h": {
                "resp_valid_before_h_record": [0] * len(before_h),
                "resp_valid_after_h_record": 1,
            },
            "case_gpf_override": {
                "h_requests": 0,
                "resp_valid_observed": 1,
                "gpf": 1,
                "gaf": 0,
            },
        },
        actual={
            "case_normal_h": {
                "resp_valid_before_h_record": before_h,
                "resp_valid_after_h_record": after_h,
            },
            "case_gpf_override": {
                "h_requests": len(obs["h_requests"]),
                "resp_valid_observed": 1 if obs["response"] is not None else 0,
                "gpf": obs["response"].gpf,
                "gaf": obs["response"].gaf,
            },
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESULT-RESP-VALID")
async def test_result_resp_valid_consume(uca_ptw_env, ut_check):
    """M-RESP-VALID-04: double-high consumes once; backpressure holds context."""
    env = uca_ptw_env
    vpn = 0x00402010
    pte = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    csr = _csr()
    await fresh_reset(env, csr=csr, mem_read=lambda addr: pte)
    env.resp.ready_policy = 0
    r0 = len(env.responses)
    req = PtwRequest(vpn=vpn, s2xlate=0, source=1)
    await env.send_request(req, timeout_cycles=10)
    await env.wait_for(
        lambda e: e.output_value("io_resp_valid") == 1,
        timeout_cycles=120,
        name="resp_valid",
    )
    start = len(env.trace)
    await env.step(3)
    stalled = env.trace[start:]
    handshakes_during = len(env.responses) - r0
    env.resp.ready_policy = 1
    response = await env.receive_response(timeout_cycles=20)
    await env.step(2)
    after_handshakes = len(env.responses) - r0
    req_ready_next = env.output_value("io_req_ready")
    duplicate = len(env.responses) - r0 - 1

    # fault path also requires one consumption
    csr_f = _csr()
    await fresh_reset(env, csr=csr_f, mem_read=lambda addr: pte)
    env.pmp.set_response(ld=1, mmio=0)
    rf0 = len(env.responses)
    start_f = len(env.trace)
    await env.send_request(PtwRequest(vpn=vpn, s2xlate=0, source=2), timeout_cycles=10)
    fault_resp = await env.receive_response(timeout_cycles=120)
    await env.step(2)
    fault_handshakes = len(env.responses) - rf0
    fault_after = env.trace[-1]
    ut_check(
        "M-RESP-VALID-04",
        expected={
            "normal": {
                "resp_valid_held": [1, 1, 1],
                "req_ready_while_blocked": [0, 0, 0],
                "handshakes_while_blocked": 0,
                "handshakes_after_release": 1,
                "req_ready_next_cycle": 1,
                "duplicate_responses": 0,
            },
            "fault": {
                "af": [1] * 8,
                "pf": [0] * 8,
                "handshakes": 1,
                "duplicate_responses": 0,
            },
        },
        actual={
            "normal": {
                "resp_valid_held": [e["resp_valid"] for e in stalled],
                "req_ready_while_blocked": [e["req_ready"] for e in stalled],
                "handshakes_while_blocked": handshakes_during,
                "handshakes_after_release": after_handshakes,
                "req_ready_next_cycle": req_ready_next,
                "duplicate_responses": duplicate,
            },
            "fault": {
                "af": [e["af"] for e in fault_resp.entries],
                "pf": [e["pf"] for e in fault_resp.entries],
                "handshakes": fault_handshakes,
                "duplicate_responses": fault_handshakes - 1,
            },
        },
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-RESULT-ASSEMBLE-REUSE
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-RESULT-ASSEMBLE-REUSE")
async def test_result_assemble_reuse_stage1(uca_ptw_env, ut_check):
    """M-ASSEMBLE-01: stage-1 hit reuses group/index/not_super and clears AF."""
    env = uca_ptw_env
    entries = _distinct_entries()
    slot = 2
    csr = _csr()
    hresp = _clean_hresp(gaf=1)
    req = PtwRequest(
        vpn=0x00402010, s2xlate=0, source=1, stage1_hit=1,
        entries=entries, pteidx_slot=slot, not_super=1,
    )
    obs = await _run(env, req, csr=csr, h_responses=[hresp])
    expected = reuse_response(
        request=req, source=1, s2xlate=0, pteidx_mask=1 << slot
    )
    ut_check(
        "M-ASSEMBLE-01",
        expected={
            "response": expected,
            "af": [0] * 8,
            "gaf": 1,
        },
        actual={
            "response": response_projection(obs["response"]),
            "af": [e["af"] for e in obs["response"].entries],
            "gaf": obs["response"].gaf,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESULT-ASSEMBLE-REUSE")
async def test_result_assemble_reuse_l2hit_guestfault(uca_ptw_env, ut_check):
    """M-ASSEMBLE-02: l2Hit + guest fault + no valid PTE also reuses the group."""
    env = uca_ptw_env
    entries = _distinct_entries()
    slot = 1
    csr = _csr(
        vsatp_ppn=0x1000, vsatp_asid=0x2222, hgatp_mode=8, hgatp_vmid=0x44,
    )
    req = PtwRequest(
        vpn=0x00402010,
        s2xlate=3,
        source=1,
        l2_hit=1,
        ppn=0x20000000,  # high guest page bits -> first_gvpn_check_fail
        entries=entries,
        pteidx_slot=slot,
        not_super=1,
    )
    obs = await _run(env, req, csr=csr)
    expected = reuse_response(
        request=req, source=1, s2xlate=3, pteidx_mask=1 << slot
    )
    ut_check(
        "M-ASSEMBLE-02",
        expected={
            "response": expected,
            "af": [0] * 8,
            "gpf": 1,
            "h_requests": 0,
        },
        actual={
            "response": response_projection(obs["response"]),
            "af": [e["af"] for e in obs["response"].entries],
            "gpf": obs["response"].gpf,
            "h_requests": len(obs["h_requests"]),
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESULT-ASSEMBLE-REUSE")
async def test_result_assemble_reuse_fields(uca_ptw_env, ut_check):
    """M-ASSEMBLE-03: reuse group preserves every per-field value."""
    env = uca_ptw_env
    entries = _distinct_entries()
    entries[5] = Stage1Entry(
        tag=0x1FEDCBA, asid=0xABCD, vmid=0x3A5A, n=0, pbmt=2,
        perm_d=1, perm_a=0, perm_g=1, perm_u=1, perm_x=0, perm_w=1, perm_r=1,
        level=3, v=1, ppn=0x1ABCDEF01, ppn_low=5, pf=1, cf=1,
    )
    slot = 5
    csr = _csr()
    req = PtwRequest(
        vpn=0x00402010, s2xlate=0, source=2, stage1_hit=1,
        entries=entries, pteidx_slot=slot, not_super=1,
    )
    obs = await _run(env, req, csr=csr, h_responses=[_clean_hresp(level=2)])
    expected = reuse_response(
        request=req, source=2, s2xlate=0, pteidx_mask=1 << slot
    )
    ut_check(
        "M-ASSEMBLE-03",
        expected={"response": expected},
        actual={"response": response_projection(obs["response"])},
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESULT-ASSEMBLE-REUSE")
async def test_result_assemble_reuse_valid_pte_generated(uca_ptw_env, ut_check):
    """M-ASSEMBLE-12: hit + guest fault with a valid PTE takes the generated group."""
    env = uca_ptw_env
    entries = _distinct_entries()
    vpn = 0x00C0C010
    source = 1
    leaf = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    csr = _csr(
        vsatp_mode=9, vsatp_ppn=0x1000, vsatp_asid=0x2222,
        hgatp_mode=8, hgatp_vmid=0x44,
    )
    inter = _clean_hresp(level=2, ppn=0x8000)
    final = _clean_hresp(tag=0x333, vmid=0x44, gaf=1, gpf=0, level=1, ppn=0x9000)
    req = PtwRequest(
        vpn=vpn, s2xlate=3, source=source, l3_hit=1, ppn=0x2000,
        entries=entries, pteidx_slot=3, not_super=1,
    )
    obs = await _run(
        env, req, csr=csr, mem_read=lambda addr: leaf, h_responses=[inter, final]
    )
    expected = _expected_entry(
        csr, pte=leaf, level=2, vpn=vpn, source=source, s2xlate=3,
        guest_fault=1, resp_level=2,
    )
    ut_check(
        "M-ASSEMBLE-12",
        expected={
            "response": expected,
            "not_reuse": [e != reuse_entries(entries)[i] for i, e in enumerate(expected["entries"])],
            "gaf": 1,
        },
        actual={
            "response": response_projection(obs["response"]),
            "not_reuse": [
                obs["response"].entries[i] != reuse_entries(entries)[i]
                for i in range(8)
            ],
            "gaf": obs["response"].gaf,
        },
    )


# ---------------------------------------------------------------------------
# S-RESULT-ASSEMBLE-GEN
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-RESULT-ASSEMBLE-GEN")
async def test_result_assemble_gen_no_pte_fallback(uca_ptw_env, ut_check):
    """M-ASSEMBLE-07: no-PTE clears perms and falls back saved page number."""
    env = uca_ptw_env
    vpn = 0x00402010
    expected = []
    actual = []

    # access fault: no PTE, fallback root ppn
    csr = _csr(vsatp_ppn=0x2000, vsatp_asid=0x2222, hgatp_vmid=0x33)
    await fresh_reset(env, csr=csr, mem_read=lambda addr: leaf_pte(ppn=0x40000))
    env.pmp.set_response(ld=1, mmio=0)
    await env.send_request(PtwRequest(vpn=vpn, s2xlate=0, source=1), timeout_cycles=10)
    fault_resp = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    obs = {"response": fault_resp}
    exp = _expected_entry(
        csr, pte=0, level=2, vpn=vpn, source=1, s2xlate=0, pte_valid=0,
        access_fault=1, resp_level=2, ppn_fallback=csr["satp_ppn"],
    )
    expected.append({"case": "no_pte_access_fault", "response": exp})
    actual.append({"case": "no_pte_access_fault", "response": response_projection(obs["response"])})
    await env.finish(observe_cycles=1)

    # mode2 final H: no PTE, fallback vsatp root ppn
    csr2 = _csr(vsatp_ppn=0x2000, vsatp_asid=0x2222, hgatp_mode=8, hgatp_vmid=0x33)
    hresp = _clean_hresp(level=2, ppn=0x8000)
    obs2 = await _run(
        env, PtwRequest(vpn=vpn, s2xlate=2, source=1), csr=csr2,
        h_responses=[hresp],
    )
    exp2 = _expected_entry(
        csr2, pte=0, level=2, vpn=vpn, source=1, s2xlate=2, pte_valid=0,
        resp_level=2, ppn_fallback=csr2["vsatp_ppn"],
    )
    expected.append({"case": "no_pte_mode2", "response": exp2})
    actual.append({"case": "no_pte_mode2", "response": response_projection(obs2["response"])})
    await env.finish(observe_cycles=1)

    # valid PTE keeps N/PBMT/V from the PTE
    csr3 = _csr(mpbmte=1)
    leaf = leaf_pte(ppn=level_aligned_leaf_ppn(2), pbmt=1)
    obs3 = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=0, source=1),
        csr=csr3,
        mem_read=lambda addr: leaf,
    )
    exp3 = _expected_entry(csr3, pte=leaf, level=2, vpn=vpn, source=1, s2xlate=0)
    expected.append({"case": "valid_pte_pbmt_v", "response": exp3})
    actual.append({"case": "valid_pte_pbmt_v", "response": response_projection(obs3["response"])})
    await env.finish(observe_cycles=1)
    ut_check("M-ASSEMBLE-07", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-RESULT-ASSEMBLE-GEN")
async def test_result_assemble_gen_guest_overflow(uca_ptw_env, ut_check):
    """M-ASSEMBLE-08: guest overflow overrides H fields with GPF."""
    env = uca_ptw_env
    vpn = 0x20000000  # vpn[37:29] non-zero
    csr = _csr(vsatp_ppn=0x1000, vsatp_asid=0x2222, hgatp_mode=8, hgatp_vmid=0x1234)
    obs = await _run(
        env, PtwRequest(vpn=vpn, s2xlate=2, source=1), csr=csr
    )
    expected = _expected_entry(
        csr, pte=0, level=2, vpn=vpn, source=1, s2xlate=2, pte_valid=0,
        guest_fault=1, resp_level=0, ppn_fallback=csr["vsatp_ppn"],
    )
    expected["h_resp"] = {
        "tag": vpn & ((1 << 38) - 1),
        "vmid": csr["hgatp_vmid"] & 0x3FFF,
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
    expected["gpf"] = 1
    expected["gaf"] = 0
    ut_check(
        "M-ASSEMBLE-08",
        expected={"response": expected, "h_requests": 0},
        actual={
            "response": response_projection(obs["response"], include_h=True),
            "h_requests": len(obs["h_requests"]),
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-RESULT-ASSEMBLE-GEN")
async def test_result_assemble_gen_identities(uca_ptw_env, ut_check):
    """M-ASSEMBLE-09: in-bound H fields preserved; generated ids use selected ASID/VMID."""
    env = uca_ptw_env
    vpn = 0x00402010
    expected = []
    actual = []

    # mode2 in-bound: saved H fields preserved; generated entry uses selected ids
    csr = _csr(
        vsatp_ppn=0x1000, vsatp_asid=0x2222,
        hgatp_mode=8, hgatp_vmid=0xE345,
    )
    hresp = _clean_hresp(
        tag=0x1ABCD, vmid=0x0ABC, n=0, pbmt=2, ppn=0x12345,
        perm_d=1, perm_a=1, perm_x=0, perm_w=0, perm_r=1, level=2,
        gpf=0, gaf=0,
    )
    obs = await _run(
        env, PtwRequest(vpn=vpn, s2xlate=2, source=1), csr=csr,
        h_responses=[hresp],
    )
    exp = _expected_entry(
        csr, pte=0, level=2, vpn=vpn, source=1, s2xlate=2, pte_valid=0,
        resp_level=2, ppn_fallback=csr["vsatp_ppn"],
    )
    exp["h_resp"] = _hresp_h_fields(hresp)
    exp["gpf"] = 0
    exp["gaf"] = 0
    expected.append({"case": "mode2_saved_h", "response": exp})
    actual.append(
        {
            "case": "mode2_saved_h",
            "response": response_projection(obs["response"], include_h=True),
        }
    )
    await env.finish(observe_cycles=1)

    # mode1 generated group uses selected vsatp ASID and low14 VMID
    leaf = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    obs1 = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=1, source=2),
        csr=csr,
        mem_read=lambda addr: leaf,
    )
    exp1 = _expected_entry(
        csr, pte=leaf, level=2, vpn=vpn, source=2, s2xlate=1
    )
    expected.append({"case": "mode1_generated_ids", "response": exp1})
    actual.append(
        {"case": "mode1_generated_ids", "response": response_projection(obs1["response"])}
    )
    await env.finish(observe_cycles=1)
    ut_check("M-ASSEMBLE-09", expected=expected, actual=actual)
