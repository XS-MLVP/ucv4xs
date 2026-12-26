"""Batch 2 scenario implementations for PtwCache."""

import pytest

from suites.memblock.mmu.testbenches.ptwcache.coverage import (
    sample_flow_order,
    sample_hptw_ppn,
    sample_open_bypass,
    sample_store_fill,
    sample_store_w_bitmap,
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
from suites.memblock.mmu.testbenches.ptwcache.transactions import Context, Refill, Request, Response, Sfence, Wakeup


def _tree_victim(state):
    if (state >> 2) & 1:
        return 2 | ((state >> 1) & 1)
    return state & 1


def _tree_update(state, way):
    w1 = (way >> 1) & 1
    w0 = way & 1
    new_b2 = 0 if w1 else 1
    new_b1 = (0 if w0 else 1) if w1 else ((state >> 1) & 1)
    new_b0 = (state & 1) if w1 else (0 if w0 else 1)
    return (new_b2 << 2) | (new_b1 << 1) | new_b0


def _ppn_from_response(response):
    entry = response.stage1_entry[0]
    return ((entry["ppn"] << 3) | entry["ppn_low"]) & ((1 << 38) - 1)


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


def _snap_response(snapshot):
    return Response.from_snapshot(snapshot["resp_snapshot"])


@pytest.mark.asyncio
@pytest.mark.scenario("S-ORDER-BASIC")
async def test_order_basic_latency_and_sequence(uca_ptwcache_env, ut_check):
    """Q-FLOW-ORDER: empty-pipeline three-cycle latency and ordered returns."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    requests = [
        Request(vpn=0x3111, s2xlate=0, source=1, is_first=False, hptw_id=1),
        Request(vpn=0x3222, s2xlate=1, source=2, is_first=True, hptw_id=2),
        Request(vpn=0x3333, s2xlate=2, source=0, is_first=False, hptw_id=3),
    ]
    sent = 0
    accepted = []
    responses = []
    for _ in range(16):
        request = requests[sent] if sent < len(requests) else None
        snap = await harness.step(req=request, resp_ready=1)
        if request is not None and snap["req_ready"]:
            accepted.append((request, snap["cycle"]))
            sent += 1
        if snap["resp_valid"]:
            responses.append((_snap_response(snap), snap["cycle"]))
        if sent == len(requests) and len(responses) == len(requests):
            break
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    latency = responses[0][1] - accepted[0][1]
    expected_sequence = [
        {
            **{key: _identity(request)[key] for key in _identity(request)},
            "hit": 0,
            "prefetch": 0,
            "bypassed": 0,
        }
        for request, _ in accepted
    ]
    actual_sequence = [
        {
            **_response_identity(response),
            "hit": response.hit,
            "prefetch": response.prefetch,
            "bypassed": response.bypassed,
        }
        for response, _ in responses
    ]
    ut_check(
        "M-ORDER-LATENCY",
        expected=3,
        actual=latency,
    )
    ut_check(
        "M-ORDER-SEQ",
        expected={
            "accepted": len(requests),
            "returned": len(responses),
            "sequence": expected_sequence,
            "extra_responses": 0,
        },
        actual={
            "accepted": len(accepted),
            "returned": len(responses),
            "sequence": actual_sequence,
            "extra_responses": len(extra),
        },
    )
    sample_flow_order(
        q_latency=3 if latency == 3 else -1,
        accepted_sequence=3 if len(accepted) == 3 else -1,
        r_hold_valid=-1,
        r_hold_identity=-1,
        full_window_block=-1,
        same_cycle_swap=-1,
        drain_no_loss=(
            1
            if len(extra) == 0 and len(responses) == len(requests)
            else -1
        ),
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-FILL-L0-VICTIM")
async def test_fill_l0_victim(uca_ptwcache_env, ut_check):
    """Q-STORE-FILL: full-group refill uses the 3-bit replacement tree."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    group = 40
    tags = [0x40000 + idx for idx in range(8)]
    ppns = [0x40000001 + idx * 0x1000 for idx in range(8)]
    vpns = [make_vpn(tag=tag, group=group, entry=0) for tag in tags]
    ptes = [make_leaf_pte(ppn=ppn) for ppn in ppns]

    model_state = 0
    expected_ways = [0, 1, 2, 3]
    for way in expected_ways:
        model_state = _tree_update(model_state, way)
        sample_store_fill(
            level_select=1,
            level_replica=0,
            l0_way_kind=0,
            fill_decision=0,
            sp_convert=0,
            pbmt_select=-1,
            bitmap_gate=0,
            flush_priority=-1,
        )

    way_actual = []
    hit_sets_actual = []
    hit_sets_expected = []
    way_to_tag = {}
    for idx in range(4):
        refill = make_refill(vpns[idx], ptes[idx], level="l0", source=0, s2xlate=0)
        fill_snap = await harness.step(refill=refill, resp_ready=0)
        await harness.step(resp_ready=0)
        way_actual.append(fill_snap["l0_way_info"])
        way_to_tag[expected_ways[idx]] = idx

    for idx in range(4, 8):
        victim = _tree_victim(model_state)
        expected_ways.append(victim)
        refill = make_refill(vpns[idx], ptes[idx], level="l0", source=0, s2xlate=0)
        fill_snap = await harness.step(refill=refill, resp_ready=0)
        await harness.step(resp_ready=0)
        way_actual.append(fill_snap["l0_way_info"])
        way_to_tag[victim] = idx
        model_state = _tree_update(model_state, victim)

        active_tags = set(way_to_tag.values())
        expected_hits = {
            str(tag_idx): 1 if tag_idx in active_tags else 0
            for tag_idx in range(8)
        }
        actual_hits = {}
        for tag_idx in range(8):
            request = Request(
                vpn=vpns[tag_idx],
                s2xlate=0,
                source=0,
                is_first=False,
            )
            response, _, _, _ = await harness.transact(request)
            actual_hits[str(tag_idx)] = response.hit
        hit_sets_actual.append(actual_hits)
        hit_sets_expected.append(expected_hits)
        sample_store_fill(
            level_select=1,
            level_replica=0,
            l0_way_kind=1,
            fill_decision=0,
            sp_convert=0,
            pbmt_select=-1,
            bitmap_gate=0,
            flush_priority=-1,
        )

    extra = await harness.observe_no_response(cycles=2, resp_ready=1)
    ut_check(
        "M-FILL-VICTIM-TREE",
        expected={
            "victim_sequence": expected_ways,
            "way_info_onehot": [1 << way for way in expected_ways],
            "hit_sets": hit_sets_expected,
            "extra_responses": 0,
        },
        actual={
            "victim_sequence": [
                (value.bit_length() - 1) if value else -1 for value in way_actual
            ],
            "way_info_onehot": way_actual,
            "hit_sets": hit_sets_actual,
            "extra_responses": len(extra),
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-FILL-SP")
async def test_fill_sp(uca_ptwcache_env, ut_check):
    """Q-STORE-FILL: N/PTE[13:10] leaf-to-SP qualification and SP hit fields."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)

    await harness.reset()
    vpn_pos = make_vpn(tag=0x51001, group=50, entry=0)
    ppn_pos = 0x12345678
    pte_pos = make_leaf_pte(ppn=ppn_pos, r=1, w=0, x=0, a=1, d=1, n=1)
    await harness.step(
        refill=make_refill(vpn_pos, pte_pos, level="l0", source=0, s2xlate=0),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    pos_request = Request(vpn=vpn_pos, s2xlate=0, source=0, is_first=False)
    pos_response, _, _, _ = await harness.transact(pos_request)
    harness.set_replica_context(0, Context(satp_asid=0x9999))
    replica0_mismatch_response, _, _, _ = await harness.transact(pos_request)
    harness.clear_replica_contexts()
    sample_store_fill(
        level_select=1,
        level_replica=0,
        l0_way_kind=0,
        fill_decision=0,
        sp_convert=1,
        pbmt_select=-1,
        bitmap_gate=0,
        flush_priority=-1,
    )

    await harness.reset()
    vpn_neg0 = make_vpn(tag=0x51002, group=51, entry=0)
    ppn_neg0 = 0x12345678
    pte_neg0 = make_leaf_pte(ppn=ppn_neg0, r=1, w=0, x=0, a=1, d=1, n=0)
    await harness.step(
        refill=make_refill(vpn_neg0, pte_neg0, level="l0", source=0, s2xlate=0),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    neg0_request = Request(vpn=vpn_neg0, s2xlate=0, source=0, is_first=False)
    neg0_response, _, _, _ = await harness.transact(neg0_request)

    await harness.reset()
    vpn_neg1 = make_vpn(tag=0x51003, group=52, entry=0)
    ppn_neg1 = 0x12345679
    pte_neg1 = make_leaf_pte(ppn=ppn_neg1, r=1, w=0, x=0, a=1, d=1, n=1)
    await harness.step(
        refill=make_refill(vpn_neg1, pte_neg1, level="l0", source=0, s2xlate=0),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    neg1_request = Request(vpn=vpn_neg1, s2xlate=0, source=0, is_first=False)
    neg1_response, _, _, _ = await harness.transact(neg1_request)
    sample_store_fill(
        level_select=1,
        level_replica=0,
        l0_way_kind=0,
        fill_decision=0,
        sp_convert=0,
        pbmt_select=-1,
        bitmap_gate=0,
        flush_priority=-1,
    )

    await harness.reset()
    vpn_direct = make_vpn(tag=0x51004, group=53, entry=0)
    ppn_direct = 0x12345688
    pte_direct = make_leaf_pte(ppn=ppn_direct, r=1, w=0, x=0, a=1, d=1, n=1)
    await harness.step(
        refill=make_refill(vpn_direct, pte_direct, level="sp", source=0, s2xlate=0),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    direct_request = Request(vpn=vpn_direct, s2xlate=0, source=0, is_first=False)
    direct_response, _, _, _ = await harness.transact(direct_request)
    sample_store_fill(
        level_select=2,
        level_replica=1,
        l0_way_kind=-1,
        fill_decision=0,
        sp_convert=-1,
        pbmt_select=-1,
        bitmap_gate=0,
        flush_priority=-1,
    )
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    ut_check(
        "M-FILL-SP-HIT",
        expected={
            "response": expected_sp_hit(
                pos_request, pte=pte_pos, ppn=ppn_pos, level=0, prefetch=0
            ),
            "direct_sp_response": expected_sp_hit(
                direct_request,
                pte=pte_direct,
                ppn=ppn_direct,
                level=0,
                prefetch=0,
            ),
            "replica0_mismatch_hit": 0,
            "extra_responses": 0,
        },
        actual={
            "response": response_subset(pos_response),
            "direct_sp_response": response_subset(direct_response),
            "replica0_mismatch_hit": replica0_mismatch_response.hit,
            "extra_responses": len(extra),
        },
    )
    ut_check(
        "M-FILL-SP-NEG",
        expected={
            "n0_ppn_low4_8": expected_l0_hit(
                neg0_request, pte=pte_neg0, ppn=ppn_neg0
            ),
            "n1_ppn_low4_9": expected_miss(neg1_request),
        },
        actual={
            "n0_ppn_low4_8": response_subset(neg0_response),
            "n1_ppn_low4_9": response_subset(neg1_response, include_entry=False),
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-FILL-L1")
async def test_fill_l1(uca_ptwcache_env, ut_check):
    """Q-STORE-FILL: L1 refill uses replica one group/tag rules."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    context_a = Context(
        satp_asid=0x1111,
        vsatp_asid=0x2222,
        hgatp_mode=0,
        hgatp_vmid=0x3333,
    )
    await harness.reset()
    harness.set_context(context_a)
    await harness.step()
    vpn = (0x1ABCD << 14) | (1 << 12) | (3 << 9)
    ppn = 0x10000101
    pte = make_middle_pte(ppn=ppn)
    await harness.step(
        refill=make_refill(vpn, pte, level="l1", source=0, s2xlate=0),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    request = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    hit_response, _, _, _ = await harness.transact(request)

    replica1_b = Context(
        satp_asid=0x9999,
        vsatp_asid=0x2222,
        hgatp_mode=0,
        hgatp_vmid=0x3333,
    )
    harness.set_replica_context(1, replica1_b)
    mismatch_response, _, _, _ = await harness.transact(request)
    harness.clear_replica_contexts()

    replica2_b = Context(
        satp_asid=0x7777,
        vsatp_asid=0x2222,
        hgatp_mode=0,
        hgatp_vmid=0x3333,
    )
    harness.set_replica_context(2, replica2_b)
    other_response, _, _, _ = await harness.transact(request)
    harness.clear_replica_contexts()
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    sample_store_fill(
        level_select=3,
        level_replica=2,
        l0_way_kind=-1,
        fill_decision=0,
        sp_convert=0,
        pbmt_select=-1,
        bitmap_gate=0,
        flush_priority=-1,
    )
    ut_check(
        "M-FILL-L1-REPLICA",
        expected={
            "hit": expected_middle_hit(
                request, level=1, ppn=ppn, context=context_a
            ),
            "replica1_mismatch_hit": 0,
            "replica1_mismatch_l1Hit": 0,
            "other_replica_change_hit": expected_middle_hit(
                request, level=1, ppn=ppn, context=context_a
            ),
            "extra_responses": 0,
        },
        actual={
            "hit": response_subset(hit_response, include_ppn=True),
            "replica1_mismatch_hit": mismatch_response.hit,
            "replica1_mismatch_l1Hit": mismatch_response.toFsm_l1Hit,
            "other_replica_change_hit": response_subset(
                other_response, include_ppn=True
            ),
            "extra_responses": len(extra),
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-FILL-L2L3")
async def test_fill_l2l3(uca_ptwcache_env, ut_check):
    """Q-STORE-FILL: L2 and L3 refills use replica two."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    context_a = Context(
        satp_asid=0x1111,
        vsatp_asid=0x2222,
        hgatp_mode=0,
        hgatp_vmid=0x3333,
    )
    replica2_b = Context(
        satp_asid=0x9999,
        vsatp_asid=0x2222,
        hgatp_mode=0,
        hgatp_vmid=0x3333,
    )
    replica1_b = Context(
        satp_asid=0x7777,
        vsatp_asid=0x2222,
        hgatp_mode=0,
        hgatp_vmid=0x3333,
    )

    async def run_level(level_name, level_id, vpn, ppn):
        await harness.reset()
        harness.set_context(context_a)
        await harness.step()
        pte = make_middle_pte(ppn=ppn)
        await harness.step(
            refill=make_refill(vpn, pte, level=level_name, source=0, s2xlate=0),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        request = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
        entry_keys = ENTRY0_KEYS_NO_PBMT if level_id == 3 else None
        kwargs = {} if entry_keys is None else {"entry_keys": entry_keys}
        hit_response, _, _, _ = await harness.transact(request)
        harness.set_replica_context(2, replica2_b)
        mismatch_response, _, _, _ = await harness.transact(request)
        harness.clear_replica_contexts()
        harness.set_replica_context(1, replica1_b)
        other_response, _, _, _ = await harness.transact(request)
        harness.clear_replica_contexts()
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        sample_store_fill(
            level_select=4 if level_id == 2 else 5,
            level_replica=4 if level_id == 3 else 3,
            l0_way_kind=-1,
            fill_decision=0,
            sp_convert=0,
            pbmt_select=-1,
            bitmap_gate=0,
            flush_priority=-1,
        )
        hit_flag = "l2Hit" if level_id == 2 else "l3Hit"
        expected = {
            "hit": expected_middle_hit(
                request,
                level=level_id,
                ppn=ppn,
                context=context_a,
                **kwargs,
            ),
            "replica2_mismatch_hit": 0,
            f"replica2_mismatch_{hit_flag}": 0,
            "other_replica_change_hit": expected_middle_hit(
                request,
                level=level_id,
                ppn=ppn,
                context=context_a,
                **kwargs,
            ),
            "extra_responses": 0,
        }
        actual = {
            "hit": response_subset(hit_response, include_ppn=True, **kwargs),
            "replica2_mismatch_hit": mismatch_response.hit,
            f"replica2_mismatch_{hit_flag}": (
                mismatch_response.toFsm_l2Hit
                if level_id == 2
                else mismatch_response.toFsm_l3Hit
            ),
            "other_replica_change_hit": response_subset(
                other_response, include_ppn=True, **kwargs
            ),
            "extra_responses": len(extra),
        }
        return expected, actual

    l2_expected, l2_actual = await run_level(
        "l2", 2, 0x1ABCDEF0, 0x20000001
    )
    l3_expected, l3_actual = await run_level(
        "l3", 3, 0x2DEF1234, 0x30000002
    )
    ut_check("M-FILL-L2-REPLICA", expected=l2_expected, actual=l2_actual)
    ut_check("M-FILL-L3-REPLICA", expected=l3_expected, actual=l3_actual)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FILL-NOWRITE")
async def test_fill_nowrite(uca_ptwcache_env, ut_check):
    """Q-STORE-FILL: empty select and unqualified refills must not write."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()

    vpn_empty = make_vpn(tag=0x71001, group=60, entry=0)
    ppn = 0x11111111
    valid_pte = make_leaf_pte(ppn=ppn)
    empty_refill = Refill(
        ptes=(valid_pte,) * 8,
        level="empty",
        req_info_dup=make_refill(vpn_empty, valid_pte).req_info_dup,
        level_dup=(0, 0, 0),
        sel_pte_dup=(valid_pte, valid_pte, valid_pte),
    )
    empty_snap = await harness.step(refill=empty_refill, resp_ready=0)
    await harness.step(resp_ready=0)
    empty_response, _, _, _ = await harness.transact(
        Request(vpn=vpn_empty, s2xlate=0, source=0)
    )

    vpn_v0 = make_vpn(tag=0x71002, group=61, entry=0)
    pte_v0 = make_leaf_pte(ppn=0x11111112, v=0, r=1)
    await harness.step(
        refill=make_refill(vpn_v0, pte_v0, level="l0"),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    v0_response, _, _, _ = await harness.transact(
        Request(vpn=vpn_v0, s2xlate=0, source=0)
    )

    vpn_rwx0 = make_vpn(tag=0x71003, group=62, entry=0)
    pte_rwx0 = make_leaf_pte(
        ppn=0x11111113, v=1, r=0, w=0, x=0, a=1, d=1
    )
    await harness.step(
        refill=make_refill(vpn_rwx0, pte_rwx0, level="l0"),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    rwx0_response, _, _, _ = await harness.transact(
        Request(vpn=vpn_rwx0, s2xlate=0, source=0)
    )

    vpn_pbmt = make_vpn(tag=0x71004, group=63, entry=0)
    pte_pbmt = make_leaf_pte(ppn=0x11111114, pbmt=1)
    await harness.step(
        refill=make_refill(vpn_pbmt, pte_pbmt, level="l0"),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    pbmt_response, _, _, _ = await harness.transact(
        Request(vpn=vpn_pbmt, s2xlate=0, source=0)
    )

    vpn_fvalid = make_vpn(tag=0x71005, group=0, entry=0)
    pte_fvalid = make_leaf_pte(ppn=0x11111115)
    q_request = Request(vpn=vpn_fvalid, s2xlate=0, source=0)
    fvalid_refill = Refill(
        ptes=(pte_fvalid,) * 8,
        level="empty",
        req_info_dup=make_refill(vpn_fvalid, pte_fvalid).req_info_dup,
        level_dup=(0, 0, 0),
        sel_pte_dup=(pte_fvalid, pte_fvalid, pte_fvalid),
    )
    fvalid_snap = await harness.step(
        req=q_request,
        refill=fvalid_refill,
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    fvalid_response, _, _, _ = await harness.transact(
        Request(vpn=vpn_fvalid, s2xlate=0, source=0)
    )
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    sample_store_fill(
        level_select=0,
        level_replica=0,
        l0_way_kind=-1,
        fill_decision=1,
        sp_convert=0,
        pbmt_select=-1,
        bitmap_gate=0,
        flush_priority=-1,
    )
    sample_store_fill(
        level_select=1,
        level_replica=0,
        l0_way_kind=-1,
        fill_decision=2,
        sp_convert=0,
        pbmt_select=-1,
        bitmap_gate=0,
        flush_priority=-1,
    )
    sample_store_fill(
        level_select=1,
        level_replica=0,
        l0_way_kind=-1,
        fill_decision=3,
        sp_convert=0,
        pbmt_select=-1,
        bitmap_gate=0,
        flush_priority=-1,
    )

    ut_check(
        "M-FILL-EMPTY-SEL-NOWRITE",
        expected={
            "refill_valid": 1,
            "levels_zero": 0,
            "hit_after": 0,
        },
        actual={
            "refill_valid": empty_snap["refill_in"]["io_refill_valid"],
            "levels_zero": sum(
                empty_snap["refill_in"][field]
                for field in (
                    "io_refill_bits_levelOH_sp",
                    "io_refill_bits_levelOH_l0",
                    "io_refill_bits_levelOH_l1",
                    "io_refill_bits_levelOH_l2",
                    "io_refill_bits_levelOH_l3",
                )
            ),
            "hit_after": empty_response.hit,
        },
    )
    ut_check(
        "M-FILL-PTE-FAIL-NOWRITE",
        expected={"v0_hit": 0, "rwx0_hit": 0, "pbmt_class_fail_hit": 0},
        actual={
            "v0_hit": v0_response.hit,
            "rwx0_hit": rwx0_response.hit,
            "pbmt_class_fail_hit": pbmt_response.hit,
        },
    )
    ut_check(
        "M-FILL-FVALID-NOT-WRITE",
        expected={"q_ready_under_f_valid": 0, "hit_after": 0},
        actual={
            "q_ready_under_f_valid": fvalid_snap["req_ready"],
            "hit_after": fvalid_response.hit,
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-FILL-PBMTE-BME")
async def test_fill_pbmte_bme(uca_ptwcache_env, ut_check):
    """Q-STORE-FILL: PBMTE class selection and bitmap BME/CMODE gating."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    pbmt_pte = make_leaf_pte(ppn=0x12000101, pbmt=1, u=1, a=1, d=1)

    async def run_pbmte_case(machine, hypervisor, refill_class, query_class, vpn):
        await harness.reset()
        harness.set_pbmt(machine, hypervisor)
        await harness.step()
        await harness.step(
            refill=make_refill(
                vpn,
                pbmt_pte,
                level="l0",
                source=0,
                s2xlate=refill_class,
            ),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        response, _, _, _ = await harness.transact(
            Request(vpn=vpn, s2xlate=query_class, source=0)
        )
        return {
            "hit": response.hit,
            "pbmt": response.stage1_entry[0]["pbmt"] if response.hit else None,
        }

    m1_pbmt_results = {}
    for refill_class, query_class in ((0, 0), (2, 2), (1, 1), (3, 1)):
        key = f"m1_refill{refill_class}_query{query_class}"
        m1_pbmt_results[key] = await run_pbmte_case(
            True,
            False,
            refill_class,
            query_class,
            make_vpn(tag=0x72000 + refill_class, group=1 + refill_class, entry=0),
        )
        sample_store_fill(
            level_select=1,
            level_replica=0,
            l0_way_kind=0,
            fill_decision=0,
            sp_convert=0,
            pbmt_select=0 if refill_class in (0, 2) else 1,
            bitmap_gate=0,
            flush_priority=-1,
        )

    h1_pbmt_results = {}
    for refill_class, query_class in ((0, 0), (2, 2), (1, 1), (3, 1)):
        key = f"h1_refill{refill_class}_query{query_class}"
        h1_pbmt_results[key] = await run_pbmte_case(
            False,
            True,
            refill_class,
            query_class,
            make_vpn(tag=0x72100 + refill_class, group=8 + refill_class, entry=0),
        )
        sample_store_fill(
            level_select=1,
            level_replica=0,
            l0_way_kind=0,
            fill_decision=0,
            sp_convert=0,
            pbmt_select=1 if refill_class in (1, 3) else 0,
            bitmap_gate=0,
            flush_priority=-1,
        )

    expected_pbmte = {
        "m1_refill0_query0": {"hit": 1, "pbmt": 1},
        "m1_refill2_query2": {"hit": 1, "pbmt": 1},
        "m1_refill1_query1": {"hit": 0, "pbmt": None},
        "m1_refill3_query1": {"hit": 0, "pbmt": None},
        "h1_refill0_query0": {"hit": 0, "pbmt": None},
        "h1_refill2_query2": {"hit": 0, "pbmt": None},
        "h1_refill1_query1": {"hit": 1, "pbmt": 1},
        "h1_refill3_query1": {"hit": 1, "pbmt": 1},
    }
    ut_check(
        "M-FILL-PBMTE-CLASS",
        expected=expected_pbmte,
        actual={**m1_pbmt_results, **h1_pbmt_results},
    )

    await harness.reset()
    vpn_gate = make_vpn(tag=0x72201, group=20, entry=0)
    gate_pte = make_leaf_pte(ppn=0x13000101)
    await harness.step(refill=make_refill(vpn_gate, gate_pte, level="l0"), resp_ready=0)
    await harness.step(resp_ready=0)
    gate_request = Request(vpn=vpn_gate, s2xlate=0, source=0)
    gate_results = {}
    for name, context, gate_bin in (
        ("bme0_cmode0", Context(mbmc_bme=False, mbmc_cmode=False), 0),
        ("bme1_cmode1", Context(mbmc_bme=True, mbmc_cmode=True), 0),
        ("bme1_cmode0", Context(mbmc_bme=True, mbmc_cmode=False), 1),
    ):
        harness.set_context(context)
        response, _, _, _ = await harness.transact(gate_request)
        gate_results[name] = {
            "hit": response.hit,
            "jump": response.toFsm_bitmapCheck_jmp_bitmap_check,
        }
        sample_store_fill(
            level_select=1,
            level_replica=0,
            l0_way_kind=0,
            fill_decision=0,
            sp_convert=0,
            pbmt_select=-1,
            bitmap_gate=gate_bin,
            flush_priority=-1,
        )
    ut_check(
        "M-FILL-BME-CMODE-GATE",
        expected={
            "bme0_cmode0": {"hit": 1, "jump": 0},
            "bme1_cmode1": {"hit": 1, "jump": 0},
            "bme1_cmode0": {"hit": 0, "jump": 1},
        },
        actual=gate_results,
    )


async def _setup_bitmap_row(harness, vpn, ppn=0x14000101, context=None):
    await harness.reset()
    base_context = context or Context(mbmc_bme=True, mbmc_cmode=False)
    harness.set_context(base_context)
    await harness.step()
    pte = make_leaf_pte(ppn=ppn)
    await harness.step(
        refill=make_refill(vpn, pte, level="l0", source=0, s2xlate=0),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    return base_context


async def _bit_query(harness, vpn_base, entry, context):
    harness.set_context(context)
    query_vpn = (vpn_base & ~0x7) | (entry & 0x7)
    request = Request(vpn=query_vpn, s2xlate=0, source=0, is_first=False)
    response, accept_cycle, _, _ = await harness.transact(request)
    return {
        "hit": response.hit,
        "jump": response.toFsm_bitmapCheck_jmp_bitmap_check,
    }, accept_cycle


def _wakeup_for(vpn_base, group, entry, success):
    return Wakeup(
        set_index=group,
        tag=vpn_base,
        way_info=0b0001,
        pte_index=entry,
        check_success=success,
        s2xlate=0,
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-FILL-W-BITMAP")
async def test_fill_w_bitmap(uca_ptwcache_env, ut_check):
    """Q-STORE-FILL: wakeup handshake n, n+1 match/check, n+2 bitmap update."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    vpn_base = make_vpn(tag=0x73001, group=30, entry=0)
    bitmap_context = Context(mbmc_bme=True, mbmc_cmode=False)

    timing_data = {}
    for offset, expected_before in ((1, True), (2, True), (3, False)):
        context = await _setup_bitmap_row(harness, vpn_base)
        wakeup = _wakeup_for(vpn_base, 30, 0, True)
        w_snap = await harness.step(wakeup=wakeup, resp_ready=1)
        for _ in range(offset - 1):
            await harness.step(resp_ready=1)
        result, accept_cycle = await _bit_query(harness, vpn_base, 0, context)
        timing_data[offset] = {
            "wakeup_ready": w_snap["wakeup_ready"],
            "accept_offset": accept_cycle - w_snap["cycle"],
            **result,
        }
        sample_store_w_bitmap(
            w_timing=0 if offset == 1 else (1 if offset == 2 else 2),
            w_update_result=-1,
        )
    ut_check(
        "M-FILL-W-TIMING",
        expected={
            1: {"wakeup_ready": 1, "accept_offset": 1, "hit": 0, "jump": 1},
            2: {"wakeup_ready": 1, "accept_offset": 2, "hit": 0, "jump": 1},
            3: {"wakeup_ready": 1, "accept_offset": 3, "hit": 1, "jump": 0},
        },
        actual=timing_data,
    )

    context = await _setup_bitmap_row(harness, vpn_base)
    await harness.step(wakeup=_wakeup_for(vpn_base, 30, 0, True), resp_ready=1)
    await harness.step(resp_ready=1)
    await harness.step(resp_ready=1)
    after_set, _ = await _bit_query(harness, vpn_base, 0, context)
    await harness.step(wakeup=_wakeup_for(vpn_base, 30, 0, False), resp_ready=1)
    await harness.step(resp_ready=1)
    await harness.step(resp_ready=1)
    after_clear, _ = await _bit_query(harness, vpn_base, 0, context)
    sample_store_w_bitmap(w_timing=-1, w_update_result=0)
    sample_store_w_bitmap(w_timing=-1, w_update_result=1)
    ut_check(
        "M-FILL-W-CLEAR-PRIO",
        expected={
            "after_match_set": {"hit": 1, "jump": 0},
            "after_clear_write": {"hit": 0, "jump": 1},
        },
        actual={
            "after_match_set": after_set,
            "after_clear_write": after_clear,
        },
    )

    context = await _setup_bitmap_row(harness, vpn_base)
    await harness.step(wakeup=_wakeup_for(vpn_base, 30, 0, True), resp_ready=1)
    await harness.step(resp_ready=1)
    await harness.step(resp_ready=1)
    await harness.step(wakeup=_wakeup_for(vpn_base, 30, 2, True), resp_ready=1)
    await harness.step(resp_ready=1)
    await harness.step(resp_ready=1)
    await harness.step(wakeup=_wakeup_for(vpn_base, 30, 0, False), resp_ready=1)
    await harness.step(resp_ready=1)
    await harness.step(resp_ready=1)
    bit0, _ = await _bit_query(harness, vpn_base, 0, context)
    bit1, _ = await _bit_query(harness, vpn_base, 1, context)
    bit2, _ = await _bit_query(harness, vpn_base, 2, context)
    sample_store_w_bitmap(w_timing=-1, w_update_result=2)
    ut_check(
        "M-FILL-W-UNSEL-HOLD",
        expected={
            "bit0_cleared": {"hit": 0, "jump": 1},
            "bit1_unset_held": {"hit": 0, "jump": 1},
            "bit2_unselected_held": {"hit": 1, "jump": 0},
        },
        actual={
            "bit0_cleared": bit0,
            "bit1_unset_held": bit1,
            "bit2_unselected_held": bit2,
        },
    )

    context_a = Context(
        satp_asid=0x1111,
        vsatp_asid=0x2222,
        hgatp_mode=0,
        hgatp_vmid=0x3333,
        mbmc_bme=True,
        mbmc_cmode=False,
    )
    context_b = Context(
        satp_asid=0x9999,
        vsatp_asid=0x2222,
        hgatp_mode=0,
        hgatp_vmid=0x3333,
        mbmc_bme=True,
        mbmc_cmode=False,
    )
    await _setup_bitmap_row(harness, vpn_base, context=context_a)
    await harness.step(wakeup=_wakeup_for(vpn_base, 30, 0, True), resp_ready=1)
    await harness.step(context=context_b, resp_ready=1)
    await harness.step(resp_ready=1)
    changed_ctx_result, _ = await _bit_query(harness, vpn_base, 0, context_a)

    await _setup_bitmap_row(harness, vpn_base, context=context_a)
    await harness.step(wakeup=_wakeup_for(vpn_base, 30, 0, True), resp_ready=1)
    await harness.step(context=context_a, resp_ready=1)
    await harness.step(resp_ready=1)
    stable_ctx_result, _ = await _bit_query(harness, vpn_base, 0, context_a)
    sample_store_w_bitmap(w_timing=-1, w_update_result=3)
    ut_check(
        "M-FILL-W-LIVE-CTX",
        expected={
            "changed_before_check": {"hit": 0, "jump": 1},
            "stable_context": {"hit": 1, "jump": 0},
        },
        actual={
            "changed_before_check": changed_ctx_result,
            "stable_context": stable_ctx_result,
        },
    )

    flush_context = Context(
        satp_changed=True,
        mbmc_bme=True,
        mbmc_cmode=False,
    )
    await _setup_bitmap_row(harness, vpn_base, context=bitmap_context)
    await harness.step(
        wakeup=_wakeup_for(vpn_base, 30, 0, True),
        context=flush_context,
        resp_ready=1,
    )
    await harness.step(resp_ready=1)
    await harness.step(resp_ready=1)
    flush_at_n_result, _ = await _bit_query(
        harness, vpn_base, 0, bitmap_context
    )

    await _setup_bitmap_row(harness, vpn_base, context=bitmap_context)
    await harness.step(wakeup=_wakeup_for(vpn_base, 30, 0, True), resp_ready=1)
    await harness.step(context=flush_context, resp_ready=1)
    await harness.step(resp_ready=1)
    flush_at_n1_result, _ = await _bit_query(
        harness, vpn_base, 0, bitmap_context
    )
    sample_store_w_bitmap(w_timing=-1, w_update_result=4)
    ut_check(
        "M-FILL-W-FLUSH-CANCEL",
        expected={
            "flush_at_n": {"hit": 0, "jump": 1},
            "flush_at_n_plus_1": {"hit": 0, "jump": 1},
            "control_no_flush": after_set,
        },
        actual={
            "flush_at_n": flush_at_n_result,
            "flush_at_n_plus_1": flush_at_n1_result,
            "control_no_flush": after_set,
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-HPTW-PPN-XCHECK")
async def test_hptw_ppn_xcheck(uca_ptwcache_env, ut_check):
    """Q-HPTW-PPN-WIDTH: HPTW PPN low 36 bits cross-check, high 2 bits open."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    ppn = (0b11 << 36) | 0x02345678
    mask36 = (1 << 36) - 1

    async def run_level(level_name, level_id, vpn):
        await harness.reset()
        pte = make_middle_pte(ppn=ppn)
        await harness.step(
            refill=make_refill(
                vpn, pte, level=level_name, source=0, s2xlate=3
            ),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        request = Request(
            vpn=vpn,
            s2xlate=3,
            source=0,
            is_first=False,
            is_hptw_req=True,
            hptw_id=5,
        )
        response, _, _, _ = await harness.transact(request)
        reconstructed = _ppn_from_response(response)
        expected = {
            "hit": 0,
            "stage1Hit": 0,
            "normal_l1Hit": 0,
            "normal_l2Hit": 0,
            "normal_l3Hit": 0,
            "toHptw_l1Hit": 1 if level_id == 1 else 0,
            "toHptw_l2Hit": 1 if level_id == 2 else 0,
            "toHptw_l3Hit": 1 if level_id == 3 else 0,
            "toHptw_id": 5,
            "toHptw_resp_gpf": 0,
            "toHptw_resp_entry_tag": vpn,
            "toHptw_ppn": ppn & mask36,
            "reconstructed_low36": ppn & mask36,
            "reconstructed_high2": (ppn >> 36) & 0x3,
            "toHptw_ppn_width": 36,
            "stage1_entry_level": level_id,
        }
        actual = {
            "hit": response.hit,
            "stage1Hit": response.toFsm_stage1Hit,
            "normal_l1Hit": response.toFsm_l1Hit,
            "normal_l2Hit": response.toFsm_l2Hit,
            "normal_l3Hit": response.toFsm_l3Hit,
            "toHptw_l1Hit": response.toHptw_l1Hit,
            "toHptw_l2Hit": response.toHptw_l2Hit,
            "toHptw_l3Hit": response.toHptw_l3Hit,
            "toHptw_id": response.toHptw_id,
            "toHptw_resp_gpf": response.toHptw_resp_gpf,
            "toHptw_resp_entry_tag": response.toHptw_resp_entry_tag,
            "toHptw_ppn": response.toHptw_ppn,
            "reconstructed_low36": reconstructed & mask36,
            "reconstructed_high2": (reconstructed >> 36) & 0x3,
            "toHptw_ppn_width": response.sampled_width("io_resp_bits_toHptw_ppn"),
            "stage1_entry_level": response.stage1_entry[0]["level"],
        }
        return expected, actual

    l2_expected, l2_actual = await run_level(
        "l2", 2, make_vpn(tag=0x14001, group=0, entry=0)
    )
    l3_expected, l3_actual = await run_level(
        "l3", 3, make_vpn(tag=0x14002, group=1, entry=0)
    )
    sample_hptw_ppn(low36_match=1, high2_diag=1)
    ut_check(
        "M-HPTW-PPN-LOW36",
        expected={"l2_hit": l2_expected, "l3_hit": l3_expected},
        actual={"l2_hit": l2_actual, "l3_hit": l3_actual},
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-OPEN-BYPASS")
async def test_open_bypass(uca_ptwcache_env, ut_check):
    """Q-OPEN-DATA: zero-history ordinary bypass record and HPTW flush boundary."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    vpn = make_vpn(tag=0x75001, group=41, entry=0)
    ppn = 0x15000101
    pte = make_leaf_pte(ppn=ppn)
    request = Request(
        vpn=vpn,
        s2xlate=0,
        source=0,
        is_first=False,
        is_hptw_req=False,
        hptw_id=0,
    )
    await harness.accept_request(request, resp_ready=0)
    before_fill = await harness.wait_response_valid(resp_ready=0, timeout=10)
    with_fill = await harness.step(
        refill=make_refill(vpn, pte, level="l0", source=0, s2xlate=0),
        resp_ready=0,
    )
    after_withdraw = await harness.step(resp_ready=0)
    consume = await harness.step(resp_ready=1)
    consume_response = _snap_response(consume)
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    sample_open_bypass(zero_record_noset=1)
    sample_open_bypass(zero_record_noset=2)
    ut_check(
        "M-OPEN-BYPASS-ZERO-NOSET",
        expected={
            "before_fill": {
                "valid": 1,
                "bypassed": 0,
            },
            "first_blocked_with_matching_fill": {
                "valid": 1,
                "bypassed": 1,
            },
            "second_blocked_without_fill": {
                "valid": 1,
                "bypassed": 0,
            },
            "consume": {
                "valid": 1,
                "bypassed": 0,
                "hit": 0,
            },
            "extra_responses": 0,
        },
        actual={
            "before_fill": {
                "valid": before_fill["resp_valid"],
                "bypassed": _snap_response(before_fill).bypassed,
            },
            "first_blocked_with_matching_fill": {
                "valid": with_fill["resp_valid"],
                "bypassed": _snap_response(with_fill).bypassed,
            },
            "second_blocked_without_fill": {
                "valid": after_withdraw["resp_valid"],
                "bypassed": _snap_response(after_withdraw).bypassed,
            },
            "consume": {
                "valid": consume["resp_valid"],
                "bypassed": consume_response.bypassed,
                "hit": consume_response.hit,
            },
            "extra_responses": len(extra),
        },
    )
