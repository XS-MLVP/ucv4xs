"""Real-DUT basic transaction API functional cases (stage 12).

Each case drives the real LoadQueueUncache through the stable transaction API
(offer -> accept -> idResp bind -> resp -> wakeup -> bypass consume ->
exceptionInfo complete -> finish), checks the independent expected values from
the input request and external agent ledger, and settles every offered identity
within a bounded window.  No test touches raw physical pins or generates
expected values from DUT state.
"""

import pytest

from checker import (
    expected_bypass_fields,
    expected_exception_fields,
    expected_uncache_req_fields,
)
from transactions import (
    BypassS0ReqPayload,
    InputCycle,
    RedirectPayload,
    ReqLanePayload,
    UncacheIdRespPayload,
    UncacheRespPayload,
)


def _assert_accepted_fields(accepted, req):
    expected = expected_uncache_req_fields(req)
    for field, value in expected.items():
        assert accepted.payload[field] == value, (
            f"{field}: observed {accepted.payload[field]!r}, expected {value!r}"
        )
    assert 0 <= accepted.mid <= 15, f"mid {accepted.mid} outside legal 0..15"


def _assert_bypass(outcome, req, *, data, error=0, nderr=0):
    expected = expected_bypass_fields(req, data=data, error=error, nderr=nderr)
    assert outcome.paddr == expected["s1_paddr"]
    assert outcome.data == expected["s2_data"]
    assert outcome.nderr == expected["s2_nderr"]
    assert outcome.derr == expected["s2_derr"]
    assert outcome.s1_tick is not None and outcome.s2_tick is not None
    assert outcome.s1_tick <= outcome.s2_tick


def _assert_outputs_idle(plain):
    assert plain["uncache_req"]["valid"] == 0
    assert plain["mmio_wakeup"]["valid"] == 0
    assert plain["nc_wakeup"]["valid"] == 0
    for lane in range(3):
        assert plain[f"bypass_{lane}_s1resp"]["valid"] == 0
        assert plain[f"bypass_{lane}_s2resp"]["valid"] == 0
    assert plain["rollback"]["valid"] == 0
    assert plain["exception_info"]["valid"] == 0
    assert plain["mmio_busy"] == 0


def _exception_event(env, uid):
    for event in env.checker.events:
        if event.get("kind") == "exception_info" and event.get("uid") == uid:
            return event
    return None


async def _finish_accepted(
    env,
    uid,
    accepted,
    req,
    *,
    sid,
    data,
    error=0,
    nderr=0,
    lane=0,
    timeout=30,
):
    binding = await env.bind_sid(accepted.mid, sid)
    assert binding.mid == accepted.mid and binding.sid == sid
    await env.return_response(sid, data=data, error=error, nderr=nderr)
    wakeup = await env.await_wakeup(uid, timeout_cycles=timeout)
    expected_kind = "mmio" if req.bits_mmio else "nc"
    assert wakeup.kind == expected_kind
    assert (wakeup.flag, wakeup.value) == (
        req.bits_uop_lqIdx_flag,
        req.bits_uop_lqIdx_value,
    )
    outcome = await env.consume(uid, lane=lane, timeout_cycles=timeout)
    _assert_bypass(outcome, req, data=data, error=error, nderr=nderr)
    completion = await env.complete(uid, timeout_cycles=timeout)
    assert completion.mid == accepted.mid
    return outcome, completion


async def _roundtrip(
    env,
    req,
    *,
    sid,
    data,
    error=0,
    nderr=0,
    lane=0,
    timeout=30,
    check_mmio_busy=None,
):
    offered = await env.offer_request(req)
    assert offered.lane == 0
    accepted = await env.accept_request(offered.uid, timeout_cycles=timeout)
    _assert_accepted_fields(accepted, req)
    if check_mmio_busy is not None:
        await env.advance(uncache_req_ready=0)
        assert env.last_snapshot.as_dict()["mmio_busy"] == check_mmio_busy
    outcome, completion = await _finish_accepted(
        env,
        offered.uid,
        accepted,
        req,
        sid=sid,
        data=data,
        error=error,
        nderr=nderr,
        lane=lane,
        timeout=timeout,
    )
    return offered, accepted, outcome, completion


async def _finish(env, *, expected_completed, timeout=30):
    status = await env.finish(timeout_cycles=timeout, observe_cycles=2)
    assert status["ledger"]["completed"] == expected_completed
    assert status["ledger"]["outstanding"] == 0
    assert status["unexpected_events"] == 0
    _assert_outputs_idle(env.last_snapshot.as_dict())
    return status


