"""Positive and negative checks for the reri_error_adapter transaction API."""

from __future__ import annotations

import pytest
from toffee.scoreboard import ScoreboardMismatch

from suites.cache.l2.testbenches.reri_error_adapter.checker import (
    EnvironmentCheckError,
    ReriErrorAdapterChecker,
    ReriErrorAdapterResponseOracle,
)
from suites.cache.l2.testbenches.reri_error_adapter.transactions import (
    CycleSnapshot,
    ErrorEvent,
    ErrorInputSnapshot,
    TlExpectedResponse,
    TlObservation,
    TlRequest,
    TlSnapshot,
    TlTransactionPhase,
    TransactionError,
)


def _errors() -> tuple[ErrorInputSnapshot, ...]:
    return (
        ErrorInputSnapshot(
            source=0,
            valid=0,
            paddr=0,
            severity=0,
            error_source=0,
        ),
        ErrorInputSnapshot(
            source=1,
            valid=0,
            paddr=0,
            severity=0,
            error_source=0,
        ),
        ErrorInputSnapshot(
            source=2,
            valid=0,
            paddr=0,
            severity=0,
            error_source=None,
        ),
        ErrorInputSnapshot(
            source=3,
            valid=0,
            paddr=0,
            severity=0,
            error_source=0,
        ),
    )


def _snapshot_for(request: TlRequest, **overrides) -> TlSnapshot:
    values = {
        "a_ready": 0,
        "a_valid": 1,
        "a_opcode": request.opcode,
        "a_size": request.size,
        "a_source": request.source,
        "a_address": request.address,
        "a_mask": request.mask,
        "a_data": request.data,
        "d_ready": request.d_ready,
        "d_valid": 0,
        "d_opcode": 0,
        "d_size": 0,
        "d_source": 0,
        "d_data": 0,
    }
    values.update(overrides)
    return TlSnapshot(**values)


def _cycle(sequence: int, tl: TlSnapshot) -> CycleSnapshot:
    return CycleSnapshot(
        sequence=sequence,
        tick=sequence * 2,
        errors=_errors(),
        tl=tl,
        nmi=0,
        extern_interrupt=0,
    )


def _read_request(**overrides) -> TlRequest:
    values = {
        "opcode": 4,
        "size": 2,
        "source": 7,
        "address": 0x40,
        "mask": 0xFF,
        "data": 0,
        "d_ready": 1,
    }
    values.update(overrides)
    return TlRequest(**values)


@pytest.mark.selftest
def test_tl_request_requires_every_field_and_rejects_unknown_fields():
    with pytest.raises(TypeError, match="data"):
        TlRequest(
            opcode=4,
            size=2,
            source=7,
            address=0x40,
            mask=0xFF,
            d_ready=1,
        )

    with pytest.raises(TypeError, match="unexpected keyword argument"):
        TlRequest(
            opcode=4,
            size=2,
            source=7,
            address=0x40,
            mask=0xFF,
            data=0,
            d_ready=1,
            unexpected=0,
        )


@pytest.mark.selftest
@pytest.mark.parametrize(
    ("field", "value", "message"),
    (
        ("opcode", -1, "outside unsigned 4-bit"),
        ("size", 4, "outside unsigned 2-bit"),
        ("source", 32, "outside unsigned 5-bit"),
        ("address", 1 << 30, "outside unsigned 30-bit"),
        ("mask", 256, "outside unsigned 8-bit"),
        ("data", 1 << 64, "outside unsigned 64-bit"),
        ("d_ready", 2, "outside unsigned 1-bit"),
        ("d_ready", True, "must be an integer"),
    ),
)
def test_tl_request_rejects_width_and_type_errors(field, value, message):
    with pytest.raises(TransactionError, match=message):
        _read_request(**{field: value})


@pytest.mark.selftest
@pytest.mark.parametrize(
    ("overrides", "message"),
    (
        ({"opcode": 1}, "outside the minimal API domain"),
        ({"address": 0x44}, "not 8-byte aligned"),
        ({"address": 0x1000}, "sets bits \\[29:12\\]"),
        ({"mask": 0x0F}, "read mask"),
        ({"data": 1}, "canonical read requests require data=0"),
    ),
)
def test_tl_request_enforces_documented_minimal_domain(overrides, message):
    with pytest.raises(TransactionError, match=message):
        _read_request(**overrides)


@pytest.mark.selftest
def test_tl_factories_and_independent_expected_identity():
    read = TlRequest.read(address=0x40, source=5, size=1)
    assert read.is_read
    assert not read.is_write
    assert read.mask == 0xFF
    assert read.data == 0
    assert read.expected_response_opcode == 1

    expected = TlExpectedResponse.for_request(read, data=0x1234)
    assert expected.opcode == 1
    assert expected.size == 1
    assert expected.source == 5
    assert expected.data == 0x1234

    write = TlRequest.write(
        address=0x80,
        data=0xAA55,
        source=6,
        size=0,
        mask=0,
    )
    assert write.is_write
    assert not write.is_read
    assert write.mask == 0
    assert write.expected_response_opcode == 0

    with pytest.raises(TypeError, match="data"):
        TlExpectedResponse(opcode=1, size=2, source=5)
    with pytest.raises(TransactionError, match="requires TlRequest"):
        TlExpectedResponse.for_request(object(), data=0)


@pytest.mark.selftest
def test_error_event_requires_conditional_source_identity():
    with pytest.raises(TransactionError, match="requires an explicit error_source"):
        ErrorEvent(source=0, paddr=0x100, severity=1)
    with pytest.raises(TransactionError, match="no bits_errorSource"):
        ErrorEvent(source=2, paddr=0x100, severity=1, error_source=0)

    source2 = ErrorEvent(source=2, paddr=0x100, severity=1)
    source3 = ErrorEvent(
        source=3,
        paddr=0x100,
        severity=2,
        error_source=1,
    )
    assert source2.error_source is None
    assert source3.error_source == 1


