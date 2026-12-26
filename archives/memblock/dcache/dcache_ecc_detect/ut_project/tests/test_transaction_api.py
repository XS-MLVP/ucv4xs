"""Basic transaction API contract and minimal legal transaction checks.

All tests interact with the DUT exclusively through the environment basic
transaction API (build_request/emit/submit/accept/respond/receive/complete/
transact/apply/finish). They never write physical pins or call Step directly.

The real-DUT minimal legal transaction test is marked `api`; the admission and
lifecycle negative controls are marked `selftest` because they validate the
API boundary rather than full DUT functional scenario templates.
"""

import pytest

from model import SECDEDModel, encode_codeword, flip_bits
from transactions import (
    DetectRequest,
    DetectResponse,
    ExpectedResult,
    TransactionHandle,
    TransactionLifecycleError,
    TransactionStage,
    TransactionValidationError,
)



@pytest.mark.api
@pytest.mark.scenario("S-NO-ERROR-BOUNDARY")
async def test_minimal_legal_transaction_through_basic_api(env):
    """Minimal legal transaction: emission, acceptance, response, completion."""
    await env.reset()
    request = env.build_request(
        {
            "encoded": encode_codeword(0x1234),
            "valid": 1,
            "stimulus_error_domain": 0,
        }
    )
    # Independent fixed-answer expectation from the software SECDED model,
    # computed from the request vector before observing any DUT output.
    expected = SECDEDModel().decode(request.encoded, request.valid)
    assert expected == ExpectedResult(
        error_mask=0x0000, correctable=0, uncorrectable=0
    )

    handle = env.emit(request)
    assert isinstance(handle, TransactionHandle)
    assert handle.transaction_id == 1
    assert handle.stage == TransactionStage.EMITTED
    assert not handle.accepted and not handle.responded and not handle.completed
    assert handle.response is None and handle.sample is None
    assert env.stats.emitted == 1
    assert env.stats.accepted == 0
    assert env.driver.stats.driven == 0
    assert env.monitor.stats.captured == 0

    accepted = await env.accept(handle)
    assert accepted is handle
    assert handle.stage == TransactionStage.ACCEPTED
    assert handle.accepted and not handle.responded and not handle.completed
    assert handle.response is None
    assert env.stats.accepted == 1
    assert env.driver.stats.driven == 1
    assert env.monitor.stats.captured == 0

    responded = await env.respond(handle)
    assert responded is handle
    assert handle.stage == TransactionStage.RESPONDED
    assert handle.responded and not handle.completed
    assert isinstance(handle.response, DetectResponse)
    assert handle.response.request is request
    assert handle.expected is None
    assert env.stats.responded == 1
    assert env.monitor.stats.captured == 1
    assert env.stats.evaluations == 0

    sample = await env.complete(handle)
    assert handle.stage == TransactionStage.COMPLETED
    assert handle.completed and not handle.outstanding
    assert sample is handle.sample
    assert sample.request is request
    assert sample.actual is handle.response
    assert sample.expected == expected
    assert sample.outcome.ok is True
    assert sample.outcome.compared_fields == (
        "error_mask",
        "correctable",
        "uncorrectable",
    )
    assert sample.actual.error_mask == expected.error_mask == 0x0000
    assert sample.actual.correctable == expected.correctable == 0
    assert sample.actual.uncorrectable == expected.uncorrectable == 0
    assert env.stats.evaluations == 1
    assert env.stats.completed == 1
    assert env.stats.full_checks == 1

    summary = await env.finish()
    assert summary["evaluations"] == 1
    assert summary["emitted"] == summary["accepted"] == 1
    assert summary["responded"] == summary["completed"] == 1
    assert summary["outstanding"] == 0
    assert summary["cancelled"] == 0
    assert summary["full_checks"] == 1