@pytest.mark.api
@pytest.mark.scenario(
    "ARB-REQ-FIELDS",
    "ID-MID-ROUTE",
    "BYP-RESP-FIELDS",
    "EXC-META",
    "EXC-VECTOR-10BITS",
    "IDLE-MMIO-BUSY",
)
async def test_basic_api_nc_full_roundtrip_with_metadata(env):
    await env.reset()
    req = env.minimal_request(
        rob_idx_value=0x0B,
        rob_idx_flag=1,
        rob_idx_is_former=1,
        lq_idx_value=0x51,
        lq_idx_flag=1,
        paddr=0x1234,
        vaddr=0x0000_0000_0000_1234,
        fullva=0x0000_0001_0000_1234,
        gpaddr=0x0000_0002_0000_0040,
        nc=True,
        is_hyper=1,
        is_for_vsnonleaf_pte=1,
    )
    data = 0x0123_4567_89AB_CDEF
    offered, accepted, outcome, completion = await _roundtrip(
        env,
        req,
        sid=4,
        data=data,
        error=0,
        nderr=0,
        lane=0,
        check_mmio_busy=0,
    )
    assert accepted.payload["bits_nc"] == 1
    assert accepted.payload["bits_memBackTypeMM"] == 0
    assert outcome.paddr == 0x1234
    assert outcome.data == data | (data << 64)
    event = _exception_event(env, offered.uid)
    assert event is not None
    expected_exc = expected_exception_fields(req)
    for field, value in expected_exc.items():
        assert event["payload"][field] == value, (
            f"{field}: observed {event['payload'][field]!r}, expected {value!r}"
        )
    assert event["unverified_vector_bits"] == ()
    for bit in (3, 4, 5, 6, 7, 13, 15, 19, 21, 23):
        assert event["payload"][f"bits_exceptionVec_{bit}"] == 0
    assert completion.mid == accepted.mid
    await _finish(env, expected_completed=1)


@pytest.mark.api
@pytest.mark.scenario(
    "ARB-MMIO-PERMIT",
    "ARB-REQ-FIELDS",
    "ID-MID-ROUTE",
    "BYP-RESP-FIELDS",
    "IDLE-MMIO-BUSY",
    "EXC-META",
)
async def test_basic_api_mmio_full_roundtrip(env):
    await env.reset()
    env.set_rob_pending(flag=0, value=0x20, is_former=0)
    req = env.minimal_request(
        rob_idx_value=0x04,
        lq_idx_value=0x61,
        paddr=0x20000,
        mmio=True,
        vaddr=0x0000_0000_0002_0000,
        fullva=0x0000_0002_0000_0000,
        gpaddr=0x0000_0000_0000_0080,
        is_hyper=0,
        is_for_vsnonleaf_pte=1,
    )
    data = 0xDEAD_BEEF_CAFE_F00D
    offered, accepted, outcome, completion = await _roundtrip(
        env,
        req,
        sid=6,
        data=data,
        error=0,
        nderr=1,
        lane=1,
        check_mmio_busy=1,
    )
    assert accepted.payload["bits_nc"] == 0
    assert accepted.payload["bits_memBackTypeMM"] == 1
    assert outcome.nderr == 1 and outcome.derr == 0
    event = _exception_event(env, offered.uid)
    assert event is not None
    assert event["payload"]["bits_isForVSnonLeafPTE"] == 1
    assert event["payload"]["bits_vaddr"] == req.bits_fullva
    await _finish(env, expected_completed=1)


@pytest.mark.api
@pytest.mark.scenario("ARB-MMIO-PERMIT", "IDLE-MMIO-BUSY")
async def test_basic_api_mmio_pendingptr_gate(env):
    await env.reset()
    env.set_rob_pending(flag=0, value=0, is_former=0)
    req = env.minimal_request(
        rob_idx_value=0x04, lq_idx_value=0x62, paddr=0x21000, mmio=True
    )
    ticket = await env.offer_request(req)
    for _ in range(4):
        snaps = await env.advance(uncache_req_ready=1)
        for snap in snaps:
            assert snap.as_dict()["uncache_req"]["valid"] == 0
    assert env.checker.requests[ticket.uid].state == "offered"
    env.set_rob_pending(flag=0, value=0x20, is_former=0)
    accepted = await env.accept_request(ticket.uid, timeout_cycles=30)
    _assert_accepted_fields(accepted, req)
    await _finish_accepted(
        env,
        ticket.uid,
        accepted,
        req,
        sid=6,
        data=0x1234,
        error=0,
        nderr=0,
        lane=0,
    )
    await _finish(env, expected_completed=1)


