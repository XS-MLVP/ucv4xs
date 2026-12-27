"""Known-answer self-checks for the independent prefetch reference model.

The expected answers below are fixed from the staged specification's equations
and constants.  They are intentionally kept in this test module instead of
being derived from the implementation under test or from ``sample.expected``.
Each sample also runs a deliberately wrong local rule and requires the correct
answer and wrong answer to remain distinguishable.
"""

from __future__ import annotations

import inspect
from typing import Any

import pytest

from suites.cache.l2.testbenches.v_best_offset_prefetch.model import reference_model as legacy_reference_model
from suites.cache.l2.testbenches.v_best_offset_prefetch.tests.fixtures import reference_model_fixture
from suites.cache.l2.testbenches.v_best_offset_prefetch.model import (
    MODEL_PROVENANCE,
    IndependentPrefetchOracle,
    KnownModelSample,
    StudentPoolEntry,
    TeacherResponse,
    classify_tlb_response,
    evaluate_issue_gate,
    known_model_samples,
    predict_candidate,
    predict_output_payload,
    recent_probe_key,
    recent_write_key,
    select_student_entry,
    select_victim_slot,
    student_filter_coordinate,
)

_VADDR_MASK = (1 << 50) - 1
_PADDR_MASK = (1 << 48) - 1
_RECENT_MASK = (1 << 26) - 1


_KNOWN_ANSWERS: dict[str, Any] = {
    "MODEL-ADDR-POSITIVE": {
        "vaddr": 0x48D1600,
        "paddr": 0x1234567855C0,
        "same_page": True,
        "payload": {
            "io_req_bits_tag": 0x12345678,
            "io_req_bits_set": 0x157,
            "io_req_bits_vaddr": 0x123458,
            "io_req_bits_needT": 1,
            "io_req_bits_source": 0xA5,
            "io_req_bits_cdpPfDepth": 0,
        },
    },
    "MODEL-ADDR-NEGATIVE-WRAP": {
        "vaddr": 0x48CFFC0,
        "paddr": 0x12345677FFC0,
        "same_page": False,
        "payload_vaddr": 0x1233FF,
        "payload_tag": 0x12345677,
        "payload_set": 0x3FF,
    },
    "MODEL-ADDR-CROSS-PAGE": {
        "vaddr": 0x48D1040,
        "paddr": 0x20040,
        "same_page": False,
        "payload_tag": 2,
        "payload_set": 1,
        "payload_vaddr": 0x123441,
    },
    "MODEL-ISSUE-GATE": {
        "conf_13": True,
        "conf_14": False,
        "degree_zero": False,
    },
    "MODEL-DELAY-ZERO": {
        "effective_latency": 300,
        "capacity": 16,
    },
    "MODEL-RECENT-KEY": {
        "set_index": 0x34,
        "tag": 0x234,
    },
    "MODEL-RECENT-DIRECTION": {
        "hit": True,
        "probe_key": {"set_index": 0x34, "tag": 0x234},
    },
    "MODEL-TEACHER-STRICT-TIE": {
        "best_offset": 0x38B,
        "best_score": 1,
    },
    "MODEL-TEACHER-SATURATION": {
        "phase_end_pulse": 1,
        "phase_best_offset": 0x38B,
        "phase_issue_enable": 1,
        "state_after": 0,
    },
    "MODEL-STUDENT-FILTER-COLLISION": {
        "coordinate_a": {"set_index": 1, "bit_index": 0},
        "coordinate_b": {"set_index": 1, "bit_index": 0},
    },
    "MODEL-STUDENT-RANK-TIE": {
        "selected_slot": 1,
    },
    "MODEL-STUDENT-VICTIM-TIE": {
        "victim_slot": 3,
    },
    "MODEL-TLB-FILTER": {
        "pbmt_1": "drop",
        "pbmt_3": "keep",
        "first_miss": "replay",
        "second_miss": "drop",
    },
    "MODEL-OUTPUT-DEPTH": {
        "cdpPfDepth_for_nonzero_candidates": 0,
    },
}


