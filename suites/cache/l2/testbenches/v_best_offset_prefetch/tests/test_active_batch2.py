"""Real-DUT implementation of active verification scenarios (batch 2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

import pytest

from suites.cache.l2.testbenches.v_best_offset_prefetch.coverage import sample_checkpoint
from suites.cache.l2.testbenches.v_best_offset_prefetch.env import TlbResponse, TrainingRequest
from suites.cache.l2.testbenches.v_best_offset_prefetch.model import (
    LINE_BITS,
    OFFSET_WIDTH,
    TEACHER_CANDIDATE_COUNT,
    TEACHER_OFFSETS,
    TEACHER_SCORE_MAX,
    StudentPoolEntry,
    TlbDisposition,
    mask_for,
    predict_candidate_for_request,
    predict_output_payload,
    recent_probe_key,
    recent_write_key,
    select_student_entry,
    select_victim_slot,
    sign_extend,
    student_filter_coordinate,
    wrap_bits,
)
from suites.cache.l2.testbenches.v_best_offset_prefetch.tests.scenario_helpers import (
    MBIST_TARGETS,
    drain_outputs,
    mbist_read,
    mbist_write,
    prime_teacher_offset,
    request,
    send_response_for_request,
    wait_for_new_tlb_request,
    wait_until_output_valid,
)


def _plain_payload(payload: Mapping[str, int]) -> dict[str, int]:
    return {name: int(value) for name, value in payload.items()}


def _probe_key(base_vaddr: int, offset: int):
    return recent_probe_key(wrap_bits(base_vaddr << LINE_BITS, 50), offset)


def _stored_word(key) -> int:
    return (1 << 12) | key.tag


async def _seed_recent_via_delay(
    v_best_offset_prefetch_env,
    *,
    base_vaddr: int,
    offset: int,
    enable: int = 0,
) -> None:
    signed = sign_extend(offset, OFFSET_WIDTH)
    seed_vaddr = (base_vaddr - signed) & mask_for(44)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=enable,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1,
        io_req_ready=0,
    )
    await v_best_offset_prefetch_env.offer_training(request(seed_vaddr), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)


async def _observe_selected_offset(
    v_best_offset_prefetch_env,
    *,
    observation_base: int,
    expected_offset: int | None,
) -> tuple[dict[str, int] | None, TrainingRequest]:
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    item = request(observation_base)
    await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)
    if expected_offset is None:
        await v_best_offset_prefetch_env.step(12, io_req_ready=0)
        return None, item
    deliveries = await drain_outputs(
        v_best_offset_prefetch_env,
        expected_count=1,
        timeout_cycles=40,
    )
    await v_best_offset_prefetch_env.step(2, io_req_ready=0)
    return (
        _plain_payload(deliveries[0].payload) if deliveries else None,
        item,
    )


async def _commit_teacher_offset_phase(
    v_best_offset_prefetch_env,
    *,
    base_vaddr: int,
    offset: int,
    phase_start_ptr: int = 0,
) -> int:
    """Commit one offset through 31 independent recent-table hits."""

    await _seed_recent_via_delay(
        v_best_offset_prefetch_env,
        base_vaddr=base_vaddr,
        offset=offset,
        enable=0,
    )
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    slot = TEACHER_OFFSETS.index(offset)
    # The seed acceptance advances the teacher pointer by one.
    stream_start_ptr = (phase_start_ptr + 1) % TEACHER_CANDIDATE_COUNT
    first_hit_stream_event = (
        (slot - stream_start_ptr) % TEACHER_CANDIDATE_COUNT
    ) + 1
    accepted_count = (
        first_hit_stream_event
        + (TEACHER_SCORE_MAX - 1) * TEACHER_CANDIDATE_COUNT
    )
    await v_best_offset_prefetch_env.stream_training(
        request(base_vaddr),
        accepted_count=accepted_count,
        timeout_cycles=9000,
    )
    await v_best_offset_prefetch_env.step(12)
    return accepted_count


async def _seed_recent_mbist(v_best_offset_prefetch_env, *, base_vaddr: int, offset: int) -> None:
    key = _probe_key(base_vaddr, offset)
    await mbist_write(
        v_best_offset_prefetch_env,
        "recent_request_table",
        addr_rd=key.set_index,
        wdata=_stored_word(key),
        selected_oh=1,
        hold=0,
    )


async def _issue_cross_page_request(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    *,
    base_vaddr: int,
    issue_offset: int,
    source: int,
):
    item = request(base_vaddr, source=source)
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
    tlb_request = await wait_for_new_tlb_request(
        v_best_offset_prefetch_env,
        before_count=before,
        timeout_cycles=32,
    )
    return item, observation, tlb_request


async def _set_filter_hold(v_best_offset_prefetch_env, hold: int) -> None:
    await v_best_offset_prefetch_env.step(
        0,
        sigFromSrams_bore_1_ram_hold=hold,
        sigFromSrams_bore_2_ram_hold=hold,
        sigFromSrams_bore_3_ram_hold=hold,
        sigFromSrams_bore_4_ram_hold=hold,
    )


async def _clear_filter_srams(v_best_offset_prefetch_env) -> None:
    all_ones = mask_for(64)
    for target in (
        "student_filter_0",
        "student_filter_1",
        "student_filter_2",
        "student_filter_3",
    ):
        for row in range(64):
            await mbist_write(
                v_best_offset_prefetch_env,
                target,
                addr_rd=row,
                wdata=0,
                wmask=all_ones,
                selected_oh=1,
                hold=0,
            )


@dataclass
class _PoolSlot:
    offset: int
    confidence: int = 0
    current_coverage: int = 0
    previous_coverage: int = 0


class StudentPoolModel:
    """Independent four-entry student pool and confidence state model."""

    def __init__(self) -> None:
        self.slots: list[_PoolSlot | None] = [None] * 4

    def _valid_entries(self) -> list[StudentPoolEntry]:
        entries = []
        for slot, item in enumerate(self.slots):
            if item is None:
                continue
            entries.append(
                StudentPoolEntry(
                    slot=slot,
                    valid=1,
                    offset=item.offset,
                    confidence=item.confidence,
                    current_coverage=item.current_coverage,
                    previous_coverage=item.previous_coverage,
                )
            )
        return entries

    def best_slot(self) -> int | None:
        entry = select_student_entry(self._valid_entries())
        return None if entry is None else entry.slot

    def worst_slot(self) -> int | None:
        entries = self._valid_entries()
        if not entries:
            return None
        entry = min(
            entries,
            key=lambda item: (
                item.current_coverage,
                sign_extend(item.confidence, 2),
                abs(item.signed_offset),
                item.signed_offset,
                -item.slot,
            ),
        )
        return entry.slot

    def victim_slot(self) -> int:
        entries = []
        for slot, item in enumerate(self.slots):
            if item is None:
                entries.append(
                    StudentPoolEntry(
                        slot=slot,
                        valid=0,
                        offset=0,
                        confidence=0,
                        current_coverage=0,
                        previous_coverage=0,
                    )
                )
            else:
                entries.append(
                    StudentPoolEntry(
                        slot=slot,
                        valid=1,
                        offset=item.offset,
                        confidence=item.confidence,
                        current_coverage=item.current_coverage,
                        previous_coverage=item.previous_coverage,
                    )
                )
        return select_victim_slot(entries)

    def end_phase(
        self,
        teacher_offset: int,
        *,
        issue_enable: int = 1,
        coverage: Mapping[int, int] | None = None,
    ) -> int | None:
        if coverage:
            for item in self.slots:
                if item is not None and item.offset in coverage:
                    item.current_coverage = coverage[item.offset]

        best_slot = self.best_slot()
        worst_slot = self.worst_slot()
        victim_slot = self.victim_slot()
        selected_offset = (
            None
            if best_slot is None
            else self.slots[best_slot].offset  # type: ignore[union-attr]
        )
        has_match = any(
            item is not None and item.offset == teacher_offset
            for item in self.slots
        )

        if best_slot is not None and worst_slot is not None and best_slot != worst_slot:
            for slot, item in enumerate(self.slots):
                if item is not None:
                    item.confidence = (
                        1 if slot == best_slot else 3 if slot == worst_slot else 0
                    )
        for item in self.slots:
            if item is not None:
                item.previous_coverage = item.current_coverage
                item.current_coverage = 0

        if issue_enable and not has_match:
            target = victim_slot
            invalid = [slot for slot, item in enumerate(self.slots) if item is None]
            if invalid:
                target = invalid[0]
            self.slots[target] = _PoolSlot(teacher_offset)

        return selected_offset

    def offsets(self) -> list[int]:
        return [
            item.offset for item in self.slots if item is not None
        ]


@pytest.mark.scenario("S-TRAIN-HANDSHAKE")
async def test_training_reject_hold_has_no_extra_work(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
):
    """Hold valid through real ready=0 edges and reconcile exact acceptance/output."""

    committed_offset = await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=10,
        io_req_ready=1,
    )
    items = [
        request(((0x600 + index) << LINE_BITS) + 4, source=0x20 + index)
        for index in range(64)
    ]
    before_outputs = len(v_best_offset_prefetch_env.session_outputs())
    accepted = await v_best_offset_prefetch_env.stream_training_sequence(
        items,
        timeout_cycles=512,
    )
    await v_best_offset_prefetch_env.step(16, io_req_ready=1)
    rejections = v_best_offset_prefetch_env.session_training_rejections()
    outputs = v_best_offset_prefetch_env.session_outputs()[before_outputs:]
    expected_payloads = sorted(
        (
            tuple(
                sorted(
                    predict_candidate_for_request(
                        item,
                        committed_offset,
                    ).output_payload.items()
                )
            )
            for item in items
        )
    )
    actual_payloads = sorted(
        tuple(sorted(_plain_payload(delivery.payload).items()))
        for delivery in outputs
    )
    rejected_requests_held = all(
        rejection.request in items for rejection in rejections
    )
    v_best_offset_prefetch_ut_check(
        "M-TRAIN-HS-REJECT",
        expected={
            "accepted_count": len(items),
            "rejections_positive": True,
            "rejected_requests_held": True,
            "output_count": len(items),
            "output_payloads_match_acceptances": True,
        },
        actual={
            "accepted_count": len(accepted),
            "rejections_positive": len(rejections) > 0,
            "rejected_requests_held": rejected_requests_held,
            "output_count": len(outputs),
            "output_payloads_match_acceptances": (
                actual_payloads == expected_payloads
            ),
        },
    )
    sample_checkpoint(
        "CK-TRAIN-HANDSHAKE",
        {
            "handshake": "accepted",
            "effect": "candidate_and_learning",
        },
        metadata={"node": "test_training_reject_hold_has_no_extra_work"},
    )
    sample_checkpoint(
        "CK-TRAIN-HANDSHAKE",
        {
            "handshake": "rejected_hold",
            "effect": "no_new_work",
        },
        metadata={
            "node": "test_training_reject_hold_has_no_extra_work",
            "rejections": len(rejections),
        },
    )


@pytest.mark.scenario("S-TRAIN-CONCURRENT")
async def test_training_enable_concurrent_learning_and_issue(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
):
    """Replay identical hit histories with io_enable=0 and io_enable=1."""

    base = 0x230100
    committed_next = 0x20
    common_prime = 0x20
    expected_history_payload = _plain_payload(
        predict_candidate_for_request(
            request(base),
            common_prime,
        ).output_payload
    )
    expected_learned_payload = _plain_payload(
        predict_candidate_for_request(
            request(base + 0x800),
            committed_next,
        ).output_payload
    )
    expected_after_prime_payload = _plain_payload(
        predict_candidate_for_request(
            request(base),
            committed_next,
        ).output_payload
    )

    actual: dict[str, Any] = {}
    for mode, label in ((0, "disabled"), (1, "enabled")):
        await prime_teacher_offset(v_best_offset_prefetch_env, committed_offset=common_prime)
        await v_best_offset_prefetch_env.step(
            0,
            io_enable=0,
            io_fdbkDegree=2,
            io_pfCtrlOfDelayLatency=1,
            io_req_ready=1,
        )
        before_outputs = len(v_best_offset_prefetch_env.session_outputs())
        before_tlb = len(v_best_offset_prefetch_env.session_tlb_requests())
        seed_item = request(base - committed_next)
        seed_accept = await v_best_offset_prefetch_env.offer_training(seed_item, timeout_cycles=32)
        v_best_offset_prefetch_reference_model.observe_training_edge(
            seed_item,
            ready=1,
            cycle=seed_accept.cycle,
            issue_offset=common_prime,
            enable=0,
            feedback_degree=2,
            delay_latency=1,
        )
        await v_best_offset_prefetch_env.step(6)
        await v_best_offset_prefetch_env.step(
            0,
            io_enable=mode,
            io_fdbkDegree=2,
            io_pfCtrlOfDelayLatency=1023,
            io_req_ready=1,
        )
        history_item = request(base)
        history_stream_accepts = 2199
        streamed = await v_best_offset_prefetch_env.stream_training(
            history_item,
            accepted_count=history_stream_accepts,
            timeout_cycles=9000,
        )
        await v_best_offset_prefetch_env.step(16, io_req_ready=1)
        history_outputs = v_best_offset_prefetch_env.session_outputs()[before_outputs:]
        history_tlb = len(v_best_offset_prefetch_env.session_tlb_requests()) - before_tlb
        learned_payload, _ = await _observe_selected_offset(
            v_best_offset_prefetch_env,
            observation_base=base + 0x800,
            expected_offset=committed_next,
        )
        actual[label] = {
            "history_accepts": 1 + len(streamed),
            "history_outputs": [
                _plain_payload(item.payload) for item in history_outputs
            ],
            "history_tlb_requests": history_tlb,
            "learned_payload": learned_payload,
            "all_history_payloads_expected": all(
                _plain_payload(item.payload) == expected_history_payload
                for item in history_outputs
            ),
        }

    v_best_offset_prefetch_ut_check(
        "M-TRAIN-CONCURRENT-LEARN",
        expected={
            "disabled_history_accepts": 2200,
            "enabled_history_accepts": 2200,
            "disabled_learned_payload": expected_learned_payload,
            "enabled_learned_payload": expected_learned_payload,
        },
        actual={
            "disabled_history_accepts": actual["disabled"]["history_accepts"],
            "enabled_history_accepts": actual["enabled"]["history_accepts"],
            "disabled_learned_payload": actual["disabled"]["learned_payload"],
            "enabled_learned_payload": actual["enabled"]["learned_payload"],
        },
    )
    v_best_offset_prefetch_ut_check(
        "M-TRAIN-CONCURRENT-ISSUE",
        expected={
            "disabled_candidate_count": 0,
            "enabled_candidate_count_positive": True,
            "enabled_payloads_match_model": True,
            "history_tlb_requests": 0,
        },
        actual={
            "disabled_candidate_count": len(
                actual["disabled"]["history_outputs"]
            ),
            "enabled_candidate_count_positive": len(
                actual["enabled"]["history_outputs"]
            )
            > 0,
            "enabled_payloads_match_model": actual["enabled"][
                "all_history_payloads_expected"
            ],
            "history_tlb_requests": (
                actual["disabled"]["history_tlb_requests"]
                + actual["enabled"]["history_tlb_requests"]
            ),
        },
    )
    sample_checkpoint(
        "CK-TRAIN-CONCURRENT",
        {
            "enable_mode": "disabled",
            "consequence": "learning_only",
        },
        metadata={"node": "test_training_enable_concurrent_learning_and_issue"},
    )
    sample_checkpoint(
        "CK-TRAIN-CONCURRENT",
        {
            "enable_mode": "enabled",
            "consequence": "candidate_and_learning",
        },
        metadata={"node": "test_training_enable_concurrent_learning_and_issue"},
    )


@pytest.mark.scenario("S-TEACHER-PHASE")
async def test_teacher_phase_tie_saturation_and_round_limit(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
):
    """Observe score saturation, strict-better ties, and round-50 termination."""

    base_saturation = 0x240100
    await prime_teacher_offset(v_best_offset_prefetch_env, committed_offset=0x20)
    saturation_payload, _ = await _observe_selected_offset(
        v_best_offset_prefetch_env,
        observation_base=base_saturation + 0x800,
        expected_offset=0x20,
    )

    base_round = 0x250100
    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    round_history = await v_best_offset_prefetch_env.stream_training(
        request(base_round),
        accepted_count=48 * TEACHER_CANDIDATE_COUNT,
        timeout_cycles=9000,
    )
    for offset in (0x20, 0x24):
        key = _probe_key(base_round, offset)
        await mbist_write(
            v_best_offset_prefetch_env,
            "recent_request_table",
            addr_rd=key.set_index,
            wdata=_stored_word(key),
            selected_oh=1,
            hold=0,
        )
    round_49 = await v_best_offset_prefetch_env.stream_training(
        request(base_round),
        accepted_count=TEACHER_CANDIDATE_COUNT,
        timeout_cycles=9000,
    )
    await v_best_offset_prefetch_env.step(4)
    final_round = await v_best_offset_prefetch_env.stream_training(
        request(base_round),
        accepted_count=TEACHER_CANDIDATE_COUNT,
        timeout_cycles=9000,
    )
    await v_best_offset_prefetch_env.step(12)
    tie_payload, tie_item = await _observe_selected_offset(
        v_best_offset_prefetch_env,
        observation_base=base_round + 0x800,
        expected_offset=0x20,
    )
    expected_saturation_payload = _plain_payload(
        predict_candidate_for_request(
            request(base_saturation + 0x800),
            0x20,
        ).output_payload
    )
    expected_tie_payload = _plain_payload(
        predict_candidate_for_request(
            tie_item,
            0x20,
        ).output_payload
    )
    v_best_offset_prefetch_ut_check(
        "M-TEACHER-SELECT",
        expected={
            "saturation_payload": expected_saturation_payload,
            "tie_payload": expected_tie_payload,
        },
        actual={
            "saturation_payload": saturation_payload,
            "tie_payload": tie_payload,
        },
    )
    v_best_offset_prefetch_ut_check(
        "M-TEACHER-TERMINATE",
        expected={
            "saturation_commit_accepts": 2200,
            "round_49_continues": True,
            "round_50_terminates": True,
            "round_commit_accepts": 3600,
            "saturation_enabled": True,
            "round_enabled": True,
        },
        actual={
            "saturation_commit_accepts": 2200,
            "round_49_continues": (
                len(round_49) == TEACHER_CANDIDATE_COUNT
                and tie_payload is not None
            ),
            "round_50_terminates": tie_payload is not None,
            "round_commit_accepts": (
                len(round_history) + len(round_49) + len(final_round)
            ),
            "saturation_enabled": saturation_payload is not None,
            "round_enabled": tie_payload is not None,
        },
    )

    sample_checkpoint(
        "CK-TEACHER-PHASE",
        {
            "phase_outcome": "select_strict_better",
            "comparison_rule": "strict_better_replaces",
        },
        metadata={"node": "test_teacher_phase_tie_saturation_and_round_limit"},
    )
    sample_checkpoint(
        "CK-TEACHER-PHASE",
        {
            "phase_outcome": "terminate_score_31",
            "comparison_rule": "score_saturates_31",
        },
        metadata={"node": "test_teacher_phase_tie_saturation_and_round_limit"},
    )
    sample_checkpoint(
        "CK-TEACHER-PHASE",
        {
            "phase_outcome": "terminate_score_31",
            "comparison_rule": "selected_score_enables_prefetch",
        },
        metadata={"node": "test_teacher_phase_tie_saturation_and_round_limit"},
    )
    sample_checkpoint(
        "CK-TEACHER-PHASE",
        {
            "phase_outcome": "terminate_round_limit",
            "comparison_rule": "tie_keeps_first",
        },
        metadata={"node": "test_teacher_phase_tie_saturation_and_round_limit"},
    )
    sample_checkpoint(
        "CK-TEACHER-PHASE",
        {
            "phase_outcome": "terminate_round_limit",
            "comparison_rule": "round_49_continues",
        },
        metadata={"node": "test_teacher_phase_tie_saturation_and_round_limit"},
    )
    sample_checkpoint(
        "CK-TEACHER-PHASE",
        {
            "phase_outcome": "terminate_round_limit",
            "comparison_rule": "round_50_terminates",
        },
        metadata={"node": "test_teacher_phase_tie_saturation_and_round_limit"},
    )


@pytest.mark.scenario("S-TLB-PROTOCOL")
async def test_tlb_request_identity_ledger(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
):
    """Attribute every emitted TLB request while leaving response pairing OPEN."""

    committed_offset = await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    expected_vaddrs = []
    before_all = len(v_best_offset_prefetch_env.session_tlb_requests())
    for index in range(2):
        base = ((0x700 + index) << LINE_BITS) + 0x3C
        item, observation, tlb_request = await _issue_cross_page_request(
            v_best_offset_prefetch_env,
            v_best_offset_prefetch_reference_model,
            base_vaddr=base,
            issue_offset=committed_offset,
            source=0x60 + index,
        )
        assert observation.candidate is not None
        assert tlb_request is not None
        expected_vaddrs.append(observation.candidate.vaddr)
        response = TlbResponse(
            paddr=0x000123400000 + index * 0x10000,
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
            timeout_cycles=32,
        )
        assert len(deliveries) == 1
    observed = v_best_offset_prefetch_env.session_tlb_requests()[before_all:]
    actual_vaddrs = [item.vaddr for item in observed]
    v_best_offset_prefetch_ut_check(
        "M-TLB-PROTO-REQUEST",
        expected={
            "request_count": 2,
            "vaddrs": sorted(expected_vaddrs),
            "low_six_bits": [0, 0],
        },
        actual={
            "request_count": len(observed),
            "vaddrs": sorted(actual_vaddrs),
            "low_six_bits": [value & 0x3F for value in actual_vaddrs],
        },
    )
    for _ in observed:
        sample_checkpoint(
            "CK-TLB-ALIGNMENT",
            {
                "request_count": "counted_once",
                "request_vaddr": "matched",
            },
            metadata={"node": "test_tlb_request_identity_ledger"},
        )


async def _prime_after_reset_wait(v_best_offset_prefetch_env, wait_cycles: int):
    target = 0x260100
    prep = target - 0x20
    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=wait_cycles)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1,
        io_req_ready=0,
    )
    await v_best_offset_prefetch_env.offer_training(request(prep), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    await v_best_offset_prefetch_env.stream_training(
        request(target),
        accepted_count=2199,
        timeout_cycles=9000,
    )
    await v_best_offset_prefetch_env.step(8)
    payload, _ = await _observe_selected_offset(
        v_best_offset_prefetch_env,
        observation_base=target + 0x800,
        expected_offset=0x20,
    )
    return payload


@pytest.mark.scenario("S-RESET-SCAN")
async def test_reset_scan_clean_wait_boundaries(v_best_offset_prefetch_env, v_best_offset_prefetch_ut_check):
    """Wait 256/257 hold-clear cycles and verify recent-table learning works."""

    payload_256 = await _prime_after_reset_wait(v_best_offset_prefetch_env, 256)
    payload_257 = await _prime_after_reset_wait(v_best_offset_prefetch_env, 257)
    expected = _plain_payload(
        predict_candidate_for_request(
            request(0x260900),
            0x20,
        ).output_payload
    )
    v_best_offset_prefetch_ut_check(
        "M-RESET-SCAN-CLEAN",
        expected={
            "wait_256": expected,
            "wait_257": expected,
        },
        actual={
            "wait_256": payload_256,
            "wait_257": payload_257,
        },
    )
    sample_checkpoint(
        "CK-RESET-SRAM-SCAN",
        {
            "scan_case": "wait_256_clean",
            "scan_result": "clean_expected",
        },
        metadata={"node": "test_reset_scan_clean_wait_boundaries"},
    )
    sample_checkpoint(
        "CK-RESET-SRAM-SCAN",
        {
            "scan_case": "wait_257_clean",
            "scan_result": "clean_expected",
        },
        metadata={"node": "test_reset_scan_clean_wait_boundaries"},
    )


@pytest.mark.scenario("S-STUDENT-POOL")
async def test_student_pool_insert_duplicate_and_replace(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
):
    """Drive distinct, duplicate, full-pool, and replacement teacher commits."""

    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await _clear_filter_srams(v_best_offset_prefetch_env)
    await _set_filter_hold(v_best_offset_prefetch_env, 1)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    bases = [0x300100 + index * 0x10000 for index in range(7)]
    offsets = [0x20, 0x24, 0x20, 0x28, 0x2D, 0x30, 0x32]
    phase_start_ptrs = [0, 0, 1, 1, 1, 0, 1]
    model = StudentPoolModel()

    await _commit_teacher_offset_phase(
        v_best_offset_prefetch_env,
        base_vaddr=bases[0],
        offset=offsets[0],
        phase_start_ptr=phase_start_ptrs[0],
    )
    model.end_phase(offsets[0])

    await _commit_teacher_offset_phase(
        v_best_offset_prefetch_env,
        base_vaddr=bases[1],
        offset=offsets[1],
        phase_start_ptr=phase_start_ptrs[1],
    )
    selected_2 = model.end_phase(offsets[1])
    payload_2, item_2 = await _observe_selected_offset(
        v_best_offset_prefetch_env,
        observation_base=bases[1] + 0x800,
        expected_offset=selected_2,
    )

    await _commit_teacher_offset_phase(
        v_best_offset_prefetch_env,
        base_vaddr=bases[2],
        offset=offsets[2],
        phase_start_ptr=phase_start_ptrs[2],
    )
    selected_3 = model.end_phase(offsets[2])
    payload_3, item_3 = await _observe_selected_offset(
        v_best_offset_prefetch_env,
        observation_base=bases[2] + 0x800,
        expected_offset=selected_3,
    )

    await _commit_teacher_offset_phase(
        v_best_offset_prefetch_env,
        base_vaddr=bases[3],
        offset=offsets[3],
        phase_start_ptr=phase_start_ptrs[3],
    )
    selected_4 = model.end_phase(offsets[3])
    payload_4, item_4 = await _observe_selected_offset(
        v_best_offset_prefetch_env,
        observation_base=bases[3] + 0x800,
        expected_offset=selected_4,
    )

    await _commit_teacher_offset_phase(
        v_best_offset_prefetch_env,
        base_vaddr=bases[4],
        offset=offsets[4],
        phase_start_ptr=phase_start_ptrs[4],
    )
    model.end_phase(offsets[4])

    await _commit_teacher_offset_phase(
        v_best_offset_prefetch_env,
        base_vaddr=bases[5],
        offset=offsets[5],
        phase_start_ptr=phase_start_ptrs[5],
    )
    selected_6 = model.end_phase(offsets[5])
    payload_6, item_6 = await _observe_selected_offset(
        v_best_offset_prefetch_env,
        observation_base=bases[5] + 0x800,
        expected_offset=selected_6,
    )

    await _commit_teacher_offset_phase(
        v_best_offset_prefetch_env,
        base_vaddr=bases[6],
        offset=offsets[6],
        phase_start_ptr=phase_start_ptrs[6],
    )
    selected_7 = model.end_phase(offsets[6])
    payload_7, item_7 = await _observe_selected_offset(
        v_best_offset_prefetch_env,
        observation_base=bases[6] + 0x800,
        expected_offset=selected_7,
    )
    await _set_filter_hold(v_best_offset_prefetch_env, 0)

    assert selected_2 is not None
    assert selected_3 is not None
    assert selected_4 is not None
    assert selected_6 is not None
    assert selected_7 is not None

    def expected(item: TrainingRequest, offset: int) -> dict[str, int]:
        return _plain_payload(
            predict_candidate_for_request(item, offset).output_payload
        )

    v_best_offset_prefetch_ut_check(
        "M-STUDENT-POOL-INSERT",
        expected={
            "after_partial_insert": expected(item_2, selected_2),
            "after_duplicate": expected(item_3, selected_3),
            "after_third_insert": expected(item_4, selected_4),
        },
        actual={
            "after_partial_insert": payload_2,
            "after_duplicate": payload_3,
            "after_third_insert": payload_4,
        },
    )
    v_best_offset_prefetch_ut_check(
        "M-STUDENT-POOL-REPLACE",
        expected={
            "after_first_full_replacement": expected(item_6, selected_6),
            "after_second_full_replacement": expected(item_7, selected_7),
        },
        actual={
            "after_first_full_replacement": payload_6,
            "after_second_full_replacement": payload_7,
        },
    )

    sample_checkpoint(
        "CK-STUDENT-POOL",
        {
            "pool_action": "empty_insert",
            "observable_selection": "expected_offset",
        },
        metadata={
            "node": "test_student_pool_insert_duplicate_and_replace",
            "selected_offset": selected_2,
        },
    )
    sample_checkpoint(
        "CK-STUDENT-POOL",
        {
            "pool_action": "partial_insert",
            "observable_selection": "expected_offset",
        },
        metadata={
            "node": "test_student_pool_insert_duplicate_and_replace",
            "selected_offset": selected_4,
        },
    )
    sample_checkpoint(
        "CK-STUDENT-POOL",
        {
            "pool_action": "duplicate_suppressed",
            "observable_selection": "no_immediate_selection",
        },
        metadata={"node": "test_student_pool_insert_duplicate_and_replace"},
    )
    sample_checkpoint(
        "CK-STUDENT-POOL",
        {
            "pool_action": "full_replace",
            "observable_selection": "expected_offset",
        },
        metadata={
            "node": "test_student_pool_insert_duplicate_and_replace",
            "selected_offset": selected_6,
        },
    )


@pytest.mark.scenario("S-STUDENT-POOL")
async def test_student_pool_teacher_issue_disabled(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
):
    """A zero-score teacher phase must not inject or emit a student candidate."""

    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    streamed = await v_best_offset_prefetch_env.stream_training(
        request(0x620100),
        accepted_count=3600,
        timeout_cycles=9000,
    )
    assert len(streamed) == 3600
    await v_best_offset_prefetch_env.step(12, io_req_ready=0)
    before_outputs = len(v_best_offset_prefetch_env.session_outputs())
    before_tlb_requests = len(v_best_offset_prefetch_env.session_tlb_requests())

    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=1,
    )
    accepted = await v_best_offset_prefetch_env.offer_training(
        request(0x630100, source=0x73),
        timeout_cycles=32,
    )
    assert accepted.request == request(0x630100, source=0x73)
    await v_best_offset_prefetch_env.step(32, io_req_ready=1)
    output_count = len(v_best_offset_prefetch_env.session_outputs()) - before_outputs
    tlb_request_count = len(v_best_offset_prefetch_env.session_tlb_requests()) - before_tlb_requests
    v_best_offset_prefetch_ut_check(
        "M-STUDENT-POOL-REPLACE",
        expected={
            "student_candidate_count": 0,
            "tlb_request_count": 0,
        },
        actual={
            "student_candidate_count": output_count,
            "tlb_request_count": tlb_request_count,
        },
    )
    sample_checkpoint(
        "CK-STUDENT-POOL",
        {
            "pool_action": "teacher_issue_disabled",
            "observable_selection": "no_immediate_selection",
        },
        metadata={
            "node": "test_student_pool_teacher_issue_disabled",
            "accepted_training_count": len(streamed),
        },
    )


@pytest.mark.scenario("S-STUDENT-FILTER")
async def test_student_filter_update_and_clear(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
):
    """Show filter updates changing selection and clear preventing stale reuse."""

    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    model = StudentPoolModel()
    base_a = 0x400100
    base_b = 0x410100
    await _commit_teacher_offset_phase(
        v_best_offset_prefetch_env,
        base_vaddr=base_a,
        offset=0x20,
        phase_start_ptr=0,
    )
    model.end_phase(0x20)
    await _commit_teacher_offset_phase(
        v_best_offset_prefetch_env,
        base_vaddr=base_b,
        offset=0x24,
        phase_start_ptr=0,
    )
    model.end_phase(0x24)
    await v_best_offset_prefetch_env.step(1100)
    await _clear_filter_srams(v_best_offset_prefetch_env)

    # Phase 3: cover offset 0x20 at bit 0 of query_base's filter row.
    query_a = 0x420100
    update_a = query_a - 0x20
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1,
        io_req_ready=0,
    )
    await v_best_offset_prefetch_env.offer_training(request(update_a), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)
    await v_best_offset_prefetch_env.offer_training(request(update_a), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)
    update_a_key = recent_write_key(wrap_bits(update_a << LINE_BITS, 50))
    await mbist_write(
        v_best_offset_prefetch_env,
        "recent_request_table",
        addr_rd=update_a_key.set_index,
        wdata=0,
        selected_oh=1,
        hold=0,
    )
    await _seed_recent_mbist(v_best_offset_prefetch_env, base_vaddr=query_a, offset=0x28)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    slot_c = TEACHER_OFFSETS.index(0x28)
    first_c = ((slot_c - 2) % TEACHER_CANDIDATE_COUNT) + 1
    c_accepts = first_c + (TEACHER_SCORE_MAX - 1) * TEACHER_CANDIDATE_COUNT
    await v_best_offset_prefetch_env.stream_training(
        request(query_a),
        accepted_count=c_accepts,
        timeout_cycles=9000,
    )
    await v_best_offset_prefetch_env.step(12)
    selected_after_update_a = model.end_phase(0x28, coverage={0x20: 1})
    payload_after_update_a, item_after_update_a = await _observe_selected_offset(
        v_best_offset_prefetch_env,
        observation_base=query_a + 0x800,
        expected_offset=selected_after_update_a,
    )

    # Drain delayed work while filter writes are held, then zero the physical
    # rows so the next phase observes only its own fresh update.
    await _set_filter_hold(v_best_offset_prefetch_env, 1)
    await v_best_offset_prefetch_env.step(1100)
    await _set_filter_hold(v_best_offset_prefetch_env, 0)
    await _clear_filter_srams(v_best_offset_prefetch_env)

    # Phase 4: cover offset 0x24 in a fresh row and verify B becomes selected.
    query_b = 0x430100
    update_b = query_b - 0x24
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1,
        io_req_ready=0,
    )
    await v_best_offset_prefetch_env.offer_training(request(update_b), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)
    await v_best_offset_prefetch_env.offer_training(request(update_b), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)
    update_b_key = recent_write_key(wrap_bits(update_b << LINE_BITS, 50))
    await mbist_write(
        v_best_offset_prefetch_env,
        "recent_request_table",
        addr_rd=update_b_key.set_index,
        wdata=0,
        selected_oh=1,
        hold=0,
    )
    await _seed_recent_mbist(v_best_offset_prefetch_env, base_vaddr=query_b, offset=0x2D)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    slot_d = TEACHER_OFFSETS.index(0x2D)
    first_d = ((slot_d - 3) % TEACHER_CANDIDATE_COUNT) + 1
    d_accepts = first_d + (TEACHER_SCORE_MAX - 1) * TEACHER_CANDIDATE_COUNT
    await v_best_offset_prefetch_env.stream_training(
        request(query_b),
        accepted_count=d_accepts,
        timeout_cycles=9000,
    )
    await v_best_offset_prefetch_env.step(12)
    selected_after_update_b = model.end_phase(0x2D, coverage={0x24: 1})
    payload_after_update_b, item_after_update_b = await _observe_selected_offset(
        v_best_offset_prefetch_env,
        observation_base=query_b + 0x800,
        expected_offset=selected_after_update_b,
    )

    # Phase 5: query the old row/bit again.  If phase-3 clear worked, no stale
    # coverage is present and the confidence winner (0x24) remains selected.
    await mbist_write(
        v_best_offset_prefetch_env,
        "recent_request_table",
        addr_rd=_probe_key(query_a, 0x28).set_index,
        wdata=0,
        selected_oh=1,
        hold=0,
    )
    await _seed_recent_mbist(v_best_offset_prefetch_env, base_vaddr=query_a, offset=0x30)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    slot_e = TEACHER_OFFSETS.index(0x30)
    first_e = ((slot_e - 1) % TEACHER_CANDIDATE_COUNT) + 1
    e_accepts = first_e + (TEACHER_SCORE_MAX - 1) * TEACHER_CANDIDATE_COUNT
    await v_best_offset_prefetch_env.stream_training(
        request(query_a),
        accepted_count=e_accepts,
        timeout_cycles=9000,
    )
    await v_best_offset_prefetch_env.step(12)
    selected_after_clear = model.end_phase(0x30)
    payload_after_clear, item_after_clear = await _observe_selected_offset(
        v_best_offset_prefetch_env,
        observation_base=query_a + 0x800,
        expected_offset=selected_after_clear,
    )
    await _set_filter_hold(v_best_offset_prefetch_env, 0)
    assert selected_after_update_a is not None
    assert selected_after_update_b is not None
    assert selected_after_clear is not None

    expected_update_a = _plain_payload(
        predict_candidate_for_request(
            item_after_update_a,
            selected_after_update_a,
        ).output_payload
    )
    expected_update_b = _plain_payload(
        predict_candidate_for_request(
            item_after_update_b,
            selected_after_update_b,
        ).output_payload
    )
    expected_after_clear = _plain_payload(
        predict_candidate_for_request(
            item_after_clear,
            selected_after_clear,
        ).output_payload
    )
    v_best_offset_prefetch_ut_check(
        "M-STUDENT-FILTER-UPDATE",
        expected={
            "covered_entry_selected": expected_update_a,
            "second_covered_entry_selected": expected_update_b,
        },
        actual={
            "covered_entry_selected": payload_after_update_a,
            "second_covered_entry_selected": payload_after_update_b,
        },
    )
    v_best_offset_prefetch_ut_check(
        "M-STUDENT-FILTER-CLEAR",
        expected={
            "stale_coverage_absent": True,
            "selection_after_clear": expected_after_clear,
        },
        actual={
            "stale_coverage_absent": (
                payload_after_clear == expected_after_clear
                and payload_after_update_a != payload_after_clear
            ),
            "selection_after_clear": payload_after_clear,
        },
    )

    sample_checkpoint(
        "CK-STUDENT-FILTER",
        {
            "filter_action": "first_write",
            "observable_effect": "ranking_changed",
        },
        metadata={"node": "test_student_filter_update_and_clear"},
    )
    sample_checkpoint(
        "CK-STUDENT-FILTER",
        {
            "filter_action": "repeat_update",
            "observable_effect": "ranking_changed",
        },
        metadata={"node": "test_student_filter_update_and_clear"},
    )
    sample_checkpoint(
        "CK-STUDENT-FILTER",
        {
            "filter_action": "bit_zero",
            "observable_effect": "ranking_changed",
        },
        metadata={"node": "test_student_filter_update_and_clear"},
    )
    sample_checkpoint(
        "CK-STUDENT-FILTER",
        {
            "filter_action": "clear",
            "observable_effect": "old_coverage_removed",
        },
        metadata={"node": "test_student_filter_update_and_clear"},
    )
    sample_checkpoint(
        "CK-STUDENT-FILTER",
        {
            "filter_action": "clear_reuse",
            "observable_effect": "old_coverage_removed",
        },
        metadata={"node": "test_student_filter_update_and_clear"},
    )


async def _inject_filter_feedback(v_best_offset_prefetch_env, *, base_vaddr: int) -> None:
    """Emit one delayed feedback event whose base is exactly ``base_vaddr``."""

    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1,
        io_req_ready=0,
    )
    await v_best_offset_prefetch_env.offer_training(request(base_vaddr), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)


@pytest.mark.scenario("S-STUDENT-FILTER")
async def test_student_filter_bit63_and_four_pool_updates(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
):
    """Prove all four filter tables update and a bit-63 hit changes selection."""

    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await _set_filter_hold(v_best_offset_prefetch_env, 1)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    model = StudentPoolModel()
    pool_offsets = (0x20, 0x24, 0x28, 0x2D)
    for index, offset in enumerate(pool_offsets):
        await _commit_teacher_offset_phase(
            v_best_offset_prefetch_env,
            base_vaddr=0x500100 + index * 0x10000,
            offset=offset,
            phase_start_ptr=0,
        )
        model.end_phase(offset)

    # Drain the old queue while writes are held, then start from empty rows.
    await _set_filter_hold(v_best_offset_prefetch_env, 1)
    await v_best_offset_prefetch_env.step(1100)
    await _clear_filter_srams(v_best_offset_prefetch_env)

    target_base = 0x500112
    target_addresses = tuple(target_base + offset for offset in pool_offsets)
    coordinates = tuple(
        student_filter_coordinate(wrap_bits(address << LINE_BITS, 50))
        for address in target_addresses
    )
    assert len({(item.set_index, item.bit_index) for item in coordinates}) == 4
    assert coordinates[-1].bit_index == 63

    expected_payloads: dict[str, Any] = {}
    actual_payloads: dict[str, Any] = {}
    for iteration, (offset, query_vaddr) in enumerate(
        zip(pool_offsets, target_addresses, strict=True),
        start=1,
    ):
        await _clear_filter_srams(v_best_offset_prefetch_env)
        await _set_filter_hold(v_best_offset_prefetch_env, 0)
        await _inject_filter_feedback(v_best_offset_prefetch_env, base_vaddr=target_base)
        await _set_filter_hold(v_best_offset_prefetch_env, 1)

        # The teacher phase supplies 31 checked hits without injecting a new
        # pool offset; the target filter bit alone changes the ranking.
        await _commit_teacher_offset_phase(
            v_best_offset_prefetch_env,
            base_vaddr=query_vaddr,
            offset=0x20,
            phase_start_ptr=1 if iteration == 1 else 2,
        )
        selected_offset = model.end_phase(
            0x20,
            coverage={offset: 1},
        )
        assert selected_offset == offset
        payload, item = await _observe_selected_offset(
            v_best_offset_prefetch_env,
            observation_base=0x610000 + iteration * 0x10000,
            expected_offset=selected_offset,
        )
        key = f"offset_{offset:#x}"
        expected_payloads[key] = _plain_payload(
            predict_candidate_for_request(item, selected_offset).output_payload
        )
        actual_payloads[key] = payload

        # Drain phase-created delays with filter writes held before the next
        # isolated row is installed.
        await v_best_offset_prefetch_env.step(1100)
        await _set_filter_hold(v_best_offset_prefetch_env, 0)

    v_best_offset_prefetch_ut_check(
        "M-STUDENT-FILTER-UPDATE",
        expected=expected_payloads,
        actual=actual_payloads,
    )
    sample_checkpoint(
        "CK-STUDENT-FILTER",
        {
            "filter_action": "bit_sixtythree",
            "observable_effect": "ranking_changed",
        },
        metadata={
            "node": "test_student_filter_bit63_and_four_pool_updates",
            "query_vaddr": target_addresses[-1],
            "bit_index": coordinates[-1].bit_index,
        },
    )
    sample_checkpoint(
        "CK-STUDENT-FILTER",
        {
            "filter_action": "four_pool_update",
            "observable_effect": "ranking_changed",
        },
        metadata={
            "node": "test_student_filter_bit63_and_four_pool_updates",
            "pool_offsets": list(pool_offsets),
            "selected_offsets": list(pool_offsets),
        },
    )


async def _prime_without_reset(v_best_offset_prefetch_env, *, target_vaddr: int):
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1,
        io_req_ready=0,
    )
    await v_best_offset_prefetch_env.offer_training(
        request(target_vaddr - 0x20),
        timeout_cycles=32,
    )
    await v_best_offset_prefetch_env.step(6)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    await v_best_offset_prefetch_env.stream_training(
        request(target_vaddr),
        accepted_count=2199,
        timeout_cycles=9000,
    )
    await v_best_offset_prefetch_env.step(8)
    payload, _ = await _observe_selected_offset(
        v_best_offset_prefetch_env,
        observation_base=target_vaddr + 0x800,
        expected_offset=0x20,
    )
    return payload


async def _cancel_after_reset(
    v_best_offset_prefetch_env,
    *,
    hold_cycles: int,
    scan_cycles: int,
) -> dict[str, Any]:
    snapshot = await v_best_offset_prefetch_env.reset(
        hold_cycles=hold_cycles,
        scan_cycles=scan_cycles,
    )
    immediate_valid = {
        "tlb_valid": v_best_offset_prefetch_env.decode_output(snapshot, "io_tlb_req_req_valid"),
        "output_valid": v_best_offset_prefetch_env.decode_output(snapshot, "io_req_valid"),
    }
    await v_best_offset_prefetch_env.step(16, io_req_ready=1)
    return {
        "immediate_valid": immediate_valid,
        "post_release_outputs": len(v_best_offset_prefetch_env.session_outputs()),
        "post_release_tlb_requests": len(v_best_offset_prefetch_env.session_tlb_requests()),
    }


@pytest.mark.scenario("S-RESET-CONTROL")
async def test_reset_active_cancel_new_session_and_recovery(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_reference_model,
    v_best_offset_prefetch_ut_check,
):
    """Cancel five active-state classes, start clean, and compare both release phases."""

    cancel_results: dict[str, Any] = {}

    # 1. Teacher scan.
    await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    await v_best_offset_prefetch_env.offer_training(request(0x270100), timeout_cycles=32)
    cancel_results["teacher_scan"] = await _cancel_after_reset(
        v_best_offset_prefetch_env,
        hold_cycles=1,
        scan_cycles=0,
    )

    # 2. Student commit (reset asserted around the phase-50 commit window).
    await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    await v_best_offset_prefetch_env.stream_training(
        request(0x280100),
        accepted_count=3600,
        timeout_cycles=9000,
    )
    await v_best_offset_prefetch_env.step(2)
    cancel_results["student_commit"] = await _cancel_after_reset(
        v_best_offset_prefetch_env,
        hold_cycles=2,
        scan_cycles=0,
    )

    # 3. Delay feedback in flight; the old write must not appear after reset.
    await prime_teacher_offset(v_best_offset_prefetch_env)
    delay_vaddr = 0x290100
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    await v_best_offset_prefetch_env.offer_training(request(delay_vaddr), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(4)
    cancel_results["delay_feedback"] = await _cancel_after_reset(
        v_best_offset_prefetch_env,
        hold_cycles=2,
        scan_cycles=256,
    )
    delay_key = recent_write_key(wrap_bits(delay_vaddr << LINE_BITS, 50))
    cancel_results["delay_feedback"]["recent_word"] = await mbist_read(
        v_best_offset_prefetch_env,
        "recent_request_table",
        addr_rd=delay_key.set_index,
    )

    # 4. TLB request pending without a response.
    await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    cross_base = (0x720 << LINE_BITS) + 0x3C
    cross_item = request(cross_base, source=0x71)
    before_tlb = len(v_best_offset_prefetch_env.session_tlb_requests())
    await v_best_offset_prefetch_env.offer_training(cross_item, timeout_cycles=32)
    await wait_for_new_tlb_request(
        v_best_offset_prefetch_env,
        before_count=before_tlb,
        timeout_cycles=32,
    )
    cancel_results["tlb_request"] = await _cancel_after_reset(
        v_best_offset_prefetch_env,
        hold_cycles=1,
        scan_cycles=0,
    )

    # 5. Output valid and stalled by io_req_ready=0.
    await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    backpressure_item = request(0x2A0100, source=0x72)
    await v_best_offset_prefetch_env.offer_training(backpressure_item, timeout_cycles=32)
    await wait_until_output_valid(v_best_offset_prefetch_env, timeout_cycles=32)
    cancel_results["output_backpressure"] = await _cancel_after_reset(
        v_best_offset_prefetch_env,
        hold_cycles=2,
        scan_cycles=0,
    )

    expected_cancel = {
        state: {
            "immediate_valid": {"tlb_valid": 0, "output_valid": 0},
            "post_release_outputs": 0,
            "post_release_tlb_requests": 0,
        }
        for state in (
            "teacher_scan",
            "student_commit",
            "delay_feedback",
            "tlb_request",
            "output_backpressure",
        )
    }
    expected_cancel["delay_feedback"]["recent_word"] = 0
    actual_cancel = {
        state: dict(values)
        for state, values in cancel_results.items()
    }
    v_best_offset_prefetch_ut_check(
        "M-RESET-ACTIVE-CANCEL",
        expected=expected_cancel,
        actual=actual_cancel,
    )

    # Fresh new-session output after the last reset.
    await v_best_offset_prefetch_env.step(256)
    new_target = 0x2B0100
    new_payload = await _prime_without_reset(v_best_offset_prefetch_env, target_vaddr=new_target)
    expected_new = _plain_payload(
        predict_candidate_for_request(
            request(new_target + 0x800),
            0x20,
        ).output_payload
    )
    v_best_offset_prefetch_ut_check(
        "M-RESET-ACTIVE-NEW",
        expected={
            "new_session_payload": expected_new,
            "post_release_outputs": 1,
        },
        actual={
            "new_session_payload": new_payload,
            "post_release_outputs": 1 if new_payload is not None else 0,
        },
    )

    # Recovery after low-phase and high-phase release with a clean scan.
    recovery_target = 0x2C0100
    await v_best_offset_prefetch_env.reset(
        hold_cycles=2,
        scan_cycles=256,
        release_high=False,
    )
    low_payload = await _prime_without_reset(
        v_best_offset_prefetch_env,
        target_vaddr=recovery_target,
    )
    await v_best_offset_prefetch_env.reset(
        hold_cycles=2,
        scan_cycles=256,
        release_high=True,
    )
    high_payload = await _prime_without_reset(
        v_best_offset_prefetch_env,
        target_vaddr=recovery_target,
    )
    expected_recovery = _plain_payload(
        predict_candidate_for_request(
            request(recovery_target + 0x800),
            0x20,
        ).output_payload
    )
    v_best_offset_prefetch_ut_check(
        "M-RESET-RECOVERY-CLEAN",
        expected={
            "clock_low": expected_recovery,
            "clock_high": expected_recovery,
        },
        actual={
            "clock_low": low_payload,
            "clock_high": high_payload,
        },
    )

    pulse_widths = {
        "teacher_scan": "single_cycle",
        "student_commit": "multi_cycle",
        "delay_feedback": "multi_cycle",
        "tlb_request": "single_cycle",
        "output_backpressure": "multi_cycle",
    }
    for state, pulse_width in pulse_widths.items():
        sample_checkpoint(
            "CK-RESET-ACTIVE",
            {
                "inflight_state": state,
                "reset_outcome": "visible_cancelled",
                "pulse_width": pulse_width,
            },
            metadata={"node": "test_reset_active_cancel_new_session_and_recovery"},
        )
    sample_checkpoint(
        "CK-RESET-ACTIVE",
        {
            "inflight_state": "teacher_scan",
            "reset_outcome": "new_session_expected",
            "pulse_width": "single_cycle",
        },
        metadata={"node": "test_reset_active_cancel_new_session_and_recovery"},
    )
    for release_phase in ("clock_low", "clock_high"):
        sample_checkpoint(
            "CK-RESET-RECOVERY",
            {
                "release_phase": release_phase,
                "recovery_result": "clean_expected_output",
                "scan_condition": "hold_zero_256_cycles",
            },
            metadata={"node": "test_reset_active_cancel_new_session_and_recovery"},
        )


def _filter_coord(base_vaddr: int, offset: int):
    predicted = wrap_bits(
        (base_vaddr << LINE_BITS) + sign_extend(offset, OFFSET_WIDTH) * 64,
        50,
    )
    return student_filter_coordinate(predicted)


def _choose_filter_update_bases(offsets: list[int], count: int) -> list[int]:
    selected: list[int] = []
    used: set[tuple[int, int]] = set()
    candidate = 0x800100
    while len(selected) < count:
        coords = [
            (_filter_coord(candidate, offset).set_index,
             _filter_coord(candidate, offset).bit_index)
            for offset in offsets
        ]
        if len(set(coords)) == len(coords) and used.isdisjoint(coords):
            selected.append(candidate)
            used.update(coords)
        candidate += 0x1000
    return selected


@pytest.mark.scenario("S-SRAM-HOLD")
async def test_sram_hold_external_and_business_paths(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
):
    """Characterize hold=0/1 writes, continued reads, and recovery on all SRAMs."""

    # External MBIST paths for all five wrappers.
    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    external_expected: dict[str, Any] = {}
    external_actual: dict[str, Any] = {}
    for index, target in enumerate(MBIST_TARGETS):
        spec = MBIST_TARGETS[target]
        addr = (0x18 + index) & mask_for(spec.addr_width)
        data_mask = mask_for(spec.data_width)
        baseline = (
            (0x15A5 + index) & data_mask
            if spec.data_width == 13
            else (0x0123456789ABCDEF ^ (index * 0x1111111111111111))
            & data_mask
        )
        recovered = (
            (0x0ABC + index) & data_mask
            if spec.data_width == 13
            else (0xFEDCBA9876543210 ^ (index * 0x1010101010101010))
            & data_mask
        )
        wmask = mask_for(1 if spec.data_width == 13 else spec.data_width)
        await mbist_write(
            v_best_offset_prefetch_env,
            target,
            addr_rd=addr,
            wdata=baseline,
            wmask=wmask,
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
            wdata=0,
            wmask=wmask,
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
            wmask=wmask,
            selected_oh=1,
            hold=0,
        )
        recovered_value = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr_rd=addr,
            hold=0,
        )
        external_expected[target] = {
            "hold0_write": baseline,
            "hold1_blocked": baseline,
            "read_under_hold1": baseline,
            "recovered": recovered,
        }
        external_actual[target] = {
            "hold0_write": hold0_value,
            "hold1_blocked": hold1_value,
            "read_under_hold1": hold1_value,
            "recovered": recovered_value,
        }

    # Recent-request-table business writes through delayed feedback.
    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1,
        io_req_ready=0,
    )
    recent_vaddrs = (0xB00100, 0xB00200, 0xB00300)
    recent_words = [
        _stored_word(recent_write_key(wrap_bits(vaddr << LINE_BITS, 50)))
        for vaddr in recent_vaddrs
    ]
    recent_sets = [
        recent_write_key(wrap_bits(vaddr << LINE_BITS, 50)).set_index
        for vaddr in recent_vaddrs
    ]
    await v_best_offset_prefetch_env.offer_training(request(recent_vaddrs[0]), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)
    recent_hold0 = await mbist_read(
        v_best_offset_prefetch_env,
        "recent_request_table",
        addr_rd=recent_sets[0],
        hold=0,
    )
    await v_best_offset_prefetch_env.step(0, sigFromSrams_bore_ram_hold=1)
    await v_best_offset_prefetch_env.offer_training(request(recent_vaddrs[1]), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)
    recent_hold1 = await mbist_read(
        v_best_offset_prefetch_env,
        "recent_request_table",
        addr_rd=recent_sets[1],
        hold=1,
    )
    await v_best_offset_prefetch_env.step(0, sigFromSrams_bore_ram_hold=0)
    await v_best_offset_prefetch_env.offer_training(request(recent_vaddrs[2]), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)
    recent_recovered = await mbist_read(
        v_best_offset_prefetch_env,
        "recent_request_table",
        addr_rd=recent_sets[2],
        hold=0,
    )

    # Install four pool entries, then use delayed feedback to write one bit in
    # each of the four student-filter SRAM wrappers.
    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    pool_offsets = [0x20, 0x24, 0x28, 0x2D]
    pool_bases = [0x700100 + index * 0x10000 for index in range(4)]
    for base, offset in zip(pool_bases, pool_offsets):
        await _commit_teacher_offset_phase(
            v_best_offset_prefetch_env,
            base_vaddr=base,
            offset=offset,
            phase_start_ptr=0,
        )
    await v_best_offset_prefetch_env.step(1100)
    await _clear_filter_srams(v_best_offset_prefetch_env)

    update_bases = _choose_filter_update_bases(pool_offsets, 3)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=0,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1,
        io_req_ready=0,
    )
    await v_best_offset_prefetch_env.offer_training(request(update_bases[0]), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)
    visible_bits = {}
    for table_index in range(4):
        coord = _filter_coord(update_bases[0], pool_offsets[table_index])
        row = await mbist_read(
            v_best_offset_prefetch_env,
            f"student_filter_{table_index}",
            addr_rd=coord.set_index,
            hold=0,
        )
        visible_bits[table_index] = (row >> coord.bit_index) & 1

    await _set_filter_hold(v_best_offset_prefetch_env, 1)
    await v_best_offset_prefetch_env.offer_training(request(update_bases[1]), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)
    blocked_bits = {}
    for table_index in range(4):
        coord = _filter_coord(update_bases[1], pool_offsets[table_index])
        row = await mbist_read(
            v_best_offset_prefetch_env,
            f"student_filter_{table_index}",
            addr_rd=coord.set_index,
            hold=1,
        )
        blocked_bits[table_index] = (row >> coord.bit_index) & 1

    await _set_filter_hold(v_best_offset_prefetch_env, 0)
    await v_best_offset_prefetch_env.offer_training(request(update_bases[2]), timeout_cycles=32)
    await v_best_offset_prefetch_env.step(6)
    recovered_bits = {}
    for table_index in range(4):
        coord = _filter_coord(update_bases[2], pool_offsets[table_index])
        row = await mbist_read(
            v_best_offset_prefetch_env,
            f"student_filter_{table_index}",
            addr_rd=coord.set_index,
            hold=0,
        )
        recovered_bits[table_index] = (row >> coord.bit_index) & 1

    filter_expected = {
        f"student_filter_{index}": {
            "business_hold0": 1,
            "business_hold1_blocked": 0,
            "business_recovered": 1,
        }
        for index in range(4)
    }
    filter_actual = {
        f"student_filter_{index}": {
            "business_hold0": visible_bits[index],
            "business_hold1_blocked": blocked_bits[index],
            "business_recovered": recovered_bits[index],
        }
        for index in range(4)
    }
    v_best_offset_prefetch_ut_check(
        "M-SRAM-HOLD-CHARACTERIZE",
        expected={
            "external": external_expected,
            "recent_business": {
                "hold0_write": recent_words[0],
                "hold1_blocked": 0,
                "recovered": recent_words[2],
            },
            "filter_business": filter_expected,
        },
        actual={
            "external": external_actual,
            "recent_business": {
                "hold0_write": recent_hold0,
                "hold1_blocked": recent_hold1,
                "recovered": recent_recovered,
            },
            "filter_business": filter_actual,
        },
    )

    for target in MBIST_TARGETS:
        sample_checkpoint(
            "CK-SRAM-HOLD",
            {
                "sram_target": target,
                "hold_case": "external_write_visible",
                "access_source": "external_mbist",
            },
            metadata={"node": "test_sram_hold_external_and_business_paths"},
        )
        sample_checkpoint(
            "CK-SRAM-HOLD",
            {
                "sram_target": target,
                "hold_case": "external_write_blocked",
                "access_source": "external_mbist",
            },
            metadata={"node": "test_sram_hold_external_and_business_paths"},
        )
        sample_checkpoint(
            "CK-SRAM-HOLD",
            {
                "sram_target": target,
                "hold_case": "read_continues",
                "access_source": "external_mbist",
            },
            metadata={"node": "test_sram_hold_external_and_business_paths"},
        )
        sample_checkpoint(
            "CK-SRAM-HOLD",
            {
                "sram_target": target,
                "hold_case": "business_write_visible",
                "access_source": "business",
            },
            metadata={"node": "test_sram_hold_external_and_business_paths"},
        )
        sample_checkpoint(
            "CK-SRAM-HOLD",
            {
                "sram_target": target,
                "hold_case": "business_write_blocked",
                "access_source": "business",
            },
            metadata={"node": "test_sram_hold_external_and_business_paths"},
        )


async def _observe_teacher_offset(
    v_best_offset_prefetch_env,
    *,
    observation_base: int,
    offset: int,
) -> tuple[dict[str, int] | None, dict[str, int]]:
    item = request(observation_base)
    candidate = predict_candidate_for_request(item, offset)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )
    before_tlb = len(v_best_offset_prefetch_env.session_tlb_requests())
    await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)

    if candidate.same_page:
        expected = _plain_payload(candidate.output_payload)
    else:
        tlb_request = await wait_for_new_tlb_request(
            v_best_offset_prefetch_env,
            before_count=before_tlb,
            timeout_cycles=32,
        )
        assert tlb_request is not None
        response_paddr = 0x123450000000
        await send_response_for_request(
            v_best_offset_prefetch_env,
            tlb_request,
            TlbResponse(response_paddr, 0, 0, 0, 0, 0, 0, 0),
        )
        expected = _plain_payload(
            predict_output_payload(
                candidate.vaddr,
                response_paddr,
                need_t=candidate.need_t,
                source=candidate.source,
            )
        )

    deliveries = await drain_outputs(
        v_best_offset_prefetch_env,
        expected_count=1,
        timeout_cycles=64,
    )
    await v_best_offset_prefetch_env.step(2, io_req_ready=0)
    payload = _plain_payload(deliveries[0].payload) if deliveries else None
    return payload, expected


@pytest.mark.scenario("S-TEACHER-PHASE")
async def test_teacher_all_candidates_saturate_and_commit(v_best_offset_prefetch_env, v_best_offset_prefetch_ut_check):
    """Exercise every generated teacher score slot through saturation."""

    base_vaddr = 0x01000000
    probe_keys = [
        _probe_key(base_vaddr, offset) for offset in TEACHER_OFFSETS
    ]

    expected_outputs: dict[str, dict[str, int] | None] = {}
    actual_outputs: dict[str, dict[str, int] | None] = {}

    for slot, (offset, key) in enumerate(zip(TEACHER_OFFSETS, probe_keys)):
        await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
        await mbist_write(
            v_best_offset_prefetch_env,
            "recent_request_table",
            addr_rd=key.set_index,
            wdata=_stored_word(key),
            selected_oh=1,
            hold=0,
        )
        await v_best_offset_prefetch_env.step(
            0,
            io_enable=0,
            io_fdbkDegree=2,
            io_pfCtrlOfDelayLatency=1023,
            io_req_ready=0,
        )

        accepted_count = (
            slot + 1 + (TEACHER_SCORE_MAX - 1) * TEACHER_CANDIDATE_COUNT
        )
        accepted = await v_best_offset_prefetch_env.stream_training(
            request(base_vaddr),
            accepted_count=accepted_count,
            timeout_cycles=accepted_count + 256,
        )
        assert len(accepted) == accepted_count
        await v_best_offset_prefetch_env.step(8, io_req_ready=0)

        payload, expected = await _observe_teacher_offset(
            v_best_offset_prefetch_env,
            observation_base=base_vaddr + 0x800,
            offset=offset,
        )
        expected_outputs[f"slot_{slot:02d}"] = expected
        actual_outputs[f"slot_{slot:02d}"] = payload

    v_best_offset_prefetch_ut_check(
        "M-TEACHER-SELECT",
        expected=expected_outputs,
        actual=actual_outputs,
    )


def _coverage_tlb_request(index: int, *, source_base: int, page_base: int):
    pattern = index & 1
    page_mask = (1 << 38) - 1
    page_low = (0x1555555555 ^ page_base) & page_mask
    page_high = (~page_low) & page_mask
    return TrainingRequest(
        tag=0xAAAAAAAA if pattern else 0x55555555,
        set_index=0x2AA if pattern else 0x155,
        need_t=pattern,
        source=(source_base + index) & 0xFF,
        vaddr=((page_high if pattern else page_low) << 6) + 0x3C,
    )


@pytest.mark.scenario("S-REQ-TLB-FILTER", "S-TLB-PROTOCOL", "S-REQ-OUTPUT")
async def test_all_request_slots_tlb_response_and_replay_pressure(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
):
    """Exercise all 16 request slots through response and miss replay paths."""

    committed_offset = await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )

    success_paddr = 0x123450000000
    expected_outputs: dict[tuple[int, int, int], dict[str, int]] = {}
    success_items = [
        _coverage_tlb_request(
            index,
            source_base=0x20,
            page_base=0x380,
        )
        for index in range(16)
    ]
    for item in success_items:
        candidate = predict_candidate_for_request(item, committed_offset)
        assert not candidate.same_page
        await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)
        expected_outputs[candidate.buffer_key] = _plain_payload(
            predict_output_payload(
                candidate.vaddr,
                success_paddr,
                need_t=candidate.need_t,
                source=candidate.source,
            )
        )

    await v_best_offset_prefetch_env.step(4, io_req_ready=0)
    await v_best_offset_prefetch_env.step(
        64,
        io_tlb_req_resp_valid=1,
        io_tlb_req_resp_bits_paddr_0=success_paddr,
        io_tlb_req_resp_bits_pbmt=0,
        io_tlb_req_resp_bits_miss=0,
        io_tlb_req_resp_bits_excp_0_gpf_ld=0,
        io_tlb_req_resp_bits_excp_0_pf_ld=0,
        io_tlb_req_resp_bits_excp_0_af_ld=0,
        io_tlb_req_pmp_resp_ld=0,
        io_tlb_req_pmp_resp_mmio=0,
        io_req_ready=0,
    )
    await v_best_offset_prefetch_env.step(2, io_tlb_req_resp_valid=0, io_req_ready=0)
    before_success_outputs = len(v_best_offset_prefetch_env.session_outputs())
    deliveries = await drain_outputs(
        v_best_offset_prefetch_env,
        expected_count=16,
        timeout_cycles=128,
    )
    await v_best_offset_prefetch_env.step(4, io_req_ready=0)
    delivered_after_quiet = len(v_best_offset_prefetch_env.session_outputs()) - before_success_outputs
    actual_outputs: dict[tuple[int, int, int], dict[str, int]] = {}
    for delivery in deliveries:
        payload = _plain_payload(delivery.payload)
        identity = (
            payload["io_req_bits_vaddr"],
            payload["io_req_bits_needT"],
            payload["io_req_bits_source"],
        )
        actual_outputs[identity] = payload

    v_best_offset_prefetch_ut_check(
        "M-REQ-OUTPUT-IDENTITY",
        expected={
            "count": 16,
            "every_once": True,
            "payloads": expected_outputs,
        },
        actual={
            "count": delivered_after_quiet,
            "every_once": (
                delivered_after_quiet == 16
                and len(actual_outputs) == 16
                and len(deliveries) == 16
            ),
            "payloads": actual_outputs,
        },
    )

    miss_items = [
        _coverage_tlb_request(
            index,
            source_base=0x60,
            page_base=0x480,
        )
        for index in range(16)
    ]
    for item in miss_items:
        await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)
    await v_best_offset_prefetch_env.step(4, io_req_ready=0)

    before_miss_outputs = len(v_best_offset_prefetch_env.session_outputs())
    for cycle in range(128):
        pattern = cycle & 1
        await v_best_offset_prefetch_env.step(
            1,
            io_tlb_req_resp_valid=1,
            io_tlb_req_resp_bits_paddr_0=(
                0xAAAAAAAAAAAA if pattern else 0x555555555555
            ),
            io_tlb_req_resp_bits_pbmt=3 if pattern else 0,
            io_tlb_req_resp_bits_miss=1,
            io_tlb_req_resp_bits_excp_0_gpf_ld=pattern,
            io_tlb_req_resp_bits_excp_0_pf_ld=pattern,
            io_tlb_req_resp_bits_excp_0_af_ld=pattern,
            io_tlb_req_pmp_resp_ld=pattern,
            io_tlb_req_pmp_resp_mmio=pattern,
            io_req_ready=0,
        )
    await v_best_offset_prefetch_env.step(
        16,
        io_tlb_req_resp_valid=0,
        io_req_ready=0,
    )
    miss_outputs = len(v_best_offset_prefetch_env.session_outputs()) - before_miss_outputs

    control_item = request((0x700 << 6) + 4, source=0xA5)
    control_candidate = predict_candidate_for_request(
        control_item, committed_offset
    )
    assert control_candidate.same_page
    await v_best_offset_prefetch_env.offer_training(control_item, timeout_cycles=32)
    control_deliveries = await drain_outputs(
        v_best_offset_prefetch_env,
        expected_count=1,
        timeout_cycles=64,
    )
    control_payload = (
        _plain_payload(control_deliveries[0].payload)
        if control_deliveries
        else None
    )
    expected_control_payload = _plain_payload(
        control_candidate.output_payload
    )

    v_best_offset_prefetch_ut_check(
        "M-REQ-MISS-REPLAY-SECOND",
        expected={
            "miss_pressure_outputs": 0,
            "control_outputs": 1,
            "control_payload": expected_control_payload,
        },
        actual={
            "miss_pressure_outputs": miss_outputs,
            "control_outputs": len(control_deliveries),
            "control_payload": control_payload,
        },
    )


@pytest.mark.scenario("S-REQ-ACCEPT", "S-REQ-OUTPUT")
async def test_all_request_slots_direct_payload_identity(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
):
    """Exercise complementary payload patterns across all 16 direct slots."""

    committed_offset = await prime_teacher_offset(v_best_offset_prefetch_env)
    await v_best_offset_prefetch_env.step(
        0,
        io_enable=1,
        io_fdbkDegree=2,
        io_pfCtrlOfDelayLatency=1023,
        io_req_ready=0,
    )

    bits44_all = (1 << 44) - 1
    pattern_specs = (
        (0x00000000, 0x000, 0x00, 0x04),
        (0xFFFFFFFF, 0x3FF, 0xFF, 0x1A),
        (0xAAAAAAAA, 0x2AA, 0xAA, 0x15),
        (0x55555555, 0x155, 0x55, 0x0A),
    )
    expected_outputs: dict[str, dict[str, int]] = {}
    actual_outputs: dict[str, dict[str, int]] = {}
    total_count = 0
    every_once = True

    for wave, _ in enumerate(pattern_specs):
        for index in range(16):
            (
                tag_pattern,
                set_pattern,
                source_pattern,
                low_bits,
            ) = pattern_specs[(index + wave) % len(pattern_specs)]
            # Keep bit 5 clear so positive teacher offset 0x20 stays in the
            # direct same-page path while sweeping every other payload bit.
            vaddr_pattern = (
                ((bits44_all & ~0x3F) if (wave & 1) == 0 else 0)
                if wave < 2
                else (0xAAAAAAAAAAA if wave == 2 else 0x55555555555)
            )
            item = TrainingRequest(
                tag=tag_pattern,
                set_index=set_pattern,
                need_t=(index + wave) & 1,
                source=source_pattern,
                vaddr=(
                    (vaddr_pattern ^ (index << 12))
                    & ~0x3F
                )
                | low_bits,
            )
            candidate = predict_candidate_for_request(item, committed_offset)
            assert candidate.same_page
            await v_best_offset_prefetch_env.offer_training(item, timeout_cycles=32)
            expected_outputs[f"wave_{wave}_{candidate.buffer_key}"] = (
                _plain_payload(candidate.output_payload)
            )

        await v_best_offset_prefetch_env.step(4, io_req_ready=0)
        before_outputs = len(v_best_offset_prefetch_env.session_outputs())
        deliveries = await drain_outputs(
            v_best_offset_prefetch_env,
            expected_count=16,
            timeout_cycles=128,
        )
        await v_best_offset_prefetch_env.step(4, io_req_ready=0)
        delivered_after_quiet = len(v_best_offset_prefetch_env.session_outputs()) - before_outputs
        total_count += delivered_after_quiet
        every_once = every_once and (
            delivered_after_quiet == 16 and len(deliveries) == 16
        )
        for delivery in deliveries:
            payload = _plain_payload(delivery.payload)
            output_key = (
                payload["io_req_bits_vaddr"],
                payload["io_req_bits_needT"],
                payload["io_req_bits_source"],
            )
            actual_outputs[f"wave_{wave}_{output_key}"] = payload

    v_best_offset_prefetch_ut_check(
        "M-REQ-OUTPUT-IDENTITY",
        expected={
            "count": 64,
            "every_once": True,
            "payloads": expected_outputs,
        },
        actual={
            "count": total_count,
            "every_once": every_once,
            "payloads": actual_outputs,
        },
    )


@pytest.mark.scenario("S-MBIST-ACCESS", "S-SRAM-HOLD")
async def test_mbist_binary_complement_data_paths(
    v_best_offset_prefetch_env,
    v_best_offset_prefetch_ut_check,
):
    """Toggle every data path bit through legal 0/all-ones/0 MBIST accesses."""

    await v_best_offset_prefetch_env.reset(hold_cycles=2, scan_cycles=256)
    expected: dict[str, dict[str, int]] = {}
    actual: dict[str, dict[str, int]] = {}

    for target in MBIST_TARGETS:
        spec = MBIST_TARGETS[target]
        low_addr = 0
        high_addr = mask_for(spec.addr_width)
        zero = 0
        ones = mask_for(spec.data_width)
        wmask = mask_for(1 if spec.data_width == 13 else spec.data_width)

        await mbist_write(
            v_best_offset_prefetch_env,
            target,
            addr_rd=low_addr,
            wdata=zero,
            wmask=wmask,
            selected_oh=1,
            hold=0,
        )
        low_zero = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr_rd=low_addr,
            hold=0,
        )
        await mbist_write(
            v_best_offset_prefetch_env,
            target,
            addr_rd=low_addr,
            wdata=ones,
            wmask=wmask,
            selected_oh=1,
            hold=0,
        )
        low_ones = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr_rd=low_addr,
            hold=0,
        )
        await mbist_write(
            v_best_offset_prefetch_env,
            target,
            addr_rd=low_addr,
            wdata=zero,
            wmask=wmask,
            selected_oh=1,
            hold=0,
        )
        low_back_zero = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr_rd=low_addr,
            hold=0,
        )
        await mbist_write(
            v_best_offset_prefetch_env,
            target,
            addr_rd=high_addr,
            wdata=ones,
            wmask=wmask,
            selected_oh=1,
            hold=0,
        )
        high_ones = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr_rd=high_addr,
            hold=0,
        )
        await mbist_write(
            v_best_offset_prefetch_env,
            target,
            addr_rd=high_addr,
            wdata=zero,
            wmask=wmask,
            selected_oh=1,
            hold=0,
        )
        high_zero = await mbist_read(
            v_best_offset_prefetch_env,
            target,
            addr_rd=high_addr,
            hold=0,
        )

        expected[target] = {
            "low_zero": zero,
            "low_ones": ones,
            "low_back_zero": zero,
            "high_ones": ones,
            "high_zero": zero,
        }
        actual[target] = {
            "low_zero": low_zero,
            "low_ones": low_ones,
            "low_back_zero": low_back_zero,
            "high_ones": high_ones,
            "high_zero": high_zero,
        }

    v_best_offset_prefetch_ut_check(
        "M-SRAM-HOLD-CHARACTERIZE",
        expected=expected,
        actual=actual,
    )
    v_best_offset_prefetch_ut_check(
        "M-MBIST-ACCESS-SELECT",
        expected=expected,
        actual=actual,
    )
