"""Reproducible constrained-random real-DUT checks for active scenarios."""

from __future__ import annotations

import os

from functools import lru_cache
from random import Random
from typing import Any, Mapping

import pytest

from suites.cache.l2.testbenches.v_best_offset_prefetch.env import OUTPUT_PAYLOAD_WIDTHS, TlbResponse
from suites.cache.l2.testbenches.v_best_offset_prefetch.model import (
    CandidatePath,
    TEACHER_OFFSETS,
    TlbDisposition,
    mask_for,
    predict_candidate_for_request,
    predict_output_payload,
    wrap_bits,
)
from suites.cache.l2.testbenches.v_best_offset_prefetch.tests.scenario_helpers import (
    MBIST_TARGETS,
    drain_outputs,
    mbist_read,
    mbist_write,
    prime_teacher_offset,
    recent_stored_value,
    request as make_request,
    send_response_for_request,
    wait_for_new_tlb_request,
    wait_until_output_valid,
)


def _seed_from(request: pytest.FixtureRequest) -> int:
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    assert type(seed) is int
    return seed


def _rng_for(request: pytest.FixtureRequest, salt: int) -> Random:
    return Random((_seed_from(request) << 8) ^ salt)


def _plain_payload(payload: Mapping[str, int]) -> dict[str, int]:
    return {name: int(value) for name, value in payload.items()}


def _payload_sort_key(payload: Mapping[str, int]) -> tuple[int, ...]:
    return tuple(payload[name] for name in OUTPUT_PAYLOAD_WIDTHS)


@lru_cache(maxsize=2)
def _issue_options(want_same_page: bool) -> tuple[tuple[int, int], ...]:
    options: list[tuple[int, int]] = []
    for offset in TEACHER_OFFSETS:
        for line in range(64):
            probe = make_request((0x155 << 6) | line)
            candidate = predict_candidate_for_request(probe, offset)
            if candidate.same_page is want_same_page:
                options.append((offset, line))
    assert options, f"no legal issue-address option for same_page={want_same_page}"
    return tuple(options)


def _choose_offset_and_line(
    rng: Random,
    *,
    want_same_page: bool,
) -> tuple[int, int]:
    return rng.choice(_issue_options(want_same_page))


def _random_training_request(
    rng: Random,
    *,
    vaddr: int,
) -> Any:
    return make_request(
        vaddr,
        tag=rng.randrange(1 << 32),
        set_index=rng.randrange(1 << 10),
        need_t=rng.randrange(2),
        source=rng.randrange(1 << 8),
    )


def _random_issue_case(
    rng: Random,
    *,
    want_same_page: bool,
    used_pages: set[int] | None = None,
) -> tuple[Any, int, Any]:
    blocked = set() if used_pages is None else used_pages
    for _ in range(512):
        offset, line = _choose_offset_and_line(
            rng,
            want_same_page=want_same_page,
        )
        page = rng.randrange(1 << 38)
        vaddr = wrap_bits((page << 6) | line, 44)
        item = _random_training_request(rng, vaddr=vaddr)
        candidate = predict_candidate_for_request(item, offset)
        if candidate.page_key in blocked:
            continue
        assert candidate.same_page is want_same_page
        return item, offset, candidate
    raise AssertionError("could not allocate a distinct random candidate page")


def _random_issue_case_for_offset(
    rng: Random,
    *,
    issue_offset: int,
    want_same_page: bool,
    used_pages: set[int] | None = None,
) -> tuple[Any, Any]:
    blocked = set() if used_pages is None else used_pages
    lines = [
        line
        for offset, line in _issue_options(want_same_page)
        if offset == issue_offset
    ]
    assert lines, f"offset {issue_offset:#x} has no {want_same_page=} case"
    for _ in range(512):
        line = rng.choice(lines)
        page = rng.randrange(1 << 38)
        vaddr = wrap_bits((page << 6) | line, 44)
        item = _random_training_request(rng, vaddr=vaddr)
        candidate = predict_candidate_for_request(item, issue_offset)
        if candidate.page_key in blocked:
            continue
        assert candidate.same_page is want_same_page
        return item, candidate
    raise AssertionError("could not allocate a distinct candidate page for fixed offset")


