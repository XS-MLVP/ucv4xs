"""Real-DUT basic transaction API checks for v_best_offset_prefetch."""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.v_best_offset_prefetch.env import TrainingRequest
from suites.cache.l2.testbenches.v_best_offset_prefetch.model import (
    TEACHER_CANDIDATE_COUNT,
    TEACHER_OFFSETS,
    TEACHER_SCORE_MAX,
)


def _request_fields(request: TrainingRequest) -> dict[str, int]:
    return {
        "tag": request.tag,
        "set_index": request.set_index,
        "need_t": request.need_t,
        "source": request.source,
        "vaddr": request.vaddr,
    }


@pytest.mark.api
@pytest.mark.scenario("S-TRAIN-HANDSHAKE", "S-ISSUE-ADDRESS")
async def test_basic_training_accept_and_first_output(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
):
    """Accept one fresh training after a legal prime and compare its first output."""

    target_vaddr = 0x12345678910
    committed_offset = TEACHER_OFFSETS[39]
    assert committed_offset == 0x20
    committed_signed_offset = (
        committed_offset
        if committed_offset < (1 << 9)
        else committed_offset - (1 << 10)
    )
    prep_vaddr = (target_vaddr - committed_signed_offset) & ((1 << 44) - 1)
    request = TrainingRequest(
        tag=0x13579BDF,
        set_index=0x300,
        need_t=1,
        source=0xA5,
        vaddr=target_vaddr,
    )
    prep_request = TrainingRequest(
        tag=request.tag,
        set_index=request.set_index,
        need_t=request.need_t,
        source=request.source,
        vaddr=prep_vaddr,
    )

    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await v_best_offset_prefetch_env.step(0, io_pfCtrlOfDelayLatency=1)

    # The committed positive test slot probes target_vaddr - offset.  A
    # separate accepted training writes that address into the recent table.
    prep_accepted = await v_best_offset_prefetch_env.offer_training(prep_request, timeout_cycles=16)
    assert prep_accepted.request == prep_request
    await v_best_offset_prefetch_env.step(6)

    # The selected slot first recurs in event 40, then once per 72-event
    # round.  Thirty-one hits saturate its score and commit offset 0x20.
    assert TEACHER_CANDIDATE_COUNT == 72
    assert TEACHER_SCORE_MAX == 31
    hit_slot = TEACHER_OFFSETS.index(committed_offset)
    first_hit_event = hit_slot + 1
    final_hit_event = (
        first_hit_event
        + (TEACHER_SCORE_MAX - 1) * TEACHER_CANDIDATE_COUNT
    )
    streamed = await v_best_offset_prefetch_env.stream_training(
        request,
        accepted_count=final_hit_event - 1,
        timeout_cycles=5000,
    )
    assert len(streamed) == final_hit_event - 1
    assert all(item.request == request for item in streamed)

    # Let the final read response commit the phase, propagate teacher enable,
    # and complete the student's one-cycle insertion state.
    await v_best_offset_prefetch_env.step(6)
    assert v_best_offset_prefetch_env.session_outputs() == []
    assert v_best_offset_prefetch_env.session_tlb_requests() == []

    await v_best_offset_prefetch_env.step(0, io_enable=1)
    offers_before = len(v_best_offset_prefetch_env.session_training_offers())
    acceptances_before = len(v_best_offset_prefetch_env.session_trainings())

    accepted = await v_best_offset_prefetch_env.offer_training(request, timeout_cycles=16)
    offers = v_best_offset_prefetch_env.session_training_offers()
    acceptances = v_best_offset_prefetch_env.session_trainings()
    assert len(offers) == offers_before + 1
    assert len(acceptances) == acceptances_before + 1
    offer = offers[-1]

    v_best_offset_prefetch_ut_check(
        "M-TRAIN-HS-ACCEPT",
        expected={
            "offer_count": 1,
            "acceptance_count": 1,
            "offer_epoch": v_best_offset_prefetch_env.epoch,
            "offer_precedes_acceptance": True,
            "acceptance_within_timeout": True,
            "acceptance_epoch": v_best_offset_prefetch_env.epoch,
            "accepted_ready": 1,
            "request": _request_fields(request),
        },
        actual={
            "offer_count": len(offers) - offers_before,
            "acceptance_count": len(acceptances) - acceptances_before,
            "offer_epoch": offer.epoch,
            "offer_precedes_acceptance": offer.cycle < accepted.cycle,
            "acceptance_within_timeout": accepted.cycle - offer.cycle <= 16,
            "acceptance_epoch": accepted.epoch,
            "accepted_ready": v_best_offset_prefetch_env.decode_output(
                accepted.snapshot, "io_train_ready"
            ),
            "request": _request_fields(accepted.request),
        },
    )

    training_prediction = v_best_offset_prefetch_reference_model.observe_training_edge(
        request,
        ready=1,
        cycle=accepted.cycle,
        issue_offset=committed_offset,
        selected_enable=0,
        teacher_disabled=0,
        enable=1,
        feedback_degree=2,
        issue_gate_conf=2,
        delay_latency=1,
    )
    assert training_prediction.accepted
    assert training_prediction.candidate is not None
    assert training_prediction.candidate.same_page
    assert training_prediction.issue is not None
    assert training_prediction.issue.allowed
    assert training_prediction.admission is not None
    assert training_prediction.admission.admitted
    expected_payload = dict(
        training_prediction.candidate.output_payload
    )

    delivery = await v_best_offset_prefetch_env.receive_output(timeout_cycles=32)
    assert delivery.cycle > accepted.cycle
    assert len(v_best_offset_prefetch_env.session_outputs()) == 1
    assert v_best_offset_prefetch_env.session_tlb_requests() == []

    v_best_offset_prefetch_env.check_output_widths("M-ISSUE-ADDRESS-SAME-PAGE", delivery)
    v_best_offset_prefetch_env.check_output_identity(
        "M-ISSUE-ADDRESS-SAME-PAGE",
        expected_payload,
        delivery,
    )

    consumed = v_best_offset_prefetch_reference_model.observe_output(
        delivery.payload,
        cycle=delivery.cycle,
    )
    assert consumed.uid == training_prediction.admission.uid
    assert consumed.path.value == "same_page"
    assert dict(consumed.payload) == expected_payload

    summary = await v_best_offset_prefetch_env.finish(
        observe_cycles=2,
        expect_output_quiet=True,
    )
    assert summary.reset_count == 1
    assert summary.trainings_offered == len(v_best_offset_prefetch_env.session_training_offers())
    assert summary.trainings_accepted == len(v_best_offset_prefetch_env.session_trainings())
    assert summary.outputs_delivered == 1
    assert summary.tlb_requests_seen == 0
    assert len(v_best_offset_prefetch_env.session_outputs()) == 1
    assert v_best_offset_prefetch_env.session_outputs()[0] == delivery

    model_summary = v_best_offset_prefetch_reference_model.summary(cycle=summary.cycles)
    assert model_summary.accepted_trainings == 1
    assert model_summary.outstanding_candidates == 0
    assert model_summary.outstanding_tlb_requests == 0
