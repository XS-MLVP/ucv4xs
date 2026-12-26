"""Targeted functional-coverage refinement cases (stage 15).

Each case drives legal requests through the real LoadQueueUncache transaction
API or same-cycle InputCycle, compares outputs against the independent input /
agent-ledger expected values, and settles every accepted identity within a
bounded window.  They close the remaining functional-coverage observation
points found in the current signed full without changing any scenario contract.
"""

import pytest

from checker import (
    expected_bypass_fields,
    expected_exception_fields,
    expected_uncache_req_fields,
)
from transactions import (
    InputCycle,
    ReqLanePayload,
    UncacheIdRespPayload,
    UncacheRespPayload,
)


def _next_uid(env):
    counter = getattr(env, "_refine_uid_counter", 900000)
    counter += 1
    setattr(env, "_refine_uid_counter", counter)
    return counter


def _older(a, b):
    a_flag, a_val, a_former = (
        a.bits_uop_robIdx_flag,
        a.bits_uop_robIdx_value,
        a.bits_uop_robIdx_isFormer,
    )
    b_flag, b_val, b_former = (
        b.bits_uop_robIdx_flag,
        b.bits_uop_robIdx_value,
        b.bits_uop_robIdx_isFormer,
    )
    if a_flag == b_flag and a_val == b_val:
        if a_former != b_former:
            return a_former > b_former
        return False
    return bool((a_flag ^ b_flag) ^ (a_val < b_val))


def _assert_accepted_fields(accepted, req):
    expected = expected_uncache_req_fields(req)
    for field, value in expected.items():
        assert accepted.payload[field] == value, (
            f"{field}: observed {accepted.payload[field]!r}, expected {value!r}"
        )
    assert 0 <= accepted.mid <= 15


async def _complete(env, uid, accepted, req, *, sid, data, error=0, nderr=0, lane=0, timeout=80):
    binding = await env.bind_sid(accepted.mid, sid)
    assert binding.mid == accepted.mid and binding.sid == sid
    await env.return_response(sid, data=data, error=error, nderr=nderr)
    wake = await env.await_wakeup(uid, timeout_cycles=timeout)
    assert (wake.flag, wake.value) == (
        req.bits_uop_lqIdx_flag,
        req.bits_uop_lqIdx_value,
    )
    outcome = await env.consume(uid, lane=lane, timeout_cycles=timeout)
    expected = expected_bypass_fields(req, data=data, error=error, nderr=nderr)
    assert outcome.paddr == expected["s1_paddr"]
    assert outcome.data == expected["s2_data"]
    assert outcome.nderr == expected["s2_nderr"]
    assert outcome.derr == expected["s2_derr"]
    completion = await env.complete(uid, timeout_cycles=timeout)
    assert completion.mid == accepted.mid
    return outcome


async def _finish(env, *, completed, timeout=120):
    status = await env.finish(timeout_cycles=timeout, observe_cycles=2)
    assert status["ledger"]["completed"] == completed
    assert status["ledger"]["outstanding"] == 0
    assert status["unexpected_events"] == 0
    return status


async def _offer_lanes(env, lanes, *, ready=1):
    """Register and drive requests on explicit lanes {lane: req} in one cycle."""
    uids = {}
    for lane, req in lanes.items():
        uid = _next_uid(env)
        env.checker.register_offer(uid, lane, req, -1)
        uids[lane] = uid
    fields = {f"req_{lane}": req for lane, req in lanes.items()}
    fields["uncache_req_ready"] = ready
    snaps = list(await env.apply(InputCycle(**fields)))
    tick = snaps[0].tick if snaps else -1
    for uid in uids.values():
        env.checker.set_offered_tick(uid, tick)
    return uids, snaps


@pytest.mark.api
@pytest.mark.scenario(
    "ARB-MMIO-PERMIT",
    "BYP-RESP-FIELDS",
    "BYP-ERROR-DOMAIN",
    "IDLE-MMIO-BUSY",
    "ALLOC-COMPRESS-123",
)
async def test_refine_mmio_lane2_zero_data_consume(env):
    """MMIO request on lane 2 with a zero-data clean response consume."""
    await env.reset()
    env.set_rob_pending(flag=0, value=0x80, is_former=0)
    req = env.minimal_request(
        rob_idx_value=0x10,
        lq_idx_value=0x40,
        paddr=0x4000,
        mmio=True,
        nc=False,
    )
    ticket = await env.offer_request(req, lane=2)
    assert ticket.lane == 2
    accepted = await env.accept_request(ticket.uid, timeout_cycles=80)
    _assert_accepted_fields(accepted, req)
    assert accepted.payload["bits_nc"] == 0
    assert accepted.payload["bits_memBackTypeMM"] == 1
    outcome = await _complete(
        env, ticket.uid, accepted, req, sid=1, data=0, error=0, nderr=0, lane=2
    )
    assert outcome.data == 0
    assert outcome.nderr == 0 and outcome.derr == 0
    await _finish(env, completed=1)