@pytest.mark.api
@pytest.mark.scenario("BYP-ERROR-DOMAIN", "BYP-RESP-FIELDS", "EXC-META")
@pytest.mark.parametrize(
    "error,nderr",
    [(0, 0), (1, 0), (0, 1), (1, 1)],
    ids=["clean", "derr", "nderr", "both"],
)
async def test_basic_api_bypass_error_domains(env, error, nderr):
    await env.reset()
    req = env.minimal_request(
        rob_idx_value=0x07,
        lq_idx_value=0x63,
        paddr=0x12340,
        vaddr=0x0000_0000_0001_2340,
        fullva=0x0000_0001_0000_2340,
        gpaddr=0x0000_0000_0000_0040,
        nc=True,
        is_hyper=1,
        is_for_vsnonleaf_pte=1,
    )
    data = 0x89AB_CDEF_0123_4567
    offered, _, outcome, _ = await _roundtrip(
        env, req, sid=3, data=data, error=error, nderr=nderr, lane=2
    )
    assert outcome.derr == error
    assert outcome.nderr == nderr
    event = _exception_event(env, offered.uid)
    assert event is not None
    expected_exc, unverified = env.oracle.expected_exception_for_response(
        req, error=error, nderr=nderr
    )
    for field, value in expected_exc.items():
        assert event["payload"][field] == value, (
            f"{field}: observed {event['payload'][field]!r}, expected {value!r}"
        )
    if error or nderr:
        assert set(unverified) == {"bits_exceptionVec_5", "bits_exceptionVec_19"}
    else:
        assert unverified == ()
    await _finish(env, expected_completed=1)


@pytest.mark.api
@pytest.mark.scenario("SORT-LANE-PERM", "ALLOC-COMPRESS-123", "ARB-REQ-FIELDS")
async def test_basic_api_multi_lane_compress_and_age_order(env):
    await env.reset()
    reqs = [
        env.minimal_request(
            rob_idx_value=0x30, lq_idx_value=0x11, paddr=0x1000, nc=True
        ),
        env.minimal_request(
            rob_idx_value=0x10, lq_idx_value=0x12, paddr=0x2000, nc=True
        ),
        env.minimal_request(
            rob_idx_value=0x20, lq_idx_value=0x13, paddr=0x3000, nc=True
        ),
    ]
    tickets = await env.offer_requests(reqs, start_lane=0)
    assert [t.lane for t in tickets] == [0, 1, 2]
    accepted = []
    for ticket in tickets:
        accepted.append(await env.accept_request(ticket.uid, timeout_cycles=40))
    by_uid = {t.uid: a for t, a in zip(tickets, accepted)}
    for ticket, acc in zip(tickets, accepted):
        _assert_accepted_fields(acc, ticket.request)
    observed_order = sorted(tickets, key=lambda t: by_uid[t.uid].tick)
    expected_order = sorted(tickets, key=lambda t: t.request.bits_uop_robIdx_value)
    assert [t.uid for t in observed_order] == [t.uid for t in expected_order]
    assert len({by_uid[t.uid].mid for t in tickets}) == 3
    for index, ticket in enumerate(tickets):
        acc = by_uid[ticket.uid]
        await _finish_accepted(
            env,
            ticket.uid,
            acc,
            ticket.request,
            sid=index + 1,
            data=0x1000 + index,
            lane=index,
            timeout=40,
        )
    await _finish(env, expected_completed=3)


