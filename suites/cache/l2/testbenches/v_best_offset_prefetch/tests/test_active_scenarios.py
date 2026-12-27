"""Real-DUT implementation of active verification scenarios (batch 1)."""

from __future__ import annotations

from typing import Any, Mapping

import pytest

from suites.cache.l2.testbenches.v_best_offset_prefetch.coverage import sample_checkpoint
from suites.cache.l2.testbenches.v_best_offset_prefetch.env import (
    OUTPUT_PAYLOAD_WIDTHS,
    TlbResponse,
    TrainingRequest,
)
from suites.cache.l2.testbenches.v_best_offset_prefetch.model import (
    CandidatePath,
    TEACHER_CANDIDATE_COUNT,
    TEACHER_OFFSETS,
    TEACHER_SCORE_MAX,
    TlbDisposition,
    mask_for,
    predict_candidate_for_request,
    predict_output_payload,
    recent_key_from_26bit,
    recent_probe_key,
    recent_write_key,
    sign_extend,
    wrap_bits,
)
from suites.cache.l2.testbenches.v_best_offset_prefetch.tests.scenario_helpers import (
    delay_entry_limit,
    drain_outputs,
    mbist_cycle,
    mbist_idle,
    mbist_read,
    mbist_write,
    MBIST_TARGETS,
    prime_teacher_offset,
    recent_stored_value,
    request,
    send_response_for_request,
    wait_for_new_tlb_request,
    wait_until_output_valid,
)


def _payload_sort_key(payload: Mapping[str, int]) -> tuple[int, ...]:
    return (
        payload["io_req_bits_vaddr"],
        payload["io_req_bits_tag"],
        payload["io_req_bits_set"],
        payload["io_req_bits_needT"],
        payload["io_req_bits_source"],
        payload["io_req_bits_cdpPfDepth"],
    )


def _plain_payload(payload: Mapping[str, int]) -> dict[str, int]:
    return {name: int(value) for name, value in payload.items()}


async def _issue_cross_page(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    *,
    vaddr: int,
    issue_offset: int,
    source: int,
):
    item = request(vaddr, source=source)
    before = len(v_best_offset_prefetch_env.session_tlb_requests())
    accepted = await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)
    observation = v_best_offset_prefetch_reference_model.observe_training_edge(
        item,
        ready=1,
        cycle=accepted.cycle,
        issue_offset=issue_offset,
        enable=1,
        feedback_degree=2,
        delay_latency=1023,
    )
    assert observation.admission is not None
    assert observation.admission.admitted
    assert observation.admission.uid is not None
    tlb_request = await wait_for_new_tlb_request(
        v_best_offset_prefetch_env,
        before_count=before,
        timeout_cycles=32,
    )
    return item, observation, observation.admission.uid, tlb_request


@pytest.mark.scenario("S-ISSUE-ADDRESS")
async def test_issue_address_cross_page(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
):
    """Observe the positive-offset 4 KiB boundary route through the real TLB path."""

    committed_offset = await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    # 0x30 lines remain in the 64-line page; +0x20 crosses the boundary.
    base_vaddr = 0x123456789F0
    item, observation, uid, tlb_request = await _issue_cross_page(
        v_best_offset_prefetch_env,
        v_best_offset_prefetch_reference_model,
        vaddr=base_vaddr,
        issue_offset=committed_offset,
        source=0xA5,
    )
    prediction = observation.candidate
    assert prediction is not None
    assert prediction.path if hasattr(prediction, "path") else True
    assert prediction.same_page is False

    actual_vaddr = tlb_request.vaddr if tlb_request is not None else None
    actual_request_count = len(v_best_offset_prefetch_env.session_tlb_requests())
    output_payload = None
    if tlb_request is not None:
        consumed = v_best_offset_prefetch_reference_model.observe_tlb_request(
            tlb_request.vaddr,
            cycle=tlb_request.cycle,
        )
        assert consumed.uid == uid
        response = TlbResponse(
            paddr=0x000123450000,
            pbmt=0,
            miss=0,
            gpf_ld=0,
            pf_ld=0,
            af_ld=0,
            pmp_ld=0,
            pmp_mmio=0,
        )
        exchange = await send_response_for_request(v_best_offset_prefetch_env, tlb_request, response)
        decision = v_best_offset_prefetch_reference_model.resolve_tlb_response(
            uid,
            response,
            cycle=exchange.response_cycle,
        )
        assert decision.disposition is TlbDisposition.KEEP
        deliveries = await drain_outputs(v_best_offset_prefetch_env, expected_count=1, timeout_cycles=32)
        if deliveries:
            output_payload = _plain_payload(deliveries[0].payload)
            v_best_offset_prefetch_reference_model.observe_output(
                deliveries[0].payload,
                cycle=deliveries[0].cycle,
            )
    await v_best_offset_prefetch_env.step(4)

    expected_payload = predict_output_payload(
        prediction.vaddr,
        0x000123450000,
        need_t=item.need_t,
        source=item.source,
    )
    v_best_offset_prefetch_ut_check(
        "M-ISSUE-ADDRESS-CROSS-PAGE",
        expected={
            "path": CandidatePath.TLB.value,
            "tlb_request_count": 1,
            "tlb_request_vaddr": prediction.vaddr,
            "low_six_zero": 0,
            "output_payload": _plain_payload(expected_payload),
        },
        actual={
            "path": (
                CandidatePath.TLB.value
                if actual_request_count == 1
                else "unexpected"
            ),
            "tlb_request_count": actual_request_count,
            "tlb_request_vaddr": actual_vaddr,
            "low_six_zero": None if actual_vaddr is None else actual_vaddr & 0x3F,
            "output_payload": output_payload,
        },
    )
    sample_checkpoint(
        "CK-ISSUE-ADDRESS",
        {
            "page_path": "cross_page_tlb",
            "offset_sign": "positive",
        },
        metadata={"node": "test_issue_address_cross_page", "offset": committed_offset},
    )


@pytest.mark.parametrize(
    (
        "case_name",
        "committed_offset",
        "base_vaddr",
        "expected_page_path",
        "expected_offset_sign",
        "matrix_id",
    ),
    (
        (
            "same-positive",
            0x020,
            0x12345678910,
            "same_page_direct",
            "positive",
            "M-ISSUE-ADDRESS-SAME-PAGE",
        ),
        (
            "same-negative",
            0x3DC,
            0x12345678A30,
            "same_page_direct",
            "negative",
            "M-ISSUE-ADDRESS-SAME-PAGE",
        ),
        (
            "cross-negative",
            0x3DC,
            0x12345678910,
            "cross_page_tlb",
            "negative",
            "M-ISSUE-ADDRESS-CROSS-PAGE",
        ),
    ),
)
@pytest.mark.scenario("S-ISSUE-ADDRESS")
async def test_issue_address_offset_classes(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
    case_name: str,
    committed_offset: int,
    base_vaddr: int,
    expected_page_path: str,
    expected_offset_sign: str,
    matrix_id: str,
):
    """Exercise signed offsets on both sides of the 4 KiB page boundary."""

    await prime_teacher_offset(v_best_offset_prefetch_env, committed_offset=committed_offset)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    item = request(base_vaddr, source=0x5A if expected_offset_sign == "positive" else 0x5B)
    before_tlb_requests = len(v_best_offset_prefetch_env.session_tlb_requests())
    accepted = await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)
    observation = v_best_offset_prefetch_reference_model.observe_training_edge(
        item,
        ready=1,
        cycle=accepted.cycle,
        issue_offset=committed_offset,
        enable=1,
        feedback_degree=2,
        delay_latency=1023,
    )
    assert observation.candidate is not None
    assert observation.admission is not None
    assert observation.admission.admitted
    prediction = observation.candidate
    expected_same_page = expected_page_path == "same_page_direct"
    assert prediction.same_page is expected_same_page

    if expected_same_page:
        deliveries = await drain_outputs(v_best_offset_prefetch_env, expected_count=1, timeout_cycles=40)
        await v_best_offset_prefetch_env.step(8, io_req_ready=0)
        actual_tlb_count = len(v_best_offset_prefetch_env.session_tlb_requests()) - before_tlb_requests
        output_payload = (
            _plain_payload(deliveries[0].payload) if deliveries else None
        )
        expected_payload = _plain_payload(prediction.output_payload)
        v_best_offset_prefetch_ut_check(
            matrix_id,
            expected={
                "path": "same_page_direct",
                "tlb_request_count": 0,
                "output_payload": expected_payload,
            },
            actual={
                "path": (
                    "same_page_direct"
                    if actual_tlb_count == 0 and output_payload is not None
                    else "unexpected"
                ),
                "tlb_request_count": actual_tlb_count,
                "output_payload": output_payload,
            },
        )
    else:
        tlb_request = await wait_for_new_tlb_request(
            v_best_offset_prefetch_env,
            before_count=before_tlb_requests,
            timeout_cycles=32,
        )
        actual_vaddr = tlb_request.vaddr if tlb_request is not None else None
        actual_request_count = len(v_best_offset_prefetch_env.session_tlb_requests()) - before_tlb_requests
        output_payload = None
        if tlb_request is not None:
            consumed = v_best_offset_prefetch_reference_model.observe_tlb_request(
                tlb_request.vaddr,
                cycle=tlb_request.cycle,
            )
            assert consumed.uid == observation.admission.uid
            response = TlbResponse(
                paddr=0x000123450000,
                pbmt=0,
                miss=0,
                gpf_ld=0,
                pf_ld=0,
                af_ld=0,
                pmp_ld=0,
                pmp_mmio=0,
            )
            exchange = await send_response_for_request(v_best_offset_prefetch_env, tlb_request, response)
            decision = v_best_offset_prefetch_reference_model.resolve_tlb_response(
                observation.admission.uid,
                response,
                cycle=exchange.response_cycle,
            )
            assert decision.disposition is TlbDisposition.KEEP
            deliveries = await drain_outputs(v_best_offset_prefetch_env, expected_count=1, timeout_cycles=32)
            if deliveries:
                output_payload = _plain_payload(deliveries[0].payload)
                v_best_offset_prefetch_reference_model.observe_output(
                    deliveries[0].payload,
                    cycle=deliveries[0].cycle,
                )
        await v_best_offset_prefetch_env.step(4)
        expected_payload = _plain_payload(
            predict_output_payload(
                prediction.vaddr,
                0x000123450000,
                need_t=item.need_t,
                source=item.source,
            )
        )
        v_best_offset_prefetch_ut_check(
            matrix_id,
            expected={
                "path": CandidatePath.TLB.value,
                "tlb_request_count": 1,
                "tlb_request_vaddr": prediction.vaddr,
                "low_six_zero": 0,
                "output_payload": expected_payload,
            },
            actual={
                "path": (
                    CandidatePath.TLB.value
                    if actual_request_count == 1
                    else "unexpected"
                ),
                "tlb_request_count": actual_request_count,
                "tlb_request_vaddr": actual_vaddr,
                "low_six_zero": None if actual_vaddr is None else actual_vaddr & 0x3F,
                "output_payload": output_payload,
            },
        )

    sample_checkpoint(
        "CK-ISSUE-ADDRESS",
        {
            "page_path": expected_page_path,
            "offset_sign": expected_offset_sign,
        },
        metadata={
            "node": f"test_issue_address_offset_classes[{case_name}]",
            "offset": committed_offset,
            "base_vaddr": base_vaddr,
        },
    )


