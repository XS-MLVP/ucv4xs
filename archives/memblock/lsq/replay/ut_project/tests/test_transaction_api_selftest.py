"""Self-checks for the LoadQueueReplay transaction API.

These tests validate strict field/domain checks, the minimal legal transaction
and its independent expected payload, the independent offered/accepted/
responded/completed ledger, and the real-env API call path.  They are marked
`selftest`/`envcheck` and do not count as DUT functional verification credit.
"""

from __future__ import annotations

import copy
from dataclasses import replace
from types import MappingProxyType

import pytest

from env.monitor import CycleSample
from env.transactions import (
    AllocRequest,
    CAUSE_DM,
    CAUSE_DR,
    CAUSE_FF,
    CAUSE_MF,
    CAUSE_UNCACHE,
    EnqRequest,
    LqPtr,
    LqrTransactionLedger,
    ReplayResponse,
    RobPtr,
    SqPtr,
    TransactionDomainError,
    TransactionFieldError,
    TransactionSequenceError,
    TransactionTimeoutError,
    Uid,
    assert_replay_payload,
    expected_replay_payload,
    minimal_alloc,
    minimal_direct_enq,
    scalar_mask,
)


def _modified_sample(
    base: CycleSample,
    *,
    cycle: int,
    input_overrides: dict[str, int] | None = None,
    output_overrides: dict[str, int] | None = None,
) -> CycleSample:
    inputs = dict(base.inputs)
    outputs = dict(base.outputs)
    inputs.update(input_overrides or {})
    outputs.update(output_overrides or {})
    return CycleSample(
        cycle=cycle,
        inputs=MappingProxyType(inputs),
        outputs=MappingProxyType(outputs),
    )


def _alloc_pins(request: AllocRequest, slot: int) -> tuple[dict[str, int], dict[str, int]]:
    prefix = f"io_alloc_{request.lane}_"
    inputs = {
        prefix + "valid": request.valid,
        prefix + "bits_robIdx_flag": request.rob_idx.flag,
        prefix + "bits_robIdx_value": request.rob_idx.value,
        prefix + "bits_robIdx_isFormer": request.rob_idx.is_former,
        prefix + "bits_lqIdx_flag": request.lq_idx.flag,
        prefix + "bits_lqIdx_value": request.lq_idx.value,
    }
    outputs = {f"io_allocIndex_{request.lane}": slot}
    return inputs, outputs


def _enq_pins(request: EnqRequest) -> dict[str, int]:
    prefix = f"io_enq_{request.lane}_"
    inputs = {
        prefix + "valid": request.valid,
        prefix + "bits_schedIndex": request.sched_index,
        prefix + "bits_isLoadReplay": request.is_load_replay,
        prefix + "bits_handledByMSHR": request.handled_by_mshr,
        prefix + "bits_uop_robIdx_flag": request.rob_idx.flag,
        prefix + "bits_uop_robIdx_value": request.rob_idx.value,
        prefix + "bits_uop_robIdx_isFormer": request.rob_idx.is_former,
        prefix + "bits_uop_lqIdx_flag": request.lq_idx.flag,
        prefix + "bits_uop_lqIdx_value": request.lq_idx.value,
        prefix + "bits_rep_info_need_rep": request.rep_info.need_rep,
        prefix + "bits_rep_info_mshr_id": request.rep_info.mshr_id,
    }
    for idx in range(13):
        inputs[prefix + f"bits_rep_info_cause_{idx}"] = (
            1 if request.rep_info.cause == idx else 0
        )
    return inputs


def _completion_request(base: EnqRequest, *, lane: int = 0) -> EnqRequest:
    return EnqRequest(
        lane=lane,
        valid=1,
        sched_index=base.sched_index,
        rob_idx=base.rob_idx,
        lq_idx=base.lq_idx,
        is_load_replay=1,
        uop=base.uop,
        vaddr=base.vaddr,
        mask=base.mask,
        nc=base.nc,
        special_mode_request=base.special_mode_request,
        isvec=base.isvec,
        aligned_type=base.aligned_type,
        handled_by_mshr=base.handled_by_mshr,
        rep_info=replace(base.rep_info, need_rep=0, cause=None),
    )


