"""Checks for the public four-phase slice1 transaction API."""

from __future__ import annotations

import asyncio
from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch, XEventKind

try:
    from suites.cache.l2.testbenches.slice1.env import (
        ARequest,
        D_RESPONSE_SPEC_WIDTHS,
        DResponse,
        DResponseExpectation,
        MissingOracleError,
        MissingRequestFieldError,
        MissingResponseFieldError,
        ResponseWidthMismatchError,
        Slice1Transaction,
        TransactionState,
        TransactionStateError,
        UnknownRequestFieldError,
        UnknownResponseFieldError,
    )
except ImportError:
    from suites.cache.l2.testbenches.slice1.env import (
        ARequest,
        D_RESPONSE_SPEC_WIDTHS,
        DResponse,
        DResponseExpectation,
        MissingOracleError,
        MissingRequestFieldError,
        MissingResponseFieldError,
        ResponseWidthMismatchError,
        Slice1Transaction,
        TransactionState,
        TransactionStateError,
        UnknownRequestFieldError,
        UnknownResponseFieldError,
    )


VALID_REQUEST = {
    "keyword": 0,
    "opcode": 4,
    "param": 0,
    "size": 6,
    "source": 0x31,
    "address": 0x1000,
    "req_source": 0,
    "alias": 0,
    "vaddr": 0x1000,
    "need_hint": 0,
    "corrupt": 0,
}


class _FakeTransactionEnv:
    """State-machine double; the real DUT path is covered separately."""

    def __init__(self, response):
        self.accept_gate = asyncio.Event()
        self.response_value = response
        self.compared = []
        self.received_timeouts = []
        self.quiet_timeouts = []

    async def _accept_a_raw(self, request):
        await self.accept_gate.wait()
        return f"accepted:{request.source}"

    async def _receive_d_raw(self, *, timeout_cycles):
        self.received_timeouts.append(timeout_cycles)
        return self.response_value

    def compare_response(self, expected, actual):
        self.compared.append((expected, actual))

    async def receive_d(self, *, timeout_cycles):
        self.quiet_timeouts.append(timeout_cycles)
        raise TimeoutError("no additional D response")


@pytest.mark.selftest
@pytest.mark.asyncio
async def test_public_transaction_four_phase_state_sequence():
    """The state machine distinguishes offer, acceptance, response, finish."""
    response = DResponse(
        opcode=1,
        param=0,
        source=VALID_REQUEST["source"],
        sink=0,
        denied=0,
        echo_is_keyword=0,
        data=0,
        corrupt=0,
        sampled_widths=dict(D_RESPONSE_SPEC_WIDTHS),
    )
    fake = _FakeTransactionEnv(response)
    transaction = Slice1Transaction(fake, ARequest.from_mapping(VALID_REQUEST))

    await transaction.send()
    assert transaction.state is TransactionState.OFFERED
    fake.accept_gate.set()
    assert await transaction.accepted() == "accepted:49"
    assert transaction.state is TransactionState.ACCEPTED

    assert await transaction.wait_response(timeout_cycles=7) is response
    assert transaction.state is TransactionState.RESPONDED

    expected = DResponseExpectation.predicate(source=VALID_REQUEST["source"])
    assert (
        await transaction.finish(expected=expected, quiet_cycles=1)
        is response
    )
    assert transaction.state is TransactionState.FINISHED
    assert [phase for phase, _ in transaction.history] == [
        TransactionState.CREATED,
        TransactionState.OFFERED,
        TransactionState.ACCEPTED,
        TransactionState.RESPONDED,
        TransactionState.FINISHED,
    ]
    assert fake.compared == [(expected, response)]
    assert fake.received_timeouts == [7]
    assert fake.quiet_timeouts == [1]