def _random_prime_target(rng: Random) -> int:
    return rng.randrange(1 << 44)


async def _observe_single_candidate(
    v_best_offset_prefetch_env: Any,
    v_best_offset_prefetch_reference_model: Any,
    *,
    item: Any,
    issue_offset: int,
    accepted: Any,
):
    observation = v_best_offset_prefetch_reference_model.observe_training_edge(
        item,
        ready=1,
        cycle=accepted.cycle,
        issue_offset=issue_offset,
        enable=1,
        feedback_degree=2,
        delay_latency=1023,
    )
    assert observation.accepted
    assert observation.candidate is not None
    assert observation.admission is not None
    assert observation.admission.admitted
    assert observation.admission.uid is not None
    return observation


async def _stall_and_consume_one(
    v_best_offset_prefetch_env: Any,
    *,
    stall_cycles: int,
    expected_payload: Mapping[str, int],
    v_best_offset_prefetch_ut_check: Any,
) -> tuple[Any, dict[str, Any]]:
    valid_seen = await wait_until_output_valid(v_best_offset_prefetch_env, timeout_cycles=32)
    before_stall = len(v_best_offset_prefetch_env.session_outputs())
    stalled_valid: list[int] = []
    for _ in range(stall_cycles):
        snapshot = await v_best_offset_prefetch_env.step(1, io_req_ready=0)
        stalled_valid.append(v_best_offset_prefetch_env.decode_output(snapshot, "io_req_valid"))
    outputs_during_stall = len(v_best_offset_prefetch_env.session_outputs()) - before_stall
    deliveries = await drain_outputs(v_best_offset_prefetch_env, expected_count=1, timeout_cycles=32)
    await v_best_offset_prefetch_env.step(2, io_req_ready=0)
    quiet_valid = v_best_offset_prefetch_env.decode_output(v_best_offset_prefetch_env.last_snapshot, "io_req_valid")
    assert len(deliveries) == 1
    delivery = deliveries[0]
    actual_payload = _plain_payload(delivery.payload)
    expected_payload = _plain_payload(expected_payload)
    actual_widths = {
        name: int(delivery.sampled_widths[name])
        for name in OUTPUT_PAYLOAD_WIDTHS
    }

    v_best_offset_prefetch_ut_check(
        "M-OUTPUT-BP-NOCONSUME",
        expected={
            "valid_seen": True,
            "stall_edges": stall_cycles,
            "stalled_valid": [1] * stall_cycles,
            "outputs_during_stall": 0,
            "first_resume_handshakes": 1,
            "quiet_after_consume": 0,
            "payload": expected_payload,
        },
        actual={
            "valid_seen": valid_seen,
            "stall_edges": len(stalled_valid),
            "stalled_valid": stalled_valid,
            "outputs_during_stall": outputs_during_stall,
            "first_resume_handshakes": len(deliveries),
            "quiet_after_consume": quiet_valid,
            "payload": actual_payload,
        },
    )
    v_best_offset_prefetch_ut_check(
        "M-REQ-OUTPUT-IDENTITY",
        expected={
            "payloads": [expected_payload],
            "payload_widths": [dict(OUTPUT_PAYLOAD_WIDTHS)],
            "cdp_pf_depth": [0],
        },
        actual={
            "payloads": [actual_payload],
            "payload_widths": [actual_widths],
            "cdp_pf_depth": [actual_payload["io_req_bits_cdpPfDepth"]],
        },
    )
    v_best_offset_prefetch_ut_check(
        "M-REQ-OUTPUT-READY",
        expected={
            "valid_seen": True,
            "stall_consumed": 0,
            "handshake_count": 1,
            "quiet_after_drain": 0,
        },
        actual={
            "valid_seen": valid_seen,
            "stall_consumed": outputs_during_stall,
            "handshake_count": len(deliveries),
            "quiet_after_drain": quiet_valid,
        },
    )
    return delivery, actual_payload