def _wrapped_fixture_function():
    getter = getattr(reference_model_fixture, "_get_wrapped_function", None)
    if callable(getter):
        return getter()
    return inspect.unwrap(reference_model_fixture)


def _sign_extend_10(value: int) -> int:
    return value - (1 << 10) if value & (1 << 9) else value


def _recent_key_26(address: int) -> dict[str, int]:
    address &= _RECENT_MASK
    return {
        "set_index": ((address >> 6) & 0xFF) ^ ((address >> 14) & 0xFF),
        "tag": (address >> 14) & 0xFFF,
    }


def _local_candidate(
    inputs: dict[str, Any],
    *,
    signed: bool = True,
    apply_offset: bool = True,
    same_page_override: bool | None = None,
) -> dict[str, Any]:
    base_vaddr = (inputs["vaddr"] << 6) & _VADDR_MASK
    base_paddr = (
        (((inputs["tag"] << 10) | inputs["set_index"]) << 6) & _PADDR_MASK
    )
    raw_offset = inputs["issue_offset"] if apply_offset else 0
    signed_offset = _sign_extend_10(raw_offset) if signed else raw_offset
    delta = signed_offset * 64
    candidate_vaddr = (base_vaddr + delta) & _VADDR_MASK
    candidate_paddr = (base_paddr + delta) & _PADDR_MASK
    same_page = (candidate_vaddr >> 12) == (base_vaddr >> 12)
    if same_page_override is not None:
        same_page = same_page_override
    payload = {
        "io_req_bits_tag": (candidate_paddr >> 16) & 0xFFFFFFFF,
        "io_req_bits_set": (candidate_paddr >> 6) & 0x3FF,
        "io_req_bits_vaddr": candidate_vaddr >> 6,
        "io_req_bits_needT": inputs["need_t"],
        "io_req_bits_source": inputs["source"],
        "io_req_bits_cdpPfDepth": 0,
    }
    return {
        "vaddr": candidate_vaddr,
        "paddr": candidate_paddr,
        "same_page": same_page,
        "payload": payload,
    }


def _tlb_response(fields: dict[str, int]) -> dict[str, int]:
    response = {
        "paddr": 0,
        "pbmt": 0,
        "miss": 0,
        "gpf_ld": 0,
        "pf_ld": 0,
        "af_ld": 0,
        "pmp_ld": 0,
        "pmp_mmio": 0,
    }
    response.update(fields)
    return response


def _student_entries(inputs: dict[str, Any], *, all_slots: bool) -> list[StudentPoolEntry]:
    entries: list[StudentPoolEntry] = []
    for slot in range(4):
        key = f"slot{slot}"
        if key not in inputs:
            if all_slots:
                raise AssertionError(f"missing {key} in victim sample")
            continue
        value = inputs[key]
        entries.append(
            StudentPoolEntry(
                slot=slot,
                valid=1,
                offset=value["offset"],
                confidence=value["confidence"],
                current_coverage=value.get("coverage", 0),
                previous_coverage=value.get("previous_coverage", 0),
            )
        )
    return entries


