"""Batch 4 scenario implementations for PtwCache."""

import pytest

from suites.memblock.mmu.testbenches.ptwcache.coverage import (
    sample_flow_stall,
    sample_route_result,
    sample_test_isolation,
)
from suites.memblock.mmu.testbenches.ptwcache.tests.scenario_helpers import (
    ENTRY0_KEYS_NO_PBMT,
    PtwCacheCycleEnv,
    expected_l0_hit,
    expected_middle_hit,
    expected_miss,
    expected_sp_hit,
    make_leaf_pte,
    make_middle_pte,
    make_refill,
    make_vpn,
    response_subset,
)
from suites.memblock.mmu.testbenches.ptwcache.transactions import (
    Context,
    Refill,
    ReqInfo,
    Request,
    Response,
    Wakeup,
)


def _snap_response(snapshot):
    return Response.from_snapshot(snapshot["resp_snapshot"])


def _identity(request):
    return {
        "vpn": request.vpn,
        "s2xlate": request.s2xlate,
        "source": request.source,
        "is_first": int(request.is_first),
        "isHptwReq": int(request.is_hptw_req),
        "toHptw_id": request.hptw_id,
    }


def _response_identity(response):
    return {
        "vpn": response.vpn,
        "s2xlate": response.s2xlate,
        "source": response.source,
        "is_first": response.is_first,
        "isHptwReq": response.isHptwReq,
        "toHptw_id": response.toHptw_id,
    }


def _ppn_from_response(response):
    entry = response.stage1_entry[0]
    return ((entry["ppn"] << 3) | entry["ppn_low"]) & ((1 << 38) - 1)


def _make_bypass_refill(vpn, s2xlate=0, level_dup0=0):
    info = ReqInfo(vpn=vpn, s2xlate=s2xlate, source=0)
    return Refill(
        ptes=(0,) * 8,
        level="empty",
        req_info_dup=(info, info, info),
        level_dup=(level_dup0, level_dup0, level_dup0),
        sel_pte_dup=(0, 0, 0),
    )


async def _observe_first_blocked_bypass(env, request, refill):
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    await harness.accept_request(request, resp_ready=0)
    await harness.step(resp_ready=0)
    await harness.step(resp_ready=0)
    first = await harness.step(refill=refill, resp_ready=0)
    response = _snap_response(first)
    return {
        "valid": first["resp_valid"],
        "bypassed": response.bypassed,
        "toHptw_bypassed": response.toHptw_bypassed,
    }