@pytest.mark.random
@pytest.mark.scenario("S-TRAIN-HANDSHAKE", "S-ISSUE-ADDRESS", "S-OUTPUT-STABILITY", "S-REQ-OUTPUT")
@pytest.mark.parametrize("page_path", ["same-page", "cross-page"])
async def test_random_issue_address_output(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
    request,
    page_path,
):
    """Randomize the selected offset, address, fields, TLB response, and stall."""

    rng = _rng_for(request, 0x51A7 if page_path == "same-page" else 0xC705)
    want_same_page = page_path == "same-page"
    item, committed_offset, planned_candidate = _random_issue_case(
        rng,
        want_same_page=want_same_page,
    )
    prime_target = _random_prime_target(rng)
    stall_cycles = rng.randrange(2, 6)

    await prime_teacher_offset(
        v_best_offset_prefetch_env,
        target_vaddr=prime_target,
        committed_offset=committed_offset,
    )
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )

    offers_before = len(v_best_offset_prefetch_env.session_training_offers())
    acceptances_before = len(v_best_offset_prefetch_env.session_trainings())
    tlb_before = len(v_best_offset_prefetch_env.session_tlb_requests())
    accepted = await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)
    offer = v_best_offset_prefetch_env.session_training_offers()[-1]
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
            "request": {
                "tag": item.tag,
                "set_index": item.set_index,
                "need_t": item.need_t,
                "source": item.source,
                "vaddr": item.vaddr,
            },
        },
        actual={
            "offer_count": len(v_best_offset_prefetch_env.session_training_offers()) - offers_before,
            "acceptance_count": len(v_best_offset_prefetch_env.session_trainings()) - acceptances_before,
            "offer_epoch": offer.epoch,
            "offer_precedes_acceptance": offer.cycle < accepted.cycle,
            "acceptance_within_timeout": accepted.cycle - offer.cycle <= 32,
            "acceptance_epoch": accepted.epoch,
            "accepted_ready": v_best_offset_prefetch_env.decode_output(
                accepted.snapshot,
                "io_train_ready",
            ),
            "request": _plain_payload(
                {
                    "tag": accepted.request.tag,
                    "set_index": accepted.request.set_index,
                    "need_t": accepted.request.need_t,
                    "source": accepted.request.source,
                    "vaddr": accepted.request.vaddr,
                }
            ),
        },
    )

    observation = await _observe_single_candidate(
        v_best_offset_prefetch_env,
        v_best_offset_prefetch_reference_model,
        item=item,
        issue_offset=committed_offset,
        accepted=accepted,
    )
    candidate = observation.candidate
    assert candidate is not None
    assert candidate.same_page is want_same_page
    assert candidate.vaddr == planned_candidate.vaddr

    if want_same_page:
        expected_payload = _plain_payload(candidate.output_payload)
        delivery, actual_payload = await _stall_and_consume_one(
            v_best_offset_prefetch_env,
            stall_cycles=stall_cycles,
            expected_payload=expected_payload,
            v_best_offset_prefetch_ut_check=v_best_offset_prefetch_ut_check,
        )
        actual_tlb_count = len(v_best_offset_prefetch_env.session_tlb_requests()) - tlb_before
        v_best_offset_prefetch_ut_check(
            "M-ISSUE-ADDRESS-SAME-PAGE",
            expected={
                "path": CandidatePath.SAME_PAGE.value,
                "tlb_request_count": 0,
                "output_payload": expected_payload,
            },
            actual={
                "path": (
                    CandidatePath.SAME_PAGE.value
                    if actual_tlb_count == 0
                    else "unexpected"
                ),
                "tlb_request_count": actual_tlb_count,
                "output_payload": actual_payload,
            },
        )
    else:
        tlb_request = await wait_for_new_tlb_request(
            v_best_offset_prefetch_env,
            before_count=tlb_before,
            timeout_cycles=32,
        )
        assert tlb_request is not None
        assert tlb_request.vaddr == candidate.vaddr
        consumed = v_best_offset_prefetch_reference_model.observe_tlb_request(
            tlb_request.vaddr,
            cycle=tlb_request.cycle,
        )
        assert consumed.uid == observation.admission.uid
        translated_paddr = rng.randrange(1 << 42) << 6
        response = TlbResponse(
            paddr=translated_paddr,
            pbmt=rng.choice((0, 3)),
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
        expected_payload = _plain_payload(
            predict_output_payload(
                candidate.vaddr,
                translated_paddr,
                need_t=item.need_t,
                source=item.source,
            )
        )
        delivery, actual_payload = await _stall_and_consume_one(
            v_best_offset_prefetch_env,
            stall_cycles=stall_cycles,
            expected_payload=expected_payload,
            v_best_offset_prefetch_ut_check=v_best_offset_prefetch_ut_check,
        )
        actual_tlb_count = len(v_best_offset_prefetch_env.session_tlb_requests()) - tlb_before
        actual_vaddr = tlb_request.vaddr
        v_best_offset_prefetch_ut_check(
            "M-ISSUE-ADDRESS-CROSS-PAGE",
            expected={
                "path": CandidatePath.TLB.value,
                "tlb_request_count": 1,
                "tlb_request_vaddr": candidate.vaddr,
                "low_six_zero": 0,
                "output_payload": expected_payload,
            },
            actual={
                "path": (
                    CandidatePath.TLB.value
                    if actual_tlb_count == 1
                    else "unexpected"
                ),
                "tlb_request_count": actual_tlb_count,
                "tlb_request_vaddr": actual_vaddr,
                "low_six_zero": actual_vaddr & 0x3F,
                "output_payload": actual_payload,
            },
        )

    consumed_output = v_best_offset_prefetch_reference_model.observe_output(
        delivery.payload,
        cycle=delivery.cycle,
    )
    assert consumed_output.uid == observation.admission.uid
    assert dict(consumed_output.payload) == expected_payload
    summary = await v_best_offset_prefetch_env.finish(observe_cycles=2, expect_output_quiet=True)
    assert summary.outputs_delivered == 1
    assert len(v_best_offset_prefetch_env.session_tlb_requests()) - tlb_before == (
        0 if want_same_page else 1
    )


@pytest.mark.random
@pytest.mark.scenario("S-REQ-ACCEPT", "S-REQ-OUTPUT")
async def test_random_request_buffer_ready_sequence(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
    request,
):
    """Randomize distinct eligible requests, full payloads, and ready cadence."""

    rng = _rng_for(request, 0xA11C)
    same_page_offsets = sorted(
        {offset for offset, _ in _issue_options(True)}
    )
    committed_offset = rng.choice(same_page_offsets)
    prime_target = _random_prime_target(rng)
    count = rng.randrange(3, 9)
    items: list[Any] = []
    planned_payloads: list[dict[str, int]] = []
    used_pages: set[int] = set()
    for _ in range(count):
        item, candidate = _random_issue_case_for_offset(
            rng,
            issue_offset=committed_offset,
            want_same_page=True,
            used_pages=used_pages,
        )
        used_pages.add(candidate.page_key)
        items.append(item)
        planned_payloads.append(_plain_payload(candidate.output_payload))

    await prime_teacher_offset(
        v_best_offset_prefetch_env,
        target_vaddr=prime_target,
        committed_offset=committed_offset,
    )
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    tlb_before = len(v_best_offset_prefetch_env.session_tlb_requests())
    accepted = await v_best_offset_prefetch_env.stream_training_sequence(items, timeout_cycles=256)
    expected_payloads: list[dict[str, int]] = []
    admitted_uids: set[int] = set()
    for event in accepted:
        observation = await _observe_single_candidate(
            v_best_offset_prefetch_env,
            v_best_offset_prefetch_reference_model,
            item=event.request,
            issue_offset=committed_offset,
            accepted=event,
        )
        assert observation.candidate is not None
        assert observation.admission is not None
        assert observation.admission.admitted
        assert observation.admission.uid is not None
        admitted_uids.add(observation.admission.uid)
        expected_payloads.append(_plain_payload(observation.candidate.output_payload))

    assert expected_payloads == planned_payloads
    valid_seen = await wait_until_output_valid(v_best_offset_prefetch_env, timeout_cycles=32)
    initial_stalls = rng.randrange(1, 5)
    output_start = len(v_best_offset_prefetch_env.session_outputs())
    stalled_valid: list[int] = []
    for _ in range(initial_stalls):
        snapshot = await v_best_offset_prefetch_env.step(1, io_req_ready=0)
        stalled_valid.append(v_best_offset_prefetch_env.decode_output(snapshot, "io_req_valid"))
    outputs_during_stall = len(v_best_offset_prefetch_env.session_outputs()) - output_start

    ready_cycles = 0
    while (
        len(v_best_offset_prefetch_env.session_outputs()) - output_start < count
        and ready_cycles < 128
    ):
        ready = 1 if ready_cycles >= 96 else rng.choice((0, 1, 1))
        await v_best_offset_prefetch_env.step(1, io_req_ready=ready)
        ready_cycles += 1
    await v_best_offset_prefetch_env.step(0, io_req_ready=0)
    await v_best_offset_prefetch_env.step(2, io_req_ready=0)
    deliveries = v_best_offset_prefetch_env.session_outputs()[output_start:]
    quiet_valid = v_best_offset_prefetch_env.decode_output(v_best_offset_prefetch_env.last_snapshot, "io_req_valid")
    assert valid_seen
    assert len(deliveries) == count

    actual_payloads = sorted(
        (_plain_payload(delivery.payload) for delivery in deliveries),
        key=_payload_sort_key,
    )
    expected_sorted = sorted(expected_payloads, key=_payload_sort_key)
    sampled_widths = [
        {
            name: int(delivery.sampled_widths[name])
            for name in OUTPUT_PAYLOAD_WIDTHS
        }
        for delivery in deliveries
    ]
    actual_tlb_count = len(v_best_offset_prefetch_env.session_tlb_requests()) - tlb_before
    v_best_offset_prefetch_ut_check(
        "M-REQ-ACCEPT-UNIQUE",
        expected={
            "requested_unique": count,
            "delivered_unique": count,
            "tlb_request_count": 0,
            "payloads": expected_sorted,
        },
        actual={
            "requested_unique": len(accepted),
            "delivered_unique": len(deliveries),
            "tlb_request_count": actual_tlb_count,
            "payloads": actual_payloads,
        },
    )
    v_best_offset_prefetch_ut_check(
        "M-REQ-OUTPUT-IDENTITY",
        expected={
            "payloads": expected_sorted,
            "payload_widths": [dict(OUTPUT_PAYLOAD_WIDTHS)] * count,
            "cdp_pf_depth": [0] * count,
        },
        actual={
            "payloads": actual_payloads,
            "payload_widths": sampled_widths,
            "cdp_pf_depth": [
                payload["io_req_bits_cdpPfDepth"] for payload in actual_payloads
            ],
        },
    )
    v_best_offset_prefetch_ut_check(
        "M-REQ-OUTPUT-READY",
        expected={
            "valid_seen": True,
            "stall_edges": initial_stalls,
            "stalled_valid": [1] * initial_stalls,
            "stall_consumed": 0,
            "handshake_count": count,
            "quiet_after_drain": 0,
        },
        actual={
            "valid_seen": valid_seen,
            "stall_edges": len(stalled_valid),
            "stalled_valid": stalled_valid,
            "stall_consumed": outputs_during_stall,
            "handshake_count": len(deliveries),
            "quiet_after_drain": quiet_valid,
        },
    )
    consumed_uids: set[int] = set()
    for delivery in deliveries:
        consumed = v_best_offset_prefetch_reference_model.observe_output(
            delivery.payload,
            cycle=delivery.cycle,
        )
        assert consumed.uid not in consumed_uids
        consumed_uids.add(consumed.uid)
    assert consumed_uids == admitted_uids
    summary = await v_best_offset_prefetch_env.finish(observe_cycles=2, expect_output_quiet=True)
    assert summary.outputs_delivered == count
    assert actual_tlb_count == 0


@pytest.mark.random
@pytest.mark.scenario("S-DELAY-FEEDBACK")
async def test_random_delay_feedback_interior_latency(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
    request,
):
    """Sample legal interior delay values and compare the first/final visible writes."""

    rng = _rng_for(request, 0xDE1A)
    configured_latency = rng.randrange(64, 1023)
    item = _random_training_request(rng, vaddr=rng.randrange(1 << 44))
    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=configured_latency,
        io_req_ready=0,
    )
    accepted = await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)
    assert accepted.request == item
    set_index, stored = recent_stored_value(item.vaddr)

    early_wait = rng.randrange(4, 17)
    await v_best_offset_prefetch_env.step(early_wait)
    early_value = await mbist_read(
        v_best_offset_prefetch_env,
        "recent_request_table",
        addr_rd=set_index,
    )
    consumed_wait = early_wait + 4
    await v_best_offset_prefetch_env.step(max(8, configured_latency - consumed_wait + 8))
    final_value = await mbist_read(
        v_best_offset_prefetch_env,
        "recent_request_table",
        addr_rd=set_index,
    )
    v_best_offset_prefetch_ut_check(
        "M-DELAY-LATENCY-EFFECT",
        expected={
            "interior": {
                "early_value": 0,
                "final_value": stored,
            }
        },
        actual={
            "interior": {
                "early_value": early_value,
                "final_value": final_value,
            }
        },
    )