@pytest.mark.selftest
def test_public_request_payload_boundary():
    """Complete payloads decode exactly; missing, unknown, and overflow fail."""
    request = ARequest.from_mapping(VALID_REQUEST)
    assert request.to_drive() == VALID_REQUEST

    missing = dict(VALID_REQUEST)
    missing.pop("need_hint")
    with pytest.raises(MissingRequestFieldError, match="need_hint"):
        ARequest.from_mapping(missing)

    with pytest.raises(UnknownRequestFieldError, match="extra_field"):
        ARequest.from_mapping({**VALID_REQUEST, "extra_field": 1})

    with pytest.raises(ValueError, match="address"):
        ARequest.from_mapping({**VALID_REQUEST, "address": 1 << 48})

    with pytest.raises(ValueError, match="source"):
        ARequest.from_mapping({**VALID_REQUEST, "source": True})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_independent_response_oracle_and_sampled_widths(slice1_env):
    """Values compare normally while actual width metadata stays observable."""
    expected_data = (1 << 255) | 0xA5
    expected = DResponseExpectation.full(
        opcode=1,
        param=0,
        source=0x31,
        sink=0x03,
        denied=0,
        echo_is_keyword=1,
        data=expected_data,
        corrupt=0,
    )
    actual = DResponse(
        opcode=1,
        param=0,
        source=0x31,
        sink=0x03,
        denied=0,
        echo_is_keyword=1,
        data=expected_data,
        corrupt=0,
        sampled_widths=dict(D_RESPONSE_SPEC_WIDTHS),
    )
    slice1_env.compare_response(expected, actual)
    assert actual.width_of("data") == 256
    assert expected.spec_widths["data"] == 256

    wrong = replace(actual, data=expected_data ^ 1)
    with pytest.raises(ScoreboardMismatch, match="data"):
        slice1_env.compare_response(expected, wrong)

    narrowed = replace(
        actual,
        sampled_widths={**D_RESPONSE_SPEC_WIDTHS, "data": 128},
    )
    with pytest.raises(ResponseWidthMismatchError, match="data"):
        slice1_env.compare_response(expected, narrowed)

    with pytest.raises(MissingResponseFieldError, match="corrupt"):
        DResponseExpectation.full(
            opcode=1,
            param=0,
            source=0x31,
            sink=0x03,
            denied=0,
            echo_is_keyword=1,
            data=expected_data,
        )
    with pytest.raises(UnknownResponseFieldError, match="unexpected"):
        DResponseExpectation.predicate(unexpected=1)
    with pytest.raises(ValueError, match="specification width 256"):
        DResponseExpectation.predicate(data=1 << 256)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_public_transaction_reaches_acceptance_without_extra_step(slice1_env):
    """The real DUT accepts the offered request; timeout stays incomplete."""
    await slice1_env.reset(cycles=2)
    transaction = slice1_env.create_transaction(VALID_REQUEST)
    assert transaction.state is TransactionState.CREATED

    with pytest.raises(TransactionStateError):
        await transaction.wait_response(timeout_cycles=1)
    with pytest.raises(MissingOracleError):
        await transaction.finish(expected=None)

    await transaction.send()
    assert transaction.state in (
        TransactionState.OFFERED,
        TransactionState.ACCEPTED,
    )
    if transaction.state is TransactionState.OFFERED:
        await transaction.accepted()

    assert transaction.state is TransactionState.ACCEPTED
    assert [phase for phase, _ in transaction.history] == [
        TransactionState.CREATED,
        TransactionState.OFFERED,
        TransactionState.ACCEPTED,
    ]
    assert transaction.accepted_event.kind is not XEventKind.TIMEOUT
    assert slice1_env.accepted_requests == [transaction.request]

    expectation = DResponseExpectation.predicate(source=transaction.request.source)
    with pytest.raises(TimeoutError, match="no D-channel response"):
        await transaction.wait_response(timeout_cycles=2)
    assert transaction.state is TransactionState.ACCEPTED
    assert transaction.response is None
    with pytest.raises(TimeoutError, match="no D-channel response"):
        await transaction.finish(
            expected=expectation,
            timeout_cycles=1,
        )
    assert transaction.state is TransactionState.ACCEPTED


@pytest.mark.api
@pytest.mark.scenario("S-A-ACCEPT")
@pytest.mark.asyncio
async def test_api_single_request_returns_first_response_and_finishes(slice1_env, ut_check):
    """One real request completes through response comparison and bounded finish."""
    await slice1_env.reset(cycles=2)
    # MainPipe_2 performs a 1024-entry metadata initialization sweep after
    # reset before its normal directory lookup path is active.
    await slice1_env.observe_cycles(1024)
    request = {
        "opcode": 0,
        "param": 0,
        "size": 6,
        "source": 0x2A,
        "address": 0x1234567800,
        "req_source": 1,
        "alias": 0,
        "vaddr": 0x12345678,
        "need_hint": 0,
        "corrupt": 0,
    }
    transaction = slice1_env.create_transaction(request)
    assert transaction.state is TransactionState.CREATED

    await transaction.send()
    await transaction.accepted()
    assert transaction.state is TransactionState.ACCEPTED
    assert slice1_env.accepted_requests == [transaction.request]

    response = await transaction.wait_response(timeout_cycles=12)
    expectation = DResponseExpectation.predicate(source=request["source"])
    finished = await transaction.finish(expected=expectation, quiet_cycles=2)

    assert finished is response
    assert transaction.state is TransactionState.FINISHED
    assert response.source == request["source"]
    assert [phase for phase, _ in transaction.history] == [
        TransactionState.CREATED,
        TransactionState.OFFERED,
        TransactionState.ACCEPTED,
        TransactionState.RESPONDED,
        TransactionState.FINISHED,
    ]
    ut_check(
        "M-A-SINGLE-ONCE",
        expected={
            "accepted_count": 1,
            "response_count": 1,
            "response_source": request["source"],
        },
        actual={
            "accepted_count": len(slice1_env.accepted_requests),
            "response_count": int(transaction.response is not None),
            "response_source": transaction.response.source,
        },
    )


@pytest.mark.api
@pytest.mark.scenario("S-A-ACCEPT")
@pytest.mark.asyncio
async def test_api_two_distinct_requests_preserve_source_identity(slice1_env, ut_check):
    """Two accepted requests return their own distinct D identities exactly once."""
    await slice1_env.reset(cycles=2)
    await slice1_env.observe_cycles(1024)
    requests = [
        ARequest.from_mapping(
            {
                **VALID_REQUEST,
                "opcode": 0,
                "source": 0x41,
                "address": 0x2000,
                "vaddr": 0x20,
            }
        ),
        ARequest.from_mapping(
            {
                **VALID_REQUEST,
                "opcode": 0,
                "source": 0x42,
                "address": 0x2040,
                "vaddr": 0x20,
            }
        ),
    ]
    observed: list[dict[str, int]] = []
    for request in requests:
        transaction = await slice1_env.send_request(request)
        response = await transaction.wait_response(timeout_cycles=20)
        observed.append({"source": response.source})
    with pytest.raises(TimeoutError, match="no D-channel response"):
        await slice1_env.receive_d(timeout_cycles=3)
    ut_check(
        "M-A-MULTI-IDENTITY",
        expected=[{"source": request.source} for request in requests],
        actual=observed,
    )
