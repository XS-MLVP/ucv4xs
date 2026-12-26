"""Batch 1 scenario implementations for PtwCache."""

import pytest

from suites.memblock.mmu.testbenches.ptwcache.coverage import (
    sample_clear_edge,
    sample_clear_reset,
    sample_env_hold,
    sample_flow_arb,
    sample_store_fill,
)
from suites.memblock.mmu.testbenches.ptwcache.env.ucagent.bundle import OUTPUT_PORTS
from suites.memblock.mmu.testbenches.ptwcache.tests.scenario_helpers import (
    PtwCacheCycleEnv,
    expected_l0_hit,
    expected_miss,
    make_leaf_pte,
    make_refill,
    make_vpn,
    response_subset,
)
from suites.memblock.mmu.testbenches.ptwcache.transactions import Context, Refill, Request, Response, Sfence, Wakeup


CSR_REPLICA_FIELDS = (
    "satp_asid",
    "satp_changed",
    "vsatp_asid",
    "vsatp_changed",
    "hgatp_mode",
    "hgatp_vmid",
    "hgatp_changed",
    "priv_virtChanged",
    "priv_fenceVirt",
)

REQ_HOLD_FIELDS = (
    "io_req_valid",
    "io_req_bits_req_info_vpn",
    "io_req_bits_req_info_s2xlate",
    "io_req_bits_req_info_source",
    "io_req_bits_isFirst",
    "io_req_bits_isHptwReq",
    "io_req_bits_hptwId",
)

WAKEUP_HOLD_FIELDS = (
    "io_bitmap_wakeup_valid",
    "io_bitmap_wakeup_bits_setIndex",
    "io_bitmap_wakeup_bits_tag",
    "io_bitmap_wakeup_bits_way_info",
    "io_bitmap_wakeup_bits_pte_index",
    "io_bitmap_wakeup_bits_check_success",
    "io_bitmap_wakeup_bits_s2xlate",
)

LEVEL_FIELDS = (
    "io_refill_bits_levelOH_sp",
    "io_refill_bits_levelOH_l0",
    "io_refill_bits_levelOH_l1",
    "io_refill_bits_levelOH_l2",
    "io_refill_bits_levelOH_l3",
)


def _replica_tuple(csr_in):
    return tuple(
        tuple(csr_in[f"io_csr_dup_{dup}_{field}"] for field in CSR_REPLICA_FIELDS)
        for dup in range(3)
    )


def _expected_replica(context):
    fields = (
        context.satp_asid,
        int(context.satp_changed),
        context.vsatp_asid,
        int(context.vsatp_changed),
        context.hgatp_mode,
        context.hgatp_vmid,
        int(context.hgatp_changed),
        int(context.priv_virt_changed),
        int(context.priv_fence_virt),
    )
    return (fields, fields, fields)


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


async def _cancel_with_async_reset(harness):
    assert_snap = await harness.drive(reset=1, resp_ready=0)
    await harness.rise()
    release_snap = await harness.drive(reset=0, resp_ready=1)
    await harness.rise()
    extra = await harness.observe_no_response(cycles=3, resp_ready=1)
    return assert_snap, release_snap, extra