@pytest.mark.scenario("S-OUTPUT-STABILITY")
async def test_output_backpressure_does_not_consume(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
):
    """Hold a valid output stalled for two edges, then consume exactly once."""

    committed_offset = await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    item = request(0x12345678040, source=0x51)
    accepted = await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)
    observation = v_best_offset_prefetch_reference_model.observe_training_edge(
        item,
        ready=1,
        cycle=accepted.cycle,
        issue_offset=committed_offset,
        enable=1,
        feedback_degree=2,
        delay_latency=1023,
    )
    assert observation.candidate is not None
    assert observation.admission is not None and observation.admission.admitted
    expected_payload = _plain_payload(observation.candidate.output_payload)

    valid_seen = await wait_until_output_valid(v_best_offset_prefetch_env, timeout_cycles=32)
    before_stall = len(v_best_offset_prefetch_env.session_outputs())
    stall_snapshots = []
    for _ in range(2):
        snapshot = await v_best_offset_prefetch_env.step(1, io_req_ready=0)
        stall_snapshots.append(snapshot)
    outputs_during_stall = len(v_best_offset_prefetch_env.session_outputs()) - before_stall
    stalled_valid = [
        v_best_offset_prefetch_env.decode_output(snapshot, "io_req_valid")
        for snapshot in stall_snapshots
    ]

    resume_snapshot = await v_best_offset_prefetch_env.step(1, io_req_ready=1)
    await v_best_offset_prefetch_env.step(0, io_req_ready=0)
    after_resume = v_best_offset_prefetch_env.session_outputs()
    first_resume_handshakes = len(after_resume) - before_stall
    await v_best_offset_prefetch_env.step(2, io_req_ready=0)
    quiet_snapshot = v_best_offset_prefetch_env.last_snapshot

    delivered_payload = (
        _plain_payload(after_resume[0].payload) if after_resume else None
    )
    v_best_offset_prefetch_ut_check(
        "M-OUTPUT-BP-NOCONSUME",
        expected={
            "valid_seen": True,
            "stall_edges": 2,
            "stalled_valid": [1, 1],
            "outputs_during_stall": 0,
            "first_resume_handshakes": 1,
            "quiet_after_consume": 0,
            "payload": expected_payload,
        },
        actual={
            "valid_seen": valid_seen,
            "stall_edges": len(stall_snapshots),
            "stalled_valid": stalled_valid,
            "outputs_during_stall": outputs_during_stall,
            "first_resume_handshakes": first_resume_handshakes,
            "quiet_after_consume": v_best_offset_prefetch_env.decode_output(
                quiet_snapshot, "io_req_valid"
            ),
            "payload": delivered_payload,
        },
    )
    if after_resume:
        v_best_offset_prefetch_reference_model.observe_output(
            after_resume[0].payload,
            cycle=after_resume[0].cycle,
        )

    sample_checkpoint(
        "CK-OUTPUT-BACKPRESSURE",
        {
            "backpressure_phase": "stalled",
            "consume_effect": "no_consume",
        },
        metadata={
            "node": "test_output_backpressure_does_not_consume",
            "valid_during_resume": v_best_offset_prefetch_env.decode_output(
                resume_snapshot, "io_req_valid"
            ),
        },
    )
    sample_checkpoint(
        "CK-OUTPUT-BACKPRESSURE",
        {
            "backpressure_phase": "resumed",
            "consume_effect": "single_consume",
        },
        metadata={
            "node": "test_output_backpressure_does_not_consume",
            "stall_payloads": [
                _plain_payload(
                    {
                        name: snapshot[name].as_int()
                        for name in OUTPUT_PAYLOAD_WIDTHS
                    }
                )
                for snapshot in stall_snapshots
            ],
        },
    )


@pytest.mark.scenario("S-REQ-OUTPUT")
async def test_request_output_identity_and_ready(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
):
    """Drain four eligible identities under ready=0 then ready=1."""

    committed_offset = await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    items = [
        request(0x12345678000 + index, source=0x60 + index)
        for index in range(1, 5)
    ]
    expected_payloads = []
    for item in items:
        accepted = await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)
        observation = v_best_offset_prefetch_reference_model.observe_training_edge(
            item,
            ready=1,
            cycle=accepted.cycle,
            issue_offset=committed_offset,
            enable=1,
            feedback_degree=2,
            delay_latency=1023,
        )
        assert observation.candidate is not None
        assert observation.admission is not None and observation.admission.admitted
        expected_payloads.append(
            _plain_payload(observation.candidate.output_payload)
        )

    valid_seen = await wait_until_output_valid(v_best_offset_prefetch_env, timeout_cycles=32)
    before_stall = len(v_best_offset_prefetch_env.session_outputs())
    for _ in range(2):
        await v_best_offset_prefetch_env.step(1, io_req_ready=0)
    stall_consumed = len(v_best_offset_prefetch_env.session_outputs()) - before_stall

    deliveries = await drain_outputs(v_best_offset_prefetch_env, expected_count=4, timeout_cycles=64)
    await v_best_offset_prefetch_env.step(2, io_req_ready=0)
    quiet_valid = v_best_offset_prefetch_env.decode_output(v_best_offset_prefetch_env.last_snapshot, "io_req_valid")

    actual_payloads = [_plain_payload(item.payload) for item in deliveries]
    expected_sorted = sorted(expected_payloads, key=_payload_sort_key)
    actual_sorted = sorted(actual_payloads, key=_payload_sort_key)
    sampled_widths = [
        {
            name: int(item.sampled_widths[name])
            for name in OUTPUT_PAYLOAD_WIDTHS
        }
        for item in deliveries
    ]
    expected_widths = [dict(OUTPUT_PAYLOAD_WIDTHS)] * len(deliveries)
    v_best_offset_prefetch_ut_check(
        "M-REQ-OUTPUT-IDENTITY",
        expected={
            "payloads": expected_sorted,
            "payload_widths": expected_widths,
            "cdp_pf_depth": [0] * len(expected_sorted),
        },
        actual={
            "payloads": actual_sorted,
            "payload_widths": sampled_widths,
            "cdp_pf_depth": [
                payload["io_req_bits_cdpPfDepth"] for payload in actual_sorted
            ],
        },
    )
    v_best_offset_prefetch_ut_check(
        "M-REQ-OUTPUT-READY",
        expected={
            "valid_seen": True,
            "stall_consumed": 0,
            "handshake_count": 4,
            "quiet_after_drain": 0,
        },
        actual={
            "valid_seen": valid_seen,
            "stall_consumed": stall_consumed,
            "handshake_count": len(deliveries),
            "quiet_after_drain": quiet_valid,
        },
    )
    for delivery in deliveries:
        v_best_offset_prefetch_reference_model.observe_output(delivery.payload, cycle=delivery.cycle)

    sample_checkpoint(
        "CK-REQ-OUTPUT",
        {
            "output_event": "ready_zero_no_consume",
            "delivery_effect": "none_when_stalled",
        },
        metadata={"node": "test_request_output_identity_and_ready"},
    )
    for delivery in deliveries:
        sample_checkpoint(
            "CK-REQ-OUTPUT",
            {
                "output_event": "identity_delivered",
                "delivery_effect": "one_for_handshake",
                "identity_fields": "full_identity_matched",
                "cdp_pf_depth": "zero",
            },
            metadata={
                "node": "test_request_output_identity_and_ready",
                "cycle": delivery.cycle,
            },
        )


