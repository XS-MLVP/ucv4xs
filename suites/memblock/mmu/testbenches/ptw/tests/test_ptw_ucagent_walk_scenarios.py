"""Table-walk, target-handshake and PTE/bitmap scenarios (FG-WALK)."""

import pytest

from suites.memblock.mmu.testbenches.ptw.transactions import HResponse, PtwRequest, Stage1Entry
from suites.memblock.mmu.testbenches.ptw.tests.ptw_helpers import (
    MASK36,
    fresh_reset,
    generated_response,
    h_merged_mem_address,
    level_aligned_leaf_ppn,
    leaf_flags,
    leaf_pte,
    pte_expected_response,
    read_pte_address,
    response_projection,
    stage1_guest_ppn,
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


async def _mode01_case(env, pte, *, level=2, s2xlate=0, vpn=0x00402010, source=1,
                       csr_overrides=None, req_ppn=0, mem_read=None,
                       h_responses=None):
    csr = _csr()
    if level == 1:
        csr["satp_mode"] = 0
        csr["vsatp_mode"] = 0
        l2_hit, l3_hit = 1, 0
        page = req_ppn or 0x2000
    elif level == 3:
        csr["satp_mode"] = 9
        csr["vsatp_mode"] = 9
        l2_hit, l3_hit = 0, 0
        page = 0
    else:
        csr["satp_mode"] = 0
        csr["vsatp_mode"] = 0
        l2_hit, l3_hit = 0, 0
        page = req_ppn
    if csr_overrides:
        csr.update(csr_overrides)
    request = PtwRequest(
        vpn=vpn,
        s2xlate=s2xlate,
        source=source,
        l2_hit=l2_hit,
        l3_hit=l3_hit,
        ppn=page if level == 1 else 0,
    )
    read_fn = mem_read if mem_read is not None else (lambda addr: pte)
    obs = await _run(env, request, csr=csr, mem_read=read_fn, h_responses=h_responses)
    return obs, request, csr


# ---------------------------------------------------------------------------
# S-WALK-ADDR-LEVEL
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-WALK-ADDR-LEVEL")
async def test_walk_addr_level_addressing(uca_ptw_env, ut_check):
    """M-WALK-ADDR-01/02: layer 3/2/1 48-bit addresses and PMP same-source."""
    env = uca_ptw_env
    vpn = 0x00C0C010
    root_ppn = 0x01234567
    req_ppn = 0x02345678
    cases = [
        ("level3", 3, _csr(satp_mode=9, satp_ppn=root_ppn), 0, 0, 0, root_ppn),
        ("level2", 2, _csr(satp_mode=0, satp_ppn=root_ppn), 0, 0, 0, root_ppn),
        ("level1", 1, _csr(satp_mode=0, satp_ppn=root_ppn), 1, 0, req_ppn, req_ppn),
    ]
    expected_addr = []
    actual_addr = []
    expected_pmp = []
    actual_pmp = []
    for name, level, csr, l2_hit, l3_hit, ppn_req, page in cases:
        pte = leaf_pte(ppn=level_aligned_leaf_ppn(level))
        request = PtwRequest(
            vpn=vpn, s2xlate=0, source=1, l2_hit=l2_hit, l3_hit=l3_hit, ppn=ppn_req
        )
        obs = await _run(env, request, csr=csr, mem_read=lambda addr, p=pte: p)
        mem = obs["mem_requests"][0]
        tr = trace_at(env, obs["start"], mem["edge"])
        addr = read_pte_address(level, vpn, page)
        expected_addr.append({"case": name, "mem_addr": addr})
        actual_addr.append({"case": name, "mem_addr": tr["mem_addr"]})
        expected_pmp.append({"case": name, "pmp_addr": addr, "mem_addr": addr})
        actual_pmp.append(
            {"case": name, "pmp_addr": tr["pmp_addr"], "mem_addr": tr["mem_addr"]}
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-ADDR-01", expected=expected_addr, actual=actual_addr)
    ut_check("M-WALK-ADDR-02", expected=expected_pmp, actual=actual_pmp)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-ADDR-LEVEL")
async def test_walk_addr_h_request(uca_ptw_env, ut_check):
    """M-WALK-ADDR-03: mode3 table H, mode2 final H and stage1 hit final H."""
    env = uca_ptw_env
    vpn = 0x00402010
    # mode 3 intermediate H for the table walk address
    root_ppn = 0x1234
    csr3 = _csr(vsatp_ppn=root_ppn, hgatp_mode=8, hgatp_vmid=0x44)
    obs3 = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=3, source=1),
        csr=csr3,
        mem_read=lambda addr: 0,
        h_responses=[_clean_hresp(level=2, ppn=0x8000)],
    )
    # mode 2 final H
    csr2 = _csr(vsatp_ppn=root_ppn, hgatp_mode=8, hgatp_vmid=0x44)
    obs2 = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=2, source=2),
        csr=csr2,
        h_responses=[_clean_hresp(level=2, ppn=0x8000)],
    )
    # stage1 hit final H
    entries = [
        Stage1Entry(
            tag=0x200 + i, asid=0x20 + i, vmid=i, level=i & 3, v=1,
            ppn=0x1000 + i * 0x100, ppn_low=i & 7, perm_r=1,
        )
        for i in range(8)
    ]
    slot = 2
    obs1 = await _run(
        env,
        PtwRequest(
            vpn=vpn, s2xlate=0, source=3, stage1_hit=1,
            entries=entries, pteidx_slot=slot,
        ),
        csr=_csr(),
        h_responses=[_clean_hresp(level=2, ppn=0x8000)],
    )
    expected = [
        {"case": "mode3_table_h", "source": 1, "gvpn": root_ppn},
        {"case": "mode2_final_h", "source": 2, "gvpn": vpn},
        {
            "case": "stage1_final_h",
            "source": 3,
            "gvpn": stage1_guest_ppn(entries[slot], slot),
        },
    ]
    actual = [
        {"case": "mode3_table_h", "source": obs3["h_requests"][0]["source"],
         "gvpn": obs3["h_requests"][0]["gvpn"]},
        {"case": "mode2_final_h", "source": obs2["h_requests"][0]["source"],
         "gvpn": obs2["h_requests"][0]["gvpn"]},
        {"case": "stage1_final_h", "source": obs1["h_requests"][0]["source"],
         "gvpn": obs1["h_requests"][0]["gvpn"]},
    ]
    ut_check("M-WALK-ADDR-03", expected=expected, actual=actual)