@pytest.mark.api
@pytest.mark.scenario("S-VALID-GATE-ZERO")
async def test_valid_zero_gates_outputs_through_basic_api(env):
    """io_valid=0 gates all three outputs to zero through the basic API."""
    await env.reset()
    model = SECDEDModel()
    codeword = encode_codeword(0xAAAA)
    requests = [
        env.build_request(encoded=0x000000, valid=0),
        env.build_request(encoded=0x3FFFFF, valid=0),
        env.build_request(encoded=codeword, valid=0),
        env.build_request(encoded=flip_bits(codeword, [0]), valid=0),
        env.build_request(encoded=flip_bits(codeword, [3, 17]), valid=0),
    ]
    for request in requests:
        # Independent expected derived from the request vector only.
        expected = model.decode(request.encoded, request.valid)
        assert expected == ExpectedResult(
            error_mask=0x0000, correctable=0, uncorrectable=0
        )
        handle = env.emit(request)
        assert handle.stage == TransactionStage.EMITTED
        assert handle.response is None
        accepted = await env.accept(handle)
        assert accepted is handle
        assert handle.stage == TransactionStage.ACCEPTED
        responded = await env.respond(handle)
        assert responded is handle
        assert handle.stage == TransactionStage.RESPONDED
        assert isinstance(handle.response, DetectResponse)
        assert handle.response.request is request
        sample = await env.complete(handle)
        assert handle.stage == TransactionStage.COMPLETED
        assert handle.completed and not handle.outstanding
        assert sample.actual is handle.response
        assert sample.expected == expected
        assert sample.outcome.ok is True
        assert sample.actual.error_mask == 0x0000
        assert sample.actual.correctable == 0
        assert sample.actual.uncorrectable == 0
    summary = await env.finish()
    assert summary["evaluations"] == len(requests)
    assert summary["full_checks"] == len(requests)
    assert summary["emitted"] == summary["accepted"] == len(requests)
    assert summary["responded"] == summary["completed"] == len(requests)
    assert summary["outstanding"] == 0
    assert summary["cancelled"] == 0


@pytest.mark.selftest
def test_request_admission_rejects_missing_unknown_and_out_of_range_fields():
    """Missing/unknown fields and out-of-domain values are rejected explicitly."""
    with pytest.raises(TransactionValidationError, match="missing required"):
        DetectRequest.from_mapping({"valid": 1})
    with pytest.raises(TransactionValidationError, match="missing required"):
        DetectRequest.from_mapping({"encoded": 0})
    with pytest.raises(TransactionValidationError, match="unknown request field"):
        DetectRequest.from_mapping(
            {"encoded": 0, "valid": 1, "bogus_field": 1}
        )
    with pytest.raises(TransactionValidationError, match="mapping"):
        DetectRequest.from_mapping([("encoded", 0)])
    with pytest.raises(ValueError, match="out of range"):
        DetectRequest(encoded=1 << 22, valid=1)
    with pytest.raises(ValueError, match="out of range"):
        DetectRequest(encoded=-1, valid=1)
    with pytest.raises(ValueError, match="out of range"):
        DetectRequest(encoded=0, valid=2)
    with pytest.raises(TypeError, match="valid must be an int"):
        DetectRequest(encoded=0, valid=True)
    with pytest.raises(ValueError, match="stimulus_error_domain"):
        DetectRequest(encoded=0, valid=1, stimulus_error_domain=9)
    with pytest.raises(ValueError, match="single_error_bit"):
        DetectRequest(encoded=0, valid=1, single_error_bit=23)
    with pytest.raises(ValueError, match="history_phase"):
        DetectRequest(encoded=0, valid=1, history_phase=6)
    with pytest.raises(ValueError, match="flip_count_parity"):
        DetectRequest(encoded=0, valid=1, flip_count_parity=3)
    with pytest.raises(ValueError, match="label"):
        DetectRequest(encoded=0, valid=1, label="   ")
    with pytest.raises(TypeError, match="context"):
        DetectRequest(encoded=0, valid=1, context=[1, 2])
    # Standard dataclass keyword constructor also rejects missing/unknown keys.
    with pytest.raises(TypeError):
        DetectRequest(encoded=0)
    with pytest.raises(TypeError):
        DetectRequest(encoded=0, valid=1, bogus=1)

    request = DetectRequest(encoded=0, valid=1)
    with pytest.raises(TypeError):
        DetectResponse(request=request, error_mask=0, correctable=0)
    with pytest.raises(TypeError):
        DetectResponse(
            request=request,
            error_mask=0,
            correctable=0,
            uncorrectable=0,
            bogus=1,
        )
    with pytest.raises(ValueError, match="out of range"):
        DetectResponse(
            request=request, error_mask=1 << 16, correctable=0, uncorrectable=0
        )