@pytest.mark.scenario("S-REQ-ACCEPT")
async def test_request_accept_capacity_and_dedup(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
):
    """Exercise 16-entry capacity, same-page drop, and full-key drop."""

    committed_offset = await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )

    unique_items = [
        request(((0x100 + index) << 6) + 4, source=0x70 + index)
        for index in range(17)
    ]
    accepted = await v_best_offset_prefetch_env.stream_training_sequence(
        unique_items,
        timeout_cycles=256,
    )
    expected_capacity_payloads = []
    for event in accepted:
        observation = v_best_offset_prefetch_reference_model.observe_training_edge(
            event.request,
            ready=1,
            cycle=event.cycle,
            issue_offset=committed_offset,
            enable=1,
            feedback_degree=2,
            delay_latency=1023,
        )
        if observation.candidate is not None and observation.admission is not None:
            if observation.admission.admitted:
                expected_capacity_payloads.append(
                    _plain_payload(observation.candidate.output_payload)
                )

    await wait_until_output_valid(v_best_offset_prefetch_env, timeout_cycles=32)
    capacity_deliveries = await drain_outputs(
        v_best_offset_prefetch_env,
        expected_count=16,
        timeout_cycles=128,
    )
    await v_best_offset_prefetch_env.step(2, io_req_ready=0)
    capacity_actual = [
        _plain_payload(delivery.payload) for delivery in capacity_deliveries
    ]
    for delivery in capacity_deliveries:
        v_best_offset_prefetch_reference_model.observe_output(delivery.payload, cycle=delivery.cycle)

    # Two accepted training cycles back-to-back on one page: second candidate
    # must be dropped by the page-continuity rule.
    same_page_item = request((0x400 << 6) + 8, source=0x91)
    same_page_events = await v_best_offset_prefetch_env.stream_training(
        same_page_item,
        accepted_count=2,
        timeout_cycles=64,
    )
    same_page_expected = None
    for event in same_page_events:
        observation = v_best_offset_prefetch_reference_model.observe_training_edge(
            event.request,
            ready=1,
            cycle=event.cycle,
            issue_offset=committed_offset,
            enable=1,
            feedback_degree=2,
            delay_latency=1023,
        )
        if observation.candidate is not None and observation.admission is not None:
            if observation.admission.admitted:
                same_page_expected = _plain_payload(
                    observation.candidate.output_payload
                )
    same_page_deliveries = await drain_outputs(
        v_best_offset_prefetch_env,
        expected_count=1,
        timeout_cycles=64,
    )
    await v_best_offset_prefetch_env.step(2, io_req_ready=0)
    for delivery in same_page_deliveries:
        v_best_offset_prefetch_reference_model.observe_output(delivery.payload, cycle=delivery.cycle)

    # Same complete key on non-consecutive cycles must be dropped as an active
    # duplicate.
    full_key_item = request((0x500 << 6) + 9, source=0x92)
    full_key_events = [
        await v_best_offset_prefetch_env.offer_training(full_key_item, timeout_cycles=32)
        for _ in range(2)
    ]
    full_key_expected = None
    for event in full_key_events:
        observation = v_best_offset_prefetch_reference_model.observe_training_edge(
            event.request,
            ready=1,
            cycle=event.cycle,
            issue_offset=committed_offset,
            enable=1,
            feedback_degree=2,
            delay_latency=1023,
        )
        if observation.candidate is not None and observation.admission is not None:
            if observation.admission.admitted:
                full_key_expected = _plain_payload(
                    observation.candidate.output_payload
                )
    full_key_deliveries = await drain_outputs(
        v_best_offset_prefetch_env,
        expected_count=1,
        timeout_cycles=64,
    )
    await v_best_offset_prefetch_env.step(2, io_req_ready=0)
    for delivery in full_key_deliveries:
        v_best_offset_prefetch_reference_model.observe_output(delivery.payload, cycle=delivery.cycle)

    expected_sorted = sorted(
        expected_capacity_payloads, key=_payload_sort_key
    )
    actual_sorted = sorted(capacity_actual, key=_payload_sort_key)
    v_best_offset_prefetch_ut_check(
        "M-REQ-ACCEPT-UNIQUE",
        expected={
            "requested_unique": 16,
            "delivered_unique": 16,
            "payloads": expected_sorted,
        },
        actual={
            "requested_unique": len(unique_items[:16]),
            "delivered_unique": len(capacity_deliveries),
            "payloads": actual_sorted,
        },
    )
    v_best_offset_prefetch_ut_check(
        "M-REQ-ACCEPT-DROP",
        expected={
            "capacity_17_delivered": 16,
            "same_page_requested": 2,
            "same_page_delivered": 1,
            "same_page_payload": same_page_expected,
            "full_key_requested": 2,
            "full_key_delivered": 1,
            "full_key_payload": full_key_expected,
        },
        actual={
            "capacity_17_delivered": len(capacity_deliveries),
            "same_page_requested": len(same_page_events),
            "same_page_delivered": len(same_page_deliveries),
            "same_page_payload": (
                _plain_payload(same_page_deliveries[0].payload)
                if same_page_deliveries
                else None
            ),
            "full_key_requested": len(full_key_events),
            "full_key_delivered": len(full_key_deliveries),
            "full_key_payload": (
                _plain_payload(full_key_deliveries[0].payload)
                if full_key_deliveries
                else None
            ),
        },
    )

    for case in ("unique_1_to_16", "same_page_drop", "same_full_key_drop"):
        sample_checkpoint(
            "CK-REQ-DEDUP",
            {
                "dedup_case": case,
                "delivery_effect": "once" if case == "unique_1_to_16" else "none",
            },
            metadata={"node": "test_request_accept_capacity_and_dedup"},
        )
    sample_checkpoint(
        "CK-REQ-DEDUP",
        {
            "dedup_case": "capacity_17_drop",
            "delivery_effect": "none",
        },
        metadata={"node": "test_request_accept_capacity_and_dedup"},
    )