@pytest.mark.api
@pytest.mark.scenario("SORT-SPARSE", "ALLOC-COMPRESS-123")
async def test_basic_api_sparse_lane_offer_and_age_order(env):
    await env.reset()
    req_single = env.minimal_request(
        rob_idx_value=0x0A, lq_idx_value=0x31, paddr=0x4000, nc=True
    )
    ticket_single = await env.offer_request(req_single, lane=2)
    assert ticket_single.lane == 2
    acc_single = await env.accept_request(ticket_single.uid, timeout_cycles=40)
    _assert_accepted_fields(acc_single, req_single)
    await _finish_accepted(
        env,
        ticket_single.uid,
        acc_single,
        req_single,
        sid=1,
        data=0xAAAA_0000_0000_0001,
        lane=0,
        timeout=40,
    )
    req_lane1 = env.minimal_request(
        rob_idx_value=0x18, lq_idx_value=0x32, paddr=0x5000, nc=True
    )
    req_lane2 = env.minimal_request(
        rob_idx_value=0x08, lq_idx_value=0x33, paddr=0x6000, nc=True
    )
    tickets = await env.offer_requests([req_lane1, req_lane2], start_lane=1)
    assert [t.lane for t in tickets] == [1, 2]
    accepted = [
        await env.accept_request(t.uid, timeout_cycles=40) for t in tickets
    ]
    by_uid = {t.uid: a for t, a in zip(tickets, accepted)}
    for ticket, acc in zip(tickets, accepted):
        _assert_accepted_fields(acc, ticket.request)
    observed_order = sorted(tickets, key=lambda t: by_uid[t.uid].tick)
    assert [t.uid for t in observed_order] == [tickets[1].uid, tickets[0].uid]
    for index, ticket in enumerate(tickets):
        acc = by_uid[ticket.uid]
        await _finish_accepted(
            env,
            ticket.uid,
            acc,
            ticket.request,
            sid=index + 2,
            data=0xBBBB_0000_0000_0002 + index,
            lane=index + 1,
            timeout=40,
        )
    await _finish(env, expected_completed=3)


@pytest.mark.api
@pytest.mark.scenario(
    "ID-RESP-MERGE",
    "ID-RESP-OUT-OF-ORDER",
    "ID-MID-ROUTE",
    "BYP-ERROR-DOMAIN",
    "BYP-RESP-FIELDS",
    "WAKE-CROSS-TYPE",
)
async def test_basic_api_shared_sid_merge_and_out_of_order(env):
    await env.reset()
    env.set_rob_pending(flag=0, value=0x80, is_former=0)
    req_c = env.minimal_request(
        rob_idx_value=0x02, lq_idx_value=0x41, paddr=0x7000, nc=True
    )
    req_a = env.minimal_request(
        rob_idx_value=0x03, lq_idx_value=0x42, paddr=0x7100, nc=True
    )
    req_b = env.minimal_request(
        rob_idx_value=0x04, lq_idx_value=0x43, paddr=0x7200, mmio=True
    )
    ticket_c = await env.offer_request(req_c)
    ticket_a = await env.offer_request(req_a)
    ticket_b = await env.offer_request(req_b)
    acc_c = await env.accept_request(ticket_c.uid, timeout_cycles=40)
    acc_a = await env.accept_request(ticket_a.uid, timeout_cycles=40)
    acc_b = await env.accept_request(ticket_b.uid, timeout_cycles=40)
    for ticket, acc in ((ticket_c, acc_c), (ticket_a, acc_a), (ticket_b, acc_b)):
        _assert_accepted_fields(acc, ticket.request)
    await env.bind_sid(acc_a.mid, 7)
    await env.bind_sid(acc_b.mid, 7)
    await env.bind_sid(acc_c.mid, 9)
    data_ab = 0x0123_4567_89AB_CDEF
    data_c = 0x0FED_CBA9_8765_4321
    # Out-of-order: respond the shared sid 7 (A NC + B MMIO) before sid 9 (C NC).
    await env.return_response(7, data=data_ab, error=0, nderr=0)
    wake_a = await env.await_wakeup(ticket_a.uid, timeout_cycles=40)
    wake_b = await env.await_wakeup(ticket_b.uid, timeout_cycles=40)
    assert wake_a.kind == "nc" and wake_a.flag == 0 and wake_a.value == 0x42
    assert wake_b.kind == "mmio" and wake_b.flag == 0 and wake_b.value == 0x43
    outcome_a = await env.consume(ticket_a.uid, lane=0, timeout_cycles=40)
    _assert_bypass(outcome_a, req_a, data=data_ab, error=0, nderr=0)
    await env.complete(ticket_a.uid, timeout_cycles=40)
    outcome_b = await env.consume(ticket_b.uid, lane=1, timeout_cycles=40)
    _assert_bypass(outcome_b, req_b, data=data_ab, error=0, nderr=0)
    await env.complete(ticket_b.uid, timeout_cycles=40)
    await env.return_response(9, data=data_c, error=1, nderr=0)
    wake_c = await env.await_wakeup(ticket_c.uid, timeout_cycles=40)
    assert wake_c.kind == "nc" and wake_c.flag == 0 and wake_c.value == 0x41
    outcome_c = await env.consume(ticket_c.uid, lane=2, timeout_cycles=40)
    _assert_bypass(outcome_c, req_c, data=data_c, error=1, nderr=0)
    await env.complete(ticket_c.uid, timeout_cycles=40)
    await _finish(env, expected_completed=3)