@pytest.mark.envcheck
@pytest.mark.selftest
def test_strict_transaction_fields_and_legal_domain():
    base = minimal_direct_enq(slot=3)
    mapping = base.as_dict()

    missing = copy.deepcopy(mapping)
    missing.pop("sched_index")
    with pytest.raises(TransactionFieldError, match="missing=\['sched_index'\]"):
        EnqRequest.from_mapping(missing)

    unknown = copy.deepcopy(mapping)
    unknown["unexpected_field"] = 1
    with pytest.raises(TransactionFieldError, match="unknown=\['unexpected_field'\]"):
        EnqRequest.from_mapping(unknown)

    with pytest.raises(TransactionDomainError):
        RobPtr(flag=2, value=0, is_former=0)
    with pytest.raises(TransactionDomainError):
        LqPtr(flag=0, value=120)
    with pytest.raises(TransactionDomainError):
        SqPtr(first_flag=0, second_flag=0, value=64)
    with pytest.raises(TransactionDomainError):
        AllocRequest(lane=3, valid=1, rob_idx=base.rob_idx, lq_idx=base.lq_idx)
    with pytest.raises(TransactionDomainError):
        minimal_direct_enq(slot=36)
    with pytest.raises(TransactionDomainError):
        minimal_direct_enq(slot=3, vaddr=1 << 50)

    c_mf = copy.deepcopy(mapping)
    c_mf["rep_info"]["cause"] = CAUSE_MF
    with pytest.raises(TransactionDomainError, match="C_MF"):
        EnqRequest.from_mapping(c_mf)

    need1_zero = copy.deepcopy(mapping)
    need1_zero["rep_info"]["cause"] = None
    with pytest.raises(TransactionDomainError, match="need_rep=1"):
        EnqRequest.from_mapping(need1_zero)

    need0_cause = copy.deepcopy(mapping)
    need0_cause["rep_info"]["need_rep"] = 0
    with pytest.raises(TransactionDomainError, match="need_rep=0"):
        EnqRequest.from_mapping(need0_cause)

    first_no_need = copy.deepcopy(mapping)
    first_no_need["rep_info"]["need_rep"] = 0
    first_no_need["rep_info"]["cause"] = None
    with pytest.raises(TransactionDomainError, match="first enqueue"):
        EnqRequest.from_mapping(first_no_need)


@pytest.mark.envcheck
@pytest.mark.selftest
def test_minimal_legal_transaction_independent_expected_payload():
    request = minimal_direct_enq(slot=5)
    expected = expected_replay_payload(request, 5)
    assert request.lane == 0
    assert 5 % 3 == 2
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
        "replayQueueIdx": 5,
        "forwardDChannel": 0,
        "uncacheReplay": 0,
        "ncReplay": 0,
    }

    # Paired controls distinguish cause/flags rules from a naive priority guess.
    dm = replace(request, rep_info=replace(request.rep_info, cause=CAUSE_DM))
    dm_expected = expected_replay_payload(dm, 5)
    assert dm_expected["entrance"] == 0x02
    assert dm_expected["forwardDChannel"] == 1
    assert dm_expected["uncacheReplay"] == 0

    uncache = replace(
        request,
        nc=1,
        rep_info=replace(request.rep_info, cause=CAUSE_UNCACHE),
    )
    uncache_expected = expected_replay_payload(uncache, 5)
    assert uncache_expected["entrance"] == 0x02
    assert uncache_expected["uncacheReplay"] == 1
    assert uncache_expected["ncReplay"] == 1
    assert uncache_expected["forwardDChannel"] == 0

    ff = replace(request, rep_info=replace(request.rep_info, cause=CAUSE_FF))
    ff_expected = expected_replay_payload(ff, 5)
    assert ff_expected["entrance"] == 0x08

    vector = replace(
        request, isvec=1, aligned_type=5, mask=0x1234
    )
    vector_expected = expected_replay_payload(vector, 5)
    assert vector_expected["accessType_instrType"] == 2
    assert vector_expected["size"] == 5
    assert vector_expected["mask"] == 0x1234

    assert scalar_mask(0x40, 3) == 0x00FF
    assert scalar_mask(0x4F, 1) == 0x8000