@pytest.mark.scenario("S-REQ-TLB-FILTER")
async def test_request_tlb_filter_and_replay(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
):
    """Check direct, translation, filtering, and first/second-miss replay paths."""

    committed_offset = await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )

    # Direct same-page path emits no TLB request.
    direct_item = request(0x12345678100, source=0x41)
    direct_before_tlb = len(v_best_offset_prefetch_env.session_tlb_requests())
    direct_accept = await v_best_offset_prefetch_env.offer_training(direct_item, timeout_cycles=32)
    direct_obs = v_best_offset_prefetch_reference_model.observe_training_edge(
        direct_item,
        ready=1,
        cycle=direct_accept.cycle,
        issue_offset=committed_offset,
        enable=1,
        feedback_degree=2,
        delay_latency=1023,
    )
    direct_deliveries = await drain_outputs(
        v_best_offset_prefetch_env,
        expected_count=1,
        timeout_cycles=32,
    )
    await v_best_offset_prefetch_env.step(2, io_req_ready=0)
    direct_tlb_delta = len(v_best_offset_prefetch_env.session_tlb_requests()) - direct_before_tlb
    assert direct_obs.candidate is not None
    direct_expected = _plain_payload(direct_obs.candidate.output_payload)
    direct_actual = (
        _plain_payload(direct_deliveries[0].payload)
        if direct_deliveries
        else None
    )
    if direct_deliveries:
        v_best_offset_prefetch_reference_model.observe_output(
            direct_deliveries[0].payload,
            cycle=direct_deliveries[0].cycle,
        )
    v_best_offset_prefetch_ut_check(
        "M-REQ-TLB-PATH-PAGE",
        expected={
            "route": "direct_no_tlb",
            "tlb_requests": 0,
            "payload": direct_expected,
        },
        actual={
            "route": "direct_no_tlb" if direct_tlb_delta == 0 else "unexpected_tlb",
            "tlb_requests": direct_tlb_delta,
            "payload": direct_actual,
        },
    )

    filter_cases = [
        (
            "normal_translate",
            TlbResponse(0x000120000000, 0, 0, 0, 0, 0, 0, 0),
            "tlb_translated",
        ),
        (
            "gpf_filter",
            TlbResponse(0x000120010000, 0, 0, 1, 0, 0, 0, 0),
            "tlb_filtered",
        ),
        (
            "pf_filter",
            TlbResponse(0x000120020000, 0, 0, 0, 1, 0, 0, 0),
            "tlb_filtered",
        ),
        (
            "af_filter",
            TlbResponse(0x000120030000, 0, 0, 0, 0, 1, 0, 0),
            "tlb_filtered",
        ),
        (
            "pmp_load_filter",
            TlbResponse(0x000120040000, 0, 0, 0, 0, 0, 1, 0),
            "tlb_filtered",
        ),
        (
            "pmp_mmio_filter",
            TlbResponse(0x000120050000, 0, 0, 0, 0, 0, 0, 1),
            "tlb_filtered",
        ),
        (
            "pbmt0_keep",
            TlbResponse(0x000120060000, 0, 0, 0, 0, 0, 0, 0),
            "tlb_translated",
        ),
        (
            "pbmt1_filter",
            TlbResponse(0x000120070000, 1, 0, 0, 0, 0, 0, 0),
            "tlb_filtered",
        ),
        (
            "pbmt2_filter",
            TlbResponse(0x000120080000, 2, 0, 0, 0, 0, 0, 0),
            "tlb_filtered",
        ),
        (
            "pbmt3_keep",
            TlbResponse(0x000120090000, 3, 0, 0, 0, 0, 0, 0),
            "tlb_translated",
        ),
    ]
    expected_filter_results: dict[str, Any] = {}
    actual_filter_results: dict[str, Any] = {}
    for index, (name, response, route) in enumerate(filter_cases):
        item, observation, uid, tlb_request = await _issue_cross_page(
            v_best_offset_prefetch_env,
            v_best_offset_prefetch_reference_model,
            vaddr=((0x300 + index) << 6) + 0x3C,
            issue_offset=committed_offset,
            source=0x42 + index,
        )
        assert observation.candidate is not None
        if tlb_request is None:
            expected_filter_results[name] = "missing_request"
            actual_filter_results[name] = None
            continue
        v_best_offset_prefetch_reference_model.observe_tlb_request(
            tlb_request.vaddr,
            cycle=tlb_request.cycle,
        )
        exchange = await send_response_for_request(v_best_offset_prefetch_env, tlb_request, response)
        decision = v_best_offset_prefetch_reference_model.resolve_tlb_response(
            uid,
            response,
            cycle=exchange.response_cycle,
        )
        expected_payload = (
            _plain_payload(
                predict_output_payload(
                    observation.candidate.vaddr,
                    decision.paddr,
                    need_t=observation.candidate.need_t,
                    source=observation.candidate.source,
                )
            )
            if decision.disposition is TlbDisposition.KEEP
            else None
        )
        expected_filter_results[name] = {
            "route": route,
            "payload": expected_payload,
        }
        if decision.disposition is TlbDisposition.KEEP:
            deliveries = await drain_outputs(
                v_best_offset_prefetch_env,
                expected_count=1,
                timeout_cycles=32,
            )
            actual_payload = (
                _plain_payload(deliveries[0].payload)
                if deliveries
                else None
            )
            if deliveries:
                v_best_offset_prefetch_reference_model.observe_output(
                    deliveries[0].payload,
                    cycle=deliveries[0].cycle,
                )
            actual_filter_results[name] = {
                "route": "tlb_translated" if deliveries else "missing_output",
                "payload": actual_payload,
            }
        else:
            before_quiet = len(v_best_offset_prefetch_env.session_outputs())
            await v_best_offset_prefetch_env.step(8, io_req_ready=0)
            quiet_outputs = len(v_best_offset_prefetch_env.session_outputs()) - before_quiet
            actual_filter_results[name] = {
                "route": "tlb_filtered" if quiet_outputs == 0 else "unexpected_output",
                "payload": None,
            }

    v_best_offset_prefetch_ut_check(
        "M-REQ-TLB-PATH-FILTER",
        expected=expected_filter_results,
        actual=actual_filter_results,
    )

    # First miss must produce one replay request, then a successful response
    # produces exactly one physical output.
    before_first_replay_tlb = len(v_best_offset_prefetch_env.session_tlb_requests())
    first_item, first_obs, first_uid, first_tlb = await _issue_cross_page(
        v_best_offset_prefetch_env,
        v_best_offset_prefetch_reference_model,
        vaddr=(0x380 << 6) + 0x3C,
        issue_offset=committed_offset,
        source=0x71,
    )
    assert first_obs.candidate is not None
    replay_expected_payload = None
    replay_request_count = 0
    replay_output_count = 0
    if first_tlb is not None:
        before_replay_tlb = len(v_best_offset_prefetch_env.session_tlb_requests())
        v_best_offset_prefetch_reference_model.observe_tlb_request(
            first_tlb.vaddr,
            cycle=first_tlb.cycle,
        )
        first_miss = TlbResponse(0, 0, 1, 0, 0, 0, 0, 0)
        first_exchange = await send_response_for_request(
            v_best_offset_prefetch_env, first_tlb, first_miss
        )
        first_decision = v_best_offset_prefetch_reference_model.resolve_tlb_response(
            first_uid,
            first_miss,
            cycle=first_exchange.response_cycle,
        )
        assert first_decision.disposition is TlbDisposition.REPLAY
        replay_tlb = await wait_for_new_tlb_request(
            v_best_offset_prefetch_env,
            before_count=before_replay_tlb,
            timeout_cycles=32,
        )
        if replay_tlb is not None:
            v_best_offset_prefetch_reference_model.observe_tlb_request(
                replay_tlb.vaddr,
                cycle=replay_tlb.cycle,
            )
            replay_success = TlbResponse(
                0x000130000000, 0, 0, 0, 0, 0, 0, 0
            )
            replay_exchange = await send_response_for_request(
                v_best_offset_prefetch_env, replay_tlb, replay_success
            )
            replay_decision = v_best_offset_prefetch_reference_model.resolve_tlb_response(
                first_uid,
                replay_success,
                cycle=replay_exchange.response_cycle,
            )
            assert replay_decision.disposition is TlbDisposition.KEEP
            replay_deliveries = await drain_outputs(
                v_best_offset_prefetch_env,
                expected_count=1,
                timeout_cycles=32,
            )
            replay_output_count = len(replay_deliveries)
            replay_request_count = (
                len(v_best_offset_prefetch_env.session_tlb_requests()) - before_first_replay_tlb
            )
            if replay_deliveries:
                replay_expected_payload = _plain_payload(
                    replay_deliveries[0].payload
                )
                v_best_offset_prefetch_reference_model.observe_output(
                    replay_deliveries[0].payload,
                    cycle=replay_deliveries[0].cycle,
                )
    expected_replay_payload = _plain_payload(
        predict_output_payload(
            first_obs.candidate.vaddr,
            0x000130000000,
            need_t=first_obs.candidate.need_t,
            source=first_obs.candidate.source,
        )
    )
    v_best_offset_prefetch_ut_check(
        "M-REQ-MISS-REPLAY-FIRST",
        expected={
            "request_count": 2,
            "output_count": 1,
            "payload": expected_replay_payload,
        },
        actual={
            "request_count": replay_request_count,
            "output_count": replay_output_count,
            "payload": replay_expected_payload,
        },
    )

    # Second miss must drop the slot and still allow an unrelated same-page
    # control request to complete.
    before_second_replay_tlb = len(v_best_offset_prefetch_env.session_tlb_requests())
    second_item, second_obs, second_uid, second_tlb = await _issue_cross_page(
        v_best_offset_prefetch_env,
        v_best_offset_prefetch_reference_model,
        vaddr=(0x390 << 6) + 0x3C,
        issue_offset=committed_offset,
        source=0x72,
    )
    second_request_count = 0
    second_output_count = 0
    control_output_count = 0
    control_payload = None
    if second_tlb is not None:
        before_replay_tlb = len(v_best_offset_prefetch_env.session_tlb_requests())
        v_best_offset_prefetch_reference_model.observe_tlb_request(
            second_tlb.vaddr,
            cycle=second_tlb.cycle,
        )
        miss = TlbResponse(0, 0, 1, 0, 0, 0, 0, 0)
        miss_exchange = await send_response_for_request(v_best_offset_prefetch_env, second_tlb, miss)
        miss_decision = v_best_offset_prefetch_reference_model.resolve_tlb_response(
            second_uid,
            miss,
            cycle=miss_exchange.response_cycle,
        )
        assert miss_decision.disposition is TlbDisposition.REPLAY
        replay_tlb = await wait_for_new_tlb_request(
            v_best_offset_prefetch_env,
            before_count=before_replay_tlb,
            timeout_cycles=32,
        )
        if replay_tlb is not None:
            v_best_offset_prefetch_reference_model.observe_tlb_request(
                replay_tlb.vaddr,
                cycle=replay_tlb.cycle,
            )
            second_miss_exchange = await send_response_for_request(
                v_best_offset_prefetch_env, replay_tlb, miss
            )
            second_decision = v_best_offset_prefetch_reference_model.resolve_tlb_response(
                second_uid,
                miss,
                cycle=second_miss_exchange.response_cycle,
            )
            assert second_decision.disposition is TlbDisposition.DROP
            before_quiet = len(v_best_offset_prefetch_env.session_outputs())
            await v_best_offset_prefetch_env.step(8, io_req_ready=0)
            second_output_count = len(v_best_offset_prefetch_env.session_outputs()) - before_quiet
            second_request_count = (
                len(v_best_offset_prefetch_env.session_tlb_requests()) - before_second_replay_tlb
            )

    control_item = request((0x3A0 << 6) + 4, source=0x73)
    control_accept = await v_best_offset_prefetch_env.offer_training(control_item, timeout_cycles=32)
    control_obs = v_best_offset_prefetch_reference_model.observe_training_edge(
        control_item,
        ready=1,
        cycle=control_accept.cycle,
        issue_offset=committed_offset,
        enable=1,
        feedback_degree=2,
        delay_latency=1023,
    )
    control_deliveries = await drain_outputs(
        v_best_offset_prefetch_env,
        expected_count=1,
        timeout_cycles=32,
    )
    control_output_count = len(control_deliveries)
    if control_deliveries:
        control_payload = _plain_payload(control_deliveries[0].payload)
        v_best_offset_prefetch_reference_model.observe_output(
            control_deliveries[0].payload,
            cycle=control_deliveries[0].cycle,
        )
    assert control_obs.candidate is not None
    expected_control_payload = _plain_payload(
        control_obs.candidate.output_payload
    )
    v_best_offset_prefetch_ut_check(
        "M-REQ-MISS-REPLAY-SECOND",
        expected={
            "request_count": 2,
            "dropped_output_count": 0,
            "control_output_count": 1,
            "control_payload": expected_control_payload,
        },
        actual={
            "request_count": second_request_count,
            "dropped_output_count": second_output_count,
            "control_output_count": control_output_count,
            "control_payload": control_payload,
        },
    )

    sample_checkpoint(
        "CK-REQ-TLB-PATH",
        {
            "path_case": "same_page_direct",
            "route_result": "direct_no_tlb",
        },
        metadata={"node": "test_request_tlb_filter_and_replay"},
    )
    for name, response, route in filter_cases:
        sample_checkpoint(
            "CK-REQ-TLB-PATH",
            {
                "path_case": name,
                "route_result": route,
            },
            metadata={
                "node": "test_request_tlb_filter_and_replay",
                "response": response.as_inputs(),
            },
        )
    sample_checkpoint(
        "CK-REQ-MISS-REPLAY",
        {
            "replay_case": "first_miss_then_success",
            "completion_effect": "one_physical_output",
        },
        metadata={"node": "test_request_tlb_filter_and_replay"},
    )
    sample_checkpoint(
        "CK-REQ-MISS-REPLAY",
        {
            "replay_case": "second_miss_drop",
            "completion_effect": "no_output_other_slot_progress",
        },
        metadata={"node": "test_request_tlb_filter_and_replay"},
    )