@pytest.mark.selftest
def test_tl_observation_distinguishes_offer_acceptance_response_and_completion():
    request = TlRequest.read(address=0, source=5)

    idle = TlObservation(
        request=request,
        snapshot=_snapshot_for(request, a_valid=0, d_ready=0, d_valid=0),
    )
    assert idle.phase is TlTransactionPhase.IDLE
    assert not idle.offered
    assert idle.settled

    backpressured = TlObservation(
        request=request,
        snapshot=_snapshot_for(
            request,
            a_ready=0,
            d_ready=0,
            d_valid=1,
            d_opcode=1,
            d_size=2,
            d_source=5,
            d_data=0x86F,
        ),
    )
    assert backpressured.phase is TlTransactionPhase.OFFERED
    assert backpressured.offered
    assert not backpressured.accepted
    assert backpressured.response_observed
    assert not backpressured.completed
    assert backpressured.response is not None
    assert backpressured.completed_response is None
    assert backpressured.settled

    accepted_only = TlObservation(
        request=request,
        snapshot=_snapshot_for(
            request,
            a_ready=1,
            d_ready=1,
            d_valid=0,
        ),
    )
    assert accepted_only.phase is TlTransactionPhase.ACCEPTED
    assert accepted_only.accepted
    assert not accepted_only.response_observed
    assert not accepted_only.settled

    response_only = TlObservation(
        request=request,
        snapshot=_snapshot_for(
            request,
            a_ready=1,
            d_ready=0,
            d_valid=1,
            d_opcode=1,
            d_size=2,
            d_source=5,
            d_data=0x86F,
        ),
    )
    assert response_only.phase is TlTransactionPhase.RESPONSE_OBSERVED
    assert response_only.response_observed
    assert not response_only.completed
    assert not response_only.settled

    completed = TlObservation(
        request=request,
        snapshot=_snapshot_for(
            request,
            a_ready=1,
            d_ready=1,
            d_valid=1,
            d_opcode=1,
            d_size=2,
            d_source=5,
            d_data=0x86F,
        ),
    )
    assert completed.phase is TlTransactionPhase.COMPLETED
    assert completed.completed
    assert completed.settled
    assert completed.completed_response == completed.response


@pytest.mark.selftest
def test_response_oracle_checks_opcode_not_only_payload():
    request = _read_request()
    snapshot = _snapshot_for(
        request,
        a_ready=1,
        d_valid=1,
        d_opcode=0,
        d_size=request.size,
        d_source=request.source,
        d_data=0x1234,
    )
    checker = ReriErrorAdapterChecker()

    assert ReriErrorAdapterResponseOracle.expected_opcode(request) == 1
    with pytest.raises(ScoreboardMismatch, match="opcode"):
        checker.observe(
            _cycle(0, snapshot),
            offered_request=request,
            require_completion=True,
            require_response_offer=True,
        )


@pytest.mark.selftest
def test_checker_counts_backpressured_response_without_completion():
    request = _read_request(d_ready=0)
    snapshot = _snapshot_for(
        request,
        a_ready=0,
        d_valid=1,
        d_opcode=1,
        d_size=request.size,
        d_source=request.source,
        d_data=0x1234,
    )
    checker = ReriErrorAdapterChecker()

    checker.observe(
        _cycle(0, snapshot),
        offered_request=request,
        require_response_offer=True,
    )

    assert checker.status.offered == 1
    assert checker.status.accepted == 0
    assert checker.status.responses_observed == 1
    assert checker.status.completed == 0
    assert checker.status.outstanding == 0
    assert checker.status.checked_responses == 0
    assert checker.finish().outstanding == 0


@pytest.mark.selftest
def test_normal_api_rejects_missing_response_offer():
    request = _read_request()
    snapshot = _snapshot_for(
        request,
        a_ready=1,
        d_valid=0,
    )
    checker = ReriErrorAdapterChecker()

    with pytest.raises(EnvironmentCheckError, match="did not produce a D response"):
        checker.observe(
            _cycle(0, snapshot),
            offered_request=request,
            require_response_offer=True,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_backpressure_keeps_response_and_completion_distinct(reri_error_adapter_env):
    request = TlRequest.read(address=0, source=9, d_ready=0)
    observation = await reri_error_adapter_env.offer_tl(request)

    assert observation.phase is TlTransactionPhase.OFFERED
    assert observation.offered
    assert not observation.accepted
    assert observation.response_observed
    assert not observation.completed
    assert observation.response is not None
    assert observation.completed_response is None
    assert observation.settled

    assert reri_error_adapter_env.status.offered == 1
    assert reri_error_adapter_env.status.accepted == 0
    assert reri_error_adapter_env.status.responses_observed == 1
    assert reri_error_adapter_env.status.completed == 0
    assert reri_error_adapter_env.status.outstanding == 0
    assert reri_error_adapter_env.status.checked_responses == 0
    assert reri_error_adapter_env.checker.finish().outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_rejects_expected_completion_on_backpressured_offer(reri_error_adapter_env):
    request = TlRequest.read(address=0, source=3, d_ready=0)
    expected = TlExpectedResponse.for_request(request, data=0x86F)

    with pytest.raises(TransactionError, match="requires d_ready=1"):
        await reri_error_adapter_env.offer_tl(request, expected_response=expected)

    assert reri_error_adapter_env.status.offered == 0
    assert reri_error_adapter_env.status.accepted == 0
    assert reri_error_adapter_env.status.completed == 0
    assert reri_error_adapter_env.checker.finish().outstanding == 0
