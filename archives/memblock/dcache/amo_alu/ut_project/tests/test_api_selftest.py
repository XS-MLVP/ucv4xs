"""Minimal transaction API self-check for the AMOALU environment.

These checks verify request/domain validation, the explicit offer -> response
-> completion lifecycle, fixed independent expected answers and transaction
conservation.  They are marked `selftest` and do not count as DUT functional
coverage credit.
"""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch, XEventKind, XPhase

from checker import (
    MINIMAL_LEGAL_API_CASES,
    AmoaluChecker,
    fixed_case_reference_mismatches,
    minimal_legal_api_cases,
)
from transactions import (
    AmoaluRequest,
    classify_domain,
    request_from_mapping,
)

ACTIVE_SCENARIOS = {
    "S-IFACE-COMBO",
    "S-MASK-MERGE",
    "S-ADD-NARROW-P1",
    "S-ADD-NARROW-P2",
    "S-ADD-WIDE-CARRY",
    "S-ADD-ODD",
    "S-LOGIC-AND",
    "S-LOGIC-XOR",
    "S-LOGIC-OR",
    "S-CMP-NARROW-P1",
    "S-CMP-NARROW-P2",
    "S-CMP-WIDE-64",
    "S-CMP-WIDE-32",
    "S-CMP-ODD",
    "S-CMD-DEFAULT",
}


@pytest.mark.selftest
@pytest.mark.toffee_functional_coverage(False)
def test_request_domain_validation_rejects_bad_fields_and_unknown_keys():
    request = AmoaluRequest(mask=0xFF, cmd=0x9, lhs=1, rhs=2)
    assert request.as_port_mapping() == {
        "io_mask": 0xFF,
        "io_cmd": 0x9,
        "io_lhs": 1,
        "io_rhs": 2,
    }
    assert request.to_mapping() == request.as_port_mapping()
    assert AmoaluRequest.from_mapping(request.to_mapping()) == request
    assert request_from_mapping(request.as_port_mapping()) == request

    bad_values = [
        {"mask": -1, "cmd": 0x8, "lhs": 0, "rhs": 0},
        {"mask": 0x100, "cmd": 0x8, "lhs": 0, "rhs": 0},
        {"mask": 0, "cmd": 0x20, "lhs": 0, "rhs": 0},
        {"mask": 0, "cmd": 0x8, "lhs": 1 << 64, "rhs": 0},
        {"mask": 0, "cmd": 0x8, "lhs": 0, "rhs": -1},
    ]
    for kwargs in bad_values:
        with pytest.raises(ValueError):
            AmoaluRequest(**kwargs)
    for bad in (True, 1.0, "1"):
        with pytest.raises(TypeError):
            AmoaluRequest(mask=bad, cmd=0x8, lhs=0, rhs=0)

    with pytest.raises(ValueError) as missing:
        request_from_mapping({"io_mask": 1, "io_cmd": 8, "io_lhs": 0})
    assert "io_rhs" in str(missing.value)
    with pytest.raises(ValueError) as extra:
        request_from_mapping(
            {
                "io_mask": 1,
                "io_cmd": 8,
                "io_lhs": 0,
                "io_rhs": 0,
                "io_out": 0,
            }
        )
    assert "io_out" in str(extra.value)
    with pytest.raises(TypeError):
        request_from_mapping([("io_mask", 1)])

    normal = classify_domain(0xFF, 0x9)
    assert normal.cmd_family == "xor"
    assert normal.mask_class == "p4_plus_wide"
    assert not normal.is_open
    open_default = classify_domain(0xF0, 0x3)
    assert open_default.cmd_family == "default_rhs"
    assert open_default.is_open
    open_high = classify_domain(0xFF, 0x15)
    assert open_high.cmd_family == "unclassified_high"
    assert open_high.is_open
    open_mask = classify_domain(0x05, 0x8)
    assert open_mask.mask_class == "p2_noncontiguous_open"
    assert open_mask.is_open
    assert classify_domain(0x03, 0x8).mask_class == "p2_aligned"
    assert classify_domain(0x07, 0x8).mask_class == "p3_open"
    assert request.domain.cmd_family == "xor"
    assert request.open_domain_reasons == ()


@pytest.mark.selftest
@pytest.mark.toffee_functional_coverage(False)
def test_minimal_legal_api_fixed_answers_cover_active_scenarios_and_match_reference():
    cases = minimal_legal_api_cases()
    assert cases is MINIMAL_LEGAL_API_CASES
    case_ids = [case.case_id for case in cases]
    assert len(case_ids) == len(set(case_ids))
    assert {case.scenario for case in cases} == ACTIVE_SCENARIOS
    assert fixed_case_reference_mismatches() == []
    assert any(case.open_domain for case in cases)
    assert any(not case.open_domain for case in cases)


@pytest.mark.selftest
@pytest.mark.toffee_functional_coverage(False)
async def test_api_offer_respond_complete_lifecycle_and_fixed_expected(env):
    await env.reset()
    case_xor = next(
        case for case in MINIMAL_LEGAL_API_CASES if case.case_id == "API-IFACE-XOR"
    )
    case_cut = next(
        case for case in MINIMAL_LEGAL_API_CASES if case.case_id == "API-ADD-WIDE-CUT"
    )

    offer = await env.offer(case_xor.request)
    assert offer.emitted is True
    assert offer.accepted is True
    assert offer.request is case_xor.request
    assert offer.accept_event.kind is XEventKind.COMB_STABLE

    observation = await env.respond(offer)
    assert observation.io_mask == case_xor.request.mask
    assert observation.io_cmd == case_xor.request.cmd
    assert observation.io_lhs == case_xor.request.lhs
    assert observation.io_rhs == case_xor.request.rhs
    assert observation.io_out == case_xor.expected_out
    assert observation.phase is XPhase.COMB_STABLE

    result = env.complete(
        offer.request, observation, expected_out=case_xor.expected_out
    )
    assert result.expected_out == case_xor.expected_out
    assert result.actual_out == case_xor.expected_out
    assert result.expected_source == "fixed_independent_answer"

    exchange = await env.exchange(case_cut.request)
    assert exchange.checked is True
    assert exchange.request is case_cut.request
    assert exchange.offer.accepted is True
    assert exchange.expected_out == case_cut.expected_out
    assert exchange.actual_out == case_cut.expected_out
    assert exchange.observation.io_out == case_cut.expected_out

    summary = await env.finish()
    assert summary == {
        "offered": 2,
        "drive_completed": 2,
        "observed": 2,
        "checked": 2,
        "sampled": 2,
        "pending": 0,
    }


@pytest.mark.selftest
@pytest.mark.toffee_functional_coverage(False)
async def test_api_fixed_expected_mismatch_is_rejected_before_completion(env):
    case = next(
        case for case in MINIMAL_LEGAL_API_CASES if case.case_id == "API-LOGIC-XOR"
    )
    offer = await env.offer(case.request)
    observation = await env.respond(offer)

    negative_checker = AmoaluChecker("api_fixed_negative")
    with pytest.raises(ScoreboardMismatch) as mismatch:
        negative_checker.check(
            case.request, observation, expected_out=case.expected_out ^ 1
        )
    assert "io_out" in str(mismatch.value)

    env.complete(offer.request, observation, expected_out=case.expected_out)
    summary = await env.finish()
    assert summary["offered"] == 1
    assert summary["checked"] == 1
    assert summary["pending"] == 0