def _actual_answer(
    model: IndependentPrefetchOracle, sample: KnownModelSample
) -> Any:
    inputs = dict(sample.inputs)

    if sample.subject == "candidate":
        candidate = predict_candidate(
            inputs["tag"],
            inputs["set_index"],
            inputs["vaddr"],
            inputs["issue_offset"],
            need_t=inputs["need_t"],
            source=inputs["source"],
        )
        payload = dict(candidate.output_payload)
        if sample.sample_id == "MODEL-ADDR-POSITIVE":
            return {
                "vaddr": candidate.vaddr,
                "paddr": candidate.paddr,
                "same_page": candidate.same_page,
                "payload": payload,
            }
        if sample.sample_id == "MODEL-ADDR-NEGATIVE-WRAP":
            return {
                "vaddr": candidate.vaddr,
                "paddr": candidate.paddr,
                "same_page": candidate.same_page,
                "payload_vaddr": payload["io_req_bits_vaddr"],
                "payload_tag": payload["io_req_bits_tag"],
                "payload_set": payload["io_req_bits_set"],
            }
        return {
            "vaddr": candidate.vaddr,
            "paddr": candidate.paddr,
            "same_page": candidate.same_page,
            "payload_tag": payload["io_req_bits_tag"],
            "payload_set": payload["io_req_bits_set"],
            "payload_vaddr": payload["io_req_bits_vaddr"],
        }

    if sample.subject == "issue_gate":
        def allowed(conf: int, values: dict[str, int]) -> bool:
            return evaluate_issue_gate(
                train_fire=1,
                enable=values["enable"],
                selected_enable=values["selected_enable"],
                teacher_disabled=values["teacher_disabled"],
                issue_gate_conf=conf,
                feedback_degree=values["feedback_degree"],
            ).allowed

        return {
            "conf_13": allowed(13, inputs["conf_13"]),
            "conf_14": allowed(14, inputs["conf_14"]),
            "degree_zero": allowed(13, inputs["degree_zero"]),
        }

    if sample.subject == "delay_queue":
        return {
            "effective_latency": model.delay.effective_latency(
                inputs["configured_latency"]
            ),
            "capacity": model.delay.capacity,
        }

    if sample.subject == "recent_table":
        if sample.sample_id == "MODEL-RECENT-KEY":
            key = recent_write_key(inputs["address"])
            return {"set_index": key.set_index, "tag": key.tag}
        while model.recent.scan_active:
            model.recent.step_reset_scan()
        model.recent.write_address(inputs["written_address"])
        probe = recent_probe_key(inputs["query_base"], inputs["test_offset"])
        return {
            "hit": model.recent.lookup_now(
                inputs["query_base"], inputs["test_offset"]
            ),
            "probe_key": {"set_index": probe.set_index, "tag": probe.tag},
        }

    if sample.subject == "teacher_phase":
        model.teacher.step(training_accepted=1)
        if sample.sample_id == "MODEL-TEACHER-STRICT-TIE":
            result = None
            for ptr in inputs["hit_ptrs"]:
                result = model.teacher.step(
                    response=TeacherResponse(ptr=ptr, hit=1)
                )
            assert result is not None
            return {
                "best_offset": result.best_offset,
                "best_score": result.best_score,
            }
        result = None
        for _ in range(inputs["hit_count"]):
            result = model.teacher.step(
                response=TeacherResponse(ptr=inputs["hit_ptr"], hit=1)
            )
        assert result is not None
        return {
            "phase_end_pulse": result.phase_end_pulse,
            "phase_best_offset": result.phase_best_offset,
            "phase_issue_enable": result.phase_issue_enable,
            "state_after": result.state,
        }

    if sample.subject == "student_filter":
        coordinate_a = student_filter_coordinate(inputs["address_a"])
        coordinate_b = student_filter_coordinate(inputs["address_b"])
        return {
            "coordinate_a": {
                "set_index": coordinate_a.set_index,
                "bit_index": coordinate_a.bit_index,
            },
            "coordinate_b": {
                "set_index": coordinate_b.set_index,
                "bit_index": coordinate_b.bit_index,
            },
        }

    if sample.subject == "student_ranking":
        entries = _student_entries(inputs, all_slots=False)
        selected = select_student_entry(entries)
        assert selected is not None
        return {"selected_slot": selected.slot}

    if sample.subject == "student_victim":
        entries = _student_entries(inputs, all_slots=True)
        return {"victim_slot": select_victim_slot(entries)}

    if sample.subject == "tlb_filter":
        result: dict[str, str] = {}
        for name in ("pbmt_1", "pbmt_3", "first_miss", "second_miss"):
            response = _tlb_response(inputs[name])
            prior_misses = 1 if name == "second_miss" else 0
            result[name] = classify_tlb_response(
                response, prior_misses=prior_misses
            ).disposition.value
        return result

    if sample.subject == "output_payload":
        depths = []
        for degree in inputs["feedback_degree_values"]:
            if degree == 0:
                continue
            payload = predict_output_payload(
                0x4000,
                0x8000,
                need_t=1,
                source=1,
            )
            depths.append(payload["io_req_bits_cdpPfDepth"])
        return {"cdpPfDepth_for_nonzero_candidates": max(depths)}

    raise AssertionError(f"unsupported sample subject: {sample.subject}")


