"""Positive and single-fault controls for the environment facility."""

from __future__ import annotations

import pytest
from toffee.scoreboard import ScoreboardMismatch

from suites.cache.l2.testbenches.reri_error_adapter.checker import EnvironmentCheckError, ReriErrorAdapterChecker
from suites.cache.l2.testbenches.reri_error_adapter.transactions import (
    CycleSnapshot,
    ErrorEvent,
    ErrorInputSnapshot,
    TlExpectedResponse,
    TlRequest,
    TlSnapshot,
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


def _tl_snapshot(**overrides) -> TlSnapshot:
    values = {
        "a_ready": 0,
        "a_valid": 0,
        "a_opcode": 0,
        "a_size": 0,
        "a_source": 0,
        "a_address": 0,
        "a_mask": 0,
        "a_data": 0,
        "d_ready": 0,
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
        tl=tl,
        errors=_errors(),
        nmi=0,
        extern_interrupt=0,
    )


def _accepted_snapshot(*, response_source: int = 7) -> TlSnapshot:
    return _tl_snapshot(
        a_ready=1,
        a_valid=1,
        a_opcode=4,
        a_size=2,
        a_source=7,
        a_address=0x40,
        a_mask=0xFF,
        d_ready=1,
        d_valid=1,
        d_opcode=1,
        d_size=2,
        d_source=response_source,
        d_data=0x1122,
    )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_checker_accepts_valid_control():
    checker = ReriErrorAdapterChecker()
    request = TlRequest(
        opcode=4,
        size=2,
        source=7,
        address=0x40,
        mask=0xFF,
        data=0,
        d_ready=1,
    )
    expected = TlExpectedResponse(
        opcode=1,
        size=2,
        source=7,
        data=0x1122,
    )

    checker.observe(
        _cycle(0, _accepted_snapshot()),
        offered_request=request,
        expected_response=expected,
        require_completion=True,
    )

    assert checker.status.offered == 1
    assert checker.status.accepted == 1
    assert checker.status.completed == 1
    assert checker.status.outstanding == 0
    assert checker.status.checked_responses == 1
    assert checker.finish().outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_rejects_wrong_payload_field():
    checker = ReriErrorAdapterChecker()
    request = TlRequest(
        opcode=4,
        size=2,
        source=7,
        address=0x40,
        mask=0xFF,
        data=0,
        d_ready=1,
    )
    wrong_expected = TlExpectedResponse(
        opcode=1,
        size=2,
        source=7,
        data=0x1123,
    )

    with pytest.raises(ScoreboardMismatch, match="data"):
        checker.observe(
            _cycle(0, _accepted_snapshot()),
            offered_request=request,
            expected_response=wrong_expected,
            require_completion=True,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_rejects_wrong_response_identity():
    checker = ReriErrorAdapterChecker()
    request = TlRequest(
        opcode=4,
        size=2,
        source=7,
        address=0x40,
        mask=0xFF,
        data=0,
        d_ready=1,
    )

    with pytest.raises(ScoreboardMismatch, match="source"):
        checker.observe(
            _cycle(0, _accepted_snapshot(response_source=8)),
            offered_request=request,
            require_completion=True,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_rejects_request_encoding_error():
    checker = ReriErrorAdapterChecker()
    request = TlRequest(
        opcode=4,
        size=2,
        source=7,
        address=0x40,
        mask=0xFF,
        data=0,
        d_ready=1,
    )
    mismatched = _tl_snapshot(
        a_ready=1,
        a_valid=1,
        a_opcode=4,
        a_size=2,
        a_source=8,
        a_address=0x40,
        a_mask=0xFF,
        d_ready=1,
        d_valid=1,
        d_opcode=1,
        d_size=2,
        d_source=8,
        d_data=0x1122,
    )

    with pytest.raises(ScoreboardMismatch, match="source"):
        checker.observe(
            _cycle(0, mismatched),
            offered_request=request,
            require_completion=True,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_zero_acceptance_is_not_a_completion_obligation():
    checker = ReriErrorAdapterChecker()
    request = TlRequest(
        opcode=4,
        size=2,
        source=7,
        address=0x40,
        mask=0xFF,
        data=0,
        d_ready=0,
    )
    backpressured = _tl_snapshot(
        a_ready=0,
        a_valid=1,
        a_opcode=4,
        a_size=2,
        a_source=7,
        a_address=0x40,
        a_mask=0xFF,
        d_ready=0,
        d_valid=0,
    )

    checker.observe(_cycle(0, backpressured), offered_request=request)

    assert checker.status.offered == 1
    assert checker.status.accepted == 0
    assert checker.status.completed == 0
    assert checker.status.outstanding == 0
    assert checker.finish().outstanding == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_lost_response_blocks_finish():
    checker = ReriErrorAdapterChecker()
    request = TlRequest(
        opcode=4,
        size=2,
        source=7,
        address=0x40,
        mask=0xFF,
        data=0,
        d_ready=1,
    )
    accepted_without_response = _tl_snapshot(
        a_ready=1,
        a_valid=1,
        a_opcode=4,
        a_size=2,
        a_source=7,
        a_address=0x40,
        a_mask=0xFF,
        d_ready=1,
        d_valid=0,
    )

    checker.observe(_cycle(0, accepted_without_response), offered_request=request)

    assert checker.status.accepted == 1
    assert checker.status.completed == 0
    assert checker.status.outstanding == 1
    with pytest.raises(
        EnvironmentCheckError,
        match="accepted TL request.*outstanding",
    ):
        checker.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_envcheck_duplicate_response_is_rejected():
    checker = ReriErrorAdapterChecker()
    request = TlRequest(
        opcode=4,
        size=2,
        source=7,
        address=0x40,
        mask=0xFF,
        data=0,
        d_ready=1,
    )
    checker.observe(
        _cycle(0, _accepted_snapshot()),
        offered_request=request,
        require_completion=True,
    )

    duplicate = _tl_snapshot(
        a_ready=1,
        d_ready=1,
        d_valid=1,
        d_opcode=1,
        d_size=2,
        d_source=7,
        d_data=0x1122,
    )
    with pytest.raises(
        EnvironmentCheckError,
        match="unexpected TL completion",
    ):
        checker.observe(_cycle(1, duplicate))


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_fixture_captures_all_channels_same_cycle(reri_error_adapter_env):
    event = ErrorEvent(
        source=2,
        paddr=0x123456789ABC,
        severity=2,
    )

    snapshot = await reri_error_adapter_env.pulse_errors([event])

    assert snapshot.tl.a_valid == 0
    assert snapshot.tl.d_valid == 0
    assert snapshot.errors[0].valid == 0
    assert snapshot.errors[1].valid == 0
    assert snapshot.errors[2] == ErrorInputSnapshot(
        source=2,
        valid=1,
        paddr=0x123456789ABC,
        severity=2,
        error_source=None,
    )
    assert snapshot.errors[3].valid == 0
    assert snapshot.nmi in (0, 1)
    assert snapshot.extern_interrupt in (0, 1)
    assert reri_error_adapter_env.status.accepted == 0
    assert reri_error_adapter_env.status.outstanding == 0
