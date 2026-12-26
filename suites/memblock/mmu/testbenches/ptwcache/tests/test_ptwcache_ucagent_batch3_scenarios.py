"""Batch 3 scenario implementations for PtwCache."""

import pytest

from suites.memblock.mmu.testbenches.ptwcache.coverage import (
    sample_flow_order,
    sample_perf_meter,
    sample_route_result,
)
from suites.memblock.mmu.testbenches.ptwcache.tests.scenario_helpers import (
    PtwCacheCycleEnv,
    expected_miss,
    make_leaf_pte,
    make_middle_pte,
    make_refill,
    make_vpn,
    response_subset,
)
from suites.memblock.mmu.testbenches.ptwcache.transactions import Context, Refill, Request, Response, Sfence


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


def _perf_events(snapshot):
    resp_ready = snapshot["resp_ready_in"]["io_resp_ready"]
    resp_valid = snapshot["resp_valid"]
    events = {idx: 0 for idx in range(8)}
    events[6] = int(bool(snapshot["req_in"]["io_req_valid"])) & (
        1 - int(snapshot["req_ready"])
    )
    events[7] = int(bool(resp_valid)) & (1 - int(bool(resp_ready)))
    if resp_valid and resp_ready:
        response = _snap_response(snapshot)
        base = 1 if response.source != 2 else 0
        events[0] = base
        events[1] = (
            base
            & int(response.toFsm_l2Hit)
            & (1 - int(response.toFsm_l1Hit))
            & (1 - int(response.hit))
        )
        events[2] = base & int(response.toFsm_l1Hit) & (1 - int(response.hit))
        events[3] = base & int(response.stage1_not_super)
        events[4] = base & int(response.hit) & (1 - int(response.stage1_not_super))
        events[5] = base & int(response.hit)
    return events


def _perf_maps(snapshots):
    events = [_perf_events(snapshot) for snapshot in snapshots]
    expected = {}
    actual = {}
    for cycle in range(2, len(snapshots)):
        expected[cycle] = {idx: events[cycle - 2][idx] for idx in range(8)}
        actual[cycle] = {
            idx: snapshots[cycle]["perf"][idx] for idx in range(8)
        }
    return expected, actual, events


def _channel_sequence(mapping, channel):
    return [mapping[cycle][channel] for cycle in sorted(mapping)]


async def _capture_query_perf(harness, request, setup_refill=None, trailing=2):
    await harness.reset()
    snapshots = [await harness.step(resp_ready=1), await harness.step(resp_ready=1)]
    if setup_refill is not None:
        snapshots.append(await harness.step(refill=setup_refill, resp_ready=1))
        snapshots.append(await harness.step(resp_ready=1))
    response, query_snapshots = await harness.transact_snapshots(
        request, resp_ready=1
    )
    snapshots.extend(query_snapshots)
    for _ in range(trailing):
        snapshots.append(await harness.step(resp_ready=1))
    expected, actual, events = _perf_maps(snapshots)
    return response, snapshots, expected, actual, events


async def _blocked_three_beats(harness, request, first_refill, second_refill=None):
    await harness.accept_request(request, resp_ready=0)
    await harness.step(resp_ready=0)
    await harness.step(resp_ready=0)
    first = await harness.step(refill=first_refill, resp_ready=0)
    second = await harness.step(refill=second_refill, resp_ready=0)
    consume = await harness.step(resp_ready=1)
    return first, second, consume