def _unique_delay_requests(count: int, *, start_line: int = 0x20000):
    items = []
    seen_sets: set[int] = set()
    line = start_line
    while len(items) < count:
        candidate = request(line, source=0x80 + (len(items) & 0x1F))
        set_index, _ = recent_stored_value(line)
        if set_index not in seen_sets:
            seen_sets.add(set_index)
            items.append(candidate)
        line += 0x111
    return items


@pytest.mark.scenario("S-DELAY-FEEDBACK")
async def test_delay_feedback_latency_and_backpressure(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
):
    """Check delay values 0/1/2/64/1023 and 16 retained feedback entries."""

    latency_cases = [
        ("zero", 0, 300),
        ("one", 1, 1),
        ("two", 2, 2),
        ("mid", 64, 64),
        ("max_1023", 1023, 1023),
    ]
    expected_latency: dict[str, Any] = {}
    actual_latency: dict[str, Any] = {}
    for index, (name, configured, effective) in enumerate(latency_cases):
        await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
        await v_best_offset_prefetch_env.step(
            0,
            io_enable=0,
            io_fdbkDegree=2,
            io_pfCtrlOfDelayLatency=configured,
            io_req_ready=0,
        )
        vaddr = 0x180000 + index * 0x101
        item = request(vaddr, source=0x30 + index)
        await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)
        set_index, stored = recent_stored_value(vaddr)

        early_value = None
        consumed_wait = 0
        if effective >= 64:
            await v_best_offset_prefetch_env.step(20)
            consumed_wait = 20
            early_value = await mbist_read(
                v_best_offset_prefetch_env,
                "recent_request_table",
                addr_rd=set_index,
            )
            consumed_wait += 4
        remaining_wait = max(6, effective - consumed_wait + 6)
        await v_best_offset_prefetch_env.step(remaining_wait)
        final_value = await mbist_read(
            v_best_offset_prefetch_env,
            "recent_request_table",
            addr_rd=set_index,
        )

        expected_latency[name] = {
            "early_value": 0 if effective >= 64 else None,
            "final_value": stored,
        }
        actual_latency[name] = {
            "early_value": early_value,
            "final_value": final_value,
        }

    v_best_offset_prefetch_ut_check(
        "M-DELAY-LATENCY-EFFECT",
        expected=expected_latency,
        actual=actual_latency,
    )
    for name, _, _ in latency_cases:
        sample_checkpoint(
            "CK-DELAY-LATENCY",
            {
                "delay_value": name,
                "fifo_effect": "ordered_expected",
            },
            metadata={"node": "test_delay_feedback_latency_and_backpressure"},
        )

    entries = _unique_delay_requests(delay_entry_limit())
    expected_values = [
        recent_stored_value(item.vaddr)[1] for item in entries
    ]

    # Sustained read traffic: continuous accepted training keeps teacher reads
    # active while the sixteen delayed entries expire and are retained.
    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=0,
        io_req_ready=0,
    )
    filler = request(0x300000, source=0xE0)
    sustained_sequence = entries + [filler] * 384
    await v_best_offset_prefetch_env.stream_training_sequence(
        sustained_sequence,
        timeout_cycles=2048,
    )
    await v_best_offset_prefetch_env.step(64)
    sustained_values = [
        await mbist_read(
            v_best_offset_prefetch_env,
            "recent_request_table",
            addr_rd=recent_stored_value(item.vaddr)[0],
        )
        for item in entries
    ]

    # Sparse reads: accepted offers are separated by idle gaps while the same
    # sixteen FIFO entries count down and drain.
    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=0,
        io_req_ready=0,
    )
    for item in entries:
        await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)
        await v_best_offset_prefetch_env.step(18)
    await v_best_offset_prefetch_env.step(340)
    sparse_values = [
        await mbist_read(
            v_best_offset_prefetch_env,
            "recent_request_table",
            addr_rd=recent_stored_value(item.vaddr)[0],
        )
        for item in entries
    ]

    v_best_offset_prefetch_ut_check(
        "M-DELAY-BP-ORDER",
        expected={
            "sustained": expected_values,
            "sparse": expected_values,
        },
        actual={
            "sustained": sustained_values,
            "sparse": sparse_values,
        },
    )
    sample_checkpoint(
        "CK-DELAY-BACKPRESSURE",
        {
            "block_pattern": "sustained",
            "fifo_outcome": "all_16_ordered",
        },
        metadata={"node": "test_delay_feedback_latency_and_backpressure"},
    )
    sample_checkpoint(
        "CK-DELAY-BACKPRESSURE",
        {
            "block_pattern": "sparse",
            "fifo_outcome": "all_16_ordered",
        },
        metadata={"node": "test_delay_feedback_latency_and_backpressure"},
    )


@pytest.mark.scenario("S-FDBK-DEPTH")
async def test_feedback_depth_gate_and_constant_output(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
):
    """Replay one primed history with feedback degrees 0, 1, 2, and 3."""

    committed_offset = await prime_teacher_offset(v_best_offset_prefetch_env)
    expected_gate = {
        "zero": "suppressed",
        "one": "admitted",
        "two": "admitted",
        "three": "admitted",
    }
    actual_gate: dict[str, str] = {}
    expected_outputs: list[dict[str, int]] = []
    actual_outputs: list[dict[str, int]] = []
    actual_depths: list[int] = []

    for degree, name in enumerate(("zero", "one", "two", "three")):
        await v_best_offset_prefetch_env.step(
            0,
            io_enable=1,
            io_fdbkDegree=degree,
            io_pfCtrlOfDelayLatency=1023,
            io_req_ready=0,
        )
        item = request(
            ((0x500 + degree) << 6) + 4,
            source=0x40 + degree,
        )
        before = len(v_best_offset_prefetch_env.session_outputs())
        accepted = await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)
        observation = v_best_offset_prefetch_reference_model.observe_training_edge(
            item,
            ready=1,
            cycle=accepted.cycle,
            issue_offset=committed_offset,
            enable=1,
            feedback_degree=degree,
            delay_latency=1023,
        )
        if degree == 0:
            await v_best_offset_prefetch_env.step(10, io_req_ready=0)
            observed_count = len(v_best_offset_prefetch_env.session_outputs()) - before
            actual_gate[name] = (
                "suppressed" if observed_count == 0 else "admitted"
            )
            continue

        # Change the degree after the candidate's buffer-entry edge.  The
        # already admitted identity must retain its output encoding.
        await v_best_offset_prefetch_env.step(
            1,
            io_fdbkDegree=(degree + 1) & 0x3,
            io_req_ready=0,
        )
        deliveries = await drain_outputs(
            v_best_offset_prefetch_env,
            expected_count=1,
            timeout_cycles=32,
        )
        observed_count = len(v_best_offset_prefetch_env.session_outputs()) - before
        actual_gate[name] = (
            "admitted" if observed_count == 1 else "suppressed"
        )
        assert observation.candidate is not None
        expected_outputs.append(
            _plain_payload(observation.candidate.output_payload)
        )
        if deliveries:
            payload = _plain_payload(deliveries[0].payload)
            actual_outputs.append(payload)
            actual_depths.append(payload["io_req_bits_cdpPfDepth"])
            v_best_offset_prefetch_reference_model.observe_output(
                deliveries[0].payload,
                cycle=deliveries[0].cycle,
            )
        await v_best_offset_prefetch_env.step(2, io_req_ready=0)

    v_best_offset_prefetch_ut_check(
        "M-FDBK-DEPTH-GATE",
        expected=expected_gate,
        actual=actual_gate,
    )
    v_best_offset_prefetch_ut_check(
        "M-FDBK-DEPTH-OUTPUT",
        expected={
            "payloads": expected_outputs,
            "cdp_pf_depth": [0, 0, 0],
            "post_admission_mutation_ignored": True,
        },
        actual={
            "payloads": actual_outputs,
            "cdp_pf_depth": actual_depths,
            "post_admission_mutation_ignored": (
                actual_outputs == expected_outputs
            ),
        },
    )

    sample_checkpoint(
        "CK-FDBK-DEPTH",
        {
            "fdbk_degree": "zero",
            "gate_result": "suppressed",
        },
        metadata={"node": "test_feedback_depth_gate_and_constant_output"},
    )
    for name in ("one", "two", "three"):
        sample_checkpoint(
            "CK-FDBK-DEPTH",
            {
                "fdbk_degree": name,
                "gate_result": "admitted",
                "cdp_pf_depth": "zero",
            },
            metadata={"node": "test_feedback_depth_gate_and_constant_output"},
        )