@pytest.mark.api
@pytest.mark.scenario("SORT-SPARSE", "SORT-LANE-PERM")
async def test_refine_sparse_lane_masks_and_permutation(env):
    """All 8 lane-valid masks including lane1-only and lanes0+2 sparse beats."""
    await env.reset()
    cases = [
        {},
        {1: (0x10, 0x2100)},
        {0: (0x18, 0x3000)},
        {2: (0x28, 0x3200)},
        {0: (0x38, 0x3300), 1: (0x30, 0x3100)},
        {1: (0x48, 0x4100), 2: (0x40, 0x4200)},
        {0: (0x50, 0x5000), 2: (0x60, 0x5200)},
        {0: (0x70, 0x7000), 1: (0x90, 0x7100), 2: (0x80, 0x7200)},
    ]
    completed = 0
    seq = 0
    for case in cases:
        if not case:
            snaps = list(await env.advance(uncache_req_ready=1))
            for snap in snaps:
                plain = snap.as_dict()
                assert plain["uncache_req"]["valid"] == 0
            continue
        reqs = {}
        for lane, (rob, paddr) in case.items():
            seq += 1
            reqs[lane] = env.minimal_request(
                rob_idx_value=rob,
                lq_idx_value=(0x10 + seq) & 0x7F,
                paddr=paddr,
                nc=True,
            )
        uids, _ = await _offer_lanes(env, reqs, ready=0)
        await env.advance(uncache_req_ready=0, cycles=2)
        ordered_lanes = list(case)
        # Independent age order (smaller rob value is older for same flag/former).
        for i in range(len(ordered_lanes)):
            for j in range(i + 1, len(ordered_lanes)):
                a, b = ordered_lanes[i], ordered_lanes[j]
                if _older(reqs[b], reqs[a]):
                    ordered_lanes[i], ordered_lanes[j] = ordered_lanes[j], ordered_lanes[i]
        observed = []
        for _ in range(80):
            snaps = await env.advance(uncache_req_ready=1)
            plain = snaps[-1].as_dict()
            ur = plain.get("uncache_req")
            if (
                isinstance(ur, dict)
                and ur.get("valid") == 1
                and plain.get("uncache_req_ready") == 1
            ):
                observed.append((ur["bits_robIdx_value"], ur["bits_addr"]))
            if all(
                env.checker.requests[uid].state
                in ("accepted", "responded", "consumed", "completed")
                for uid in uids.values()
            ):
                break
        expected = [
            (reqs[lane].bits_uop_robIdx_value, reqs[lane].bits_paddr)
            for lane in ordered_lanes
        ]
        assert sorted(observed) == sorted(expected), (
            f"accepted identity set mismatch: {observed} != {expected}"
        )
        assert len(set(observed)) == len(expected)
        accepted = {}
        for lane in ordered_lanes:
            uid = uids[lane]
            acc = await env.accept_request(uid, timeout_cycles=80)
            _assert_accepted_fields(acc, reqs[lane])
            accepted[lane] = acc
        for index, lane in enumerate(ordered_lanes):
            await _complete(
                env,
                uids[lane],
                accepted[lane],
                reqs[lane],
                sid=index,
                data=0x1000 + index,
                lane=index % 3,
            )
            completed += 1
    await _finish(env, completed=completed)


