"""Reproducible constrained-random scenario tests for PtwCache."""

import random

import pytest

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
    Sfence,
    Wakeup,
)


def _seed(request):
    return int(request.config.getoption("toffee_ut_seed"))


def _snap_response(snapshot):
    return Response.from_snapshot(snapshot["resp_snapshot"])


def _identity(req):
    return {
        "vpn": req.vpn,
        "s2xlate": req.s2xlate,
        "source": req.source,
        "is_first": int(req.is_first),
        "isHptwReq": int(req.is_hptw_req),
        "toHptw_id": req.hptw_id,
    }


def _response_identity(resp):
    return {
        "vpn": resp.vpn,
        "s2xlate": resp.s2xlate,
        "source": resp.source,
        "is_first": resp.is_first,
        "isHptwReq": resp.isHptwReq,
        "toHptw_id": resp.toHptw_id,
    }


def _ppn_from_response(resp):
    entry = resp.stage1_entry[0]
    return ((entry["ppn"] << 3) | entry["ppn_low"]) & ((1 << 38) - 1)


def _random_request(rng, *, s2xlate_choices=(0, 1, 2)):
    return Request(
        vpn=rng.randrange(1 << 38),
        s2xlate=rng.choice(s2xlate_choices),
        source=rng.randrange(4),
        is_first=bool(rng.randrange(2)),
        is_hptw_req=False,
        hptw_id=rng.randrange(8),
    )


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


def _perf_events(snapshot):
    resp_ready = snapshot["resp_ready_in"]["io_resp_ready"]
    resp_valid = snapshot["resp_valid"]
    events = {idx: 0 for idx in range(8)}
    events[6] = int(bool(snapshot["req_in"]["io_req_valid"])) & (
        1 - int(snapshot["req_ready"])
    )
    events[7] = int(bool(resp_valid)) & (1 - int(bool(resp_ready)))
    if resp_valid and resp_ready:
        resp = _snap_response(snapshot)
        base = 1 if resp.source != 2 else 0
        events[0] = base
        events[1] = (
            base
            & int(resp.toFsm_l2Hit)
            & (1 - int(resp.toFsm_l1Hit))
            & (1 - int(resp.hit))
        )
        events[2] = base & int(resp.toFsm_l1Hit) & (1 - int(resp.hit))
        events[3] = base & int(resp.stage1_not_super)
        events[4] = base & int(resp.hit) & (1 - int(resp.stage1_not_super))
        events[5] = base & int(resp.hit)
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


async def _blocked_three_beats(harness, req, first_refill, second_refill=None):
    await harness.accept_request(req, resp_ready=0)
    await harness.step(resp_ready=0)
    await harness.step(resp_ready=0)
    first = await harness.step(refill=first_refill, resp_ready=0)
    second = await harness.step(refill=second_refill, resp_ready=0)
    consume = await harness.step(resp_ready=1)
    return first, second, consume


def _make_bypass_refill(vpn, s2xlate=0, level_dup0=0):
    info = ReqInfo(vpn=vpn, s2xlate=s2xlate, source=0)
    return Refill(
        ptes=(0,) * 8,
        level="empty",
        req_info_dup=(info, info, info),
        level_dup=(level_dup0, level_dup0, level_dup0),
        sel_pte_dup=(0, 0, 0),
    )