@pytest.mark.api
@pytest.mark.scenario("ID-RESP-UNMATCHED", "ID-MID-ROUTE")
async def test_basic_api_unmatched_sid_response_ignored(env):
    await env.reset()
    req = env.minimal_request(
        rob_idx_value=0x0C, lq_idx_value=0x44, paddr=0x7300, nc=True
    )
    ticket = await env.offer_request(req)
    accepted = await env.accept_request(ticket.uid, timeout_cycles=40)
    _assert_accepted_fields(accepted, req)
    unmatched = InputCycle(
        uncache_resp=UncacheRespPayload(
            valid=1,
            bits_data=0xDEAD_BEEF,
            bits_id=7,
            bits_error=1,
            bits_nderr=1,
        )
    )
    await env.apply(unmatched)
    assert len(env.checker.agent.unmatched_responses) == 1
    assert env.checker.agent.unmatched_responses[0][0] == 7
    assert env.checker.requests[ticket.uid].state == "accepted"
    data = 0x1111_2222_3333_4444
    outcome, _ = await _finish_accepted(
        env,
        ticket.uid,
        accepted,
        req,
        sid=7,
        data=data,
        error=0,
        nderr=0,
        lane=0,
    )
    assert outcome.data == data | (data << 64)
    assert outcome.derr == 0 and outcome.nderr == 0
    await _finish(env, expected_completed=1)


@pytest.mark.api
@pytest.mark.scenario("ID-MID-OOR", "ID-MID-ROUTE", "BYP-RESP-FIELDS")
async def test_basic_api_id_mid_out_of_range_no_misroute(env):
    await env.reset()
    req = env.minimal_request(
        rob_idx_value=0x0D, lq_idx_value=0x45, paddr=0x7400, nc=True
    )
    ticket = await env.offer_request(req)
    accepted = await env.accept_request(ticket.uid, timeout_cycles=40)
    _assert_accepted_fields(accepted, req)
    out_of_range_mid = 16 + accepted.mid
    await env.apply(
        InputCycle(
            uncache_id_resp=UncacheIdRespPayload(
                valid=1, bits_mid=out_of_range_mid, bits_sid=3
            )
        )
    )
    assert len(env.checker.agent.ignored_out_of_range) == 1
    assert env.checker.agent.ignored_out_of_range[0][:2] == (out_of_range_mid, 3)
    assert env.checker.agent.binding_for_mid(accepted.mid) is None
    assert env.checker.agent.active_bindings() == ()
    assert env.checker.requests[ticket.uid].bound_tick is None
    data = 0x2222_3333_4444_5555
    outcome, _ = await _finish_accepted(
        env,
        ticket.uid,
        accepted,
        req,
        sid=3,
        data=data,
        error=0,
        nderr=0,
        lane=0,
    )
    assert outcome.data == data | (data << 64)
    await _finish(env, expected_completed=1)


@pytest.mark.api
@pytest.mark.scenario("REUSE-NORMAL", "ID-MID-ROUTE", "BYP-ERROR-DOMAIN")
async def test_basic_api_sid_reuse_after_completion(env):
    await env.reset()
    req1 = env.minimal_request(
        rob_idx_value=0x05, lq_idx_value=0x46, paddr=0x8000, nc=True
    )
    _, _, outcome1, _ = await _roundtrip(
        env,
        req1,
        sid=5,
        data=0x1111_2222_3333_4444,
        error=0,
        nderr=0,
        lane=0,
    )
    req2 = env.minimal_request(
        rob_idx_value=0x06, lq_idx_value=0x47, paddr=0x9000, nc=True
    )
    _, _, outcome2, _ = await _roundtrip(
        env,
        req2,
        sid=5,
        data=0x5555_6666_7777_8888,
        error=1,
        nderr=0,
        lane=1,
    )
    assert outcome1.data == 0x1111_2222_3333_4444 | (0x1111_2222_3333_4444 << 64)
    assert outcome1.derr == 0 and outcome1.nderr == 0
    assert outcome2.data == 0x5555_6666_7777_8888 | (0x5555_6666_7777_8888 << 64)
    assert outcome2.derr == 1 and outcome2.nderr == 0
    await _finish(env, expected_completed=2)