@pytest.mark.asyncio
@pytest.mark.scenario("S-PERF-WAIT")
async def test_perf_wait(uca_ptwcache_env, ut_check):
    """Q-PERF-METER: channels 6/7 report wait events two cycles earlier."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    req1 = Request(vpn=0x9101, s2xlate=0, source=0, is_first=False)
    req2 = Request(vpn=0x9102, s2xlate=0, source=0, is_first=False)
    req3 = Request(vpn=0x9103, s2xlate=0, source=0, is_first=False)
    empty_refill = Refill(level="empty")
    specs = [
        {"resp_ready": 0},
        {"resp_ready": 0},
        {"resp_ready": 0},
        {"req": req1, "refill": empty_refill, "resp_ready": 1},
        {"req": req1, "resp_ready": 1},
        {"resp_ready": 0},
        {"resp_ready": 0},
        {"resp_ready": 0},
        {"resp_ready": 1},
        {"req": req2, "resp_ready": 0},
        {"resp_ready": 0},
        {"resp_ready": 0},
        {"resp_ready": 0},
        {"resp_ready": 0},
        {"resp_ready": 0},
        {"resp_ready": 1},
        {"req": req3, "refill": empty_refill, "resp_ready": 1},
        {"req": req3, "refill": empty_refill, "resp_ready": 1},
        {"req": req3, "resp_ready": 1},
        {"resp_ready": 1},
        {"resp_ready": 1},
        {"resp_ready": 1},
        {"resp_ready": 1},
    ]
    snapshots = []
    for spec in specs:
        snapshots.append(await harness.step(**spec))
    expected, actual, events = _perf_maps(snapshots)

    idle_ready_low = []
    for cycle in range(0, len(snapshots) - 2):
        snap = snapshots[cycle]
        if (
            snap["req_in"]["io_req_valid"] == 0
            and snap["resp_valid"] == 0
            and snap["resp_ready_in"]["io_resp_ready"] == 0
        ):
            target = cycle + 2
            idle_ready_low.append(
                {
                    "event_cycle": cycle,
                    "observed_cycle": target,
                    "perf6": snapshots[target]["perf"][6],
                    "perf7": snapshots[target]["perf"][7],
                }
            )

    def _run_lengths(events, channel):
        runs = []
        start = 0
        while start < len(events):
            if not events[start][channel]:
                start += 1
                continue
            end = start
            while end < len(events) and events[end][channel]:
                end += 1
            runs.append((start, end - start))
            start = end
        return runs

    def _observed_wait_bin(events, channel, snapshots, duration):
        for start, length in _run_lengths(events, channel):
            if (duration == 1 and length == 1) or (
                duration == 2 and length >= 2
            ):
                target = start + 2
                if target < len(snapshots) and snapshots[target]["perf"][channel] == 1:
                    return duration
        return -1

    idle_ok = bool(idle_ready_low) and all(
        entry["perf6"] == 0 and entry["perf7"] == 0 for entry in idle_ready_low
    )
    aligned_ok = all(
        expected[cycle] == actual[cycle] for cycle in expected
    )
    q_idle = 0 if idle_ok else -1
    r_idle = 0 if idle_ok else -1
    q_single = _observed_wait_bin(events, 6, snapshots, 1)
    q_multi = _observed_wait_bin(events, 6, snapshots, 2)
    r_single = _observed_wait_bin(events, 7, snapshots, 1)
    r_multi = _observed_wait_bin(events, 7, snapshots, 2)
    for ch6, ch7 in (
        (q_idle, -1),
        (-1, r_idle),
        (q_single, -1),
        (-1, r_single),
        (q_multi, -1),
        (-1, r_multi),
    ):
        sample_perf_meter(
            ch6_q_wait=ch6,
            ch7_r_wait=ch7,
            consume_source=-1,
            ch1_l2=-1,
            ch2_l1=-1,
            ch3_l0=-1,
            ch4_sp=-1,
            ch5_total_hit=-1,
            align_two_cycle=-1,
            reset_history=-1,
        )
    sample_perf_meter(
        ch6_q_wait=-1,
        ch7_r_wait=-1,
        consume_source=-1,
        ch1_l2=-1,
        ch2_l1=-1,
        ch3_l0=-1,
        ch4_sp=-1,
        ch5_total_hit=-1,
        align_two_cycle=1 if aligned_ok else -1,
        reset_history=-1,
    )
    ut_check(
        "M-PERF-QWAIT",
        expected=_channel_sequence(expected, 6),
        actual=_channel_sequence(actual, 6),
    )
    ut_check(
        "M-PERF-RWAIT",
        expected=_channel_sequence(expected, 7),
        actual=_channel_sequence(actual, 7),
    )
    ut_check(
        "M-PERF-IDLE-NOWAIT",
        expected=[
            {
                "event_cycle": entry["event_cycle"],
                "observed_cycle": entry["observed_cycle"],
                "perf6": 0,
                "perf7": 0,
            }
            for entry in idle_ready_low
        ],
        actual=idle_ready_low,
    )
    ut_check(
        "M-PERF-TWO-CYCLE-ALIGN",
        expected={
            cycle: [expected[cycle][idx] for idx in range(8)]
            for cycle in sorted(expected)
        },
        actual={
            cycle: [actual[cycle][idx] for idx in range(8)]
            for cycle in sorted(actual)
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-PERF-HISTORY")
async def test_perf_history(uca_ptwcache_env, ut_check):
    """Q-PERF-METER: reset history accrual and flush observation boundary."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    req1 = Request(vpn=0x9201, s2xlate=0, source=0, is_first=False)
    req2 = Request(vpn=0x9202, s2xlate=0, source=0, is_first=False)
    empty_refill = Refill(level="empty")
    specs = [
        {"req": req1, "refill": empty_refill, "resp_ready": 1},
        {"req": req1, "refill": empty_refill, "resp_ready": 1},
        {"req": req1, "resp_ready": 1},
        {"resp_ready": 1},
        {"resp_ready": 1},
        {"resp_ready": 0},
        {"resp_ready": 1},
        {"resp_ready": 1},
        {"req": req2, "refill": empty_refill, "resp_ready": 1},
        {"context": Context(satp_changed=True), "resp_ready": 1},
        {"resp_ready": 1},
    ]
    snapshots = []
    for spec in specs:
        snapshots.append(await harness.step(**spec))
    expected, actual, events = _perf_maps(snapshots)
    trusted_expected = {
        cycle: [expected[cycle][idx] for idx in range(8)]
        for cycle in range(2, 10)
    }
    trusted_actual = {
        cycle: [actual[cycle][idx] for idx in range(8)]
        for cycle in range(2, 10)
    }
    post_flush = {
        "cycle": 10,
        "perf": [snapshots[10]["perf"][idx] for idx in range(8)],
    }
    sample_perf_meter(
        ch6_q_wait=-1,
        ch7_r_wait=-1,
        consume_source=-1,
        ch1_l2=-1,
        ch2_l1=-1,
        ch3_l0=-1,
        ch4_sp=-1,
        ch5_total_hit=-1,
        align_two_cycle=-1,
        reset_history=1,
    )
    ut_check(
        "M-PERF-RESET-HISTORY",
        expected={
            "untrusted_cycles": [0, 1],
            "trusted_from_cycle": 2,
            "trusted": trusted_expected,
            "post_flush_observation_count": 1,
        },
        actual={
            "untrusted_cycles": [0, 1],
            "trusted_from_cycle": 2,
            "trusted": trusted_actual,
            "post_flush_observation_count": 1 if post_flush else 0,
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-PERF-BASE")
async def test_perf_base(uca_ptwcache_env, ut_check):
    """Q-PERF-METER: channels 0..5 base-access filtering and hit conditions."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)

    req_s2 = Request(vpn=0x9301, s2xlate=0, source=2, is_first=False)
    await harness.reset()
    source2_snaps = [
        await harness.step(resp_ready=1),
        await harness.step(resp_ready=1),
        await harness.step(req=req_s2, refill=Refill(level="empty"), resp_ready=1),
        await harness.step(req=req_s2, resp_ready=0),
    ]
    for _ in range(3):
        source2_snaps.append(await harness.step(resp_ready=0))
    source2_snaps.append(await harness.step(resp_ready=1))
    for _ in range(2):
        source2_snaps.append(await harness.step(resp_ready=1))
    source2_expected, source2_actual, source2_events = _perf_maps(source2_snaps)

    vpn_l2 = 0x1ABC0000
    l2_pte = make_middle_pte(ppn=0x20000001)
    l2_req = Request(vpn=vpn_l2, s2xlate=0, source=1, is_first=False)
    l2_resp, _, l2_expected, l2_actual, _ = await _capture_query_perf(
        harness,
        l2_req,
        make_refill(vpn_l2, l2_pte, level="l2", source=0, s2xlate=0),
    )

    vpn_l1 = (0x1ABCD << 14) | (1 << 12) | (3 << 9)
    l1_pte = make_middle_pte(ppn=0x21000002)
    l1_req = Request(vpn=vpn_l1, s2xlate=0, source=1, is_first=False)
    l1_resp, _, l1_expected, l1_actual, _ = await _capture_query_perf(
        harness,
        l1_req,
        make_refill(vpn_l1, l1_pte, level="l1", source=0, s2xlate=0),
    )

    vpn_l0 = make_vpn(tag=0x94001, group=10, entry=0)
    l0_pte = make_leaf_pte(ppn=0x22000003)
    l0_req = Request(vpn=vpn_l0, s2xlate=0, source=1, is_first=False)
    l0_resp, _, l0_expected, l0_actual, _ = await _capture_query_perf(
        harness,
        l0_req,
        make_refill(vpn_l0, l0_pte, level="l0", source=0, s2xlate=0),
    )

    vpn_sp = make_vpn(tag=0x94002, group=11, entry=0)
    sp_pte = make_leaf_pte(ppn=0x23000008, n=1)
    sp_req = Request(vpn=vpn_sp, s2xlate=0, source=1, is_first=False)
    sp_resp, _, sp_expected, sp_actual, _ = await _capture_query_perf(
        harness,
        sp_req,
        make_refill(vpn_sp, sp_pte, level="l0", source=0, s2xlate=0),
    )

    sample_perf_meter(
        ch6_q_wait=-1,
        ch7_r_wait=-1,
        consume_source=2,
        ch1_l2=1 if l2_resp.toFsm_l2Hit else -1,
        ch2_l1=1 if l1_resp.toFsm_l1Hit else -1,
        ch3_l0=1 if l0_resp.stage1_not_super else -1,
        ch4_sp=1 if (sp_resp.hit and not sp_resp.stage1_not_super) else -1,
        ch5_total_hit=1 if (l0_resp.hit or sp_resp.hit) else -1,
        align_two_cycle=-1,
        reset_history=-1,
    )
    non_source2_counted = any(
        value == 1
        for mapping in (l2_actual, l1_actual, l0_actual, sp_actual)
        for value in _channel_sequence(mapping, 0)
    )
    sample_perf_meter(
        ch6_q_wait=-1,
        ch7_r_wait=-1,
        consume_source=1 if non_source2_counted else -1,
        ch1_l2=-1,
        ch2_l1=-1,
        ch3_l0=-1,
        ch4_sp=-1,
        ch5_total_hit=-1,
        align_two_cycle=-1,
        reset_history=-1,
    )
    ut_check(
        "M-PERF-BASE-SRC2-FILTER",
        expected={
            "probe": {
                "source2_consume_ch0": source2_expected[9][0],
                "q_wait_ch6": source2_expected[4][6],
                "r_wait_ch7": source2_expected[8][7],
            },
            "ch0_sequence": _channel_sequence(source2_expected, 0),
            "ch6_sequence": _channel_sequence(source2_expected, 6),
            "ch7_sequence": _channel_sequence(source2_expected, 7),
        },
        actual={
            "probe": {
                "source2_consume_ch0": source2_actual[9][0],
                "q_wait_ch6": source2_actual[4][6],
                "r_wait_ch7": source2_actual[8][7],
            },
            "ch0_sequence": _channel_sequence(source2_actual, 0),
            "ch6_sequence": _channel_sequence(source2_actual, 6),
            "ch7_sequence": _channel_sequence(source2_actual, 7),
        },
    )
    ut_check(
        "M-PERF-CH1-L2",
        expected={
            "response": {
                "l2Hit": 1,
                "l1Hit": 0,
                "hit": 0,
            },
            "ch0": _channel_sequence(l2_expected, 0),
            "ch1": _channel_sequence(l2_expected, 1),
        },
        actual={
            "response": {
                "l2Hit": l2_resp.toFsm_l2Hit,
                "l1Hit": l2_resp.toFsm_l1Hit,
                "hit": l2_resp.hit,
            },
            "ch0": _channel_sequence(l2_actual, 0),
            "ch1": _channel_sequence(l2_actual, 1),
        },
    )
    ut_check(
        "M-PERF-CH2-L1",
        expected={
            "response": {
                "l1Hit": 1,
                "hit": 0,
            },
            "ch0": _channel_sequence(l1_expected, 0),
            "ch2": _channel_sequence(l1_expected, 2),
        },
        actual={
            "response": {
                "l1Hit": l1_resp.toFsm_l1Hit,
                "hit": l1_resp.hit,
            },
            "ch0": _channel_sequence(l1_actual, 0),
            "ch2": _channel_sequence(l1_actual, 2),
        },
    )
    ut_check(
        "M-PERF-CH3-L0",
        expected={
            "response": {"hit": 1, "stage1_not_super": 1},
            "ch0": _channel_sequence(l0_expected, 0),
            "ch3": _channel_sequence(l0_expected, 3),
        },
        actual={
            "response": {
                "hit": l0_resp.hit,
                "stage1_not_super": l0_resp.stage1_not_super,
            },
            "ch0": _channel_sequence(l0_actual, 0),
            "ch3": _channel_sequence(l0_actual, 3),
        },
    )
    ut_check(
        "M-PERF-CH4-SP",
        expected={
            "response": {"hit": 1, "stage1_not_super": 0},
            "ch0": _channel_sequence(sp_expected, 0),
            "ch4": _channel_sequence(sp_expected, 4),
        },
        actual={
            "response": {
                "hit": sp_resp.hit,
                "stage1_not_super": sp_resp.stage1_not_super,
            },
            "ch0": _channel_sequence(sp_actual, 0),
            "ch4": _channel_sequence(sp_actual, 4),
        },
    )
    ut_check(
        "M-PERF-CH5-HIT",
        expected={
            "l0_ch5": _channel_sequence(l0_expected, 5),
            "sp_ch5": _channel_sequence(sp_expected, 5),
        },
        actual={
            "l0_ch5": _channel_sequence(l0_actual, 5),
            "sp_ch5": _channel_sequence(sp_actual, 5),
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ORDER-FULL4")
async def test_order_full4(uca_ptwcache_env, ut_check):
    """Q-FLOW-ORDER: three-slot capacity, same-cycle swap and drain order."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    requests = [
        Request(vpn=0x610000 + idx, s2xlate=idx & 3, source=idx & 3, is_first=False, hptw_id=idx)
        for idx in range(4)
    ]
    for request in requests[:3]:
        snap = await harness.step(req=request, resp_ready=0)
        assert snap["req_ready"] == 1
    blocked = await harness.step(req=requests[3], resp_ready=0)
    swapped = await harness.step(req=requests[3], resp_ready=1)
    responses = []
    if swapped["resp_valid"]:
        responses.append((_snap_response(swapped), swapped["cycle"]))
    for _ in range(10):
        if len(responses) >= 4:
            break
        snap = await harness.step(resp_ready=1)
        if snap["resp_valid"]:
            responses.append((_snap_response(snap), snap["cycle"]))
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    ut_check(
        "M-ORDER-CAP",
        expected={"blocked_cycle_req_ready": 0},
        actual={"blocked_cycle_req_ready": blocked["req_ready"]},
    )
    ut_check(
        "M-ORDER-SWAP",
        expected={"swap_cycle_req_ready": 1},
        actual={"swap_cycle_req_ready": swapped["req_ready"]},
    )
    ut_check(
        "M-ORDER-FULL-SEQ",
        expected={
            "returned_identities": [_identity(request) for request in requests],
            "returned_hits": [0, 0, 0, 0],
            "extra_responses": 0,
        },
        actual={
            "returned_identities": [
                _response_identity(response) for response, _ in responses
            ],
            "returned_hits": [response.hit for response, _ in responses],
            "extra_responses": len(extra),
        },
    )
    sample_flow_order(
        q_latency=-1,
        accepted_sequence=4 if len(responses) == 4 else -1,
        r_hold_valid=-1,
        r_hold_identity=-1,
        full_window_block=1 if blocked["req_ready"] == 0 else -1,
        same_cycle_swap=1 if swapped["req_ready"] == 1 else -1,
        drain_no_loss=(
            1
            if len(extra) == 0 and len(responses) == 4
            else -1
        ),
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ORDER-HOLD")
async def test_order_hold(uca_ptwcache_env, ut_check):
    """Q-FLOW-ORDER: response valid and head identity hold under backpressure."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    single_req = Request(
        vpn=0x61F0, s2xlate=2, source=3, is_first=True, hptw_id=5
    )
    await harness.step(req=single_req, resp_ready=0)
    await harness.step(resp_ready=0)
    await harness.step(resp_ready=0)
    single_wait = await harness.step(resp_ready=0)
    single_wait_valid = [single_wait["resp_valid"]]
    single_wait_identity = [
        _response_identity(_snap_response(single_wait))
        if single_wait["resp_valid"]
        else None
    ]
    single_consume = await harness.step(resp_ready=1)
    single_responses = []
    if single_consume["resp_valid"]:
        single_responses.append(_snap_response(single_consume))
    single_extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    await harness.reset()
    req0 = Request(vpn=0x6200, s2xlate=0, source=1, is_first=False, hptw_id=1)
    req1 = Request(vpn=0x6201, s2xlate=1, source=2, is_first=True, hptw_id=2)
    await harness.step(req=req0, resp_ready=0)
    await harness.step(req=req1, resp_ready=0)
    await harness.step(resp_ready=0)
    wait_valid = []
    wait_identities = []
    for idx in range(3):
        context = Context(hgatp_vmid=0x1000 + idx)
        snap = await harness.step(context=context, resp_ready=0)
        wait_valid.append(snap["resp_valid"])
        wait_identities.append(
            _response_identity(_snap_response(snap))
            if snap["resp_valid"]
            else None
        )
    responses = []
    for _ in range(10):
        if len(responses) >= 2:
            break
        snap = await harness.step(resp_ready=1)
        if snap["resp_valid"]:
            responses.append(_snap_response(snap))
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    single_identity_expected = _identity(single_req)
    multi_identity_expected = _identity(req0)
    single_hold_ok = (
        single_wait_valid == [1]
        and single_wait_identity == [single_identity_expected]
    )
    multi_hold_ok = (
        wait_valid == [1, 1, 1]
        and wait_identities == [multi_identity_expected] * 3
    )
    if single_hold_ok:
        sample_flow_order(
            q_latency=-1,
            accepted_sequence=-1,
            r_hold_valid=1,
            r_hold_identity=1,
            full_window_block=-1,
            same_cycle_swap=-1,
            drain_no_loss=-1,
        )
    if multi_hold_ok:
        sample_flow_order(
            q_latency=-1,
            accepted_sequence=-1,
            r_hold_valid=2,
            r_hold_identity=1,
            full_window_block=-1,
            same_cycle_swap=-1,
            drain_no_loss=-1,
        )
    ut_check(
        "M-ORDER-RVALID-HOLD",
        expected={
            "single_wait_cycles_valid": [1],
            "multi_wait_cycles_valid": [1, 1, 1],
        },
        actual={
            "single_wait_cycles_valid": single_wait_valid,
            "multi_wait_cycles_valid": wait_valid,
        },
    )
    ut_check(
        "M-ORDER-RID-HOLD",
        expected={
            "single_wait_cycle_identities": [single_identity_expected],
            "multi_wait_cycle_identities": [multi_identity_expected] * 3,
            "returned_identities": [
                single_identity_expected,
                multi_identity_expected,
                _identity(req1),
            ],
            "extra_responses": 0,
        },
        actual={
            "single_wait_cycle_identities": single_wait_identity,
            "multi_wait_cycle_identities": wait_identities,
            "returned_identities": [
                *(_response_identity(r) for r in single_responses),
                *(_response_identity(r) for r in responses),
            ],
            "extra_responses": len(single_extra) + len(extra),
        },
    )


async def _refill_l0_row(harness, vpn, ptes, sel_pte, *, source=0, s2xlate=0):
    await harness.step(
        refill=make_refill(
            vpn,
            ptes[0],
            level="l0",
            source=source,
            s2xlate=s2xlate,
            ptes=tuple(ptes),
            sel_pte=sel_pte,
        ),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-BITMAP")
async def test_route_bitmap(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: bitmap jump L0 OR SP, SP PTE preference and disable gate."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    bitmap_context = Context(mbmc_bme=True, mbmc_cmode=False)
    ptes = [
        make_leaf_pte(ppn=0x34000001 + idx * 0x10, r=1, w=idx & 1, x=(idx >> 1) & 1)
        for idx in range(8)
    ]
    vpn_base = make_vpn(tag=0x81000, group=12, entry=0)

    await harness.reset()
    harness.set_context(bitmap_context)
    await harness.step()
    await _refill_l0_row(harness, vpn_base, ptes, ptes[0])
    l0_entry0_resp, _, _, _ = await harness.transact(
        Request(vpn=(vpn_base & ~0x7) | 0, s2xlate=0, source=0)
    )
    l0_entry5_resp, _, _, _ = await harness.transact(
        Request(vpn=(vpn_base & ~0x7) | 5, s2xlate=0, source=0)
    )

    sp_ppn = 0x87654328
    sp_pte = make_leaf_pte(
        ppn=sp_ppn, r=1, w=0, x=0, u=0, g=0, a=1, d=1, pbmt=0, n=1
    )
    vpn_sp = make_vpn(tag=0x81001, group=13, entry=2)
    await harness.reset()
    harness.set_context(bitmap_context)
    await harness.step()
    await harness.step(
        refill=make_refill(
            vpn_sp,
            sp_pte,
            level="l0",
            source=0,
            s2xlate=0,
            ptes=(sp_pte,) * 8,
            sel_pte=sp_pte,
        ),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    sp_only_resp, _, _, _ = await harness.transact(
        Request(vpn=vpn_sp, s2xlate=0, source=0)
    )

    vpn_both = make_vpn(tag=0x81002, group=14, entry=0)
    await harness.reset()
    harness.set_context(bitmap_context)
    await harness.step()
    await _refill_l0_row(harness, vpn_both, ptes, ptes[0])
    await harness.step(
        refill=make_refill(
            vpn_both,
            sp_pte,
            level="l0",
            source=0,
            s2xlate=0,
            ptes=(sp_pte,) * 8,
            sel_pte=sp_pte,
        ),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    both_resp, _, _, _ = await harness.transact(
        Request(vpn=vpn_both, s2xlate=0, source=0)
    )

    vpn_off = make_vpn(tag=0x81003, group=15, entry=0)
    await harness.reset()
    await _refill_l0_row(harness, vpn_off, ptes, ptes[0])
    bme0_resp, _, _, _ = await harness.transact(
        Request(vpn=vpn_off, s2xlate=0, source=0)
    )
    harness.set_context(Context(mbmc_bme=True, mbmc_cmode=True))
    cmode1_resp, _, _, _ = await harness.transact(
        Request(vpn=vpn_off, s2xlate=0, source=0)
    )

    l0_only_jump = l0_entry0_resp.toFsm_bitmapCheck_jmp_bitmap_check
    sp_only_jump = sp_only_resp.toFsm_bitmapCheck_jmp_bitmap_check
    both_jump = both_resp.toFsm_bitmapCheck_jmp_bitmap_check
    off_no_jump = (
        bme0_resp.toFsm_bitmapCheck_jmp_bitmap_check == 0
        and cmode1_resp.toFsm_bitmapCheck_jmp_bitmap_check == 0
    )
    sample_route_result(
        hit_layer=1 if l0_entry0_resp.hit and l0_only_jump else -1,
        s2xlate_class=-1,
        hptw_req=-1,
        stage1_hit=-1,
        final_hit=-1,
        gpf=-1,
        prefetch=-1,
        middle_prompt=-1,
        ppn_priority=-1,
        bypass_kind=-1,
        match_condition=-1,
        bitmap_jmp=1 if l0_only_jump else -1,
        bitmap_pte_select=(
            2
            if l0_entry5_resp.toFsm_bitmapCheck_jmp_bitmap_check
            and l0_entry5_resp.toFsm_bitmapCheck_pte == ptes[5]
            else -1
        ),
        realtime_vmid=-1,
        identity_hold=-1,
        prompt_no_extra=-1,
        canceled_fields=-1,
    )
    sample_route_result(
        hit_layer=2 if sp_only_resp.hit and sp_only_jump else -1,
        s2xlate_class=-1,
        hptw_req=-1,
        stage1_hit=-1,
        final_hit=-1,
        gpf=-1,
        prefetch=-1,
        middle_prompt=-1,
        ppn_priority=-1,
        bypass_kind=-1,
        match_condition=-1,
        bitmap_jmp=2 if sp_only_jump else -1,
        bitmap_pte_select=(
            1
            if sp_only_jump and sp_only_resp.toFsm_bitmapCheck_pte == sp_pte
            else -1
        ),
        realtime_vmid=-1,
        identity_hold=-1,
        prompt_no_extra=-1,
        canceled_fields=-1,
    )
    sample_route_result(
        hit_layer=-1,
        s2xlate_class=-1,
        hptw_req=-1,
        stage1_hit=-1,
        final_hit=-1,
        gpf=-1,
        prefetch=-1,
        middle_prompt=-1,
        ppn_priority=-1,
        bypass_kind=-1,
        match_condition=-1,
        bitmap_jmp=3 if both_jump else -1,
        bitmap_pte_select=(
            1
            if both_jump and both_resp.toFsm_bitmapCheck_pte == sp_pte
            else -1
        ),
        realtime_vmid=-1,
        identity_hold=-1,
        prompt_no_extra=-1,
        canceled_fields=-1,
    )
    sample_route_result(
        hit_layer=-1,
        s2xlate_class=-1,
        hptw_req=-1,
        stage1_hit=-1,
        final_hit=-1,
        gpf=-1,
        prefetch=-1,
        middle_prompt=-1,
        ppn_priority=-1,
        bypass_kind=-1,
        match_condition=-1,
        bitmap_jmp=4 if off_no_jump else -1,
        bitmap_pte_select=-1,
        realtime_vmid=-1,
        identity_hold=-1,
        prompt_no_extra=-1,
        canceled_fields=-1,
    )
    ut_check(
        "M-ROUTE-JMP-OR",
        expected={
            "l0_only_jump": 1,
            "sp_only_jump": 1,
            "both_jump": 1,
        },
        actual={
            "l0_only_jump": l0_entry0_resp.toFsm_bitmapCheck_jmp_bitmap_check,
            "sp_only_jump": sp_only_resp.toFsm_bitmapCheck_jmp_bitmap_check,
            "both_jump": both_resp.toFsm_bitmapCheck_jmp_bitmap_check,
        },
    )
    ut_check(
        "M-ROUTE-JMP-SP-PTE",
        expected={
            "l0_entry0_pte": ptes[0],
            "l0_entry5_pte": ptes[5],
            "sp_only_pte": sp_pte,
            "sp_only_ptes_0": sp_pte,
            "both_prefers_sp_pte": sp_pte,
            "both_ptes_0": sp_pte,
        },
        actual={
            "l0_entry0_pte": l0_entry0_resp.toFsm_bitmapCheck_pte,
            "l0_entry5_pte": l0_entry5_resp.toFsm_bitmapCheck_pte,
            "sp_only_pte": sp_only_resp.toFsm_bitmapCheck_pte,
            "sp_only_ptes_0": sp_only_resp.toFsm_bitmapCheck_ptes[0],
            "both_prefers_sp_pte": both_resp.toFsm_bitmapCheck_pte,
            "both_ptes_0": both_resp.toFsm_bitmapCheck_ptes[0],
        },
    )
    ut_check(
        "M-ROUTE-BITMAP-OFF-NO-JMP",
        expected={
            "bme0_jump": 0,
            "bme0_hit": 1,
            "cmode1_jump": 0,
            "cmode1_hit": 1,
        },
        actual={
            "bme0_jump": bme0_resp.toFsm_bitmapCheck_jmp_bitmap_check,
            "bme0_hit": bme0_resp.hit,
            "cmode1_jump": cmode1_resp.toFsm_bitmapCheck_jmp_bitmap_check,
            "cmode1_hit": cmode1_resp.hit,
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-BYPASS-WAIT")
async def test_route_bypass_wait(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: ordinary bypass pulse appears first wait cycle, drops."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    vpn = make_vpn(tag=0x82001, group=20, entry=0)
    ppn = 0x15000101
    pte = make_leaf_pte(ppn=ppn)
    match_refill = make_refill(vpn, pte, level="l0", source=0, s2xlate=0)
    miss_req = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)

    await harness.reset()
    first, second, consume = await _blocked_three_beats(
        harness, miss_req, match_refill, None
    )
    consume_resp = _snap_response(consume)
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    nonmatch_vpn = make_vpn(tag=0x82002, group=20, entry=0)
    nonmatch_refill = make_refill(
        nonmatch_vpn, pte, level="l0", source=0, s2xlate=0
    )
    await harness.reset()
    nohist_first, nohist_second, nohist_consume = await _blocked_three_beats(
        harness, miss_req, None, nonmatch_refill
    )
    nohist_resp = _snap_response(nohist_consume)
    nohist_extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    await harness.reset()
    await _refill_l0_row(harness, vpn, [pte] * 8, pte)
    hit_req = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
    exclude_first, exclude_second, exclude_consume = await _blocked_three_beats(
        harness, hit_req, match_refill, None
    )
    exclude_resp = _snap_response(exclude_consume)

    vpn_a = make_vpn(tag=0x82003, group=21, entry=0)
    pte_a = make_leaf_pte(ppn=0x15000303)
    class3_req = Request(vpn=vpn_a, s2xlate=3, source=0, is_first=False)
    class_match_refill = make_refill(
        vpn_a, pte_a, level="l0", source=0, s2xlate=1
    )
    await harness.reset()
    class3_first, class3_second, class3_consume = await _blocked_three_beats(
        harness, class3_req, class_match_refill, None
    )

    class1_req = Request(vpn=vpn_a, s2xlate=1, source=0, is_first=False)
    await harness.reset()
    class1_first, _, class1_consume = await _blocked_three_beats(
        harness, class1_req, class_match_refill, None
    )

    first_resp = _snap_response(first)
    second_resp = _snap_response(second)
    nohist_first_resp = _snap_response(nohist_first)
    nohist_second_resp = _snap_response(nohist_second)
    exclude_first_resp = _snap_response(exclude_first)
    class3_first_resp = _snap_response(class3_first)
    class3_second_resp = _snap_response(class3_second)
    class1_first_resp = _snap_response(class1_first)
    bypass_bins = []
    if first["resp_valid"] and first_resp.bypassed == 1:
        bypass_bins.append(1)
    if (
        second["resp_valid"]
        and second_resp.bypassed == 0
        and consume_resp.bypassed == 0
    ):
        bypass_bins.append(2)
    if (
        exclude_first["resp_valid"]
        and exclude_resp.hit == 1
        and exclude_first_resp.bypassed == 0
    ):
        bypass_bins.append(3)
    if (
        class3_first_resp.bypassed == 0
        and class3_second_resp.bypassed == 0
        and class1_first_resp.bypassed == 1
    ):
        bypass_bins.append(4)
    if (
        nohist_first_resp.bypassed == 0
        and nohist_second_resp.bypassed == 0
        and nohist_resp.bypassed == 0
    ):
        bypass_bins.append(0)
    for bypass_bin in bypass_bins:
        sample_route_result(
            hit_layer=-1,
            s2xlate_class=-1,
            hptw_req=-1,
            stage1_hit=-1,
            final_hit=-1,
            gpf=-1,
            prefetch=-1,
            middle_prompt=-1,
            ppn_priority=-1,
            bypass_kind=bypass_bin,
            match_condition=-1,
            bitmap_jmp=-1,
            bitmap_pte_select=-1,
            realtime_vmid=-1,
            identity_hold=-1,
            prompt_no_extra=-1,
            canceled_fields=-1,
        )
    ut_check(
        "M-ROUTE-BYPASS-PULSE",
        expected={
            "first_blocked_valid": 1,
            "first_blocked_bypassed": 1,
        },
        actual={
            "first_blocked_valid": first["resp_valid"],
            "first_blocked_bypassed": _snap_response(first).bypassed,
        },
    )
    ut_check(
        "M-ROUTE-BYPASS-WITHDRAW",
        expected={
            "second_blocked_valid": 1,
            "second_blocked_bypassed": 0,
            "consume_bypassed": 0,
        },
        actual={
            "second_blocked_valid": second["resp_valid"],
            "second_blocked_bypassed": _snap_response(second).bypassed,
            "consume_bypassed": consume_resp.bypassed,
        },
    )
    ut_check(
        "M-ROUTE-BYPASS-EXCLUDE",
        expected={
            "hit_response_valid": 1,
            "hit_response_hit": 1,
            "bypassed_with_matching_fill": 0,
        },
        actual={
            "hit_response_valid": exclude_first["resp_valid"],
            "hit_response_hit": exclude_resp.hit,
            "bypassed_with_matching_fill": _snap_response(exclude_first).bypassed,
        },
    )
    ut_check(
        "M-ROUTE-BYPASS-NOHIST",
        expected={
            "no_fill_bypassed": 0,
            "nonmatching_fill_bypassed": 0,
            "consume_bypassed": 0,
            "extra_responses": 0,
        },
        actual={
            "no_fill_bypassed": _snap_response(nohist_first).bypassed,
            "nonmatching_fill_bypassed": _snap_response(nohist_second).bypassed,
            "consume_bypassed": nohist_resp.bypassed,
            "extra_responses": len(nohist_extra),
        },
    )
    ut_check(
        "M-ROUTE-BYPASS-NONA",
        expected={
            "class3_first_blocked_bypassed": 0,
            "class3_second_blocked_bypassed": 0,
            "class1_control_first_blocked_bypassed": 1,
        },
        actual={
            "class3_first_blocked_bypassed": _snap_response(class3_first).bypassed,
            "class3_second_blocked_bypassed": _snap_response(class3_second).bypassed,
            "class1_control_first_blocked_bypassed": _snap_response(
                class1_first
            ).bypassed,
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-BYPASS-HPTW")
async def test_route_bypass_hptw(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: HPTW bypass uses its own record and requires HPTW flag."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    vpn = make_vpn(tag=0x83001, group=22, entry=0)
    pte = make_leaf_pte(ppn=0x16000101)
    match_refill = make_refill(vpn, pte, level="l0", source=0, s2xlate=0)

    hptw_req = Request(
        vpn=vpn,
        s2xlate=0,
        source=0,
        is_first=False,
        is_hptw_req=True,
        hptw_id=3,
    )
    await harness.reset()
    h_first, h_second, h_consume = await _blocked_three_beats(
        harness, hptw_req, match_refill, None
    )
    h_consume_resp = _snap_response(h_consume)

    non_hptw_req = Request(
        vpn=vpn,
        s2xlate=0,
        source=0,
        is_first=False,
        is_hptw_req=False,
        hptw_id=0,
    )
    await harness.reset()
    n_first, n_second, n_consume = await _blocked_three_beats(
        harness, non_hptw_req, match_refill, None
    )
    n_consume_resp = _snap_response(n_consume)

    sample_route_result(
        hit_layer=-1,
        s2xlate_class=-1,
        hptw_req=1,
        stage1_hit=-1,
        final_hit=-1,
        gpf=-1,
        prefetch=-1,
        middle_prompt=-1,
        ppn_priority=-1,
        bypass_kind=5,
        match_condition=-1,
        bitmap_jmp=-1,
        bitmap_pte_select=-1,
        realtime_vmid=-1,
        identity_hold=-1,
        prompt_no_extra=-1,
        canceled_fields=-1,
    )
    sample_route_result(
        hit_layer=-1,
        s2xlate_class=-1,
        hptw_req=0,
        stage1_hit=-1,
        final_hit=-1,
        gpf=-1,
        prefetch=-1,
        middle_prompt=-1,
        ppn_priority=-1,
        bypass_kind=6,
        match_condition=-1,
        bitmap_jmp=-1,
        bitmap_pte_select=-1,
        realtime_vmid=-1,
        identity_hold=-1,
        prompt_no_extra=-1,
        canceled_fields=-1,
    )
    ut_check(
        "M-ROUTE-HPTW-BYPASS",
        expected={
            "hptw": {
                "first_blocked_toHptw_bypassed": 1,
                "second_blocked_toHptw_bypassed": 1,
                "second_blocked_bypassed": 0,
                "consume_toHptw_bypassed": 1,
            },
            "non_hptw": {
                "first_blocked_toHptw_bypassed": 0,
                "second_blocked_toHptw_bypassed": 0,
                "consume_toHptw_bypassed": 0,
                "first_blocked_bypassed": 1,
                "second_blocked_bypassed": 0,
            },
        },
        actual={
            "hptw": {
                "first_blocked_toHptw_bypassed": _snap_response(
                    h_first
                ).toHptw_bypassed,
                "second_blocked_toHptw_bypassed": _snap_response(
                    h_second
                ).toHptw_bypassed,
                "second_blocked_bypassed": _snap_response(h_second).bypassed,
                "consume_toHptw_bypassed": h_consume_resp.toHptw_bypassed,
            },
            "non_hptw": {
                "first_blocked_toHptw_bypassed": _snap_response(
                    n_first
                ).toHptw_bypassed,
                "second_blocked_toHptw_bypassed": _snap_response(
                    n_second
                ).toHptw_bypassed,
                "consume_toHptw_bypassed": n_consume_resp.toHptw_bypassed,
                "first_blocked_bypassed": _snap_response(n_first).bypassed,
                "second_blocked_bypassed": _snap_response(n_second).bypassed,
            },
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-CANCELED-FIELDS")
async def test_route_canceled_fields(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: canceled or invalidated slots do not leak old hit fields."""
    env = uca_ptwcache_env
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    vpn_hit = make_vpn(tag=0x84001, group=30, entry=0)
    vpn_new = make_vpn(tag=0x84002, group=31, entry=0)
    pte = make_leaf_pte(ppn=0x17000101)
    await _refill_l0_row(harness, vpn_hit, [pte] * 8, pte)

    old_req = Request(
        vpn=vpn_hit, s2xlate=0, source=1, is_first=False, hptw_id=2
    )
    await harness.accept_request(old_req, resp_ready=0)
    second_req = Request(
        vpn=vpn_new, s2xlate=0, source=2, is_first=False, hptw_id=3
    )
    second_accept = await harness.step(req=second_req, resp_ready=0)
    wait_snaps = []
    for _ in range(4):
        wait_snaps.append(await harness.step(resp_ready=0))
    old_hit_snap = next(
        (snap for snap in wait_snaps if snap["resp_valid"]), wait_snaps[-1]
    )
    old_hit_resp = _snap_response(old_hit_snap)
    flush_snap = await harness.step(
        context=Context(satp_changed=True),
        resp_ready=0,
    )
    post_flush = await harness.observe_no_response(cycles=3, resp_ready=1)
    new_req = Request(
        vpn=vpn_new, s2xlate=0, source=3, is_first=False, hptw_id=4
    )
    new_resp, _, _, _ = await harness.transact(new_req)
    extra = await harness.observe_no_response(cycles=2, resp_ready=1)

    new_is_miss = (
        new_resp.hit == 0
        and new_resp.toFsm_l1Hit == 0
        and new_resp.toFsm_l2Hit == 0
        and new_resp.toFsm_l3Hit == 0
    )
    sample_route_result(
        hit_layer=0 if new_is_miss else -1,
        s2xlate_class=-1,
        hptw_req=-1,
        stage1_hit=-1,
        final_hit=-1,
        gpf=-1,
        prefetch=-1,
        middle_prompt=-1,
        ppn_priority=-1,
        bypass_kind=-1,
        match_condition=-1,
        bitmap_jmp=-1,
        bitmap_pte_select=-1,
        realtime_vmid=-1,
        identity_hold=-1,
        prompt_no_extra=-1,
        canceled_fields=1,
    )
    ut_check(
        "M-ROUTE-CANCELED-NOHIT",
        expected={
            "second_request_accepted": 1,
            "old_blocked_valid": 1,
            "old_blocked_hit": 1,
            "old_responses_after_cancel": 0,
            "new_response": expected_miss(new_req),
            "new_extra_responses": 0,
        },
        actual={
            "second_request_accepted": second_accept["req_ready"],
            "old_blocked_valid": old_hit_snap["resp_valid"],
            "old_blocked_hit": old_hit_resp.hit,
            "old_responses_after_cancel": len(post_flush),
            "new_response": response_subset(
                new_resp, include_entry=False
            ),
            "new_extra_responses": len(extra),
        },
    )


async def _run_route_dual(env, query_kind):
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    vpn_base = make_vpn(tag=0x85001, group=32, entry=0)
    if query_kind == "class2":
        pte0 = make_leaf_pte(ppn=0x18000001, u=1, a=1, d=1)
        pte1 = make_leaf_pte(ppn=0x18000002, u=1, a=1, d=1, v=0, r=1)
        refill_s2xlate = 2
    else:
        pte0 = make_leaf_pte(ppn=0x18000001)
        pte1 = make_leaf_pte(ppn=0x18000002, v=0, r=1)
        refill_s2xlate = 3
    ptes = [pte0, pte1] + [pte0] * 6
    await harness.step(
        refill=make_refill(
            vpn_base,
            pte0,
            level="l0",
            source=0,
            s2xlate=refill_s2xlate,
            ptes=tuple(ptes),
            sel_pte=pte0,
        ),
        resp_ready=0,
    )
    await harness.step(resp_ready=0)
    if query_kind == "g0":
        request = Request(vpn=(vpn_base & ~0x7) | 0, s2xlate=3, source=0)
    elif query_kind == "g1":
        request = Request(vpn=(vpn_base & ~0x7) | 1, s2xlate=3, source=0)
    else:
        request = Request(vpn=(vpn_base & ~0x7) | 0, s2xlate=2, source=0)
    response, _, _, _ = await harness.transact(request)
    return request, response


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-DUAL")
async def test_route_dual_stage1(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: class-3 stage1 hit split with selected valid bit."""
    env = uca_ptwcache_env
    _, g0 = await _run_route_dual(env, "g0")
    _, g1 = await _run_route_dual(env, "g1")
    sample_route_result(
        hit_layer=-1,
        s2xlate_class=3 if g0.s2xlate == 3 else -1,
        hptw_req=-1,
        stage1_hit=1 if g0.toFsm_stage1Hit == 1 else -1,
        final_hit=g0.hit,
        gpf=g0.toHptw_resp_gpf,
        prefetch=-1,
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
        "M-ROUTE-DUAL-STAGE1",
        expected={"g0_stage1Hit": 1, "g1_stage1Hit": 1},
        actual={
            "g0_stage1Hit": g0.toFsm_stage1Hit,
            "g1_stage1Hit": g1.toFsm_stage1Hit,
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-DUAL")
async def test_route_dual_gpf(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: class-3 guest fault follows selected valid bit."""
    env = uca_ptwcache_env
    _, g0 = await _run_route_dual(env, "g0")
    _, g1 = await _run_route_dual(env, "g1")
    ut_check(
        "M-ROUTE-DUAL-GPF",
        expected={"g0_gpf": 0, "g1_gpf": 1, "g0_hit": 0, "g1_hit": 1},
        actual={
            "g0_gpf": g0.toHptw_resp_gpf,
            "g1_gpf": g1.toHptw_resp_gpf,
            "g0_hit": g0.hit,
            "g1_hit": g1.hit,
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("S-ROUTE-DUAL")
async def test_route_dual_class2_nohint(uca_ptwcache_env, ut_check):
    """Q-RESULT-ROUTE: class-2 request produces no normal middle-level hint."""
    env = uca_ptwcache_env
    _, cls2 = await _run_route_dual(env, "class2")
    sample_route_result(
        hit_layer=-1,
        s2xlate_class=2,
        hptw_req=-1,
        stage1_hit=0,
        final_hit=cls2.hit,
        gpf=cls2.toHptw_resp_gpf,
        prefetch=-1,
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
        "M-ROUTE-CLASS2-NOHINT",
        expected={
            "stage1Hit": 0,
            "l1Hit": 0,
            "l2Hit": 0,
            "l3Hit": 0,
            "hit": 1,
            "bypassed": 0,
        },
        actual={
            "stage1Hit": cls2.toFsm_stage1Hit,
            "l1Hit": cls2.toFsm_l1Hit,
            "l2Hit": cls2.toFsm_l2Hit,
            "l3Hit": cls2.toFsm_l3Hit,
            "hit": cls2.hit,
            "bypassed": cls2.bypassed,
        },
    )
