"""Targeted distinguishing experiments for PTW static-review candidates."""

import pytest

from suites.memblock.mmu.testbenches.ptw.transactions import PtwRequest, Stage1Entry
from suites.memblock.mmu.testbenches.ptw.tests.ptw_helpers import (
    fresh_reset,
    generated_response,
    leaf_flags,
    leaf_pte,
    level_aligned_leaf_ppn,
    pte_expected_response,
    response_projection,
    reuse_response,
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


def _stage1_entries():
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
                pf=slot & 1,
                cf=(slot >> 1) & 1,
            )
        )
    return entries


@pytest.mark.api
@pytest.mark.scenario("S-WALK-PTE-FAULT")
async def test_static_pbmte_mode1_uses_hpbmte(uca_ptw_env, ut_check):
    env = uca_ptw_env
    vpn = 0x00402010
    leaf = leaf_pte(pbmt=1, ppn=level_aligned_leaf_ppn(2))
    expected = []
    actual = []
    for name, mpbmte, hpbmte in (
        ("mode1_hpbmte_enabled", 0, 1),
        ("mode1_hpbmte_disabled", 1, 0),
    ):
        csr = _csr(
            vsatp_mode=0,
            vsatp_ppn=0x2000,
            vsatp_asid=0x2222,
            hgatp_mode=0,
            hgatp_vmid=0x33,
            mpbmte=mpbmte,
            hpbmte=hpbmte,
        )
        await fresh_reset(env, csr=csr, mem_read=lambda addr: leaf)
        request = PtwRequest(vpn=vpn, s2xlate=1, source=1)
        await env.send_request(request, timeout_cycles=10)
        response = await env.receive_response(timeout_cycles=120)
        await env.step(1)
        exp = pte_expected_response(
            pte=leaf,
            level=2,
            vpn=vpn,
            source=1,
            s2xlate=1,
            asid=csr["vsatp_asid"],
            vmid=csr["hgatp_vmid"] & 0x3FFF,
            pbmte_enabled=hpbmte,
        )
        expected.append({"case": name, "response": exp})
        actual.append({"case": name, "response": response_projection(response)})
        await env.finish(observe_cycles=1)
    ut_check("M-WALK-PTE-02", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-WALK-BITMAP-CHECK")
async def test_static_jump_after_bitmap_fail_uses_new_cf(uca_ptw_env, ut_check):
    env = uca_ptw_env
    vpn_first = 0x00402010
    vpn_jump = 0x00A4C010
    leaf = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    csr = _csr(satp_mode=0, satp_ppn=0x1000, satp_asid=0x1234, bme=1, cmode=0)
    await fresh_reset(env, csr=csr, mem_read=lambda addr: leaf)
    env.bitmap.cf_queue.clear()
    env.bitmap.default_cf = 0
    env.bitmap.enqueue_cf(1)
    env.bitmap.enqueue_cf(0)

    first = PtwRequest(vpn=vpn_first, s2xlate=0, source=1)
    await env.send_request(first, timeout_cycles=10)
    resp_first = await env.receive_response(timeout_cycles=150)
    await env.step(1)

    cached = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    jump = PtwRequest(
        vpn=vpn_jump,
        s2xlate=0,
        source=2,
        jmp_bitmap_check=1,
        bitmap_pte=cached,
        sp_level=2,
    )
    start = len(env.trace)
    await env.send_request(jump, timeout_cycles=10)
    resp_jump = await env.receive_response(timeout_cycles=150)
    await env.step(1)
    jump_bm = [e for e in env.bitmap_requests if e["edge"] >= start]

    expected = [
        {
            "case": "normal_cf1",
            "response": pte_expected_response(
                pte=leaf,
                level=2,
                vpn=vpn_first,
                source=1,
                s2xlate=0,
                asid=0x1234,
                vmid=0x33,
                pbmte_enabled=0,
                bitmap_enable=1,
                bitmap_cf=1,
            ),
        },
        {
            "case": "jump_fresh_cf0",
            "bm_count": 1,
            "response": generated_response(
                source=2,
                s2xlate=0,
                pte=cached,
                level=2,
                vpn=vpn_jump,
                asid=0x1234,
                vmid=0x33,
                pf=0,
                af=0,
                cf=0,
                resp_level=2,
            ),
        },
    ]
    actual = [
        {"case": "normal_cf1", "response": response_projection(resp_first)},
        {
            "case": "jump_fresh_cf0",
            "bm_count": len(jump_bm),
            "response": response_projection(resp_jump),
        },
    ]
    ut_check("M-WALK-BITMAP-04", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-STAGE1-REUSE")
async def test_static_stage1_after_level1_walk_no_stale_ll(uca_ptw_env, ut_check):
    env = uca_ptw_env
    vpn_first = 0x00C0C010
    nonleaf = leaf_pte(
        ppn=0x1234,
        flags=leaf_flags(d=0, a=0, g=0, u=0, x=0, w=0, r=0, v=1),
    )
    csr = _csr(satp_ppn=0x1000, satp_asid=0x1234)
    await fresh_reset(env, csr=csr, mem_read=lambda addr: nonleaf)
    await env.send_request(
        PtwRequest(vpn=vpn_first, s2xlate=0, source=1, l2_hit=1, ppn=0x2000),
        timeout_cycles=10,
    )
    await env.receive_ll(timeout_cycles=120)
    await env.step(1)

    entries = _stage1_entries()
    slot = 1
    vpn_stage1 = 0x00000021
    stage1 = PtwRequest(
        vpn=vpn_stage1,
        s2xlate=0,
        source=2,
        stage1_hit=1,
        entries=entries,
        pteidx_slot=slot,
        not_super=1,
    )
    start = len(env.trace)
    ll_before = len(env.ll_transfers)
    await env.send_request(stage1, timeout_cycles=10)
    response = await env.receive_response(timeout_cycles=150)
    await env.step(1)
    trace_after = env.trace[start:]
    ll_observed = any(entry["llptw_valid"] for entry in trace_after)
    expected = {
        "response": reuse_response(
            request=stage1,
            source=2,
            s2xlate=0,
            pteidx_mask=1 << slot,
        ),
        "ll_valid_observed": 0,
        "ll_transfers_added": 0,
    }
    actual = {
        "response": response_projection(response),
        "ll_valid_observed": int(ll_observed),
        "ll_transfers_added": len(env.ll_transfers) - ll_before,
    }
    ut_check("M-ACCEPT-STAGE1-04", expected=expected, actual=actual)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-INIT-JUMP")
async def test_static_jump_after_guest_overflow_mode0_control(uca_ptw_env, ut_check):
    env = uca_ptw_env
    csr = _csr(
        vsatp_ppn=0x1000,
        vsatp_asid=0x2222,
        hgatp_mode=8,
        hgatp_vmid=0x1234,
        satp_ppn=0x1000,
        satp_asid=0x1234,
    )
    await fresh_reset(env, csr=csr, mem_read=lambda addr: 0)
    first = PtwRequest(vpn=0x20400000, s2xlate=2, source=1)
    await env.send_request(first, timeout_cycles=10)
    await env.receive_response(timeout_cycles=120)
    await env.step(1)

    vpn_jump = 0x00A4C010
    cached = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    jump = PtwRequest(
        vpn=vpn_jump,
        s2xlate=0,
        source=2,
        jmp_bitmap_check=1,
        bitmap_pte=cached,
        sp_level=2,
    )
    await env.send_request(jump, timeout_cycles=10)
    response = await env.receive_response(timeout_cycles=150)
    await env.step(1)
    exp = generated_response(
        source=2,
        s2xlate=0,
        pte=cached,
        level=2,
        vpn=vpn_jump,
        asid=csr["satp_asid"],
        vmid=csr["hgatp_vmid"] & 0x3FFF,
        pf=0,
        af=0,
        cf=0,
        resp_level=2,
    )
    ut_check(
        "M-ACCEPT-INIT-05",
        expected={"response": exp, "gpf": 0},
        actual={
            "response": response_projection(response),
            "gpf": response.gpf,
        },
    )
    await env.finish(observe_cycles=1)


@pytest.mark.api
@pytest.mark.scenario("S-ACCEPT-INIT-JUMP")
async def test_static_mode3_jump_after_guest_overflow(uca_ptw_env, ut_check):
    env = uca_ptw_env
    csr = _csr(
        vsatp_ppn=0x1000,
        vsatp_asid=0x2222,
        hgatp_mode=8,
        hgatp_vmid=0x1234,
        satp_ppn=0x1000,
        satp_asid=0x1234,
    )
    await fresh_reset(env, csr=csr, mem_read=lambda addr: 0)
    first = PtwRequest(vpn=0x20400000, s2xlate=2, source=1)
    await env.send_request(first, timeout_cycles=10)
    await env.receive_response(timeout_cycles=120)
    await env.step(1)

    vpn_jump = 0x00A4C010
    cached = leaf_pte(ppn=level_aligned_leaf_ppn(2))
    jump = PtwRequest(
        vpn=vpn_jump,
        s2xlate=3,
        source=2,
        jmp_bitmap_check=1,
        bitmap_pte=cached,
        sp_level=2,
    )
    await env.send_request(jump, timeout_cycles=10)
    response = await env.receive_response(timeout_cycles=150)
    await env.step(1)
    exp = generated_response(
        source=2,
        s2xlate=3,
        pte=cached,
        level=2,
        vpn=vpn_jump,
        asid=csr["vsatp_asid"],
        vmid=csr["hgatp_vmid"] & 0x3FFF,
        pf=0,
        af=0,
        cf=0,
        resp_level=2,
    )
    ut_check(
        "M-ACCEPT-INIT-05",
        expected={"response": exp, "gpf": 0},
        actual={
            "response": response_projection(response),
            "gpf": response.gpf,
        },
    )
    await env.finish(observe_cycles=1)