@pytest.mark.asyncio
@pytest.mark.scenario("S-ENV-HOLD")
async def test_env_hold(uca_ptwcache_env, ut_check):
    """Q-ENV-HOLD: legal input-hold preconditions on Q, W, F and context."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    context = Context(
        satp_asid=0x1234,
        vsatp_asid=0x5678,
        hgatp_mode=0,
        hgatp_vmid=0x89AB,
        mbmc_bme=True,
        mbmc_cmode=False,
    )
    harness.set_context(context)
    ctx_snap = await harness.step()
    context_obs = [_replica_tuple(ctx_snap["csr_in"])]

    empty_refill = Refill(level="empty")
    q_expected = []
    q_actual = []

    single_held = Request(
        vpn=0x1F0,
        s2xlate=1,
        source=2,
        is_first=True,
        is_hptw_req=False,
        hptw_id=4,
    )
    single_wait_snap = await harness.step(
        req=single_held, refill=empty_refill, resp_ready=0
    )
    q_expected.append(
        {
            **{key: single_held.payload()[key] for key in REQ_HOLD_FIELDS},
            "req_ready": 0,
        }
    )
    q_actual.append(
        {
            **{key: single_wait_snap["req_in"][key] for key in REQ_HOLD_FIELDS},
            "req_ready": single_wait_snap["req_ready"],
        }
    )
    context_obs.append(_replica_tuple(single_wait_snap["csr_in"]))
    single_accept = await harness.step(req=single_held, resp_ready=0)
    q_expected.append(
        {
            **{key: single_held.payload()[key] for key in REQ_HOLD_FIELDS},
            "req_ready": 1,
        }
    )
    q_actual.append(
        {
            **{key: single_accept["req_in"][key] for key in REQ_HOLD_FIELDS},
            "req_ready": single_accept["req_ready"],
        }
    )
    context_obs.append(_replica_tuple(single_accept["csr_in"]))

    requests = [
        Request(vpn=0x100 + idx, s2xlate=0, source=idx, is_first=False, hptw_id=idx)
        for idx in range(2)
    ]
    for request in requests:
        snap = await harness.accept_request(request, resp_ready=0)
        context_obs.append(_replica_tuple(snap["csr_in"]))

    held = Request(
        vpn=0x200,
        s2xlate=1,
        source=2,
        is_first=True,
        is_hptw_req=False,
        hptw_id=5,
    )
    multi_q_snaps = []
    for _ in range(2):
        snap = await harness.step(req=held, resp_ready=0)
        multi_q_snaps.append(snap)
        q_expected.append(
            {
                **{key: held.payload()[key] for key in REQ_HOLD_FIELDS},
                "req_ready": 0,
            }
        )
        q_actual.append(
            {
                **{key: snap["req_in"][key] for key in REQ_HOLD_FIELDS},
                "req_ready": snap["req_ready"],
            }
        )
        context_obs.append(_replica_tuple(snap["csr_in"]))

    f_zero_actual = [
        (
            snap["refill_in"]["io_refill_valid"],
            sum(snap["refill_in"][field] for field in LEVEL_FIELDS),
        )
        for snap in [await harness.step(resp_ready=0)]
    ]
    f_zero_expected = [(0, 0)]

    await harness.reset()
    harness.set_context(context)
    await harness.step()
    refill_valid_empty = Refill(level="empty")
    w_expected = []
    w_actual = []
    single_wakeup = Wakeup(
        set_index=4,
        tag=0x124,
        way_info=0b0010,
        pte_index=2,
        check_success=True,
        s2xlate=1,
    )
    w_single_snap = await harness.step(
        wakeup=single_wakeup,
        refill=refill_valid_empty,
        resp_ready=0,
    )
    w_expected.append(
        {
            **{key: single_wakeup.payload()[key] for key in WAKEUP_HOLD_FIELDS},
            "wakeup_ready": 0,
        }
    )
    w_actual.append(
        {
            **{key: w_single_snap["wakeup_in"][key] for key in WAKEUP_HOLD_FIELDS},
            "wakeup_ready": w_single_snap["wakeup_ready"],
        }
    )
    w_single_accept = await harness.step(wakeup=single_wakeup, resp_ready=0)
    w_expected.append(
        {
            **{key: single_wakeup.payload()[key] for key in WAKEUP_HOLD_FIELDS},
            "wakeup_ready": 1,
        }
    )
    w_actual.append(
        {
            **{key: w_single_accept["wakeup_in"][key] for key in WAKEUP_HOLD_FIELDS},
            "wakeup_ready": w_single_accept["wakeup_ready"],
        }
    )

    await harness.reset()
    harness.set_context(context)
    await harness.step()
    wakeup = Wakeup(
        set_index=3,
        tag=0x123,
        way_info=0b0001,
        pte_index=1,
        check_success=True,
        s2xlate=0,
    )
    multi_w_snaps = []
    for _ in range(2):
        snap = await harness.step(
            wakeup=wakeup,
            refill=refill_valid_empty,
            resp_ready=0,
        )
        multi_w_snaps.append(snap)
        w_expected.append(
            {
                **{key: wakeup.payload()[key] for key in WAKEUP_HOLD_FIELDS},
                "wakeup_ready": 0,
            }
        )
        w_actual.append(
            {
                **{key: snap["wakeup_in"][key] for key in WAKEUP_HOLD_FIELDS},
                "wakeup_ready": snap["wakeup_ready"],
            }
        )

    q_single_bin = (
        1
        if single_wait_snap["req_ready"] == 0 and single_accept["req_ready"] == 1
        else -1
    )
    q_multi_bin = (
        2 if all(snap["req_ready"] == 0 for snap in multi_q_snaps) else -1
    )
    w_single_bin = (
        1
        if w_single_snap["wakeup_ready"] == 0
        and w_single_accept["wakeup_ready"] == 1
        else -1
    )
    w_multi_bin = (
        2 if all(snap["wakeup_ready"] == 0 for snap in multi_w_snaps) else -1
    )
    f_zero_bin = 0 if f_zero_actual == f_zero_expected else -1
    ctx_bin = (
        1
        if all(obs == _expected_replica(context) for obs in context_obs)
        else -1
    )
    sample_env_hold(
        q_wait_hold=q_single_bin,
        w_wait_hold=w_single_bin,
        f_invalid_level_zero=-1,
        ctx_sync=-1,
    )
    sample_env_hold(
        q_wait_hold=q_multi_bin,
        w_wait_hold=w_multi_bin,
        f_invalid_level_zero=f_zero_bin,
        ctx_sync=ctx_bin,
    )
    ut_check("M-ENV-HOLD-Q", expected=q_expected, actual=q_actual)
    ut_check("M-ENV-HOLD-W", expected=w_expected, actual=w_actual)
    ut_check("M-ENV-F-ZERO", expected=f_zero_expected, actual=f_zero_actual)
    ut_check(
        "M-ENV-CTX-SYNC",
        expected=[_expected_replica(context)] * len(context_obs),
        actual=context_obs,
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ARB-READY")
async def test_arb_ready(uca_ptwcache_env, ut_check):
    """Q-FLOW-ARB: Q/W arbitration formula across four legal combinations."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    request = Request(
        vpn=0x111,
        s2xlate=0,
        source=1,
        is_first=False,
        is_hptw_req=False,
        hptw_id=2,
    )
    wakeup = Wakeup(
        set_index=1,
        tag=0x55,
        way_info=0b0001,
        pte_index=0,
        check_success=True,
        s2xlate=0,
    )
    refill_empty = Refill(level="empty")

    await harness.reset()
    q_only = await harness.step(req=request, resp_ready=1)
    await harness.reset()
    f_only = await harness.step(req=request, refill=refill_empty, resp_ready=1)
    await harness.reset()
    w_only = await harness.step(req=request, wakeup=wakeup, resp_ready=1)
    await harness.reset()
    f_and_w = await harness.step(
        req=request,
        refill=refill_empty,
        wakeup=wakeup,
        resp_ready=1,
    )

    class_ready = []
    for cls in range(4):
        await harness.reset()
        snap = await harness.step(
            req=Request(vpn=0x300 + cls, s2xlate=cls, source=1, is_first=False),
            resp_ready=1,
        )
        class_ready.append(snap["req_ready"])
        sample_flow_arb(
            arb_combo=-1,
            w_ready_gate=-1,
            q_ready_block=-1,
            class_capacity=cls,
            bitmap_off_contention=-1,
            no_extra_ready=-1,
        )

    ready_outputs = sorted(name for name in OUTPUT_PORTS if name.endswith("_ready"))

    sample_flow_arb(
        arb_combo=0,
        w_ready_gate=0,
        q_ready_block=0,
        class_capacity=-1,
        bitmap_off_contention=-1,
        no_extra_ready=1,
    )
    sample_flow_arb(
        arb_combo=1,
        w_ready_gate=0,
        q_ready_block=1,
        class_capacity=-1,
        bitmap_off_contention=-1,
        no_extra_ready=-1,
    )
    sample_flow_arb(
        arb_combo=2,
        w_ready_gate=0,
        q_ready_block=2,
        class_capacity=-1,
        bitmap_off_contention=-1,
        no_extra_ready=-1,
    )
    sample_flow_arb(
        arb_combo=3,
        w_ready_gate=1,
        q_ready_block=1,
        class_capacity=-1,
        bitmap_off_contention=-1,
        no_extra_ready=-1,
    )

    ut_check(
        "M-ARB-F-BLOCK-Q",
        expected={"q_only_req_ready": 1, "f_only_req_ready": 0},
        actual={
            "q_only_req_ready": q_only["req_ready"],
            "f_only_req_ready": f_only["req_ready"],
        },
    )
    ut_check(
        "M-ARB-W-BLOCK-Q",
        expected={
            "q_only_req_ready": 1,
            "w_only_req_ready": 0,
            "w_only_wakeup_ready": 1,
        },
        actual={
            "q_only_req_ready": q_only["req_ready"],
            "w_only_req_ready": w_only["req_ready"],
            "w_only_wakeup_ready": w_only["wakeup_ready"],
        },
    )
    ut_check(
        "M-ARB-WREADY-FW",
        expected={
            "f_only_wakeup_ready": 1,
            "w_only_wakeup_ready": 1,
            "f_and_w_wakeup_ready": 0,
        },
        actual={
            "f_only_wakeup_ready": f_only["wakeup_ready"],
            "w_only_wakeup_ready": w_only["wakeup_ready"],
            "f_and_w_wakeup_ready": f_and_w["wakeup_ready"],
        },
    )
    ut_check(
        "M-ARB-CLASS-IGNORED",
        expected={"req_ready_by_class": [1, 1, 1, 1]},
        actual={"req_ready_by_class": class_ready},
    )
    ut_check(
        "M-ARB-NO-EXTRA-READY",
        expected={
            "ready_output_ports": ["io_bitmap_wakeup_ready", "io_req_ready"],
            "q_only_req_ready": 1,
            "f_only_req_ready": 0,
            "w_only_req_ready": 0,
            "f_and_w_wakeup_ready": 0,
        },
        actual={
            "ready_output_ports": ready_outputs,
            "q_only_req_ready": q_only["req_ready"],
            "f_only_req_ready": f_only["req_ready"],
            "w_only_req_ready": w_only["req_ready"],
            "f_and_w_wakeup_ready": f_and_w["wakeup_ready"],
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ARB-BITMAP-OFF")
async def test_arb_bitmap_off(uca_ptwcache_env, ut_check):
    """Q-FLOW-ARB: bitmap disable keeps external W contention on Q arbitration."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    wakeup = Wakeup(
        set_index=2,
        tag=0x66,
        way_info=0b0010,
        pte_index=1,
        check_success=True,
        s2xlate=0,
    )
    request = Request(vpn=0x400, s2xlate=0, source=0, is_first=False, hptw_id=1)
    results = {}
    for name, context, contention_bin in (
        ("bme_off", Context(mbmc_bme=False, mbmc_cmode=False), 0),
        ("cmode_on", Context(mbmc_bme=True, mbmc_cmode=True), 1),
    ):
        await harness.reset()
        harness.set_context(context)
        await harness.step()
        blocked = await harness.step(req=request, wakeup=wakeup, resp_ready=0)
        control = await harness.step(req=request, resp_ready=0)
        results[name] = {
            "blocked_req_ready": blocked["req_ready"],
            "blocked_wakeup_ready": blocked["wakeup_ready"],
            "control_req_ready": control["req_ready"],
        }
        sample_flow_arb(
            arb_combo=-1,
            w_ready_gate=-1,
            q_ready_block=-1,
            class_capacity=-1,
            bitmap_off_contention=contention_bin,
            no_extra_ready=-1,
        )

    expected = {
        "bme_off": {
            "blocked_req_ready": 0,
            "blocked_wakeup_ready": 1,
            "control_req_ready": 1,
        },
        "cmode_on": {
            "blocked_req_ready": 0,
            "blocked_wakeup_ready": 1,
            "control_req_ready": 1,
        },
    }
    ut_check("M-ARB-BITMAP-OFF", expected=expected, actual=results)


@pytest.mark.asyncio
@pytest.mark.scenario("S-FILL-L0-LEAF")
async def test_fill_l0_leaf(uca_ptwcache_env, ut_check):
    """Q-STORE-FILL: legal L0 leaf refill writes chosen way, group and tag."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    vpn = make_vpn(tag=0x1ABCD, group=5, entry=0)
    ppn = 0x23456789
    pte = make_leaf_pte(ppn=ppn, r=1, w=0, x=0, a=1, d=1)
    refill = make_refill(vpn, pte, level="l0", source=0, s2xlate=0)
    fill_snap = await harness.step(refill=refill, resp_ready=0)
    await harness.step(resp_ready=0)

    request = Request(vpn=vpn, s2xlate=0, source=0, is_first=False, is_hptw_req=False)
    response, _, _, _ = await harness.transact(request)
    miss_vpn = make_vpn(tag=0x1ABCE, group=5, entry=0)
    miss_request = Request(vpn=miss_vpn, s2xlate=0, source=0, is_first=False)
    miss_response, _, _, _ = await harness.transact(miss_request)
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)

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
    ut_check(
        "M-FILL-L0-V-ONEHOT",
        expected=0b0001,
        actual=fill_snap["l0_way_info"],
    )
    ut_check(
        "M-FILL-L0-HIT",
        expected={
            "hit": expected_l0_hit(request, pte=pte, ppn=ppn),
            "miss": expected_miss(miss_request),
            "extra_responses": 0,
        },
        actual={
            "hit": response_subset(response),
            "miss": response_subset(miss_response, include_entry=False),
            "extra_responses": len(extra),
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-FILL-L0-EMPTY")
async def test_fill_l0_empty(uca_ptwcache_env, ut_check):
    """Q-STORE-FILL: empty-way preference preserves already written L0 ways."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    group = 10
    tags = [0x11001, 0x11002, 0x11003, 0x11004]
    ppns = [0x10000111, 0x10000222, 0x10000333, 0x10000444]
    vpns = [make_vpn(tag=tag, group=group, entry=0) for tag in tags]
    ptes = [make_leaf_pte(ppn=ppn) for ppn in ppns]

    way_actual = []
    hit_sets_actual = []
    for idx in range(4):
        refill = make_refill(vpns[idx], ptes[idx], level="l0", source=0, s2xlate=0)
        fill_snap = await harness.step(refill=refill, resp_ready=0)
        await harness.step(resp_ready=0)
        way_actual.append(fill_snap["l0_way_info"])

        current_hits = {}
        for prev in range(idx + 1):
            request = Request(vpn=vpns[prev], s2xlate=0, source=0, is_first=False)
            response, _, _, _ = await harness.transact(request)
            current_hits[str(tags[prev])] = {
                "hit": response.hit,
                "ppn": _ppn_from_response(response),
            }
        hit_sets_actual.append(current_hits)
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

    extra = await harness.observe_no_response(cycles=2, resp_ready=1)
    way_expected = [0b0001, 0b0010, 0b0100, 0b1000]
    hit_sets_expected = []
    for idx in range(4):
        hit_sets_expected.append(
            {
                str(tags[prev]): {"hit": 1, "ppn": ppns[prev]}
                for prev in range(idx + 1)
            }
        )
    ut_check(
        "M-FILL-EMPTY-WAY",
        expected={
            "way_info": way_expected,
            "hit_sets": hit_sets_expected,
            "extra_responses": 0,
        },
        actual={
            "way_info": way_actual,
            "hit_sets": hit_sets_actual,
            "extra_responses": len(extra),
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-FILL-FLUSH-PRIO")
async def test_fill_flush_prio(uca_ptwcache_env, ut_check):
    """Q-STORE-FILL: flush priority over same/adjacent-cycle refill writes."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)

    vpn_sfence = make_vpn(tag=0x20001, group=20, entry=0)
    pte_sfence = make_leaf_pte(ppn=0x20000101)
    await harness.reset()
    await harness.step(
        refill=make_refill(vpn_sfence, pte_sfence, level="l0"),
        sfence=Sfence(dup0_valid=True),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    sfence_response, _, _, _ = await harness.transact(
        Request(vpn=vpn_sfence, s2xlate=0, source=0)
    )

    vpn_root = make_vpn(tag=0x20002, group=21, entry=0)
    pte_root = make_leaf_pte(ppn=0x20000202)
    await harness.reset()
    await harness.step(
        refill=make_refill(vpn_root, pte_root, level="l0"),
        context=Context(satp_changed=True),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    root_response, _, _, _ = await harness.transact(
        Request(vpn=vpn_root, s2xlate=0, source=0)
    )

    vpn_control = make_vpn(tag=0x20003, group=22, entry=0)
    pte_control = make_leaf_pte(ppn=0x20000303)
    await harness.reset()
    await harness.step(
        refill=make_refill(vpn_control, pte_control, level="l0"),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    control_response, _, _, _ = await harness.transact(
        Request(vpn=vpn_control, s2xlate=0, source=0)
    )

    sample_store_fill(
        level_select=1,
        level_replica=0,
        l0_way_kind=0,
        fill_decision=0,
        sp_convert=0,
        pbmt_select=-1,
        bitmap_gate=0,
        flush_priority=1,
    )
    sample_store_fill(
        level_select=-1,
        level_replica=-1,
        l0_way_kind=-1,
        fill_decision=-1,
        sp_convert=-1,
        pbmt_select=-1,
        bitmap_gate=-1,
        flush_priority=2,
    )
    ut_check(
        "M-FILL-FLUSH-PRIORITY",
        expected={
            "sfence_flushed_target_hit": 0,
            "root_change_flushed_target_hit": 0,
            "control_unflushed_target_hit": 1,
            "control_ppn": 0x20000303,
        },
        actual={
            "sfence_flushed_target_hit": sfence_response.hit,
            "root_change_flushed_target_hit": root_response.hit,
            "control_unflushed_target_hit": control_response.hit,
            "control_ppn": _ppn_from_response(control_response),
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-RESET")
async def test_clear_reset(uca_ptwcache_env, ut_check):
    """Q-CLEAR-RESET: asynchronous reset drops R.valid, in-flight items and hits."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()

    old_vpn = make_vpn(tag=0x21001, group=23, entry=0)
    new_vpn = make_vpn(tag=0x21002, group=24, entry=0)
    pte = make_leaf_pte(ppn=0x21000101)
    refill = make_refill(old_vpn, pte, level="l0")
    await harness.step(refill=refill, resp_ready=0)
    await harness.step(resp_ready=0)
    old_before, _, _, _ = await harness.transact(
        Request(vpn=old_vpn, s2xlate=0, source=0, is_first=False, hptw_id=1)
    )

    depth1_request = Request(vpn=old_vpn, s2xlate=0, source=0, is_first=False, hptw_id=2)
    await harness.accept_request(depth1_request, resp_ready=0)
    depth1_valid = await harness.wait_response_valid(resp_ready=0, timeout=10)
    depth1_assert, _, depth1_extra = await _cancel_with_async_reset(harness)
    depth1_new = Request(vpn=new_vpn, s2xlate=0, source=0, is_first=False, hptw_id=3)
    depth1_new_response, depth1_acc, depth1_cons, _ = await harness.transact(
        depth1_new
    )
    depth1_extra += await harness.observe_no_response(cycles=2, resp_ready=1)
    old_after, _, _, _ = await harness.transact(
        Request(vpn=old_vpn, s2xlate=0, source=0, is_first=False, hptw_id=4)
    )

    await harness.reset()
    depth3_requests = [
        Request(vpn=0x22000 + idx, s2xlate=0, source=idx, is_first=False, hptw_id=idx)
        for idx in range(3)
    ]
    for request in depth3_requests:
        await harness.accept_request(request, resp_ready=0)
    depth3_valid = await harness.wait_response_valid(resp_ready=0, timeout=10)
    depth3_assert, _, depth3_extra = await _cancel_with_async_reset(harness)
    depth3_new = Request(
        vpn=make_vpn(tag=0x21003, group=25, entry=0),
        s2xlate=0,
        source=0,
        is_first=False,
        hptw_id=5,
    )
    depth3_new_response, depth3_acc, depth3_cons, _ = await harness.transact(
        depth3_new
    )
    depth3_extra += await harness.observe_no_response(cycles=2, resp_ready=1)

    sample_clear_reset(
        cancel_type=0, window_depth=1, reset_effect=1,
        fence_effect=-1, root_effect=-1,
    )
    sample_clear_reset(
        cancel_type=0, window_depth=3, reset_effect=1,
        fence_effect=-1, root_effect=-1,
    )
    sample_clear_reset(
        cancel_type=-1, window_depth=-1, reset_effect=2,
        fence_effect=-1, root_effect=-1,
    )
    sample_clear_reset(
        cancel_type=-1, window_depth=-1, reset_effect=3,
        fence_effect=-1, root_effect=-1,
    )
    sample_clear_reset(
        cancel_type=-1, window_depth=-1, reset_effect=4,
        fence_effect=-1, root_effect=-1,
    )

    ut_check(
        "M-CLEAR-RESET-DROP",
        expected={
            "depth1": {
                "pre_reset_valid": 1,
                "post_assert_valid": 0,
                "extra_responses_after": 0,
            },
            "depth3": {
                "pre_reset_valid": 1,
                "post_assert_valid": 0,
                "extra_responses_after": 0,
            },
        },
        actual={
            "depth1": {
                "pre_reset_valid": depth1_valid["resp_valid"],
                "post_assert_valid": depth1_assert["resp_valid"],
                "extra_responses_after": len(depth1_extra),
            },
            "depth3": {
                "pre_reset_valid": depth3_valid["resp_valid"],
                "post_assert_valid": depth3_assert["resp_valid"],
                "extra_responses_after": len(depth3_extra),
            },
        },
    )
    ut_check(
        "M-CLEAR-RESET-QREADY",
        expected={"depth1_during_reset": 1, "depth3_during_reset": 1},
        actual={
            "depth1_during_reset": depth1_assert["req_ready"],
            "depth3_during_reset": depth3_assert["req_ready"],
        },
    )
    ut_check(
        "M-CLEAR-RESET-VALIDVEC",
        expected={"hit_before_reset": 1, "hit_after_reset": 0},
        actual={
            "hit_before_reset": old_before.hit,
            "hit_after_reset": old_after.hit,
        },
    )
    ut_check(
        "M-CLEAR-RESET-RELEASE",
        expected={
            "depth1": {
                "latency": 3,
                "identity": _identity(depth1_new),
                "hit": 0,
            },
            "depth3": {
                "latency": 3,
                "identity": _identity(depth3_new),
                "hit": 0,
            },
        },
        actual={
            "depth1": {
                "latency": depth1_cons - depth1_acc,
                "identity": _response_identity(depth1_new_response),
                "hit": depth1_new_response.hit,
            },
            "depth3": {
                "latency": depth3_cons - depth3_acc,
                "identity": _response_identity(depth3_new_response),
                "hit": depth3_new_response.hit,
            },
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-FENCE")
async def test_clear_fence(uca_ptwcache_env, ut_check):
    """Q-CLEAR-RESET: replica-zero fence cancels in-flight queries with priority."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    sfence = Sfence(dup0_valid=True)

    await harness.reset()
    depth1_req = Request(vpn=0x501, s2xlate=0, source=1, is_first=True, hptw_id=2)
    await harness.accept_request(depth1_req, resp_ready=0)
    depth1_valid = await harness.wait_response_valid(resp_ready=0, timeout=10)
    depth1_flush = await harness.step(sfence=sfence, resp_ready=0)
    depth1_post = await harness.step(resp_ready=1)
    depth1_extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    await harness.reset()
    depth3_requests = [
        Request(vpn=0x510 + idx, s2xlate=0, source=idx, is_first=False, hptw_id=idx)
        for idx in range(3)
    ]
    for request in depth3_requests:
        await harness.accept_request(request, resp_ready=0)
    depth3_valid = await harness.wait_response_valid(resp_ready=0, timeout=10)
    depth3_flush = await harness.step(sfence=sfence, resp_ready=0)
    depth3_post = await harness.step(resp_ready=1)
    depth3_extra = await harness.observe_no_response(cycles=3, resp_ready=1)

    await harness.reset()
    for request in depth3_requests:
        await harness.accept_request(request, resp_ready=0)
    await harness.wait_response_valid(resp_ready=0, timeout=10)
    race_consume = await harness.step(sfence=sfence, resp_ready=1)
    race_after = await harness.step(resp_ready=1)
    race_later = await harness.observe_no_response(cycles=3, resp_ready=1)

    await harness.reset()
    race_insert_req = Request(
        vpn=0x777, s2xlate=0, source=1, is_first=False, hptw_id=3
    )
    race_insert = await harness.step(
        req=race_insert_req,
        sfence=sfence,
        resp_ready=1,
    )
    race_insert_extra = await harness.observe_no_response(cycles=5, resp_ready=1)

    new_req = Request(vpn=0x620, s2xlate=0, source=2, is_first=False, hptw_id=4)
    reuse_response, reuse_acc, reuse_cons, _ = await harness.transact(new_req)
    reuse_extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    sample_clear_reset(
        cancel_type=1, window_depth=1, reset_effect=-1,
        fence_effect=1, root_effect=-1,
    )
    sample_clear_reset(
        cancel_type=1, window_depth=3, reset_effect=-1,
        fence_effect=1, root_effect=-1,
    )
    sample_clear_reset(
        cancel_type=-1, window_depth=-1, reset_effect=-1,
        fence_effect=2, root_effect=-1,
    )
    sample_clear_reset(
        cancel_type=-1, window_depth=-1, reset_effect=-1,
        fence_effect=3, root_effect=-1,
    )
    sample_clear_reset(
        cancel_type=-1, window_depth=-1, reset_effect=-1,
        fence_effect=4, root_effect=-1,
    )
    sample_clear_reset(
        cancel_type=-1, window_depth=-1, reset_effect=-1,
        fence_effect=5, root_effect=-1,
    )

    ut_check(
        "M-CLEAR-FENCE-CANCEL",
        expected={
            "depth1": {
                "pre_flush_valid": 1,
                "post_flush_valid": 0,
                "extra_responses": 0,
            },
            "depth3": {
                "pre_flush_valid": 1,
                "post_flush_valid": 0,
                "extra_responses": 0,
            },
        },
        actual={
            "depth1": {
                "pre_flush_valid": depth1_flush["resp_valid"],
                "post_flush_valid": depth1_post["resp_valid"],
                "extra_responses": len(depth1_extra),
            },
            "depth3": {
                "pre_flush_valid": depth3_flush["resp_valid"],
                "post_flush_valid": depth3_post["resp_valid"],
                "extra_responses": len(depth3_extra),
            },
        },
    )
    ut_check(
        "M-CLEAR-FENCE-PRIO",
        expected={
            "same_edge_consume": {
                "head_valid_before": 1,
                "next_resp_valid": 0,
                "later_responses": 0,
            },
            "same_edge_insert": {
                "req_ready": 1,
                "responses": 0,
            },
        },
        actual={
            "same_edge_consume": {
                "head_valid_before": race_consume["resp_valid"],
                "next_resp_valid": race_after["resp_valid"],
                "later_responses": len(race_later),
            },
            "same_edge_insert": {
                "req_ready": race_insert["req_ready"],
                "responses": len(race_insert_extra),
            },
        },
    )
    ut_check(
        "M-CLEAR-FENCE-RVALID-EDGE",
        expected={
            "depth1_pre_edge_valid": 1,
            "depth3_pre_edge_valid": 1,
        },
        actual={
            "depth1_pre_edge_valid": depth1_flush["resp_valid"],
            "depth3_pre_edge_valid": depth3_flush["resp_valid"],
        },
    )
    ut_check(
        "M-CLEAR-FENCE-QREADY",
        expected={
            "depth1_unchanged": True,
            "depth3_unchanged": True,
            "same_edge_insert_ready": 1,
        },
        actual={
            "depth1_unchanged": (
                depth1_valid["req_ready"] == depth1_flush["req_ready"]
            ),
            "depth3_unchanged": (
                depth3_valid["req_ready"] == depth3_flush["req_ready"]
            ),
            "same_edge_insert_ready": race_insert["req_ready"],
        },
    )
    ut_check(
        "M-CLEAR-FENCE-REUSE",
        expected={
            "latency": 3,
            "identity": _identity(new_req),
            "hit": 0,
            "extra_responses": 0,
        },
        actual={
            "latency": reuse_cons - reuse_acc,
            "identity": _response_identity(reuse_response),
            "hit": reuse_response.hit,
            "extra_responses": len(reuse_extra),
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-ROOT")
async def test_clear_root(uca_ptwcache_env, ut_check):
    """Q-CLEAR-RESET: root/virtualization change indicators cancel in-flight Q."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    indicator_cases = [
        ("satp_changed", Context(satp_changed=True), None),
        ("vsatp_changed", Context(vsatp_changed=True), None),
        ("hgatp_changed", Context(hgatp_changed=True), None),
        ("priv_virtChanged", Context(priv_virt_changed=True), None),
        (
            "priv_fenceVirt",
            Context(priv_fence_virt=True),
            Sfence(dup0_valid=True),
        ),
    ]
    cancelled_actual = {}
    new_item_actual = None
    for name, context, sfence in indicator_cases:
        await harness.reset()
        request = Request(
            vpn=0x600 + len(cancelled_actual),
            s2xlate=0,
            source=1,
            is_first=False,
            hptw_id=len(cancelled_actual) & 0x7,
        )
        await harness.accept_request(request, resp_ready=0)
        await harness.wait_response_valid(resp_ready=0, timeout=10)
        flush_snap = await harness.step(
            context=context,
            sfence=sfence,
            resp_ready=0,
        )
        post_snap = await harness.step(resp_ready=1)
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        cancelled_actual[name] = {
            "pre_flush_valid": flush_snap["resp_valid"],
            "post_flush_valid": post_snap["resp_valid"],
            "extra_responses": len(extra),
        }
        if name == "satp_changed":
            new_request = Request(
                vpn=0x650, s2xlate=0, source=2, is_first=False, hptw_id=6
            )
            reply, acc, cons, _ = await harness.transact(new_request)
            new_item_actual = {
                "latency": cons - acc,
                "identity": _response_identity(reply),
                "hit": reply.hit,
            }

    await harness.reset()
    depth3_requests = [
        Request(vpn=0x660 + idx, s2xlate=0, source=idx, is_first=False, hptw_id=idx)
        for idx in range(3)
    ]
    for request in depth3_requests:
        await harness.accept_request(request, resp_ready=0)
    await harness.wait_response_valid(resp_ready=0, timeout=10)
    depth3_flush = await harness.step(
        context=Context(satp_changed=True),
        resp_ready=0,
    )
    depth3_post = await harness.step(resp_ready=1)
    depth3_extra = await harness.observe_no_response(cycles=3, resp_ready=1)

    await harness.reset()
    nochange_req = Request(
        vpn=0x680, s2xlate=0, source=1, is_first=False, hptw_id=3
    )
    await harness.accept_request(nochange_req, resp_ready=0)
    await harness.wait_response_valid(resp_ready=0, timeout=10)
    nochange_hold = await harness.step(resp_ready=0)
    nochange_consume = await harness.step(resp_ready=1)
    nochange_reply = (
        Response.from_snapshot(nochange_consume["resp_snapshot"])
        if nochange_consume["resp_valid"]
        else None
    )
    nochange_extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    sample_clear_reset(
        cancel_type=2, window_depth=1, reset_effect=-1,
        fence_effect=-1, root_effect=1,
    )
    sample_clear_reset(
        cancel_type=2, window_depth=3, reset_effect=-1,
        fence_effect=-1, root_effect=-1,
    )
    sample_clear_reset(
        cancel_type=-1, window_depth=-1, reset_effect=-1,
        fence_effect=-1, root_effect=2,
    )

    expected_cancelled = {
        name: {
            "pre_flush_valid": 1,
            "post_flush_valid": 0,
            "extra_responses": 0,
        }
        for name, _, _ in indicator_cases
    }
    expected_cancelled["satp_changed_depth3"] = {
        "pre_flush_valid": 1,
        "post_flush_valid": 0,
        "extra_responses": 0,
    }
    actual_cancelled = dict(cancelled_actual)
    actual_cancelled["satp_changed_depth3"] = {
        "pre_flush_valid": depth3_flush["resp_valid"],
        "post_flush_valid": depth3_post["resp_valid"],
        "extra_responses": len(depth3_extra),
    }
    ut_check(
        "M-CLEAR-ROOT-CANCEL",
        expected={
            "cancelled_indicators": expected_cancelled,
            "new_item": {
                "latency": 3,
                "identity": _identity(
                    Request(vpn=0x650, s2xlate=0, source=2, is_first=False, hptw_id=6)
                ),
                "hit": 0,
            },
        },
        actual={
            "cancelled_indicators": actual_cancelled,
            "new_item": new_item_actual,
        },
    )
    ut_check(
        "M-CLEAR-NOCHANGE-NOTTRIGGER",
        expected={
            "valid_held": 1,
            "returned_count": 1,
            "identity": _identity(nochange_req),
            "hit": 0,
            "extra_responses": 0,
        },
        actual={
            "valid_held": nochange_hold["resp_valid"],
            "returned_count": 1 if nochange_reply is not None else 0,
            "identity": (
                _response_identity(nochange_reply)
                if nochange_reply is not None
                else None
            ),
            "hit": nochange_reply.hit if nochange_reply is not None else None,
            "extra_responses": len(nochange_extra),
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-REPLICA12")
async def test_clear_replica12(uca_ptwcache_env, ut_check):
    """Q-CLEAR-EDGE: replica-one/two changes do not clear in-flight or array."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)

    replica_results = {}
    for name, sfence, cover_bin in (
        ("replica1_change", Sfence(dup1_valid=True), 1),
        ("replica2_change", Sfence(dup2_valid=True), 2),
    ):
        await harness.reset()
        request = Request(
            vpn=0x700 + cover_bin,
            s2xlate=0,
            source=1,
            is_first=False,
            hptw_id=cover_bin,
        )
        await harness.accept_request(request, resp_ready=0)
        valid_snap = await harness.wait_response_valid(resp_ready=0, timeout=10)
        flush_snap = await harness.step(sfence=sfence, resp_ready=0)
        consume_snap = await harness.step(resp_ready=1)
        reply = (
            Response.from_snapshot(consume_snap["resp_snapshot"])
            if consume_snap["resp_valid"]
            else None
        )
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        replica_results[name] = {
            "pre_change_valid": valid_snap["resp_valid"],
            "during_change_valid": flush_snap["resp_valid"],
            "returned_count": 1 if reply is not None else 0,
            "identity": _response_identity(reply) if reply is not None else None,
            "extra_responses": len(extra),
        }
        sample_clear_edge(
            replica12_nocancel=cover_bin,
            ctx_change_keep_array=-1,
        )

    await harness.reset()
    context_a = Context(
        satp_asid=0x1111,
        vsatp_asid=0x2222,
        hgatp_mode=0,
        hgatp_vmid=0x3333,
    )
    context_b = Context(
        satp_asid=0x2222,
        vsatp_asid=0x2222,
        hgatp_mode=0,
        hgatp_vmid=0x3333,
    )
    harness.set_context(context_a)
    await harness.step()
    vpn = make_vpn(tag=0x30001, group=30, entry=0)
    ppn = 0x30000101
    pte = make_leaf_pte(ppn=ppn)
    await harness.step(
        refill=make_refill(vpn, pte, level="l0", source=0, s2xlate=0),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    request = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    before_reply, _, _, _ = await harness.transact(request)
    harness.set_context(context_b)
    changed_reply, _, _, _ = await harness.transact(request)
    harness.set_context(context_a)
    reverted_reply, _, _, _ = await harness.transact(request)
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)
    sample_clear_edge(replica12_nocancel=-1, ctx_change_keep_array=1)

    expected_replica = {
        "replica1_change": {
            "pre_change_valid": 1,
            "during_change_valid": 1,
            "returned_count": 1,
            "identity": _identity(
                Request(vpn=0x701, s2xlate=0, source=1, is_first=False, hptw_id=1)
            ),
            "extra_responses": 0,
        },
        "replica2_change": {
            "pre_change_valid": 1,
            "during_change_valid": 1,
            "returned_count": 1,
            "identity": _identity(
                Request(vpn=0x702, s2xlate=0, source=1, is_first=False, hptw_id=2)
            ),
            "extra_responses": 0,
        },
    }
    ut_check(
        "M-CLEAR-REPLICA12-NOCANCEL",
        expected=expected_replica,
        actual=replica_results,
    )
    ut_check(
        "M-CLEAR-REPLICA12-CTX",
        expected={
            "hit_before_context_change": 1,
            "hit_under_changed_asid": 0,
            "hit_after_revert": 1,
            "ppn_before": ppn,
            "ppn_after_revert": ppn,
            "extra_responses": 0,
        },
        actual={
            "hit_before_context_change": before_reply.hit,
            "hit_under_changed_asid": changed_reply.hit,
            "hit_after_revert": reverted_reply.hit,
            "ppn_before": _ppn_from_response(before_reply),
            "ppn_after_revert": _ppn_from_response(reverted_reply),
            "extra_responses": len(extra),
        },
    )