# ---------------------------------------------------------------------------
# S-WALK-ADDR-PROTECT-MASK
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-WALK-ADDR-PROTECT-MASK")
async def test_walk_addr_protect_timing(uca_ptw_env, ut_check):
    """M-WALK-ADDR-04: protection check cycle then earliest MEM request."""
    env = uca_ptw_env
    vpn = 0x00402010
    root_ppn = 0x1000
    pte = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    csr = _csr(satp_ppn=root_ppn)
    await fresh_reset(env, csr=csr, mem_read=lambda addr: pte)
    start = len(env.trace)
    request = PtwRequest(vpn=vpn, s2xlate=0, source=1)
    accept = await env.send_request(request, timeout_cycles=10)
    response = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    pmp_cycle = trace_at(env, start, accept.accept_edge + 1)
    mem_cycle = trace_at(env, start, accept.accept_edge + 2)
    expected_addr = read_pte_address(2, vpn, root_ppn)
    ut_check(
        "M-WALK-ADDR-04",
        expected={
            "pmp_check_cycle_mem_valid": 0,
            "pmp_check_cycle_addr": expected_addr,
            "first_mem_cycle_mem_valid": 1,
            "first_mem_cycle_addr": expected_addr,
        },
        actual={
            "pmp_check_cycle_mem_valid": pmp_cycle["mem_req_valid"],
            "pmp_check_cycle_addr": pmp_cycle["pmp_addr"],
            "first_mem_cycle_mem_valid": mem_cycle["mem_req_valid"],
            "first_mem_cycle_addr": mem_cycle["mem_addr"],
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-WALK-ADDR-PROTECT-MASK")
async def test_walk_addr_protect_deny(uca_ptw_env, ut_check):
    """M-WALK-ADDR-05: PMP deny records access fault and skips MEM access."""
    env = uca_ptw_env
    vpn = 0x00402010
    root_ppn = 0x1000
    csr = _csr(satp_ppn=root_ppn)
    expected = []
    actual = []
    for name, ld, mmio in (("ld_deny", 1, 0), ("mmio_deny", 0, 1)):
        await fresh_reset(
            env, csr=csr, mem_read=lambda addr: leaf_pte(ppn=level_aligned_leaf_ppn(2))
        )
        env.pmp.set_response(ld=ld, mmio=mmio)
        start = len(env.trace)
        m0 = len(env.mem_requests)
        request = PtwRequest(vpn=vpn, s2xlate=0, source=1)
        accept = await env.send_request(request, timeout_cycles=10)
        response = await env.receive_response(timeout_cycles=120)
        await env.step(1)
        exp_resp = _expected_entry(
            csr,
            pte=0,
            level=2,
            vpn=vpn,
            source=1,
            s2xlate=0,
            pte_valid=0,
            access_fault=1,
            resp_level=2,
            ppn_fallback=root_ppn,
        )
        expected.append(
            {
                "case": name,
                "mem_requests": 0,
                "pmp_addr": read_pte_address(2, vpn, root_ppn),
                "response": exp_resp,
            }
        )
        actual.append(
            {
                "case": name,
                "mem_requests": len(env.mem_requests) - m0,
                "pmp_addr": trace_at(env, start, accept.accept_edge + 1)["pmp_addr"],
                "response": response_projection(response),
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-ADDR-05", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-ADDR-PROTECT-MASK")
async def test_walk_addr_mask(uca_ptw_env, ut_check):
    """M-WALK-ADDR-07: io_mem_mask suppresses MEM valid, withdrawal restores."""
    env = uca_ptw_env
    vpn = 0x00402010
    root_ppn = 0x1000
    csr = _csr(satp_ppn=root_ppn)
    pte = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    await fresh_reset(env, csr=csr, mem_read=lambda addr: pte)
    env.mem.mask_policy = 1
    m0 = len(env.mem_requests)
    start = len(env.trace)
    request = PtwRequest(vpn=vpn, s2xlate=0, source=1)
    await env.send_request(request, timeout_cycles=10)
    await env.step(4)
    masked_entries = env.trace[start + 1:]
    masked_valid = [entry["mem_req_valid"] for entry in masked_entries]
    masked_requests = len(env.mem_requests) - m0
    env.mem.mask_policy = 0
    await env.wait_for(
        lambda e: len(e.mem_requests) > m0, timeout_cycles=20, name="mem_request"
    )
    response = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    ut_check(
        "M-WALK-ADDR-07",
        expected={
            "masked_mem_req_valid": [0, 0, 0, 0],
            "masked_mem_requests": 0,
            "unmasked_mem_request_count": 1,
            "response_received": True,
        },
        actual={
            "masked_mem_req_valid": masked_valid,
            "masked_mem_requests": masked_requests,
            "unmasked_mem_request_count": len(env.mem_requests) - m0,
            "response_received": response is not None,
        },
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-WALK-H-MERGE
# ---------------------------------------------------------------------------
async def _mode3_h_sample(env, *, hresp_level=2, hresp_n=0, hresp_ppn=0x8000,
                          hresp_perm_r=1, hresp_gpf=0, hresp_gaf=0,
                          root_ppn=0x1000, vpn=0x00402010, source=1,
                          mem_read=None):
    csr = _csr(vsatp_ppn=root_ppn, hgatp_mode=8, hgatp_vmid=0x44)
    hresp = _clean_hresp(
        level=hresp_level,
        n=hresp_n,
        ppn=hresp_ppn,
        perm_r=hresp_perm_r,
        gpf=hresp_gpf,
        gaf=hresp_gaf,
    )
    pte = 0 if mem_read is None else None
    read_fn = mem_read if mem_read is not None else (lambda addr: pte)
    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=3, source=source),
        csr=csr,
        mem_read=read_fn,
        h_responses=[hresp],
    )
    return obs, csr, hresp


@pytest.mark.api
@pytest.mark.scenario("S-WALK-H-MERGE")
async def test_walk_h_merge_source_gvpn(uca_ptw_env, ut_check):
    """M-WALK-H-01: H source/gvpn consistent for mode3/mode2/stage1."""
    env = uca_ptw_env
    vpn = 0x00402010
    root_ppn = 0x1234
    csr = _csr(vsatp_ppn=root_ppn, hgatp_mode=8, hgatp_vmid=0x44)
    obs3 = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=3, source=1),
        csr=csr,
        mem_read=lambda addr: 0,
        h_responses=[_clean_hresp(level=2, ppn=0x8000)],
    )
    obs2 = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=2, source=2),
        csr=csr,
        h_responses=[_clean_hresp(level=2, ppn=0x8000)],
    )
    entries = [
        Stage1Entry(tag=0x300 + i, asid=0x30 + i, vmid=i, level=i & 3, v=1,
                    ppn=0x1000 + i, ppn_low=i & 7, perm_r=1)
        for i in range(8)
    ]
    slot = 2
    obs1 = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=0, source=3, stage1_hit=1,
                   entries=entries, pteidx_slot=slot),
        csr=_csr(),
        h_responses=[_clean_hresp(level=2, ppn=0x8000)],
    )
    expected = [
        {"case": "mode3", "source": 1, "gvpn": root_ppn},
        {"case": "mode2", "source": 2, "gvpn": vpn},
        {"case": "stage1", "source": 3, "gvpn": stage1_guest_ppn(entries[slot], slot)},
    ]
    actual = [
        {"case": "mode3", "source": obs3["h_requests"][0]["source"],
         "gvpn": obs3["h_requests"][0]["gvpn"]},
        {"case": "mode2", "source": obs2["h_requests"][0]["source"],
         "gvpn": obs2["h_requests"][0]["gvpn"]},
        {"case": "stage1", "source": obs1["h_requests"][0]["source"],
         "gvpn": obs1["h_requests"][0]["gvpn"]},
    ]
    ut_check("M-WALK-H-01", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-H-MERGE")
async def test_walk_h_merge_levels(uca_ptw_env, ut_check):
    """M-WALK-H-02: intermediate H merge replaces low 9/18/27 bits per level."""
    env = uca_ptw_env
    vpn = 0x00C0C010
    root_ppn = 0x01234567
    host_ppn = 0x2ABCDEF01
    vpn_idx = (vpn >> 18) & 0x1FF
    expected = []
    actual = []
    for level in (1, 2, 3):
        obs, _, _ = await _mode3_h_sample(
            env,
            hresp_level=level,
            hresp_n=0,
            hresp_ppn=host_ppn,
            root_ppn=root_ppn,
            vpn=vpn,
        )
        mem = obs["mem_requests"][0]
        tr = trace_at(env, obs["start"], mem["edge"])
        addr = h_merged_mem_address(
            host_ppn=host_ppn,
            guest_ppn=root_ppn,
            level=level,
            n=0,
            vpn_index=vpn_idx,
        )
        expected.append({"level": level, "mem_addr": addr, "pmp_addr": addr})
        actual.append(
            {"level": level, "mem_addr": tr["mem_addr"], "pmp_addr": tr["pmp_addr"]}
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-H-02", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-H-MERGE")
async def test_walk_h_merge_level0_n(uca_ptw_env, ut_check):
    """M-WALK-H-03: level-0 H return replaces low four bits only when N=1."""
    env = uca_ptw_env
    vpn = 0x00C0C010
    root_ppn = 0x01234567
    host_ppn = 0x2ABCDEF05
    vpn_idx = (vpn >> 18) & 0x1FF
    expected = []
    actual = []
    for n in (0, 1):
        obs, _, _ = await _mode3_h_sample(
            env,
            hresp_level=0,
            hresp_n=n,
            hresp_ppn=host_ppn,
            root_ppn=root_ppn,
            vpn=vpn,
        )
        mem = obs["mem_requests"][0]
        tr = trace_at(env, obs["start"], mem["edge"])
        addr = h_merged_mem_address(
            host_ppn=host_ppn,
            guest_ppn=root_ppn,
            level=0,
            n=n,
            vpn_index=vpn_idx,
        )
        expected.append({"n": n, "mem_addr": addr})
        actual.append({"n": n, "mem_addr": tr["mem_addr"]})
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-H-03", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-H-MERGE")
async def test_walk_h_merge_intermediate_noread(uca_ptw_env, ut_check):
    """M-WALK-H-04: intermediate H without read permission is a guest page fault."""
    env = uca_ptw_env
    vpn = 0x00402010
    root_ppn = 0x1000
    obs, csr, _ = await _mode3_h_sample(
        env,
        hresp_level=2,
        hresp_ppn=0x8000,
        hresp_perm_r=0,
        root_ppn=root_ppn,
        vpn=vpn,
    )
    expected_response = _expected_entry(
        csr,
        pte=0,
        level=2,
        vpn=vpn,
        source=1,
        s2xlate=3,
        pte_valid=0,
        guest_fault=1,
        resp_level=0,
        ppn_fallback=root_ppn,
    )
    ut_check(
        "M-WALK-H-04",
        expected={
            "gpf": 1,
            "gaf": 0,
            "mem_requests": 0,
            "response": expected_response,
        },
        actual={
            "gpf": obs["response"].gpf,
            "gaf": obs["response"].gaf,
            "mem_requests": len(obs["mem_requests"]),
            "response": response_projection(obs["response"]),
        },
    )


def _mode2_expected_response(csr, *, vpn, source, hresp, guest_fault, resp_level):
    entry = pte_expected_response(
        pte=0,
        level=2,
        vpn=vpn,
        source=source,
        s2xlate=2,
        asid=_selected_asid(csr, 2),
        vmid=csr["hgatp_vmid"] & 0x3FFF,
        pbmte_enabled=_selected_pbmte(csr, 2),
        pte_valid=0,
        guest_fault=guest_fault,
        resp_level=resp_level,
        ppn_fallback=csr["vsatp_ppn"],
    )
    entry["h_resp"] = _hresp_h_fields(hresp)
    entry["gpf"] = hresp.gpf
    entry["gaf"] = hresp.gaf
    return entry