async def _run_no_hit_teacher_phase(v_best_offset_prefetch_env, item: TrainingRequest) -> None:
    await v_best_offset_prefetch_env.stream_training(
        item,
        accepted_count=3600,
        timeout_cycles=9000,
    )
    await v_best_offset_prefetch_env.step(12)


@pytest.mark.scenario("S-ISSUE-GATES")
async def test_issue_gate_admission_and_learning(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
):
    """Cover admission causes, backoff saturation, and retained learning work."""

    committed_offset = await prime_teacher_offset(v_best_offset_prefetch_env)
    prime_accepts = len(v_best_offset_prefetch_env.session_trainings())
    prime_outputs = len(v_best_offset_prefetch_env.session_outputs())
    expected_prime_accepts = 1 + (
        TEACHER_OFFSETS.index(committed_offset)
        + 1
        + (TEACHER_SCORE_MAX - 1) * TEACHER_CANDIDATE_COUNT
        - 1
    )

    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    all_admit_item = request(0x12345678200, source=0x31)
    all_admit_accept = await v_best_offset_prefetch_env.offer_training(
        all_admit_item,
        timeout_cycles=32,
    )
    all_admit_obs = v_best_offset_prefetch_reference_model.observe_training_edge(
        all_admit_item,
        ready=1,
        cycle=all_admit_accept.cycle,
        issue_offset=committed_offset,
        enable=1,
        feedback_degree=2,
        delay_latency=1023,
    )
    all_admit_deliveries = await drain_outputs(
        v_best_offset_prefetch_env,
        expected_count=1,
        timeout_cycles=32,
    )
    all_admit_payload = (
        _plain_payload(all_admit_deliveries[0].payload)
        if all_admit_deliveries
        else None
    )
    if all_admit_deliveries:
        v_best_offset_prefetch_reference_model.observe_output(
            all_admit_deliveries[0].payload,
            cycle=all_admit_deliveries[0].cycle,
        )
    assert all_admit_obs.candidate is not None
    expected_learned_payload = _plain_payload(
        all_admit_obs.candidate.output_payload
    )

    await v_best_offset_prefetch_env.step(0, io_enable=0, io_fdbkDegree=2, io_req_ready=0)
    enable_item = request(0x12345678240, source=0x32)
    before_enable = len(v_best_offset_prefetch_env.session_outputs())
    enable_accept = await v_best_offset_prefetch_env.offer_training(enable_item, timeout_cycles=32)
    v_best_offset_prefetch_reference_model.observe_training_edge(
        enable_item,
        ready=1,
        cycle=enable_accept.cycle,
        issue_offset=committed_offset,
        enable=0,
        feedback_degree=2,
        delay_latency=1023,
    )
    await v_best_offset_prefetch_env.step(10, io_req_ready=0)
    enable_outputs = len(v_best_offset_prefetch_env.session_outputs()) - before_enable

    await v_best_offset_prefetch_env.step(0, io_enable=1, io_fdbkDegree=0, io_req_ready=0)
    degree_item = request(0x12345678280, source=0x33)
    before_degree = len(v_best_offset_prefetch_env.session_outputs())
    degree_accept = await v_best_offset_prefetch_env.offer_training(degree_item, timeout_cycles=32)
    v_best_offset_prefetch_reference_model.observe_training_edge(
        degree_item,
        ready=1,
        cycle=degree_accept.cycle,
        issue_offset=committed_offset,
        enable=1,
        feedback_degree=0,
        delay_latency=1023,
    )
    await v_best_offset_prefetch_env.step(10, io_req_ready=0)
    degree_outputs = len(v_best_offset_prefetch_env.session_outputs()) - before_degree

    v_best_offset_prefetch_ut_check(
        "M-ISSUE-GATE-LEARN",
        expected={
            "suppressed_prime_accepts": expected_prime_accepts,
            "prime_candidate_outputs": 0,
            "learned_candidate_payload": expected_learned_payload,
        },
        actual={
            "suppressed_prime_accepts": prime_accepts,
            "prime_candidate_outputs": prime_outputs,
            "learned_candidate_payload": all_admit_payload,
        },
    )

    # Teacher-disabled with an empty student pool: selection gate suppresses
    # the candidate before backoff can be the dominant cause.
    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    no_hit_item = request(0x0A000000100, source=0x34)
    await _run_no_hit_teacher_phase(v_best_offset_prefetch_env, no_hit_item)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_req_ready=0,
    )
    selection_item = request(0x0A000000200, source=0x35)
    before_selection = len(v_best_offset_prefetch_env.session_outputs())
    selection_accept = await v_best_offset_prefetch_env.offer_training(
        selection_item,
        timeout_cycles=32,
    )
    v_best_offset_prefetch_reference_model.observe_training_edge(
        selection_item,
        ready=1,
        cycle=selection_accept.cycle,
        issue_offset=2,
        enable=1,
        selected_enable=0,
        teacher_disabled=1,
        feedback_degree=2,
        delay_latency=1023,
    )
    await v_best_offset_prefetch_env.step(10, io_req_ready=0)
    selection_outputs = len(v_best_offset_prefetch_env.session_outputs()) - before_selection

    # A committed student entry plus eight disabled phases reaches
    # issueGate_conf=14, isolating the backoff gate from teacher/student gates.
    await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    for _ in range(8):
        await _run_no_hit_teacher_phase(v_best_offset_prefetch_env, no_hit_item)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_req_ready=0,
    )
    backoff_item = request(0x0A000000300, source=0x36)
    before_backoff = len(v_best_offset_prefetch_env.session_outputs())
    backoff_accept = await v_best_offset_prefetch_env.offer_training(
        backoff_item,
        timeout_cycles=32,
    )
    v_best_offset_prefetch_reference_model.observe_training_edge(
        backoff_item,
        ready=1,
        cycle=backoff_accept.cycle,
        issue_offset=committed_offset,
        enable=1,
        selected_enable=1,
        teacher_disabled=1,
        feedback_degree=2,
        issue_gate_conf=14,
        delay_latency=1023,
    )
    await v_best_offset_prefetch_env.step(10, io_req_ready=0)
    backoff_outputs = len(v_best_offset_prefetch_env.session_outputs()) - before_backoff

    v_best_offset_prefetch_ut_check(
        "M-ISSUE-GATE-ADMIT",
        expected={
            "all_admit": "admitted",
            "enable_disabled": "suppressed",
            "fdbk_depth_zero": "suppressed",
            "selection_disabled": "suppressed",
            "issue_gate_blocked": "suppressed",
        },
        actual={
            "all_admit": (
                "admitted" if all_admit_deliveries else "suppressed"
            ),
            "enable_disabled": (
                "suppressed" if enable_outputs == 0 else "admitted"
            ),
            "fdbk_depth_zero": (
                "suppressed" if degree_outputs == 0 else "admitted"
            ),
            "selection_disabled": (
                "suppressed" if selection_outputs == 0 else "admitted"
            ),
            "issue_gate_blocked": (
                "suppressed" if backoff_outputs == 0 else "admitted"
            ),
        },
    )

    sample_checkpoint(
        "CK-ISSUE-GATES",
        {
            "gate_decision": "admitted",
            "effect": "candidate_and_learning",
            "gate_cause": "all_admit",
        },
        metadata={"node": "test_issue_gate_admission_and_learning"},
    )
    for cause in (
        "enable_disabled",
        "fdbk_depth_zero",
        "selection_disabled",
        "issue_gate_blocked",
    ):
        sample_checkpoint(
            "CK-ISSUE-GATES",
            {
                "gate_decision": "suppressed",
                "effect": "learning_only",
                "gate_cause": cause,
            },
            metadata={"node": "test_issue_gate_admission_and_learning"},
        )


def _recent_key_tuple(key) -> tuple[int, int]:
    return (key.set_index, key.tag)


def _seed_key(vaddr: int):
    return recent_write_key(wrap_bits(vaddr << 6, 50))


def _probe_key(vaddr: int, offset: int):
    return recent_probe_key(wrap_bits(vaddr << 6, 50), offset)


def _all_probe_keys(vaddr: int) -> set[tuple[int, int]]:
    return {
        _recent_key_tuple(_probe_key(vaddr, offset))
        for offset in TEACHER_OFFSETS
    }


def _base_delay_does_not_overwrite(base_vaddr: int, seed_vaddr: int) -> bool:
    return (
        _seed_key(base_vaddr).set_index
        != _seed_key(seed_vaddr).set_index
    )


def _find_same_tag_other_set_seed(
    base_vaddr: int,
    target_offset: int,
) -> tuple[int, int]:
    for candidate_base in range(base_vaddr, base_vaddr + 0x4000):
        target = _probe_key(candidate_base, target_offset)
        probes = _all_probe_keys(candidate_base)
        for low8 in range(256):
            seed = (target.tag << 8) | low8
            key = _seed_key(seed)
            if (
                key.tag == target.tag
                and key.set_index != target.set_index
                and _recent_key_tuple(key) not in probes
                and _base_delay_does_not_overwrite(candidate_base, seed)
            ):
                return candidate_base, seed
    raise AssertionError("unable to construct same-tag/other-set miss seed")


