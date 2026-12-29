"""Positive and negative self-checks for the independent slice1 model."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest

try:
    from suites.cache.l2.testbenches.slice1.env import (
        ARequest,
        D_RESPONSE_SPEC_WIDTHS,
        DResponse,
        DResponseExpectation,
    )
    from suites.cache.l2.testbenches.slice1.model import (
        RESPONSE_SPEC_WIDTHS,
        ModelViolation,
        ModelViolationCode,
        Slice1ReferenceModel,
        expected_response_properties,
    )
except ImportError:
    from suites.cache.l2.testbenches.slice1.env import (
        ARequest,
        D_RESPONSE_SPEC_WIDTHS,
        DResponse,
        DResponseExpectation,
    )
    from suites.cache.l2.testbenches.slice1.model import (
        RESPONSE_SPEC_WIDTHS,
        ModelViolation,
        ModelViolationCode,
        Slice1ReferenceModel,
        expected_response_properties,
    )


def make_request(source: int, *, address: int = 0x1000) -> ARequest:
    """Build one legal-width logical A request without touching a DUT."""
    return ARequest(
        opcode=4,
        param=0,
        size=6,
        source=source,
        address=address,
        req_source=0,
        alias=0,
        vaddr=address,
        need_hint=0,
        corrupt=0,
    )


def make_response(source: int, **overrides: int) -> DResponse:
    """Build one specification-width response sample for model controls."""
    fields = {
        "opcode": 1,
        "param": 0,
        "source": source,
        "sink": 0,
        "denied": 0,
        "echo_is_keyword": 0,
        "data": 0,
        "corrupt": 0,
        "sampled_widths": dict(D_RESPONSE_SPEC_WIDTHS),
    }
    fields.update(overrides)
    return DResponse(**fields)


def assert_violation(code: ModelViolationCode, action) -> ModelViolation:
    with pytest.raises(ModelViolation) as caught:
        action()
    assert caught.value.code is code
    return caught.value


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_known_sample_derives_only_source_property(slice1_reference_model):
    """Matching identities pass while open D fields are not over-constrained."""
    model = slice1_reference_model
    assert model.summary().accepted_requests == 0
    request = make_request(0x31)
    expected = model.accept_a(request)

    assert dict(RESPONSE_SPEC_WIDTHS) == dict(D_RESPONSE_SPEC_WIDTHS)
    assert expected.fields == {"source": 0x31}
    assert expected.exact is False
    assert expected_response_properties(request) == expected
    assert model.pending_for_source(0x31) == 1

    response = make_response(
        0x31,
        opcode=0xA,
        param=3,
        sink=0x7E,
        denied=1,
        echo_is_keyword=1,
        data=(1 << 255) | 0xA5,
        corrupt=1,
    )
    model.observe_d(response, expected=expected)
    summary = model.assert_quiescent()
    assert summary.accepted_requests == 1
    assert summary.observed_responses == 1
    assert summary.outstanding_total == 0
    assert dict(summary.outstanding_by_source) == {}


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_fixture_close_releases_all_history(slice1_reference_model):
    """The fixture-owned model can be drained without touching any DUT state."""
    model = slice1_reference_model
    model.accept_a(make_request(0x35))
    assert model.summary().outstanding_total == 1

    model.close()
    summary = model.assert_quiescent()
    assert summary.accepted_requests == 0
    assert summary.observed_responses == 0
    assert summary.outstanding_total == 0

    model.accept_a(make_request(0x36))
    model.observe_d(make_response(0x36))
    assert model.assert_quiescent().accepted_requests == 1


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_rejects_invalid_request_without_creating_obligation(slice1_reference_model):
    """Request-width validation precedes history mutation in the fixture model."""
    model = slice1_reference_model
    valid_payload = vars(make_request(0x3A))
    invalid = SimpleNamespace(**{**valid_payload, "source": 1 << 8})
    with pytest.raises(ValueError, match=r"A\.source"):
        model.accept_a(invalid)
    assert model.summary().accepted_requests == 0
    assert model.pending_for_source(0x3A) == 0

    model.accept_a(make_request(0x3A))
    assert model.pending_for_source(0x3A) == 1


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_rejects_wrong_identity_duplicate_and_unaccepted_response(slice1_reference_model):
    """A wrong source or a repeated completion cannot satisfy an obligation."""
    model = slice1_reference_model
    assert model.summary().accepted_requests == 0
    model.accept_a(make_request(0x31))

    assert_violation(
        ModelViolationCode.UNSOLICITED_RESPONSE,
        lambda: model.observe_d(make_response(0x32)),
    )
    assert model.pending_for_source(0x31) == 1

    response = make_response(0x31)
    model.observe_d(response)
    assert_violation(
        ModelViolationCode.UNSOLICITED_RESPONSE,
        lambda: model.observe_d(response),
    )
    assert model.summary().observed_responses == 1


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_rejects_width_and_range_violations_without_consuming(slice1_reference_model):
    """Sampled-width clipping and out-of-range fields remain hard failures."""
    narrowed_model = slice1_reference_model
    narrowed_model.accept_a(make_request(0x41))
    narrowed = make_response(
        0x41,
        sampled_widths={**D_RESPONSE_SPEC_WIDTHS, "data": 128},
    )
    violation = assert_violation(
        ModelViolationCode.WIDTH_MISMATCH,
        lambda: narrowed_model.observe_d(narrowed),
    )
    assert "data" in violation.detail
    assert narrowed_model.pending_for_source(0x41) == 1

    range_model = Slice1ReferenceModel()
    range_model.accept_a(make_request(0x42))
    overflow = make_response(0x42, data=1 << 256)
    violation = assert_violation(
        ModelViolationCode.FIELD_RANGE,
        lambda: range_model.observe_d(overflow),
    )
    assert "data" in violation.detail
    assert range_model.pending_for_source(0x42) == 1


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_same_source_counts_completions_without_claiming_order(slice1_reference_model):
    """Repeated source identity creates independent obligations, not an order rule."""
    model = slice1_reference_model
    assert model.summary().outstanding_total == 0
    first = model.accept_a(make_request(0x51, address=0x1000))
    second = model.accept_a(make_request(0x51, address=0x2040))

    assert first.fields == second.fields == {"source": 0x51}
    assert first.exact is second.exact is False
    assert model.pending_for_source(0x51) == 2

    model.observe_d(make_response(0x51, data=0x22))
    model.observe_d(make_response(0x51, data=0x11))
    assert model.pending_for_source(0x51) == 0

    assert_violation(
        ModelViolationCode.UNSOLICITED_RESPONSE,
        lambda: model.observe_d(make_response(0x51, data=0x33)),
    )
    assert model.summary().observed_responses == 2


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_matches_identity_per_source_not_global_order(slice1_reference_model):
    """Responses may reorder across distinct sources without cross-consuming debt."""
    model = slice1_reference_model
    model.accept_a(make_request(0x52))
    model.accept_a(make_request(0x53))

    model.observe_d(make_response(0x53))
    model.observe_d(make_response(0x52))
    assert model.pending_for_source(0x52) == 0
    assert model.pending_for_source(0x53) == 0
    assert model.assert_quiescent().observed_responses == 2


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_frozen_wrong_oracle_is_distinguished_from_correct_response(slice1_reference_model):
    """A wrong source rule is rejected by an explicit caller-supplied oracle."""
    model = slice1_reference_model
    request = make_request(0x61)
    model.accept_a(request)
    response = make_response(0x61)

    wrong_rule = DResponseExpectation.predicate(source=0x60)
    violation = assert_violation(
        ModelViolationCode.EXPECTATION_MISMATCH,
        lambda: model.observe_d(response, expected=wrong_rule),
    )
    assert "source" in violation.detail
    assert model.pending_for_source(0x61) == 1

    model.observe_d(response, expected=DResponseExpectation.predicate(source=0x61))
    assert model.assert_quiescent().outstanding_total == 0


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_missing_completion_remains_incomplete(slice1_reference_model):
    """Silence after acceptance does not satisfy the completion obligation."""
    model = slice1_reference_model
    model.accept_a(make_request(0x71))
    violation = assert_violation(
        ModelViolationCode.OUTSTANDING,
        model.assert_quiescent,
    )
    assert "0x71" in violation.detail
    assert model.summary().outstanding_total == 1


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_model_retains_exact_response_expectation_support(slice1_reference_model):
    """The new model does not replace the existing exact D oracle."""
    model = slice1_reference_model
    request = make_request(0x81)
    model.accept_a(request)
    response = make_response(0x81, data=0xCAFE)

    expected = DResponseExpectation.predicate(source=request.source, data=0xCAFE)
    model.observe_d(response, expected=expected)
    assert model.assert_quiescent().observed_responses == 1

    wrong_data = replace(response, data=0xCAFF)
    assert_violation(
        ModelViolationCode.EXPECTATION_MISMATCH,
        lambda: model.observe_d(wrong_data, expected=expected),
    )