@pytest.mark.api
@pytest.mark.scenario("S-WALK-H-MERGE")
async def test_walk_h_final_fault(uca_ptw_env, ut_check):
    """M-WALK-H-05: final H return directly takes gpf/gaf and saved fields."""
    env = uca_ptw_env
    vpn = 0x00402010
    csr = _csr(vsatp_ppn=0x1000, hgatp_mode=8, hgatp_vmid=0x44)
    expected = []
    actual = []
    for name, gpf, gaf, tag, level in (
        ("final_gpf", 1, 0, 0x211, 1),
        ("final_gaf", 0, 1, 0x222, 2),
    ):
        hresp = _clean_hresp(gpf=gpf, gaf=gaf, tag=tag, level=level, ppn=0x7654, vmid=0x2A)
        obs = await _run(
            env,
            PtwRequest(vpn=vpn, s2xlate=2, source=1),
            csr=csr,
            h_responses=[hresp],
        )
        exp = _mode2_expected_response(
            csr, vpn=vpn, source=1, hresp=hresp,
            guest_fault=1, resp_level=0,
        )
        expected.append({"case": name, "response": exp})
        actual.append(
            {"case": name, "response": response_projection(obs["response"], include_h=True)}
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-H-05", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-H-MERGE")
async def test_walk_h_result_overwrite(uca_ptw_env, ut_check):
    """M-WALK-H-06: registered H result is overwritten by the later matching return."""
    env = uca_ptw_env
    vpn = 0x00402010
    leaf = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    csr = _csr(vsatp_ppn=0x1000, hgatp_mode=8, hgatp_vmid=0x44, hpbmte=0)
    inter = _clean_hresp(tag=0x111, level=2, ppn=0x8000, vmid=0x11)
    final = _clean_hresp(
        tag=0x2ABCD, vmid=0x22, n=0, pbmt=1, ppn=0x9000,
        perm_d=1, perm_a=1, perm_x=0, perm_w=0, perm_r=1, level=1,
        gpf=0, gaf=0,
    )
    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=3, source=1),
        csr=csr,
        mem_read=lambda addr: leaf,
        h_responses=[inter, final],
    )
    expected = _expected_entry(
        csr, pte=leaf, level=2, vpn=vpn, source=1, s2xlate=3, resp_level=2
    )
    expected["h_resp"] = _hresp_h_fields(final)
    expected["gpf"] = 0
    expected["gaf"] = 0
    ut_check(
        "M-WALK-H-06",
        expected={
            "h_request_count": 2,
            "response": expected,
        },
        actual={
            "h_request_count": len(obs["h_requests"]),
            "response": response_projection(obs["response"], include_h=True),
        },
    )