async def _observe_first_blocked_bypass(env, req, refill):
    harness = PtwCacheCycleEnv(env)
    await harness.reset()
    await harness.accept_request(req, resp_ready=0)
    await harness.step(resp_ready=0)
    await harness.step(resp_ready=0)
    first = await harness.step(refill=refill, resp_ready=0)
    resp = _snap_response(first)
    return {
        "valid": first["resp_valid"],
        "bypassed": resp.bypassed,
        "toHptw_bypassed": resp.toHptw_bypassed,
    }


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
@pytest.mark.random
@pytest.mark.scenario("S-ORDER-BASIC")
async def test_random_order_basic(uca_ptwcache_env, ut_check, request):
    """Random distinct miss requests keep three-cycle latency and input order."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    expected_latency = {}
    actual_latency = {}
    expected_seq = {}
    actual_seq = {}
    for sample in range(3):
        await harness.reset()
        count = rng.randint(2, 5)
        requests = [_random_request(rng) for _ in range(count)]
        sent = 0
        accepted = []
        responses = []
        for _ in range(count * 6 + 8):
            req = requests[sent] if sent < count else None
            snap = await harness.step(req=req, resp_ready=1)
            if req is not None and snap["req_ready"]:
                accepted.append((req, snap["cycle"]))
                sent += 1
            if snap["resp_valid"]:
                responses.append((_snap_response(snap), snap["cycle"]))
            if sent == count and len(responses) == count:
                break
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        key = f"s{sample}"
        expected_latency[key] = 3
        actual_latency[key] = (
            responses[0][1] - accepted[0][1]
            if accepted and responses
            else None
        )
        expected_seq[key] = {
            "accepted": count,
            "returned": count,
            "sequence": [
                {**_identity(req), "hit": 0, "prefetch": 0, "bypassed": 0}
                for req in requests
            ],
            "extra_responses": 0,
        }
        actual_seq[key] = {
            "accepted": len(accepted),
            "returned": len(responses),
            "sequence": [
                {
                    **_response_identity(resp),
                    "hit": resp.hit,
                    "prefetch": resp.prefetch,
                    "bypassed": resp.bypassed,
                }
                for resp, _ in responses
            ],
            "extra_responses": len(extra),
        }
    ut_check("M-ORDER-LATENCY", expected=expected_latency, actual=actual_latency)
    ut_check("M-ORDER-SEQ", expected=expected_seq, actual=actual_seq)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-ORDER-FULL4")
async def test_random_order_full4(uca_ptwcache_env, ut_check, request):
    """Random four-request identities preserve capacity, swap and drain order."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    cap_expected = {}
    cap_actual = {}
    swap_expected = {}
    swap_actual = {}
    seq_expected = {}
    seq_actual = {}
    for sample in range(2):
        await harness.reset()
        requests = [_random_request(rng) for _ in range(4)]
        for req in requests[:3]:
            snap = await harness.step(req=req, resp_ready=0)
            assert snap["req_ready"] == 1
        blocked = await harness.step(req=requests[3], resp_ready=0)
        swapped = await harness.step(req=requests[3], resp_ready=1)
        responses = []
        if swapped["resp_valid"]:
            responses.append(_snap_response(swapped))
        for _ in range(12):
            if len(responses) >= 4:
                break
            snap = await harness.step(resp_ready=1)
            if snap["resp_valid"]:
                responses.append(_snap_response(snap))
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        key = f"s{sample}"
        cap_expected[key] = 0
        cap_actual[key] = blocked["req_ready"]
        swap_expected[key] = 1
        swap_actual[key] = swapped["req_ready"]
        seq_expected[key] = {
            "returned_identities": [_identity(req) for req in requests],
            "returned_hits": [0, 0, 0, 0],
            "extra_responses": 0,
        }
        seq_actual[key] = {
            "returned_identities": [
                _response_identity(resp) for resp in responses
            ],
            "returned_hits": [resp.hit for resp in responses],
            "extra_responses": len(extra),
        }
    ut_check("M-ORDER-CAP", expected=cap_expected, actual=cap_actual)
    ut_check("M-ORDER-SWAP", expected=swap_expected, actual=swap_actual)
    ut_check("M-ORDER-FULL-SEQ", expected=seq_expected, actual=seq_actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-ORDER-HOLD")
async def test_random_order_hold(uca_ptwcache_env, ut_check, request):
    """Random backpressure holds response valid and head identity stable."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    valid_expected = {}
    valid_actual = {}
    id_expected = {}
    id_actual = {}
    for sample in range(2):
        await harness.reset()
        count = 1 if sample == 0 else 2
        requests = [_random_request(rng) for _ in range(count)]
        for req in requests:
            await harness.accept_request(req, resp_ready=0)
        first_valid = await harness.wait_response_valid(resp_ready=0, timeout=10)
        wait_snaps = [first_valid]
        for _ in range(rng.randint(1, 4)):
            wait_snaps.append(await harness.step(resp_ready=0))
        responses = []
        for _ in range(count + 6):
            snap = await harness.step(resp_ready=1)
            if snap["resp_valid"]:
                responses.append(_snap_response(snap))
            if len(responses) == count:
                break
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        key = f"s{sample}"
        valid_expected[key] = [1] * len(wait_snaps)
        valid_actual[key] = [snap["resp_valid"] for snap in wait_snaps]
        head = _identity(requests[0])
        id_expected[key] = {
            "wait_identities": [head] * len(wait_snaps),
            "returned_identities": [_identity(req) for req in requests],
            "extra_responses": 0,
        }
        id_actual[key] = {
            "wait_identities": [
                _response_identity(_snap_response(snap))
                if snap["resp_valid"]
                else None
                for snap in wait_snaps
            ],
            "returned_identities": [
                _response_identity(resp) for resp in responses
            ],
            "extra_responses": len(extra),
        }
    ut_check("M-ORDER-RVALID-HOLD", expected=valid_expected, actual=valid_actual)
    ut_check("M-ORDER-RID-HOLD", expected=id_expected, actual=id_actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-STALL-WAIT")
async def test_random_stall_wait(uca_ptwcache_env, ut_check, request):
    """Random wait durations on Q/W/R and full window preserve wait and order."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    single_expected = {}
    single_actual = {}
    multi_expected = {}
    multi_actual = {}
    fw_expected = {}
    fw_actual = {}
    full_expected = {}
    full_actual = {}
    for sample in range(2):
        durations = (
            {"q": 1, "w": 1, "r": 1, "full": 1}
            if sample == 0
            else {key: rng.randint(2, 3) for key in ("q", "w", "r", "full")}
        )
        key = f"s{sample}"

        q_req = _random_request(rng)
        await harness.reset()
        q_snaps = []
        for _ in range(durations["q"]):
            q_snaps.append(
                await harness.step(
                    req=q_req, refill=Refill(level="empty"), resp_ready=1
                )
            )
        q_snaps.append(await harness.step(req=q_req, resp_ready=1))
        q_responses = []
        for _ in range(10):
            snap = await harness.step(resp_ready=1)
            q_snaps.append(snap)
            if snap["resp_valid"]:
                q_responses.append(_snap_response(snap))
                break
        q_extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        q_wait = sum(
            1
            for snap in q_snaps
            if snap["req_in"]["io_req_valid"] and not snap["req_ready"]
        )

        wakeup = Wakeup(
            set_index=rng.randrange(64),
            tag=rng.randrange(1 << 38),
            way_info=rng.randrange(16),
            pte_index=rng.randrange(8),
            check_success=bool(rng.randrange(2)),
            s2xlate=rng.randrange(4),
        )
        await harness.reset()
        w_snaps = []
        for _ in range(durations["w"]):
            w_snaps.append(
                await harness.step(
                    wakeup=wakeup, refill=Refill(level="empty"), resp_ready=1
                )
            )
        w_snaps.append(await harness.step(wakeup=wakeup, resp_ready=1))
        w_wait = sum(
            1
            for snap in w_snaps
            if snap["wakeup_in"]["io_bitmap_wakeup_valid"]
            and not snap["wakeup_ready"]
        )
        fw_expected[key] = {
            "w_ready_while_f_and_w_valid": [0] * durations["w"],
            "w_ready_after_f_withdrawn": 1,
        }
        fw_actual[key] = {
            "w_ready_while_f_and_w_valid": [
                snap["wakeup_ready"] for snap in w_snaps[:-1]
            ],
            "w_ready_after_f_withdrawn": w_snaps[-1]["wakeup_ready"],
        }

        r_req = _random_request(rng)
        await harness.reset()
        await harness.accept_request(r_req, resp_ready=0)
        r_wait_snaps = [await harness.wait_response_valid(resp_ready=0, timeout=10)]
        for _ in range(durations["r"] - 1):
            r_wait_snaps.append(await harness.step(resp_ready=0))
        r_consume = await harness.step(resp_ready=1)
        r_resp = _snap_response(r_consume) if r_consume["resp_valid"] else None
        r_extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        r_wait = sum(
            1
            for snap in r_wait_snaps
            if snap["resp_valid"]
            and not snap["resp_ready_in"]["io_resp_ready"]
        )

        full_requests = [_random_request(rng) for _ in range(4)]
        await harness.reset()
        for req in full_requests[:3]:
            snap = await harness.step(req=req, resp_ready=0)
            assert snap["req_ready"] == 1
        blocked_snaps = []
        for _ in range(durations["full"]):
            blocked_snaps.append(
                await harness.step(req=full_requests[3], resp_ready=0)
            )
        swapped = await harness.step(req=full_requests[3], resp_ready=1)
        full_responses = []
        if swapped["resp_valid"]:
            full_responses.append(_snap_response(swapped))
        for _ in range(12):
            if len(full_responses) >= 4:
                break
            snap = await harness.step(resp_ready=1)
            if snap["resp_valid"]:
                full_responses.append(_snap_response(snap))
        full_extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        full_expected[key] = {
            "blocked_req_ready": [0] * durations["full"],
            "swap_req_ready": 1,
            "returned_identities": [
                _identity(req) for req in full_requests
            ],
            "extra_responses": 0,
        }
        full_actual[key] = {
            "blocked_req_ready": [snap["req_ready"] for snap in blocked_snaps],
            "swap_req_ready": swapped["req_ready"],
            "returned_identities": [
                _response_identity(resp) for resp in full_responses
            ],
            "extra_responses": len(full_extra),
        }

        if sample == 0:
            single_expected[key] = {
                "q_single_wait_cycles": 1,
                "w_single_wait_cycles": 1,
                "r_single_wait_cycles": 1,
                "q_response_hit": 0,
                "r_response_hit": 0,
                "r_extra_responses": 0,
            }
            single_actual[key] = {
                "q_single_wait_cycles": q_wait,
                "w_single_wait_cycles": w_wait,
                "r_single_wait_cycles": r_wait,
                "q_response_hit": (
                    q_responses[0].hit if q_responses else None
                ),
                "r_response_hit": r_resp.hit if r_resp is not None else None,
                "r_extra_responses": len(r_extra),
            }
        else:
            multi_expected[key] = {
                "w_multi_wait_cycles": durations["w"],
                "r_multi_wait_cycles": durations["r"],
                "q_full_window_multi_wait_cycles": durations["full"],
                "q_multi_wait_cycles": durations["q"],
            }
            multi_actual[key] = {
                "w_multi_wait_cycles": w_wait,
                "r_multi_wait_cycles": r_wait,
                "q_full_window_multi_wait_cycles": durations["full"],
                "q_multi_wait_cycles": q_wait,
            }
    ut_check("M-STALL-SINGLE", expected=single_expected, actual=single_actual)
    ut_check("M-STALL-MULTI", expected=multi_expected, actual=multi_actual)
    ut_check("M-STALL-FW-W", expected=fw_expected, actual=fw_actual)
    ut_check("M-STALL-FULL-Q", expected=full_expected, actual=full_actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-FILL-L0-LEAF")
async def test_random_fill_l0_leaf(uca_ptwcache_env, ut_check, request):
    """Random L0 leaf refills choose way 0 and return matching fields."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    way_expected = {}
    way_actual = {}
    hit_expected = {}
    hit_actual = {}
    for idx in range(6):
        await harness.reset()
        group = rng.randrange(64)
        tag = rng.randrange(1 << 29)
        entry = rng.randrange(8)
        vpn = make_vpn(tag=tag, group=group, entry=entry)
        ppn = rng.randrange(1 << 36)
        pte = make_leaf_pte(
            ppn=ppn,
            r=1,
            w=rng.randrange(2),
            x=rng.randrange(2),
            u=rng.randrange(2),
            g=rng.randrange(2),
            a=rng.randrange(2),
            d=rng.randrange(2),
        )
        refill_source = rng.choice([0, 2])
        fill_snap = await harness.step(
            refill=make_refill(
                vpn, pte, level="l0", source=refill_source, s2xlate=0
            ),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )
        resp, _, _, _ = await harness.transact(req)
        miss_vpn = make_vpn(tag=tag ^ 1, group=group, entry=entry)
        miss_req = Request(
            vpn=miss_vpn,
            s2xlate=0,
            source=req.source,
            is_first=req.is_first,
        )
        miss_resp, _, _, _ = await harness.transact(miss_req)
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        key = f"s{idx}"
        way_expected[key] = 0b0001
        way_actual[key] = fill_snap["l0_way_info"]
        expected = expected_l0_hit(req, pte=pte, ppn=ppn)
        expected["prefetch"] = 1 if refill_source == 2 else 0
        hit_expected[key] = {
            "hit": expected,
            "miss": expected_miss(miss_req),
            "extra_responses": 0,
        }
        hit_actual[key] = {
            "hit": response_subset(resp),
            "miss": response_subset(miss_resp, include_entry=False),
            "extra_responses": len(extra),
        }
    ut_check("M-FILL-L0-V-ONEHOT", expected=way_expected, actual=way_actual)
    ut_check("M-FILL-L0-HIT", expected=hit_expected, actual=hit_actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-FILL-SP")
async def test_random_fill_sp(uca_ptwcache_env, ut_check, request):
    """Random SP qualification, direct SP fill and negative controls."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    hit_expected = {}
    hit_actual = {}
    neg_expected = {}
    neg_actual = {}
    for idx in range(8):
        kind = ("pos", "direct_sp", "neg_n0", "neg_low4")[idx % 4]
        await harness.reset()
        vpn = make_vpn(
            tag=rng.randrange(1 << 29),
            group=rng.randrange(64),
            entry=rng.randrange(8),
        )
        source = rng.choice([0, 2])
        req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )
        key = f"s{idx}"
        if kind in ("pos", "direct_sp"):
            ppn = (rng.randrange(1 << 32) << 4) | 8
            pte = make_leaf_pte(ppn=ppn, n=1)
            level = "l0" if kind == "pos" else "sp"
            await harness.step(
                refill=make_refill(
                    vpn, pte, level=level, source=source, s2xlate=0
                ),
                resp_ready=0,
            )
            await harness.step(resp_ready=0)
            resp, _, _, _ = await harness.transact(req)
            harness.set_replica_context(
                0, Context(satp_asid=(rng.randrange(1 << 16) or 1))
            )
            mismatch, _, _, _ = await harness.transact(req)
            harness.clear_replica_contexts()
            extra = await harness.observe_no_response(cycles=2, resp_ready=1)
            hit_expected[key] = {
                "response": expected_sp_hit(
                    req,
                    pte=pte,
                    ppn=ppn,
                    level=0,
                    prefetch=1 if source == 2 else 0,
                ),
                "replica0_mismatch_hit": 0,
                "extra_responses": 0,
            }
            hit_actual[key] = {
                "response": response_subset(resp),
                "replica0_mismatch_hit": mismatch.hit,
                "extra_responses": len(extra),
            }
        elif kind == "neg_n0":
            ppn = (rng.randrange(1 << 32) << 4) | 8
            pte = make_leaf_pte(ppn=ppn, n=0)
            await harness.step(
                refill=make_refill(
                    vpn, pte, level="l0", source=source, s2xlate=0
                ),
                resp_ready=0,
            )
            await harness.step(resp_ready=0)
            resp, _, _, _ = await harness.transact(req)
            extra = await harness.observe_no_response(cycles=2, resp_ready=1)
            expected = expected_l0_hit(req, pte=pte, ppn=ppn)
            expected["prefetch"] = 1 if source == 2 else 0
            neg_expected[key] = {
                "response": expected,
                "extra_responses": 0,
            }
            neg_actual[key] = {
                "response": response_subset(resp),
                "extra_responses": len(extra),
            }
        else:
            ppn = (rng.randrange(1 << 32) << 4) | rng.choice(
                [0, 1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15]
            )
            pte = make_leaf_pte(ppn=ppn, n=1)
            await harness.step(
                refill=make_refill(
                    vpn, pte, level="l0", source=source, s2xlate=0
                ),
                resp_ready=0,
            )
            await harness.step(resp_ready=0)
            resp, _, _, _ = await harness.transact(req)
            extra = await harness.observe_no_response(cycles=2, resp_ready=1)
            neg_expected[key] = {
                "response": expected_miss(req),
                "extra_responses": 0,
            }
            neg_actual[key] = {
                "response": response_subset(resp, include_entry=False),
                "extra_responses": len(extra),
            }
    ut_check("M-FILL-SP-HIT", expected=hit_expected, actual=hit_actual)
    ut_check("M-FILL-SP-NEG", expected=neg_expected, actual=neg_actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-FILL-L1")
async def test_random_fill_l1(uca_ptwcache_env, ut_check, request):
    """Random L1 fills use replica one and honor context changes."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    expected = {}
    actual = {}
    for idx in range(4):
        await harness.reset()
        context = Context(
            satp_asid=rng.randrange(1 << 16),
            vsatp_asid=rng.randrange(1 << 16),
            hgatp_vmid=rng.randrange(1 << 14),
        )
        harness.set_context(context)
        await harness.step()
        vpn = rng.randrange(1 << 38)
        ppn = rng.randrange(1 << 36)
        pte = make_middle_pte(ppn=ppn)
        await harness.step(
            refill=make_refill(vpn, pte, level="l1", source=0, s2xlate=0),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )
        hit_resp, _, _, _ = await harness.transact(req)
        harness.set_replica_context(
            1,
            Context(
                satp_asid=(context.satp_asid + 1) & 0xFFFF,
                vsatp_asid=context.vsatp_asid,
                hgatp_vmid=context.hgatp_vmid,
            ),
        )
        mismatch, _, _, _ = await harness.transact(req)
        harness.clear_replica_contexts()
        harness.set_replica_context(
            2,
            Context(
                satp_asid=(context.satp_asid + 2) & 0xFFFF,
                vsatp_asid=context.vsatp_asid,
                hgatp_vmid=context.hgatp_vmid,
            ),
        )
        other, _, _, _ = await harness.transact(req)
        harness.clear_replica_contexts()
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        key = f"s{idx}"
        expected[key] = {
            "hit": expected_middle_hit(
                req, level=1, ppn=ppn, context=context
            ),
            "replica1_mismatch_hit": 0,
            "replica1_mismatch_l1Hit": 0,
            "other_replica_change_hit": expected_middle_hit(
                req, level=1, ppn=ppn, context=context
            ),
            "extra_responses": 0,
        }
        actual[key] = {
            "hit": response_subset(hit_resp, include_ppn=True),
            "replica1_mismatch_hit": mismatch.hit,
            "replica1_mismatch_l1Hit": mismatch.toFsm_l1Hit,
            "other_replica_change_hit": response_subset(
                other, include_ppn=True
            ),
            "extra_responses": len(extra),
        }
    ut_check("M-FILL-L1-REPLICA", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-FILL-L2L3")
async def test_random_fill_l2l3(uca_ptwcache_env, ut_check, request):
    """Random L2 and L3 fills use replica two and honor context changes."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    l2_expected = {}
    l2_actual = {}
    l3_expected = {}
    l3_actual = {}
    for idx in range(6):
        level_id = 2 if idx % 2 == 0 else 3
        await harness.reset()
        context = Context(
            satp_asid=rng.randrange(1 << 16),
            vsatp_asid=rng.randrange(1 << 16),
            hgatp_vmid=rng.randrange(1 << 14),
        )
        harness.set_context(context)
        await harness.step()
        vpn = rng.randrange(1 << 38)
        ppn = rng.randrange(1 << 36)
        pte = make_middle_pte(ppn=ppn)
        await harness.step(
            refill=make_refill(
                vpn, pte, level=f"l{level_id}", source=0, s2xlate=0
            ),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )
        hit_resp, _, _, _ = await harness.transact(req)
        harness.set_replica_context(
            2,
            Context(
                satp_asid=(context.satp_asid + 1) & 0xFFFF,
                vsatp_asid=context.vsatp_asid,
                hgatp_vmid=context.hgatp_vmid,
            ),
        )
        mismatch, _, _, _ = await harness.transact(req)
        harness.clear_replica_contexts()
        harness.set_replica_context(
            1,
            Context(
                satp_asid=(context.satp_asid + 2) & 0xFFFF,
                vsatp_asid=context.vsatp_asid,
                hgatp_vmid=context.hgatp_vmid,
            ),
        )
        other, _, _, _ = await harness.transact(req)
        harness.clear_replica_contexts()
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        kwargs = (
            {"entry_keys": ENTRY0_KEYS_NO_PBMT} if level_id == 3 else {}
        )
        key = f"s{idx}"
        expected = {
            "hit": expected_middle_hit(
                req, level=level_id, ppn=ppn, context=context, **kwargs
            ),
            "replica2_mismatch_hit": 0,
            "other_replica_change_hit": expected_middle_hit(
                req, level=level_id, ppn=ppn, context=context, **kwargs
            ),
            "extra_responses": 0,
        }
        actual = {
            "hit": response_subset(hit_resp, include_ppn=True, **kwargs),
            "replica2_mismatch_hit": mismatch.hit,
            "other_replica_change_hit": response_subset(
                other, include_ppn=True, **kwargs
            ),
            "extra_responses": len(extra),
        }
        if level_id == 2:
            l2_expected[key] = expected
            l2_actual[key] = actual
        else:
            l3_expected[key] = expected
            l3_actual[key] = actual
    ut_check("M-FILL-L2-REPLICA", expected=l2_expected, actual=l2_actual)
    ut_check("M-FILL-L3-REPLICA", expected=l3_expected, actual=l3_actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-FILL-NOWRITE")
async def test_random_fill_nowrite(uca_ptwcache_env, ut_check, request):
    """Random unqualified refills must not create visible entries."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    empty_expected = {}
    empty_actual = {}
    fail_expected = {}
    fail_actual = {}
    fvalid_expected = {}
    fvalid_actual = {}
    kinds = ["empty", "v0", "rwx0", "pbmt_fail", "n1_low4", "fvalid"]
    for idx in range(8):
        kind = kinds[idx % len(kinds)]
        await harness.reset()
        vpn = rng.randrange(1 << 38)
        ppn = rng.randrange(1 << 36)
        key = f"s{idx}"
        if kind == "empty":
            pte = make_leaf_pte(ppn=ppn)
            refill = make_refill(vpn, pte, level="empty")
            snap = await harness.step(refill=refill, resp_ready=0)
            await harness.step(resp_ready=0)
            req = Request(
                vpn=vpn,
                s2xlate=0,
                source=rng.randrange(4),
                is_first=bool(rng.randrange(2)),
            )
            resp, _, _, _ = await harness.transact(req)
            extra = await harness.observe_no_response(cycles=2, resp_ready=1)
            empty_expected[key] = {
                "refill_valid": 1,
                "levels_zero": 0,
                "hit_after": 0,
                "extra_responses": 0,
            }
            empty_actual[key] = {
                "refill_valid": snap["refill_in"]["io_refill_valid"],
                "levels_zero": sum(
                    snap["refill_in"][field]
                    for field in (
                        "io_refill_bits_levelOH_sp",
                        "io_refill_bits_levelOH_l0",
                        "io_refill_bits_levelOH_l1",
                        "io_refill_bits_levelOH_l2",
                        "io_refill_bits_levelOH_l3",
                    )
                ),
                "hit_after": resp.hit,
                "extra_responses": len(extra),
            }
            continue
        if kind == "v0":
            pte = make_leaf_pte(ppn=ppn, v=0, r=1)
        elif kind == "rwx0":
            pte = make_leaf_pte(ppn=ppn, v=1, r=0, w=0, x=0)
        elif kind == "pbmt_fail":
            pte = make_leaf_pte(ppn=ppn, pbmt=rng.choice([1, 2, 3]))
        elif kind == "n1_low4":
            low = rng.choice([0, 1, 2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15])
            pte = make_leaf_pte(ppn=(rng.randrange(1 << 32) << 4) | low, n=1)
        else:
            pte = make_leaf_pte(ppn=ppn)
        if kind == "fvalid":
            q_req = Request(
                vpn=vpn,
                s2xlate=0,
                source=rng.randrange(4),
                is_first=bool(rng.randrange(2)),
            )
            fvalid_refill = Refill(
                ptes=(pte,) * 8,
                level="empty",
                req_info_dup=make_refill(vpn, pte).req_info_dup,
                level_dup=(0, 0, 0),
                sel_pte_dup=(pte, pte, pte),
            )
            fvalid_snap = await harness.step(
                req=q_req, refill=fvalid_refill, resp_ready=0
            )
            await harness.step(resp_ready=0)
            resp, _, _, _ = await harness.transact(q_req)
            extra = await harness.observe_no_response(cycles=2, resp_ready=1)
            fvalid_expected[key] = {
                "q_ready_under_f_valid": 0,
                "hit_after": 0,
                "extra_responses": 0,
            }
            fvalid_actual[key] = {
                "q_ready_under_f_valid": fvalid_snap["req_ready"],
                "hit_after": resp.hit,
                "extra_responses": len(extra),
            }
            continue
        await harness.step(
            refill=make_refill(vpn, pte, level="l0", source=0, s2xlate=0),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )
        resp, _, _, _ = await harness.transact(req)
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        fail_expected[key] = {
            "response": expected_miss(req),
            "extra_responses": 0,
        }
        fail_actual[key] = {
            "response": response_subset(resp, include_entry=False),
            "extra_responses": len(extra),
        }
    ut_check(
        "M-FILL-EMPTY-SEL-NOWRITE",
        expected=empty_expected,
        actual=empty_actual,
    )
    ut_check(
        "M-FILL-PTE-FAIL-NOWRITE",
        expected=fail_expected,
        actual=fail_actual,
    )
    ut_check(
        "M-FILL-FVALID-NOT-WRITE",
        expected=fvalid_expected,
        actual=fvalid_actual,
    )


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-FILL-PBMTE-BME")
async def test_random_fill_pbmte_bme(uca_ptwcache_env, ut_check, request):
    """Random PBMTE class/enable and bitmap gate combinations."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    pbmte_expected = {}
    pbmte_actual = {}
    gate_expected = {}
    gate_actual = {}

    def norm_class(value):
        return 1 if value == 3 else value

    for idx in range(8):
        await harness.reset()
        machine = bool(rng.randrange(2))
        hypervisor = bool(rng.randrange(2))
        refill_class = rng.randrange(4)
        query_class = rng.randrange(4)
        harness.set_pbmt(machine, hypervisor)
        await harness.step()
        vpn = rng.randrange(1 << 38)
        ppn = rng.randrange(1 << 36)
        pte = make_leaf_pte(ppn=ppn, pbmt=1, u=1, a=1, d=1)
        await harness.step(
            refill=make_refill(
                vpn, pte, level="l0", source=0, s2xlate=refill_class
            ),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        req = Request(vpn=vpn, s2xlate=query_class, source=0)
        resp, _, _, _ = await harness.transact(req)
        class_match = norm_class(refill_class) == norm_class(query_class)
        uses_hypervisor = refill_class in (1, 3)
        enabled = hypervisor if uses_hypervisor else machine
        expected_hit = 1 if (class_match and enabled) else 0
        key = (
            f"m{int(machine)}_h{int(hypervisor)}_"
            f"r{refill_class}_q{query_class}_{idx}"
        )
        pbmte_expected[key] = {
            "hit": expected_hit,
            "pbmt": 1 if expected_hit else None,
        }
        pbmte_actual[key] = {
            "hit": resp.hit,
            "pbmt": (
                resp.stage1_entry[0]["pbmt"] if resp.hit else None
            ),
        }

    for idx in range(4):
        await harness.reset()
        bme = bool(idx & 1)
        cmode = bool((idx >> 1) & 1)
        vpn = rng.randrange(1 << 38)
        ppn = rng.randrange(1 << 36)
        pte = make_leaf_pte(ppn=ppn)
        await harness.step(
            refill=make_refill(vpn, pte, level="l0", source=0, s2xlate=0),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        harness.set_context(Context(mbmc_bme=bme, mbmc_cmode=cmode))
        req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )
        resp, _, _, _ = await harness.transact(req)
        gated = bme and not cmode
        key = f"bme{int(bme)}_cmode{int(cmode)}_{idx}"
        gate_expected[key] = {
            "hit": 0 if gated else 1,
            "jump": 1 if gated else 0,
        }
        gate_actual[key] = {
            "hit": resp.hit,
            "jump": resp.toFsm_bitmapCheck_jmp_bitmap_check,
        }
    ut_check("M-FILL-PBMTE-CLASS", expected=pbmte_expected, actual=pbmte_actual)
    ut_check("M-FILL-BME-CMODE-GATE", expected=gate_expected, actual=gate_actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-FILL-FLUSH-PRIO")
async def test_random_fill_flush_prio(uca_ptwcache_env, ut_check, request):
    """Random flush source and target override same-cycle refill writes."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    expected = {}
    actual = {}
    flush_kinds = (
        "sfence",
        "satp_changed",
        "vsatp_changed",
        "hgatp_changed",
        "priv_virt_changed",
    )
    for idx in range(3):
        kind = rng.choice(flush_kinds)
        vpn = rng.randrange(1 << 38)
        ppn = rng.randrange(1 << 36)
        pte = make_leaf_pte(ppn=ppn)
        await harness.reset()
        if kind == "sfence":
            await harness.step(
                refill=make_refill(vpn, pte, level="l0"),
                sfence=Sfence(dup0_valid=True),
                resp_ready=0,
            )
        else:
            await harness.step(
                refill=make_refill(vpn, pte, level="l0"),
                context=Context(**{kind: True}),
                resp_ready=0,
            )
        await harness.step(resp_ready=0)
        target_req = Request(vpn=vpn, s2xlate=0, source=0)
        target_resp, _, _, _ = await harness.transact(target_req)

        control_vpn = rng.randrange(1 << 38)
        while control_vpn == vpn:
            control_vpn = rng.randrange(1 << 38)
        control_ppn = rng.randrange(1 << 36)
        control_pte = make_leaf_pte(ppn=control_ppn)
        await harness.reset()
        await harness.step(
            refill=make_refill(control_vpn, control_pte, level="l0"),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        control_req = Request(vpn=control_vpn, s2xlate=0, source=0)
        control_resp, _, _, _ = await harness.transact(control_req)
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        key = f"{kind}_{idx}"
        expected[key] = {
            "flushed_target_hit": 0,
            "control_hit": 1,
            "control_ppn": control_ppn,
            "extra_responses": 0,
        }
        actual[key] = {
            "flushed_target_hit": target_resp.hit,
            "control_hit": control_resp.hit,
            "control_ppn": _ppn_from_response(control_resp),
            "extra_responses": len(extra),
        }
    ut_check("M-FILL-FLUSH-PRIORITY", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-ROUTE-L0-HIT")
async def test_random_route_l0_hit(uca_ptwcache_env, ut_check, request):
    """Random L0 leaf fields, prefetch and L0/SP prefetch OR."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    hit_expected = {}
    hit_actual = {}
    for idx in range(6):
        await harness.reset()
        vpn = make_vpn(
            tag=rng.randrange(1 << 29),
            group=rng.randrange(64),
            entry=rng.randrange(8),
        )
        ppn = rng.randrange(1 << 36)
        pte = make_leaf_pte(
            ppn=ppn,
            r=1,
            w=rng.randrange(2),
            x=rng.randrange(2),
            u=rng.randrange(2),
            g=rng.randrange(2),
            a=rng.randrange(2),
            d=rng.randrange(2),
        )
        source = rng.choice([0, 2])
        await harness.step(
            refill=make_refill(vpn, pte, level="l0", source=source, s2xlate=0),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )
        resp, _, _, _ = await harness.transact(req)
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        key = f"s{idx}"
        expected = expected_l0_hit(req, pte=pte, ppn=ppn)
        expected["prefetch"] = 1 if source == 2 else 0
        hit_expected[key] = {"response": expected, "extra_responses": 0}
        hit_actual[key] = {
            "response": response_subset(resp),
            "extra_responses": len(extra),
        }
    ut_check("M-ROUTE-L0-HIT", expected=hit_expected, actual=hit_actual)

    prefetch_expected = {}
    prefetch_actual = {}
    for idx in range(4):
        await harness.reset()
        vpn = make_vpn(
            tag=rng.randrange(1 << 29),
            group=rng.randrange(64),
            entry=rng.randrange(8),
        )
        l0_pte = make_leaf_pte(
            ppn=rng.randrange(1 << 36),
            r=1,
            w=rng.randrange(2),
            x=rng.randrange(2),
        )
        sp_pte = make_leaf_pte(
            ppn=(rng.randrange(1 << 32) << 4) | 8,
            r=1,
            w=0,
            x=0,
            n=1,
        )
        l0_source = rng.choice([0, 2])
        sp_source = rng.choice([0, 2])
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
        req = Request(vpn=vpn, s2xlate=0, source=0)
        resp, _, _, _ = await harness.transact(req)
        key = f"l0_{l0_source}_sp_{sp_source}_{idx}"
        prefetch_expected[key] = (
            1 if (l0_source == 2 or sp_source == 2) else 0
        )
        prefetch_actual[key] = resp.prefetch
    ut_check(
        "M-ROUTE-PREFETCH-OR",
        expected=prefetch_expected,
        actual=prefetch_actual,
    )


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-ROUTE-SP-HIT")
async def test_random_route_sp_hit(uca_ptwcache_env, ut_check, request):
    """Random SP hit fields, prefetch and SP bitmap PTE preference."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    hits_expected = {}
    hits_actual = {}
    jumps_expected = {}
    jumps_actual = {}
    for idx in range(4):
        await harness.reset()
        vpn = make_vpn(
            tag=rng.randrange(1 << 29),
            group=rng.randrange(64),
            entry=rng.randrange(8),
        )
        ppn = (rng.randrange(1 << 32) << 4) | 8
        pte = make_leaf_pte(ppn=ppn, n=1)
        source = rng.choice([0, 2])
        await harness.step(
            refill=make_refill(vpn, pte, level="l0", source=source, s2xlate=0),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )
        resp, _, _, _ = await harness.transact(req)
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        key = f"s{idx}"
        hits_expected[key] = {
            "response": expected_sp_hit(
                req,
                pte=pte,
                ppn=ppn,
                level=0,
                prefetch=1 if source == 2 else 0,
            ),
            "extra_responses": 0,
        }
        hits_actual[key] = {
            "response": response_subset(resp),
            "extra_responses": len(extra),
        }
    for idx in range(2):
        await harness.reset()
        harness.set_context(Context(mbmc_bme=True, mbmc_cmode=False))
        await harness.step()
        vpn = make_vpn(
            tag=rng.randrange(1 << 29),
            group=rng.randrange(64),
            entry=rng.randrange(8),
        )
        ppn = (rng.randrange(1 << 32) << 4) | 8
        sp_pte = make_leaf_pte(ppn=ppn, n=1)
        await harness.step(
            refill=make_refill(
                vpn,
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
        req = Request(vpn=vpn, s2xlate=0, source=0)
        resp, _, _, _ = await harness.transact(req)
        key = f"j{idx}"
        jumps_expected[key] = {"jump": 1, "pte": sp_pte}
        jumps_actual[key] = {
            "jump": resp.toFsm_bitmapCheck_jmp_bitmap_check,
            "pte": resp.toFsm_bitmapCheck_pte,
        }
    ut_check("M-ROUTE-SP-HIT", expected=hits_expected, actual=hits_actual)
    ut_check(
        "M-ROUTE-SP-HIT",
        expected=jumps_expected,
        actual=jumps_actual,
    )


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-ROUTE-MISS")
async def test_random_route_miss(uca_ptwcache_env, ut_check, request):
    """Random fill targets and distinct query VPNs return clean misses."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    expected = {}
    actual = {}
    levels = ("l0", "l1", "l2", "l3", "sp")
    for idx in range(6):
        level = levels[idx % len(levels)]
        await harness.reset()
        vpn = rng.randrange(1 << 38)
        ppn = rng.randrange(1 << 36)
        if level in ("l0", "sp"):
            if level == "sp":
                ppn = (rng.randrange(1 << 32) << 4) | 8
                pte = make_leaf_pte(ppn=ppn, n=1)
            else:
                pte = make_leaf_pte(ppn=ppn)
        else:
            pte = make_middle_pte(ppn=ppn)
        await harness.step(
            refill=make_refill(vpn, pte, level=level, source=0, s2xlate=0),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        miss_vpn = vpn ^ (1 << 37)
        req = Request(
            vpn=miss_vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )
        resp, _, _, _ = await harness.transact(req)
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        key = f"{level}_{idx}"
        expected[key] = {
            "response": expected_miss(req),
            "extra_responses": 0,
        }
        actual[key] = {
            "response": response_subset(resp, include_entry=False),
            "extra_responses": len(extra),
        }
    ut_check("M-ROUTE-MISS", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-ROUTE-MIDDLE")
async def test_random_route_middle(uca_ptwcache_env, ut_check, request):
    """Random single and multi-layer middle hits honor level and PPN priority."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    l1_expected = {}
    l1_actual = {}
    l2_expected = {}
    l2_actual = {}
    l3_expected = {}
    l3_actual = {}
    for idx in range(6):
        level_id = (1, 2, 3)[idx % 3]
        await harness.reset()
        context = Context(
            satp_asid=rng.randrange(1 << 16),
            vsatp_asid=rng.randrange(1 << 16),
            hgatp_vmid=rng.randrange(1 << 14),
        )
        harness.set_context(context)
        await harness.step()
        vpn = rng.randrange(1 << 38)
        ppn = rng.randrange(1 << 36)
        pte = make_middle_pte(ppn=ppn)
        await harness.step(
            refill=make_refill(
                vpn, pte, level=f"l{level_id}", source=0, s2xlate=0
            ),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )
        resp, _, _, _ = await harness.transact(req)
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        kwargs = (
            {"entry_keys": ENTRY0_KEYS_NO_PBMT} if level_id == 3 else {}
        )
        key = f"s{idx}"
        expected = {
            "response": expected_middle_hit(
                req, level=level_id, ppn=ppn, context=context, **kwargs
            ),
            "extra_responses": 0,
        }
        actual = {
            "response": response_subset(resp, include_ppn=True, **kwargs),
            "extra_responses": len(extra),
        }
        if level_id == 1:
            l1_expected[key] = expected
            l1_actual[key] = actual
        elif level_id == 2:
            l2_expected[key] = expected
            l2_actual[key] = actual
        else:
            l3_expected[key] = expected
            l3_actual[key] = actual
    ut_check("M-ROUTE-MID-L1", expected=l1_expected, actual=l1_actual)
    ut_check("M-ROUTE-MID-L2", expected=l2_expected, actual=l2_actual)
    ut_check("M-ROUTE-MID-L3", expected=l3_expected, actual=l3_actual)

    priority_expected = {}
    priority_actual = {}
    subsets = ((1, 2, 3), (1, 3), (2, 3), (1, 2))
    for idx, subset in enumerate(subsets):
        await harness.reset()
        context = Context(
            satp_asid=rng.randrange(1 << 16),
            vsatp_asid=rng.randrange(1 << 16),
            hgatp_vmid=rng.randrange(1 << 14),
        )
        harness.set_context(context)
        await harness.step()
        vpn = rng.randrange(1 << 38)
        ppns = {level: rng.randrange(1 << 36) for level in subset}
        for level in subset:
            pte = make_middle_pte(ppn=ppns[level])
            await harness.step(
                refill=make_refill(
                    vpn, pte, level=f"l{level}", source=0, s2xlate=0
                ),
                resp_ready=0,
            )
            await harness.step(resp_ready=0)
        req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )
        resp, _, _, _ = await harness.transact(req)
        priority = min(subset)
        expected = expected_middle_hit(
            req, level=priority, ppn=ppns[priority], context=context
        )
        for other in subset:
            if other != priority:
                expected[f"toFsm_l{other}Hit"] = 1
        key = f"s{idx}_{'_'.join(str(level) for level in subset)}"
        priority_expected[key] = expected
        priority_actual[key] = response_subset(resp, include_ppn=True)
    ut_check(
        "M-ROUTE-PPN-PRIORITY",
        expected=priority_expected,
        actual=priority_actual,
    )


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-ROUTE-BITMAP")
async def test_random_route_bitmap(uca_ptwcache_env, ut_check, request):
    """Random bitmap jump row, SP preference and disable gate."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    bitmap_context = Context(mbmc_bme=True, mbmc_cmode=False)
    or_expected = {}
    or_actual = {}
    pte_expected = {}
    pte_actual = {}

    for idx in range(3):
        await harness.reset()
        harness.set_context(bitmap_context)
        await harness.step()
        vpn_base = make_vpn(
            tag=rng.randrange(1 << 29),
            group=rng.randrange(64),
            entry=0,
        )
        ptes = [
            make_leaf_pte(
                ppn=rng.randrange(1 << 36),
                r=1,
                w=rng.randrange(2),
                x=rng.randrange(2),
            )
            for _ in range(8)
        ]
        await _refill_l0_row(harness, vpn_base, ptes, ptes[0])
        entry = rng.randrange(8)
        query_vpn = (vpn_base & ~0x7) | entry
        resp, _, _, _ = await harness.transact(
            Request(vpn=query_vpn, s2xlate=0, source=0)
        )
        key = f"l0_{idx}"
        or_expected[key] = 1
        or_actual[key] = resp.toFsm_bitmapCheck_jmp_bitmap_check
        pte_expected[f"{key}_pte"] = ptes[entry]
        pte_actual[f"{key}_pte"] = resp.toFsm_bitmapCheck_pte

    await harness.reset()
    harness.set_context(bitmap_context)
    await harness.step()
    vpn_sp = make_vpn(
        tag=rng.randrange(1 << 29),
        group=rng.randrange(64),
        entry=0,
    )
    sp_ppn = (rng.randrange(1 << 32) << 4) | 8
    sp_pte = make_leaf_pte(ppn=sp_ppn, n=1)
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
    sp_resp, _, _, _ = await harness.transact(
        Request(vpn=vpn_sp, s2xlate=0, source=0)
    )
    or_expected["sp"] = 1
    or_actual["sp"] = sp_resp.toFsm_bitmapCheck_jmp_bitmap_check
    pte_expected["sp_pte"] = sp_pte
    pte_actual["sp_pte"] = sp_resp.toFsm_bitmapCheck_pte
    pte_expected["sp_ptes_0"] = sp_pte
    pte_actual["sp_ptes_0"] = sp_resp.toFsm_bitmapCheck_ptes[0]

    await harness.reset()
    harness.set_context(bitmap_context)
    await harness.step()
    vpn_both = make_vpn(
        tag=rng.randrange(1 << 29),
        group=rng.randrange(64),
        entry=0,
    )
    ptes_both = [
        make_leaf_pte(ppn=rng.randrange(1 << 36), r=1)
        for _ in range(8)
    ]
    await _refill_l0_row(harness, vpn_both, ptes_both, ptes_both[0])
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
    or_expected["both"] = 1
    or_actual["both"] = both_resp.toFsm_bitmapCheck_jmp_bitmap_check
    pte_expected["both_pte"] = sp_pte
    pte_actual["both_pte"] = both_resp.toFsm_bitmapCheck_pte
    pte_expected["both_ptes_0"] = sp_pte
    pte_actual["both_ptes_0"] = both_resp.toFsm_bitmapCheck_ptes[0]

    off_expected = {}
    off_actual = {}
    for idx, context in enumerate(
        (Context(mbmc_bme=False, mbmc_cmode=False), Context(mbmc_bme=True, mbmc_cmode=True))
    ):
        await harness.reset()
        vpn_off = make_vpn(
            tag=rng.randrange(1 << 29),
            group=rng.randrange(64),
            entry=0,
        )
        pte = make_leaf_pte(ppn=rng.randrange(1 << 36))
        await _refill_l0_row(harness, vpn_off, [pte] * 8, pte)
        harness.set_context(context)
        resp, _, _, _ = await harness.transact(
            Request(vpn=vpn_off, s2xlate=0, source=0)
        )
        key = f"off{idx}"
        off_expected[key] = {"jump": 0, "hit": 1}
        off_actual[key] = {
            "jump": resp.toFsm_bitmapCheck_jmp_bitmap_check,
            "hit": resp.hit,
        }
    ut_check("M-ROUTE-JMP-OR", expected=or_expected, actual=or_actual)
    ut_check(
        "M-ROUTE-JMP-SP-PTE", expected=pte_expected, actual=pte_actual
    )
    ut_check(
        "M-ROUTE-BITMAP-OFF-NO-JMP",
        expected=off_expected,
        actual=off_actual,
    )


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-ROUTE-MATCH-COND")
async def test_random_route_match_cond(uca_ptwcache_env, ut_check, request):
    """Random single-condition perturbations of the same-cycle match."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    fvalid_expected = {}
    fvalid_actual = {}
    for idx in range(2):
        vpn = rng.randrange(1 << 38)
        req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )
        no_fill = await _observe_first_blocked_bypass(env, req, None)
        with_fill = await _observe_first_blocked_bypass(
            env, req, _make_bypass_refill(vpn, 0, 0)
        )
        key = f"s{idx}"
        fvalid_expected[key] = {
            "f_invalid_bypassed": 0,
            "f_valid_bypassed": 1,
        }
        fvalid_actual[key] = {
            "f_invalid_bypassed": no_fill["bypassed"],
            "f_valid_bypassed": with_fill["bypassed"],
        }
    ut_check(
        "M-ROUTE-MATCH-FVALID",
        expected=fvalid_expected,
        actual=fvalid_actual,
    )

    layer_expected = {}
    layer_actual = {}
    vpn_expected = {}
    vpn_actual = {}
    nowrite_expected = {}
    nowrite_actual = {}
    for layer in range(4):
        low = (3, 12, 21, 30)[layer]
        vpn = rng.randrange(1 << 38)
        req = Request(vpn=vpn, s2xlate=0, source=0, is_first=False)
        req_bit = rng.randrange(low, 38)
        ignored_bit = (
            rng.randrange(3, low) if low > 3 else rng.randrange(0, 3)
        )
        cases = [
            ("equal", vpn, 1),
            ("required_flip", vpn ^ (1 << req_bit), 0),
            ("ignored_flip", vpn ^ (1 << ignored_bit), 1),
        ]
        for name, refill_vpn, expected_bypass in cases:
            observed = await _observe_first_blocked_bypass(
                env, req, _make_bypass_refill(refill_vpn, 0, layer)
            )
            key = f"l{layer}_{name}_{rng.randrange(1 << 16)}"
            layer_expected[key] = expected_bypass
            layer_actual[key] = observed["bypassed"]
            vpn_expected[key] = expected_bypass
            vpn_actual[key] = observed["bypassed"]
            if name == "equal":
                nowrite_expected[key] = 1
                nowrite_actual[key] = observed["bypassed"]
    ut_check(
        "M-ROUTE-MATCH-LAYER", expected=layer_expected, actual=layer_actual
    )
    ut_check(
        "M-ROUTE-MATCH-VPNBITS", expected=vpn_expected, actual=vpn_actual
    )
    ut_check(
        "M-ROUTE-MATCH-NOWRITEWAIT",
        expected=nowrite_expected,
        actual=nowrite_actual,
    )

    class_expected = {}
    class_actual = {}
    for idx in range(6):
        req_class = rng.randrange(3)
        refill_class = rng.randrange(4)
        vpn = rng.randrange(1 << 38)
        req = Request(vpn=vpn, s2xlate=req_class, source=0, is_first=False)
        observed = await _observe_first_blocked_bypass(
            env, req, _make_bypass_refill(vpn, refill_class, 0)
        )
        norm_req = 1 if req_class == 3 else req_class
        norm_refill = 1 if refill_class == 3 else refill_class
        key = f"r{req_class}_f{refill_class}_{idx}"
        class_expected[key] = 1 if norm_req == norm_refill else 0
        class_actual[key] = observed["bypassed"]
    for idx, (refill_class, expected_bypass) in enumerate(((1, 1), (0, 0))):
        vpn = rng.randrange(1 << 38)
        req = Request(
            vpn=vpn,
            s2xlate=3,
            source=0,
            is_first=False,
            is_hptw_req=True,
            hptw_id=rng.randrange(1, 8),
        )
        observed = await _observe_first_blocked_bypass(
            env, req, _make_bypass_refill(vpn, refill_class, 0)
        )
        key = f"hptw_f{refill_class}_{idx}"
        class_expected[key] = expected_bypass
        class_actual[key] = observed["toHptw_bypassed"]
    ut_check(
        "M-ROUTE-MATCH-CLASS", expected=class_expected, actual=class_actual
    )


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-ROUTE-BYPASS-WAIT")
async def test_random_route_bypass_wait(uca_ptwcache_env, ut_check, request):
    """Random ordinary bypass pulse, withdraw, exclusion and class control."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    pulse_expected = {}
    pulse_actual = {}
    withdraw_expected = {}
    withdraw_actual = {}
    exclude_expected = {}
    exclude_actual = {}
    nohist_expected = {}
    nohist_actual = {}
    nona_expected = {}
    nona_actual = {}
    for idx in range(2):
        key = f"s{idx}"
        vpn = make_vpn(
            tag=rng.randrange(1 << 29),
            group=rng.randrange(64),
            entry=rng.randrange(8),
        )
        ppn = rng.randrange(1 << 36)
        pte = make_leaf_pte(ppn=ppn)
        match_refill = make_refill(vpn, pte, level="l0", source=0, s2xlate=0)
        miss_req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )

        await harness.reset()
        first, second, consume = await _blocked_three_beats(
            harness, miss_req, match_refill, None
        )
        consume_resp = _snap_response(consume)
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        pulse_expected[key] = {
            "first_blocked_valid": 1,
            "first_blocked_bypassed": 1,
        }
        pulse_actual[key] = {
            "first_blocked_valid": first["resp_valid"],
            "first_blocked_bypassed": _snap_response(first).bypassed,
        }
        withdraw_expected[key] = {
            "second_blocked_valid": 1,
            "second_blocked_bypassed": 0,
            "consume_bypassed": 0,
        }
        withdraw_actual[key] = {
            "second_blocked_valid": second["resp_valid"],
            "second_blocked_bypassed": _snap_response(second).bypassed,
            "consume_bypassed": consume_resp.bypassed,
        }

        nonmatch_vpn = vpn ^ (1 << 37)
        nonmatch_refill = make_refill(
            nonmatch_vpn, pte, level="l0", source=0, s2xlate=0
        )
        await harness.reset()
        n_first, n_second, n_consume = await _blocked_three_beats(
            harness, miss_req, None, nonmatch_refill
        )
        n_resp = _snap_response(n_consume)
        n_extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        nohist_expected[key] = {
            "no_fill_bypassed": 0,
            "nonmatching_fill_bypassed": 0,
            "consume_bypassed": 0,
            "extra_responses": 0,
        }
        nohist_actual[key] = {
            "no_fill_bypassed": _snap_response(n_first).bypassed,
            "nonmatching_fill_bypassed": _snap_response(n_second).bypassed,
            "consume_bypassed": n_resp.bypassed,
            "extra_responses": len(n_extra) + len(extra),
        }

        await harness.reset()
        await _refill_l0_row(harness, vpn, [pte] * 8, pte)
        hit_req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
        )
        e_first, _, e_consume = await _blocked_three_beats(
            harness, hit_req, match_refill, None
        )
        e_resp = _snap_response(e_consume)
        exclude_expected[key] = {
            "hit_response_valid": 1,
            "hit_response_hit": 1,
            "bypassed_with_matching_fill": 0,
        }
        exclude_actual[key] = {
            "hit_response_valid": e_first["resp_valid"],
            "hit_response_hit": e_resp.hit,
            "bypassed_with_matching_fill": _snap_response(e_first).bypassed,
        }

        vpn_a = make_vpn(
            tag=rng.randrange(1 << 29),
            group=rng.randrange(64),
            entry=rng.randrange(8),
        )
        pte_a = make_leaf_pte(ppn=rng.randrange(1 << 36))
        class_match_refill = make_refill(
            vpn_a, pte_a, level="l0", source=0, s2xlate=1
        )
        class3_req = Request(vpn=vpn_a, s2xlate=3, source=0, is_first=False)
        await harness.reset()
        c3_first, c3_second, _ = await _blocked_three_beats(
            harness, class3_req, class_match_refill, None
        )
        class1_req = Request(vpn=vpn_a, s2xlate=1, source=0, is_first=False)
        await harness.reset()
        c1_first, _, _ = await _blocked_three_beats(
            harness, class1_req, class_match_refill, None
        )
        nona_expected[key] = {
            "class3_first_blocked_bypassed": 0,
            "class3_second_blocked_bypassed": 0,
            "class1_control_first_blocked_bypassed": 1,
        }
        nona_actual[key] = {
            "class3_first_blocked_bypassed": _snap_response(c3_first).bypassed,
            "class3_second_blocked_bypassed": _snap_response(c3_second).bypassed,
            "class1_control_first_blocked_bypassed": _snap_response(
                c1_first
            ).bypassed,
        }
    ut_check("M-ROUTE-BYPASS-PULSE", expected=pulse_expected, actual=pulse_actual)
    ut_check(
        "M-ROUTE-BYPASS-WITHDRAW",
        expected=withdraw_expected,
        actual=withdraw_actual,
    )
    ut_check(
        "M-ROUTE-BYPASS-EXCLUDE",
        expected=exclude_expected,
        actual=exclude_actual,
    )
    ut_check(
        "M-ROUTE-BYPASS-NOHIST",
        expected=nohist_expected,
        actual=nohist_actual,
    )
    ut_check(
        "M-ROUTE-BYPASS-NONA", expected=nona_expected, actual=nona_actual
    )


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-ROUTE-BYPASS-HPTW")
async def test_random_route_bypass_hptw(uca_ptwcache_env, ut_check, request):
    """Random HPTW and non-HPTW requests observe independent bypass records."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    expected = {}
    actual = {}
    for idx in range(2):
        await harness.reset()
        vpn = make_vpn(
            tag=rng.randrange(1 << 29),
            group=rng.randrange(64),
            entry=rng.randrange(8),
        )
        pte = make_leaf_pte(ppn=rng.randrange(1 << 36))
        match_refill = make_refill(vpn, pte, level="l0", source=0, s2xlate=0)
        hptw_req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
            is_hptw_req=True,
            hptw_id=rng.randrange(1, 8),
        )
        h_first, h_second, h_consume = await _blocked_three_beats(
            harness, hptw_req, match_refill, None
        )
        h_consume_resp = _snap_response(h_consume)
        non_hptw_req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
            is_hptw_req=False,
            hptw_id=0,
        )
        await harness.reset()
        n_first, n_second, n_consume = await _blocked_three_beats(
            harness, non_hptw_req, match_refill, None
        )
        n_consume_resp = _snap_response(n_consume)
        key = f"s{idx}"
        expected[key] = {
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
        }
        actual[key] = {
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
        }
    ut_check("M-ROUTE-HPTW-BYPASS", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-ROUTE-REALTIME")
async def test_random_route_realtime(uca_ptwcache_env, ut_check, request):
    """Random VMID values and wait lengths update live fields, not identity."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    vmid_expected = {}
    vmid_actual = {}
    id_expected = {}
    id_actual = {}
    count_expected = {}
    count_actual = {}
    for idx in range(3):
        await harness.reset()
        vmid_a = rng.randrange(1 << 14)
        vmid_b = (vmid_a + rng.randrange(1, 1 << 14)) & 0x3FFF
        asid = rng.randrange(1 << 16)
        context_a = Context(satp_asid=asid, hgatp_vmid=vmid_a)
        context_b = Context(satp_asid=asid, hgatp_vmid=vmid_b)
        vpn = rng.randrange(1 << 38)
        req = Request(
            vpn=vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
            is_hptw_req=True,
            hptw_id=rng.randrange(1, 8),
        )
        harness.set_context(context_a)
        await harness.step()
        resp_a, _, _, _ = await harness.transact(req)

        await harness.reset()
        harness.set_context(context_a)
        await harness.step()
        await harness.accept_request(req, resp_ready=0)
        await harness.step(resp_ready=0)
        await harness.step(resp_ready=0)
        wait_valid = []
        wait_ids = []
        for _ in range(rng.randint(2, 4)):
            snap = await harness.step(context=context_b, resp_ready=0)
            wait_valid.append(snap["resp_valid"])
            wait_ids.append(
                _response_identity(_snap_response(snap))
                if snap["resp_valid"]
                else None
            )
        consume_snap = await harness.step(context=context_b, resp_ready=1)
        resp_b = _snap_response(consume_snap)
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        key = f"s{idx}"
        vmid_expected[key] = {
            "before_context_change": {
                "stage1_entry_0_vmid": vmid_a & 0x3FFF,
                "toHptw_resp_entry_vmid": vmid_a & 0x3FFF,
            },
            "after_context_change": {
                "stage1_entry_0_vmid": vmid_b & 0x3FFF,
                "toHptw_resp_entry_vmid": vmid_b & 0x3FFF,
            },
        }
        vmid_actual[key] = {
            "before_context_change": {
                "stage1_entry_0_vmid": resp_a.stage1_entry[0]["vmid"],
                "toHptw_resp_entry_vmid": resp_a.toHptw_resp_entry_vmid,
            },
            "after_context_change": {
                "stage1_entry_0_vmid": resp_b.stage1_entry[0]["vmid"],
                "toHptw_resp_entry_vmid": resp_b.toHptw_resp_entry_vmid,
            },
        }
        id_expected[key] = {
            "wait_valid": [1] * len(wait_valid),
            "wait_identities": [_identity(req)] * len(wait_valid),
            "consumed_identity": _identity(req),
        }
        id_actual[key] = {
            "wait_valid": wait_valid,
            "wait_identities": wait_ids,
            "consumed_identity": _response_identity(resp_b),
        }
        count_expected[key] = {
            "responses_before_context_change": 1,
            "responses_after_context_change": 1,
            "extra_responses": 0,
        }
        count_actual[key] = {
            "responses_before_context_change": 1 if resp_a is not None else 0,
            "responses_after_context_change": 1 if resp_b is not None else 0,
            "extra_responses": len(extra),
        }
    ut_check(
        "M-ROUTE-REALTIME-VMID", expected=vmid_expected, actual=vmid_actual
    )
    ut_check(
        "M-ROUTE-IDENTITY-HOLD", expected=id_expected, actual=id_actual
    )
    ut_check(
        "M-ROUTE-PROMPT-NOEXTRA",
        expected=count_expected,
        actual=count_actual,
    )


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-ROUTE-CANCELED-FIELDS")
async def test_random_route_canceled_fields(uca_ptwcache_env, ut_check, request):
    """Random canceled hit slots never leak old hit fields into new misses."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    expected = {}
    actual = {}
    for idx in range(3):
        await harness.reset()
        vpn_hit = rng.randrange(1 << 38)
        vpn_new = rng.randrange(1 << 38)
        while vpn_new == vpn_hit:
            vpn_new = rng.randrange(1 << 38)
        pte = make_leaf_pte(ppn=rng.randrange(1 << 36))
        await _refill_l0_row(harness, vpn_hit, [pte] * 8, pte)
        old_req = Request(
            vpn=vpn_hit,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
            hptw_id=rng.randrange(8),
        )
        await harness.accept_request(old_req, resp_ready=0)
        second_req = Request(
            vpn=vpn_new,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
            hptw_id=rng.randrange(8),
        )
        second_accept = await harness.step(req=second_req, resp_ready=0)
        wait_snaps = []
        for _ in range(rng.randint(2, 4)):
            wait_snaps.append(await harness.step(resp_ready=0))
        old_hit_snap = next(
            (snap for snap in wait_snaps if snap["resp_valid"]),
            wait_snaps[-1],
        )
        old_hit_resp = _snap_response(old_hit_snap)
        flush_kind = rng.choice(
            (
                "satp_changed",
                "vsatp_changed",
                "hgatp_changed",
                "priv_virt_changed",
            )
        )
        await harness.step(
            context=Context(**{flush_kind: True}), resp_ready=0
        )
        post_flush = await harness.observe_no_response(cycles=3, resp_ready=1)
        new_req = Request(
            vpn=vpn_new,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
            hptw_id=rng.randrange(8),
        )
        new_resp, _, _, _ = await harness.transact(new_req)
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        key = f"s{idx}"
        expected[key] = {
            "second_request_accepted": 1,
            "old_blocked_valid": 1,
            "old_blocked_hit": 1,
            "old_responses_after_cancel": 0,
            "new_response": expected_miss(new_req),
            "new_extra_responses": 0,
        }
        actual[key] = {
            "second_request_accepted": second_accept["req_ready"],
            "old_blocked_valid": old_hit_snap["resp_valid"],
            "old_blocked_hit": old_hit_resp.hit,
            "old_responses_after_cancel": len(post_flush),
            "new_response": response_subset(
                new_resp, include_entry=False
            ),
            "new_extra_responses": len(extra),
        }
    ut_check("M-ROUTE-CANCELED-NOHIT", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-PERF-WAIT")
async def test_random_perf_wait(uca_ptwcache_env, ut_check, request):
    """Random wait sequences preserve two-cycle alignment on perf channels 6/7."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    q_expected = {}
    q_actual = {}
    r_expected = {}
    r_actual = {}
    idle_expected = {}
    idle_actual = {}
    align_expected = {}
    align_actual = {}
    for sample in range(2):
        await harness.reset()
        snaps = [await harness.step(resp_ready=1), await harness.step(resp_ready=1)]
        req = _random_request(rng)
        snaps.append(
            await harness.step(
                req=req, refill=Refill(level="empty"), resp_ready=1
            )
        )
        snaps.append(
            await harness.step(
                req=req, refill=Refill(level="empty"), resp_ready=1
            )
        )
        snaps.append(await harness.step(req=req, resp_ready=1))
        for _ in range(10):
            snap = await harness.step(resp_ready=0)
            snaps.append(snap)
            if snap["resp_valid"]:
                break
        for _ in range(rng.randint(1, 3)):
            snaps.append(await harness.step(resp_ready=0))
        for _ in range(rng.randint(3, 6)):
            resp_ready = rng.randrange(2)
            refill = Refill(level="empty") if rng.randrange(2) else None
            snaps.append(
                await harness.step(refill=refill, resp_ready=resp_ready)
            )
        for _ in range(4):
            snaps.append(await harness.step(resp_ready=1))
        snaps.append(await harness.step(resp_ready=0))
        snaps.append(await harness.step(resp_ready=1))
        snaps.append(await harness.step(resp_ready=1))
        expected, actual, _ = _perf_maps(snaps)
        key = f"s{sample}"
        q_expected[key] = _channel_sequence(expected, 6)
        q_actual[key] = _channel_sequence(actual, 6)
        r_expected[key] = _channel_sequence(expected, 7)
        r_actual[key] = _channel_sequence(actual, 7)
        align_expected[key] = {
            cycle: [expected[cycle][idx] for idx in range(8)]
            for cycle in sorted(expected)
        }
        align_actual[key] = {
            cycle: [actual[cycle][idx] for idx in range(8)]
            for cycle in sorted(actual)
        }
        idle_entries = []
        for cycle in range(0, len(snaps) - 2):
            snap = snaps[cycle]
            if (
                snap["req_in"]["io_req_valid"] == 0
                and snap["resp_valid"] == 0
                and snap["resp_ready_in"]["io_resp_ready"] == 0
            ):
                target = cycle + 2
                idle_entries.append(
                    {
                        "event_cycle": cycle,
                        "observed_cycle": target,
                        "perf6": snaps[target]["perf"][6],
                        "perf7": snaps[target]["perf"][7],
                    }
                )
        idle_expected[key] = [
            {
                "event_cycle": entry["event_cycle"],
                "observed_cycle": entry["observed_cycle"],
                "perf6": 0,
                "perf7": 0,
            }
            for entry in idle_entries
        ]
        idle_actual[key] = idle_entries
    ut_check("M-PERF-QWAIT", expected=q_expected, actual=q_actual)
    ut_check("M-PERF-RWAIT", expected=r_expected, actual=r_actual)
    ut_check(
        "M-PERF-IDLE-NOWAIT",
        expected=idle_expected,
        actual=idle_actual,
    )
    ut_check(
        "M-PERF-TWO-CYCLE-ALIGN",
        expected=align_expected,
        actual=align_actual,
    )


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-HPTW-PPN-XCHECK")
async def test_random_hptw_ppn_xcheck(uca_ptwcache_env, ut_check, request):
    """Random HPTW middle hits cross-check PPN low 36 bits and record high 2."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    mask36 = (1 << 36) - 1
    expected = {}
    actual = {}
    for idx in range(4):
        level_id = 2 if idx % 2 == 0 else 3
        await harness.reset()
        ppn = (rng.randrange(4) << 36) | rng.randrange(1 << 36)
        vpn = rng.randrange(1 << 38)
        pte = make_middle_pte(ppn=ppn)
        await harness.step(
            refill=make_refill(
                vpn, pte, level=f"l{level_id}", source=0, s2xlate=3
            ),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        req = Request(
            vpn=vpn,
            s2xlate=3,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
            is_hptw_req=True,
            hptw_id=rng.randrange(1, 8),
        )
        resp, _, _, _ = await harness.transact(req)
        reconstructed = _ppn_from_response(resp)
        key = f"l{level_id}_{idx}"
        expected[key] = {
            "hit": 0,
            "stage1Hit": 0,
            "normal_l1Hit": 0,
            "normal_l2Hit": 0,
            "normal_l3Hit": 0,
            "toHptw_l1Hit": 1 if level_id == 1 else 0,
            "toHptw_l2Hit": 1 if level_id == 2 else 0,
            "toHptw_l3Hit": 1 if level_id == 3 else 0,
            "toHptw_id": req.hptw_id,
            "toHptw_resp_gpf": 0,
            "toHptw_resp_entry_tag": vpn,
            "toHptw_ppn": ppn & mask36,
            "reconstructed_low36": ppn & mask36,
            "reconstructed_high2": (ppn >> 36) & 0x3,
            "toHptw_ppn_width": 36,
            "stage1_entry_level": level_id,
        }
        actual[key] = {
            "hit": resp.hit,
            "stage1Hit": resp.toFsm_stage1Hit,
            "normal_l1Hit": resp.toFsm_l1Hit,
            "normal_l2Hit": resp.toFsm_l2Hit,
            "normal_l3Hit": resp.toFsm_l3Hit,
            "toHptw_l1Hit": resp.toHptw_l1Hit,
            "toHptw_l2Hit": resp.toHptw_l2Hit,
            "toHptw_l3Hit": resp.toHptw_l3Hit,
            "toHptw_id": resp.toHptw_id,
            "toHptw_resp_gpf": resp.toHptw_resp_gpf,
            "toHptw_resp_entry_tag": resp.toHptw_resp_entry_tag,
            "toHptw_ppn": resp.toHptw_ppn,
            "reconstructed_low36": reconstructed & mask36,
            "reconstructed_high2": (reconstructed >> 36) & 0x3,
            "toHptw_ppn_width": resp.sampled_width("io_resp_bits_toHptw_ppn"),
            "stage1_entry_level": resp.stage1_entry[0]["level"],
        }
    ut_check("M-HPTW-PPN-LOW36", expected=expected, actual=actual)


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-RESET")
async def test_random_clear_reset(uca_ptwcache_env, ut_check, request):
    """Random reset depths and identities drop in-flight work and old hits."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    drop_expected = {}
    drop_actual = {}
    qready_expected = {}
    qready_actual = {}
    valid_expected = {}
    valid_actual = {}
    release_expected = {}
    release_actual = {}
    for idx, depth in enumerate((1, 3, rng.randint(1, 3))):
        key = f"depth{depth}_{idx}"
        await harness.reset()
        old_vpn = rng.randrange(1 << 38)
        new_vpn = rng.randrange(1 << 38)
        while new_vpn == old_vpn:
            new_vpn = rng.randrange(1 << 38)
        pte = make_leaf_pte(ppn=rng.randrange(1 << 36))
        await harness.step(
            refill=make_refill(old_vpn, pte, level="l0"),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        old_before, _, _, _ = await harness.transact(
            Request(vpn=old_vpn, s2xlate=0, source=0)
        )
        depth_reqs = [
            Request(
                vpn=rng.randrange(1 << 38),
                s2xlate=0,
                source=rng.randrange(4),
                is_first=bool(rng.randrange(2)),
                hptw_id=rng.randrange(8),
            )
            for _ in range(depth)
        ]
        for req in depth_reqs:
            await harness.accept_request(req, resp_ready=0)
        pre_valid = await harness.wait_response_valid(resp_ready=0, timeout=10)
        assert_snap = await harness.drive(reset=1, resp_ready=0)
        await harness.rise()
        release_snap = await harness.drive(reset=0, resp_ready=1)
        await harness.rise()
        extra_after = await harness.observe_no_response(cycles=3, resp_ready=1)
        new_req = Request(
            vpn=new_vpn,
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
            hptw_id=rng.randrange(8),
        )
        new_resp, acc, cons, _ = await harness.transact(new_req)
        extra_new = await harness.observe_no_response(cycles=2, resp_ready=1)
        old_after, _, _, _ = await harness.transact(
            Request(vpn=old_vpn, s2xlate=0, source=0)
        )
        drop_expected[key] = {
            "pre_reset_valid": 1,
            "post_assert_valid": 0,
            "extra_responses_after": 0,
        }
        drop_actual[key] = {
            "pre_reset_valid": pre_valid["resp_valid"],
            "post_assert_valid": assert_snap["resp_valid"],
            "extra_responses_after": len(extra_after) + len(extra_new),
        }
        qready_expected[key] = 1
        qready_actual[key] = assert_snap["req_ready"]
        valid_expected[key] = {
            "hit_before_reset": 1,
            "hit_after_reset": 0,
        }
        valid_actual[key] = {
            "hit_before_reset": old_before.hit,
            "hit_after_reset": old_after.hit,
        }
        release_expected[key] = {
            "latency": 3,
            "identity": _identity(new_req),
            "hit": 0,
        }
        release_actual[key] = {
            "latency": cons - acc,
            "identity": _response_identity(new_resp),
            "hit": new_resp.hit,
        }
    ut_check(
        "M-CLEAR-RESET-DROP", expected=drop_expected, actual=drop_actual
    )
    ut_check(
        "M-CLEAR-RESET-QREADY",
        expected=qready_expected,
        actual=qready_actual,
    )
    ut_check(
        "M-CLEAR-RESET-VALIDVEC",
        expected=valid_expected,
        actual=valid_actual,
    )
    ut_check(
        "M-CLEAR-RESET-RELEASE",
        expected=release_expected,
        actual=release_actual,
    )


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-FENCE")
async def test_random_clear_fence(uca_ptwcache_env, ut_check, request):
    """Random fence operands and depths cancel in-flight queries at the edge."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    cancel_expected = {}
    cancel_actual = {}
    edge_expected = {}
    edge_actual = {}
    reuse_expected = {}
    reuse_actual = {}
    for idx, depth in enumerate((1, 3, rng.randint(1, 3))):
        key = f"depth{depth}_{idx}"
        sfence = Sfence(
            dup0_valid=True,
            dup0_rs1=bool(rng.randrange(2)),
            dup0_rs2=bool(rng.randrange(2)),
            dup0_addr=rng.randrange(1 << 50),
            dup0_id=rng.randrange(1 << 16),
            dup0_hv=bool(rng.randrange(2)),
            dup0_hg=bool(rng.randrange(2)),
        )
        await harness.reset()
        requests = [
            Request(
                vpn=rng.randrange(1 << 38),
                s2xlate=0,
                source=rng.randrange(4),
                is_first=bool(rng.randrange(2)),
                hptw_id=rng.randrange(8),
            )
            for _ in range(depth)
        ]
        for req in requests:
            await harness.accept_request(req, resp_ready=0)
        await harness.wait_response_valid(resp_ready=0, timeout=10)
        flush_snap = await harness.step(sfence=sfence, resp_ready=0)
        post_snap = await harness.step(resp_ready=1)
        extra = await harness.observe_no_response(cycles=3, resp_ready=1)
        new_req = Request(
            vpn=rng.randrange(1 << 38),
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
            hptw_id=rng.randrange(8),
        )
        new_resp, acc, cons, _ = await harness.transact(new_req)
        new_extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        cancel_expected[key] = {
            "pre_flush_valid": 1,
            "post_flush_valid": 0,
            "extra_responses": 0,
        }
        cancel_actual[key] = {
            "pre_flush_valid": flush_snap["resp_valid"],
            "post_flush_valid": post_snap["resp_valid"],
            "extra_responses": len(extra),
        }
        edge_expected[key] = {"pre_flush_valid": 1}
        edge_actual[key] = {"pre_flush_valid": flush_snap["resp_valid"]}
        reuse_expected[key] = {
            "latency": 3,
            "identity": _identity(new_req),
            "hit": 0,
            "extra_responses": 0,
        }
        reuse_actual[key] = {
            "latency": cons - acc,
            "identity": _response_identity(new_resp),
            "hit": new_resp.hit,
            "extra_responses": len(new_extra),
        }
    ut_check(
        "M-CLEAR-FENCE-CANCEL",
        expected=cancel_expected,
        actual=cancel_actual,
    )
    ut_check(
        "M-CLEAR-FENCE-RVALID-EDGE",
        expected=edge_expected,
        actual=edge_actual,
    )
    ut_check(
        "M-CLEAR-FENCE-REUSE",
        expected=reuse_expected,
        actual=reuse_actual,
    )


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-ROOT")
async def test_random_clear_root(uca_ptwcache_env, ut_check, request):
    """Random root/virtualization indicators cancel in-flight queries."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    indicators = (
        ("satp_changed", Context(satp_changed=True), None),
        ("vsatp_changed", Context(vsatp_changed=True), None),
        ("hgatp_changed", Context(hgatp_changed=True), None),
        ("priv_virtChanged", Context(priv_virt_changed=True), None),
        (
            "priv_fenceVirt",
            Context(priv_fence_virt=True),
            Sfence(dup0_valid=True),
        ),
    )
    cancel_expected = {}
    cancel_actual = {}
    nochange_expected = {}
    nochange_actual = {}
    for idx in range(3):
        name, context, sfence = rng.choice(indicators)
        depth = rng.randint(1, 3)
        key = f"{name}_d{depth}_{idx}"
        await harness.reset()
        requests = [
            Request(
                vpn=rng.randrange(1 << 38),
                s2xlate=0,
                source=rng.randrange(4),
                is_first=bool(rng.randrange(2)),
                hptw_id=rng.randrange(8),
            )
            for _ in range(depth)
        ]
        for req in requests:
            await harness.accept_request(req, resp_ready=0)
        await harness.wait_response_valid(resp_ready=0, timeout=10)
        flush_snap = await harness.step(
            context=context, sfence=sfence, resp_ready=0
        )
        post_snap = await harness.step(resp_ready=1)
        extra = await harness.observe_no_response(cycles=3, resp_ready=1)
        new_req = Request(
            vpn=rng.randrange(1 << 38),
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
            hptw_id=rng.randrange(8),
        )
        new_resp, acc, cons, _ = await harness.transact(new_req)
        new_extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        cancel_expected[key] = {
            "pre_flush_valid": 1,
            "post_flush_valid": 0,
            "extra_responses": 0,
            "new_item": {
                "latency": 3,
                "identity": _identity(new_req),
                "hit": 0,
            },
        }
        cancel_actual[key] = {
            "pre_flush_valid": flush_snap["resp_valid"],
            "post_flush_valid": post_snap["resp_valid"],
            "extra_responses": len(extra) + len(new_extra),
            "new_item": {
                "latency": cons - acc,
                "identity": _response_identity(new_resp),
                "hit": new_resp.hit,
            },
        }

        nochange_req = Request(
            vpn=rng.randrange(1 << 38),
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
            hptw_id=rng.randrange(8),
        )
        await harness.reset()
        await harness.accept_request(nochange_req, resp_ready=0)
        await harness.wait_response_valid(resp_ready=0, timeout=10)
        hold_snap = await harness.step(resp_ready=0)
        consume_snap = await harness.step(resp_ready=1)
        reply = (
            _snap_response(consume_snap)
            if consume_snap["resp_valid"]
            else None
        )
        nochange_extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        nkey = f"nochange_{idx}"
        nochange_expected[nkey] = {
            "valid_held": 1,
            "returned_count": 1,
            "identity": _identity(nochange_req),
            "hit": 0,
            "extra_responses": 0,
        }
        nochange_actual[nkey] = {
            "valid_held": hold_snap["resp_valid"],
            "returned_count": 1 if reply is not None else 0,
            "identity": _response_identity(reply) if reply is not None else None,
            "hit": reply.hit if reply is not None else None,
            "extra_responses": len(nochange_extra),
        }
    ut_check(
        "M-CLEAR-ROOT-CANCEL",
        expected=cancel_expected,
        actual=cancel_actual,
    )
    ut_check(
        "M-CLEAR-NOCHANGE-NOTTRIGGER",
        expected=nochange_expected,
        actual=nochange_actual,
    )


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-REPLICA12")
async def test_random_clear_replica12(uca_ptwcache_env, ut_check, request):
    """Random replica-one/two changes and context changes keep in-flight/array."""
    env = uca_ptwcache_env
    rng = random.Random(_seed(request))
    harness = PtwCacheCycleEnv(env)
    replica_expected = {}
    replica_actual = {}
    context_expected = {}
    context_actual = {}
    for idx in range(2):
        await harness.reset()
        sfence = (
            Sfence(dup1_valid=True, dup1_id=rng.randrange(1 << 16))
            if idx == 0
            else Sfence(dup2_valid=True, dup2_id=rng.randrange(1 << 16))
        )
        req = Request(
            vpn=rng.randrange(1 << 38),
            s2xlate=0,
            source=rng.randrange(4),
            is_first=bool(rng.randrange(2)),
            hptw_id=rng.randrange(8),
        )
        await harness.accept_request(req, resp_ready=0)
        valid_snap = await harness.wait_response_valid(resp_ready=0, timeout=10)
        flush_snap = await harness.step(sfence=sfence, resp_ready=0)
        consume_snap = await harness.step(resp_ready=1)
        reply = (
            _snap_response(consume_snap)
            if consume_snap["resp_valid"]
            else None
        )
        extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        key = f"replica{idx + 1}"
        replica_expected[key] = {
            "pre_change_valid": 1,
            "during_change_valid": 1,
            "returned_count": 1,
            "identity": _identity(req),
            "extra_responses": 0,
        }
        replica_actual[key] = {
            "pre_change_valid": valid_snap["resp_valid"],
            "during_change_valid": flush_snap["resp_valid"],
            "returned_count": 1 if reply is not None else 0,
            "identity": _response_identity(reply) if reply is not None else None,
            "extra_responses": len(extra),
        }

        await harness.reset()
        context_a = Context(
            satp_asid=rng.randrange(1 << 16),
            vsatp_asid=rng.randrange(1 << 16),
            hgatp_vmid=rng.randrange(1 << 14),
        )
        context_b = Context(
            satp_asid=context_a.satp_asid,
            vsatp_asid=(context_a.vsatp_asid + 1) & 0xFFFF,
            hgatp_vmid=context_a.hgatp_vmid,
        )
        harness.set_context(context_a)
        await harness.step()
        vpn = rng.randrange(1 << 38)
        ppn = rng.randrange(1 << 36)
        pte = make_leaf_pte(ppn=ppn)
        await harness.step(
            refill=make_refill(vpn, pte, level="l0", source=0, s2xlate=0),
            resp_ready=0,
        )
        await harness.step(resp_ready=0)
        harness.set_context(context_b)
        req_ctx = Request(vpn=vpn, s2xlate=0, source=0)
        resp_ctx, _, _, _ = await harness.transact(req_ctx)
        ctx_extra = await harness.observe_no_response(cycles=2, resp_ready=1)
        ckey = f"ctx{idx}"
        context_expected[ckey] = {
            "hit": 1,
            "ppn": ppn,
            "extra_responses": 0,
        }
        context_actual[ckey] = {
            "hit": resp_ctx.hit,
            "ppn": _ppn_from_response(resp_ctx),
            "extra_responses": len(ctx_extra),
        }
    ut_check(
        "M-CLEAR-REPLICA12-NOCANCEL",
        expected=replica_expected,
        actual=replica_actual,
    )
    ut_check(
        "M-CLEAR-REPLICA12-CTX",
        expected=context_expected,
        actual=context_actual,
    )
