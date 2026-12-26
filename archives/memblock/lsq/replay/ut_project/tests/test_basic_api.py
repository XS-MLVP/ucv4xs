"""Basic transaction API functional tests on the real LoadQueueReplay DUT.

Each test drives only legal transactions through the environment API:
allocation, enqueue/feedback offer, the first replay response in a bounded
window, independent expected payload comparison, and a bounded finish that
checks every accepted UID is settled.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from env.transactions import (
    CAUSE_BC,
    CAUSE_DR,
    CAUSE_NK,
    CAUSE_WF,
    LqPtr,
    RobPtr,
    SqPtr,
    Uid,
    expected_replay_payload,
    minimal_alloc,
    minimal_direct_enq,
)


def _owner_alloc(lane: int, rob_value: int, lq_value: int):
    """Build one legal allocation request with a distinct owner identity."""
    return minimal_alloc(
        lane=lane,
        rob_idx=RobPtr(flag=0, value=rob_value, is_former=0),
        lq_idx=LqPtr(flag=0, value=lq_value),
    )


async def _collect_all_responses(env, expected_slots, *, timeout_cycles: int = 16):
    """Collect every lane response until each expected slot fired once.

    Responses are taken from the first cycles where they occur; nothing is
    filtered or selected by expected payload values.
    """
    expected = set(expected_slots)
    seen = {}
    for _ in range(timeout_cycles):
        outcome = await env.drive_cycle(ready=(1, 1, 1))
        for response in outcome.responses:
            slot = response.replay_queue_idx
            assert slot in expected, (
                f"unexpected replay response for slot {slot}, "
                f"expected {sorted(expected)}"
            )
            assert slot not in seen, (
                f"slot {slot} replayed more than once before completion"
            )
            seen[slot] = response
        if len(seen) == len(expected):
            return seen
    missing = sorted(expected - set(seen))
    raise AssertionError(
        f"missing replay response within {timeout_cycles} cycles: slots={missing}"
    )


@pytest.mark.api
@pytest.mark.scenario("SC-OWNER-LIFECYCLE")
async def test_minimal_direct_transaction(env):
    """Allocate, enqueue C_DR, compare the first response, complete and settle."""
    await env.reset()
    assert env.obligations()["outstanding"] == 0

    alloc_out = await env.alloc(minimal_alloc(lane=0))
    assert alloc_out.accepted(0)
    slot = alloc_out.slot(0)
    assert 0 <= slot < 36
    assert env.obligations()["outstanding_slots"] == [slot]

    request = minimal_direct_enq(slot=slot, lane=0)
    enq_out = await env.offer(request)
    assert enq_out.accepted(0)
    assert enq_out.event(0).kind == "first_enqueue"
    assert env.obligations()["pending_slots"] == []
    assert env.obligations()["outstanding_slots"] == [slot]

    response = await env.receive(timeout_cycles=12)
    assert response.lane == slot % 3
    assert response.replay_queue_idx == slot
    assert response.uid == Uid.from_ptrs(request.rob_idx, request.lq_idx)

    expected = expected_replay_payload(request, slot)
    assert expected == {
        "entrance": 0x08,
        "accessType_instrType": 1,
        "uop_exceptionVec_23": 0,
        "uop_exceptionVec_19": 0,
        "uop_exceptionVec_15": 0,
        "uop_exceptionVec_7": 0,
        "uop_exceptionVec_6": 0,
        "uop_isRVC": 0,
        "uop_ftqPtr_flag": 0,
        "uop_ftqPtr_value": 0,
        "uop_ftqOffset": 0,
        "uop_fuOpType": 0x6,
        "uop_rfWen": 1,
        "uop_fpWen": 0,
        "uop_vecWen": 0,
        "uop_v0Wen": 0,
        "uop_pdest": 0x11,
        "uop_robIdx_flag": 0,
        "uop_robIdx_value": 0x10,
        "uop_robIdx_isFormer": 0,
        "uop_storeSetHit": 0,
        "uop_waitSqIdx_first_flag": 0,
        "uop_waitSqIdx_second_flag": 0,
        "uop_waitSqIdx_value": 0,
        "uop_loadWaitBit": 0,
        "uop_loadWaitStrict": 0,
        "uop_lqIdx_flag": 0,
        "uop_lqIdx_value": 0x20,
        "uop_sqIdx_first_flag": 0,
        "uop_sqIdx_second_flag": 0,
        "uop_sqIdx_value": 0,
        "vaddr": 0x40,
        "fullva": 0x40,
        "size": 3,
        "mask": 0x00FF,
        "mshrId": 0,
        "replayQueueIdx": slot,
        "forwardDChannel": 0,
        "uncacheReplay": 0,
        "ncReplay": 0,
    }
    env.check_replay(response, slot=slot, expected=expected)
    assert env.obligations()["outstanding_slots"] == [slot]

    completion = await env.complete(slot)
    assert completion.accepted(0)
    assert completion.event(0).kind == "completion"
    assert env.obligations()["outstanding_slots"] == []

    summary = await env.finish(observe_cycles=4, require_settled=True)
    assert summary["ledger"]["responses"] == 1
    assert summary["ledger"]["completed"] == 1
    assert summary["ledger"]["outstanding"] == 0
    assert summary["fires"] == 1


@pytest.mark.api
@pytest.mark.scenario("SC-ALLOC-SPARSE")
async def test_sparse_alloc_lane_binding_and_owner_lifecycle(env):
    """Sparse lane 0/2 allocation keeps distinct owners, bank lanes and payloads."""
    await env.reset()
    alloc0 = _owner_alloc(0, 0x21, 0x31)
    alloc2 = _owner_alloc(2, 0x23, 0x33)
    alloc_out = await env.alloc(alloc0, alloc2)
    assert alloc_out.accepted(0) and alloc_out.accepted(2)
    slot0, slot2 = alloc_out.slot(0), alloc_out.slot(2)
    assert slot0 != slot2
    assert all(0 <= slot < 36 for slot in (slot0, slot2))
    assert env.obligations()["outstanding"] == 2
    assert sorted(env.obligations()["outstanding_slots"]) == sorted([slot0, slot2])

    enq0 = minimal_direct_enq(
        slot=slot0, lane=0, rob_idx=alloc0.rob_idx, lq_idx=alloc0.lq_idx
    )
    enq2 = minimal_direct_enq(
        slot=slot2, lane=2, rob_idx=alloc2.rob_idx, lq_idx=alloc2.lq_idx
    )
    enq_out = await env.offer(enq0, enq2)
    assert enq_out.accepted(0) and enq_out.accepted(2)
    assert enq_out.event(0).kind == "first_enqueue"
    assert enq_out.event(2).kind == "first_enqueue"

    responses = await _collect_all_responses(env, {slot0, slot2})
    for slot, request in ((slot0, enq0), (slot2, enq2)):
        response = responses[slot]
        assert response.lane == slot % 3
        assert response.uid == Uid.from_ptrs(request.rob_idx, request.lq_idx)
        env.check_replay(
            response,
            slot=slot,
            expected=expected_replay_payload(request, slot),
        )

    for slot in (slot0, slot2):
        done = await env.complete(slot)
        assert done.accepted(0)
        assert done.event(0).kind == "completion"
    assert env.obligations()["outstanding_slots"] == []

    summary = await env.finish(observe_cycles=4, require_settled=True)
    assert summary["ledger"]["responses"] == 2
    assert summary["ledger"]["completed"] == 2
    assert summary["ledger"]["outstanding"] == 0
    assert summary["fires"] == 2


@pytest.mark.api
@pytest.mark.scenario("SC-PAYLOAD-SCALAR")
async def test_scalar_payload_fields_and_derivation(env):
    """Scalar payload keeps exported uop fields and derives size/mask/fullva."""
    await env.reset()
    alloc = _owner_alloc(0, 0x55, 0x2A)
    alloc_out = await env.alloc(alloc)
    slot = alloc_out.slot(0)

    base = minimal_direct_enq(
        slot=slot,
        lane=0,
        rob_idx=alloc.rob_idx,
        lq_idx=alloc.lq_idx,
        vaddr=0x4F,
        fu_op_type=0x4,
    )
    request = replace(
        base,
        nc=1,
        mask=0x1234,
        uop=replace(
            base.uop,
            is_rvc=1,
            ftq_ptr_flag=1,
            ftq_ptr_value=0x2A,
            ftq_offset=0x15,
            rf_wen=0,
            fp_wen=1,
            vec_wen=0,
            v0_wen=1,
            pdest=0xAB,
            store_set_hit=1,
            wait_sq_idx=SqPtr(first_flag=1, second_flag=0, value=0x3D),
            load_wait_bit=1,
            load_wait_strict=1,
            sq_idx=SqPtr(first_flag=0, second_flag=1, value=0x2E),
        ),
    )
    enq_out = await env.offer(request)
    assert enq_out.accepted(0)
    assert enq_out.event(0).kind == "first_enqueue"

    response = await env.receive(timeout_cycles=12)
    assert response.lane == slot % 3 and response.replay_queue_idx == slot
    expected = expected_replay_payload(request, slot)
    assert expected["accessType_instrType"] == 1
    assert expected["size"] == 2
    assert expected["mask"] == 0x8000
    assert expected["vaddr"] == 0x4F
    assert expected["fullva"] == 0x4F
    assert expected["entrance"] == 0x08
    assert expected["forwardDChannel"] == 0
    assert expected["uncacheReplay"] == 0
    assert expected["ncReplay"] == 0
    for name in (
        "uop_exceptionVec_23",
        "uop_exceptionVec_19",
        "uop_exceptionVec_15",
        "uop_exceptionVec_7",
        "uop_exceptionVec_6",
    ):
        assert expected[name] == 0
    assert expected["uop_isRVC"] == 1
    assert expected["uop_ftqPtr_flag"] == 1
    assert expected["uop_ftqPtr_value"] == 0x2A
    assert expected["uop_ftqOffset"] == 0x15
    assert expected["uop_fpWen"] == 1
    assert expected["uop_v0Wen"] == 1
    assert expected["uop_pdest"] == 0xAB
    assert expected["uop_storeSetHit"] == 1
    assert expected["uop_waitSqIdx_first_flag"] == 1
    assert expected["uop_waitSqIdx_value"] == 0x3D
    assert expected["uop_loadWaitBit"] == 1
    assert expected["uop_loadWaitStrict"] == 1
    assert expected["uop_sqIdx_second_flag"] == 1
    assert expected["uop_sqIdx_value"] == 0x2E
    env.check_replay(response, slot=slot, expected=expected)

    done = await env.complete(slot)
    assert done.accepted(0)
    summary = await env.finish(observe_cycles=4, require_settled=True)
    assert summary["ledger"]["responses"] == 1
    assert summary["ledger"]["completed"] == 1
    assert summary["ledger"]["outstanding"] == 0
    assert summary["fires"] == 1


@pytest.mark.api
@pytest.mark.scenario("SC-PAYLOAD-VECTOR")
async def test_vector_payload_derivation(env):
    """Vector payload uses instrType=2, size=alignedType and stored mask."""
    await env.reset()
    alloc = _owner_alloc(1, 0x66, 0x3B)
    alloc_out = await env.alloc(alloc)
    slot = alloc_out.slot(1)

    base = minimal_direct_enq(
        slot=slot,
        lane=1,
        rob_idx=alloc.rob_idx,
        lq_idx=alloc.lq_idx,
        vaddr=0x2ABCDEF01,
    )
    request = replace(
        base,
        isvec=1,
        aligned_type=3,
        mask=0x1234,
        nc=1,
        uop=replace(base.uop, vec_wen=1, v0_wen=1, pdest=0x5A),
    )
    enq_out = await env.offer(request)
    assert enq_out.accepted(1)
    assert enq_out.event(1).kind == "first_enqueue"

    response = await env.receive(timeout_cycles=12)
    assert response.lane == slot % 3 and response.replay_queue_idx == slot
    expected = expected_replay_payload(request, slot)
    assert expected["accessType_instrType"] == 2
    assert expected["size"] == 3
    assert expected["mask"] == 0x1234
    assert expected["vaddr"] == 0x2ABCDEF01
    assert expected["fullva"] == 0x2ABCDEF01
    assert expected["entrance"] == 0x08
    assert expected["forwardDChannel"] == 0
    assert expected["uncacheReplay"] == 0
    assert expected["ncReplay"] == 0
    assert expected["uop_vecWen"] == 1
    assert expected["uop_v0Wen"] == 1
    assert expected["uop_pdest"] == 0x5A
    env.check_replay(response, slot=slot, expected=expected)

    done = await env.complete(slot, lane=1)
    assert done.accepted(1)
    assert done.event(1).kind == "completion"
    summary = await env.finish(observe_cycles=4, require_settled=True)
    assert summary["ledger"]["responses"] == 1
    assert summary["ledger"]["completed"] == 1
    assert summary["ledger"]["outstanding"] == 0
    assert summary["fires"] == 1


@pytest.mark.api
@pytest.mark.parametrize(
    "cause_name,cause_code",
    [
        ("C_DR", CAUSE_DR),
        ("C_WF", CAUSE_WF),
        ("C_BC", CAUSE_BC),
        ("C_NK", CAUSE_NK),
    ],
)
@pytest.mark.scenario("SC-CAUSE-DIRECT")
async def test_direct_cause_replays_and_releases(env, cause_name, cause_code):
    """Each direct cause enqueues non-blocking, replays and releases once."""
    await env.reset()
    alloc_out = await env.alloc(minimal_alloc(lane=0))
    slot = alloc_out.slot(0)
    base = minimal_direct_enq(slot=slot, lane=0)
    request = replace(base, rep_info=replace(base.rep_info, cause=cause_code))

    enq_out = await env.offer(request)
    assert enq_out.accepted(0)
    assert enq_out.event(0).kind == "first_enqueue"

    response = await env.receive(timeout_cycles=12)
    assert response.lane == slot % 3 and response.replay_queue_idx == slot
    expected = expected_replay_payload(request, slot)
    assert expected["entrance"] == 0x08
    assert expected["forwardDChannel"] == 0
    assert expected["uncacheReplay"] == 0
    assert expected["ncReplay"] == 0
    env.check_replay(response, slot=slot, expected=expected)

    done = await env.complete(slot)
    assert done.accepted(0)
    assert done.event(0).kind == "completion"
    assert env.obligations()["outstanding_slots"] == []

    summary = await env.finish(observe_cycles=4, require_settled=True)
    assert summary["ledger"]["responses"] == 1
    assert summary["ledger"]["completed"] == 1
    assert summary["ledger"]["outstanding"] == 0
    assert summary["fires"] == 1


@pytest.mark.api
@pytest.mark.scenario("SC-OWNER-LIFECYCLE")
async def test_refeed_keeps_owner_and_updates_payload(env):
    """A same-slot need_rep=1 feedback updates payload without releasing."""
    await env.reset()
    alloc_out = await env.alloc(minimal_alloc(lane=0))
    slot = alloc_out.slot(0)

    first = minimal_direct_enq(slot=slot, lane=0)
    first_out = await env.offer(first)
    assert first_out.accepted(0)
    first_response = await env.receive(timeout_cycles=12)
    assert first_response.lane == slot % 3
    env.check_replay(
        first_response,
        slot=slot,
        expected=expected_replay_payload(first, slot),
    )
    assert env.obligations()["outstanding_slots"] == [slot]
    assert env.obligations()["completed"] == 0

    refeed_base = replace(
        first,
        is_load_replay=1,
        vaddr=0x80,
        uop=replace(first.uop, pdest=0x77),
    )
    refeed = replace(
        refeed_base,
        rep_info=replace(refeed_base.rep_info, cause=CAUSE_WF),
    )
    refeed_out = await env.offer(refeed)
    assert refeed_out.accepted(0)
    assert refeed_out.event(0).kind == "refeed"
    assert env.obligations()["outstanding_slots"] == [slot]
    assert env.obligations()["completed"] == 0

    second_response = await env.receive(timeout_cycles=12)
    assert second_response.lane == slot % 3
    assert second_response.replay_queue_idx == slot
    expected = expected_replay_payload(refeed, slot)
    assert expected["vaddr"] == 0x80
    assert expected["fullva"] == 0x80
    assert expected["uop_pdest"] == 0x77
    assert expected["entrance"] == 0x08
    env.check_replay(second_response, slot=slot, expected=expected)

    done = await env.complete(slot)
    assert done.accepted(0)
    assert done.event(0).kind == "completion"
    summary = await env.finish(observe_cycles=4, require_settled=True)
    assert summary["ledger"]["responses"] == 2
    assert summary["ledger"]["completed"] == 1
    assert summary["ledger"]["outstanding"] == 0
    assert summary["fires"] == 2



@pytest.mark.api
@pytest.mark.parametrize(
    "fu_op_type,expected_size,vaddr",
    [
        (0x0, 0, 0x41),
        (0x2, 1, 0x42),
        (0x4, 2, 0x4F),
        (0x6, 3, 0x40),
        (0x8, 4, 0x40),
    ],
)
@pytest.mark.scenario("SC-PAYLOAD-SCALAR")
async def test_scalar_payload_size_classes(env, fu_op_type, expected_size, vaddr):
    """Scalar fuOpType[3:1] sizes 1B/2B/4B/8B/16B derive size and mask."""
    await env.reset()
    alloc = _owner_alloc(0, 0x5A, 0x2B)
    alloc_out = await env.alloc(alloc)
    slot = alloc_out.slot(0)
    request = minimal_direct_enq(
        slot=slot,
        lane=0,
        rob_idx=alloc.rob_idx,
        lq_idx=alloc.lq_idx,
        vaddr=vaddr,
        fu_op_type=fu_op_type,
    )
    enq_out = await env.offer(request)
    assert enq_out.accepted(0)
    assert enq_out.event(0).kind == "first_enqueue"

    response = await env.receive(timeout_cycles=12)
    assert response.lane == slot % 3 and response.replay_queue_idx == slot
    expected = expected_replay_payload(request, slot)
    assert expected["accessType_instrType"] == 1
    assert expected["size"] == expected_size
    assert expected["vaddr"] == vaddr
    assert expected["fullva"] == vaddr
    env.check_replay(response, slot=slot, expected=expected)

    done = await env.complete(slot)
    assert done.accepted(0)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["responses"] == 1
    assert summary["ledger"]["completed"] == 1
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.api
@pytest.mark.scenario("SC-PAYLOAD-SCALAR")
async def test_scalar_payload_zero_exception_input(env):
    """Zero exceptionVec inputs still export all five cleared exception bits."""
    await env.reset()
    alloc = _owner_alloc(0, 0x5B, 0x2C)
    alloc_out = await env.alloc(alloc)
    slot = alloc_out.slot(0)
    base = minimal_direct_enq(
        slot=slot,
        lane=0,
        rob_idx=alloc.rob_idx,
        lq_idx=alloc.lq_idx,
        vaddr=0x48,
        fu_op_type=0x6,
    )
    request = replace(
        base,
        uop=replace(
            base.uop,
            exception_vec_23=0,
            exception_vec_19=0,
            exception_vec_15=0,
            exception_vec_7=0,
            exception_vec_6=0,
        ),
    )
    enq_out = await env.offer(request)
    assert enq_out.accepted(0)

    response = await env.receive(timeout_cycles=12)
    assert response.lane == slot % 3 and response.replay_queue_idx == slot
    expected = expected_replay_payload(request, slot)
    for name in (
        "uop_exceptionVec_23",
        "uop_exceptionVec_19",
        "uop_exceptionVec_15",
        "uop_exceptionVec_7",
        "uop_exceptionVec_6",
    ):
        assert expected[name] == 0
    env.check_replay(response, slot=slot, expected=expected)

    done = await env.complete(slot)
    assert done.accepted(0)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["responses"] == 1
    assert summary["ledger"]["completed"] == 1
    assert summary["ledger"]["outstanding"] == 0


@pytest.mark.api
@pytest.mark.parametrize(
    "aligned_type,mask",
    [
        (0, 0xA5A5),
        (1, 0x0001),
        (5, 0x0F0F),
    ],
)
@pytest.mark.scenario("SC-PAYLOAD-VECTOR")
async def test_vector_payload_aligned_type_classes(env, aligned_type, mask):
    """Vector alignedType low/mid/high classes derive size and preserve mask."""
    await env.reset()
    alloc = _owner_alloc(1, 0x6A + aligned_type, 0x3C + aligned_type)
    alloc_out = await env.alloc(alloc)
    slot = alloc_out.slot(1)
    base = minimal_direct_enq(
        slot=slot,
        lane=1,
        rob_idx=alloc.rob_idx,
        lq_idx=alloc.lq_idx,
        vaddr=0x2ABCDEF01 + aligned_type,
    )
    request = replace(
        base,
        isvec=1,
        aligned_type=aligned_type,
        mask=mask,
        nc=1,
        uop=replace(
            base.uop,
            vec_wen=1,
            v0_wen=1,
            pdest=0x5B + aligned_type,
        ),
    )
    enq_out = await env.offer(request)
    assert enq_out.accepted(1)
    assert enq_out.event(1).kind == "first_enqueue"

    response = await env.receive(timeout_cycles=12)
    assert response.lane == slot % 3 and response.replay_queue_idx == slot
    expected = expected_replay_payload(request, slot)
    assert expected["accessType_instrType"] == 2
    assert expected["size"] == aligned_type
    assert expected["mask"] == mask
    assert expected["vaddr"] == 0x2ABCDEF01 + aligned_type
    env.check_replay(response, slot=slot, expected=expected)

    done = await env.complete(slot, lane=1)
    assert done.accepted(1)
    summary = await env.finish(observe_cycles=2, require_settled=True)
    assert summary["ledger"]["responses"] == 1
    assert summary["ledger"]["completed"] == 1
    assert summary["ledger"]["outstanding"] == 0