# ---------------------------------------------------------------------------
# S-WALK-PTE-FAULT
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-WALK-PTE-FAULT")
async def test_walk_pte_fault_basic(uca_ptw_env, ut_check):
    """M-WALK-PTE-01: reserved/PBMT=3/V=0/write-only page faults."""
    env = uca_ptw_env
    vpn = 0x00402010
    csr = _csr()
    samples = [
        ("reserved", leaf_pte(reserved=0x01)),
        ("pbmt3", leaf_pte(pbmt=3)),
        ("v0", leaf_pte(flags=leaf_flags(v=0))),
        ("write_only", leaf_pte(flags=leaf_flags(r=0, x=0, w=1))),
        ("valid_control", leaf_pte()),
    ]
    expected = []
    actual = []
    for name, pte in samples:
        obs, _, csr_used = await _mode01_case(env, pte, level=2, csr_overrides=csr)
        exp = _expected_entry(csr_used, pte=pte, level=2, vpn=vpn, source=1, s2xlate=0)
        expected.append({"case": name, "response": exp})
        actual.append(
            {"case": name, "response": response_projection(obs["response"])}
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-PTE-01", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-PTE-FAULT")
async def test_walk_pte_fault_pbmte(uca_ptw_env, ut_check):
    """M-WALK-PTE-02: PBMTE-disabled PBMT faults; mode-selected PBMTE live read."""
    env = uca_ptw_env
    vpn = 0x00402010
    pbmt_leaf = leaf_pte(pbmt=1)
    expected = []
    actual = []

    # mode 0 disabled / enabled / live enabled
    obs0, _, csr0 = await _mode01_case(
        env, pbmt_leaf, level=2, csr_overrides=_csr(mpbmte=0)
    )
    expected.append(
        {
            "case": "mode0_mpbmte0",
            "response": _expected_entry(csr0, pte=pbmt_leaf, level=2, vpn=vpn, source=1, s2xlate=0),
        }
    )
    actual.append(
        {"case": "mode0_mpbmte0", "response": response_projection(obs0["response"])}
    )

    obs1, _, csr1 = await _mode01_case(
        env, pbmt_leaf, level=2, csr_overrides=_csr(mpbmte=1)
    )
    expected.append(
        {
            "case": "mode0_mpbmte1",
            "response": _expected_entry(csr1, pte=pbmt_leaf, level=2, vpn=vpn, source=1, s2xlate=0),
        }
    )
    actual.append(
        {"case": "mode0_mpbmte1", "response": response_projection(obs1["response"])}
    )

    # live mPBMTE change between accept and MEM response
    csr_live = _csr(satp_ppn=0x1000, mpbmte=0)
    await fresh_reset(env, csr=csr_live, mem_read=lambda addr: pbmt_leaf)
    env.mem.latency = 3
    req_live = PtwRequest(vpn=vpn, s2xlate=0, source=1)
    await env.send_request(req_live, timeout_cycles=10)
    await env.wait_for(
        lambda e: e.output_value("io_mem_req_valid") == 1,
        timeout_cycles=40,
        name="mem_req_valid",
    )
    from suites.memblock.mmu.testbenches.ptw.tests.ptw_helpers import set_csr_preserving

    set_csr_preserving(env, mpbmte=1)
    resp_live = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    expected.append(
        {
            "case": "mode0_mpbmte_live_enabled",
            "response": _expected_entry(
                _csr(satp_ppn=0x1000, mpbmte=1),
                pte=pbmt_leaf,
                level=2,
                vpn=vpn,
                source=1,
                s2xlate=0,
            ),
        }
    )
    actual.append(
        {"case": "mode0_mpbmte_live_enabled", "response": response_projection(resp_live)}
    )
    await env.finish(observe_cycles=1)

    # mode 3 uses hPBMTE
    for name, hpbmte, pte_val in (
        ("mode3_hpbmte0", 0, 0),
        ("mode3_hpbmte1", 1, 0),
    ):
        csr3 = _csr(
            vsatp_ppn=0x1000, vsatp_asid=0x2222, hgatp_mode=8,
            hgatp_vmid=0x44, hpbmte=hpbmte,
        )
        hresps = [_clean_hresp(level=2, ppn=0x8000)]
        if hpbmte == 1:
            hresps.append(_clean_hresp(level=1, ppn=0x9000))
        obs3 = await _run(
            env,
            PtwRequest(vpn=vpn, s2xlate=3, source=1),
            csr=csr3,
            mem_read=lambda addr: pbmt_leaf,
            h_responses=hresps,
        )
        expected.append(
            {
                "case": name,
                "response": _expected_entry(csr3, pte=pbmt_leaf, level=2, vpn=vpn, source=1, s2xlate=3),
            }
        )
        actual.append(
            {"case": name, "response": response_projection(obs3["response"])}
        )
        await env.finish(observe_cycles=1)

    ut_check("M-WALK-PTE-02", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-PTE-FAULT")
async def test_walk_pte_fault_nonleaf(uca_ptw_env, ut_check):
    """M-WALK-PTE-03: non-leaf forbids U/A/D/N and non-zero PBMT."""
    env = uca_ptw_env
    vpn = 0x00402010
    base_nonleaf = leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1)
    csr = _csr(mpbmte=1)
    samples = [
        ("nonleaf_u", leaf_pte(flags=base_nonleaf | (1 << 4))),
        ("nonleaf_a", leaf_pte(flags=base_nonleaf | (1 << 6))),
        ("nonleaf_d", leaf_pte(flags=base_nonleaf | (1 << 7))),
        ("nonleaf_n", leaf_pte(n=1, flags=base_nonleaf)),
        ("nonleaf_pbmt", leaf_pte(pbmt=1, flags=base_nonleaf)),
    ]
    expected = []
    actual = []
    for name, pte in samples:
        obs, _, csr_used = await _mode01_case(env, pte, level=2, csr_overrides=csr)
        exp = _expected_entry(csr_used, pte=pte, level=2, vpn=vpn, source=1, s2xlate=0)
        expected.append({"case": name, "response": exp})
        actual.append({"case": name, "response": response_projection(obs["response"])})
        await env.finish(observe_cycles=1)
    # control: clean non-leaf continues to level 1 leaf
    nonleaf = leaf_pte(ppn=0x1234, flags=base_nonleaf)
    leaf1 = leaf_pte(ppn=level_aligned_leaf_ppn(1))
    calls = []

    def read_fn(addr):
        calls.append(addr)
        return nonleaf if len(calls) == 1 else leaf1

    obs, _, csr_used = await _mode01_case(
        env, nonleaf, level=2, csr_overrides=csr, mem_read=read_fn
    )
    expected.append(
        {
            "case": "clean_nonleaf_continue",
            "mem_reads": 2,
            "response": _expected_entry(
                csr_used, pte=leaf1, level=1, vpn=vpn, source=1, s2xlate=0, resp_level=1
            ),
        }
    )
    actual.append(
        {
            "case": "clean_nonleaf_continue",
            "mem_reads": len(obs["mem_requests"]),
            "response": response_projection(obs["response"]),
        }
    )
    await env.finish(observe_cycles=1)
    ut_check("M-WALK-PTE-03", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-PTE-FAULT")
async def test_walk_pte_fault_alignment_n(uca_ptw_env, ut_check):
    """M-WALK-PTE-04: leaf alignment per level and N low-four-bit rule."""
    env = uca_ptw_env
    vpn = 0x00402010
    csr = _csr()
    expected = []
    actual = []

    def add_mode01(name, pte, level, req_ppn=0):
        nonlocal expected, actual
        return pte, level, req_ppn

    direct = [
        ("level2_unaligned", leaf_pte(ppn=level_aligned_leaf_ppn(2) + 0x100), 2, 0),
        ("level2_aligned", leaf_pte(ppn=level_aligned_leaf_ppn(2)), 2, 0),
        ("level1_unaligned", leaf_pte(ppn=0x1001), 1, 0x2000),
        ("level1_aligned", leaf_pte(ppn=0x1000), 1, 0x2000),
        ("level3_unaligned", leaf_pte(ppn=(1 << 27) + 1), 3, 0),
        ("level3_aligned", leaf_pte(ppn=1 << 27), 3, 0),
        ("level2_n_fault", leaf_pte(n=1, ppn=level_aligned_leaf_ppn(2)), 2, 0),
    ]
    for name, pte, level, req_ppn in direct:
        obs, _, csr_used = await _mode01_case(
            env, pte, level=level, csr_overrides=None, req_ppn=req_ppn
        )
        exp = _expected_entry(
            csr_used, pte=pte, level=level, vpn=vpn, source=1, s2xlate=0
        )
        expected.append({"case": name, "response": exp})
        actual.append({"case": name, "response": response_projection(obs["response"])})
        await env.finish(observe_cycles=1)

    # N at level 0 via jump snapshot: good low4=8 and bad low4
    for name, cached in (
        ("jump_level0_n_good", leaf_pte(n=1, ppn=0x48)),
        ("jump_level0_n_bad", leaf_pte(n=1, ppn=0x44)),
    ):
        csr_j = _csr()
        req = PtwRequest(
            vpn=vpn, s2xlate=0, source=1, jmp_bitmap_check=1,
            bitmap_pte=cached, sp_level=0,
        )
        obs = await _run(env, req, csr=csr_j, mem_read=lambda addr: 0)
        exp = _expected_entry(
            csr_j, pte=cached, level=0, vpn=vpn, source=1, s2xlate=0, resp_level=0
        )
        expected.append({"case": name, "response": exp})
        actual.append({"case": name, "response": response_projection(obs["response"])})
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-PTE-04", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-PTE-FAULT")
async def test_walk_pte_fault_leaf_continue_handoff(uca_ptw_env, ut_check):
    """M-WALK-PTE-05: R/W/X leaf; clean non-leaf continues; level 1 handoff."""
    env = uca_ptw_env
    vpn = 0x00402010
    csr = _csr()
    leaves = [
        ("r_only", leaf_pte(flags=leaf_flags(d=1, a=1, g=0, u=0, x=0, w=0, r=1, v=1))),
        ("rw", leaf_pte(flags=leaf_flags(d=1, a=1, g=0, u=0, x=0, w=1, r=1, v=1))),
        ("x_only", leaf_pte(flags=leaf_flags(d=1, a=1, g=0, u=0, x=1, w=0, r=0, v=1))),
    ]
    expected = []
    actual = []
    for name, pte in leaves:
        obs, _, csr_used = await _mode01_case(env, pte, level=2, csr_overrides=csr)
        exp = _expected_entry(csr_used, pte=pte, level=2, vpn=vpn, source=1, s2xlate=0)
        expected.append({"case": name, "response": exp})
        actual.append({"case": name, "response": response_projection(obs["response"])})
        await env.finish(observe_cycles=1)

    # clean non-leaf at level 2 continues to level 1 leaf
    nonleaf = leaf_pte(ppn=0x1234, flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1))
    leaf1 = leaf_pte(ppn=level_aligned_leaf_ppn(1))

    def read_fn(addr):
        return nonleaf if len(calls) == 0 and not calls.append(addr) else leaf1

    calls = []
    obs, _, csr_used = await _mode01_case(
        env, nonleaf, level=2, csr_overrides=csr, mem_read=read_fn
    )
    expected.append(
        {
            "case": "nonleaf_continue",
            "response": _expected_entry(
                csr_used, pte=leaf1, level=1, vpn=vpn, source=1, s2xlate=0, resp_level=1
            ),
        }
    )
    actual.append({"case": "nonleaf_continue", "response": response_projection(obs["response"])})
    await env.finish(observe_cycles=1)

    # level 1 non-leaf hands off to LLPTW
    handoff_pte = leaf_pte(ppn=0x1234, flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1))
    obs_ll = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=0, source=3, l2_hit=1, ppn=0x2000),
        csr=csr,
        mem_read=lambda addr: handoff_pte,
        kind="ll",
    )
    expected.append(
        {
            "case": "level1_handoff",
            "ll_fields": {"vpn": vpn, "s2xlate": 0, "source": 3},
            "responses": 0,
        }
    )
    actual.append(
        {
            "case": "level1_handoff",
            "ll_fields": {
                "vpn": obs_ll["transfer"].vpn,
                "s2xlate": obs_ll["transfer"].s2xlate,
                "source": obs_ll["transfer"].source,
            },
            "responses": 1 if obs_ll["response"] is not None else 0,
        }
    )
    await env.finish(observe_cycles=1)
    ut_check("M-WALK-PTE-05", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-PTE-FAULT")
async def test_walk_pte_fault_high_ppn_af(uca_ptw_env, ut_check):
    """M-WALK-PTE-06: mode 0/1 non-zero high page bits are an access-fault source."""
    env = uca_ptw_env
    vpn = 0x00402010
    csr = _csr(satp_asid=0x1111, vsatp_asid=0x2222, satp_ppn=0x1000, vsatp_ppn=0x2000)
    pte_hi = leaf_pte(ppn=level_aligned_leaf_ppn(2), ppn_high=0x5A)
    pte_ok = leaf_pte(ppn=level_aligned_leaf_ppn(2), ppn_high=0)
    expected = []
    actual = []
    for name, s2xlate, pte in (
        ("mode0_high8", 0, pte_hi),
        ("mode1_high8", 1, pte_hi),
        ("mode0_control", 0, pte_ok),
    ):
        obs, _, csr_used = await _mode01_case(
            env, pte, level=2, s2xlate=s2xlate, csr_overrides=csr
        )
        exp = _expected_entry(
            csr_used, pte=pte, level=2, vpn=vpn, source=1, s2xlate=s2xlate
        )
        expected.append({"case": name, "response": exp})
        actual.append({"case": name, "response": response_projection(obs["response"])})
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-PTE-06", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-PTE-FAULT")
async def test_walk_pte_fault_jump_snapshot(uca_ptw_env, ut_check):
    """M-WALK-PTE-07: jump parses the cached snapshot PTE fields."""
    env = uca_ptw_env
    vpn = 0x00A4C010
    csr = _csr()
    expected = []
    actual = []
    for name, cached in (
        ("jump_cached_valid", leaf_pte(ppn=level_aligned_leaf_ppn(2))),
        (
            "jump_cached_fault",
            leaf_pte(ppn=level_aligned_leaf_ppn(2), reserved=0x04),
        ),
    ):
        req = PtwRequest(
            vpn=vpn, s2xlate=0, source=1, jmp_bitmap_check=1,
            bitmap_pte=cached, sp_level=2,
        )
        obs = await _run(env, req, csr=csr, mem_read=lambda addr: 0)
        exp = _expected_entry(
            csr, pte=cached, level=2, vpn=vpn, source=1, s2xlate=0
        )
        expected.append({"case": name, "response": exp, "mem_requests": 0})
        actual.append(
            {
                "case": name,
                "response": response_projection(obs["response"]),
                "mem_requests": len(obs["mem_requests"]),
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-PTE-07", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-PTE-FAULT")
async def test_walk_pte_fault_pf_suppresses_af(uca_ptw_env, ut_check):
    """M-WALK-PTE-08: page fault suppresses access fault priority."""
    env = uca_ptw_env
    vpn = 0x00402010
    csr = _csr()
    pte = leaf_pte(
        ppn=level_aligned_leaf_ppn(2), reserved=0x02, ppn_high=0x77
    )
    obs, _, csr_used = await _mode01_case(env, pte, level=2, csr_overrides=csr)
    exp = _expected_entry(csr_used, pte=pte, level=2, vpn=vpn, source=1, s2xlate=0)
    ut_check(
        "M-WALK-PTE-08",
        expected={"pf": [1] * 8, "af": [0] * 8, "response": exp},
        actual={
            "pf": [entry["pf"] for entry in obs["response"].entries],
            "af": [entry["af"] for entry in obs["response"].entries],
            "response": response_projection(obs["response"]),
        },
    )


# ---------------------------------------------------------------------------
# S-WALK-BITMAP-CHECK
# ---------------------------------------------------------------------------
def _bm_csr(**overrides):
    base = _csr(bme=1, cmode=0)
    base.update(overrides)
    return base


@pytest.mark.api
@pytest.mark.scenario("S-WALK-BITMAP-CHECK")
async def test_walk_bitmap_trigger(uca_ptw_env, ut_check):
    """M-WALK-BITMAP-01: bitmap_enable triggers BM for mode0/1 valid leaf."""
    env = uca_ptw_env
    vpn = 0x00402010
    pte = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    expected = []
    actual = []
    cases = [
        ("mode0_enabled", 0, _bm_csr()),
        ("mode1_enabled", 1, _bm_csr()),
        ("mode0_bme0", 0, _csr(bme=0, cmode=0)),
        ("mode0_cmode1", 0, _csr(bme=1, cmode=1)),
    ]
    for name, s2xlate, csr in cases:
        obs, _, _ = await _mode01_case(
            env, pte, level=2, s2xlate=s2xlate, csr_overrides=csr
        )
        expect_enabled = csr["bme"] == 1 and csr["cmode"] == 0
        expected.append({"case": name, "bitmap_request_count": 1 if expect_enabled else 0})
        actual.append({"case": name, "bitmap_request_count": len(obs["bitmap_requests"])})
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-BITMAP-01", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-BITMAP-CHECK")
async def test_walk_bitmap_fields(uca_ptw_env, ut_check):
    """M-WALK-BITMAP-02: BM request carries bmppn/vpn/level/s2xlate/n."""
    env = uca_ptw_env
    vpn = 0x00402010
    leaf_ppn = level_aligned_leaf_ppn(2)
    pte = leaf_pte(ppn=leaf_ppn)
    expected = []
    actual = []
    for name, s2xlate in (("mode0", 0), ("mode1", 1)):
        obs, request, _ = await _mode01_case(
            env, pte, level=2, s2xlate=s2xlate, csr_overrides=_bm_csr()
        )
        bm = obs["bitmap_requests"][0]
        expected.append(
            {
                "case": name,
                "bmppn": leaf_ppn & MASK36,
                "vpn": vpn,
                "level": 2,
                "s2xlate": s2xlate,
                "n": 0,
            }
        )
        actual.append(
            {
                "case": name,
                "bmppn": bm["bmppn"],
                "vpn": bm["vpn"],
                "level": bm["level"],
                "s2xlate": bm["s2xlate"],
                "n": bm["n"],
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-BITMAP-02", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-BITMAP-CHECK")
async def test_walk_bitmap_handshake_order(uca_ptw_env, ut_check):
    """M-WALK-BITMAP-03: BM request handshake precedes return-ready assertion."""
    env = uca_ptw_env
    vpn = 0x00402010
    csr = _bm_csr()
    pte = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    await fresh_reset(env, csr=csr, mem_read=lambda addr: pte)
    env.bitmap.ready_policy = 0
    start = len(env.trace)
    req = PtwRequest(vpn=vpn, s2xlate=0, source=1)
    await env.send_request(req, timeout_cycles=10)
    await env.wait_for(
        lambda e: e.output_value("io_bitmap_req_valid") == 1,
        timeout_cycles=60,
        name="bitmap_req_valid",
    )
    stall_start = len(env.trace)
    await env.step(2)
    stalled = env.trace[stall_start:]
    env.bitmap.ready_policy = 1
    await env.wait_for(
        lambda e: e.output_value("io_bitmap_resp_ready") == 1,
        timeout_cycles=20,
        name="bitmap_resp_ready",
    )
    after_ready = env.trace[-1]
    await env.receive_response(timeout_cycles=120)
    await env.step(1)
    ut_check(
        "M-WALK-BITMAP-03",
        expected={
            "resp_ready_during_stall": [0, 0],
            "req_valid_during_stall": [1, 1],
            "resp_ready_after_request_handshake": 1,
            "bitmap_request_count": 1,
        },
        actual={
            "resp_ready_during_stall": [e["bitmap_resp_ready"] for e in stalled],
            "req_valid_during_stall": [e["bitmap_req_valid"] for e in stalled],
            "resp_ready_after_request_handshake": after_ready["bitmap_resp_ready"],
            "bitmap_request_count": len(env.bitmap_requests),
        },
    )
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-BITMAP-CHECK")
async def test_walk_bitmap_cf(uca_ptw_env, ut_check):
    """M-WALK-BITMAP-04: BM return records CF without PF misjudgement."""
    env = uca_ptw_env
    vpn = 0x00402010
    pte = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    csr = _bm_csr()
    expected = []
    actual = []
    for cf in (0, 1):
        await fresh_reset(env, csr=csr, mem_read=lambda addr: pte)
        env.bitmap.default_cf = cf
        req = PtwRequest(vpn=vpn, s2xlate=0, source=1)
        await env.send_request(req, timeout_cycles=10)
        response = await env.receive_response(timeout_cycles=150)
        await env.step(1)
        exp = _expected_entry(
            csr, pte=pte, level=2, vpn=vpn, source=1, s2xlate=0,
            bitmap_enable=1, bitmap_cf=cf,
        )
        expected.append({"cf": cf, "response": exp})
        actual.append({"cf": cf, "response": response_projection(response)})
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-BITMAP-04", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-BITMAP-CHECK")
async def test_walk_bitmap_disabled_live(uca_ptw_env, ut_check):
    """M-WALK-BITMAP-05: BME/CMODE live; disabled combinations skip normal bitmap."""
    env = uca_ptw_env
    vpn = 0x00402010
    pte = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    expected = []
    actual = []
    for name, csr in (
        ("bme0_cmode0", _csr(bme=0, cmode=0)),
        ("bme0_cmode1", _csr(bme=0, cmode=1)),
        ("bme1_cmode1", _csr(bme=1, cmode=1)),
    ):
        obs, _, csr_used = await _mode01_case(
            env, pte, level=2, csr_overrides=csr
        )
        exp = _expected_entry(
            csr_used, pte=pte, level=2, vpn=vpn, source=1, s2xlate=0,
            bitmap_enable=0,
        )
        expected.append(
            {"case": name, "bitmap_request_count": 0, "response": exp}
        )
        actual.append(
            {
                "case": name,
                "bitmap_request_count": len(obs["bitmap_requests"]),
                "response": response_projection(obs["response"]),
            }
        )
        await env.finish(observe_cycles=1)

    # live disable between accept and MEM response
    csr_on = _bm_csr()
    await fresh_reset(env, csr=csr_on, mem_read=lambda addr: pte)
    env.mem.latency = 3
    req = PtwRequest(vpn=vpn, s2xlate=0, source=1)
    await env.send_request(req, timeout_cycles=10)
    await env.wait_for(
        lambda e: e.output_value("io_mem_req_valid") == 1,
        timeout_cycles=40,
        name="mem_req_valid",
    )
    from suites.memblock.mmu.testbenches.ptw.tests.ptw_helpers import set_csr_preserving

    set_csr_preserving(env, bme=0)
    resp_live = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    exp_live = _expected_entry(
        csr_on, pte=pte, level=2, vpn=vpn, source=1, s2xlate=0, bitmap_enable=0
    )
    expected.append(
        {"case": "bme_live_disabled", "bitmap_request_count": 0, "response": exp_live}
    )
    actual.append(
        {
            "case": "bme_live_disabled",
            "bitmap_request_count": len(env.bitmap_requests),
            "response": response_projection(resp_live),
        }
    )
    await env.finish(observe_cycles=1)
    ut_check("M-WALK-BITMAP-05", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-BITMAP-CHECK")
async def test_walk_bitmap_backpressure(uca_ptw_env, ut_check):
    """M-WALK-BITMAP-06: delayed BM ready holds request valid and fields."""
    env = uca_ptw_env
    vpn = 0x00402010
    leaf_ppn = level_aligned_leaf_ppn(2)
    pte = leaf_pte(ppn=leaf_ppn)
    csr = _bm_csr()
    await fresh_reset(env, csr=csr, mem_read=lambda addr: pte)
    env.bitmap.ready_policy = 0
    req = PtwRequest(vpn=vpn, s2xlate=0, source=1)
    await env.send_request(req, timeout_cycles=10)
    await env.wait_for(
        lambda e: e.output_value("io_bitmap_req_valid") == 1,
        timeout_cycles=60,
        name="bitmap_req_valid",
    )
    start = len(env.trace)
    await env.step(3)
    stalled = env.trace[start:]
    expected_fields = {
        "bmppn": leaf_ppn & MASK36,
        "vpn": vpn,
        "level": 2,
        "s2xlate": 0,
        "n": 0,
    }
    actual_fields = [
        {
            "bmppn": e["bitmap_req_bmppn"],
            "vpn": e["bitmap_req_vpn"],
            "level": e["bitmap_req_level"],
            "s2xlate": e["bitmap_req_s2xlate"],
            "n": e["bitmap_req_n"],
        }
        for e in stalled
    ]
    count_while_stalled = len(env.bitmap_requests)
    env.bitmap.ready_policy = 1
    await env.wait_for(
        lambda e: len(e.bitmap_requests) >= 1,
        timeout_cycles=20,
        name="bitmap_request",
    )
    await env.receive_response(timeout_cycles=120)
    await env.step(1)
    ut_check(
        "M-WALK-BITMAP-06",
        expected={
            "stalled_valid": [1, 1, 1],
            "stalled_fields": [expected_fields] * 3,
            "handshake_while_stalled": 0,
            "handshake_after_release": 1,
        },
        actual={
            "stalled_valid": [e["bitmap_req_valid"] for e in stalled],
            "stalled_fields": actual_fields,
            "handshake_while_stalled": count_while_stalled,
            "handshake_after_release": len(env.bitmap_requests),
        },
    )
    await env.finish(observe_cycles=1)


# ---------------------------------------------------------------------------
# S-WALK-TARGET-RETURN
# ---------------------------------------------------------------------------
async def _mem_early_return_case(env, *, fake_edge):
    vpn = 0x00402010
    csr = _csr()
    real_leaf = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    fake_leaf = leaf_pte(ppn=level_aligned_leaf_ppn(2), pbmt=3)
    await fresh_reset(env, csr=csr, mem_read=lambda addr: real_leaf)
    env.mem.inject_response(fake_leaf, fake_edge)
    r0 = len(env.mem_responses)
    start = len(env.trace)
    accept = await env.send_request(
        PtwRequest(vpn=vpn, s2xlate=0, source=1), timeout_cycles=10
    )
    response = await env.receive_response(timeout_cycles=150)
    await env.step(1)
    fake_delivered = any(
        item["edge"] == fake_edge and item["data"] == fake_leaf
        for item in env.mem_responses[r0:]
    )
    expected = _expected_entry(
        csr, pte=real_leaf, level=2, vpn=vpn, source=1, s2xlate=0
    )
    real_resp_edge = env.mem_responses[-1]["edge"]
    resp_edge = env.responses[-1]["edge"]
    return {
        "accepted_edge": accept.accept_edge,
        "fake_delivered": fake_delivered,
        "response_after_real_return": resp_edge > real_resp_edge,
        "response": response_projection(response),
        "expected_response": expected,
    }


async def _h_early_return_case(env, *, fake_edge):
    vpn = 0x00402010
    csr = _csr(vsatp_ppn=0x1000, vsatp_asid=0x2222, hgatp_mode=8, hgatp_vmid=0x44)
    real = _clean_hresp(level=2, ppn=0x8000, tag=0x111)
    fake = _clean_hresp(level=1, ppn=0x9000, tag=0x777, gpf=1, gaf=1)
    await fresh_reset(env, csr=csr)
    env.h.enqueue_response(real)
    env.h.latency = 2
    env.h.inject_response(fake, fake_edge)
    h0 = len(env.h_responses)
    await env.send_request(
        PtwRequest(vpn=vpn, s2xlate=2, source=1), timeout_cycles=10
    )
    response = await env.receive_response(timeout_cycles=150)
    await env.step(1)
    fake_delivered = any(
        item["edge"] == fake_edge and item["response"] is fake
        for item in env.h_responses[h0:]
    )
    expected = _expected_entry(
        csr, pte=0, level=2, vpn=vpn, source=1, s2xlate=2,
        pte_valid=0, resp_level=2, ppn_fallback=csr["vsatp_ppn"],
    )
    expected["h_resp"] = _hresp_h_fields(real)
    expected["gpf"] = 0
    expected["gaf"] = 0
    return {
        "fake_delivered": fake_delivered,
        "response": response_projection(response, include_h=True),
        "expected_response": expected,
    }


@pytest.mark.api
@pytest.mark.scenario("S-WALK-TARGET-RETURN")
async def test_walk_target_return_early(uca_ptw_env, ut_check):
    """M-WALK-TARGET-01: pre-issue and zero-cycle returns are not adopted."""
    env = uca_ptw_env
    expected = []
    actual = []
    for case, fake_edge in (("mem_before_issue", 1), ("mem_zero_cycle", 2)):
        result = await _mem_early_return_case(env, fake_edge=fake_edge)
        expected.append(
            {
                "case": case,
                "fake_delivered": True,
                "response_after_real_return": True,
                "response": result["expected_response"],
            }
        )
        actual.append(
            {
                "case": case,
                "fake_delivered": result["fake_delivered"],
                "response_after_real_return": result["response_after_real_return"],
                "response": result["response"],
            }
        )
        await env.finish(observe_cycles=1)
    for case, fake_edge in (("h_before_issue", 0), ("h_zero_cycle", 1)):
        result = await _h_early_return_case(env, fake_edge=fake_edge)
        expected.append(
            {
                "case": case,
                "fake_delivered": True,
                "response": result["expected_response"],
            }
        )
        actual.append(
            {
                "case": case,
                "fake_delivered": result["fake_delivered"],
                "response": result["response"],
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-TARGET-01", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-TARGET-RETURN")
async def test_walk_target_return_timing(uca_ptw_env, ut_check):
    """M-WALK-TARGET-02: waiting accrues no acceptance; return follows request."""
    env = uca_ptw_env
    vpn = 0x00402010
    csr = _csr()
    pte = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    expected = []
    actual = []

    # MEM wait
    await fresh_reset(env, csr=csr, mem_read=lambda addr: pte)
    env.mem.ready_policy = 0
    m0 = len(env.mem_requests)
    await env.send_request(PtwRequest(vpn=vpn, s2xlate=0, source=1), timeout_cycles=10)
    accept = env.req_accepts[-1]
    await env.wait_for(
        lambda e: e.output_value("io_mem_req_valid") == 1,
        timeout_cycles=40,
        name="mem_req_valid",
    )
    start = len(env.trace)
    await env.step(3)
    stalled = env.trace[start:]
    during = len(env.mem_requests) - m0
    env.mem.ready_policy = 1
    await env.wait_for(
        lambda e: len(e.mem_requests) > m0, timeout_cycles=20, name="mem_handshake"
    )
    response = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    mem_req_edge = env.mem_requests[m0]["edge"]
    mem_resp_edge = env.mem_responses[-1]["edge"]
    resp_edge = env.responses[-1]["edge"]
    expected.append(
        {
            "case": "mem_wait",
            "valid_held": [1, 1, 1],
            "accepted_while_waiting": 0,
            "req_after_accept": True,
            "resp_after_req": True,
            "response_after_return": True,
        }
    )
    actual.append(
        {
            "case": "mem_wait",
            "valid_held": [e["mem_req_valid"] for e in stalled],
            "accepted_while_waiting": during,
            "req_after_accept": mem_req_edge > accept.accept_edge,
            "resp_after_req": mem_resp_edge > mem_req_edge,
            "response_after_return": resp_edge > mem_resp_edge,
        }
    )
    await env.finish(observe_cycles=1)

    # H wait
    csr_h = _csr(vsatp_ppn=0x1000, vsatp_asid=0x2222, hgatp_mode=8, hgatp_vmid=0x44)
    await fresh_reset(env, csr=csr_h)
    env.h.enqueue_response(_clean_hresp(level=2, ppn=0x8000))
    env.h.ready_policy = 0
    h0 = len(env.h_requests)
    await env.send_request(PtwRequest(vpn=vpn, s2xlate=2, source=1), timeout_cycles=10)
    accept = env.req_accepts[-1]
    await env.wait_for(
        lambda e: e.output_value("io_hptw_req_valid") == 1,
        timeout_cycles=40,
        name="hptw_req_valid",
    )
    start = len(env.trace)
    await env.step(2)
    stalled = env.trace[start:]
    during = len(env.h_requests) - h0
    env.h.ready_policy = 1
    await env.wait_for(
        lambda e: len(e.h_requests) > h0, timeout_cycles=20, name="h_handshake"
    )
    response = await env.receive_response(timeout_cycles=120)
    await env.step(1)
    h_req_edge = env.h_requests[h0]["edge"]
    h_resp_edge = env.h_responses[-1]["edge"]
    resp_edge = env.responses[-1]["edge"]
    expected.append(
        {
            "case": "h_wait",
            "valid_held": [1, 1],
            "accepted_while_waiting": 0,
            "req_after_accept": True,
            "resp_after_req": True,
            "response_after_return": True,
        }
    )
    actual.append(
        {
            "case": "h_wait",
            "valid_held": [e["hptw_req_valid"] for e in stalled],
            "accepted_while_waiting": during,
            "req_after_accept": h_req_edge > accept.accept_edge,
            "resp_after_req": h_resp_edge > h_req_edge,
            "response_after_return": resp_edge > h_resp_edge,
        }
    )
    await env.finish(observe_cycles=1)
    ut_check("M-WALK-TARGET-02", expected=expected, actual=actual)


def _two_level_walk_ptes():
    pte1 = leaf_pte(
        ppn=0x2345,
        flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1),
    )
    pte2 = leaf_pte(
        ppn=0x345600,
        flags=leaf_flags(d=1, a=1, g=1, u=1, x=0, w=0, r=1, v=1),
    )
    return pte1, pte2


@pytest.mark.api
@pytest.mark.scenario("S-WALK-TARGET-RETURN")
async def test_walk_target_return_bypass(uca_ptw_env, ut_check):
    """M-WALK-TARGET-03: saved page number drives next read, live fields parsed."""
    env = uca_ptw_env
    vpn = 0x00C0C010
    csr = _csr()
    pte1, pte2 = _two_level_walk_ptes()
    calls = []

    def read_fn(addr):
        if len(calls) == 0:
            calls.append(addr)
            return pte1
        return pte2

    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=0, source=1),
        csr=csr,
        mem_read=read_fn,
    )
    second_addr = read_pte_address(1, vpn, 0x2345)
    exp_resp = _expected_entry(
        csr, pte=pte2, level=1, vpn=vpn, source=1, s2xlate=0, resp_level=1
    )
    actual_second = obs["mem_requests"][1]
    tr = trace_at(env, obs["start"], actual_second["edge"])
    ut_check(
        "M-WALK-TARGET-03",
        expected={
            "mem_requests": 2,
            "second_mem_addr": second_addr,
            "response": exp_resp,
        },
        actual={
            "mem_requests": len(obs["mem_requests"]),
            "second_mem_addr": tr["mem_addr"],
            "response": response_projection(obs["response"]),
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-WALK-TARGET-RETURN")
async def test_walk_target_return_level_update(uca_ptw_env, ut_check):
    """M-WALK-TARGET-04: return edge updates level/ppn and drives next request."""
    env = uca_ptw_env
    vpn = 0x00C0C010
    csr = _csr()
    pte1, pte2 = _two_level_walk_ptes()
    calls = []

    def read_fn(addr):
        if len(calls) == 0:
            calls.append(addr)
            return pte1
        return pte2

    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=0, source=1),
        csr=csr,
        mem_read=read_fn,
    )
    read_levels = []
    read_addrs = []
    for mem in obs["mem_requests"]:
        tr = trace_at(env, obs["start"], mem["edge"])
        read_levels.append(tr["refill_level"])
        read_addrs.append(tr["mem_addr"])
    ut_check(
        "M-WALK-TARGET-04",
        expected={
            "read_levels": [2, 1],
            "read_addrs": [
                read_pte_address(2, vpn, csr["satp_ppn"]),
                read_pte_address(1, vpn, 0x2345),
            ],
            "response_level": [1] * 8,
        },
        actual={
            "read_levels": read_levels,
            "read_addrs": read_addrs,
            "response_level": [e["level"] for e in obs["response"].entries],
        },
    )