def _wrong_answer(sample: KnownModelSample) -> Any:
    inputs = dict(sample.inputs)

    if sample.sample_id == "MODEL-ADDR-POSITIVE":
        wrong = _local_candidate(inputs, apply_offset=False)
        return {
            "vaddr": wrong["vaddr"],
            "paddr": wrong["paddr"],
            "same_page": wrong["same_page"],
            "payload": wrong["payload"],
        }

    if sample.sample_id == "MODEL-ADDR-NEGATIVE-WRAP":
        wrong = _local_candidate(inputs, signed=False)
        payload = wrong["payload"]
        return {
            "vaddr": wrong["vaddr"],
            "paddr": wrong["paddr"],
            "same_page": wrong["same_page"],
            "payload_vaddr": payload["io_req_bits_vaddr"],
            "payload_tag": payload["io_req_bits_tag"],
            "payload_set": payload["io_req_bits_set"],
        }

    if sample.sample_id == "MODEL-ADDR-CROSS-PAGE":
        wrong = _local_candidate(inputs, same_page_override=True)
        payload = wrong["payload"]
        return {
            "vaddr": wrong["vaddr"],
            "paddr": wrong["paddr"],
            "same_page": wrong["same_page"],
            "payload_tag": payload["io_req_bits_tag"],
            "payload_set": payload["io_req_bits_set"],
            "payload_vaddr": payload["io_req_bits_vaddr"],
        }

    if sample.subject == "issue_gate":
        def wrong_allowed(conf: int, values: dict[str, int]) -> bool:
            blocked = (
                values["enable"] == 0
                or (values["selected_enable"] == 0 and values["teacher_disabled"] == 1)
                or conf == 15
            )
            return not blocked

        return {
            "conf_13": wrong_allowed(13, inputs["conf_13"]),
            "conf_14": wrong_allowed(14, inputs["conf_14"]),
            "degree_zero": wrong_allowed(13, inputs["degree_zero"]),
        }

    if sample.subject == "delay_queue":
        return {
            "effective_latency": inputs["configured_latency"],
            "capacity": 16,
        }

    if sample.sample_id == "MODEL-RECENT-KEY":
        key = _recent_key_26(inputs["address"])
        key["set_index"] = inputs["address"] & 0xFF
        return key

    if sample.sample_id == "MODEL-RECENT-DIRECTION":
        written = _recent_key_26(inputs["written_address"])
        wrong_query = (
            (inputs["query_base"] & _RECENT_MASK)
            + inputs["test_offset"] * 64
        ) & _RECENT_MASK
        probe = _recent_key_26(wrong_query)
        return {"hit": probe == written, "probe_key": probe}

    if sample.sample_id == "MODEL-TEACHER-STRICT-TIE":
        return {"best_offset": 0x36D, "best_score": 1}

    if sample.sample_id == "MODEL-TEACHER-SATURATION":
        return {
            "phase_end_pulse": 0,
            "phase_best_offset": 0x38B,
            "phase_issue_enable": 1,
            "state_after": 1,
        }

    if sample.subject == "student_filter":
        def raw_coordinate(address: int) -> dict[str, int]:
            return {
                "set_index": (address >> 12) & 0x3F,
                "bit_index": (address >> 6) & 0x3F,
            }

        return {
            "coordinate_a": raw_coordinate(inputs["address_a"]),
            "coordinate_b": raw_coordinate(inputs["address_b"]),
        }

    if sample.subject == "student_ranking":
        entries = _student_entries(inputs, all_slots=False)
        selected = max(
            entries,
            key=lambda entry: (
                entry.current_coverage,
                entry.confidence,
                -abs(entry.signed_offset),
                -entry.signed_offset,
                -entry.slot,
            ),
        )
        return {"selected_slot": selected.slot}

    if sample.subject == "student_victim":
        entries = _student_entries(inputs, all_slots=True)
        victim = min(
            entries,
            key=lambda entry: (
                entry.confidence,
                entry.previous_coverage,
                -abs(entry.signed_offset),
                entry.signed_offset,
                entry.slot,
            ),
        )
        return {"victim_slot": victim.slot}

    if sample.subject == "tlb_filter":
        def wrong_disposition(response: dict[str, int]) -> str:
            if response["miss"]:
                return "replay"
            if response["pbmt"] == 3:
                return "drop"
            return "keep"

        return {
            name: wrong_disposition(_tlb_response(inputs[name]))
            for name in ("pbmt_1", "pbmt_3", "first_miss", "second_miss")
        }

    if sample.subject == "output_payload":
        return {
            "cdpPfDepth_for_nonzero_candidates": max(
                inputs["feedback_degree_values"]
            )
        }

    raise AssertionError(f"unsupported wrong-rule sample: {sample.sample_id}")