@pytest.mark.selftest
async def test_env_request_validation_and_emit_does_not_touch_pins(env):
    """env.build_request rejects bad fields; emit records only an obligation."""
    with pytest.raises(TransactionValidationError, match="missing required"):
        env.build_request({})
    with pytest.raises(TransactionValidationError, match="unknown request field"):
        env.build_request({"encoded": 0, "valid": 1, "bogus": 1})
    with pytest.raises(TransactionValidationError, match="cannot combine"):
        env.build_request({"encoded": 0}, valid=1)
    with pytest.raises(TypeError, match="DetectRequest"):
        env.emit({"encoded": 0, "valid": 1})

    request = env.build_request(encoded=0x0, valid=1)
    handle = env.emit(request)
    assert handle.stage == TransactionStage.EMITTED
    assert env.stats.emitted == 1
    # Emission alone must not drive the DUT, capture a response or settle.
    assert env.driver.stats.driven == 0
    assert env.monitor.stats.captured == 0
    assert handle.response is None

    with pytest.raises(AssertionError, match="unsettled transaction obligations"):
        await env.finish()
    # finish must not fabricate a response, clear the ledger or advance stages.
    assert env.transactions[handle.transaction_id] is handle
    assert handle.stage == TransactionStage.EMITTED
    assert env.driver.stats.driven == 0
    assert env.monitor.stats.captured == 0
    assert env.stats.emitted == 1
    assert env.stats.accepted == 0


@pytest.mark.selftest
async def test_lifecycle_transitions_reject_out_of_order_and_duplicates(env):
    """Wrong-stage, duplicate, in-flight overlap and unknown handles are rejected."""
    await env.reset()
    forged = TransactionHandle(
        transaction_id=999, request=env.build_request(encoded=0, valid=1)
    )
    with pytest.raises(TransactionLifecycleError, match="unknown transaction"):
        await env.accept(forged)

    handle = env.emit(
        env.build_request(encoded=encode_codeword(0xAAAA), valid=1)
    )
    with pytest.raises(TransactionLifecycleError, match="cannot respond"):
        await env.respond(handle)
    with pytest.raises(TransactionLifecycleError, match="cannot complete"):
        await env.complete(handle)
    assert env.monitor.stats.captured == 0
    assert env.stats.evaluations == 0

    await env.accept(handle)
    with pytest.raises(TransactionLifecycleError, match="cannot be accepted"):
        await env.accept(handle)
    with pytest.raises(TransactionLifecycleError, match="cannot complete"):
        await env.complete(handle)

    second = env.emit(env.build_request(encoded=0, valid=0))
    with pytest.raises(TransactionLifecycleError, match="still in flight"):
        await env.accept(second)

    await env.receive(handle)
    sample = await env.complete(handle)
    assert sample.outcome.ok is True
    assert handle.stage == TransactionStage.COMPLETED
    with pytest.raises(TransactionLifecycleError, match="cannot complete"):
        await env.complete(handle)
    with pytest.raises(TransactionLifecycleError, match="cannot respond"):
        await env.respond(handle)

    await env.accept(second)
    await env.respond(second)
    sample2 = await env.complete(second)
    assert sample2.outcome.ok is True
    assert sample2.expected == ExpectedResult(
        error_mask=0, correctable=0, uncorrectable=0
    )
    summary = await env.finish()
    assert summary["evaluations"] == 2
    assert summary["emitted"] == summary["accepted"] == 2
    assert summary["responded"] == summary["completed"] == 2
    assert summary["outstanding"] == 0
    assert summary["full_checks"] == 2