# ---------------------------------------------------------------------------
# S-WALK-PTE-GUEST
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-WALK-PTE-GUEST")
async def test_walk_pte_guest_boundary(uca_ptw_env, ut_check):
    """M-WALK-PTE-09: guest modes 8/9 boundaries and first-address H suppression."""
    env = uca_ptw_env
    vpn = 0x00402010
    expected = []
    actual = []

    # mode2 with hgatp_mode=8 and out-of-bound VPN: no H, GPF override
    csr8 = _csr(vsatp_ppn=0x1000, vsatp_asid=0x2222, hgatp_mode=8, hgatp_vmid=0x1234)
    vpn_ovf = 0x20400000
    obs = await _run(env, PtwRequest(vpn=vpn_ovf, s2xlate=2, source=1), csr=csr8)
    exp = _expected_entry(
        csr8, pte=0, level=2, vpn=vpn_ovf, source=1, s2xlate=2,
        pte_valid=0, guest_fault=1, resp_level=0, ppn_fallback=csr8["vsatp_ppn"],
    )
    exp["h_resp"] = {
        "tag": vpn_ovf & ((1 << 38) - 1),
        "vmid": csr8["hgatp_vmid"] & 0x3FFF,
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
    expected.append({"case": "mode2_mode8_overflow", "response": exp, "h_requests": 0})
    actual.append(
        {
            "case": "mode2_mode8_overflow",
            "response": response_projection(obs["response"], include_h=True),
            "h_requests": len(obs["h_requests"]),
        }
    )
    await env.finish(observe_cycles=1)

    # mode2 with hgatp_mode=8 in-bound VPN: H issued, normal response
    csr8b = _csr(vsatp_ppn=0x1000, vsatp_asid=0x2222, hgatp_mode=8, hgatp_vmid=0x1234)
    hresp = _clean_hresp(level=2, ppn=0x8000)
    obs = await _run(
        env, PtwRequest(vpn=vpn, s2xlate=2, source=1), csr=csr8b,
        h_responses=[hresp],
    )
    exp = _expected_entry(
        csr8b, pte=0, level=2, vpn=vpn, source=1, s2xlate=2,
        pte_valid=0, resp_level=2, ppn_fallback=csr8b["vsatp_ppn"],
    )
    expected.append(
        {
            "case": "mode2_mode8_inbound",
            "response": exp,
            "gpf": 0,
            "gaf": 0,
            "h_requests": 1,
            "h_gvpn": vpn,
        }
    )
    actual.append(
        {
            "case": "mode2_mode8_inbound",
            "response": response_projection(obs["response"], include_h=False),
            "gpf": obs["response"].gpf,
            "gaf": obs["response"].gaf,
            "h_requests": len(obs["h_requests"]),
            "h_gvpn": obs["h_requests"][0]["gvpn"],
        }
    )
    await env.finish(observe_cycles=1)

    # mode2 with hgatp_mode=9: a 38-bit VPN with bit29 set is in bound
    csr9 = _csr(vsatp_ppn=0x1000, vsatp_asid=0x2222, hgatp_mode=9, hgatp_vmid=0x1234)
    obs = await _run(
        env, PtwRequest(vpn=vpn_ovf, s2xlate=2, source=1), csr=csr9,
        h_responses=[hresp],
    )
    exp = _expected_entry(
        csr9, pte=0, level=2, vpn=vpn_ovf, source=1, s2xlate=2,
        pte_valid=0, resp_level=2, ppn_fallback=csr9["vsatp_ppn"],
    )
    expected.append(
        {
            "case": "mode2_mode9_inbound",
            "response": exp,
            "gpf": 0,
            "h_requests": 1,
            "h_gvpn": vpn_ovf,
        }
    )
    actual.append(
        {
            "case": "mode2_mode9_inbound",
            "response": response_projection(obs["response"], include_h=False),
            "gpf": obs["response"].gpf,
            "h_requests": len(obs["h_requests"]),
            "h_gvpn": obs["h_requests"][0]["gvpn"],
        }
    )
    await env.finish(observe_cycles=1)

    # mode3 first address overflow in mode 8 and mode 9 suppresses H
    for name, csr_case, root_ppn in (
        (
            "mode3_mode8_first_overflow",
            _csr(vsatp_ppn=0x20000000, vsatp_asid=0x2222, hgatp_mode=8, hgatp_vmid=0x1234),
            0x20000000,
        ),
        (
            "mode3_mode9_first_overflow",
            _csr(vsatp_ppn=1 << 38, vsatp_asid=0x2222, hgatp_mode=9, hgatp_vmid=0x1234),
            1 << 38,
        ),
    ):
        obs = await _run(
            env, PtwRequest(vpn=vpn, s2xlate=3, source=1), csr=csr_case
        )
        exp = _expected_entry(
            csr_case, pte=0, level=2, vpn=vpn, source=1, s2xlate=3,
            pte_valid=0, guest_fault=1, resp_level=0, ppn_fallback=root_ppn,
        )
        expected.append(
            {
                "case": name,
                "response": exp,
                "gpf": 1,
                "gaf": 0,
                "h_requests": 0,
            }
        )
        actual.append(
            {
                "case": name,
                "response": response_projection(obs["response"], include_h=False),
                "gpf": obs["response"].gpf,
                "gaf": obs["response"].gaf,
                "h_requests": len(obs["h_requests"]),
            }
        )
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-PTE-09", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-PTE-GUEST")
async def test_walk_pte_guest_fault_priority(uca_ptw_env, ut_check):
    """M-WALK-PTE-10: existing PTE fault suppresses the later guest bound check."""
    env = uca_ptw_env
    vpn = 0x00402010
    csr = _csr(vsatp_ppn=0x1000, vsatp_asid=0x2222, hgatp_mode=8, hgatp_vmid=0x44)
    pte = leaf_pte(
        ppn=level_aligned_leaf_ppn(2), reserved=0x01, ppn_high=0x01
    )
    inter = _clean_hresp(level=2, ppn=0x8000)
    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=3, source=1),
        csr=csr,
        mem_read=lambda addr: pte,
        h_responses=[inter],
    )
    exp = _expected_entry(
        csr, pte=pte, level=2, vpn=vpn, source=1, s2xlate=3, resp_level=2
    )
    ut_check(
        "M-WALK-PTE-10",
        expected={
            "response": exp,
            "pf": [1] * 8,
            "gpf": 0,
            "gaf": 0,
            "h_requests": 1,
        },
        actual={
            "response": response_projection(obs["response"]),
            "pf": [e["pf"] for e in obs["response"].entries],
            "gpf": obs["response"].gpf,
            "gaf": obs["response"].gaf,
            "h_requests": len(obs["h_requests"]),
        },
    )