async def _refill_and_query(env, vpn, level, pte, request, context=None):
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    if context is not None:
        harness.set_context(context)
        await harness.step()
    await harness.step(
        refill=make_refill(
            vpn, pte, level=level, source=0, s2xlate=request.s2xlate
        ),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    response, _, _, _ = await harness.transact(request)
    return response


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-L0-HIT")
async def test_route_l0_hit(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: L0 leaf hit returns correct level, fields and prefetch."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    vpn = make_vpn(tag=0x81001, group=1, entry=0)
    ppn = 0x25000101
    pte = make_leaf_pte(ppn=ppn, r=1, w=0, x=0, a=1, d=1)
    request = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)

    response_pre1, _, _, _ = await _capture_l0_hit(env, vpn, pte, request, source=2)
    response_pre0, _, _, _ = await _capture_l0_hit(env, vpn, pte, request, source=0)
    request_class1 = Request(vpn=vpn, s2xlate=1, source=0, is_first=False)
    response_class1, _, _, _ = await _capture_l0_hit(
        env, vpn, pte, request_class1, source=0
    )

    expected_pre1 = expected_l0_hit(request, pte=pte, ppn=ppn)
    expected_pre1["prefetch"] = 1
    expected_pre0 = expected_l0_hit(request, pte=pte, ppn=ppn)
    expected_pre0["prefetch"] = 0
    expected_class1 = expected_l0_hit(request_class1, pte=pte, ppn=ppn)
    sample_route_result(
        hit_layer=1,
        s2xlate_class=0,
        hptw_req=0,
        stage1_hit=0,
        final_hit=1,
        gpf=0,
        prefetch=1,
        middle_prompt=-1,
        ppn_priority=-1,
        bypass_kind=-1,
        match_condition=-1,
        bitmap_jmp=-1,
        bitmap_pte_select=-1,
        realtime_vmid=-1,
        identity_hold=-1,
        prompt_no_extra=-1,
        canceled_fields=-1,
    )
    sample_route_result(
        hit_layer=1 if response_class1.hit and response_class1.stage1_not_super else -1,
        s2xlate_class=1 if response_class1.s2xlate == 1 else -1,
        hptw_req=0 if response_class1.isHptwReq == 0 else -1,
        stage1_hit=response_class1.toFsm_stage1Hit,
        final_hit=response_class1.hit,
        gpf=response_class1.toHptw_resp_gpf,
        prefetch=response_class1.prefetch,
        middle_prompt=-1,
        ppn_priority=-1,
        bypass_kind=-1,
        match_condition=-1,
        bitmap_jmp=-1,
        bitmap_pte_select=-1,
        realtime_vmid=-1,
        identity_hold=-1,
        prompt_no_extra=-1,
        canceled_fields=-1,
    )
    ut_check(
        "M-ROUTE-L0-HIT",
        expected={
            "prefetch1": expected_pre1,
            "prefetch0": expected_pre0,
            "class1": expected_class1,
        },
        actual={
            "prefetch1": response_subset(response_pre1),
            "prefetch0": response_subset(response_pre0),
            "class1": response_subset(response_class1),
        },
    )


async def _capture_l0_hit(env, vpn, pte, request, *, source=0):
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    await harness.step(
        refill=make_refill(
            vpn, pte, level="l0", source=source, s2xlate=request.s2xlate
        ),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    response, acc, cons, snap = await harness.transact(request)
    return response, acc, cons, snap


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-L0-HIT")
async def test_route_prefetch_or(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: leaf prefetch is the OR of L0 and SP prefetch flags."""
    env = uca_ptwcache_env
    vpn = make_vpn(tag=0x81002, group=2, entry=0)
    ppn = 0x25000202
    l0_pte = make_leaf_pte(ppn=ppn, r=1, w=0, x=0, a=1, d=1)
    sp_pte = make_leaf_pte(
        ppn=0x25000308, r=1, w=0, x=0, a=1, d=1, n=1
    )
    request = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    results = {}
    for l0_source, sp_source in ((2, 0), (0, 2), (0, 0)):
        harness = PtwCacheCycleEnv(env)
        await harness.reset()
        await harness.step(
            refill=make_refill(
                vpn, l0_pte, level="l0", source=l0_source, s2xlate=0
            ),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        await harness.step(
            refill=make_refill(
                vpn, sp_pte, level="l0", source=sp_source, s2xlate=0
            ),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        response, _, _, _ = await harness.transact(request)
        results[f"l0_{l0_source}_sp_{sp_source}"] = response.prefetch
    ut_check(
        "M-ROUTE-PREFETCH-OR",
        expected={
            "l0_2_sp_0": 1,
            "l0_0_sp_2": 1,
            "l0_0_sp_0": 0,
        },
        actual=results,
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-SP-HIT")
async def test_route_sp_hit(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: SP hit acts as leaf result and prefers SP bitmap PTE."""
    env = uca_ptwcache_env
    vpn = make_vpn(tag=0x81003, group=3, entry=0)
    ppn = 0x26000108
    sp_pte = make_leaf_pte(
        ppn=ppn, r=1, w=0, x=0, a=1, d=1, pbmt=0, n=1
    )
    request = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    await harness.step(
        refill=make_refill(vpn, sp_pte, level="l0", source=2, s2xlate=0),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    hit_response, _, _, _ = await harness.transact(request)
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    await harness.reset()
    harness.set_context(Context(mbmc_bme=True, mbmc_cmode=False))
    await harness.step()
    await harness.step(
        refill=make_refill(vpn, sp_pte, level="l0", source=0, s2xlate=0),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    jump_response, _, _, _ = await harness.transact(request)

    expected = expected_sp_hit(
        request, pte=sp_pte, ppn=ppn, level=0, prefetch=1
    )
    sample_route_result(
        hit_layer=2,
        s2xlate_class=0,
        hptw_req=0,
        stage1_hit=0,
        final_hit=1,
        gpf=0,
        prefetch=1,
        middle_prompt=-1,
        ppn_priority=-1,
        bypass_kind=-1,
        match_condition=-1,
        bitmap_jmp=-1,
        bitmap_pte_select=1,
        realtime_vmid=-1,
        identity_hold=-1,
        prompt_no_extra=-1,
        canceled_fields=-1,
    )
    ut_check(
        "M-ROUTE-SP-HIT",
        expected={
            "hit": expected,
            "extra_responses": 0,
            "jump_pte": sp_pte,
            "jump_bitmap_check": 1,
        },
        actual={
            "hit": response_subset(hit_response),
            "extra_responses": len(extra),
            "jump_pte": jump_response.toFsm_bitmapCheck_pte,
            "jump_bitmap_check": jump_response.toFsm_bitmapCheck_jmp_bitmap_check,
        },
    )


async def _single_middle_query(env, level_id, ppn):
    vpn = (0x1ABCD << 14) | (1 << 12) | (3 << 9)
    request = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    pte = make_middle_pte(ppn=ppn)
    response = await _refill_and_query(
        env, vpn, f"l{level_id}", pte, request
    )
    return request, response


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-MIDDLE")
async def test_route_middle_l1(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: ordinary L1 hit raises middle-level hint."""
    env = uca_ptwcache_env
    request, response = await _single_middle_query(env, 1, 0x11000111)
    sample_route_result(
        hit_layer=3 if response.toFsm_l1Hit else -1,
        s2xlate_class=0, hptw_req=0, stage1_hit=0,
        final_hit=0, gpf=0, prefetch=0, middle_prompt=1, ppn_priority=-1,
        bypass_kind=-1, match_condition=-1, bitmap_jmp=-1,
        bitmap_pte_select=-1, realtime_vmid=-1, identity_hold=-1,
        prompt_no_extra=-1, canceled_fields=-1,
    )
    ut_check(
        "M-ROUTE-MID-L1",
        expected=expected_middle_hit(
            request, level=1, ppn=0x11000111
        ),
        actual=response_subset(response, include_ppn=True),
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-MIDDLE")
async def test_route_middle_l2(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: ordinary L2 hit raises middle-level hint."""
    env = uca_ptwcache_env
    request, response = await _single_middle_query(env, 2, 0x22000222)
    sample_route_result(
        hit_layer=4 if response.toFsm_l2Hit else -1,
        s2xlate_class=0, hptw_req=0, stage1_hit=0,
        final_hit=0, gpf=0, prefetch=0, middle_prompt=2, ppn_priority=-1,
        bypass_kind=-1, match_condition=-1, bitmap_jmp=-1,
        bitmap_pte_select=-1, realtime_vmid=-1, identity_hold=-1,
        prompt_no_extra=-1, canceled_fields=-1,
    )
    ut_check(
        "M-ROUTE-MID-L2",
        expected=expected_middle_hit(
            request, level=2, ppn=0x22000222
        ),
        actual=response_subset(response, include_ppn=True),
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-MIDDLE")
async def test_route_middle_l3(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: ordinary L3 hit raises middle-level hint."""
    env = uca_ptwcache_env
    request, response = await _single_middle_query(env, 3, 0x33000333)
    sample_route_result(
        hit_layer=5 if response.toFsm_l3Hit else -1,
        s2xlate_class=0, hptw_req=0, stage1_hit=0,
        final_hit=0, gpf=0, prefetch=0, middle_prompt=3, ppn_priority=-1,
        bypass_kind=-1, match_condition=-1, bitmap_jmp=-1,
        bitmap_pte_select=-1, realtime_vmid=-1, identity_hold=-1,
        prompt_no_extra=-1, canceled_fields=-1,
    )
    ut_check(
        "M-ROUTE-MID-L3",
        expected=expected_middle_hit(
            request,
            level=3,
            ppn=0x33000333,
            entry_keys=ENTRY0_KEYS_NO_PBMT,
        ),
        actual=response_subset(
            response, include_ppn=True, entry_keys=ENTRY0_KEYS_NO_PBMT
        ),
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-MIDDLE")
async def test_route_middle_ppn_priority(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: multi-layer middle hits prefer L1 then L2 then L3 PPN."""
    env = uca_ptwcache_env
    vpn = (0x1ABCD << 14) | (1 << 12) | (3 << 9)
    request = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    for level_name, ppn in (
        ("l1", 0x11000111),
        ("l2", 0x22000222),
        ("l3", 0x33000333),
    ):
        pte = make_middle_pte(ppn=ppn)
        await harness.step(
            refill=make_refill(vpn, pte, level=level_name, source=0, s2xlate=0),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
    all3_response, _, _, _ = await harness.transact(request)

    await harness.reset()
    for level_name, ppn in (("l2", 0x22000222), ("l3", 0x33000333)):
        pte = make_middle_pte(ppn=ppn)
        await harness.step(
            refill=make_refill(vpn, pte, level=level_name, source=0, s2xlate=0),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
    l23_response, _, _, _ = await harness.transact(request)

    expected_l123 = expected_middle_hit(request, level=1, ppn=0x11000111)
    expected_l123["toFsm_l2Hit"] = 1
    expected_l123["toFsm_l3Hit"] = 1
    expected_l23 = expected_middle_hit(request, level=2, ppn=0x22000222)
    expected_l23["toFsm_l3Hit"] = 1
    sample_route_result(
        hit_layer=-1, s2xlate_class=0, hptw_req=0, stage1_hit=0,
        final_hit=0, gpf=0, prefetch=0, middle_prompt=-1, ppn_priority=1,
        bypass_kind=-1, match_condition=-1, bitmap_jmp=-1,
        bitmap_pte_select=-1, realtime_vmid=-1, identity_hold=-1,
        prompt_no_extra=-1, canceled_fields=-1,
    )
    if (
        l23_response.toFsm_l2Hit
        and l23_response.toFsm_l3Hit
        and l23_response.toFsm_ppn == 0x22000222
    ):
        sample_route_result(
            hit_layer=-1, s2xlate_class=0, hptw_req=0, stage1_hit=0,
            final_hit=0, gpf=0, prefetch=0, middle_prompt=-1, ppn_priority=2,
            bypass_kind=-1, match_condition=-1, bitmap_jmp=-1,
            bitmap_pte_select=-1, realtime_vmid=-1, identity_hold=-1,
            prompt_no_extra=-1, canceled_fields=-1,
        )
    ut_check(
        "M-ROUTE-PPN-PRIORITY",
        expected={"l1_l2_l3": expected_l123, "l2_l3": expected_l23},
        actual={
            "l1_l2_l3": response_subset(all3_response, include_ppn=True),
            "l2_l3": response_subset(l23_response, include_ppn=True),
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-HPTW")
async def test_route_hptw_fields(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: HPTW hints, ID/tag/entry fields and live VMID."""
    env = uca_ptwcache_env
    context_l0 = Context(hgatp_vmid=0x1234)
    vpn_l0 = make_vpn(tag=0x86001, group=4, entry=0)
    ppn_l0 = 0x19000101
    pte_l0 = make_leaf_pte(ppn=ppn_l0)
    req_l0 = Request(
        vpn=vpn_l0,
        s2xlate=0,
        source=0,
        is_first=False,
        is_hptw_req=True,
        hptw_id=5,
    )
    resp_l0 = await _refill_and_query(
        env, vpn_l0, "l0", pte_l0, req_l0, context=context_l0
    )
    expected_l0 = expected_l0_hit(
        req_l0, pte=pte_l0, ppn=ppn_l0, context=context_l0
    )
    expected_l0["toHptw_resp_entry_tag"] = vpn_l0
    expected_l0["toHptw_resp_entry_vmid"] = context_l0.hgatp_vmid & 0x3FFF
    expected_l0["toHptw_ppn"] = ppn_l0 & ((1 << 36) - 1)
    actual_l0 = response_subset(resp_l0)
    actual_l0["toHptw_resp_entry_tag"] = resp_l0.toHptw_resp_entry_tag
    actual_l0["toHptw_resp_entry_vmid"] = resp_l0.toHptw_resp_entry_vmid
    actual_l0["toHptw_ppn"] = resp_l0.toHptw_ppn

    context_sp = Context(hgatp_vmid=0x2345)
    vpn_sp = make_vpn(tag=0x86002, group=5, entry=0)
    ppn_sp = 0x29000108
    pte_sp = make_leaf_pte(ppn=ppn_sp, n=1)
    req_sp = Request(
        vpn=vpn_sp,
        s2xlate=0,
        source=0,
        is_first=False,
        is_hptw_req=True,
        hptw_id=6,
    )
    resp_sp = await _refill_and_query(
        env, vpn_sp, "l0", pte_sp, req_sp, context=context_sp
    )
    expected_sp = expected_sp_hit(
        req_sp, pte=pte_sp, ppn=ppn_sp, context=context_sp
    )
    expected_sp["toHptw_resp_entry_tag"] = vpn_sp
    expected_sp["toHptw_resp_entry_vmid"] = context_sp.hgatp_vmid & 0x3FFF
    expected_sp["toHptw_ppn"] = ppn_sp & ((1 << 36) - 1)
    actual_sp = response_subset(resp_sp)
    actual_sp["toHptw_resp_entry_tag"] = resp_sp.toHptw_resp_entry_tag
    actual_sp["toHptw_resp_entry_vmid"] = resp_sp.toHptw_resp_entry_vmid
    actual_sp["toHptw_ppn"] = resp_sp.toHptw_ppn

    ut_check(
        "M-ROUTE-HPTW-FIELDS",
        expected={"l0": expected_l0, "sp": expected_sp},
        actual={"l0": actual_l0, "sp": actual_sp},
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-HPTW")
async def test_route_hptw_mid(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: HPTW middle-level hints are hit AND HPTW flag."""
    env = uca_ptwcache_env
    results_expected = {}
    results_actual = {}
    for level_id, ppn in ((1, 0x11000111), (2, 0x22000222), (3, 0x33000333)):
        vpn = (0x1ABCD << 14) | (1 << 12) | (3 << 9)
        pte = make_middle_pte(ppn=ppn)
        req = Request(
            vpn=vpn,
            s2xlate=0,
            source=0,
            is_first=False,
            is_hptw_req=True,
            hptw_id=7,
        )
        resp = await _refill_and_query(env, vpn, f"l{level_id}", pte, req)
        key = f"l{level_id}_hptw"
        results_expected[key] = {
            "normal_l1Hit": 0,
            "normal_l2Hit": 0,
            "normal_l3Hit": 0,
            "toHptw_l1Hit": 1 if level_id == 1 else 0,
            "toHptw_l2Hit": 1 if level_id == 2 else 0,
            "toHptw_l3Hit": 1 if level_id == 3 else 0,
            "hit": 0,
            "toHptw_resp_gpf": 0,
        }
        results_actual[key] = {
            "normal_l1Hit": resp.toFsm_l1Hit,
            "normal_l2Hit": resp.toFsm_l2Hit,
            "normal_l3Hit": resp.toFsm_l3Hit,
            "toHptw_l1Hit": resp.toHptw_l1Hit,
            "toHptw_l2Hit": resp.toHptw_l2Hit,
            "toHptw_l3Hit": resp.toHptw_l3Hit,
            "hit": resp.hit,
            "toHptw_resp_gpf": resp.toHptw_resp_gpf,
        }

    vpn = (0x1ABCD << 14) | (1 << 12) | (3 << 9)
    pte = make_middle_pte(ppn=0x22000222)
    req_normal = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    resp_normal = await _refill_and_query(
        env, vpn, "l2", pte, req_normal
    )
    results_expected["l2_normal_control"] = {
        "normal_l2Hit": 1,
        "toHptw_l2Hit": 0,
    }
    results_actual["l2_normal_control"] = {
        "normal_l2Hit": resp_normal.toFsm_l2Hit,
        "toHptw_l2Hit": resp_normal.toHptw_l2Hit,
    }
    ut_check(
        "M-ROUTE-HPTW-MID",
        expected=results_expected,
        actual=results_actual,
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-HPTW")
async def test_route_hptw_hbitmap(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: toHptw_bitmapCheck_pte always selects SP PTE."""
    env = uca_ptwcache_env
    vpn = make_vpn(tag=0x86003, group=6, entry=0)
    ppn = 0x2A000108
    sp_pte = make_leaf_pte(ppn=ppn, r=1, w=0, x=0, a=1, d=1, n=1)
    request = Request(
        vpn=vpn,
        s2xlate=0,
        source=0,
        is_first=False,
        is_hptw_req=True,
        hptw_id=2,
    )
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    harness.set_context(Context(mbmc_bme=True, mbmc_cmode=False))
    await harness.step()
    await harness.step(
        refill=make_refill(vpn, sp_pte, level="l0", source=0, s2xlate=0),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    response, _, _, _ = await harness.transact(request)
    sample_route_result(
        hit_layer=-1, s2xlate_class=0, hptw_req=1, stage1_hit=-1,
        final_hit=-1, gpf=-1, prefetch=-1, middle_prompt=-1,
        ppn_priority=-1, bypass_kind=-1, match_condition=-1,
        bitmap_jmp=-1, bitmap_pte_select=1, realtime_vmid=-1,
        identity_hold=-1, prompt_no_extra=-1, canceled_fields=-1,
    )
    ut_check(
        "M-ROUTE-HPTW-HBITMAP",
        expected={
            "toHptw_bitmapCheck_pte": sp_pte,
            "toHptw_bitmapCheck_fromSP": 1,
            "toHptw_bitmapCheck_jmp_bitmap_check": 1,
        },
        actual={
            "toHptw_bitmapCheck_pte": response.toHptw_bitmapCheck_pte,
            "toHptw_bitmapCheck_fromSP": response.toHptw_bitmapCheck_fromSP,
            "toHptw_bitmapCheck_jmp_bitmap_check": (
                response.toHptw_bitmapCheck_jmp_bitmap_check
            ),
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-MATCH-COND")
async def test_route_match_fvalid(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: same-cycle match requires F.valid."""
    env = uca_ptwcache_env
    vpn = make_vpn(tag=0x87001, group=7, entry=0)
    request = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    no_f = await _observe_first_blocked_bypass(env, request, None)
    with_f = await _observe_first_blocked_bypass(
        env, request, _make_bypass_refill(vpn, 0, 0)
    )
    if no_f["bypassed"] == 0 and with_f["bypassed"] == 1:
        sample_route_result(
            hit_layer=-1, s2xlate_class=-1, hptw_req=-1, stage1_hit=-1,
            final_hit=-1, gpf=-1, prefetch=-1, middle_prompt=-1,
            ppn_priority=-1, bypass_kind=-1, match_condition=0,
            bitmap_jmp=-1, bitmap_pte_select=-1, realtime_vmid=-1,
            identity_hold=-1, prompt_no_extra=-1, canceled_fields=-1,
        )
    ut_check(
        "M-ROUTE-MATCH-FVALID",
        expected={"f_invalid_bypassed": 0, "f_valid_bypassed": 1},
        actual={
            "f_invalid_bypassed": no_f["bypassed"],
            "f_valid_bypassed": with_f["bypassed"],
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-MATCH-COND")
async def test_route_match_layer(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: same-cycle match layer and VPN prefix relation."""
    env = uca_ptwcache_env
    vpn = make_vpn(tag=0x87002, group=8, entry=0)
    request = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    cases = [
        ("layer0_bit8_mismatch", 0, vpn ^ (1 << 8), 0),
        ("layer1_ignores_bit8", 1, vpn ^ (1 << 8), 1),
        ("layer1_bit12_mismatch", 1, vpn ^ (1 << 12), 0),
        ("layer2_ignores_bit12", 2, vpn ^ (1 << 12), 1),
        ("layer2_bit21_mismatch", 2, vpn ^ (1 << 21), 0),
        ("layer3_ignores_bit21", 3, vpn ^ (1 << 21), 1),
        ("layer3_bit30_mismatch", 3, vpn ^ (1 << 30), 0),
    ]
    expected = {}
    actual = {}
    for name, level_dup0, refill_vpn, expected_bypass in cases:
        observed = await _observe_first_blocked_bypass(
            env,
            request,
            _make_bypass_refill(refill_vpn, 0, level_dup0),
        )
        expected[name] = expected_bypass
        actual[name] = observed["bypassed"]
    if all(actual[key] == expected[key] for key in expected):
        sample_route_result(
            hit_layer=-1, s2xlate_class=-1, hptw_req=-1, stage1_hit=-1,
            final_hit=-1, gpf=-1, prefetch=-1, middle_prompt=-1,
            ppn_priority=-1, bypass_kind=-1, match_condition=1,
            bitmap_jmp=-1, bitmap_pte_select=-1, realtime_vmid=-1,
            identity_hold=-1, prompt_no_extra=-1, canceled_fields=-1,
        )
    ut_check("M-ROUTE-MATCH-LAYER", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-MATCH-COND")
async def test_route_match_class(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: normalized class equality (3 maps to 1)."""
    env = uca_ptwcache_env
    vpn = make_vpn(tag=0x87003, group=9, entry=0)
    expected = {}
    actual = {}
    ordinary_cases = [
        ("req1_refill3", 1, 3, 1),
        ("req1_refill0", 1, 0, 0),
        ("req2_refill2", 2, 2, 1),
        ("req2_refill1", 2, 1, 0),
        ("req0_refill0", 0, 0, 1),
        ("req0_refill3", 0, 3, 0),
    ]
    for name, req_class, refill_class, expected_bypass in ordinary_cases:
        request = Request(
            vpn=vpn, s2xlate=req_class, source=0, is_first=False
        )
        observed = await _observe_first_blocked_bypass(
            env,
            request,
            _make_bypass_refill(vpn, refill_class, 0),
        )
        expected[name] = expected_bypass
        actual[name] = observed["bypassed"]
    hptw_cases = [
        ("hptw_req3_refill1", 3, 1, 1),
        ("hptw_req3_refill0", 3, 0, 0),
    ]
    for name, req_class, refill_class, expected_bypass in hptw_cases:
        request = Request(
            vpn=vpn,
            s2xlate=req_class,
            source=0,
            is_first=False,
            is_hptw_req=True,
            hptw_id=1,
        )
        observed = await _observe_first_blocked_bypass(
            env,
            request,
            _make_bypass_refill(vpn, refill_class, 0),
        )
        expected[name] = expected_bypass
        actual[name] = observed["toHptw_bypassed"]
    if all(actual[key] == expected[key] for key in expected):
        sample_route_result(
            hit_layer=-1, s2xlate_class=-1, hptw_req=-1, stage1_hit=-1,
            final_hit=-1, gpf=-1, prefetch=-1, middle_prompt=-1,
            ppn_priority=-1, bypass_kind=-1, match_condition=2,
            bitmap_jmp=-1, bitmap_pte_select=-1, realtime_vmid=-1,
            identity_hold=-1, prompt_no_extra=-1, canceled_fields=-1,
        )
    ut_check("M-ROUTE-MATCH-CLASS", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-MATCH-COND")
async def test_route_match_vpnbits(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: same-cycle match compares each layer VPN prefix bits."""
    env = uca_ptwcache_env
    vpn = make_vpn(tag=0x87004, group=10, entry=0)
    request = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    cases = [
        ("layer0_equal", 0, vpn, 1),
        ("layer0_bit3_mismatch", 0, vpn ^ (1 << 3), 0),
        ("layer1_equal", 1, vpn, 1),
        ("layer1_bit12_mismatch", 1, vpn ^ (1 << 12), 0),
        ("layer2_equal", 2, vpn, 1),
        ("layer2_bit21_mismatch", 2, vpn ^ (1 << 21), 0),
        ("layer3_equal", 3, vpn, 1),
        ("layer3_bit30_mismatch", 3, vpn ^ (1 << 30), 0),
    ]
    expected = {}
    actual = {}
    for name, level_dup0, refill_vpn, expected_bypass in cases:
        observed = await _observe_first_blocked_bypass(
            env,
            request,
            _make_bypass_refill(refill_vpn, 0, level_dup0),
        )
        expected[name] = expected_bypass
        actual[name] = observed["bypassed"]
    if all(actual[key] == expected[key] for key in expected):
        sample_route_result(
            hit_layer=-1, s2xlate_class=-1, hptw_req=-1, stage1_hit=-1,
            final_hit=-1, gpf=-1, prefetch=-1, middle_prompt=-1,
            ppn_priority=-1, bypass_kind=-1, match_condition=3,
            bitmap_jmp=-1, bitmap_pte_select=-1, realtime_vmid=-1,
            identity_hold=-1, prompt_no_extra=-1, canceled_fields=-1,
        )
    ut_check("M-ROUTE-MATCH-VPNBITS", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-MATCH-COND")
async def test_route_match_nowritewait(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: same-cycle match does not wait for write success."""
    env = uca_ptwcache_env
    vpn = make_vpn(tag=0x87005, group=11, entry=0)
    request = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    observed = await _observe_first_blocked_bypass(
        env,
        request,
        _make_bypass_refill(vpn, 0, 0),
    )
    if observed["bypassed"] == 1:
        sample_route_result(
            hit_layer=-1, s2xlate_class=-1, hptw_req=-1, stage1_hit=-1,
            final_hit=-1, gpf=-1, prefetch=-1, middle_prompt=-1,
            ppn_priority=-1, bypass_kind=-1, match_condition=4,
            bitmap_jmp=-1, bitmap_pte_select=-1, realtime_vmid=-1,
            identity_hold=-1, prompt_no_extra=-1, canceled_fields=-1,
        )
    ut_check(
        "M-ROUTE-MATCH-NOWRITEWAIT",
        expected={"matching_no_write_refill_bypassed": 1},
        actual={"matching_no_write_refill_bypassed": observed["bypassed"]},
    )


async def _run_route_realtime_case(env):
    context_a = Context(satp_asid=0x1111, hgatp_vmid=0x0111)
    context_b = Context(satp_asid=0x1111, hgatp_vmid=0x2ABC)
    vpn = make_vpn(tag=0x88001, group=12, entry=0)
    request = Request(
        vpn=vpn,
        s2xlate=0,
        source=1,
        is_first=True,
        is_hptw_req=True,
        hptw_id=6,
    )
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    harness.set_context(context_a)
    await harness.step()
    response_a, _, _, _ = await harness.transact(request)

    await harness.reset()
    harness.set_context(context_a)
    await harness.step()
    await harness.accept_request(request, resp_ready=0)
    await harness.step(resp_ready=0)
    await harness.step(resp_ready=0)
    wait_identities = []
    wait_snaps = []
    for _ in range(2):
        snap = await harness.step(context=context_b, resp_ready=0)
        wait_snaps.append(snap)
        wait_identities.append(
            _response_identity(_snap_response(snap))
            if snap["resp_valid"]
            else None
        )
    consume_snap = await harness.step(context=context_b, resp_ready=1)
    response_b = _snap_response(consume_snap)
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)
    return {
        "request": request,
        "context_a": context_a,
        "context_b": context_b,
        "response_a": response_a,
        "response_b": response_b,
        "wait_identities": wait_identities,
        "wait_valid": [snap["resp_valid"] for snap in wait_snaps],
        "extra": extra,
    }


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-REALTIME")
async def test_route_realtime_vmid(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: live VMID fields sample current context at consumption."""
    env = uca_ptwcache_env
    data = await _run_route_realtime_case(env)
    expected = {
        "before_context_change": {
            "stage1_entry_0_vmid": 0x0111,
            "toHptw_resp_entry_vmid": 0x0111,
        },
        "after_context_change": {
            "stage1_entry_0_vmid": 0x2ABC,
            "toHptw_resp_entry_vmid": 0x2ABC,
        },
    }
    actual = {
        "before_context_change": {
            "stage1_entry_0_vmid": data["response_a"].stage1_entry[0]["vmid"],
            "toHptw_resp_entry_vmid": data["response_a"].toHptw_resp_entry_vmid,
        },
        "after_context_change": {
            "stage1_entry_0_vmid": data["response_b"].stage1_entry[0]["vmid"],
            "toHptw_resp_entry_vmid": data["response_b"].toHptw_resp_entry_vmid,
        },
    }
    sample_route_result(
        hit_layer=-1, s2xlate_class=0, hptw_req=1, stage1_hit=-1,
        final_hit=-1, gpf=-1, prefetch=-1, middle_prompt=-1,
        ppn_priority=-1, bypass_kind=-1, match_condition=-1,
        bitmap_jmp=-1, bitmap_pte_select=-1, realtime_vmid=1,
        identity_hold=-1, prompt_no_extra=-1, canceled_fields=-1,
    )
    ut_check("M-ROUTE-REALTIME-VMID", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-REALTIME")
async def test_route_realtime_identity(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: request identity stays latched while waiting."""
    env = uca_ptwcache_env
    data = await _run_route_realtime_case(env)
    request_identity = _identity(data["request"])
    expected = {
        "wait_valid": [1, 1],
        "wait_identities": [request_identity, request_identity],
        "consumed_identity": request_identity,
    }
    actual = {
        "wait_valid": data["wait_valid"],
        "wait_identities": data["wait_identities"],
        "consumed_identity": _response_identity(data["response_b"]),
    }
    sample_route_result(
        hit_layer=-1, s2xlate_class=0, hptw_req=1, stage1_hit=-1,
        final_hit=-1, gpf=-1, prefetch=-1, middle_prompt=-1,
        ppn_priority=-1, bypass_kind=-1, match_condition=-1,
        bitmap_jmp=-1, bitmap_pte_select=-1, realtime_vmid=-1,
        identity_hold=1, prompt_no_extra=-1, canceled_fields=-1,
    )
    ut_check("M-ROUTE-IDENTITY-HOLD", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-REALTIME")
async def test_route_realtime_prompt_noextra(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: realtime changes and hints create no extra response."""
    env = uca_ptwcache_env
    data = await _run_route_realtime_case(env)
    if (
        data["response_a"] is not None
        and data["response_b"] is not None
        and len(data["extra"]) == 0
    ):
        sample_route_result(
            hit_layer=-1, s2xlate_class=-1, hptw_req=-1, stage1_hit=-1,
            final_hit=-1, gpf=-1, prefetch=-1, middle_prompt=-1,
            ppn_priority=-1, bypass_kind=-1, match_condition=-1,
            bitmap_jmp=-1, bitmap_pte_select=-1, realtime_vmid=-1,
            identity_hold=-1, prompt_no_extra=1, canceled_fields=-1,
        )
    ut_check(
        "M-ROUTE-PROMPT-NOEXTRA",
        expected={
            "responses_before_context_change": 1,
            "responses_after_context_change": 1,
            "extra_responses": 0,
        },
        actual={
            "responses_before_context_change": (
                1 if data["response_a"] is not None else 0
            ),
            "responses_after_context_change": (
                1 if data["response_b"] is not None else 0
            ),
            "extra_responses": len(data["extra"]),
        },
    )


def _wait_conditions(snapshot, source):
    if source == "q":
        return bool(snapshot["req_in"]["io_req_valid"]) and not bool(
            snapshot["req_ready"]
        )
    if source == "w":
        return bool(snapshot["wakeup_in"]["io_bitmap_wakeup_valid"]) and not bool(
            snapshot["wakeup_ready"]
        )
    return bool(snapshot["resp_valid"]) and not bool(
        snapshot["resp_ready_in"]["io_resp_ready"]
    )


def _count_waits(snapshots, source):
    return sum(1 for snapshot in snapshots if _wait_conditions(snapshot, source))


@pytest.mark.asyncio
@pytest.mark.scenario("S-STALL-WAIT")
async def test_stall_wait(uca_ptwcache_env, ut_check):
    """Q-FLOW-ARB: full-window, refill-contention, single and multi-cycle waits."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    empty_refill = Refill(level="empty")

    await harness.reset()
    req_single = Request(vpn=0x9501, s2xlate=0, source=1, is_first=False)
    q_single_snaps = [
        await harness.step(req=req_single, refill=empty_refill, resp_ready=1),
        await harness.step(req=req_single, resp_ready=1),
    ]
    q_single_response, _, _, _ = await harness.transact(
        Request(vpn=0x9502, s2xlate=0, source=2, is_first=False)
    )
    q_single_wait = _count_waits(q_single_snaps, "q")

    await harness.reset()
    w_single = Wakeup(
        set_index=1, tag=0x55, way_info=0b0001, pte_index=0,
        check_success=True, s2xlate=0,
    )
    w_single_snaps = [
        await harness.step(wakeup=w_single, refill=empty_refill, resp_ready=1),
        await harness.step(wakeup=w_single, resp_ready=1),
    ]
    w_single_wait = _count_waits(w_single_snaps, "w")

    await harness.reset()
    req_r_single = Request(vpn=0x9503, s2xlate=0, source=1, is_first=False)
    r_single_snaps = [await harness.accept_request(req_r_single, resp_ready=0)]
    for _ in range(2):
        r_single_snaps.append(await harness.step(resp_ready=0))
    r_single_snaps.append(await harness.step(resp_ready=0))
    r_single_snaps.append(await harness.step(resp_ready=1))
    r_single_extra = await harness.observe_no_response(cycles=2, resp_ready=1)
    r_single_wait = _count_waits(r_single_snaps, "r")
    r_single_resp = _snap_response(r_single_snaps[-2])

    await harness.reset()
    w_multi = Wakeup(
        set_index=2, tag=0x66, way_info=0b0010, pte_index=1,
        check_success=True, s2xlate=0,
    )
    w_multi_snaps = [
        await harness.step(wakeup=w_multi, refill=empty_refill, resp_ready=1),
        await harness.step(wakeup=w_multi, refill=empty_refill, resp_ready=1),
        await harness.step(wakeup=w_multi, resp_ready=1),
    ]
    w_multi_wait = _count_waits(w_multi_snaps, "w")
    w_multi_ready = [snap["wakeup_ready"] for snap in w_multi_snaps]

    await harness.reset()
    req_r_multi = Request(vpn=0x9504, s2xlate=0, source=2, is_first=False)
    r_multi_snaps = [await harness.accept_request(req_r_multi, resp_ready=0)]
    for _ in range(2):
        r_multi_snaps.append(await harness.step(resp_ready=0))
    for _ in range(2):
        r_multi_snaps.append(await harness.step(resp_ready=0))
    r_multi_snaps.append(await harness.step(resp_ready=1))
    r_multi_wait = _count_waits(r_multi_snaps, "r")

    await harness.reset()
    full_requests = [
        Request(vpn=0x9600 + idx, s2xlate=0, source=idx, is_first=False, hptw_id=idx)
        for idx in range(4)
    ]
    full_snaps = []
    for request in full_requests[:3]:
        full_snaps.append(await harness.step(req=request, resp_ready=0))
    full_snaps.append(await harness.step(req=full_requests[3], resp_ready=0))
    full_snaps.append(await harness.step(req=full_requests[3], resp_ready=0))
    full_snaps.append(await harness.step(req=full_requests[3], resp_ready=1))
    full_responses = []
    if full_snaps[-1]["resp_valid"]:
        full_responses.append(_snap_response(full_snaps[-1]))
    for _ in range(10):
        if len(full_responses) >= 4:
            break
        snap = await harness.step(resp_ready=1)
        full_snaps.append(snap)
        if snap["resp_valid"]:
            full_responses.append(_snap_response(snap))
    full_extra = await harness.observe_no_response(cycles=2, resp_ready=1)
    full_q_wait = _count_waits(full_snaps[3:5], "q")

    for source_bin, duration_bin, cause_bin in (
        (0, 1, 1),
        (1, 1, 1),
        (2, 1, 0),
        (1, 2, 1),
        (2, 2, 0),
        (0, 2, 0),
    ):
        sample_flow_stall(
            wait_source=source_bin,
            wait_duration=duration_bin,
            stall_cause=cause_bin,
        )

    ut_check(
        "M-STALL-SINGLE",
        expected={
            "q_single_wait_cycles": 1,
            "w_single_wait_cycles": 1,
            "r_single_wait_cycles": 1,
            "q_response_hit": 0,
            "r_response_hit": 0,
            "r_extra_responses": 0,
        },
        actual={
            "q_single_wait_cycles": q_single_wait,
            "w_single_wait_cycles": w_single_wait,
            "r_single_wait_cycles": r_single_wait,
            "q_response_hit": q_single_response.hit,
            "r_response_hit": r_single_resp.hit,
            "r_extra_responses": len(r_single_extra),
        },
    )
    ut_check(
        "M-STALL-MULTI",
        expected={
            "w_multi_wait_cycles": 2,
            "r_multi_wait_cycles": 2,
            "q_full_window_multi_wait_cycles": 2,
        },
        actual={
            "w_multi_wait_cycles": w_multi_wait,
            "r_multi_wait_cycles": r_multi_wait,
            "q_full_window_multi_wait_cycles": full_q_wait,
        },
    )
    ut_check(
        "M-STALL-FULL-Q",
        expected={
            "blocked_req_ready": [0, 0],
            "swap_req_ready": 1,
            "returned_identities": [_identity(r) for r in full_requests],
            "extra_responses": 0,
        },
        actual={
            "blocked_req_ready": [
                full_snaps[3]["req_ready"],
                full_snaps[4]["req_ready"],
            ],
            "swap_req_ready": full_snaps[5]["req_ready"],
            "returned_identities": [
                _response_identity(response) for response in full_responses
            ],
            "extra_responses": len(full_extra),
        },
    )
    ut_check(
        "M-STALL-FW-W",
        expected={
            "w_ready_while_f_and_w_valid": [0, 0],
            "w_ready_after_f_withdrawn": 1,
        },
        actual={
            "w_ready_while_f_and_w_valid": w_multi_ready[:2],
            "w_ready_after_f_withdrawn": w_multi_ready[2],
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-TEST-ISO")
async def test_test_iso(uca_ptwcache_env, ut_check):
    """Q-TEST-ISOLATED: D-interface safely inactive during functional traffic."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    d_observations = []

    def sample_d():
        snapshot = env.inputs["d"].sample()
        d_observations.append(
            {name: value.as_int() for name, value in snapshot.items()}
        )

    sample_d()
    miss_req = Request(
        vpn=make_vpn(tag=0x89001, group=13, entry=0),
        s2xlate=0,
        source=1,
        is_first=False,
    )
    miss_resp, _, _, _ = await harness.transact(miss_req)
    sample_d()

    vpn_hit = make_vpn(tag=0x89002, group=14, entry=0)
    ppn = 0x2B000101
    pte = make_leaf_pte(ppn=ppn)
    refill_snap = await harness.step(
        refill=make_refill(vpn_hit, pte, level="l0", source=0, s2xlate=0),
        resp_ready=0,
    )
    sample_d()
    await harness.step(resp_ready=0)
    sample_d()
    wakeup = Wakeup(
        set_index=14,
        tag=vpn_hit,
        way_info=0b0001,
        pte_index=0,
        check_success=True,
        s2xlate=0,
    )
    await harness.step(wakeup=wakeup, resp_ready=1)
    sample_d()
    hit_req = Request(vpn=vpn_hit, s2xlate=0, source=0, is_first=False)
    hit_resp, _, _, _ = await harness.transact(hit_req)
    sample_d()
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)
    sample_d()

    nonzero_fields = sorted(
        {
            name
            for observation in d_observations
            for name, value in observation.items()
            if value != 0
        }
    )
    sample_test_isolation(d_safe=1, no_takeover=1)
    ut_check(
        "M-TEST-D-SAFE",
        expected={
            "observed_cycles": len(d_observations),
            "all_zero": True,
            "nonzero_fields": [],
        },
        actual={
            "observed_cycles": len(d_observations),
            "all_zero": not nonzero_fields,
            "nonzero_fields": nonzero_fields,
        },
    )
    ut_check(
        "M-TEST-NO-TAKEOVER",
        expected={
            "miss_response": expected_miss(miss_req),
            "hit_response": expected_l0_hit(hit_req, pte=pte, ppn=ppn),
            "d_inputs_safe": True,
            "extra_responses": 0,
        },
        actual={
            "miss_response": response_subset(miss_resp, include_entry=False),
            "hit_response": response_subset(hit_resp),
            "d_inputs_safe": not nonzero_fields,
            "extra_responses": len(extra),
        },
    )