@pytest.mark.random
@pytest.mark.scenario("S-SRAM-HOLD", "S-MBIST-ACCESS")
@pytest.mark.parametrize(
    "target",
    tuple(MBIST_TARGETS),
    ids=tuple(MBIST_TARGETS),
)
async def test_random_sram_hold_data_paths(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
    request,
    target,
):
    """Randomize external SRAM address and data while checking hold suppression."""

    order = list(MBIST_TARGETS).index(target)
    rng = _rng_for(request, 0x5A40 + order)
    spec = MBIST_TARGETS[target]
    addr = rng.randrange(1 << spec.addr_width)
    data_mask = mask_for(spec.data_width)
    write_mask = mask_for(1 if spec.data_width == 13 else spec.data_width)
    baseline = rng.getrandbits(spec.data_width) & data_mask
    changed = rng.getrandbits(spec.data_width) & data_mask
    if changed == baseline:
        changed ^= 1
    recovered = rng.getrandbits(spec.data_width) & data_mask
    if recovered == baseline:
        recovered ^= 3

    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await mbist_write(
        v_best_offset_prefetch_env,
        target,
        addr_rd=addr,
        wdata=baseline,
        wmask=write_mask,
        selected_oh=1,
        hold=0,
    )
    hold0_value = await mbist_read(
        v_best_offset_prefetch_env,
        target,
        addr_rd=addr,
        hold=0,
    )
    await mbist_write(
        v_best_offset_prefetch_env,
        target,
        addr_rd=addr,
        wdata=changed,
        wmask=write_mask,
        selected_oh=1,
        hold=1,
    )
    hold1_value = await mbist_read(
        v_best_offset_prefetch_env,
        target,
        addr_rd=addr,
        hold=1,
    )
    await mbist_write(
        v_best_offset_prefetch_env,
        target,
        addr_rd=addr,
        wdata=recovered,
        wmask=write_mask,
        selected_oh=1,
        hold=0,
    )
    recovered_value = await mbist_read(
        v_best_offset_prefetch_env,
        target,
        addr_rd=addr,
        hold=0,
    )

    expected = {
        "write_under_hold0": baseline,
        "blocked_write_under_hold1": baseline,
        "read_under_hold1": baseline,
        "restored_write_under_hold0": recovered,
    }
    actual = {
        "write_under_hold0": hold0_value,
        "blocked_write_under_hold1": hold1_value,
        "read_under_hold1": hold1_value,
        "restored_write_under_hold0": recovered_value,
    }
    v_best_offset_prefetch_ut_check("M-SRAM-HOLD-CHARACTERIZE", expected=expected, actual=actual)
    v_best_offset_prefetch_ut_check("M-MBIST-ACCESS-SELECT", expected=expected, actual=actual)