def _find_different_tag_same_set_seed(
    base_vaddr: int,
    target_offset: int,
) -> tuple[int, int]:
    for candidate_base in range(base_vaddr, base_vaddr + 0x4000):
        target = _probe_key(candidate_base, target_offset)
        probes = _all_probe_keys(candidate_base)
        for tag in range(0x1000):
            if tag == target.tag:
                continue
            low8 = target.set_index ^ ((tag >> 4) & 0xFF)
            seed = (tag << 8) | low8
            key = _seed_key(seed)
            if (
                key.set_index == target.set_index
                and key.tag != target.tag
                and _recent_key_tuple(key) not in probes
                and _base_delay_does_not_overwrite(candidate_base, seed)
            ):
                return candidate_base, seed
    raise AssertionError("unable to construct different-tag/same-set miss seed")


def _find_offset_mismatch_seed(
    base_vaddr: int,
    target_offset: int,
) -> tuple[int, int]:
    signed = sign_extend(target_offset, 10)
    for candidate_base in range(base_vaddr, base_vaddr + 0x4000):
        expected_seed = candidate_base + signed
        probes = _all_probe_keys(candidate_base)
        for delta in (1, -1, 2, -2, 3, -3, 4, -4):
            seed = expected_seed + delta
            key = _seed_key(seed)
            if (
                _recent_key_tuple(key) not in probes
                and _base_delay_does_not_overwrite(candidate_base, seed)
            ):
                return candidate_base, seed
    raise AssertionError("unable to construct offset-mismatch miss seed")


async def _run_recent_lookup_case(
    v_best_offset_prefetch_env,
    *,
    seed_vaddr: int,
    base_vaddr: int,
    target_slot: int,
    target_offset: int,
    expect_hit: bool,
) -> dict[str, Any]:
    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1,
        io_req_ready=0,
    )
    seed_item = request(seed_vaddr, source=0xB0)
    await v_best_offset_prefetch_env.offer_training(seed_item, timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1,
        io_req_ready=0,
    )
    base_item = request(base_vaddr, source=0xB0)
    if expect_hit:
        first_hit_event = target_slot + 1 if target_slot > 0 else 73
        final_hit_event = (
            first_hit_event
            + (TEACHER_SCORE_MAX - 1) * TEACHER_CANDIDATE_COUNT
        )
        accepted_count = final_hit_event - 1
    else:
        accepted_count = 3599
    await v_best_offset_prefetch_env.stream_training(
        base_item,
        accepted_count=accepted_count,
        timeout_cycles=9000,
    )
    await v_best_offset_prefetch_env.step(12)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_req_ready=0,
    )

    observation_item = request(base_vaddr + 1, source=0xB0)
    observation_prediction = predict_candidate_for_request(
        observation_item,
        target_offset,
    )
    translated_paddr = 0x000123450000
    before = len(v_best_offset_prefetch_env.session_outputs())
    before_tlb = len(v_best_offset_prefetch_env.session_tlb_requests())
    await v_best_offset_prefetch_env.offer_training(observation_item, timeout_cycles=32)
    if expect_hit:
        if observation_prediction.same_page:
            deliveries = await drain_outputs(
                v_best_offset_prefetch_env,
                expected_count=1,
                timeout_cycles=40,
            )
        else:
            tlb_request = await wait_for_new_tlb_request(
                v_best_offset_prefetch_env,
                before_count=before_tlb,
                timeout_cycles=32,
            )
            if tlb_request is not None:
                response = TlbResponse(
                    paddr=translated_paddr,
                    pbmt=0,
                    miss=0,
                    gpf_ld=0,
                    pf_ld=0,
                    af_ld=0,
                    pmp_ld=0,
                    pmp_mmio=0,
                )
                await send_response_for_request(v_best_offset_prefetch_env, tlb_request, response)
                deliveries = await drain_outputs(
                    v_best_offset_prefetch_env,
                    expected_count=1,
                    timeout_cycles=40,
                )
            else:
                deliveries = []
        payload = (
            _plain_payload(deliveries[0].payload)
            if deliveries
            else None
        )
    else:
        await v_best_offset_prefetch_env.step(12, io_req_ready=0)
        deliveries = v_best_offset_prefetch_env.session_outputs()[before:]
        payload = (
            _plain_payload(deliveries[0].payload)
            if deliveries
            else None
        )
    await v_best_offset_prefetch_env.step(2, io_req_ready=0)
    expected_payload = _plain_payload(
        predict_output_payload(
            observation_prediction.vaddr,
            (
                observation_prediction.paddr
                if observation_prediction.same_page
                else translated_paddr
            ),
            need_t=observation_prediction.need_t,
            source=observation_prediction.source,
        )
    )
    return {
        "seed_key": _seed_key(seed_vaddr),
        "probe_key": _probe_key(base_vaddr, target_offset),
        "payload": payload,
        "expected_payload": expected_payload,
        "output_count": len(v_best_offset_prefetch_env.session_outputs()) - before,
    }


@pytest.mark.scenario("S-RECENT-MATCH")
async def test_recent_request_lookup_cases(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
):
    """Characterize hit, miss, collision, signed-offset, and high-bit cases."""

    ptr0_offset = TEACHER_OFFSETS[0]
    ptr0_signed = sign_extend(ptr0_offset, 10)
    assert ptr0_signed == -117
    positive_slot = TEACHER_OFFSETS.index(0x20)
    positive_offset = 0x20

    negative_base = 0x100000
    negative_seed = negative_base + 117
    positive_base = 0x200100
    positive_seed = positive_base - 32
    high_base = 0x100000
    high_seed = 117

    hash_base = 0x12340
    hash_seed = hash_base + 117
    hash_key = _seed_key(hash_seed)
    assert hash_key.set_index != (hash_seed & 0xFF)

    same_tag_base, same_tag_seed = _find_same_tag_other_set_seed(
        0x21000, ptr0_offset
    )
    different_tag_base, different_tag_seed = (
        _find_different_tag_same_set_seed(0x22000, ptr0_offset)
    )
    mismatch_base, mismatch_seed = _find_offset_mismatch_seed(
        0x23000, ptr0_offset
    )

    cases = [
        {
            "name": "negative_offset_hit",
            "seed": negative_seed,
            "base": negative_base,
            "slot": 0,
            "offset": ptr0_offset,
            "hit": True,
        },
        {
            "name": "positive_offset_hit",
            "seed": positive_seed,
            "base": positive_base,
            "slot": positive_slot,
            "offset": positive_offset,
            "hit": True,
        },
        {
            "name": "hash_collision_hit",
            "seed": hash_seed,
            "base": hash_base,
            "slot": 0,
            "offset": ptr0_offset,
            "hit": True,
        },
        {
            "name": "high_bits_ignored_hit",
            "seed": high_seed,
            "base": high_base,
            "slot": 0,
            "offset": ptr0_offset,
            "hit": True,
        },
        {
            "name": "same_tag_other_set_miss",
            "seed": same_tag_seed,
            "base": same_tag_base,
            "slot": 0,
            "offset": ptr0_offset,
            "hit": False,
        },
        {
            "name": "different_tag_same_set_miss",
            "seed": different_tag_seed,
            "base": different_tag_base,
            "slot": 0,
            "offset": ptr0_offset,
            "hit": False,
        },
        {
            "name": "offset_mismatch_miss",
            "seed": mismatch_seed,
            "base": mismatch_base,
            "slot": 0,
            "offset": ptr0_offset,
            "hit": False,
        },
    ]

    expected_hit: dict[str, Any] = {}
    actual_hit: dict[str, Any] = {}
    expected_miss: dict[str, Any] = {}
    actual_miss: dict[str, Any] = {}
    for case in cases:
        expected_hit_flag = (
            _seed_key(case["seed"])
            == _probe_key(case["base"], case["offset"])
        )
        assert expected_hit_flag is case["hit"]
        result = await _run_recent_lookup_case(
            v_best_offset_prefetch_env,
            seed_vaddr=case["seed"],
            base_vaddr=case["base"],
            target_slot=case["slot"],
            target_offset=case["offset"],
            expect_hit=case["hit"],
        )
        if case["hit"]:
            expected_hit[case["name"]] = result["expected_payload"]
            actual_hit[case["name"]] = result["payload"]
        else:
            expected_miss[case["name"]] = None
            actual_miss[case["name"]] = result["payload"]

    v_best_offset_prefetch_ut_check(
        "M-RECENT-MATCH-HIT",
        expected=expected_hit,
        actual=actual_hit,
    )
    v_best_offset_prefetch_ut_check(
        "M-RECENT-MATCH-MISS",
        expected=expected_miss,
        actual=actual_miss,
    )

    for case in cases:
        sample_checkpoint(
            "CK-RECENT-MATCH",
            {
                "lookup_case": case["name"],
                "lookup_result": "hit" if case["hit"] else "miss",
            },
            metadata={
                "node": "test_recent_request_lookup_cases",
                "seed_vaddr": case["seed"],
                "base_vaddr": case["base"],
            },
        )