@pytest.mark.api
@pytest.mark.scenario("RB-OLDEST-IDENTITY")
async def test_refine_rollback_rob_is_former_high(env):
    """Full-pool rejection of a request with robIdx_isFormer=1 emits rollback."""
    await env.reset()
    state = {"n": 1}
    active = []

    async def offer_accept_batch(count):
        reqs = []
        for _ in range(count):
            n = state["n"]
            state["n"] += 1
            reqs.append(
                env.minimal_request(
                    rob_idx_value=(2 * n) & 0xFF,
                    lq_idx_value=(5 * n + 1) & 0x7F,
                    paddr=0x10000 + 0x40 * n,
                    nc=True,
                    ftq_ptr_value=n & 0x3F,
                    ftq_offset=(n + 1) & 0x1F,
                    is_rvc=n & 1,
                )
            )
        tickets = await env.offer_requests(reqs, start_lane=0, uncache_req_ready=1)
        for ticket in tickets:
            acc = await env.accept_request(ticket.uid, timeout_cycles=120)
            _assert_accepted_fields(acc, ticket.request)
            active.append((ticket, acc))
            if len(active) >= 16:
                break

    while len(active) < 16:
        await offer_accept_batch(min(3, 16 - len(active)))
    assert len(active) == 16
    await env.advance(uncache_req_ready=0, cycles=2)

    rejected_req = env.minimal_request(
        rob_idx_value=0x60,
        rob_idx_flag=0,
        rob_idx_is_former=1,
        lq_idx_value=0x77,
        paddr=0x7000,
        nc=True,
        ftq_ptr_value=0x2A,
        ftq_offset=0x15,
        is_rvc=1,
    )
    ticket = await env.offer_request(rejected_req, uncache_req_ready=0)
    snaps = []
    for _ in range(8):
        snaps.extend(await env.advance(uncache_req_ready=0))
    rollbacks = [
        (snap.tick, snap.as_dict()["rollback"])
        for snap in snaps
        if snap.as_dict().get("rollback", {}).get("valid") == 1
    ]
    assert len(rollbacks) == 1, f"expected one rollback, got {rollbacks}"
    payload = rollbacks[0][1]
    assert payload["bits_robIdx_isFormer"] == 1
    assert payload["bits_robIdx_value"] == rejected_req.bits_uop_robIdx_value
    assert payload["bits_ftqIdx_value"] == rejected_req.bits_uop_ftqPtr_value
    assert payload["bits_ftqOffset"] == rejected_req.bits_uop_ftqOffset
    assert payload["bits_isRVC"] == rejected_req.bits_uop_isRVC
    for snap in snaps:
        ur = snap.as_dict().get("uncache_req")
        if isinstance(ur, dict) and ur.get("valid") == 1:
            assert ur["bits_robIdx_value"] != rejected_req.bits_uop_robIdx_value
    life = env.checker.requests[ticket.uid]
    assert life.state == "offered"
    env.checker.ledger.cancel(ticket.uid)
    life.state = "cancelled"
    life.cancelled_tick = snaps[-1].tick

    for index, (ticket, acc) in enumerate(active):
        await _complete(
            env,
            ticket.uid,
            acc,
            ticket.request,
            sid=index % 16,
            data=0x5000 + index,
            lane=index % 3,
            timeout=120,
        )
    await _finish(env, completed=16)


@pytest.mark.api
@pytest.mark.scenario("ID-MID-OOR", "ID-RESP-UNMATCHED")
async def test_refine_mid_boundaries_and_unmatched_sid(env):
    """Out-of-range mid 16/17/127 no-misroute and idle unmatched sid response."""
    await env.reset()
    # Idle response with a sid that is bound to no entry and no accepted entry
    # is waiting for idResp: unmatched_sid observation, no write-back/side effect.
    await env.apply(
        InputCycle(
            uncache_resp=UncacheRespPayload(
                valid=1,
                bits_data=0xDEAD_BEEF_0000_0001,
                bits_id=12,
                bits_error=1,
                bits_nderr=1,
            )
        )
    )
    assert len(env.checker.agent.unmatched_responses) == 1
    assert env.checker.agent.unmatched_responses[0][0] == 12
    for snap in (env.last_snapshot,):
        plain = snap.as_dict()
        assert plain["uncache_req"]["valid"] == 0
        assert plain["mmio_wakeup"]["valid"] == 0
        assert plain["nc_wakeup"]["valid"] == 0
        assert plain["exception_info"]["valid"] == 0
        assert plain["rollback"]["valid"] == 0

    req = env.minimal_request(
        rob_idx_value=0x0D, lq_idx_value=0x45, paddr=0x7400, nc=True
    )
    ticket = await env.offer_request(req)
    accepted = await env.accept_request(ticket.uid, timeout_cycles=40)
    _assert_accepted_fields(accepted, req)
    for mid in (16, 17, 127):
        await env.apply(
            InputCycle(
                uncache_id_resp=UncacheIdRespPayload(
                    valid=1, bits_mid=mid, bits_sid=(mid & 0xF)
                )
            )
        )
    assert len(env.checker.agent.ignored_out_of_range) == 3
    assert [item[0] for item in env.checker.agent.ignored_out_of_range] == [16, 17, 127]
    assert env.checker.agent.binding_for_mid(accepted.mid) is None
    assert env.checker.agent.active_bindings() == ()
    assert env.checker.requests[ticket.uid].bound_tick is None

    data = 0x2222_3333_4444_5555
    outcome = await _complete(
        env, ticket.uid, accepted, req, sid=3, data=data, error=0, nderr=0, lane=0
    )
    assert outcome.data == data | (data << 64)
    assert outcome.nderr == 0 and outcome.derr == 0
    await _finish(env, completed=1)