# ---------------------------------------------------------------------------
# Mode/level cross coverage and existing-guest-fault priority
# ---------------------------------------------------------------------------
@pytest.mark.api
@pytest.mark.scenario("S-WALK-ADDR-LEVEL", "S-RESULT-LL-HANDOFF")
async def test_walk_addr_mode1_level1_handoff(uca_ptw_env, ut_check):
    """Mode 1 level-1 read (l2Hit) hands off a clean non-leaf to LLPTW."""
    env = uca_ptw_env
    vpn = 0x00402010
    nonleaf = leaf_pte(
        ppn=0x1234,
        flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1),
    )
    csr = _csr(vsatp_mode=0, vsatp_ppn=0x1000, vsatp_asid=0x2222, hpbmte=0)
    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=1, source=1, l2_hit=1, ppn=0x2000),
        csr=csr,
        mem_read=lambda addr: nonleaf,
        kind="ll",
    )
    expected_mem = read_pte_address(1, vpn, 0x2000)
    mem_tr = trace_at(env, obs["start"], obs["mem_requests"][0]["edge"])
    ut_check(
        "M-WALK-ADDR-01",
        expected=[
            {"case": "mode1_level1", "mem_addr": expected_mem, "mem_requests": 1}
        ],
        actual=[
            {
                "case": "mode1_level1",
                "mem_addr": mem_tr["mem_addr"],
                "mem_requests": len(obs["mem_requests"]),
            }
        ],
    )
    ut_check(
        "M-RESULT-LL-01",
        expected=[
            {
                "case": "mode1_level1",
                "vpn": vpn,
                "s2xlate": 1,
                "source": 1,
                "responses": 0,
            }
        ],
        actual=[
            {
                "case": "mode1_level1",
                "vpn": obs["transfer"].vpn,
                "s2xlate": obs["transfer"].s2xlate,
                "source": obs["transfer"].source,
                "responses": 1 if obs["response"] is not None else 0,
            }
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-WALK-ADDR-LEVEL", "S-WALK-PTE-FAULT")
async def test_walk_addr_mode1_level3_walk(uca_ptw_env, ut_check):
    """Mode 1 three-level walk starts at level 3 when CSR mode 9 misses."""
    env = uca_ptw_env
    vpn = 0x0C0C0010
    nonleaf3 = leaf_pte(
        ppn=0x1234,
        flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1),
    )
    nonleaf2 = leaf_pte(
        ppn=0x2345,
        flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1),
    )
    leaf1 = leaf_pte(ppn=level_aligned_leaf_ppn(1))
    csr = _csr(
        vsatp_mode=9, vsatp_ppn=0x1000, vsatp_asid=0x2222, hpbmte=0
    )
    calls = []

    def read_fn(addr):
        calls.append(addr)
        if len(calls) == 1:
            return nonleaf3
        if len(calls) == 2:
            return nonleaf2
        return leaf1

    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=1, source=1),
        csr=csr,
        mem_read=read_fn,
    )
    exp_addrs = [
        read_pte_address(3, vpn, 0x1000),
        read_pte_address(2, vpn, 0x1234),
        read_pte_address(1, vpn, 0x2345),
    ]
    act_addrs = [
        trace_at(env, obs["start"], mem["edge"])["mem_addr"]
        for mem in obs["mem_requests"]
    ]
    exp_resp = _expected_entry(
        csr, pte=leaf1, level=1, vpn=vpn, source=1, s2xlate=1, resp_level=1
    )
    ut_check(
        "M-WALK-ADDR-01",
        expected=[{"case": "mode1_level3", "mem_addrs": exp_addrs}],
        actual=[{"case": "mode1_level3", "mem_addrs": act_addrs}],
    )
    ut_check(
        "M-WALK-PTE-05",
        expected=[{"case": "mode1_level3", "response": exp_resp}],
        actual=[
            {
                "case": "mode1_level3",
                "response": response_projection(obs["response"]),
            }
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-WALK-ADDR-LEVEL", "S-RESULT-LL-HANDOFF")
async def test_walk_addr_mode3_level1_handoff(uca_ptw_env, ut_check):
    """Mode 3 level-1 read uses the merged H address then hands off."""
    env = uca_ptw_env
    vpn = 0x00402010
    host_ppn = 0x2ABCDEF01
    nonleaf = leaf_pte(
        ppn=0x1234,
        flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1),
    )
    csr = _csr(
        vsatp_mode=0,
        vsatp_ppn=0x1000,
        vsatp_asid=0x2222,
        hgatp_mode=8,
        hgatp_vmid=0x44,
        hpbmte=0,
    )
    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=3, source=1, l2_hit=1, ppn=0x2000),
        csr=csr,
        mem_read=lambda addr: nonleaf,
        h_responses=[_clean_hresp(level=1, ppn=host_ppn, tag=0x123, vmid=0x44)],
        kind="ll",
    )
    exp_addr = h_merged_mem_address(
        host_ppn=host_ppn,
        guest_ppn=0x2000,
        level=1,
        n=0,
        vpn_index=(vpn >> 9) & 0x1FF,
    )
    mem_tr = trace_at(env, obs["start"], obs["mem_requests"][0]["edge"])
    ut_check(
        "M-WALK-ADDR-03",
        expected=[
            {
                "case": "mode3_level1",
                "mem_addr": exp_addr,
                "h_requests": 1,
                "h_source": 1,
            }
        ],
        actual=[
            {
                "case": "mode3_level1",
                "mem_addr": mem_tr["mem_addr"],
                "h_requests": len(obs["h_requests"]),
                "h_source": obs["h_requests"][0]["source"],
            }
        ],
    )
    ut_check(
        "M-RESULT-LL-01",
        expected=[
            {
                "case": "mode3_level1",
                "vpn": vpn,
                "s2xlate": 3,
                "source": 1,
                "responses": 0,
            }
        ],
        actual=[
            {
                "case": "mode3_level1",
                "vpn": obs["transfer"].vpn,
                "s2xlate": obs["transfer"].s2xlate,
                "source": obs["transfer"].source,
                "responses": 1 if obs["response"] is not None else 0,
            }
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-WALK-ADDR-LEVEL")
async def test_walk_addr_mode3_level3_leaf(uca_ptw_env, ut_check):
    """Mode 3 three-level walk starts at level 3 with merged H address."""
    env = uca_ptw_env
    vpn = 0x0C0C0010
    root = 0x01234567
    host_ppn = 0x2ABCDEF01
    leaf3 = leaf_pte(ppn=1 << 27)
    csr = _csr(
        vsatp_mode=9,
        vsatp_ppn=root,
        vsatp_asid=0x2222,
        hgatp_mode=8,
        hgatp_vmid=0x44,
        hpbmte=0,
    )
    inter = _clean_hresp(level=3, ppn=host_ppn, tag=0x123, vmid=0x44)
    final = _clean_hresp(level=1, ppn=0x9000, tag=0x2ABCD, vmid=0x44)
    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=3, source=1),
        csr=csr,
        mem_read=lambda addr: leaf3,
        h_responses=[inter, final],
    )
    exp_addr = h_merged_mem_address(
        host_ppn=host_ppn,
        guest_ppn=root,
        level=3,
        n=0,
        vpn_index=(vpn >> 27) & 0x1FF,
    )
    mem_tr = trace_at(env, obs["start"], obs["mem_requests"][0]["edge"])
    exp = _expected_entry(
        csr, pte=leaf3, level=3, vpn=vpn, source=1, s2xlate=3, resp_level=3
    )
    exp["h_resp"] = _hresp_h_fields(final)
    exp["gpf"] = 0
    exp["gaf"] = 0
    ut_check(
        "M-WALK-ADDR-01",
        expected=[
            {
                "case": "mode3_level3",
                "mem_addr": exp_addr,
                "h_requests": 2,
                "response": exp,
            }
        ],
        actual=[
            {
                "case": "mode3_level3",
                "mem_addr": mem_tr["mem_addr"],
                "h_requests": len(obs["h_requests"]),
                "response": response_projection(obs["response"], include_h=True),
            }
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-WALK-ADDR-LEVEL", "S-WALK-PTE-FAULT")
async def test_walk_addr_mode3_level3_walk(uca_ptw_env, ut_check):
    """Mode 3 three-level walk requests H for each table read and the final leaf."""
    env = uca_ptw_env
    vpn = 0x0C0C0010
    root = 0x1000
    nonleaf3 = leaf_pte(
        ppn=0x1234,
        flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1),
    )
    nonleaf2 = leaf_pte(
        ppn=0x2345,
        flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1),
    )
    leaf1 = leaf_pte(ppn=level_aligned_leaf_ppn(1))
    csr = _csr(
        vsatp_mode=9,
        vsatp_ppn=root,
        vsatp_asid=0x2222,
        hgatp_mode=8,
        hgatp_vmid=0x44,
        hpbmte=0,
    )
    host3 = 0x0ABC0000
    host2 = 0x0DEF0000
    host1 = 0x0FBC0000
    inter3 = _clean_hresp(level=2, ppn=host3, tag=0x111, vmid=0x44)
    inter2 = _clean_hresp(level=2, ppn=host2, tag=0x222, vmid=0x44)
    inter1 = _clean_hresp(level=2, ppn=host1, tag=0x333, vmid=0x44)
    final = _clean_hresp(level=1, ppn=0x9000, tag=0x2ABCD, vmid=0x44)
    reads = [nonleaf3, nonleaf2, leaf1]
    calls = []

    def read_fn(addr):
        calls.append(addr)
        return reads[len(calls) - 1]

    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=3, source=1),
        csr=csr,
        mem_read=read_fn,
        h_responses=[inter3, inter2, inter1, final],
    )
    exp_addrs = [
        h_merged_mem_address(
            host_ppn=host3,
            guest_ppn=root,
            level=2,
            n=0,
            vpn_index=(vpn >> 27) & 0x1FF,
        ),
        h_merged_mem_address(
            host_ppn=host2,
            guest_ppn=0x1234,
            level=2,
            n=0,
            vpn_index=(vpn >> 18) & 0x1FF,
        ),
        h_merged_mem_address(
            host_ppn=host1,
            guest_ppn=0x2345,
            level=2,
            n=0,
            vpn_index=(vpn >> 9) & 0x1FF,
        ),
    ]
    act_addrs = [
        trace_at(env, obs["start"], mem["edge"])["mem_addr"]
        for mem in obs["mem_requests"]
    ]
    exp_resp = _expected_entry(
        csr, pte=leaf1, level=1, vpn=vpn, source=1, s2xlate=3, resp_level=1
    )
    exp_resp["h_resp"] = _hresp_h_fields(final)
    exp_resp["gpf"] = 0
    exp_resp["gaf"] = 0
    ut_check(
        "M-WALK-ADDR-01",
        expected=[
            {
                "case": "mode3_level3_walk",
                "mem_addrs": exp_addrs,
                "h_gvpn": [root, 0x1234, 0x2345],
                "h_requests": 4,
            }
        ],
        actual=[
            {
                "case": "mode3_level3_walk",
                "mem_addrs": act_addrs,
                "h_gvpn": [h["gvpn"] for h in obs["h_requests"][:3]],
                "h_requests": len(obs["h_requests"]),
            }
        ],
    )
    ut_check(
        "M-WALK-PTE-05",
        expected=[{"case": "mode3_level3_walk", "response": exp_resp}],
        actual=[
            {
                "case": "mode3_level3_walk",
                "response": response_projection(obs["response"], include_h=True),
            }
        ],
    )