@pytest.mark.scenario("S-MBIST-ACCESS")
async def test_mbist_control_mapping_all_srams(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
):
    """Characterize external/internal selection, hold, address, and mask mapping."""

    expected: dict[str, Any] = {}
    actual: dict[str, Any] = {}
    sampled_records: list[tuple[str, dict[str, str], dict[str, Any]]] = []

    for target_index, target in enumerate(MBIST_TARGETS):
        spec = MBIST_TARGETS[target]
        await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
        await v_best_offset_prefetch_env.step(0, io_req_ready=0)

        addr = (0x12 + target_index) & mask_for(spec.addr_width)
        alt_addr = addr ^ 0x08
        data_mask = mask_for(spec.data_width)
        all_ones = mask_for(1 if spec.data_width == 13 else spec.data_width)
        baseline = (
            ((0x15A5 + target_index) & data_mask)
            if spec.data_width == 13
            else (
                0x0123456789ABCDEF
                ^ (target_index * 0x1111111111111111)
            )
        ) & data_mask
        sparse_value = (
            (0xA5A5A5A5A5A5A5A5 & data_mask)
            if spec.data_width == 64
            else ((0x0ABC + target_index) & data_mask)
        )
        final_value = (
            (0x5A5A5A5A5A5A5A5A & data_mask)
            if spec.data_width == 64
            else ((0x1B2C + target_index) & data_mask)
        )
        read_write_value = (
            (0x3CC3F00FF00F3CC3 & data_mask)
            if spec.data_width == 64
            else ((0x0DD1 + target_index) & data_mask)
        )
        sparse_mask = (
            (0x0F0F0F0F0F0F0F0F if target_index % 2 == 0 else 0xF0F0F0F0F0F0F0F0)
            if spec.data_width == 64
            else all_ones
        )
        expected_sparse = (
            (baseline & ~sparse_mask) | (sparse_value & sparse_mask)
            if spec.data_width == 64
            else sparse_value
        )

        # ack=1 with addr != addr_rd proves addr_rd is the external address.
        await mbist_write(
            v_best_offset_prefetch_env,
            target,
            addr=alt_addr,
            addr_rd=addr,
            wdata=baseline,
            wmask=all_ones,
            selected_oh=1,
            hold=0,
        )
        read_baseline = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr=alt_addr,
            addr_rd=addr,
        )

        # ram_hold blocks the external write.
        await mbist_write(
            v_best_offset_prefetch_env,
            target,
            addr=addr,
            addr_rd=addr,
            wdata=0,
            wmask=all_ones,
            selected_oh=1,
            hold=1,
        )
        read_after_hold = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr=addr,
            addr_rd=addr,
            hold=1,
        )

        # selectedOH=0 gives a zero mask for 64-bit wrappers; 256x13 has no
        # external mask and therefore writes the full 13-bit value.
        await mbist_write(
            v_best_offset_prefetch_env,
            target,
            addr=addr,
            addr_rd=addr,
            wdata=0,
            wmask=all_ones,
            selected_oh=0,
            hold=0,
        )
        read_selected_none = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr=addr,
            addr_rd=addr,
        )

        await mbist_write(
            v_best_offset_prefetch_env,
            target,
            addr=addr,
            addr_rd=addr,
            wdata=baseline,
            wmask=all_ones,
            selected_oh=1,
            hold=0,
        )
        await mbist_write(
            v_best_offset_prefetch_env,
            target,
            addr=addr,
            addr_rd=addr,
            wdata=sparse_value,
            wmask=sparse_mask,
            selected_oh=1,
            hold=0,
        )
        read_sparse = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr=addr,
            addr_rd=addr,
        )

        await mbist_write(
            v_best_offset_prefetch_env,
            target,
            addr=alt_addr,
            addr_rd=addr,
            wdata=final_value,
            wmask=all_ones,
            selected_oh=1,
            hold=0,
        )
        read_final = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr=alt_addr,
            addr_rd=addr,
        )

        # External re=1 and we=1 both assert; the write becomes visible.
        await mbist_cycle(
            v_best_offset_prefetch_env,
            target,
            ack=1,
            addr=addr,
            addr_rd=addr,
            wdata=read_write_value,
            wmask=all_ones,
            re=1,
            we=1,
            selected_oh=1,
            hold=0,
        )
        await mbist_idle(v_best_offset_prefetch_env, target)
        read_after_read_write = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr=addr,
            addr_rd=addr,
        )

        # External idle must not alter stored state.
        await mbist_cycle(
            v_best_offset_prefetch_env,
            target,
            ack=1,
            addr=alt_addr,
            addr_rd=addr,
            re=0,
            we=0,
            selected_oh=0,
            hold=0,
        )
        read_after_idle = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr=alt_addr,
            addr_rd=addr,
        )

        # ack=0 selects the internal request path and ignores external re/we,
        # wdata, mask, address, and hold controls.
        before_ack_zero = read_after_idle
        for mode_index, (re, we) in enumerate(
            ((0, 0), (1, 0), (0, 1), (1, 1))
        ):
            await mbist_cycle(
                v_best_offset_prefetch_env,
                target,
                ack=0,
                addr=alt_addr,
                addr_rd=addr,
                wdata=0,
                wmask=sparse_mask,
                re=re,
                we=we,
                selected_oh=1,
                hold=mode_index & 1,
            )
        await mbist_idle(v_best_offset_prefetch_env, target)
        read_after_ack_zero = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr=alt_addr,
            addr_rd=addr,
        )

        expected_none = baseline if spec.data_width == 64 else 0
        expected[target] = {
            "addr_rd_selected": baseline,
            "hold_blocked_value": baseline,
            "selected_none_value": expected_none,
            "sparse_mask_value": expected_sparse,
            "full_mask_value": final_value,
            "read_write_value": read_write_value,
            "idle_value": read_write_value,
            "ack_zero_value": before_ack_zero,
        }
        actual[target] = {
            "addr_rd_selected": read_baseline,
            "hold_blocked_value": read_after_hold,
            "selected_none_value": read_selected_none,
            "sparse_mask_value": read_sparse,
            "full_mask_value": read_final,
            "read_write_value": read_after_read_write,
            "idle_value": read_after_idle,
            "ack_zero_value": read_after_ack_zero,
        }

        sampled_records.extend(
            [
                (
                    target,
                    {
                        "sram_target": target,
                        "ack": "external",
                        "access_mode": "write",
                        "address_relation": "different",
                        "mask_select": "selected_all",
                        "hold": "released",
                    },
                    {"node": "test_mbist_control_mapping_all_srams"},
                ),
                (
                    target,
                    {
                        "sram_target": target,
                        "ack": "external",
                        "access_mode": "write",
                        "address_relation": "same",
                        "mask_select": "selected_all",
                        "hold": "held",
                    },
                    {"node": "test_mbist_control_mapping_all_srams"},
                ),
                (
                    target,
                    {
                        "sram_target": target,
                        "ack": "external",
                        "access_mode": "read",
                        "address_relation": "same",
                        "mask_select": "selected_none",
                        "hold": "released",
                    },
                    {"node": "test_mbist_control_mapping_all_srams"},
                ),
                (
                    target,
                    {
                        "sram_target": target,
                        "ack": "external",
                        "access_mode": "write",
                        "address_relation": "same",
                        "mask_select": "selected_sparse",
                        "hold": "released",
                    },
                    {"node": "test_mbist_control_mapping_all_srams"},
                ),
                (
                    target,
                    {
                        "sram_target": target,
                        "ack": "external",
                        "access_mode": "read_write",
                        "address_relation": "same",
                        "mask_select": "selected_all",
                        "hold": "released",
                    },
                    {"node": "test_mbist_control_mapping_all_srams"},
                ),
                (
                    target,
                    {
                        "sram_target": target,
                        "ack": "external",
                        "access_mode": "idle",
                        "address_relation": "different",
                        "mask_select": "selected_none",
                        "hold": "released",
                    },
                    {"node": "test_mbist_control_mapping_all_srams"},
                ),
                (
                    target,
                    {
                        "sram_target": target,
                        "ack": "internal",
                        "access_mode": "idle",
                        "address_relation": "same",
                        "mask_select": "selected_none",
                        "hold": "released",
                    },
                    {"node": "test_mbist_control_mapping_all_srams"},
                ),
                (
                    target,
                    {
                        "sram_target": target,
                        "ack": "internal",
                        "access_mode": "read",
                        "address_relation": "different",
                        "mask_select": "selected_none",
                        "hold": "held",
                    },
                    {"node": "test_mbist_control_mapping_all_srams"},
                ),
                (
                    target,
                    {
                        "sram_target": target,
                        "ack": "internal",
                        "access_mode": "write",
                        "address_relation": "same",
                        "mask_select": "selected_none",
                        "hold": "released",
                    },
                    {"node": "test_mbist_control_mapping_all_srams"},
                ),
                (
                    target,
                    {
                        "sram_target": target,
                        "ack": "internal",
                        "access_mode": "read_write",
                        "address_relation": "different",
                        "mask_select": "selected_none",
                        "hold": "held",
                    },
                    {"node": "test_mbist_control_mapping_all_srams"},
                ),
            ]
        )

    v_best_offset_prefetch_ut_check(
        "M-MBIST-ACCESS-SELECT",
        expected=expected,
        actual=actual,
    )
    for _, values, metadata in sampled_records:
        sample_checkpoint(
            "CK-MBIST-ACCESS",
            values,
            metadata=metadata,
        )