@pytest.mark.envcheck
@pytest.mark.selftest
def test_replay_payload_comparison_rejects_single_field_errors():
    request = minimal_direct_enq(slot=5)
    expected = expected_replay_payload(request, 5)
    uid = Uid.from_ptrs(request.rob_idx, request.lq_idx)
    good = ReplayResponse(
        cycle=4,
        lane=2,
        replay_queue_idx=5,
        uid=uid,
        payload=expected,
    )
    assert_replay_payload(good, expected, slot=5, lane=2)

    bad_payload = dict(expected)
    bad_payload["mask"] ^= 1
    bad = ReplayResponse(
        cycle=4, lane=2, replay_queue_idx=5, uid=uid, payload=bad_payload
    )
    with pytest.raises(AssertionError, match="mask expected=255 actual=254"):
        assert_replay_payload(bad, expected, slot=5, lane=2)

    wrong_identity = ReplayResponse(
        cycle=4, lane=1, replay_queue_idx=6, uid=uid, payload=expected
    )
    with pytest.raises(AssertionError, match="lane expected=2 actual=1"):
        assert_replay_payload(wrong_identity, expected, slot=5, lane=2)


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_ledger_distinguishes_offered_accepted_response_and_completion(env):
    await env.reset(high_cycles=1, low_cycles=1)
    base = env.latest_sample
    ledger = LqrTransactionLedger()

    alloc = minimal_alloc(lane=0)
    alloc_inputs, alloc_outputs = _alloc_pins(alloc, slot=7)
    sample0 = _modified_sample(
        base, cycle=0, input_overrides=alloc_inputs, output_overrides=alloc_outputs
    )
    ledger.observe(sample0)
    assert ledger.summary()["accepted"] == 1
    assert ledger.outstanding_slots() == (7,)
    assert ledger.pending_slots() == (7,)

    enq = minimal_direct_enq(slot=7)
    sample1 = _modified_sample(
        base, cycle=1, input_overrides=_enq_pins(enq)
    )
    ledger.observe(sample1, enq_requests={0: enq})
    assert ledger.last_events["enq"][0].accepted
    assert ledger.last_events["enq"][0].kind == "first_enqueue"
    assert ledger.pending_slots() == ()
    assert ledger.outstanding_slots() == (7,)

    expected = expected_replay_payload(enq, 7)
    outputs = {
        f"io_replay_1_bits_{name}": value
        for name, value in expected.items()
    }
    outputs["io_replay_1_valid"] = 1
    sample2 = _modified_sample(
        base,
        cycle=2,
        input_overrides={"io_replay_1_ready": 1},
        output_overrides=outputs,
    )
    ledger.observe(sample2)
    assert ledger.summary()["responses"] == 1
    assert ledger.scheduled_slots() == (7,)
    response = ledger.responses[0]
    assert response.lane == 1 and response.replay_queue_idx == 7
    assert_replay_payload(response, expected, slot=7, lane=1)

    completion = _completion_request(enq)
    sample3 = _modified_sample(
        base, cycle=3, input_overrides=_enq_pins(completion)
    )
    ledger.observe(sample3, enq_requests={0: completion})
    assert ledger.last_events["enq"][0].kind == "completion"
    assert ledger.outstanding_slots() == ()
    assert ledger.summary()["completed"] == 1

    # Valid offer to an unallocated slot is offered but not accepted.
    rejected = minimal_direct_enq(slot=9)
    sample4 = _modified_sample(
        base, cycle=4, input_overrides=_enq_pins(rejected)
    )
    ledger.observe(sample4, enq_requests={0: rejected})
    assert ledger.last_events["enq"][0].offered
    assert not ledger.last_events["enq"][0].accepted
    assert ledger.last_events["enq"][0].kind == "rejected"

    # Reset aborts outstanding state and is not counted as normal completion.
    alloc2 = minimal_alloc(
        lane=1,
        rob_idx=RobPtr(flag=0, value=0x22, is_former=0),
        lq_idx=LqPtr(flag=0, value=0x24),
    )
    inputs2, outputs2 = _alloc_pins(alloc2, slot=8)
    sample5 = _modified_sample(
        base, cycle=5, input_overrides=inputs2, output_overrides=outputs2
    )
    ledger.observe(sample5)
    assert ledger.outstanding_slots() == (8,)
    sample6 = _modified_sample(base, cycle=6, input_overrides={"reset": 1})
    ledger.observe(sample6)
    assert ledger.outstanding_slots() == ()
    assert ledger.summary()["aborted"] == 1
    assert ledger.summary()["completed"] == 1


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_transaction_api_real_env_controls(env):
    await env.reset(high_cycles=1, low_cycles=1)
    assert env.cycle == 2

    alloc_out = await env.alloc(minimal_alloc(lane=0))
    assert alloc_out.accepted(0)
    slot = alloc_out.slot(0)
    assert 0 <= slot < 36
    assert env.obligations()["outstanding_slots"] == [slot]

    # Completion before an accepted enqueue is a sequence error before pins move.
    with pytest.raises(TransactionSequenceError):
        await env.complete(slot)

    request = minimal_direct_enq(slot=slot, lane=0)
    enq_out = await env.offer(request)
    assert enq_out.accepted(0)
    assert enq_out.event(0).kind == "first_enqueue"
    assert env.obligations()["pending_slots"] == []

    # Invalid mapping and duplicate lane offers are rejected before stepping.
    bad_mapping = request.as_dict()
    bad_mapping.pop("rep_info")
    with pytest.raises(TransactionFieldError):
        await env.offer(bad_mapping)
    with pytest.raises(TransactionSequenceError):
        await env.offer(request, request)
    with pytest.raises(TransactionFieldError):
        await env.drive_cycle(ready=(1, 0))

    await env.reset(high_cycles=1, low_cycles=1)
    summary = env.obligations()
    assert summary["outstanding"] == 0
    assert summary["aborted"] >= 1

    # Bounded wait fails cleanly when no response obligation exists.
    with pytest.raises(TransactionTimeoutError):
        await env.receive(timeout_cycles=2)