_SAMPLES = known_model_samples()


@pytest.mark.parametrize("sample", _SAMPLES, ids=lambda sample: sample.sample_id)
@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_known_answer_and_wrong_control(
    v_best_offset_prefetch_reference_model: IndependentPrefetchOracle,
    sample: KnownModelSample,
) -> None:
    """Accept the fixed answer and reject a nearby wrong implementation."""

    expected = _KNOWN_ANSWERS[sample.sample_id]
    actual = _actual_answer(v_best_offset_prefetch_reference_model, sample)
    wrong = _wrong_answer(sample)

    assert actual == expected
    assert sample.expected == expected
    assert sample.wrong_result != expected
    assert wrong != expected
    assert actual != wrong


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_fixture_isolated_and_cleaned(monkeypatch) -> None:
    """Create a fresh oracle per test and reset it on normal and error exits."""

    reset_calls: list[tuple[int, int]] = []
    original_reset = IndependentPrefetchOracle.reset

    def tracked_reset(
        self: IndependentPrefetchOracle, *, epoch: int = 0
    ) -> None:
        reset_calls.append((id(self), epoch))
        original_reset(self, epoch=epoch)

    monkeypatch.setattr(IndependentPrefetchOracle, "reset", tracked_reset)
    fixture_function = _wrapped_fixture_function()

    normal_generator = fixture_function()
    first = next(normal_generator)
    request = {
        "tag": 0x12345678,
        "set_index": 0x155,
        "need_t": 1,
        "source": 0xA5,
        "vaddr": 0x123456,
    }
    first.record_observed_acceptance(request, epoch=1, cycle=1)
    assert first.summary().observed_acceptances == 1
    with pytest.raises(StopIteration):
        next(normal_generator)
    assert reset_calls == [(id(first), 0)]
    assert first.summary().observed_acceptances == 0

    reset_calls.clear()
    error_generator = fixture_function()
    second = next(error_generator)
    assert second is not first
    second.observe_training_edge(
        request,
        ready=1,
        cycle=1,
        issue_offset=2,
    )
    assert second.summary().accepted_trainings == 1
    with pytest.raises(RuntimeError, match="injected model fixture failure"):
        error_generator.throw(RuntimeError("injected model fixture failure"))
    assert reset_calls == [(id(second), 0)]
    assert second.summary().accepted_trainings == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_canonical_model_preserves_legacy_oracle_and_provenance() -> None:
    """The canonical path owns the API while the recovered legacy path stays usable."""

    assert issubclass(
        IndependentPrefetchOracle,
        legacy_reference_model.IndependentPrefetchOracle,
    )
    assert predict_candidate is legacy_reference_model.predict_candidate
    assert MODEL_PROVENANCE["configuration"].startswith(
        "public-9b0eeb0a5 DefaultConfig"
    )
    assert MODEL_PROVENANCE["source_status"].startswith("inferred/open")

    model = IndependentPrefetchOracle()
    provenance = model.provenance_summary()
    assert provenance["actual_usage"].startswith("comparison methods only")
    assert provenance["summary"].outstanding_candidates == 0
    assert provenance["summary"].outstanding_tlb_requests == 0