@pytest.mark.api
@pytest.mark.scenario("PIPE-HOLD", "ARB-REQ-FIELDS", "ID-MID-ROUTE", "BYP-RESP-FIELDS")
async def test_basic_api_pipe_hold_backpressure(env):
    await env.reset()
    req = env.minimal_request(
        rob_idx_value=0x09,
        lq_idx_value=0x48,
        paddr=0x30000,
        vaddr=0x0000_0000_0003_0000,
        fullva=0x0000_0003_0000_0000,
        nc=True,
    )
    ticket = await env.offer_request(req)
    captured = None
    for _ in range(8):
        snaps = await env.advance(uncache_req_ready=0)
        plain = snaps[-1].as_dict()
        if plain["uncache_req"]["valid"] == 1:
            captured = dict(plain["uncache_req"])
            break
    assert captured is not None, "request was not captured onto the bus register"
    expected_fields = expected_uncache_req_fields(req)
    for field, value in expected_fields.items():
        assert captured[field] == value, (
            f"{field}: observed {captured[field]!r}, expected {value!r}"
        )
    for _ in range(2):
        snaps = await env.advance(uncache_req_ready=0)
        plain = snaps[-1].as_dict()
        assert plain["uncache_req"]["valid"] == 1
        assert plain["uncache_req"] == captured
    accepted = await env.accept_request(ticket.uid, timeout_cycles=10)
    _assert_accepted_fields(accepted, req)
    outcome, _ = await _finish_accepted(
        env,
        ticket.uid,
        accepted,
        req,
        sid=4,
        data=0xABCD_EF01_2345_6789,
        error=0,
        nderr=0,
        lane=0,
    )
    assert outcome.data == 0xABCD_EF01_2345_6789 | (0xABCD_EF01_2345_6789 << 64)
    await _finish(env, expected_completed=1)


@pytest.mark.api
@pytest.mark.scenario("IDLE-NO-SIDE-EFFECT", "IDLE-MMIO-BUSY", "BYP-NONMATCH-NOSIDE")
async def test_basic_api_idle_disabled_inputs_and_nonmatch_no_side_effect(env):
    await env.reset()
    disabled = InputCycle(
        req_0=ReqLanePayload(
            valid=0,
            bits_uop_robIdx_value=0x55,
            bits_uop_lqIdx_value=0x12,
            bits_paddr=0x1234,
            bits_nc=1,
        ),
        req_1=ReqLanePayload(
            valid=0,
            bits_uop_robIdx_value=0x66,
            bits_paddr=0x5678,
            bits_mmio=1,
        ),
        redirect=RedirectPayload(
            valid=0,
            bits_level=1,
            bits_robIdx_value=0x22,
            bits_robIdx_isFormer=1,
        ),
        uncache_id_resp=UncacheIdRespPayload(valid=0, bits_mid=3, bits_sid=4),
        uncache_resp=UncacheRespPayload(
            valid=0,
            bits_data=0xDEAD,
            bits_id=4,
            bits_error=1,
            bits_nderr=1,
        ),
        bypass_0_s0req=BypassS0ReqPayload(
            valid=0, bits_lqIdx_value=0x33, bits_isNCReplay=1
        ),
    )
    snaps = await env.apply(disabled)
    snaps += await env.observe_cycles(2)
    for snap in snaps:
        _assert_outputs_idle(snap.as_dict())
    assert env.checker.unexpected_events == []
    assert env.checker.ledger.counts().outstanding == 0
    nonmatch = InputCycle(
        bypass_0_s0req=BypassS0ReqPayload(
            valid=1, bits_lqIdx_flag=0, bits_lqIdx_value=0x33, bits_isNCReplay=1
        ),
        bypass_1_s0req=BypassS0ReqPayload(
            valid=1, bits_lqIdx_value=0x34, bits_isMMIOReplay=1
        ),
    )
    snaps = await env.apply(nonmatch)
    snaps += await env.observe_cycles(2)
    for snap in snaps:
        _assert_outputs_idle(snap.as_dict())
    assert env.checker.unexpected_events == []
    assert env.checker.ledger.counts().outstanding == 0
    await _finish(env, expected_completed=0)