@pytest.mark.api
@pytest.mark.scenario("S-WALK-PTE-GUEST")
async def test_walk_pte_guest_subsequent_overflow_suppresses_h(uca_ptw_env, ut_check):
    """M-WALK-PTE-10: subsequent guest overflow reports GPF and suppresses final H."""
    env = uca_ptw_env
    vpn = 0x00C0C010
    csr = _csr(
        vsatp_mode=9,
        vsatp_ppn=0x1000,
        vsatp_asid=0x2222,
        hgatp_mode=8,
        hgatp_vmid=0x44,
        hpbmte=0,
    )
    leaf_hi = leaf_pte(ppn=level_aligned_leaf_ppn(2), ppn_high=0x01)
    inter = _clean_hresp(level=2, ppn=0x8000)
    obs = await _run(
        env,
        PtwRequest(vpn=vpn, s2xlate=3, source=1, l3_hit=1, ppn=0x2000),
        csr=csr,
        mem_read=lambda addr: leaf_hi,
        h_responses=[inter],
    )
    full_gvpn = ((0x01 << 36) | level_aligned_leaf_ppn(2)) & ((1 << 44) - 1)
    exp = _expected_entry(
        csr, pte=leaf_hi, level=2, vpn=vpn, source=1, s2xlate=3,
        guest_fault=1, resp_level=2,
    )
    exp["h_resp"] = {
        "tag": full_gvpn & ((1 << 38) - 1),
        "vmid": 0x44,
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
    ut_check(
        "M-WALK-PTE-10",
        expected=[
            {
                "case": "subsequent_overflow",
                "response": exp,
                "pf": [0] * 8,
                "gpf": 1,
                "gaf": 0,
                "h_requests": 1,
                "mem_requests": 1,
            }
        ],
        actual=[
            {
                "case": "subsequent_overflow",
                "response": response_projection(obs["response"], include_h=True),
                "pf": [e["pf"] for e in obs["response"].entries],
                "gpf": obs["response"].gpf,
                "gaf": obs["response"].gaf,
                "h_requests": len(obs["h_requests"]),
                "mem_requests": len(obs["mem_requests"]),
            }
        ],
    )
